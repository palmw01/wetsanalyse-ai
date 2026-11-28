"""Admin-resource (gemount onder /v1/admin) – LLM-modelprofielen, gebruikers en genereerbare
API-tokens beheren.

Alles achter `require_admin` (aparte admin-bearer, fail-closed). De plaintext-API-key komt
NOOIT terug in een respons: clients zien alleen `api_key_set`. Het schrijven van een key
vereist een geconfigureerde master key (LLM_CONFIG_SECRET); ontbreekt die → 400.

PUT    /v1/admin/profiles/{name}          – maak/werk profiel bij (api_key write-only)
GET    /v1/admin/profiles                 – lijst
GET    /v1/admin/profiles/{name}          – één profiel
DELETE /v1/admin/profiles/{name}          – verwijder (niet de default)
POST   /v1/admin/profiles/{name}/default  – markeer als default
POST   /v1/admin/profiles/{name}/test     – test de verbinding (kleine LLM-call)
GET    /v1/admin/modelkeuzes                  – welk modelprofiel elk agentprofiel en elke stap van Lex gebruikt
PUT    /v1/admin/modelkeuzes/{sleutel}        – een profiel kiezen, of terug naar de standaard (2FA)
GET    /v1/admin/modelkeuzes/{sleutel}/audit  – wie welk profiel koos
GET    /v1/admin/registraties             – zelfregistratie-aanvragen (optioneel ?status=)
POST   /v1/admin/registraties/{id}/goedkeuren  – maak het account aan
POST   /v1/admin/registraties/{id}/afwijzen    – wijs af (verwijdert de aanvraag)
POST   /v1/admin/registraties/goedkeuren       – meerdere tegelijk goedkeuren
DELETE /v1/admin/registraties/{id}             – ruim een goedgekeurde aanvraag op uit het archief
GET    /v1/admin/budget                   – het tokenbudget-beleid
PUT    /v1/admin/budget                   – beleid wijzigen (resetperiode in dagen of maanden, anker, aan/uit)
PUT    /v1/admin/budget/rollen/{rol}      – het tokenbudget van een rol zetten
POST   /v1/admin/budget/proef             – wat een beleid zou doen (venster, wie boven budget), zonder op te slaan
GET    /v1/admin/verbruik                 – stand per gebruiker, zwaarste eerst
POST   /v1/admin/users/{id}/verbruik/reset – geef een gebruiker zijn budget terug voor dit venster
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field

from .. import (
    api_tokens,
    connectors,
    plugins,
    berichten as berichten_svc,
    feedback as feedback_svc,
    modelkeuzes,
    profiles,
    registraties,
    users,
    verbruik as verbruik_svc,
    werkplaats,
    werkplaats_store,
)
from ..auth import require_admin
from ..grenzen import INT4_MAX
from ..config import get_settings
from ..llm.litellm_client import build_llm_client
from ..llm_profile import LlmProfile
from ..ratelimit import rate_limited_admin_test
from ..secrets_crypto import SecretsCryptoError, crypto_beschikbaar
from ..user import ROLLEN
from ..annotatie_statistiek import ReviewStatistiek, rapport
from .auth import huidige_beheerder, vergeet_actief

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


async def beheerder_met_2fa(door: str = Depends(huidige_beheerder)) -> str:
    """De beheerder die dit persoonlijk doet: voor beheerhandelingen die iemands naam moeten dragen.

    Een admin-token alleen is niet genoeg: de BFF zet `X-User-Id` uit de sessie. Zo kan een los token
    (de admin-MCP) hier niet bij, en staat er een persoon in het log. Wie dit doet, moet zelf 2FA
    hebben: de BFF toetst dat ook, maar een beheerder zonder 2FA mag er ook hier niet langs.
    """
    uitvoerder = await users.get_user(door)
    if uitvoerder is None or not uitvoerder.totp_enabled:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Koppel eerst zelf 2FA.")
    return uitvoerder.userid


# --- de werkplaats: wat alleen een beheerder mag (ADR-016 §B4) ------------------

class WerkplaatsDelen(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gedeeld: bool


class WerkplaatsBeleid(BaseModel):
    model_config = ConfigDict(extra="forbid")
    analist_mag_maken: bool


@router.put("/werkplaats/onderdelen/{onderdeel_id}/delen", dependencies=[Depends(werkplaats.vereis_aan)])
async def werkplaats_delen(onderdeel_id: str, body: WerkplaatsDelen, door: str = Depends(beheerder_met_2fa)):
    """Een concept delen voor de proef van anderen, of dat terugdraaien."""
    return await werkplaats_store.deel(onderdeel_id, body.gedeeld, door)


@router.post("/werkplaats/onderdelen/{onderdeel_id}/intrekken", dependencies=[Depends(werkplaats.vereis_aan)])
async def werkplaats_intrekken(onderdeel_id: str, door: str = Depends(beheerder_met_2fa)):
    """Een beheerder trekt elk concept in, ook dat van een ander."""
    return await werkplaats_store.trek_in(onderdeel_id, door)


@router.put("/werkplaats/beleid", dependencies=[Depends(werkplaats.vereis_aan)])
async def werkplaats_beleid(body: WerkplaatsBeleid, door: str = Depends(beheerder_met_2fa)):
    """Mogen analisten concepten maken?"""
    return await werkplaats_store.zet_beleid(body.analist_mag_maken, door)


# --- modelkeuzes van Lex (per agentprofiel en per stap) --------------------------

@router.get("/modelkeuzes", response_model=modelkeuzes.Overzicht)
async def lijst_modelkeuzes():
    return await modelkeuzes.overzicht()


@router.put("/modelkeuzes/{sleutel}", response_model=modelkeuzes.Keuze)
async def zet_modelkeuze(sleutel: str, body: modelkeuzes.KeuzeIn, door: str = Depends(beheerder_met_2fa)):
    """Een beheerder mét 2FA uit de sessie, zoals de connectors: de keuze draagt een naam in de audit."""
    return await modelkeuzes.zet(sleutel, body.profiel, door)


@router.get("/modelkeuzes/{sleutel}/audit", response_model=list[modelkeuzes.AuditRegel])
async def modelkeuze_audit(sleutel: str):
    return await modelkeuzes.audit(sleutel)


# --- bronconnectors (ADR-013) -------------------------------------------------

@router.get("/connectors", response_model=list[connectors.Connector])
async def lijst_connectors():
    return await connectors.lijst()


@router.put("/connectors/{naam}", response_model=connectors.Connector)
async def zet_connector(naam: str, body: connectors.ConnectorIn, door: str = Depends(beheerder_met_2fa)):
    """Wie het deed, komt uit de sessie (`X-User-Id`, zoals bij het budget): een beheerder mét 2FA."""
    if naam not in connectors.BEKEND:
        raise HTTPException(status_code=404, detail=f"Onbekende connector: {naam}")
    return await connectors.zet(naam, body.aan, door)


@router.get("/connectors/{naam}/audit", response_model=list[connectors.AuditRegel])
async def connector_audit(naam: str):
    if naam not in connectors.BEKEND:
        raise HTTPException(status_code=404, detail=f"Onbekende connector: {naam}")
    return await connectors.audit(naam)


# --- plugins (plan contenttoets, C4) ---------------------------------------------

@router.get("/plugins", response_model=list[plugins.Plugin])
async def lijst_plugins():
    return await plugins.lijst()


@router.put("/plugins/{naam}", response_model=plugins.Plugin)
async def zet_plugin(naam: str, body: plugins.PluginIn, door: str = Depends(beheerder_met_2fa)):
    """Zoals een connector: een beheerder mét 2FA uit de sessie, en elke wijziging in de audit."""
    if naam not in plugins.BEKEND:
        raise HTTPException(status_code=404, detail=f"Onbekende plugin: {naam}")
    return await plugins.zet(naam, body.aan, door)


@router.get("/plugins/{naam}/audit", response_model=list[plugins.AuditRegel])
async def plugin_audit(naam: str):
    if naam not in plugins.BEKEND:
        raise HTTPException(status_code=404, detail=f"Onbekende plugin: {naam}")
    return await plugins.audit(naam)


# --- modellen ------------------------------------------------------------------

class ProfileIn(BaseModel):
    provider: str | None = Field(default=None, max_length=64)
    model: str | None = Field(default=None, max_length=128)
    api_base: str | None = Field(default=None, max_length=512)
    api_version: str | None = Field(default=None, max_length=64)
    output_strategy: str | None = Field(default=None, max_length=32)
    temperature: float | None = None
    # Write-only: leeg/weggelaten = bestaande key ongewijzigd laten.
    api_key: str | None = Field(default=None, max_length=512)
    is_default: bool | None = None


class ProfileOut(BaseModel):
    name: str
    provider: str
    model: str
    api_base: str
    api_version: str | None = None
    output_strategy: str
    temperature: float
    is_default: bool
    api_key_set: bool
    updated_by: str = ""
    updated: str = ""


class TestResult(BaseModel):
    ok: bool
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    detail: str = ""


def _to_out(p: LlmProfile) -> ProfileOut:
    return ProfileOut(
        name=p.name,
        provider=p.provider,
        model=p.model,
        api_base=p.api_base,
        api_version=p.api_version,
        output_strategy=p.output_strategy,
        temperature=p.temperature,
        is_default=p.is_default,
        api_key_set=bool(p.enc_api_key),
        updated_by=p.updated_by,
        updated=p.updated.isoformat(),
    )


# --- profielen -----------------------------------------------------------------

@router.get("/profiles", response_model=list[ProfileOut])
async def lijst_profielen():
    return [_to_out(p) for p in await profiles.list_profiles()]


@router.get("/profiles/{name}", response_model=ProfileOut)
async def haal_profiel(name: str):
    p = await profiles.get_profile(name)
    if p is None:
        raise HTTPException(status_code=404, detail=f"Onbekend profiel: {name}")
    return _to_out(p)


@router.put("/profiles/{name}", response_model=ProfileOut)
async def upsert_profiel(name: str, body: ProfileIn, admin_id: str = Depends(require_admin)):
    if body.api_key and not crypto_beschikbaar():
        raise HTTPException(
            status_code=400,
            detail="Geen LLM_CONFIG_SECRET geconfigureerd; een API-key kan niet versleuteld worden opgeslagen.",
        )
    try:
        p = await profiles.upsert_profile(
            name,
            updated_by=admin_id,
            provider=body.provider,
            model=body.model,
            api_base=body.api_base,
            api_version=body.api_version,
            output_strategy=body.output_strategy,
            temperature=body.temperature,
            api_key=body.api_key,
            is_default=body.is_default,
        )
    except SecretsCryptoError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return _to_out(p)


@router.delete("/profiles/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def verwijder_profiel(name: str):
    try:
        await profiles.delete_profile(name)
    except profiles.ProfielInGebruik as e:
        raise HTTPException(status_code=409, detail={"fout": "in_gebruik", "melding": str(e),
                                                     "gebruikt_door": e.gebruikt_door}) from e
    except profiles.ProfileError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.post("/profiles/{name}/default", response_model=ProfileOut)
async def maak_default(name: str):
    try:
        p = await profiles.set_default(name)
    except profiles.ProfileError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    return _to_out(p)


@router.post(
    "/profiles/{name}/test",
    response_model=TestResult,
    dependencies=[Depends(rate_limited_admin_test)],
)
async def test_profiel(name: str, admin_id: str = Depends(require_admin)):
    if await profiles.get_profile(name) is None:
        raise HTTPException(status_code=404, detail=f"Onbekend profiel: {name}")
    cfg = None
    try:
        cfg = await profiles.resolve_config(name)
        client = build_llm_client(cfg)
        res = await client.complete(
            system="Je bent een verbindingstest. Antwoord uitsluitend met geldige JSON.",
            user='Geef exact: {"ok": true}',
            schema={"type": "object", "properties": {"ok": {"type": "boolean"}}},
        )
    except SecretsCryptoError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:  # noqa: BLE001 – geef een gesaniteerde melding, lek geen requestdetails
        # De ruwe provider-exceptie kan endpoint-URL's, headers of (delen van) de key
        # bevatten; die hoort in het server-log, niet in de API-respons.
        # Vaste melding, de invoer als velden: de JSON-logvorm escapet ze, dus geen nagemaakte logregels (S5145).
        logger.warning("Verbindingstest profiel mislukt",
                       extra={"profiel": name, "fout_soort": type(e).__name__, "fout": str(e)})
        return TestResult(
            ok=False,
            model=cfg.model if cfg else "",
            detail="Verbinding met de modelprovider mislukt – zie het server-log voor details.",
        )
    # De test doet een echte, betaalde LLM-call. Die hoort in de boekhouding, ook al is hij klein:
    # anders klopt het totaal niet met wat de provider factureert. Hij staat op de admin-identiteit
    # (het tokenlabel), niet op een gebruiker – niemands persoonlijke budget gaat eraan op.
    await verbruik_svc.boek(
        admin_id, bron="verbindingstest", model=res.model,
        invoer=res.tokens_in, uitvoer=res.tokens_out,
        cache_lees=res.cache_read_in, cache_schrijf=res.cache_write_in,
    )
    return TestResult(ok=True, model=res.model, tokens_in=res.tokens_in, tokens_out=res.tokens_out)


# --- gebruikersbeheer ----------------------------------------------------------

class VerbruikRegel(BaseModel):
    """De stand van één gebruiker, voor het beheeroverzicht. `budget` is dat van zijn `rol`."""
    userid: str
    gebruikt: int
    budget: int
    percentage: int
    rol: str
    geblokkeerd: bool
    # De laatste reset door een beheerder in dit venster.
    gereset_op: str | None = None
    gereset_door: str = ""


def _regel(s) -> VerbruikRegel:
    return VerbruikRegel(
        userid=s.userid, gebruikt=s.gebruikt, budget=s.budget, percentage=s.percentage, rol=s.rol,
        geblokkeerd=s.geblokkeerd, gereset_op=s.gereset_op.isoformat() if s.gereset_op else None,
        gereset_door=s.gereset_door,
    )


class UserOut(BaseModel):
    userid: str
    email: str
    role: str
    totp_enabled: bool
    active: bool
    created: str = ""
    updated: str = ""


class UserCreateIn(BaseModel):
    userid: str = Field(max_length=64)
    email: str = Field(max_length=320)
    role: str = Field(default="analist", max_length=16)


class UserPatchIn(BaseModel):
    # Een onbekend veld is een fout en geen no-op: wie hier nog een budget per gebruiker meestuurt,
    # moet dat merken in plaats van een 200 te krijgen terwijl er niets gebeurt.
    model_config = ConfigDict(extra="forbid")

    role: str | None = Field(default=None, max_length=16)
    active: bool | None = None


class UserCreated(UserOut):
    # Het tijdelijke wachtwoord wordt eenmalig teruggegeven (nooit opnieuw op te vragen).
    temp_password: str


class TempPassword(BaseModel):
    userid: str
    temp_password: str


def _user_to_out(u) -> UserOut:
    return UserOut(
        userid=u.userid, email=u.email, role=u.role, totp_enabled=u.totp_enabled, active=u.active,
        created=u.created.isoformat(), updated=u.updated.isoformat(),
    )


@router.get("/users", response_model=list[UserOut])
async def lijst_users():
    return [_user_to_out(u) for u in await users.list_users()]


@router.post("/users", response_model=UserCreated, status_code=status.HTTP_201_CREATED)
async def maak_user(body: UserCreateIn):
    try:
        user, temp = await users.create_user(body.userid, body.email, role=body.role)
    except users.UserError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    out = _user_to_out(user)
    return UserCreated(**out.model_dump(), temp_password=temp)


@router.patch("/users/{userid}", response_model=UserOut)
async def wijzig_user(userid: str, body: UserPatchIn):
    try:
        # Rol + active in één atomaire patch (invariant op de eind-toestand – voorkomt de TOCTOU
        # waarbij twee losse checks de laatste actieve beheerder alsnog laten verdwijnen).
        user = await users.patch_user(userid, role=body.role, active=body.active)
    except users.UserError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    # Deactiveren moet meteen bijten, niet pas als de actief-cache verloopt.
    vergeet_actief(userid)
    return _user_to_out(user)


@router.post("/users/{userid}/reset-password", response_model=TempPassword)
async def reset_user_wachtwoord(userid: str):
    try:
        user, temp = await users.reset_password(userid)
    except users.UserError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    return TempPassword(userid=user.userid, temp_password=temp)


@router.post("/users/{userid}/2fa/reset", status_code=status.HTTP_204_NO_CONTENT)
async def reset_user_2fa(userid: str, door: str = Depends(beheerder_met_2fa)):
    """Haal 2FA van een account dat authenticator én herstelcodes kwijt is."""
    try:
        user = await users.reset_2fa(userid, door=door)
    except users.UserError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    vergeet_actief(user.userid)
    logger.warning(
        "2FA gereset door een beheerder",
        extra={"categorie": "security", "actie": "2fa_reset", "userid": user.userid, "door": door},
    )


@router.post("/users/{userid}/verbruik/reset", response_model=VerbruikRegel)
async def reset_user_verbruik(userid: str, door: str = Depends(beheerder_met_2fa)):
    """Geef een gebruiker zijn volledige budget terug voor de rest van dit venster.

    Wist niets: `verbruik.reset_verbruik` legt het moment vast en de som begint daar.
    """
    user = await users.get_user(userid)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Onbekende gebruiker.")
    await verbruik_svc.reset_verbruik(user.userid, door=door)
    logger.warning(
        "verbruik gereset door een beheerder",
        extra={"categorie": "security", "actie": "verbruik_reset", "userid": user.userid, "door": door},
    )
    return next(_regel(s) for s in await verbruik_svc.standen() if s.userid == user.userid)


@router.delete("/users/{userid}")
async def verwijder_user(userid: str) -> dict[str, list[str]]:
    """Verwijder het account en zijn gesprekken. Het antwoord noemt die gesprekken: hun agent-geheugen staat bij
    graph-qa, en de BFF wist dat daarna (`frontend/app/api/admin/users/[userid]/route.ts`)."""
    try:
        gesprekken = await users.delete_user(userid)
    except users.UserError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    vergeet_actief(userid)
    return {"gesprekken": gesprekken}


# --- tokenbudget ---------------------------------------------------------------
#
# Het beleid staat in de database en niet in de env, zodat een limiet aanpassen geen redeploy
# vraagt. Het `anker` bepaalt vanaf welk moment de vensters lopen: verschuiven verplaatst ieders
# resetdatum in één klap, dus dat kan alleen expliciet. Hoeveel tokens iemand heeft volgt uit zijn rol.
#
# Lezen kan met het admin-token; wijzigen draagt iemands naam (`beheerder_met_2fa` + `budget_audit`).

class RolBudgetOut(BaseModel):
    rol: str
    tokens: int
    updated_by: str = ""
    updated: str | None = None


class BudgetOut(BaseModel):
    periode_dagen: int
    # Groter dan 0: vensters van zoveel kalendermaanden; `periode_dagen` telt dan niet.
    periode_maanden: int = 0
    anker: str
    actief: bool
    updated_by: str = ""
    updated: str = ""
    # Afgeleid, puur voor de UI: wanneer het huidige venster begon en afloopt.
    venster_start: str = ""
    reset_op: str = ""
    # De tijdzone waarin de vensters lopen; de UI rekent een gekozen weekdag en tijd daarin om.
    tijdzone: str = ""
    rollen: list[RolBudgetOut] = []


class BudgetIn(BaseModel):
    periode_dagen: int = Field(ge=1, le=365)
    # Per maand ("elke 1e om 00:00"): kalendermaanden in plaats van dagen. 0 = in dagen.
    periode_maanden: int = Field(default=0, ge=0, le=12)
    actief: bool = True
    # Alleen meesturen om de vensters te herankeren; weglaten laat het anker staan. Zonder tijdzone
    # ("2026-11-23T00:00:00") is het wandkloktijd in de budgettijdzone.
    anker: datetime | None = None


class BudgetProefOut(BaseModel):
    """Wat er gebeurt als dit beleid nu wordt opgeslagen. Er verandert niets."""
    anker: str
    venster_start: str
    reset_op: str
    # Wie in dat venster al op of boven zijn budget zit, de zwaarste verbruiker eerst.
    boven_budget: list[str] = []


class RolBudgetIn(BaseModel):
    # De ondergrens is 1: een budget van 0 begrenst niets (`verbruik._maak_stand`), en wie bij een rol
    # 0 invult bedoelt het tegenovergestelde. De bovengrens is wat de kolom kan dragen.
    tokens: int = Field(ge=1, le=2_000_000_000)


def _rol_to_out(r) -> RolBudgetOut:
    return RolBudgetOut(
        rol=r.rol, tokens=r.tokens, updated_by=r.updated_by,
        updated=r.updated.isoformat() if r.updated else None,
    )


async def _budget_to_out(b) -> BudgetOut:
    return BudgetOut(
        periode_dagen=b.periode_dagen, periode_maanden=b.periode_maanden, anker=b.anker.isoformat(),
        actief=b.actief, updated_by=b.updated_by, updated=b.updated.isoformat(),
        venster_start=verbruik_svc.venster_start(b).isoformat(),
        reset_op=verbruik_svc.venster_einde(b).isoformat(),
        tijdzone=verbruik_svc.tijdzone().key,
        rollen=[_rol_to_out(r) for r in await verbruik_svc.rolbudgetten()],
    )


@router.get("/budget", response_model=BudgetOut)
async def lees_budget():
    return await _budget_to_out(await verbruik_svc.get_beleid())


@router.put("/budget", response_model=BudgetOut)
async def zet_budget(body: BudgetIn, door: str = Depends(beheerder_met_2fa)):
    try:
        beleid = await verbruik_svc.zet_beleid(
            periode_dagen=body.periode_dagen, periode_maanden=body.periode_maanden, actief=body.actief,
            anker=body.anker, actor=door,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    logger.info(
        "budgetbeleid gewijzigd",
        extra={"categorie": "security", "actie": "budget_gewijzigd",
               "periode_dagen": body.periode_dagen, "periode_maanden": body.periode_maanden,
               "actief": body.actief, "door": door},
    )
    return await _budget_to_out(beleid)


@router.post("/budget/proef", response_model=BudgetProefOut)
async def proef_budget(body: BudgetIn):
    """Het beleid zoals het na opslaan zou gelden: het venster en wie daarin boven zijn budget zit.

    Leest alleen, dus het admin-token volstaat (net als `GET /verbruik`, dat dezelfde standen toont).
    """
    beleid, standen = await verbruik_svc.proef_beleid(
        periode_dagen=body.periode_dagen, periode_maanden=body.periode_maanden, actief=body.actief,
        anker=body.anker,
    )
    return BudgetProefOut(
        anker=beleid.anker.isoformat(),
        venster_start=verbruik_svc.venster_start(beleid).isoformat(),
        reset_op=verbruik_svc.venster_einde(beleid).isoformat(),
        boven_budget=[s.userid for s in standen if s.budget > 0 and s.gebruikt >= s.budget],
    )


@router.put("/budget/rollen/{rol}", response_model=RolBudgetOut)
async def zet_rolbudget(rol: str, body: RolBudgetIn, door: str = Depends(beheerder_met_2fa)):
    """Zet het budget van een rol; het geldt meteen voor iedereen met die rol."""
    if rol not in ROLLEN:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Onbekende rol.")
    rolbudget = await verbruik_svc.zet_rolbudget(rol, body.tokens, actor=door)
    logger.info(
        "rolbudget gewijzigd",
        extra={"categorie": "security", "actie": "rolbudget_gewijzigd", "rol": rol, "tokens": body.tokens,
               "door": door},
    )
    return _rol_to_out(rolbudget)


@router.get("/verbruik", response_model=list[VerbruikRegel])
async def lijst_verbruik():
    """Alle gebruikers met hun stand, de zwaarste verbruiker eerst."""
    return [_regel(s) for s in await verbruik_svc.standen()]


# --- zelfregistratie: aanvragen beoordelen -------------------------------------
#
# Het aanvraagformulier staat publiek open (`POST /v1/auth/registratie`); hier beslist de beheerder.
# Een goedkeuring maakt pas dán het account, met de userid die de beheerder bevestigt of corrigeert
# en het wachtwoord dat de aanvrager zelf koos. Een afwijzing VERWIJDERT de aanvraag, zodat het
# e-mailadres en het volgnummer meteen weer vrij zijn; wat ervan overblijft is de security-logregel.
# Het wachtwoord-hash komt nergens in deze responses.

class RegistratieOut(BaseModel):
    id: int
    voornaam: str
    achternaam: str
    email: str
    userid_voorstel: str
    status: str
    reden: str | None = None
    userid: str | None = None
    besloten_door: str | None = None
    besloten_op: str | None = None
    created: str = ""
    updated: str = ""


class RegistratieGoedkeurIn(BaseModel):
    # Leeg/afwezig = het voorstel overnemen.
    userid: str | None = Field(default=None, max_length=64)
    role: str = Field(default="analist", max_length=16)


class RegistratieAfwijzenIn(BaseModel):
    """De reden gaat naar het security-log, niet naar de database – de rij verdwijnt immers."""
    reden: str = Field(default="", max_length=2000)


class RegistratieBulkIn(BaseModel):
    ids: list[int] = Field(default_factory=list, max_length=200)
    role: str = Field(default="analist", max_length=16)


class RegistratieBulkRegel(BaseModel):
    """Uitkomst per aanvraag. Bulk is best-effort: één botsende userid mag de rest niet blokkeren."""
    id: int
    ok: bool
    userid: str = ""
    fout: str = ""


def _registratie_to_out(r) -> RegistratieOut:
    return RegistratieOut(
        id=r.id, voornaam=r.voornaam, achternaam=r.achternaam, email=r.email,
        userid_voorstel=r.userid_voorstel, status=r.status, reden=r.reden, userid=r.userid,
        besloten_door=r.besloten_door,
        besloten_op=r.besloten_op.isoformat() if r.besloten_op else None,
        created=r.created.isoformat(), updated=r.updated.isoformat(),
    )


@router.get("/registraties", response_model=list[RegistratieOut])
async def lijst_registraties(status_filter: str | None = Query(default=None, alias="status")):
    try:
        rijen = await registraties.lijst(status_filter)
    except users.UserError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return [_registratie_to_out(r) for r in rijen]


@router.post("/registraties/{aanvraag_id}/goedkeuren", response_model=UserOut)
async def keur_registratie_goed(
    aanvraag_id: int, body: RegistratieGoedkeurIn, admin_id: str = Depends(require_admin)
):
    try:
        user = await registraties.keur_goed(
            aanvraag_id, userid=body.userid, role=body.role, actor=admin_id
        )
    except users.UserError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    logger.info(
        "registratie goedgekeurd",
        extra={"categorie": "security", "actie": "registratie_goedgekeurd",
               "aanvraag_id": aanvraag_id, "userid": user.userid, "rol": user.role,
               "door": admin_id},
    )
    return _user_to_out(user)


@router.post("/registraties/{aanvraag_id}/afwijzen", status_code=status.HTTP_204_NO_CONTENT)
async def wijs_registratie_af(
    aanvraag_id: int, body: RegistratieAfwijzenIn, admin_id: str = Depends(require_admin)
):
    """Wijs af en verwijder de aanvraag; het e-mailadres en het volgnummer komen meteen vrij."""
    try:
        aanvraag = await registraties.wijs_af(aanvraag_id, reden=body.reden, actor=admin_id)
    except users.UserError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    # De rij bestaat hierna niet meer, dus dit log ís het spoor: wie het was en waarom.
    logger.info(
        "registratie afgewezen en verwijderd",
        extra={"categorie": "security", "actie": "registratie_afgewezen",
               "aanvraag_id": aanvraag_id, "userid": aanvraag.userid_voorstel,
               "reden": aanvraag.reden or "", "door": admin_id},
    )


@router.post("/registraties/goedkeuren", response_model=list[RegistratieBulkRegel])
async def keur_registraties_goed(
    body: RegistratieBulkIn, admin_id: str = Depends(require_admin)
):
    """Meerdere aanvragen achter elkaar goedkeuren met het voorgestelde userid en één rol."""
    regels: list[RegistratieBulkRegel] = []
    for aanvraag_id in body.ids:
        try:
            user = await registraties.keur_goed(aanvraag_id, role=body.role, actor=admin_id)
        except users.UserError as e:
            regels.append(RegistratieBulkRegel(id=aanvraag_id, ok=False, fout=str(e)))
            continue
        regels.append(RegistratieBulkRegel(id=aanvraag_id, ok=True, userid=user.userid))
    logger.info(
        "registraties in bulk beoordeeld",
        extra={"categorie": "security", "actie": "registratie_goedgekeurd_bulk",
               "aantal": len(regels), "geslaagd": sum(1 for r in regels if r.ok),
               "door": admin_id},
    )
    return regels


@router.delete("/registraties/{aanvraag_id}", status_code=status.HTTP_204_NO_CONTENT)
async def verwijder_registratie(aanvraag_id: int, admin_id: str = Depends(require_admin)):
    """Ruim een goedgekeurde aanvraag op uit het archief (afwijzen verwijdert zelf al)."""
    try:
        await registraties.verwijder(aanvraag_id)
    except users.UserError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    logger.info(
        "registratie verwijderd",
        extra={"categorie": "security", "actie": "registratie_verwijderd",
               "aanvraag_id": aanvraag_id, "door": admin_id},
    )


# --- genereerbare API-tokens ---------------------------------------------------

class ApiTokenOut(BaseModel):
    id: str
    label: str = ""
    token_prefix: str = ""
    scope: str = "admin"
    active: bool = True
    created_by: str = ""
    created: str = ""
    last_used: str | None = None
    userid: str | None = None
    verloopt: str | None = None


class ApiTokenCreateIn(BaseModel):
    label: str = Field(default="", max_length=128)
    # Met een account wordt het een accounttoken (inloggen als dat account), anders een admin-token.
    userid: str | None = Field(default=None, min_length=1, max_length=64)


class ApiTokenCreated(ApiTokenOut):
    # Het volledige token wordt EENMALIG teruggegeven en is daarna niet meer op te vragen.
    token: str


def _token_to_out(t: dict) -> ApiTokenOut:
    return ApiTokenOut(
        id=t["id"], label=t["label"], token_prefix=t["token_prefix"], scope=t["scope"],
        active=t["active"], created_by=t["created_by"],
        created=t["created"].isoformat(),
        last_used=t["last_used"].isoformat() if t["last_used"] is not None else None,
        userid=t["userid"],
        verloopt=t["verloopt"].isoformat() if t["verloopt"] is not None else None,
    )


@router.get("/api-tokens", response_model=list[ApiTokenOut])
async def lijst_api_tokens():
    """Overzicht van genereerbare API-tokens – nooit de hash of het volledige token, alleen het prefix."""
    return [_token_to_out(t) for t in await api_tokens.list_tokens()]


@router.post("/api-tokens", response_model=ApiTokenCreated, status_code=status.HTTP_201_CREATED)
async def maak_api_token(body: ApiTokenCreateIn, admin_id: str = Depends(require_admin)):
    if body.userid is None:
        record, plaintext = await api_tokens.create(body.label, created_by=admin_id)
    else:
        # Een token dat op deze straat niets opent zou alleen suggereren dat het werkt.
        if not get_settings().api_token_login:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                                detail="Inloggen met een accounttoken staat op deze omgeving uit.")
        try:
            record, plaintext = await api_tokens.create_gebruiker(body.label, body.userid, created_by=admin_id)
        except api_tokens.ApiTokenError as e:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)) from e
    logger.info("API-token aangemaakt", extra={
        "categorie": "security", "token_id": record["id"], "label": record["label"], "door": admin_id,
        "voor": record["userid"],
    })
    return ApiTokenCreated(**_token_to_out(record).model_dump(), token=plaintext)


@router.delete("/api-tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
async def trek_api_token_in(token_id: str, admin_id: str = Depends(require_admin)):
    try:
        await api_tokens.revoke(token_id)
    except api_tokens.ApiTokenError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    logger.info("API-token ingetrokken", extra={
        "categorie": "security", "token_id": token_id, "door": admin_id,
    })


# --- berichtensysteem ---------------------------------------------------------

class AdminBerichtOut(BaseModel):
    id: int
    titel: str
    inhoud: str
    type: str
    versie: str | None = None
    gepubliceerd: bool
    gepubliceerd_op: str | None = None
    aangemaakt_door: str = ""
    created: str = ""
    updated: str = ""


class BerichtAanmakenIn(BaseModel):
    titel: str = Field(max_length=256)
    inhoud: str = Field(max_length=10000)
    type: Literal["info", "update", "waarschuwing", "kritiek"] = "info"
    versie: str | None = Field(default=None, max_length=32)


class BerichtPublicatieIn(BaseModel):
    gepubliceerd: bool


def _bericht_out(row: dict) -> AdminBerichtOut:
    gp_op = row.get("gepubliceerd_op")
    return AdminBerichtOut(
        id=row["id"],
        titel=row["titel"],
        inhoud=row["inhoud"],
        type=row["type"],
        versie=row.get("versie"),
        gepubliceerd=bool(row["gepubliceerd"]),
        gepubliceerd_op=gp_op.isoformat() if gp_op else None,
        aangemaakt_door=row.get("aangemaakt_door", ""),
        created=row["created"].isoformat() if row.get("created") else "",
        updated=row["updated"].isoformat() if row.get("updated") else "",
    )


class AdminBerichtenPaginaOut(BaseModel):
    items: list[AdminBerichtOut]
    totaal: int
    pagina: int
    per_pagina: int


@router.get("/berichten", response_model=AdminBerichtenPaginaOut)
async def lijst_berichten(
    pagina: int = Query(default=1, ge=1, le=INT4_MAX),
    # Default ruim gehouden (i.t.t. de 20 van de analist-route): tools/wetsanalyse-admin-mcp
    # roept dit endpoint ongepagineerd aan voor de "release notes schrijven"-workflow en
    # heeft geen offset/limit-parameter om verder te bladeren – een kleinere default zou
    # oudere berichten stil onbereikbaar maken voor die tool.
    per_pagina: int = Query(default=100, ge=1, le=500),
):
    offset = (pagina - 1) * per_pagina
    rows, totaal = await asyncio.gather(
        berichten_svc.list_alle_berichten(offset=offset, limit=per_pagina),
        berichten_svc.list_alle_berichten_totaal(),
    )
    return AdminBerichtenPaginaOut(
        items=[_bericht_out(r) for r in rows],
        totaal=totaal,
        pagina=pagina,
        per_pagina=per_pagina,
    )


@router.post("/berichten", response_model=AdminBerichtOut, status_code=status.HTTP_201_CREATED)
async def maak_bericht(body: BerichtAanmakenIn, admin_id: str = Depends(require_admin)):
    row = await berichten_svc.maak_bericht(
        body.titel, body.inhoud, body.type, body.versie, admin_id
    )
    return _bericht_out(row)


@router.put("/berichten/{bericht_id}", response_model=AdminBerichtOut)
async def bewerk_bericht(bericht_id: int, body: BerichtAanmakenIn):
    try:
        row = await berichten_svc.update_bericht(bericht_id, body.titel, body.inhoud, body.type, body.versie)
    except berichten_svc.BerichtError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _bericht_out(row)


@router.patch("/berichten/{bericht_id}/publicatie", response_model=AdminBerichtOut)
async def zet_publicatie(bericht_id: int, body: BerichtPublicatieIn):
    try:
        row = await berichten_svc.set_gepubliceerd(bericht_id, body.gepubliceerd)
    except berichten_svc.BerichtError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _bericht_out(row)


@router.delete("/berichten/{bericht_id}", status_code=status.HTTP_204_NO_CONTENT)
async def verwijder_bericht(bericht_id: int):
    try:
        await berichten_svc.verwijder_bericht(bericht_id)
    except berichten_svc.BerichtError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- gebruikersfeedback --------------------------------------------------------

class FeedbackAdminOut(BaseModel):
    id: int
    client_id: str
    userid: str
    categorie: str
    tekst: str
    pagina: str | None = None
    created: str


class OngelezenFeedbackOut(BaseModel):
    aantal: int


class MarkeerGezienIn(BaseModel):
    tot: datetime | None = None


class FeedbackAdminPaginaOut(BaseModel):
    items: list[FeedbackAdminOut]
    totaal: int


@router.delete("/feedback/{feedback_id}", status_code=status.HTTP_204_NO_CONTENT)
async def verwijder_feedback(feedback_id: int):
    try:
        await feedback_svc.verwijder_feedback(feedback_id)
    except feedback_svc.FeedbackError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/feedback/ongelezen-aantal", response_model=OngelezenFeedbackOut)
async def get_ongelezen_feedback_aantal(userid: str = Depends(huidige_beheerder)):
    aantal = await feedback_svc.ongelezen_feedback_aantal(userid)
    return OngelezenFeedbackOut(aantal=aantal)


@router.post("/feedback/markeer-gezien", status_code=status.HTTP_204_NO_CONTENT)
async def post_markeer_feedback_gezien(
    body: MarkeerGezienIn = MarkeerGezienIn(),  # noqa: B008 – een lege body is geldig; de instantie wordt alleen gelezen
    userid: str = Depends(huidige_beheerder),
):
    await feedback_svc.markeer_feedback_gezien(userid, tot=body.tot)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/feedback", response_model=FeedbackAdminPaginaOut)
async def get_feedback(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    rows, totaal = await asyncio.gather(
        feedback_svc.lijst_feedback(offset=offset, limit=limit),
        feedback_svc.lijst_feedback_totaal(),
    )
    items = [
        FeedbackAdminOut(
            **{k: v for k, v in row.items() if k != "created"},
            created=row["created"].isoformat(),
        )
        for row in rows
    ]
    return FeedbackAdminPaginaOut(items=items, totaal=totaal)


@router.get("/annotatie-statistiek", response_model=ReviewStatistiek)
async def get_annotatie_statistiek(limit: int = Query(1000, ge=1, le=5000)):
    """Wat juristen met de voorstellen van de agent deden, over de `limit` laatst gewijzigde lagen.

    Achter het admin-token omdat het een meting van de agent is, geen terugkoppeling aan één
    jurist. Aggregeren gebeurt in Python en niet in SQL: de elementen staan als JSON, en de suite
    draait op SQLite terwijl productie Postgres is – een JSON-`GROUP BY` breekt op één van de twee.
    """
    from .. import annotatie_v2_store

    lagen, elementen = await annotatie_v2_store.elementen_van_recente_lagen(limit)
    return rapport(elementen, lagen=lagen)


class PrullenbakLegenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Eén item (ook binnen de bewaartermijn), of zonder id alles wat langer dan de termijn ligt; `alles` leegt alles.
    id: str | None = Field(default=None, max_length=64)
    alles: bool = False


@router.get("/annotatie/prullenbak")
async def get_annotatie_prullenbak() -> dict:
    """De verwijderde annotaties, nieuwste eerst, met `over_termijn` voor wat langer dan de bewaartermijn ligt."""
    from .. import annotatie_prullenbak
    return {"bewaartermijn_dagen": get_settings().annotatie_prullenbak_dagen, "items": await annotatie_prullenbak.lijst()}


@router.post("/annotatie/prullenbak/legen")
async def post_annotatie_prullenbak_legen(body: PrullenbakLegenIn, admin_id: str = Depends(require_admin)) -> dict:
    """Definitief verwijderen uit de prullenbak: de enige weg, en een beheeractie. Staat in de annotatie-audit."""
    from .. import annotatie_prullenbak
    return await annotatie_prullenbak.legen(admin_id, body.id, body.alles)


@router.get("/annotatie/graafcontrole")
async def graafcontrole(shacl: bool = Query(True, description="Ook SHACL per laag (duurder)")) -> dict:
    """Klopt de annotatiegraaf met Postgres, en is hij netjes opgebouwd? Alleen lezend.

    Consistentie (register, revisies, verweesde graphs), bouw (opgehaalde graph isomorf met
    `bouw_graaf` uit de Postgres-stand), SHACL per niveau en de invarianten voor schone wettekst.
    Een onbereikbare graaf levert `graaf_beschikbaar: false` en `in_orde: null`, nooit "in orde".
    """
    from ..graafcontrole import controleer

    return await controleer(shacl=shacl)
