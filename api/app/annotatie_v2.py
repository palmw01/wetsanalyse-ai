"""Bronnode-API. Elke lees- en schrijfactie vereist een actieve gebruiker."""
from __future__ import annotations

import asyncio
import gzip
import json
import logging
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
import httpx
from bronmodel import BronFout, element_actueel
from bronmodel.taal import BRON_IRI

from . import annotatie_export as export
from . import bepaling_detail as bepaling_detail_mod
from . import annotatie_v2_store as store
from . import annotatie_v2_relaties as relaties
from . import bestandsnaam
from . import regelskelet
from . import graaf as graaf_mod
from . import knoopinfo as knoopinfo_mod
from . import samenhang as samenhang_mod
from . import samenhang_antwoord
from .annotatie_v2_contracts import (Batch, Beslissing, Doel, Element, ImplicietInvoer, Laagbesluiten, Relatiebesluiten,
                                     RelatieBeslissing, RelatieInvoer, Zoekvraag)
from .auth import require_client
from .grenzen import INT4_MAX
from .bron_resolver import bwb_van, snapshot_uit
from .bron_resolver import resolve_bron as _resolve_bron
from .routers.auth import actieve_userid
from .graaf_projectie_v2 import verklaringen

log = logging.getLogger(__name__)

router = APIRouter(prefix="/annotatie", tags=["annotatie-bronnodes"],
                   dependencies=[Depends(require_client)])


async def resolve_bron(doel: dict) -> dict:
    try:
        return await _resolve_bron(doel)
    except BronFout as exc:
        raise HTTPException(422, str(exc)) from exc
    except (httpx.HTTPError, ConnectionError) as exc:
        raise HTTPException(503, "De brongraaf is tijdelijk niet beschikbaar.") from exc


def doel_query(bron_iri: str = "", bwb_id: str = "", artikel: str = "", lid: str = "") -> dict:
    return dict(bron_iri=bron_iri, bwb_id=bwb_id, artikel=artikel, lid=lid)



def _provenance(element: dict) -> dict:
    """De run die het element maakte, plus – bij de hybride keten – zijn herkomstspoor per element."""
    run = element.get("geproduceerd_door") or {}
    return {**run, "trace": element["trace"]} if element.get("trace") else run

@router.get("/verklaringen")
async def get_verklaringen(actor: str = Depends(actieve_userid)):
    """Leesbare namen en uitleg van alles wat in een `trace` kan staan – klassen, begrippen, regels,
    detectiecodes, twijfelredenen, resolutie- en validatiecodes. Gegenereerd uit de methode
    (`tools/graph-qa/scripts/genereer_jas_vocabulaire.py`); de werkplek toont de naam en zet het id
    in de tooltip."""
    return verklaringen()


@router.get("/capabilities")
async def capabilities(actor: str = Depends(actieve_userid)):
    """Wat deze api kan; de werkplek toont de samenhangsgraaf alleen als `samenhang` waar is, en
    de werkgebieden alleen als `werkgebieden` waar is, de begrippen alleen als `begrippen` waar is."""
    return {"schema_versie": 2, "samenhang": True, "werkgebieden": True, "begrippen": True,
            "begrippen_voorstellen": True}


@router.get("/weergave")
async def get_weergave(doel: dict = Depends(doel_query), vorm: Literal["volledig", "lijst", "skelet"] = "volledig",
                       actor: str = Depends(actieve_userid)):
    """De weergave van een bepaling; `?vorm=lijst` (B-1) geeft per element alleen wat je beoordeelt, `?vorm=skelet` per
    afleidingsregel haar skelet en wat het mist (`regelskelet.weergave`), voor een agent of de acceptatie-MCP. De
    werkplek leest de volledige vorm."""
    view = await store.weergave(await resolve_bron(doel))
    if vorm == "skelet":
        return regelskelet.weergave(view)
    return store.lijst_weergave(view) if vorm == "lijst" else store.compacte_weergave(view)


@router.get("/samenhang")
async def get_samenhang(doel: dict = Depends(doel_query), actor: str = Depends(actieve_userid)):
    """Bronstructuur, actuele annotaties en letterlijke verwijzingen (één stap) van het artikel
    waartoe het doel behoort – voor de 3D-weergave. Zie `samenhang.py`."""
    return await samenhang_mod.samenhang(await resolve_bron(doel))


# Een overzicht opent hoogstens zoveel delen tegelijk; de werkplek blijft daaronder.
MAX_SAMENHANG_MEER = 30


@router.get("/samenhang/antwoord")
async def get_samenhang_antwoord(bron_iri: list[str] = Query(default=[]), werkgebied_id: str = "",
                                 actor: str = Depends(actieve_userid)):
    """De ketting bij een antwoord: per doel de keten erboven, het doel, één niveau eronder, de markeringen, de
    begrippen en de uitgaande verwijzingen. Zie `samenhang_antwoord.py`."""
    doelen = list(dict.fromkeys(i for i in bron_iri if i))
    if not doelen:
        raise HTTPException(422, "Geef minstens één bron_iri.")
    if len(doelen) > MAX_SAMENHANG_MEER:
        raise HTTPException(422, f"Hoogstens {MAX_SAMENHANG_MEER} doelen per verzoek.")
    try:
        return await samenhang_antwoord.antwoord(doelen, werkgebied_id)
    except (httpx.HTTPError, ConnectionError) as exc:
        raise HTTPException(503, "De brongraaf is tijdelijk niet beschikbaar.") from exc


