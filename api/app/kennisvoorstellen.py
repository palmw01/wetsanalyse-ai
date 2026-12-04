"""Kennisvoorstellen: van de contenttoets naar de kennis van Lex (plan docs/architectuur/plan-contenttoets-bronnen.md).

Zegt de contenttoets bij een bewering *niet in de bron*, en houdt de redacteur haar aan op grond van beleid, dan kiest
hij *Behouden op beleid* en wijst hij de bron aan (P2). Dat besluit maakt een **kennisvoorstel**: een eigen object hier,
los van het gesprek, met een append-only audit (P3). Lex stelt niets voor: de routes staan niet in
`agent_toegang.TOEGESTAAN`. De toets zelf blijft in het gesprek; het besluit staat er als
toetsbesluit met `oordeel: behouden` en `voorstel_id`.

- **Wie voorstelt, beslist niet** (P4): iedere gebruiker stelt voor, een beheerder met 2FA beslist, en nooit iemand die
  het voorstel mee indiende (403 `vier_ogen`).
- **Eén voorstel per bron** zolang het open is: dezelfde regeling (het BWB-id, of de titel) of hetzelfde document krijgt
  er een herkomst bij. Zo ziet de beoordelaar hoe vaak de praktijk de bron mist.
- **Alleen het citaat** van de bewering gaat mee, nooit de content (privacy). Indienen is de vrijgave voor beoordeling;
  het staat in de audit.
- **Een gepubliceerde regeling** (T1, optie B) is een importverzoek: de beheerder zet het BWB-id op de importlijst (een
  PR op `tools/bwb-import/app/regelingen.txt`) en legt de link vast; het voorstel heet dan *opgenomen in de graaf*.

Achter de proefvlag `DOCUMENTEN` (de kennisbank waar het heen gaat); de knop staat alleen in het paneel van de
contenttoets, en dat bestaat alleen met de proefvlag `CONTENTTOETS`. Stijl D: router en store in één bestand.
"""
from __future__ import annotations

import re
import uuid
from typing import Annotated, Any, Literal

from bronmodel.contenttoets import BEHOUDEN, OPEN_STATUSSEN
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import delete, insert, select, update

from . import db
from .auth import require_admin, require_client
from .documenten import AAN, vereis_aan
from .gesprek_store import _contenttoets_van
from .routers.admin import beheerder_met_2fa
from .routers.auth import actieve_userid

router = APIRouter(prefix="/kennisvoorstellen", tags=["kennisvoorstellen"], dependencies=[Depends(require_client), *AAN])
admin_router = APIRouter(prefix="/admin/kennisvoorstellen", tags=["admin"],
                         dependencies=[Depends(require_admin), Depends(vereis_aan)])

#: Een BWB-id, los of in een link naar wetten.overheid.nl.
BWB = re.compile(r"\b(BWBR\d{7})\b", re.IGNORECASE)
#: Een link die de beheerder vastlegt (de PR op de importlijst): https, geen spaties.
LINK = re.compile(r"^https://\S{4,500}$")

Tekst = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


def _fout(status: int, melding: str, code: str, **extra) -> HTTPException:
    return HTTPException(status, {"fout": code, "melding": melding, **extra})


# --- contracten ---------------------------------------------------------------------------------------------------

class Herkomst(BaseModel):
    """Welke bevinding van welke toets: het bericht van de run in een eigen gesprek."""
    model_config = ConfigDict(extra="forbid")
    gesprek_id: str = Field(min_length=1, max_length=64)
    run_id: str = Field(min_length=1, max_length=128)
    nr: int = Field(ge=1, le=10_000)


class RegelingBron(BaseModel):
    """Een gepubliceerde regeling: een BWB-id, een link naar wetten.overheid.nl of een citeertitel (één is genoeg)."""
    model_config = ConfigDict(extra="forbid")
    soort: Literal["regeling"] = "regeling"
    bwb_id: Annotated[str, StringConstraints(strip_whitespace=True, max_length=16)] = ""
    url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""
    citeertitel: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""

    @model_validator(mode="after")
    def _iets(self):
        if not (self.bwb_id or self.url or self.citeertitel):
            raise ValueError("Noem de regeling: een BWB-id, een link of de citeertitel.")
        if self.bwb_id and not BWB.fullmatch(self.bwb_id):
            raise ValueError("Een BWB-id heeft de vorm BWBR0024096.")
        if self.url and not self.url.startswith(("https://", "http://")):
            raise ValueError("Een link begint met https://.")
        return self


