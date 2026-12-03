"""RDF-kandidaten zijn nooit ongecontroleerde annotatie-antwoorden."""
from __future__ import annotations

import logging
import base64
import json

from bronmodel import element_actueel
from bronmodel.taal import BRON_IRI
from fastapi import HTTPException
from sqlalchemy import select

from . import db
from .annotatie_v2_contracts import Zoekvraag, is_vervangen
from .annotatie_v2_store import bereik_van, nodes_van, publiek_laag, digest, leestransactie, historische_snapshot
from .annotatie_v2 import resolve_bron

logger = logging.getLogger(__name__)


async def _manifest():
    async with leestransactie() as conn:
        layers = (await conn.execute(select(db.annotatie_v2_lagen))).mappings().all()
        epoch = (await conn.execute(select(db.annotatie_v2_state.c.revisie).where(
            db.annotatie_v2_state.c.id == 1))).scalar() or 0
        return {r["id"]: dict(r) for r in layers}, epoch



def _past_herkomst(e: dict, req) -> bool:
    """De herkomstfilters op het element zelf – Postgres is de waarheid, de graaf levert kandidaten."""
    spoor = e.get("trace") or {}
    if req.herkomst and e.get("herkomst") not in req.herkomst:
        return False
    if req.aandacht and e.get("aandacht") not in req.aandacht:
        return False
    if req.subtype and e.get("jas_subtype") not in req.subtype:
        return False
    if req.beslist_door and (spoor.get("beslissing") or {}).get("door") not in req.beslist_door:
        return False
    if req.met_twijfel is not None and bool(spoor.get("twijfel")) != req.met_twijfel:
        return False
    return True

def _past_tekst(e: dict, req) -> bool:
    if not req.tekst:
        return True
    fields = [e["tekst"], e.get("toelichting", "")] if req.tekstveld == "beide" else [
        e["tekst"] if req.tekstveld == "citaat" else e.get("toelichting", "")]
    return any((req.tekst == field if req.match == "exact" else req.tekst.lower() in field.lower()) for field in fields)


def _past(e: dict | None, req, scope: set | None) -> bool:
    """De filters op het element zelf, in Postgres: de graaf levert alleen kandidaten."""
    if not e or (e.get("verouderd") and not req.inclusief_verouderd):
        return False
    if is_vervangen(e):
        return False  # niet actueel: ook als de graaf hem nog draagt (een achterlopende projectie)
    if scope is not None and not any(a["bron_iri"] in scope for a in e["ankers"]):
        return False
    if req.jas_klassen and e["klasse"] not in req.jas_klassen:
        return False
    if req.lifecycle and e["lifecycle"] not in req.lifecycle:
        return False
    if not req.lifecycle and e["lifecycle"] == "rejected":
        return False
    if req.bronversie and e["snapshot_id"] != req.bronversie:
        return False
    return _past_herkomst(e, req) and _past_tekst(e, req)


async def _bereik(req) -> tuple[dict | None, dict | None, set | None]:
    """(historische snapshot, snapshot, bereik): de bronstand waartegen gezocht wordt en de bronnodes erin."""
    if req.bronversie and req.inclusief_verouderd:
        history = await historische_snapshot(req.bronversie)
        historical_nodes = nodes_van(history)
        root = next(n for n in historical_nodes.values() if not n.get("parent_iri"))
        if req.bwb_id and root.get("bwb_id") != req.bwb_id:
            raise HTTPException(422, "Bronversie hoort bij een andere regeling.")
        target = req.bron_iri or root["bron_iri"]
        if target not in historical_nodes:
            raise HTTPException(404, "Bronnode ontbreekt in deze opgeslagen bronversie.")
        scope: set[str] | None = {target} if req.scope == "node" else bereik_van(history, target)
        return history, await resolve_bron({"bron_iri": root["bron_iri"]}), scope
    snapshot = await resolve_bron({"bron_iri": req.bron_iri, "bwb_id": req.bwb_id}) if req.bron_iri or req.bwb_id else None
    scope = ({req.bron_iri} if req.scope == "node" and req.bron_iri else bereik_van(snapshot)) if snapshot else None
    return None, snapshot, scope


def _offset(req, query_hash: str, epoch: int) -> int:
    """De offset van deze pagina: uit de cursor als die er is, die bij deze zoekvraag en deze stand moet horen."""
    if not req.cursor:
        return req.offset
    try:
        cursor = json.loads(base64.urlsafe_b64decode(req.cursor + "=" * (-len(req.cursor) % 4)))
        if (cursor["query"] != query_hash or type(cursor["offset"]) is not int
                or type(cursor["epoch"]) is not int or cursor["epoch"] < 0
                or cursor["offset"] < 0 or cursor["offset"] > 10000):
            raise ValueError("Ongeldige paginering")
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, "Ongeldige zoekcursor.") from exc
    if cursor["epoch"] != epoch:
        raise HTTPException(409, "Zoekresultaten gewijzigd; begin opnieuw.")
    return cursor["offset"]


def _projectie_volledig(candidates: dict, before: dict, snapshot: dict | None, history: dict | None) -> bool:
    """Of de graaf bij is voor elke laag die kandidaten kan dragen."""
    # Ook ancestorlagen kunnen ankers in de selectie dragen. Het hele wetmanifest is
    # bewust conservatief: het bewijst dat zulke overspannende kandidaten niet ontbreken.
    law_nodes = set(nodes_van(snapshot)) if snapshot else None
    if history and law_nodes is not None:
        law_nodes |= set(nodes_van(history))
    relevant = {i: l for i, l in before.items() if law_nodes is None or l["bron_iri"] in law_nodes}
    projected = candidates.get("manifest", {})
    return (not candidates.get("truncated", False) and not candidates.get("gewijzigd", False) and
            all(projected.get(i) == l["revisie"] and l["geprojecteerd_revisie"] == l["revisie"]
                for i, l in relevant.items()))


