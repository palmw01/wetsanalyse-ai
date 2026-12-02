"""Graafcontrole: klopt de annotatiegraaf met Postgres, en is hij netjes opgebouwd?

De projectie (`graaf_projectie_v2`) schrijft; deze module controleert achteraf, alleen lezend. Vier
vragen, elk apart gerapporteerd:

1. **Consistentie** – staat elke laag uit Postgres in het register en als named graph, met dezelfde
   revisie; en staat er niets in de graaf dat Postgres niet (meer) kent (verweesd)?
2. **Bouw** – is de opgehaalde graph *isomorf* met wat `bouw_graaf` nú uit de Postgres-stand zou
   maken? Dat vangt elke drift tussen projectiecode en opgeslagen graaf: een half geschreven graph,
   een oudere projector, een handmatige wijziging, een schemawijziging die nog niet overal landde.
3. **SHACL** – conform `shapes/jas-v2.ttl`, per niveau (`rdf` / `jas_model`), via `shacl.valideer`.
4. **Invarianten** – de wettekst blijft schoon: geen subject onder `urn:bwb:`, geen `urn:bwb-ns:`-
   predicaat en geen schema-axioma's (domain/range/subClassOf/sameAs) in een `urn:jas:graph:*`.

Daarnaast, uit Postgres en diagnostisch: de relaties tussen markeringen (`relaties`) en de begrippen die op geen
annotatie rusten (`begrippen_zonder_passage`).

Een laag die nog niet geprojecteerd is (`geprojecteerd_revisie < revisie`) heet **achterstand**,
geen afwijking: de directe projectie en de reconcile-lus halen die in. Pas als de graaf iets anders
zegt dan Postgres terwijl hij bij is, is het een afwijking.

Een onbereikbare graaf is nooit "alles in orde": dan is `graaf_beschikbaar` False en `in_orde` None.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any, cast

import httpx
from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from sqlalchemy import select

from . import db
from .config import get_settings
from .graaf_client import repo, sparql_ask, sparql_select
from .graaf_projectie_v2 import (JAS, REGISTER, VOCAB_SCHEMA, VOCABULAIRE, _lit, bouw_graaf,
                                 graph_iri, laag_iri, laag_invoer, vocabulaire)

logger = logging.getLogger(__name__)

_INVARIANTEN = {
    "geen_bwb_subject": '''ASK { GRAPH ?g { ?s ?p ?o }
  FILTER(STRSTARTS(STR(?g), "urn:jas:graph:") && isIRI(?s) && STRSTARTS(STR(?s), "urn:bwb:")) }''',
    "geen_bwb_predicaat": '''ASK { GRAPH ?g { ?s ?p ?o }
  FILTER(STRSTARTS(STR(?g), "urn:jas:graph:") && STRSTARTS(STR(?p), "urn:bwb-ns:")) }''',
    "geen_schema_axioma": '''ASK { GRAPH ?g { ?s ?p ?o }
  FILTER(STRSTARTS(STR(?g), "urn:jas:graph:") && ?p IN (
    <http://www.w3.org/2000/01/rdf-schema#domain>, <http://www.w3.org/2000/01/rdf-schema#range>,
    <http://www.w3.org/2000/01/rdf-schema#subPropertyOf>, <http://www.w3.org/2000/01/rdf-schema#subClassOf>,
    <http://www.w3.org/2002/07/owl#sameAs>)) }''',
}
_REGISTER_QUERY = f'''PREFIX jas: <urn:jas-ns:>
SELECT ?id ?g ?rev WHERE {{ GRAPH <{REGISTER}> {{ ?laag jas:laagId ?id ; jas:inGraaf ?g ; jas:revisie ?rev }} }}'''
_V2_GRAPHS_QUERY = '''SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o }
  FILTER(STRSTARTS(STR(?g), "urn:jas:graph:v2:")) }'''


async def _haal_graph(client: httpx.AsyncClient, iri: str) -> Graph:
    r = await client.get(repo() + "/rdf-graphs/service", params={"graph": iri}, headers={"Accept": "text/turtle"})
    if r.status_code == 404:
        return Graph()
    r.raise_for_status()
    return await asyncio.to_thread(_parse, r.text)


# Rekenwerk met rdflib (parsen, bouwen, isomorfie, SHACL) is pure Python en duurt per laag al snel
# honderden milliseconden. Het draait daarom in een thread: de lus deelt de event loop met elk verzoek
# van de api, en synchroon hield één ronde van de controle ruim een halve minuut alles vast (acceptatie,
# 28 okt 2026: elk scherm wachtte, tot een 504 van de BFF).

def _parse(tekst: str) -> Graph:
    return Graph().parse(data=tekst, format="turtle")


def _bouw_en_vergelijk(bouw: Callable[[dict], Graph], inv: dict, echt: Graph) -> dict[str, int] | None:
    return _vergelijk(bouw(inv), echt)


def _vergelijk(verwacht: Graph, echt: Graph) -> dict[str, int] | None:
    """None als de graphs isomorf zijn, anders `_verschil`."""
    return None if isomorphic(verwacht, echt) else _verschil(verwacht, echt)


async def _postgres() -> tuple[list[dict], dict[str, tuple[list[dict], dict, dict]]]:
    async with db.get_engine().connect() as conn:
        lagen = [dict(r) for r in (await conn.execute(select(db.annotatie_v2_lagen))).mappings().all()]
        invoer = {laag["id"]: await laag_invoer(conn, laag) for laag in lagen}
    return lagen, invoer


def _verschil(verwacht: Graph, echt: Graph) -> dict[str, int]:
    """Een ruwe maat voor hoe ver twee niet-isomorfe graphs uiteenlopen (blanke nodes tellen mee)."""
    return {"triples_verwacht": len(verwacht), "triples_in_graaf": len(echt)}


def _pyshacl_aanwezig() -> bool:
    try:
        import pyshacl  # noqa: F401
    except ImportError:
        return False
    return True


async def _controleer_laag(client: httpx.AsyncClient, laag: dict, invoer: tuple[list[dict], dict, dict],
                          reg: dict | None, shacl: bool) -> tuple[dict | None, list[dict], dict | None]:
    """Eén laag tegen de graaf: (achterstand of None, afwijkingen, SHACL-uitkomst of None).

    Gedeeld door de controle over alles en die per laag, zodat die twee nooit iets anders zeggen."""
    lid, rev = laag["id"], int(laag["revisie"])
    if int(laag.get("geprojecteerd_revisie") or 0) < rev:
        return {"laag_id": lid, "revisie": rev, "geprojecteerd": int(laag.get("geprojecteerd_revisie") or 0)}, [], None
    if reg is None:
        return None, [{"laag_id": lid, "soort": "niet_in_register"}], None
    afw: list[dict] = []
    if reg["g"] != str(graph_iri(lid)):
        afw.append({"laag_id": lid, "soort": "verkeerde_graph", "detail": reg["g"]})
    if int(reg["rev"]) != rev:
        afw.append({"laag_id": lid, "soort": "registerrevisie", "detail": {"postgres": rev, "register": int(reg["rev"])}})
    echt = await _haal_graph(client, str(graph_iri(lid)))
    if not len(echt):
        return None, afw + [{"laag_id": lid, "soort": "graph_ontbreekt"}], None
    graaf_rev = echt.value(laag_iri(lid), JAS.revisie)
    if graaf_rev != Literal(rev):
        afw.append({"laag_id": lid, "soort": "graphrevisie", "detail": {"postgres": rev, "graph": str(graaf_rev)}})
    els, dekking, relaties = invoer
    verschil = await asyncio.to_thread(lambda: _vergelijk(bouw_graaf(laag, els, dekking=dekking, relaties=relaties), echt))
    if verschil is not None:
        afw.append({"laag_id": lid, "soort": "inhoud_wijkt_af", "detail": verschil})
    if not shacl:
        return None, afw, None
    from .shacl import valideer
    r = await asyncio.to_thread(valideer, echt)
    bevindingen = [{"laag_id": lid, "niveau": niveau, **b} for niveau in ("rdf", "jas_model") for b in r.get(niveau, [])] \
        if r["beschikbaar"] and not r["conform"] else []
    return None, afw, {"beschikbaar": r["beschikbaar"], "conform": r["conform"], "bevindingen": bevindingen}


async def controleer_laag(laag_id: str, *, shacl: bool = True) -> dict[str, Any]:
    """De controle voor één laag, voor de werkplek (technisch detail van een markering). Zelfde
    toetsen als `controleer`, zonder verweesde graphs en invarianten – die gaan over de hele graaf.

    `status`: `in_orde`, `achterstand` (nog niet geprojecteerd; de api haalt dat in), `afwijking`,
    `onbeschikbaar` (graaf niet bereikbaar) of `uit` (geen projectie geconfigureerd). Een
    onbereikbare graaf is nooit "in orde"."""
    async with db.get_engine().connect() as conn:
        rij = (await conn.execute(select(db.annotatie_v2_lagen).where(
            db.annotatie_v2_lagen.c.id == laag_id))).mappings().first()
        if rij is None:
            raise LookupError(laag_id)
        laag = dict(rij)
        invoer = await laag_invoer(conn, laag)
    uit: dict[str, Any] = {"laag_id": laag_id, "revisie": int(laag["revisie"]), "status": "uit",
                           "afwijkingen": [], "shacl": None}
    if not get_settings().graphdb_url:
        return uit
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            rijen = await sparql_select(client, _REGISTER_QUERY.replace(
                "?laag jas:laagId ?id ;", f"?laag jas:laagId ?id ; jas:laagId {_lit(laag_id)} ;"))
            reg = next((r for r in rijen if r["id"] == laag_id), None)
            achter, afw, bev = await _controleer_laag(client, laag, invoer, reg, shacl)
    except (httpx.HTTPError, ConnectionError, ValueError) as exc:
        logger.warning("graafcontrole_laag_onbeschikbaar", extra={"fouttype": type(exc).__name__})
        uit["status"] = "onbeschikbaar"
        return uit
    uit["afwijkingen"] = afw
    if bev is not None:
        uit["shacl"] = {"beschikbaar": bev["beschikbaar"], "conform": bev["conform"], "aantal": len(bev["bevindingen"])}
    uit["status"] = ("achterstand" if achter else "afwijking" if afw or (bev and bev["beschikbaar"] and not bev["conform"])
                     else "in_orde")
    return uit


_BEGRIPPEN_SCHOON = '''ASK { GRAPH ?g { ?s ?p ?o }
  FILTER(STRSTARTS(STR(?g), "urn:wa:graph:") && isIRI(?s) && STRSTARTS(STR(?s), "urn:bwb:")) }'''


async def _controleer_begrippen(client: httpx.AsyncClient, shacl: bool) -> dict[str, Any]:
    """De begrippengraphs (fase F3): register-hash tegen Postgres, isomorfie met `bouw_graaf`, verweesde
    graphs, de schone-wettekstinvariant, en – met `shacl` – hoeveel begrippen niet NL-SBB-conform zijn.
    Dat laatste is diagnostisch (een concept zonder definitie is gewoon nog niet af) en telt niet mee
    voor `in_orde`. Een afwijkende hash heet achterstand: de lus haalt die in."""
    from . import begrip_projectie as bp

    stand = await bp.postgres_stand()
    reg = {r["id"]: r for r in await sparql_select(client, bp._REGISTER_QUERY)}
    graphs = {r["g"] for r in await sparql_select(client, bp._GRAPHS_QUERY)}
    from . import regel_projectie as rp

    uit: dict[str, Any] = {"werkgebieden": len(stand), "achterstand": [], "afwijkingen": [], "verweesd": [],
                           "invariant_schoon": not await sparql_ask(client, _BEGRIPPEN_SCHOON), "nl_sbb_niet_conform": None,
                           "regels_niet_conform": None}
    niet_conform = regels_niet_conform = 0
    for wid, inv in sorted(stand.items()):
        if reg.get(wid, {}).get("hash") != bp.invoer_hash(inv):
            uit["achterstand"].append({"werkgebied_id": wid})
            continue
        if str(bp.graph_iri(wid)) not in graphs:
            uit["afwijkingen"].append({"werkgebied_id": wid, "soort": "graph_ontbreekt"})
            continue
        echt = await _haal_graph(client, str(bp.graph_iri(wid)))
        verschil = await asyncio.to_thread(_bouw_en_vergelijk, bp.bouw_graaf, inv, echt)
        if verschil is not None:
            uit["afwijkingen"].append({"werkgebied_id": wid, "soort": "inhoud_wijkt_af", "detail": verschil})
        if shacl:
            c = await asyncio.to_thread(bp.conformiteit, echt)
            niet_conform += sum(v["conform"] is False for v in c["begrippen"].values())
            if inv.get("regels"):
                rc = await asyncio.to_thread(rp.conformiteit, echt)
                regels_niet_conform += sum(v["conform"] is False for v in rc["regels"].values())
    # De rooktest op de herleidbaarheid (regels herleidbaar, 20 nov 2026): rust elke geprojecteerde regel op markeringen
    # met een bronnode die tekst en een jci of anker heeft? Diagnostisch, buiten `in_orde`: een regel kan op een
    # markering rusten waarvan de laag nog niet is geprojecteerd.
    # De sleutels staan er altijd, ook zonder regels: een lege lijst, geen ontbrekende (bevinding 11).
    uit["regels_niet_herleidbaar"], uit["regels_niet_herleidbaar_volledig"] = [], True
    if any(inv.get("regels") for inv in stand.values()):
        rijen = await sparql_select(client, rp.NIET_HERLEIDBAAR)
        uit["regels_niet_herleidbaar_volledig"] = len(rijen) <= rp.MAX_NIET_HERLEIDBAAR
        uit["regels_niet_herleidbaar"] = [{"regel_id": r["regel"].removeprefix("urn:wa:regel:"),
                                           **({"element": r["el"]} if r.get("el") else {"reden": "geen_drager"})}
                                          for r in rijen[:rp.MAX_NIET_HERLEIDBAAR]]
    prefix = str(bp.graph_iri(""))
    uit["verweesd"] = sorted({w for w in reg if w not in stand}
                             | {g[len(prefix):] for g in graphs if g[len(prefix):] not in stand})
    if shacl:
        uit["nl_sbb_niet_conform"] = niet_conform
        uit["regels_niet_conform"] = regels_niet_conform
    return uit


def relatie_diagnose(invoer: dict[str, tuple[list[dict], dict, dict]]) -> dict[str, Any]:
    """Relaties tussen markeringen (ADR-011), uit Postgres en zonder graaf. Diagnostisch: het telt niet mee voor
    `in_orde`, net als het SHACL-oordeel over een begrip.

    - `hangend`: een eindpunt dat in geen enkele laaggraph staat (een vervangen of gewist element, een gewiste partij).
      De relatie wijst dan in de graaf naar een IRI zonder knoop; de api noemt haar `veranderd`.
    - `kardinaliteit`: een afleidingsregel met een relatie, maar zonder precies één `uitvoer` of zonder `invoer`
      (`jas_relaties.KARDINALITEIT`; beperking D08). Een regel zonder relaties is nog niet verbonden en telt niet."""
    from .jas_relaties import KARDINALITEIT, RELATIETYPEN
    elementen = {e["id"]: e for els, _d, _r in invoer.values() for e in els}
    impliciet = {p["id"] for _e, _d, r in invoer.values() for p in r.get("impliciet") or []}
    relaties = [x for _e, _d, r in invoer.values() for x in r.get("relaties") or [] if x.get("lifecycle") != "rejected"]
    hangend = []
    for r in relaties:
        for kant in ("van", "naar"):
            ep = r[kant]
            if ep["soort"] == "bron":            # een hele bepaling (M-1-1): hangt aan de graaf, niet aan een laag
                continue
            if ep["id"] not in (elementen if ep["soort"] == "element" else impliciet):
                hangend.append({"relatie": r["id"], "kant": kant, **ep})
    kardinaliteit = []
    for klasse, regels in KARDINALITEIT.items():
        for eid, e in sorted(elementen.items()):
            if e.get("klasse") != klasse:
                continue
            def raakt(r: dict, kant: str, eid: str = eid) -> bool:
                return r[kant] == {"soort": "element", "id": eid}
            # De kant van de regel volgt uit het type: bij `uitvoer` is de regel `van`, bij `invoer` `naar`.
            telling = {type_: sum(1 for r in relaties if r["type"] == type_
                                  and raakt(r, "van" if klasse in cast(list[str], RELATIETYPEN[type_]["van"]) else "naar"))
                       for type_ in regels}
            if not any(raakt(r, "van") or raakt(r, "naar") for r in relaties):
                continue
            fout = {t: n for t, n in telling.items()
                    if n < regels[t].get("min", 0) or ("max" in regels[t] and n > regels[t]["max"])}
            if fout:
                kardinaliteit.append({"element_id": eid, "klasse": klasse, "telling": telling, "buiten_grens": sorted(fout)})
    return {"relaties": len(relaties), "impliciet": len(impliciet), "hangend": hangend, "kardinaliteit": kardinaliteit}


async def begrippen_zonder_passage() -> list[dict[str, Any]]:
    """De begrippen die op geen annotatie rusten: geen dragende koppeling (`begrip_store.DRAGEND`, niet afgewezen, niet
    verwijderd). Een begrip rust altijd op een annotatie; een vervangen begrip is historie en telt niet. Zo'n wees ontstond
    vóór die regel ook in het generieke kader: een werkgebied wissen liet het begrip staan en nam zijn passages mee
    (acceptatie 19 nov 2026, "belastingschuldige"). Uit Postgres en zonder graaf; diagnostisch, net als `relaties`."""
    from .begrip_store import DRAGEND

    b, k = db.begrippen, db.begrip_koppelingen
    dragend = select(k.c.begrip_id).where(k.c.verwijderd.is_(None), k.c.rol.in_(sorted(DRAGEND)),
                                          k.c.beoordeling != "afgewezen")
    async with db.get_engine().connect() as conn:
        rows = (await conn.execute(select(b.c.id, b.c.werkgebied_id, b.c.status, b.c.inhoud)
                                   .where(b.c.status != "vervangen", b.c.id.not_in(dragend))
                                   .order_by(b.c.id))).all()
    return [{"begrip_id": r.id, "naam": (r.inhoud or {}).get("naam", ""), "status": r.status,
             "kader": "generiek" if r.werkgebied_id is None else "werkgebied", "werkgebied_id": r.werkgebied_id}
            for r in rows]


async def controleer(*, shacl: bool = True) -> dict[str, Any]:
    """Volledige controle. `shacl=False` voor de lichte variant in de reconcile-lus."""
    uit: dict[str, Any] = {"graaf_beschikbaar": False, "in_orde": None, "lagen": 0, "achterstand": [],
                           "afwijkingen": [], "verweesd": [], "invarianten": {}, "vocabulaire": None,
                           "shacl": None, "begrippen": None}
    lagen, elementen = await _postgres()
    uit["lagen"] = len(lagen)
    uit["relaties"] = relatie_diagnose(elementen)
    uit["begrippen_zonder_passage"] = await begrippen_zonder_passage()
    if not get_settings().graphdb_url:
        uit["reden"] = "graafprojectie_uit"
        return uit
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            register = {r["id"]: r for r in await sparql_select(client, _REGISTER_QUERY)}
            v2_graphs = {r["g"] for r in await sparql_select(client, _V2_GRAPHS_QUERY)}
            uit["graaf_beschikbaar"] = True
            shacl_uit: dict[str, Any] = {"beschikbaar": _pyshacl_aanwezig(), "conform": True, "bevindingen": []}
            for laag in sorted(lagen, key=lambda x: x["id"]):
                achter, afw, bev = await _controleer_laag(client, laag, elementen.get(laag["id"], ([], {}, {})),
                                                         register.get(laag["id"]), shacl)
                if achter:
                    uit["achterstand"].append(achter)
                uit["afwijkingen"] += afw
                if bev is not None:
                    shacl_uit["beschikbaar"] = bev["beschikbaar"]
                    if bev["beschikbaar"] and not bev["conform"]:
                        shacl_uit["conform"] = False
                        shacl_uit["bevindingen"] += bev["bevindingen"]
            bekend = {laag["id"] for laag in lagen}
            uit["verweesd"] = sorted(
                [{"soort": "registratie", "laag_id": i} for i in register if i not in bekend]
                + [{"soort": "graph", "graph": g} for g in v2_graphs
                   if g not in {str(graph_iri(i)) for i in bekend}], key=str)
            for naam, query in _INVARIANTEN.items():
                uit["invarianten"][naam] = not await sparql_ask(client, query)
            versie, _ttl = vocabulaire()
            uit["vocabulaire"] = {"versie": versie, "aanwezig": await sparql_ask(client, (
                f"ASK {{ GRAPH <{VOCABULAIRE}> {{ <{VOCAB_SCHEMA}> <{JAS.vocabulaireVersie}> {_lit(versie)} }} }}"))}
            if shacl:
                uit["shacl"] = shacl_uit
            uit["begrippen"] = await _controleer_begrippen(client, shacl)
    except (httpx.HTTPError, ConnectionError, ValueError) as exc:
        logger.warning("graafcontrole_onbeschikbaar", extra={"fouttype": type(exc).__name__})
        uit["graaf_beschikbaar"] = False
        uit["reden"] = "graaf_onbeschikbaar"
        return uit
    uit["in_orde"] = (not uit["afwijkingen"] and not uit["verweesd"] and all(uit["invarianten"].values())
                      and uit["vocabulaire"]["aanwezig"]
                      and (not shacl or uit["shacl"]["conform"] is not False)
                      and not uit["begrippen"]["afwijkingen"] and not uit["begrippen"]["verweesd"]
                      and uit["begrippen"]["invariant_schoon"])
    return uit


async def log_stand() -> dict[str, Any]:
    """Lichte variant voor de reconcile-lus: geen SHACL, één logregel. Faalt nooit naar boven."""
    try:
        uit = await controleer(shacl=False)
    except Exception as exc:  # noqa: BLE001 – een diagnose mag de lus niet breken
        logger.warning("graafcontrole_fout", extra={"fouttype": type(exc).__name__})
        return {}
    if uit["graaf_beschikbaar"]:
        aantal = (len(uit["afwijkingen"]) + len(uit["verweesd"]) + sum(not v for v in uit["invarianten"].values())
                  + (not uit["vocabulaire"]["aanwezig"])
                  + len(uit["begrippen"]["afwijkingen"]) + len(uit["begrippen"]["verweesd"])
                  + (not uit["begrippen"]["invariant_schoon"]))
        (logger.warning if aantal else logger.info)("annotatie_graafcontrole", extra={
            "annotatie_graaf_afwijking": aantal, "lagen": uit["lagen"], "achterstand": len(uit["achterstand"])})
    if wezen := uit.get("begrippen_zonder_passage"):
        logger.warning("begrippen_zonder_passage", extra={"aantal": len(wezen),
                                                          "begrip_ids": [w["begrip_id"] for w in wezen][:20]})
    return uit