class Indienen(BaseModel):
    model_config = ConfigDict(extra="forbid")
    herkomst: Herkomst
    bron: RegelingBron
    #: Welke regel staat daar, en waarom geldt hij.
    toelichting: Tekst = ""
    #: De indiener verklaart dat de bron aan de eisen voldoet en geeft haar vrij voor beoordeling.
    vrijgave: bool

    @model_validator(mode="after")
    def _vrijgave(self):
        if not self.vrijgave:
            raise ValueError("Een voorstel geef je vrij voor beoordeling.")
        return self


class Besluit(BaseModel):
    """Het besluit van de beheerder. `opgenomen` vraagt bij een regeling de link naar de PR op de importlijst;
    `afgewezen` een reden."""
    model_config = ConfigDict(extra="forbid")
    besluit: Literal["in_behandeling", "opgenomen", "afgewezen"]
    reden: Tekst = ""
    link: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


# --- de bron ------------------------------------------------------------------------------------------------------

def _normaal(tekst: str) -> str:
    return re.sub(r"\s+", " ", tekst).strip().lower()


def regeling_van(bron: RegelingBron) -> tuple[dict[str, str], str, str]:
    """De gegevens van een regeling, de sleutel om samen te voegen en de titel. Het BWB-id komt uit het veld of de link;
    zonder BWB-id is de citeertitel de sleutel."""
    gevonden = BWB.search(bron.bwb_id) or BWB.search(bron.url)
    bwb_id = gevonden.group(1).upper() if gevonden else ""
    gegevens = {"bwb_id": bwb_id, "url": bron.url, "citeertitel": bron.citeertitel}
    sleutel = f"bwb:{bwb_id}" if bwb_id else f"titel:{_normaal(bron.citeertitel or bron.url)}"
    titel = bron.citeertitel or bwb_id or bron.url
    if bron.citeertitel and bwb_id:
        titel = f"{bron.citeertitel} ({bwb_id})"
    return gegevens, sleutel[:320], titel[:300]


# --- lezen --------------------------------------------------------------------------------------------------------

def _herkomst_dict(r) -> dict[str, Any]:
    return {"gesprek_id": r["gesprek_id"], "run_id": r["run_id"], "nr": r["nr"], "citaat": r["citaat"],
            "oordeel": r["oordeel"], "peildatum": r["peildatum"], "toelichting": r["toelichting"],
            "passage": r["passage"], "door": r["door"], "op": db.aware(r["op"]).isoformat()}


def _voorstel(rij, herkomst: list, *, alleen_van: str | None = None) -> dict[str, Any]:
    """Het voorstel zoals de api het toont. `alleen_van`: de herkomst van één gebruiker (zijn eigen gesprekken), met het
    totaal erbij; zonder alleen_van alles (de beheerder, na de vrijgave)."""
    eigen = [h for h in herkomst if alleen_van is None or h["door"] == alleen_van]
    return {
        "id": rij["id"], "bronsoort": rij["bronsoort"], "status": rij["status"], "titel": rij["titel"],
        "gegevens": rij["gegevens"] or {}, "besluit": rij["besluit"],
        "ingediend_door": rij["ingediend_door"], "ingediend_op": db.aware(rij["ingediend_op"]).isoformat(),
        "bijgewerkt_op": db.aware(rij["bijgewerkt_op"]).isoformat(),
        "indieners": sorted({h["door"] for h in herkomst} | {rij["ingediend_door"]}),
        "aantal_toetsen": len(herkomst),
        "herkomst": [_herkomst_dict(h) for h in eigen],
    }


async def _herkomst_van(conn, ids: list[str]) -> dict[str, list]:
    if not ids:
        return {}
    h = db.kennisvoorstel_herkomst.c
    rijen = (await conn.execute(select(db.kennisvoorstel_herkomst).where(h.voorstel_id.in_(ids))
                                .order_by(h.op, h.id))).mappings().all()
    uit: dict[str, list] = {i: [] for i in ids}
    for r in rijen:
        uit[r["voorstel_id"]].append(r)
    return uit


async def _rij(conn, voorstel_id: str, *, slot: bool = False):
    q = select(db.kennisvoorstellen).where(db.kennisvoorstellen.c.id == voorstel_id)
    rij = (await conn.execute(q.with_for_update() if slot else q)).mappings().first()
    if rij is None:
        raise _fout(404, "Onbekend voorstel.", "onbekend")
    return rij