async def _bron_van_eigenaar(e: dict, source_cache: dict) -> dict | None:
    """De actuele bronstand van de regeling van het element, eenmaal per regeling; `None` als die niet te lezen is."""
    match = BRON_IRI.fullmatch(e["eigenaar_iri"])
    if not match:
        return None
    law = match.group(1)
    if law not in source_cache:
        try:
            source_cache[law] = await resolve_bron({"bwb_id": law})
        except HTTPException:
            source_cache[law] = None
    return source_cache[law]


def _resultaat(element_id: str, e: dict, layer: dict, scope: set | None, stale: bool) -> dict:
    # Een deels buitenliggend element is in dit bereik alleen een verwijzing. De
    # afzonderlijke detailtool kan vervolgens bewust de eigenaar als bereik openen.
    if scope is not None and not {a["bron_iri"] for a in e["ankers"]} <= scope:
        return {"id": e["id"], "eigenaar_iri": e["eigenaar_iri"], "klasse": e["klasse"],
                "soort": "verwijzing", "label": "Annotatie met een ruimere bronselectie",
                "laag_revisie": layer["revisie"], "snapshot_id": e["snapshot_id"],
                "detail_url": f"/v1/annotatie/elementen/{element_id}"}
    return {**e, "verouderd": stale, "laag": publiek_laag(layer), "bronverwijzing": {
        "bron_iri": e["eigenaar_iri"], "snapshot_id": e["snapshot_id"], "historisch": stale,
        "ankers": e["ankers"], "detail_url": f"/v1/annotatie/elementen/{element_id}"}}


async def _verifieer(ids: list, by_id: dict, req, scope: set | None, snapshot: dict | None,
                     before: dict) -> tuple[list[dict], bool]:
    """De kandidaten die in Postgres standhouden, en of er niets onzeker bleef (een laag of bron die ontbrak)."""
    verified: list[dict] = []
    zeker = True
    source_cache: dict = {}
    for element_id in ids:
        e = by_id.get(element_id)
        if e is None or not _past(e, req, scope):
            continue
        layer = before.get(e["laag_id"])
        if layer is None:
            zeker = False
            continue
        if req.laagstatus and layer["status"] not in req.laagstatus:
            continue
        current = snapshot if snapshot is not None else await _bron_van_eigenaar(e, source_cache)
        if current is None:
            zeker = False
            continue
        stale = not element_actueel(e, nodes_van(current))
        if stale and not req.inclusief_verouderd:
            continue
        verified.append(_resultaat(element_id, e, layer, scope, stale))
    return verified, zeker


async def zoek(req: Zoekvraag) -> dict:
    base = {"resultaten": [], "volledig": False, "peilmoment": db.utcnow().isoformat(),
            "filters": req.model_dump(), "volgende_offset": None, "cursor": None}
    try:
        return await _zoek(req, base)
    except HTTPException:
        raise
    except Exception:
        logger.exception("annotatie_v2_zoeken_onbeschikbaar")
        return {**base, "status": "unavailable", "reden": "verificatie_onbeschikbaar"}


async def _zoek(req: Zoekvraag, base: dict) -> dict:
    from .graaf_projectie_v2 import zoek_kandidaten
    history, snapshot, scope = await _bereik(req)
    before, epoch = await _manifest()
    query_hash = digest(req.model_dump(exclude={"cursor", "offset"}))
    offset = _offset(req, query_hash, epoch)
    candidates = await zoek_kandidaten({**req.model_dump(),
                                        **({"bron_iri": ""} if history else {}),
                                        **({"scoped_nodes": sorted(scope)} if scope else {})})
    if not candidates.get("beschikbaar", True):
        return {**base, "status": "unavailable", "reden": "projectie_onbeschikbaar"}
    ids = list(dict.fromkeys(candidates.get("ids", [])))
    async with db.get_engine().connect() as conn:
        rows = (await conn.execute(select(db.annotatie_v2_elementen).where(
            db.annotatie_v2_elementen.c.id.in_(ids)))).mappings().all() if ids else []
    by_id = {r["id"]: r["inhoud"] for r in rows}
    complete = _projectie_volledig(candidates, before, snapshot, history)
    verified, zeker = await _verifieer(ids, by_id, req, scope, snapshot, before)
    complete = complete and zeker
    _, after_epoch = await _manifest()
    if after_epoch != epoch:
        # Geen DB-stand uit twee revisies als actueel presenteren.
        return {**base, "status": "partial", "reden": "gewijzigd_tijdens_zoeken"}
    selected = verified[offset:offset + req.limit]
    has_more = offset + req.limit < len(verified)
    next_cursor = base64.urlsafe_b64encode(json.dumps({"query": query_hash, "epoch": epoch,
        "offset": offset + req.limit}).encode()).decode().rstrip("=") if has_more and complete else None
    result = {**base, "status": "ok" if complete else "partial", "resultaten": selected,
              "volledig": complete, "manifest_revisie": epoch,
              "volgende_offset": offset + req.limit if has_more else None, "cursor": next_cursor}
    if not complete:
        result["reden"] = "projectie_achterstand_of_afgekapt"
    logger.info("annotatie_v2_zoeken", extra={"status": result["status"], "kandidaten": len(ids),
                "geverifieerd": len(verified), "manifest_revisie": epoch})
    return result
