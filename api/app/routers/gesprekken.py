"""
De gesprekken-resource (gemount onder /v1/gesprekken): de persistente chatgeschiedenis van de werkplek.

**Per-gebruiker gescopet** – anders dan het client-gescopete annotatie-domein. De identiteit komt uit
de vertrouwde `X-User-Id`-header die de BFF uit de ingelogde sessie zet (`huidige_userid`, hergebruikt
uit de auth-router); de router zit achter de client-bearer (`require_client`), zoals de auth-router.
404 (niet 403) bij andermans gesprek, zodat het bestaan niet lekt.

POST   /v1/gesprekken                       – nieuw gesprek
GET    /v1/gesprekken?limit=&offset=&werkgebied_id=&ouder_id=&gearchiveerd=&q=
                                            – eigen gesprekken (samenvatting, nieuwste eerst);
                                              `q` zoekt in de titel en de tekst van de berichten
GET    /v1/gesprekken/{id}                  – volledig gesprek (met berichten)
GET    /v1/gesprekken/{id}/contextopbouw    – de contextopbouw van de deelgesprekken (de boom, alleen lezen)
POST   /v1/gesprekken/{id}/berichten        – bericht toevoegen
PATCH  /v1/gesprekken/{id}                  – titel, werkgebied (koppelen/loskoppelen), archief
GET    /v1/gesprekken/{id}/runs/{run_id}/toetsbesluiten
                                            – de besluiten over een contenttoets in het bericht van die run (C7)
PUT    /v1/gesprekken/{id}/runs/{run_id}/toetsbesluiten/{nr}
                                            – het besluit over één bevinding; leeg wist het
DELETE /v1/gesprekken/{id}                  – verwijder eigen gesprek

Opruimen per groep (instellingen → Gesprekken; `recent` of `archief`, zie `GesprekGroep`):
GET    /v1/gesprekken/telling                – aantal per groep
GET    /v1/gesprekken/groep/{groep}          – de ids in een groep
POST   /v1/gesprekken/verwijderen            – {groep, ids}: wist de eigen ids die nog in de groep staan
POST   /v1/gesprekken/archiveren             – {groep, ids}: archiveert ze
"""
from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..agent_toegang import AGENT_CLIENT
from ..auth import huidige_client, require_client
from ..deps import get_gesprek_store
from ..gesprek_contracts import (
    Bericht, BerichtInvoer, ContextopbouwBoom, Gesprek, GesprekCreate, GesprekGroep, GesprekIds, GesprekkenBulk,
    GesprekkenBulkUitkomst, GesprekPatch, GesprekSamenvatting, GesprekTelling, Rol, Toetsbesluit, ToetsbesluitInvoer,
)
from ..gesprek_store import GesprekStore
from ..grenzen import INT4_MAX
from .. import artefact_versies, werkgebied_store
from .auth import actieve_userid

logger = logging.getLogger("wetsanalyse.gesprekken")

router = APIRouter(prefix="/gesprekken", tags=["gesprekken"], dependencies=[Depends(require_client)])


async def _gesprek_or_404(store: GesprekStore, gesprek_id: str, user_id: str) -> Gesprek:
    """Laadt het gesprek en dwingt eigenaarschap af. 404 (niet 403) bij mismatch – lekt niet."""
    gesprek = await store.laad_gesprek(gesprek_id)
    if gesprek is None or gesprek.user_id != user_id:
        raise HTTPException(status_code=404, detail=f"Onbekend gesprek: {gesprek_id}")
    return gesprek


async def _eigen_gesprek_of_404(store: GesprekStore, gesprek_id: str, user_id: str) -> None:
    """Zelfde controle, zonder de berichten te laden: voor schrijfroutes, die elke beurt langskomen."""
    if await store.eigenaar_van(gesprek_id) != user_id:
        raise HTTPException(status_code=404, detail=f"Onbekend gesprek: {gesprek_id}")


async def _bestaand_werkgebied(werkgebied_id: str) -> None:
    """Werkgebieden zijn gedeeld, dus bestaan is genoeg; een gearchiveerd werkgebied telt niet."""
    if werkgebied_id:
        await werkgebied_store.haal(werkgebied_id)