async def _audit(conn, voorstel_id: str, actie: str, door: str, **details) -> None:
    await conn.execute(insert(db.kennisvoorstel_audit).values(voorstel_id=voorstel_id, actie=actie, door=door,
                                                               details=details, tijdstip=db.utcnow()))


async def mijn(userid: str, *, gesprek_id: str | None = None, run_id: str | None = None) -> list[dict[str, Any]]:
    """De voorstellen waar deze gebruiker een herkomst in heeft, nieuwste eerst; met een gesprek en run alleen die van
    die toets (het paneel van de contenttoets)."""
    h = db.kennisvoorstel_herkomst.c
    q = select(h.voorstel_id).where(h.door == userid)
    if gesprek_id:
        q = q.where(h.gesprek_id == gesprek_id)
    if run_id:
        q = q.where(h.run_id == run_id)
    async with db.get_engine().connect() as conn:
        ids = sorted({r[0] for r in (await conn.execute(q)).all()})
        if not ids:
            return []
        k = db.kennisvoorstellen.c
        rijen = (await conn.execute(select(db.kennisvoorstellen).where(k.id.in_(ids))
                                    .order_by(k.ingediend_op.desc(), k.id))).mappings().all()
        herkomst = await _herkomst_van(conn, ids)
    return [_voorstel(r, herkomst[r["id"]], alleen_van=userid) for r in rijen]


async def lijst(status: list[str] | None = None) -> list[dict[str, Any]]:
    """Alle voorstellen voor de beheerder, de open eerst en dan het nieuwste; met de hele herkomst (de vrijgave)."""
    k = db.kennisvoorstellen.c
    q = select(db.kennisvoorstellen)
    if status:
        q = q.where(k.status.in_(status))
    async with db.get_engine().connect() as conn:
        rijen = (await conn.execute(q.order_by(k.ingediend_op.desc(), k.id))).mappings().all()
        herkomst = await _herkomst_van(conn, [r["id"] for r in rijen])
    uit = [_voorstel(r, herkomst[r["id"]]) for r in rijen]
    uit.sort(key=lambda v: v["status"] not in OPEN_STATUSSEN)
    return uit


async def audit(voorstel_id: str) -> list[dict[str, Any]]:
    a = db.kennisvoorstel_audit.c
    async with db.get_engine().connect() as conn:
        await _rij(conn, voorstel_id)
        rijen = (await conn.execute(select(db.kennisvoorstel_audit).where(a.voorstel_id == voorstel_id)
                                    .order_by(a.id))).mappings().all()
    return [{"actie": r["actie"], "door": r["door"], "details": r["details"],
             "tijdstip": db.aware(r["tijdstip"]).isoformat()} for r in rijen]


# --- het toetsbesluit op het bericht ------------------------------------------------------------------------------

async def _bericht(conn, herkomst: Herkomst, userid: str):
    """Het bericht van de toets, onder een rij-slot, alleen in een eigen gesprek (anders 404, zoals elders)."""
    g, b = db.gesprekken.c, db.gesprek_berichten.c
    eigen = (await conn.execute(select(g.id).where(g.id == herkomst.gesprek_id, g.user_id == userid))).first()
    rij = None
    if eigen is not None:
        rij = (await conn.execute(select(db.gesprek_berichten).where(
            b.gesprek_id == herkomst.gesprek_id, b.run_id == herkomst.run_id).with_for_update())).mappings().first()
    toets = _contenttoets_van(dict(rij["inhoud"] or {})) if rij is not None else None
    if toets is None:
        raise _fout(404, "Dit bericht heeft geen contenttoets.", "geen_contenttoets")
    bevinding = next((x for x in toets.get("bevindingen") or [] if x.get("nr") == herkomst.nr), None)
    if bevinding is None:
        raise _fout(422, f"De contenttoets heeft geen bevinding {herkomst.nr}.", "onbekende_bevinding")
    return rij, toets, bevinding


async def _zet_besluit(conn, rij, nr: int, besluit: dict | None) -> None:
    """Het toetsbesluit van bevinding `nr` op het bericht vervangen (`None` wist het)."""
    inhoud = dict(rij["inhoud"] or {})
    besluiten = [x for x in inhoud.get("toetsbesluiten") or [] if x.get("nr") != nr]
    if besluit is not None:
        besluiten.append(besluit)
    besluiten.sort(key=lambda x: x["nr"])
    inhoud["toetsbesluiten"] = besluiten
    await conn.execute(update(db.gesprek_berichten).where(db.gesprek_berichten.c.id == rij["id"]).values(inhoud=inhoud))


# --- schrijven ----------------------------------------------------------------------------------------------------