# De redenen in `fouten` van `/samenhang/meer` zijn vaste zinnen: de tekst van een exceptie gaat niet naar de client
# (CodeQL py/stack-trace-exposure), maar naar de log. De werkplek leest per fout alleen de bron-IRI.
NIET_IN_BRONSTAND = "Bronnode bestaat niet in deze bronstand."
ONGELDIGE_BRON = "Geen bronnode te bepalen: de bron-IRI is ongeldig of dubbelzinnig."
NIET_OP_TE_BOUWEN = "De samenhang van dit doel is niet op te bouwen."


def _fout_meer(iri: str, reden: str, exc: Exception) -> dict:
    # Alleen de soort: de tekst van de fout kan de invoer dragen, en de werkplek vraagt het doel los opnieuw op.
    log.info("samenhang/meer: doel overgeslagen", extra={"reden": reden, "fout_soort": type(exc).__name__})
    return {"bron_iri": iri, "reden": reden}


#: Hoeveel bronbomen `/samenhang/meer` tegelijk ophaalt.
GELIJKTIJDIGE_BRONBOMEN = 4
GEEN_BRONBOOM = "De bronboom van deze regeling is nu niet op te halen."


def _snapshots_van(rijen: list[dict], bwb: str, iris: list[str], fouten: list[dict]) -> dict[str, dict]:
    """De snapshot per doel uit de bronrijen van zijn regeling; wat niet in de boom staat, gaat naar `fouten`."""
    snapshots: dict[str, dict] = {}
    for iri in iris:
        try:
            snapshots[iri] = snapshot_uit(rijen, bwb, {"bron_iri": iri})
        except KeyError:
            # `bouw_snapshot` kent de bronnode niet in deze bronboom (verouderd of verzonnen doel).
            fouten.append({"bron_iri": iri, "reden": NIET_IN_BRONSTAND})
        except BronFout as exc:
            fouten.append(_fout_meer(iri, ONGELDIGE_BRON, exc))
    return snapshots


async def _snapshots_meer(per_bwb: dict[str, list[str]], fouten: list[dict]) -> dict[str, dict]:
    """De snapshots van de doelen van `/samenhang/meer`: de bronbomen tegelijk (hoogstens `GELIJKTIJDIGE_BRONBOMEN`),
    de snapshots in een thread (elk is de hele boom gehasht). Een regeling die niet komt, maakt van haar doelen een
    regel in `fouten`; komt er geen enkele, dan is de graaf weg (503)."""
    grens = asyncio.Semaphore(GELIJKTIJDIGE_BRONBOMEN)

    async def bronboom(bwb: str) -> list[dict]:
        async with grens:
            return await graaf_mod.lees_rijen(bwb)
    bomen = await asyncio.gather(*(bronboom(b) for b in per_bwb), return_exceptions=True)
    snapshots: dict[str, dict] = {}
    graaf_weg = 0
    for (bwb, iris), rijen in zip(per_bwb.items(), bomen, strict=True):
        if isinstance(rijen, BronFout):
            fouten += [_fout_meer(iri, ONGELDIGE_BRON, rijen) for iri in iris]
        elif isinstance(rijen, (httpx.HTTPError, ConnectionError)):
            graaf_weg += 1
            fouten += [_fout_meer(iri, GEEN_BRONBOOM, rijen) for iri in iris]
        elif isinstance(rijen, BaseException):
            raise rijen
        else:
            snapshots.update(await asyncio.to_thread(_snapshots_van, rijen, bwb, iris, fouten))
    if per_bwb and graaf_weg == len(per_bwb):
        raise HTTPException(503, "De brongraaf is tijdelijk niet beschikbaar.")
    return snapshots


@router.get("/samenhang/meer")
async def get_samenhang_meer(bron_iri: list[str] = Query(default=[]), actor: str = Depends(actieve_userid)):
    """De samenhang van meerdere doelen in één verzoek – de delen van een overzicht. Per regeling wordt
    de bronboom één keer opgehaald (15 delen in 4 regelingen waren 15 verzoeken die elk een hele
    bronboom ophaalden; nu 4), de regelingen tegelijk en uit de cache van hun stand (`graaf.lees_rijen`).
    Per artikel één berekening en de markeringen in één lezing (`samenhang.samenhangen`): een werkgebied
    met 22 doelen in 5 regelingen liep eerst achter elkaar en kwam niet binnen de 30 s van de werkplek.
    Een doel dat niet resolvet, en een regeling waarvan de bronboom niet komt, is een regel in `fouten`,
    geen fout voor het geheel; alleen als geen enkele bronboom komt, is de graaf weg (503)."""
    doelen = list(dict.fromkeys(i for i in bron_iri if i))
    if not doelen:
        raise HTTPException(422, "Geef minstens één bron_iri.")
    if len(doelen) > MAX_SAMENHANG_MEER:
        raise HTTPException(422, f"Hoogstens {MAX_SAMENHANG_MEER} doelen per verzoek.")
    per_bwb: dict[str, list[str]] = {}
    fouten: list[dict] = []
    for iri in doelen:
        try:
            per_bwb.setdefault(bwb_van({"bron_iri": iri}), []).append(iri)
        except BronFout as exc:
            fouten.append(_fout_meer(iri, ONGELDIGE_BRON, exc))
    snapshots = await _snapshots_meer(per_bwb, fouten)
    resultaten: dict[str, dict] = {}
    for iri, uitkomst in zip(snapshots, await samenhang_mod.samenhangen(list(snapshots.values())), strict=True):
        if isinstance(uitkomst, KeyError):
            fouten.append({"bron_iri": iri, "reden": NIET_IN_BRONSTAND})
        elif isinstance(uitkomst, Exception):
            fouten.append(_fout_meer(iri, NIET_OP_TE_BOUWEN, uitkomst))
        else:
            resultaten[iri] = uitkomst
    # In de volgorde van het verzoek: het eerste doel is dat van het paneel.
    return {"resultaten": [resultaten[i] for i in doelen if i in resultaten], "fouten": fouten}