async def _geldige_ouder(store: GesprekStore, req: GesprekCreate, user_id: str):
    """Een deelgesprek (ADR-012, ADR-016 §A3) hangt onder een eigen gesprek in hetzelfde werkgebied (of allebei los),
    één niveau diep. De delegatie hoort dan bij die ouder. Een ouder van een ander geeft 404, zoals elk vreemd gesprek."""
    if not req.ouder_id:
        if req.delegatie_id or req.profiel:
            raise HTTPException(422, {"fout": "delegatie_zonder_ouder",
                                      "melding": "Een delegatie hoort bij het gesprek dat haar startte."})
        return None
    ouder = await store.laad_gesprek(req.ouder_id)
    if ouder is None or ouder.user_id != user_id:
        raise HTTPException(404, f"Onbekend gesprek: {req.ouder_id}")
    if ouder.werkgebied_id != req.werkgebied_id:
        raise HTTPException(409, {"fout": "ander_werkgebied",
                                  "melding": "Een deelgesprek hoort bij het werkgebied van zijn ouder."})
    if ouder.ouder_id:
        raise HTTPException(409, {"fout": "te_diep", "melding": "Een deelgesprek heeft zelf geen deelgesprekken."})
    if req.delegatie_id:
        from .. import delegatie_store
        delegatie = await delegatie_store.haal(req.delegatie_id)
        if delegatie.user_id != user_id:
            raise HTTPException(404, f"Onbekende delegatie: {req.delegatie_id}")
        if delegatie.gesprek_id != req.ouder_id:
            raise HTTPException(409, {"fout": "andere_delegatie",
                                      "melding": "De delegatie hoort bij een ander gesprek."})
        return delegatie
    return None


def _agent_mag_alleen_een_deelgesprek(req: GesprekCreate, delegatie) -> None:
    """Het agent-token (graph-qa) maakt alleen het deelgesprek van een delegatie die loopt (ADR-012, ADR-016 §A5), voor
    de gebruiker van die delegatie. Een los gesprek, of een gesprek onder een afgeronde of verweesde delegatie, maakt
    alleen de webapp: anders kan het agent-token namens elke `X-User-Id` gesprekken aanmaken."""
    if huidige_client.get() != AGENT_CLIENT:
        return
    if not (req.ouder_id and req.delegatie_id) or delegatie is None:
        raise HTTPException(403, {"fout": "alleen_deelgesprek",
                                  "melding": "Lex maakt alleen een deelgesprek van een delegatie."})
    if delegatie.status != "loopt":
        raise HTTPException(409, {"fout": "delegatie_afgerond", "melding": "De delegatie loopt niet meer."})