async def dien_in(userid: str, invoer: Indienen) -> dict[str, Any]:
    """Behouden op beleid: het voorstel (of een herkomst erbij) en het toetsbesluit, in één transactie."""
    gegevens, sleutel, titel = regeling_van(invoer.bron)
    nu = db.utcnow()
    k, h = db.kennisvoorstellen.c, db.kennisvoorstel_herkomst.c
    async with db.get_engine().begin() as conn:
        rij, toets, bevinding = await _bericht(conn, invoer.herkomst, userid)
        if bevinding.get("oordeel") != "niet_in_de_bron":
            raise _fout(422, "Behouden op beleid kan alleen bij een bewering die niet in de bron staat.",
                        "niet_in_de_bron_alleen")
        bestaand = (await conn.execute(select(h.voorstel_id).where(
            h.gesprek_id == invoer.herkomst.gesprek_id, h.run_id == invoer.herkomst.run_id,
            h.nr == invoer.herkomst.nr))).first()
        if bestaand is not None:
            raise _fout(409, "Bij deze bewering staat al een voorstel. Trek het eerst terug.", "al_voorgesteld",
                        voorstel_id=bestaand[0])
        open_ = (await conn.execute(select(db.kennisvoorstellen).where(
            k.sleutel == sleutel, k.status.in_(OPEN_STATUSSEN)).with_for_update())).mappings().first()
        if open_ is None:
            voorstel_id = uuid.uuid4().hex
            await conn.execute(insert(db.kennisvoorstellen).values(
                id=voorstel_id, bronsoort="regeling", status="ingediend", sleutel=sleutel, titel=titel,
                gegevens=gegevens, besluit=None, ingediend_door=userid, ingediend_op=nu, bijgewerkt_op=nu))
            await _audit(conn, voorstel_id, "ingediend", userid, vrijgave=True, bron=gegevens)
        else:
            voorstel_id = open_["id"]
            await conn.execute(update(db.kennisvoorstellen).where(k.id == voorstel_id).values(bijgewerkt_op=nu))
            await _audit(conn, voorstel_id, "herkomst-toegevoegd", userid, vrijgave=True)
        await conn.execute(insert(db.kennisvoorstel_herkomst).values(
            voorstel_id=voorstel_id, gesprek_id=invoer.herkomst.gesprek_id, run_id=invoer.herkomst.run_id,
            nr=invoer.herkomst.nr, citaat=bevinding.get("citaat", ""), oordeel=bevinding["oordeel"],
            peildatum=toets.get("peildatum", "") or "", toelichting=invoer.toelichting, passage=None, door=userid, op=nu))
        await _zet_besluit(conn, rij, invoer.herkomst.nr, {
            "nr": invoer.herkomst.nr, "oordeel": BEHOUDEN, "voorstel": None, "tekst": "", "reden": "",
            "door": userid, "op": db.aware(nu).isoformat(), "voorstel_id": voorstel_id})
        voorstel = await _rij(conn, voorstel_id)
        herkomst = (await _herkomst_van(conn, [voorstel_id]))[voorstel_id]
    return _voorstel(voorstel, herkomst, alleen_van=userid)


async def trek_terug(userid: str, voorstel_id: str) -> dict[str, Any]:
    """De indiener trekt zijn deel terug: zijn herkomst gaat eraf en zijn toetsbesluiten worden gewist. Zonder herkomst
    is het voorstel `teruggetrokken`. Alleen zolang het open is."""
    h = db.kennisvoorstel_herkomst.c
    async with db.get_engine().begin() as conn:
        rij = await _rij(conn, voorstel_id, slot=True)
        eigen = (await conn.execute(select(db.kennisvoorstel_herkomst).where(
            h.voorstel_id == voorstel_id, h.door == userid))).mappings().all()
        if not eigen:
            raise _fout(404, "Onbekend voorstel.", "onbekend")
        if rij["status"] not in OPEN_STATUSSEN:
            raise _fout(409, "Over dit voorstel is al besloten.", "besloten", stand=rij["status"])
        for e in eigen:
            b = db.gesprek_berichten.c
            bericht = (await conn.execute(select(db.gesprek_berichten).where(
                b.gesprek_id == e["gesprek_id"], b.run_id == e["run_id"]).with_for_update())).mappings().first()
            if bericht is not None:
                await _zet_besluit(conn, bericht, e["nr"], None)
        await conn.execute(delete(db.kennisvoorstel_herkomst).where(h.voorstel_id == voorstel_id, h.door == userid))
        rest = (await _herkomst_van(conn, [voorstel_id]))[voorstel_id]
        nieuw = {"bijgewerkt_op": db.utcnow()}
        if not rest:
            nieuw["status"] = "teruggetrokken"
        await conn.execute(update(db.kennisvoorstellen).where(db.kennisvoorstellen.c.id == voorstel_id).values(**nieuw))
        await _audit(conn, voorstel_id, "teruggetrokken", userid, toetsen=len(eigen), rest=len(rest))
        rij = await _rij(conn, voorstel_id)
    return _voorstel(rij, rest, alleen_van=userid)