@router.get("/graaf")
async def get_graaf(request: Request, bwb_id: list[str] = Query(default=[]),
                    deel: Literal["alles", "wettekst", "annotaties"] = "alles",
                    actor: str = Depends(actieve_userid)):
    """De complete graaf – alle regelingen, of de gekozen – met structuur, verwijzingen en markeringen, of één deel:
    `wettekst` (verandert alleen bij een import) of `annotaties` (klein, vers). Zie `graaf.py`. Groot (tientallen MB JSON
    voor alles, ~1 MB gecomprimeerd).

    Als kant-en-klare JSON-bytes en niet als dict: FastAPI haalt een dict eerst door `jsonable_encoder`, en dat kostte bij
    de hele graaf (~125.000 knopen en relaties) seconden. `graaf_json` voegt gelijktijdige verzoeken samen. De wettekst
    staat al gecomprimeerd in het geheugen en gaat zo de deur uit (`GZipMiddleware` laat een antwoord met
    `Content-Encoding` met rust); alleen een client die geen gzip leest, krijgt hem uitgepakt."""
    try:
        if deel == "wettekst":
            gz = await graaf_mod.wettekst_gz(bwb_id)
            if "gzip" not in request.headers.get("accept-encoding", ""):
                return Response(await asyncio.to_thread(gzip.decompress, gz), media_type="application/json")
            return Response(gz, media_type="application/json",
                            headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
        return Response(await graaf_mod.graaf_json(bwb_id, deel), media_type="application/json")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (httpx.HTTPError, ConnectionError) as exc:
        raise HTTPException(503, "De brongraaf is tijdelijk niet beschikbaar.") from exc


class PlaatsenVraag(BaseModel):
    bron_iris: list[str] = Field(default_factory=list, max_length=graaf_mod.MAX_PLAATSEN)


@router.post("/plaatsen")
async def post_plaatsen(req: PlaatsenVraag, actor: str = Depends(actieve_userid)):
    """De plek van bepalingen in hun regeling (regeling › hoofdstuk › artikel › lid), om ze in de werkplek
    te groeperen. Zie `graaf.plaatsen`."""
    try:
        return {"plaatsen": await graaf_mod.plaatsen(req.bron_iris)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (httpx.HTTPError, ConnectionError) as exc:
        raise HTTPException(503, "De brongraaf is tijdelijk niet beschikbaar.") from exc


@router.get("/knoop")
async def get_knoop(bron_iri: str = "", actor: str = Depends(actieve_userid)):
    """Wat de kennisgraaf over één knoop weet – geldigheid, herkomst, grondslag, "genoemd in",
    begrippen, vindplaats, de verwijzingen van en naar hem, en alle triples ruw. Voor de inspector
    van de graaf; zie `knoopinfo.py`."""
    try:
        return await knoopinfo_mod.knoop_info(bron_iri)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (httpx.HTTPError, ConnectionError) as exc:
        raise HTTPException(503, "De brongraaf is tijdelijk niet beschikbaar.") from exc


@router.get("/bepaling")
async def get_bepaling(bron_iri: str = "", actor: str = Depends(actieve_userid)):
    """Wat de graaf over één bepaling weet, voor het paneel naast het gesprek: plaats in de opbouw, geldigheid, verwijzingen
    in beide richtingen, grondslag en bevoegdheid, genoemd in, gedefinieerde begrippen. Zonder model (ADR-008, *Detail bij
    een antwoord*); een haperende graaf geeft `beschikbaar: false`. Zie `bepaling_detail.py`."""
    try:
        return (await bepaling_detail_mod.bepaling_detail(bron_iri)).model_dump()
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/dekking")
async def get_dekking(doel: dict = Depends(doel_query), actor: str = Depends(actieve_userid)):
    return await store.dekking(await resolve_bron(doel))


@router.post("/lagen/batch")
async def post_batch(req: Batch, actor: str = Depends(actieve_userid)):
    return await store.batch(req, await resolve_bron(req.doel.model_dump()), actor)


@router.get("/elementen/{element_id}")
async def get_element(element_id: str, actor: str = Depends(actieve_userid)):
    """Eén element; een uniek voorvoegsel van het id (minstens 6 tekens) mag ook (`store.volledig_element_id`)."""
    element_id = await store.volledig_element_id(element_id)
    result = await store.detail(element_id)
    # De meting van de ronde hoort bij de weergave (`runs`), niet bij elk element apart.
    result["element"] = {**result["element"], "geproduceerd_door": store.zonder_meting(
        result["element"].get("geproduceerd_door") or {})}
    # DB-identiteit/historie is waarheid; actualiteit volgt uit huidige gecontroleerde bron.
    owner = result["element"]["eigenaar_iri"]
    law = BRON_IRI.fullmatch(owner)
    if law is None:
        raise HTTPException(422, "Opgeslagen bronidentiteit is ongeldig.")
    snapshot = await resolve_bron({"bwb_id": law.group(1)})
    nodes = store.nodes_van(snapshot)
    result["element"]["verouderd"] = not element_actueel(result["element"], nodes)
    result["actuele_snapshot_id"] = snapshot["snapshot_id"]
    result["bronverwijzing"].update(snapshot_id=result["snapshot_id"],
                                    historisch=result["element"]["verouderd"])
    # Wat er over dit element vastgelegd is aan relaties (ADR-011), zodat een vervolgvraag ("wie is de plichthebbende?")
    # daaruit leest in plaats van het af te leiden. Afgewezen en vervangen relaties tellen niet mee.
    result["relaties"] = await relaties.van_element(element_id)
    return result


@router.get("/elementen/{element_id}/graaf")
async def get_element_graaf(element_id: str, actor: str = Depends(actieve_userid)):
    """Technisch detail van één markering: haar RDF zoals de projectie hem schrijft, en de
    graafcontrole van haar laag. Alleen lezend; pas opgehaald als de jurist erom vraagt.

    De Turtle is `bouw_graaf` beperkt tot dit element – dezelfde functie als de projectie, dus met
    de laag- en rondecontext die het element nodig heeft, en zonder personen."""
    from .graafcontrole import controleer_laag
    from .graaf_projectie_v2 import bouw_graaf

    element_id = await store.volledig_element_id(element_id)
    result = await store.detail(element_id)
    element = result["element"]
    laag = await store.laag_detail(element["laag_id"])
    turtle = bouw_graaf(laag, [element]).serialize(format="turtle")
    return {"element_id": element_id, "laag_id": laag["id"], "turtle": turtle,
            "graafcontrole": await controleer_laag(laag["id"])}


@router.post("/elementen/{element_id}/beslissing")
async def post_beslissing(element_id: str, req: Beslissing, actor: str = Depends(actieve_userid)):
    existing = await store.detail(element_id)
    snapshot = await resolve_bron({"bron_iri": existing["element"]["eigenaar_iri"]})
    return await store.beslis(element_id, req, snapshot, actor)


class MensInvoer(BaseModel):
    doel: Doel
    snapshot_id: str
    verwachte_revisies: dict[str, int] = Field(default_factory=dict)
    element: Element


@router.post("/elementen", status_code=201)
async def post_element(req: MensInvoer, actor: str = Depends(actieve_userid)):
    batch = Batch(batch_id=uuid.uuid4().hex, doel=req.doel, snapshot_id=req.snapshot_id,
                  verwachte_revisies=req.verwachte_revisies, elementen=[req.element])
    result = await store.batch(batch, await resolve_bron(req.doel.model_dump()), actor, mens=True)
    return {"element": store.compact_element(result["elementen"][0]), "lagen": result["lagen"]}


@router.get("/diagram")
async def get_diagram(element_id: str, vorm: Literal["json", "svg"] = "json",
                      weergave: Literal["formuleringen", "begrippen"] = "formuleringen", actor: str = Depends(actieve_userid)):
    """Het 2c-diagram rond één centrale markering (Handleiding §3.4c): hetzelfde model en dezelfde tekening als in het
    werkgebiedrapport (`diagram`, `diagram_teken`), voor de werkplek of elke andere plek die het wil tonen. Alleen wat
    is vastgelegd; met `vorm=json` ook de plaatsen, met `vorm=svg` het plaatje."""
    from . import diagram as diagram_mod
    from .diagram_teken import als_svg
    from .jas_relaties import CENTRALE_KLASSEN
    e = (await store.detail(element_id))["element"]
    if e.get("klasse") not in CENTRALE_KLASSEN:
        raise HTTPException(422, {"fout": "geen_centrale_klasse",
                                  "melding": "Een diagram staat rond een rechtsbetrekking, rechtsfeit, afleidingsregel of voorwaarde."})
    # De hele samenhang binnen de bepaling (`diagram.bouw`): steeds de relaties van wat er bij kwam, zolang dat in dezelfde
    # bepaling staat; een knoop elders is een eindpunt. Begrensd, zodat een kapotte graaf geen eindeloze lus wordt.
    gezien: set[str] = set()
    nieuw = {element_id}
    rel: list[dict] = []
    for _ in range(12):
        if not nieuw:
            break
        gezien |= nieuw
        rel = await relaties.bij_elementen(gezien)
        nieuw = {k["id"] for r in rel for k in (r["van"], r["naar"])
                 if k["soort"] == "element" and k["id"] not in gezien
                 and (k.get("eigenaar_iri") or e["eigenaar_iri"]) == e["eigenaar_iri"]}
    rel = await relaties.bij_elementen(gezien | {k["id"] for r in rel for k in (r["van"], r["naar"]) if k["soort"] == "element"})

    def info(kant: dict) -> dict:
        iri = kant.get("eigenaar_iri") or (e["eigenaar_iri"] if kant["id"] == element_id else "")
        return {"waar": iri, "waar_label": _waar_label(iri)}
    d = diagram_mod.bouw({"id": element_id, "klasse": e["klasse"], "subtype": e.get("jas_subtype") or "",
                          "tekst": e.get("tekst") or "", "lifecycle": e.get("lifecycle") or ""}, rel, info)
    if vorm == "svg":
        return Response(als_svg(d, vorm=weergave), media_type="image/svg+xml")
    return _diagram_json(d, rel, weergave)


def _waar_label(iri: str) -> str:
    """Waar een knoop staat, leesbaar: de vindplaats ("Artikel 9, lid 5"), of bij een node met een knoop-id (een
    bepaling van een beleidsregel, een slottekst) haar nummer uit dat id ("bepaling 9.1") in plaats van de IRI."""
    import re
    from urllib.parse import unquote

    from bronmodel.vindplaats import vindplaats as bron_vindplaats
    if not iri:
        return ""
    if vp := bron_vindplaats(iri):
        return vp.label
    if ":id:" in iri:
        laatste = unquote(iri.rsplit(":id:", 1)[1]).rstrip("/").rsplit("/", 1)[-1]
        if m := re.search(r"divisie(\d+(?:\.\d+)*)$", laatste, re.I):
            return f"bepaling {m.group(1)}"
        if m := re.fullmatch(r"(Artikel|Lid|Slottekst|Bijlage)(.*)", laatste):
            return f"{m.group(1).lower()} {m.group(2)}".strip()
    return iri


def _diagram_json(d, rel: list[dict], weergave: Literal["formuleringen", "begrippen"] = "formuleringen") -> dict:
    """Een diagram voor de werkplek: het model, de plaatsen van de knopen en per lijn haar stuk en label, zoals de
    tekenaar ze uitrekent (`diagram_teken.lijnstukken`). De werkplek tekent dus hetzelfde plaatje als de PDF en hoeft
    zelf niets te meten. `relatie_id` maakt een lijn aanklikbaar."""
    from . import diagram as diagram_mod
    from .diagram_teken import lijnstukken
    p = diagram_mod.plaats(d, vorm=weergave)
    # Alleen een geldende relatie: een afgewezen met dezelfde kanten en hetzelfde type staat niet in het diagram.
    ids = {(r["van"]["id"], r["naar"]["id"], r["type"]): r["id"] for r in rel if r.get("lifecycle") not in ("rejected", "vervangen")}
    lijnen = [{"relatie_id": ids.get((lijn.van, lijn.naar, lijn.code), ""), "van": lijn.van, "naar": lijn.naar,
               "code": lijn.code, "lifecycle": lijn.lifecycle,
               "label": diagram_mod.labelregels(lijn.leesvorm + (f" ({lijn.volgorde})" if lijn.volgorde is not None else "")),
               "x1": round(x1, 2), "y1": round(y1, 2), "x2": round(x2, 2), "y2": round(y2, 2),
               "lx": round(lx, 2), "ly": round(ly, 2), "lb": round(lb, 2), "lh": round(lh, 2)}
              for lijn, (x1, y1, x2, y2), (lx, ly, lb, lh) in lijnstukken(d, p)]
    # Wat ontbreekt, per uitgewerkte knoop met de relatietypen en de richting (gezien vanuit die knoop), zodat de werkplek
    # het meteen kan laten aanvullen; `altijd: false` is na te gaan (`Diagram.open`, catalogus `verwacht`).
    rollen = [o.model_dump() for o in d.open]
    return {"diagram": d.model_dump(), "plaatsing": p.model_dump(), "lijnen": lijnen, "ontbreekt_rollen": rollen}


async def _bepaling_diagrammen(doel: dict) -> tuple[dict, list[dict], list[dict], list]:
    """De weergave, markeringen, relaties en diagrammen van één bepaling (`diagram.diagrammen`), gedeeld door
    `/diagrammen` en `/sluitendheid`."""
    view = await store.weergave(await resolve_bron(doel))
    markeringen = als_markeringen(view["elementen"])
    if not markeringen:
        return view, [], [], []
    rel = (await _relaties_per([markeringen]))[0]
    return view, markeringen, rel, _diagrammen_van(markeringen, rel)


def als_markeringen(elementen: list[dict]) -> list[dict]:
    """De markeringen van een bepaling zoals het diagram ze leest; verworpen en vervangen doen niet mee."""
    return [{"id": e["id"], "klasse": e.get("klasse") or "", "subtype": e.get("jas_subtype") or "",
             "tekst": e.get("tekst") or "", "lifecycle": e.get("lifecycle") or "",
             "eigenaar_iri": e.get("eigenaar_iri") or ""}
            for e in elementen if e.get("lifecycle") not in ("rejected", "vervangen")]


async def _relaties_per(groepen: list[list[dict]]) -> list[list[dict]]:
    """Tot de diepte van het diagram: de relaties van de markeringen, dan die van hun buren (ook in een andere bepaling).
    Voor meer bepalingen tegelijk in twee lezingen (`relaties.bij_elementen_per`)."""
    eigen = [{m["id"] for m in g} for g in groepen]
    eerste = await relaties.bij_elementen_per(eigen)
    buren = [{k["id"] for r in rel for k in (r["van"], r["naar"]) if k["soort"] == "element"} | e
             for rel, e in zip(eerste, eigen, strict=True)]
    return await relaties.bij_elementen_per(buren)


def _diagrammen_van(markeringen: list[dict], rel: list[dict]) -> list:
    from . import diagram as diagram_mod
    iri_van = {m["id"]: m["eigenaar_iri"] for m in markeringen}

    def info(kant: dict) -> dict:
        iri = kant.get("eigenaar_iri") or iri_van.get(kant["id"], "")
        return {"waar": iri, "waar_label": _waar_label(iri)}
    return diagram_mod.diagrammen(markeringen, rel, info)


async def sluitendheid_per_bepaling(per_bepaling: dict[str, list[dict]]) -> dict[str, dict]:
    """De maat per bepaling voor meer bepalingen tegelijk (de werkgebiedtoets, G5): dezelfde berekening als
    `GET /sluitendheid`, met de relaties, de gatbesluiten en de afgeleide begrippen elk in één lezing. Het rekenwerk van
    de diagrammen draait in een thread: het is pure Python, en de event loop deelt de api met elk verzoek. `per_bepaling`
    is bron-IRI → de elementen met hun eigenaar daarin; een bepaling zonder markeringen staat er niet in."""
    import asyncio

    from . import begrip_store, open_punt_store
    groepen = {iri: m for iri, els in per_bepaling.items() if (m := als_markeringen(els))}
    if not groepen:
        return {}
    iris = list(groepen)
    rel_per = await _relaties_per([groepen[i] for i in iris])
    ds_per = await asyncio.to_thread(lambda: [_diagrammen_van(groepen[i], r) for i, r in zip(iris, rel_per, strict=True)])
    ids = {m["id"] for g in groepen.values() for m in g}
    punten = await open_punt_store.gatbesluiten(ids)
    afgeleid = await begrip_store.afgeleide_begrippen(ids)
    return {i: await _sluitendheid(groepen[i], r, ds, punten, afgeleid)
            for i, r, ds in zip(iris, rel_per, ds_per, strict=True)}


async def _sluitendheid(markeringen: list[dict], rel: list[dict], ds: list, punten: dict | None = None,
                        afgeleid: dict | None = None) -> dict:
    """De maat per bepaling (skill relaties.md §De maat per bepaling), met de besluiten van de jurist over gaten (open
    punten *gat in de annotatie* met een rol, over alle werkgebieden). Per gat en besloten gat het open punt erbij.
    `punten` en `afgeleid` geeft wie ze al voor meer bepalingen las (`sluitendheid_per_bepaling`)."""
    from . import begrip_store
    from . import diagram as diagram_mod
    from . import open_punt_store
    ids = {m["id"] for m in markeringen}
    if punten is None:
        punten = await open_punt_store.gatbesluiten(ids)
    # Een uitvoer zonder eigen formulering is een tussenresultaat: een begrip met de rol `afgeleid` op de regel legt haar
    # vast (skill relaties.md §Een gat afhandelen, punt 3; M01 §2.2.2).
    if afgeleid is None:
        afgeleid = await begrip_store.afgeleide_begrippen(ids)
    besloten = {k for k, p in punten.items() if p["status"] != "open"} | {(i, "uitvoer") for i in afgeleid}
    s = diagram_mod.sluitendheid(markeringen, ds, rel, besloten).model_dump()
    for lijst in ("gaten", "besloten"):
        s[lijst] = [{**o, "open_punt": punten.get((o["knoop"], o["rol"])),
                     "afgeleid_begrip": afgeleid.get(o["knoop"]) if o["rol"] == "uitvoer" else None} for o in s[lijst]]
    return s


@router.get("/diagrammen")
async def get_diagrammen(doel: dict = Depends(doel_query), actor: str = Depends(actieve_userid)):
    """Alle 2c-diagrammen van een bepaling (Handleiding §3.4c), met dezelfde keuze als het werkgebiedrapport
    (`diagram.diagrammen`): één per centrale formulering die niet al in een ander diagram hangt. Voor de tab *Diagram*
    van het annotatiepaneel. Alleen wat is vastgelegd; `ontbreekt` per diagram is wat de methode nog verwacht,
    `sluitendheid` de maat van de bepaling."""
    view, markeringen, rel, ds = await _bepaling_diagrammen(doel)
    return {"bron_iri": view["doel"]["bron_iri"], "diagrammen": [_diagram_json(d, rel) for d in ds],
            "los": diagram_los(markeringen, rel), "sluitendheid": await _sluitendheid(markeringen, rel, ds)}


@router.get("/sluitendheid")
async def get_sluitendheid(doel: dict = Depends(doel_query), actor: str = Depends(actieve_userid)):
    """Alleen de maat per bepaling (gaten, losse markeringen, sluitend), voor de annotatiekaart: zonder plaatsing en
    lijnen. Dezelfde berekening als `sluitendheid` in `/diagrammen`."""
    view, markeringen, rel, ds = await _bepaling_diagrammen(doel)
    return {"bron_iri": view["doel"]["bron_iri"], **(await _sluitendheid(markeringen, rel, ds))}


def diagram_los(markeringen: list[dict], rel: list[dict]) -> list[dict]:
    from . import diagram as diagram_mod
    return diagram_mod.los(markeringen, (), rel)


@router.delete("/elementen/{element_id}")
async def delete_element(element_id: str, verwachte_revisie: int = Query(ge=0),
                         actor: str = Depends(actieve_userid)):
    return await store.verwijder(element_id, verwachte_revisie, actor)


# --- relaties tussen markeringen en impliciete partijen (ADR-011) ---------------------------------------------------

class Revisies(BaseModel):
    verwachte_revisies: dict[str, int] = Field(default_factory=dict)


@router.post("/relaties", status_code=201)
async def post_relatie(req: RelatieInvoer, actor: str = Depends(actieve_userid)):
    return await relaties.leg(req, actor)


@router.post("/relaties/{relatie_id}/beslissing")
async def post_relatie_beslissing(relatie_id: str, req: RelatieBeslissing, actor: str = Depends(actieve_userid)):
    return await relaties.beslis(relatie_id, req, actor)


@router.post("/relaties/{relatie_id}/bevestig")
async def post_relatie_bevestig(relatie_id: str, req: Revisies, actor: str = Depends(actieve_userid)):
    """Een vastgestelde relatie klopt nog na een wijziging aan een kant: ververst haar stand, ook in een geaccordeerde
    laag, zonder het oordeel te raken (`relaties.bevestig`)."""
    return await relaties.bevestig(relatie_id, req.verwachte_revisies, actor)


@router.post("/lagen/{laag_id}/relatiebesluiten")
async def post_relatiebesluiten(laag_id: str, req: Relatiebesluiten, actor: str = Depends(actieve_userid)):
    """Besluiten over de relaties van één laag in één transactie en één revisie: alles of niets. Zoals
    `lagen/{laag_id}/beslissingen` voor markeringen; het antwoord is klein."""
    return await relaties.beslis_laag(laag_id, req, actor)


@router.post("/relaties/{relatie_id}/wis")
async def post_relatie_wis(relatie_id: str, req: Revisies, actor: str = Depends(actieve_userid)):
    return await relaties.wis(relatie_id, req.verwachte_revisies, actor)


@router.post("/impliciet", status_code=201)
async def post_impliciet(req: ImplicietInvoer, actor: str = Depends(actieve_userid)):
    return await relaties.maak_impliciet(req, await resolve_bron(req.doel.model_dump()), actor)


@router.post("/impliciet/{impliciet_id}/wis")
async def post_impliciet_wis(impliciet_id: str, req: Revisies, actor: str = Depends(actieve_userid)):
    return await relaties.wis_impliciet(impliciet_id, req.verwachte_revisies, actor)


class StatusInvoer(BaseModel):
    status: str
    verwachte_revisie: int = Field(ge=0)


@router.post("/lagen/{laag_id}/status")
async def post_status(laag_id: str, req: StatusInvoer, actor: str = Depends(actieve_userid)):
    layer = await store.laag_detail(laag_id)
    snapshot = await resolve_bron({"bron_iri": layer["bron_iri"]})
    return await store.zet_status(laag_id, req.status, req.verwachte_revisie, actor, snapshot)


@router.post("/lagen/{laag_id}/beslissingen")
async def post_laagbesluiten(laag_id: str, req: Laagbesluiten, actor: str = Depends(actieve_userid)):
    """Besluiten op één laag in één transactie en één revisie: alles of niets. Het antwoord is klein: per element
    zijn stand, plus hoeveel er nog open staat."""
    layer = await store.laag_detail(laag_id)
    return await store.beslis_laag(laag_id, req, await resolve_bron({"bron_iri": layer["bron_iri"]}), actor)


@router.get("/lagen/{laag_id}/revisies")
async def get_revisies(laag_id: str, limit: int = Query(100, ge=1, le=500), actor: str = Depends(actieve_userid)):
    """De revisiehistorie van een laag, nieuwste eerst: per revisie wie, wanneer en welke acties.
    Alleen wat er gebeurde – de inhoud van de laag zoals die toen was, bewaart de api niet."""
    return await store.revisies(laag_id, limit)


@router.post("/zoeken")
async def post_zoeken(req: Zoekvraag, actor: str = Depends(actieve_userid)):
    from .annotatie_v2_zoeken import zoek
    return await zoek(req)


@router.get("/node-lagen")
async def node_lagen(mijn: bool = False, bwbId: str = "", limit: int = Query(50, ge=1, le=200),
                     offset: int = Query(0, ge=0, le=INT4_MAX),
                     werkgebied_id: str = Query("", pattern=r"^[A-Za-z0-9-]{0,64}$"),
                     actor: str = Depends(actieve_userid)):
    """De lagen, nieuwste eerst. Met `werkgebied_id` alleen die van het werkgebied, met de eenheden van de werkvoorraad
    en `volledig` (`werkgebied_annotaties.overzicht`); een onbekend werkgebied is 404."""
    if not werkgebied_id:
        return await store.overzicht(actor if mijn else None, bwbId, limit, offset)
    from . import werkgebied_annotaties, werkgebied_store, werkgebieden
    return await werkgebied_annotaties.overzicht(await werkgebied_store.haal(werkgebied_id), werkgebieden.lees_bron,
                                                 actor if mijn else None, bwbId, limit, offset)


class VerwijderInvoer(BaseModel):
    bron_iri: str
    snapshot_id: str
    verwachte_revisies: dict[str, int] = Field(default_factory=dict)


@router.post("/weergave/verwijder")
async def post_verwijder(req: VerwijderInvoer, actor: str = Depends(actieve_userid)):
    """Verwijder de annotatie van de bepaling in beeld – naar de prullenbak, en uit de graaf. Elke gebruiker
    mag dit; het staat in de audit. Zie `annotatie_v2_store.verwijder_weergave` voor wat er meegaat."""
    return await store.verwijder_weergave(await _verwijder_snapshot(req), req.verwachte_revisies, actor)


@router.post("/weergave/verwijder-impact")
async def post_verwijder_impact(req: VerwijderInvoer, actor: str = Depends(actieve_userid)):
    """Wat verwijderen kost, voor de bevestiging: markeringen (waarvan beoordeeld), relaties, en de begrippen en
    afleidingsregels die ernaar verwijzen. Verandert niets."""
    return await store.verwijder_impact(await _verwijder_snapshot(req))


@router.get("/prullenbak/{prullenbak_id}")
async def get_prullenbak(prullenbak_id: str, actor: str = Depends(actieve_userid)):
    """Een verwijderde annotatie met haar markeringen, om te vergelijken met wat er nu ligt."""
    from . import annotatie_prullenbak
    return await annotatie_prullenbak.lees(prullenbak_id)


@router.post("/prullenbak/{prullenbak_id}/terugzetten")
async def post_terugzetten(prullenbak_id: str, actor: str = Depends(actieve_userid)):
    """Zet een verwijderde annotatie terug, met haar elementen, relaties en versies; elke gebruiker mag dit, net als
    verwijderen. 409 `nieuwe_laag` als er intussen een nieuwe annotatie op dezelfde bepaling staat."""
    from . import annotatie_prullenbak
    return await annotatie_prullenbak.zet_terug(prullenbak_id, actor)


async def _verwijder_snapshot(req: VerwijderInvoer) -> dict:
    # De bewaarde snapshot eerst: verwijderen hoort niet te hangen aan de bereikbaarheid van de
    # brongraaf. Alleen als deze stand nooit is weggeschreven, vragen we hem opnieuw op.
    # De bewaarde bronboom kan bij een ander doel zijn weggeschreven (het artikel, terwijl nu een lid in
    # beeld is); het doel is hier de gevraagde bronnode.
    try:
        bewaard = await store.historische_snapshot(req.snapshot_id)
        doel = store.nodes_van(bewaard).get(req.bron_iri)
        snapshot = {**bewaard, "doel": doel} if doel else None
    except HTTPException as exc:
        if exc.status_code != 404:
            raise
        snapshot = None
    if snapshot is None:
        snapshot = await resolve_bron({"bron_iri": req.bron_iri})
        if snapshot["snapshot_id"] != req.snapshot_id:
            raise HTTPException(409, "Bronstand gewijzigd; laad opnieuw vóór verwijderen.")
    return snapshot


class ExportInvoer(BaseModel):
    bron_iri: str
    snapshot_id: str
    formaat: str = "json"


_EXPORT_MIME = {"json": "application/json", "csv": "text/csv; charset=utf-8", "pdf": "application/pdf",
                "trig": "application/trig"}


@router.post("/weergave/export")
async def post_export(req: ExportInvoer, actor: str = Depends(actieve_userid)):
    """De weergave als bestand: JSON (v4, met schema), CSV, PDF of TriG. De vorm staat in
    `annotatie_export`; hier alleen de bronstand, de audit en de keuze."""
    if req.formaat not in _EXPORT_MIME:
        raise HTTPException(422, "Kies json, csv, pdf of trig.")
    snapshot = await resolve_bron({"bron_iri": req.bron_iri})
    if snapshot["snapshot_id"] != req.snapshot_id:
        raise HTTPException(409, "Bronstand gewijzigd; laad opnieuw vóór exporteren.")
    view = await store.weergave(snapshot)
    view["audit"] = await store.audit_weergave(view)
    view["export"] = {"versie": export.EXPORT_VERSIE, "actor": actor, "op": store.db.utcnow().isoformat()}
    # Opmaken is rekenwerk (de PDF-opmaak, rdflib voor TriG): in een thread, want deze lus deelt de event loop met
    # elk ander verzoek en de api draait met één worker (F6, API-09).
    if req.formaat == "json":
        body = await asyncio.to_thread(export.json_export, view, verklaringen())
    elif req.formaat == "csv":
        body = await asyncio.to_thread(export.csv_export, view, verklaringen(), _provenance)
    elif req.formaat == "pdf":
        body = await asyncio.to_thread(export.pdf_export, view, verklaringen())
    else:
        body = await asyncio.to_thread(export.trig_export, await _laaggrafen(view))
    return bestandsnaam.download(body, _EXPORT_MIME[req.formaat],
                                 bestandsnaam.met_tijd("annotaties", req.formaat, view["export"]["op"]))


async def _laaggrafen(view: dict) -> list:
    """Per laag in de weergave de named graph zoals de projectie hem bouwt – dezelfde invoer
    (`laag_invoer`) en dezelfde `bouw_graaf`, zodat de export niets anders zegt dan de kennisgraaf."""
    from sqlalchemy import select

    from .graaf_projectie_v2 import bouw_graaf, graph_iri, laag_invoer
    uit = []
    ids = [laag["id"] for laag in view["lagen"]]
    async with store.leestransactie() as conn:
        rijen = (await conn.execute(select(store.db.annotatie_v2_lagen).where(
            store.db.annotatie_v2_lagen.c.id.in_(ids)))).mappings().all()
        for rij in sorted((dict(r) for r in rijen), key=lambda r: ids.index(r["id"])):
            elementen, dekking, relaties = await laag_invoer(conn, rij)
            graaf = await asyncio.to_thread(bouw_graaf, rij, elementen, dekking=dekking, relaties=relaties)
            uit.append((graph_iri(rij["id"]), graaf))
    return uit


@router.get("/export-schema")
async def get_export_schema(actor: str = Depends(actieve_userid)):
    """Het JSON-schema van de export (versie 4)."""
    return json.loads(export.SCHEMA_PAD.read_text(encoding="utf-8"))
