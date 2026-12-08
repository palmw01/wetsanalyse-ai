"""De stand van het werk per werkgebied (ADR-018 bijlage A §5.4, besluit 7.12): store en router, onder
`/v1/werkgebieden/{id}/werkvoortgang`. Stijl C: de store gooit de fouten in de transactie, de router is dun.

- **Eén generieke stand** per werkgebied, soort en onderwerp (`db.werkvoortgang`): geen rij = `niet_gestart`, dan
  `in_behandeling`, `voorlopig_afgerond`, `beoordeeld`, en `opnieuw_bekijken`. De standen zijn voor elke soort gelijk;
  regels is de eerste gebruiker. De bronselectie (`bronselectie_voortgang`) verhuist later, in een eigen PR (K3).
- **Twee routes, twee rollen.** De stap-route (`POST …/{soort}/{onderwerp}/stap`: starten, afronden) is van de agent en
  de werkplek, en staat in `agent_toegang.TOEGESTAAN`. De besluitroute (`…/besluit`: beoordelen, heropenen) is van de
  jurist en staat daar nooit in.
- **Bij regels volgt *beoordeeld* uit het accorderen** (bijlage A §5.4): het lezen geeft `beoordeeld` (met `afgeleid`)
  zodra een regel met die uitvoer geaccordeerd is, en de besluitroute weigert `beoordelen` (409 `afgeleid`). Heropent de
  jurist na het accorderen, dan wint zijn eigen rij tot de volgende accordering: ook de stappen die de agent daarna zet
  (starten, afronden). Een stap op een afgeleid beoordeeld onderwerp kan pas na heropenen (409 `stand`), zodat elke
  wijziging van de rij ná het accorderen op een heropening van de jurist volgt (`_afgeleid`).
- **Idempotent.** Staat de rij al waar de actie heen wil, dan gebeurt er niets, ook geen revisietoets: een opnieuw
  afgespeelde stap is geen conflict. Anders `verwachte_revisie` → 412.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import insert, select, update

from . import db, werkgebied_store
from .auth import require_client
from .routers.auth import actieve_userid
from .werkvoortgang_contracts import BEOORDEELD_AFGELEID, ONDERWERP, Besluit, Soort, Stand, Stap

#: De statussen van een regel die als besluit van de jurist tellen (`regel_store`).
GEACCORDEERD = ("geaccordeerd", "geaccordeerd_als_beleidsregel")
#: Zoveel onderwerpen in de samenvatting bij het werkgebied (`GET /v1/werkgebieden/{id}`).
MAX_SAMENVATTING = 40


def _rij(row) -> dict[str, Any]:
    return {"soort": row.soort, "onderwerp": row.onderwerp, "label": row.label, "stand": row.stand,
            "revisie": row.revisie, "gewijzigd_door": row.gewijzigd_door,
            "gewijzigd": db.aware(row.gewijzigd).isoformat(), "afgeleid": False}


async def _geaccordeerd(conn, werkgebied_id: str) -> dict[str, datetime | None]:
    """Per uitvoerbegrip: wanneer de laatste regel met die uitvoer geaccordeerd werd."""
    r = db.regels
    uit: dict[str, datetime | None] = {}
    for row in (await conn.execute(select(r.c.inhoud, r.c.geaccordeerd_op).where(
            r.c.werkgebied_id == werkgebied_id, r.c.status.in_(GEACCORDEERD)))).all():
        uitvoer = (row.inhoud or {}).get("uitvoer_begrip_id") or ""
        op = db.aware(row.geaccordeerd_op) if row.geaccordeerd_op else None
        if uitvoer and (uitvoer not in uit or (op and (uit[uitvoer] is None or op > uit[uitvoer]))):
            uit[uitvoer] = op
    return uit


def _afgeleid(gewijzigd: datetime | None, geaccordeerd_op: datetime | None) -> bool:
    """Telt een geaccordeerde uitvoer als *beoordeeld*, of wint de rij? De rij wint als ze ná het laatste accorderen
    veranderde: dat kan alleen via een heropening door de jurist (review api, 8 dec 2026: daarna zette een stap van de
    agent het onderwerp weer op beoordeeld, en ging de heropening verloren)."""
    return gewijzigd is None or geaccordeerd_op is None or gewijzigd <= geaccordeerd_op


def _met_afleiding(rijen: list[dict], geaccordeerd: dict[str, datetime | None]) -> list[dict]:
    """Bij regels: *beoordeeld* uit het accorderen. Een uitvoer met een geaccordeerde regel en zonder rij staat er ook."""
    gezien = set()
    for x in rijen:
        if x["soort"] != Soort.regels.value or x["onderwerp"] not in geaccordeerd:
            continue
        gezien.add(x["onderwerp"])
        if _afgeleid(datetime.fromisoformat(x["gewijzigd"]), geaccordeerd[x["onderwerp"]]):
            x["stand"], x["afgeleid"] = Stand.beoordeeld.value, True
    for onderwerp, op in geaccordeerd.items():
        if onderwerp not in gezien:
            rijen.append({"soort": Soort.regels.value, "onderwerp": onderwerp, "label": "",
                          "stand": Stand.beoordeeld.value, "revisie": 0, "gewijzigd_door": "",
                          "gewijzigd": op.isoformat() if op else "", "afgeleid": True})
    return rijen


async def lees(werkgebied_id: str, soort: Soort | None = None) -> list[dict]:
    """De stand per onderwerp, in de volgorde waarin het werk begon (bij gelijke tijd op onderwerp)."""
    w = db.werkvoortgang
    async with db.get_engine().connect() as conn:
        await werkgebied_store.werkgebied_rij(conn, werkgebied_id)
        q = select(w).where(w.c.werkgebied_id == werkgebied_id)
        if soort is not None:
            q = q.where(w.c.soort == soort.value)
        rijen = [_rij(r) for r in (await conn.execute(q.order_by(w.c.gewijzigd, w.c.onderwerp))).all()]
        if soort in (None, Soort.regels):
            rijen = _met_afleiding(rijen, await _geaccordeerd(conn, werkgebied_id))
    return rijen


async def samenvatting(werkgebied_id: str) -> dict:
    """De stand in het kort, voor het dossier van het gesprek (`agent/werkgebied_context.py`): een telling per soort en
    stand, en hoogstens `MAX_SAMENVATTING` onderwerpen."""
    rijen = await lees(werkgebied_id)
    telling: dict[str, dict[str, int]] = {}
    for x in rijen:
        per = telling.setdefault(x["soort"], {})
        per[x["stand"]] = per.get(x["stand"], 0) + 1
    return {"telling": telling, "afgekapt": max(0, len(rijen) - MAX_SAMENVATTING),
            "onderwerpen": [{k: x[k] for k in ("soort", "onderwerp", "label", "stand")} for x in rijen[:MAX_SAMENVATTING]]}


async def _huidig(conn, werkgebied_id: str, soort: Soort, onderwerp: str):
    w = db.werkvoortgang
    return (await conn.execute(select(w).where(w.c.werkgebied_id == werkgebied_id, w.c.soort == soort.value,
                                               w.c.onderwerp == onderwerp).with_for_update())).first()


async def _zet(conn, werkgebied_id: str, soort: Soort, onderwerp: str, row, stand: Stand, actor: str, label: str,
               actie: str, detail: dict) -> None:
    w = db.werkvoortgang
    nu = db.utcnow()
    if row is None:
        await conn.execute(insert(w).values(werkgebied_id=werkgebied_id, soort=soort.value, onderwerp=onderwerp,
                                            stand=stand.value, label=label, revisie=1, gewijzigd_door=actor,
                                            gewijzigd=nu))
        revisie = 1
    else:
        revisie = row.revisie + 1
        await conn.execute(update(w).where(w.c.werkgebied_id == werkgebied_id, w.c.soort == soort.value,
                                           w.c.onderwerp == onderwerp)
                           .values(stand=stand.value, revisie=revisie, gewijzigd_door=actor, gewijzigd=nu,
                                   **({"label": label} if label else {})))
    await werkgebied_store._audit(conn, werkgebied_id, actor, f"werkvoortgang-{actie}",
                                  {"soort": soort.value, "onderwerp": onderwerp, "stand": stand.value,
                                   "revisie": revisie, **detail})


#: Waar een stap heen gaat, en vanuit welke stand dat mag.
_STAP = {"starten": (Stand.in_behandeling, (Stand.niet_gestart, Stand.voorlopig_afgerond, Stand.opnieuw_bekijken)),
         "afronden": (Stand.voorlopig_afgerond, (Stand.in_behandeling, Stand.opnieuw_bekijken))}
_BESLUIT = {"beoordelen": (Stand.beoordeeld, (Stand.voorlopig_afgerond,)),
            "heropenen": (Stand.opnieuw_bekijken, (Stand.voorlopig_afgerond, Stand.beoordeeld))}


async def _overgang(werkgebied_id: str, soort: Soort, onderwerp: str, actie: str, verwacht: int | None, actor: str,
                    label: str = "", detail: dict | None = None) -> dict:
    doel, vanuit = {**_STAP, **_BESLUIT}[actie]
    async with db.get_engine().begin() as conn:
        await werkgebied_store.werkgebied_rij(conn, werkgebied_id, slot=True)
        row = await _huidig(conn, werkgebied_id, soort, onderwerp)
        stand = Stand(row.stand) if row is not None else Stand.niet_gestart
        if soort is Soort.regels:
            geaccordeerd = await _geaccordeerd(conn, werkgebied_id)
            if onderwerp in geaccordeerd and _afgeleid(db.aware(row.gewijzigd) if row is not None else None,
                                                       geaccordeerd[onderwerp]):
                stand = Stand.beoordeeld             # afgeleid: de geaccordeerde regel telt als beoordeeld
        if stand is doel:                            # al daar: niets te doen, ook geen revisietoets
            return {"onderwerp": onderwerp, "stand": stand.value, "revisie": row.revisie if row is not None else 0}
        if row is not None:
            if verwacht is None:
                raise HTTPException(422, {"fout": "verwachte_revisie", "melding": "Geef de revisie van de stand mee."})
            werkgebied_store.toets_revisie(row.revisie, verwacht, melding="Iemand anders zette deze stand intussen; "
                                                                          "lees haar opnieuw.")
        if stand not in vanuit:
            melding = {Stand.niet_gestart: "Begin eerst aan dit onderwerp.",
                       Stand.beoordeeld: "Dit onderwerp is beoordeeld; heropen het eerst."}.get(
                stand, f"Vanuit de stand {stand.value} kan dat niet.")
            raise HTTPException(409, {"fout": "stand", "stand": stand.value, "melding": melding})
        await _zet(conn, werkgebied_id, soort, onderwerp, row, doel, actor, label, actie, detail or {})
        return {"onderwerp": onderwerp, "stand": doel.value, "revisie": (row.revisie + 1) if row is not None else 1}


async def stap(werkgebied_id: str, soort: Soort, onderwerp: str, req: Stap, actor: str) -> dict:
    return await _overgang(werkgebied_id, soort, onderwerp, req.actie, req.verwachte_revisie, actor, req.label)


async def besluit(werkgebied_id: str, soort: Soort, onderwerp: str, req: Besluit, actor: str) -> dict:
    if req.actie == "beoordelen" and BEOORDEELD_AFGELEID.get(soort):
        raise HTTPException(409, {"fout": "afgeleid", "melding": "Bij deze soort volgt beoordeeld uit het besluit op "
                                                                 "het object zelf (bij een regel: accorderen)."})
    return await _overgang(werkgebied_id, soort, onderwerp, req.actie, req.verwachte_revisie, actor,
                           detail={"reden": req.reden} if req.reden else {})


# --- router -------------------------------------------------------------------------------------

router = APIRouter(prefix="/werkgebieden/{werkgebied_id}/werkvoortgang", tags=["werkvoortgang"],
                   dependencies=[Depends(require_client)])
_Onderwerp = Path(pattern=ONDERWERP)


@router.get("")
async def get_werkvoortgang(werkgebied_id: str, soort: Soort | None = Query(None),
                            actor: str = Depends(actieve_userid)):
    return {"onderwerpen": await lees(werkgebied_id, soort)}


@router.post("/{soort}/{onderwerp}/stap")
async def post_stap(werkgebied_id: str, soort: Soort, req: Stap, onderwerp: str = _Onderwerp,
                    actor: str = Depends(actieve_userid)):
    return await stap(werkgebied_id, soort, onderwerp, req, actor)


@router.post("/{soort}/{onderwerp}/besluit")
async def post_besluit(werkgebied_id: str, soort: Soort, req: Besluit, onderwerp: str = _Onderwerp,
                       actor: str = Depends(actieve_userid)):
    return await besluit(werkgebied_id, soort, onderwerp, req, actor)