async def beslis(voorstel_id: str, door: str, invoer: Besluit) -> dict[str, Any]:
    """Het besluit van de beheerder: in behandeling nemen, opnemen of afwijzen. Nooit door wie het voorstel indiende
    (vier ogen, P4), en alleen zolang het open is."""
    async with db.get_engine().begin() as conn:
        rij = await _rij(conn, voorstel_id, slot=True)
        herkomst = (await _herkomst_van(conn, [voorstel_id]))[voorstel_id]
        if door in {rij["ingediend_door"], *(x["door"] for x in herkomst)}:
            raise _fout(403, "Over een voorstel dat je zelf indiende, beslist een andere beheerder.", "vier_ogen")
        if rij["status"] not in OPEN_STATUSSEN:
            raise _fout(409, "Over dit voorstel is al besloten.", "besloten", stand=rij["status"])
        nieuw: dict[str, Any] = {"bijgewerkt_op": db.utcnow()}
        if invoer.besluit == "in_behandeling":
            nieuw["status"] = "in_behandeling"
        elif invoer.besluit == "afgewezen":
            if len(invoer.reden) < 3:
                raise _fout(422, "Een afwijzing draagt een reden; de indiener ziet haar.", "reden")
            nieuw["status"] = "afgewezen"
            nieuw["besluit"] = {"besluit": "afgewezen", "reden": invoer.reden, "door": door,
                                "op": db.aware(nieuw["bijgewerkt_op"]).isoformat()}
        else:
            if rij["bronsoort"] != "regeling":
                raise _fout(422, "Een document neem je op in de kennisbank.", "bronsoort")
            if not LINK.match(invoer.link):
                raise _fout(422, "Leg de link naar de PR op de importlijst vast (https://…).", "link")
            nieuw["status"] = "opgenomen"
            nieuw["besluit"] = {"besluit": "opgenomen", "waar": "graaf", "link": invoer.link, "reden": invoer.reden,
                                "door": door, "op": db.aware(nieuw["bijgewerkt_op"]).isoformat()}
        await conn.execute(update(db.kennisvoorstellen).where(db.kennisvoorstellen.c.id == voorstel_id).values(**nieuw))
        await _audit(conn, voorstel_id, invoer.besluit, door, reden=invoer.reden, link=invoer.link)
        rij = await _rij(conn, voorstel_id)
    return _voorstel(rij, herkomst)


# --- routes -------------------------------------------------------------------------------------------------------

@router.get("")
async def lees_mijn(gesprek_id: str | None = Query(default=None, max_length=64),
                    run_id: str | None = Query(default=None, max_length=128),
                    userid: str = Depends(actieve_userid)) -> list[dict[str, Any]]:
    """Mijn voorstellen; met `gesprek_id` en `run_id` die van één toets."""
    return await mijn(userid, gesprek_id=gesprek_id, run_id=run_id)


@router.post("", status_code=201)
async def dien_in_route(body: Indienen, userid: str = Depends(actieve_userid)) -> dict[str, Any]:
    """Behouden op beleid bij een bevinding *niet in de bron*, met de bron: het voorstel en het toetsbesluit."""
    return await dien_in(userid, body)


@router.post("/{voorstel_id}/terugtrekken")
async def trek_terug_route(voorstel_id: str, userid: str = Depends(actieve_userid)) -> dict[str, Any]:
    return await trek_terug(userid, voorstel_id)


@admin_router.get("")
async def beheer_lijst(status: Annotated[list[str] | None, Query()] = None) -> list[dict[str, Any]]:
    return await lijst(status)


@admin_router.get("/{voorstel_id}/audit")
async def beheer_audit(voorstel_id: str) -> list[dict[str, Any]]:
    return await audit(voorstel_id)


@admin_router.post("/{voorstel_id}/besluit")
async def beslis_route(voorstel_id: str, body: Besluit, door: str = Depends(beheerder_met_2fa)) -> dict[str, Any]:
    return await beslis(voorstel_id, door, body)