@router.post("", status_code=status.HTTP_201_CREATED, response_model=Gesprek)
async def maak_gesprek(
    req: GesprekCreate,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    await _bestaand_werkgebied(req.werkgebied_id)
    _agent_mag_alleen_een_deelgesprek(req, await _geldige_ouder(store, req, user_id))
    gesprek = Gesprek(id=uuid.uuid4().hex[:16], user_id=user_id, titel=req.titel,
                      werkgebied_id=req.werkgebied_id, ouder_id=req.ouder_id, delegatie_id=req.delegatie_id,
                      profiel=req.profiel)
    await store.maak_gesprek(gesprek)
    return await store.laad_gesprek(gesprek.id)


@router.get("", response_model=list[GesprekSamenvatting])
async def lijst_gesprekken(
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0, le=INT4_MAX),
    werkgebied_id: str | None = Query(None, description='Leeg ("") = alleen losse gesprekken.'),
    ouder_id: str | None = Query(None, max_length=64, description='De deelgesprekken van één gesprek; "" = alleen gesprekken zonder ouder.'),
    gearchiveerd: bool | None = Query(None, description="Weglaten = actief én gearchiveerd."),
    q: str = Query("", max_length=200, description="Zoek in de titel en de tekst van de berichten."),
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    return await store.lijst_samenvattingen(user_id, limit, offset, werkgebied_id, gearchiveerd, zoek=q,
                                            ouder_id=ouder_id)


# ── Opruimen per groep ───────────────────────────────────────────────────────────────────────────
# Vóór `/{gesprek_id}`: anders leest FastAPI `telling` als een gespreks-id. Het agent-token komt hier niet
# (`agent_toegang.TOEGESTAAN`): opruimen is een handeling van de gebruiker zelf.

@router.get("/telling", response_model=GesprekTelling)
async def telling_gesprekken(
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    return await store.telling(user_id)


@router.get("/groep/{groep}", response_model=GesprekIds)
async def ids_in_groep(
    groep: GesprekGroep,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    return GesprekIds(ids=await store.ids_in_groep(user_id, groep))


@router.post("/verwijderen", response_model=GesprekkenBulkUitkomst)
async def verwijder_gesprekken(
    req: GesprekkenBulk,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    weg = await store.verwijder_gesprekken(user_id, req.groep, req.ids)
    # Geen titels in de log (AVG): de groep en het aantal zijn genoeg om het terug te vinden.
    logger.info("gesprekken verwijderd", extra={"categorie": "functioneel", "groep": req.groep,
                                                "aantal": len(weg), "gevraagd": len(req.ids)})
    return GesprekkenBulkUitkomst(aantal=len(weg), ids=weg)


@router.post("/archiveren", response_model=GesprekkenBulkUitkomst)
async def archiveer_gesprekken(
    req: GesprekkenBulk,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    if req.groep != "recent":
        raise HTTPException(422, {"fout": "al_gearchiveerd", "melding": "Alleen de recente gesprekken gaan naar het archief."})
    gedaan = await store.archiveer_gesprekken(user_id, req.groep, req.ids)
    logger.info("gesprekken gearchiveerd", extra={"categorie": "functioneel", "groep": req.groep,
                                                  "aantal": len(gedaan), "gevraagd": len(req.ids)})
    return GesprekkenBulkUitkomst(aantal=len(gedaan), ids=gedaan)


@router.get("/{gesprek_id}", response_model=Gesprek)
async def haal_gesprek(
    gesprek_id: str,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    return await _gesprek_or_404(store, gesprek_id, user_id)


@router.get("/{gesprek_id}/contextopbouw", response_model=ContextopbouwBoom)
async def contextopbouw_van_kinderen(
    gesprek_id: str,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    """De boom van de contextweergave: per deelgesprek de contextopbouw van zijn beurten. De eigen contextopbouw van
    het gesprek staat op zijn berichten (`GET /{id}`); hier staat alleen wat eronder hangt. Voor iedereen hetzelfde,
    zonder rolfilter; andermans gesprek geeft 404, en andermans deelgesprekken tellen niet mee."""
    await _eigen_gesprek_of_404(store, gesprek_id, user_id)
    return ContextopbouwBoom(gesprek_id=gesprek_id,
                             kinderen=await store.contextopbouw_van_kinderen(gesprek_id, user_id))


@router.post("/{gesprek_id}/berichten", status_code=status.HTTP_201_CREATED, response_model=Bericht)
async def voeg_bericht_toe(
    gesprek_id: str,
    req: BerichtInvoer,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    if req.rol == Rol.user and huidige_client.get() == AGENT_CLIENT:
        # Een bericht van de jurist schrijft alleen de werkplek. Wat graph-qa zelf in een gesprek zet (de opdracht aan
        # een subagent, de antwoorden die het doorgaf), is een bericht van Lex.
        raise HTTPException(status.HTTP_403_FORBIDDEN, {"fout": "rol_niet_toegestaan",
                                                        "melding": "Deze client schrijft geen bericht van de gebruiker."})
    await _eigen_gesprek_of_404(store, gesprek_id, user_id)
    if req.rol == Rol.assistant and req.artefact and req.run_id:
        # De versie van het artefact bij deze beurt (`artefact_versies`): een gemak, nooit een voorwaarde.
        try:
            versie = await artefact_versies.leg_vast(gesprek_id, req.run_id, req.artefact.model_dump())
        except Exception:  # noqa: BLE001
            logger.warning("artefact: geen momentopname", extra={"categorie": "technisch"}, exc_info=True)
            versie = None
        if versie:
            req.artefact.ref = {**req.artefact.ref, "versie": versie}
    return await store.voeg_bericht_toe(gesprek_id, req)


@router.get("/{gesprek_id}/runs/{run_id}/toetsbesluiten", response_model=list[Toetsbesluit])
async def lees_toetsbesluiten(
    gesprek_id: str,
    run_id: str,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    """De besluiten over de bevindingen van de contenttoets in het bericht van deze run (plan contenttoets, C7)."""
    await _eigen_gesprek_of_404(store, gesprek_id, user_id)
    return await store.toetsbesluiten(gesprek_id, run_id)


@router.put("/{gesprek_id}/runs/{run_id}/toetsbesluiten/{nr}", response_model=list[Toetsbesluit])
async def zet_toetsbesluit(
    gesprek_id: str,
    run_id: str,
    nr: int,
    req: ToetsbesluitInvoer,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    """Het oordeel over één bevinding: eens of oneens met Lex, en het voorstel overgenomen, aangepast of afgewezen.
    Lex stelt voor, de mens beslist: graph-qa zet hier niets (403)."""
    if huidige_client.get() == AGENT_CLIENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, {"fout": "besluit_van_de_mens",
                                                        "melding": "Een besluit over een contenttoets neemt de gebruiker."})
    await _eigen_gesprek_of_404(store, gesprek_id, user_id)
    return await store.zet_toetsbesluit(gesprek_id, run_id, nr, req, user_id)


@router.patch("/{gesprek_id}", response_model=Gesprek)
async def wijzig_gesprek(
    gesprek_id: str,
    req: GesprekPatch,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    await _eigen_gesprek_of_404(store, gesprek_id, user_id)
    if req.werkgebied_id:
        await _bestaand_werkgebied(req.werkgebied_id)
    await store.wijzig_gesprek(gesprek_id, titel=req.titel, werkgebied_id=req.werkgebied_id,
                               gearchiveerd=req.gearchiveerd, connectors=req.connectors,
                               connectors_zetten="connectors" in req.model_fields_set,
                               plugins=req.plugins, plugins_zetten="plugins" in req.model_fields_set)
    return await store.laad_gesprek(gesprek_id)


@router.delete("/{gesprek_id}", status_code=status.HTTP_204_NO_CONTENT)
async def verwijder_gesprek(
    gesprek_id: str,
    user_id: str = Depends(actieve_userid),
    store: GesprekStore = Depends(get_gesprek_store),
):
    await _eigen_gesprek_of_404(store, gesprek_id, user_id)
    await store.verwijder_gesprek(gesprek_id)
