"""Bronnode-projectie en echte, getypeerde SPARQL-zoekopdrachten.

Elke graph draagt zelf de DB-revisie; register én graph moeten overeenkomen.
Een zoekfout is nooit een lege annotatielaag. De API verifieert de kandidaten en
het volledige manifest tegen PostgreSQL voordat zij volledigheid claimt.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import weakref
import hashlib
from functools import lru_cache
from urllib.parse import quote
from pathlib import Path
from typing import Any

import httpx
from bronmodel.taal import BRON_IRI
from rdflib import BNode, Graph, Literal, Namespace, RDF, URIRef
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from . import db
from .annotatie_v2_contracts import is_vervangen
from .config import get_settings
from .graaf_client import repo, sparql_ask, sparql_select

JAS = Namespace("urn:jas-ns:")
OA = Namespace("http://www.w3.org/ns/oa#")
PROV = Namespace("http://www.w3.org/ns/prov#")
REGISTER = URIRef("urn:jas:graph:register:v2")
SCHEMA = URIRef("urn:jas:projectieschema:v2")
logger = logging.getLogger(__name__)
# Zwak: een slot leeft zolang iemand het vasthoudt of erop wacht, en verdwijnt daarna (anders één per id ooit).
_locks: weakref.WeakValueDictionary[str, asyncio.Lock] = weakref.WeakValueDictionary()
# Directe projectie na een commit (`na_mutatie`): alleen aan als de lus
# draait (GRAPHDB_URL gezet). De taken houden we vast, anders ruimt de garbage collector ze op.
_actief = False
_taken: set[asyncio.Task] = set()
#: Zoveel projecties lopen tegelijk na een mutatie; de rest wacht zijn beurt.
_GELIJKTIJDIG = asyncio.Semaphore(4)


VOCABULAIRE = URIRef("urn:jas:graph:vocabulaire")
VOCABULAIRE_TTL = Path(__file__).parent / "vocabulaire" / "jas-vocabulaire.ttl"
VOCABULAIRE_JSON = Path(__file__).parent / "vocabulaire" / "verklaringen.json"
VOCAB_SCHEMA = URIRef("urn:jas-ns:schema:jas-1.0.10")


def klasse_iri(naam: str) -> URIRef:
    """`Delegatiebevoegdheid en delegatie-invulling` → `urn:jas-ns:klasse:DelegatiebevoegdheidEnDelegatieInvulling`.

    Zelfde regel als `tools/graph-qa/scripts/genereer_jas_vocabulaire.slug`; `test_vocabulaire.py`
    bewaakt dat elke klasse van de api zo een concept in de vocabulaire vindt."""
    return URIRef("urn:jas-ns:klasse:" + "".join(d[:1].upper() + d[1:] for d in re.split(r"[\s\-]+", naam.strip()) if d))


@lru_cache(maxsize=1)
def vocabulaire() -> tuple[str, str]:
    """(versie, turtle) van de gegenereerde vocabulaire."""
    ttl = VOCABULAIRE_TTL.read_text(encoding="utf-8")
    versie = json.loads(VOCABULAIRE_JSON.read_text(encoding="utf-8"))["vocabulaire_versie"]
    return versie, ttl


@lru_cache(maxsize=1)
def verklaringen() -> dict:
    return json.loads(VOCABULAIRE_JSON.read_text(encoding="utf-8"))


async def zorg_voor_vocabulaire(client: httpx.AsyncClient) -> bool:
    """Zet de vocabulairegraaf neer als hij ontbreekt of een andere versie draagt. True = geschreven.

    De graaf is niet-persistent; na een herstart bouwt de reconcile-lus hem zo opnieuw op, net als de lagen."""
    versie, ttl = vocabulaire()
    if await sparql_ask(client, f"ASK {{ GRAPH <{VOCABULAIRE}> {{ <{VOCAB_SCHEMA}> "
                                f"<{JAS.vocabulaireVersie}> {_lit(versie)} }} }}"):
        return False
    r = await client.put(repo() + "/rdf-graphs/service", params={"graph": str(VOCABULAIRE)},
                         content=ttl.encode("utf-8"), headers={"Content-Type": "text/turtle"})
    r.raise_for_status()
    logger.info("annotatie_vocabulaire_geprojecteerd", extra={"versie": versie})
    return True


def graph_iri(laag_id: str) -> URIRef:
    from urllib.parse import quote
    return URIRef("urn:jas:graph:v2:" + quote(laag_id, safe=""))


def laag_iri(laag_id: str) -> URIRef:
    from urllib.parse import quote
    return URIRef("urn:jas:laag:v2:" + quote(laag_id, safe=""))


def element_iri(element_id: str) -> URIRef:
    from urllib.parse import quote
    return URIRef("urn:jas:element:" + quote(element_id, safe=""))


#: 4: relaties tussen markeringen en impliciete partijen (ADR-011).
SCHEMA_VERSIE = 4
XSD = Namespace("http://www.w3.org/2001/XMLSchema#")


def _tijd(waarde: Any) -> Literal | None:
    return Literal(str(waarde), datatype=XSD.dateTime) if waarde else None


def run_iri(run: dict) -> URIRef:
    """Eén IRI per agent-ronde, afgeleid uit de run zelf – dezelfde voor alle elementen die die ronde
    maakte, in welke laag ze ook landen."""
    sleutel = json.dumps({k: run.get(k) for k in ("model", "agent_versie", "prompt_hash", "methode_versie", "tijd")},
                         sort_keys=True, default=str)
    return URIRef("urn:jas:run:" + hashlib.sha256(sleutel.encode()).hexdigest()[:16])


def relatie_iri(relatie_id: str) -> URIRef:
    return URIRef("urn:jas:relatie:" + quote(relatie_id, safe=""))


def impliciet_iri(impliciet_id: str) -> URIRef:
    return URIRef("urn:jas:impliciet:" + quote(impliciet_id, safe=""))


def relatietype_iri(code: str) -> URIRef:
    """Het type als concept in de vocabulaire (`genereer_jas_vocabulaire.py`)."""
    return URIRef("urn:jas-ns:relatie:" + quote(code, safe="_"))


#: Het predicaat van de directe triple (alleen bij een beoordeelde relatie). Een eigen ruimte: het concept van het
#: type is geen predicaat, en `urn:jas-ns:` kent al termen als `volgorde`.
RELP = Namespace("urn:jas-ns:rel:")


def _eindpunt_iri(ep: dict) -> URIRef:
    if ep["soort"] == "bron":                    # een hele bepaling (M-1-1): de bronnode van de graaf zelf, als object
        return URIRef(ep["id"])
    return element_iri(ep["id"]) if ep["soort"] == "element" else impliciet_iri(ep["id"])


def _relaties(g: Graph, owner: URIRef, relaties: dict) -> None:
    """Relaties en impliciete partijen van de dragerlaag (ADR-011): een n-aire `jas:Relatie` met type, eindpunten,
    volgorde, lifecycle en herkomst; een directe triple `rel:<type>` alleen als een jurist de relatie beoordeelde.
    Of een eindpunt intussen veranderde, staat niet in de graaf: dat hangt af van een andere laag en zou deze graph
    onzuiver maken. De api meldt het (`veranderd` in de weergave)."""
    from .annotatie_v2_contracts import BEOORDEELD
    for p in relaties.get("impliciet") or []:
        i = impliciet_iri(p["id"])
        g.add((i, RDF.type, JAS.ImplicietElement))
        g.add((i, JAS.inLaag, owner))
        for pred, waarde in ((JAS.impliciet, p["id"]), (JAS.label, p["label"]), (JAS.toelichting, p.get("toelichting", "")),
                             (JAS.herkomst, p.get("herkomst", "mens")), (JAS.klasseNaam, p["klasse"])):
            g.add((i, pred, Literal(waarde)))
        g.add((i, JAS.klasse, klasse_iri(p["klasse"])))
        vindplaats = p.get("vindplaats") or ""
        if vindplaats:
            # Een bronnode is alleen object (invariant 1); vrije tekst blijft tekst.
            g.add((i, JAS.vindplaats, URIRef(vindplaats) if BRON_IRI.fullmatch(vindplaats) else Literal(vindplaats)))
        if p.get("zelfde_als"):
            g.add((i, JAS.zelfdeAls, element_iri(p["zelfde_als"])))   # nooit owl:sameAs (invariant 3)
    for r in relaties.get("relaties") or []:
        x = relatie_iri(r["id"])
        van, naar = _eindpunt_iri(r["van"]), _eindpunt_iri(r["naar"])
        g.add((x, RDF.type, JAS.Relatie))
        g.add((x, JAS.inLaag, owner))
        g.add((x, JAS.relatieId, Literal(r["id"])))
        g.add((x, JAS.relatietype, relatietype_iri(r["type"])))
        g.add((x, JAS.relatietypeNaam, Literal(r["type"])))
        g.add((x, JAS.van, van))
        g.add((x, JAS.naar, naar))
        g.add((x, JAS.lifecycle, Literal(r.get("lifecycle", ""))))
        g.add((x, JAS.herkomst, Literal(r.get("herkomst", ""))))
        if r.get("volgorde") is not None:
            g.add((x, JAS.volgorde, Literal(int(r["volgorde"]))))
        if r.get("toelichting"):
            g.add((x, JAS.toelichting, Literal(r["toelichting"])))
        if r.get("lifecycle") in BEOORDEELD:
            g.add((van, RELP[r["type"]], naar))


def _code_iri(ruimte: str, code: str) -> URIRef:
    return URIRef(f"urn:jas-ns:{ruimte}:" + quote(str(code), safe="-_."))


def bouw_graaf(laag: dict, elementen: list[dict], prov: bool = True, dekking: dict | None = None,
               relaties: dict | None = None) -> Graph:
    """De named graph van één laag (projectieschema 4; sinds 4 met de relaties en impliciete partijen die deze laag
    draagt, ADR-011).

    Naast de markering zelf (klasse, fragment, ankers, lifecycle) draagt hij sinds plan-herkomst PR 3b
    alles wat Postgres over haar weet en geen persoon is: de klasse als concept uit de vocabulaire,
    aandacht, herkomst, subtype, alternatieven met hun reden, de voorgestelde grenzen, de herkomst als
    PROV (de ronde, het model, de regels, twijfel, resolutie, de exacte modelvraag), de beoordelingen
    zonder actor, en per bronnode de dekking. Geen `urn:bwb:`-subject, geen schema-axioma's."""
    g = Graph()
    owner = laag_iri(laag["id"])
    g.add((owner, RDF.type, JAS.AnnotatieLaag))
    for p, v in ((JAS.laagId, laag["id"]), (JAS.revisie, laag["revisie"]),
                 (JAS.status, laag["status"]), (JAS.schemaVersie, SCHEMA_VERSIE)):
        g.add((owner, p, Literal(v)))
    g.add((owner, JAS.bepaling, URIRef(laag["bron_iri"])))
    if laag.get("snapshot_id"):
        g.add((owner, JAS.snapshotId, Literal(laag["snapshot_id"])))
    if dekking:
        _dekking(g, owner, dekking)
    if relaties:
        _relaties(g, owner, relaties)
    for element in elementen:
        _markering(g, owner, element, prov)
    return g


def _markering(g: Graph, owner: URIRef, element: dict, prov: bool) -> None:
    e = element_iri(element["id"])
    g.add((e, RDF.type, JAS.Markering))
    g.add((e, RDF.type, OA.Annotation))
    g.add((e, JAS.inLaag, owner))
    for p, value in ((JAS.elementId, element["id"]),
                     (JAS.lifecycle, element.get("lifecycle", "")),
                     (JAS.verouderd, bool(element.get("verouderd", False))),
                     (JAS.tekst, element.get("tekst", "")),
                     (JAS.toelichting, element.get("toelichting", "")),
                     (JAS.herkomst, element.get("herkomst", ""))):
        g.add((e, p, Literal(value)))
    if element["klasse"]:
        g.add((e, JAS.klasseNaam, Literal(element["klasse"])))
        g.add((e, JAS.klasse, klasse_iri(element["klasse"])))
        g.add((e, OA.motivatedBy, OA.classifying))
        g.add((e, OA.hasBody, klasse_iri(element["klasse"])))
    else:
        # Terugval: geen klasse gekozen. Geen klasseclaim in de graaf – een voorlopige klasse las
        # als een echte keuze – maar een vraag aan de jurist (W3C `oa:questioning`); de mogelijke
        # klassen staan als `jas:alternatief`.
        g.add((e, OA.motivatedBy, OA.questioning))
    if element.get("aandacht"):
        g.add((e, JAS.aandacht, Literal(element["aandacht"])))
    if element.get("jas_subtype"):
        g.add((e, JAS.subtype, Literal(element["jas_subtype"])))
    body = BNode()
    g.add((e, OA.hasBody, body))
    g.add((body, RDF.type, OA.TextualBody))
    g.add((body, RDF.value, Literal(element.get("toelichting", ""))))
    _ankers(g, e, element)
    _alternatieven(g, e, element)
    spoor = element.get("trace") or {}
    _grensopties(g, e, spoor.get("kandidaat") or {})
    if prov:
        _prov(g, e, spoor, element.get("geproduceerd_door") or {})
    _beoordelingen(g, e, element, spoor)


def _ankers(g: Graph, e: URIRef, element: dict) -> None:
    for index, anker in enumerate(element.get("ankers", [])):
        target, position, quote = BNode(), BNode(), BNode()
        g.add((e, OA.hasTarget, target))
        g.add((target, RDF.type, OA.SpecificResource))
        g.add((target, OA.hasSource, URIRef(anker["bron_iri"])))
        g.add((target, JAS.volgorde, Literal(index)))
        g.add((target, JAS.bronHash, Literal(anker["bron_hash"])))
        g.add((target, JAS.snapshotId, Literal(element.get("snapshot_id", ""))))
        g.add((target, OA.hasSelector, position))
        g.add((position, RDF.type, OA.TextPositionSelector))
        g.add((position, OA.start, Literal(anker["start"])))
        g.add((position, OA.end, Literal(anker["eind"])))
        g.add((target, OA.hasSelector, quote))
        g.add((quote, RDF.type, OA.TextQuoteSelector))
        g.add((quote, OA.exact, Literal(anker["tekst"])))


def _alternatieven(g: Graph, e: URIRef, element: dict) -> None:
    for alt in element.get("alternatieven") or []:
        a = BNode()
        g.add((e, JAS.alternatief, a))
        g.add((a, RDF.type, JAS.Alternatief))
        g.add((a, JAS.klasse, klasse_iri(alt.get("klasse", ""))))
        g.add((a, JAS.klasseNaam, Literal(alt.get("klasse", ""))))
        if alt.get("motivatie"):
            g.add((a, JAS.reden, Literal(alt["motivatie"])))


def _grensopties(g: Graph, e: URIRef, kandidaat: dict) -> None:
    bron = (kandidaat.get("span") or {}).get("bron_iri", "")
    for optie in kandidaat.get("spanopties") or []:
        o = BNode()
        g.add((e, JAS.grensoptie, o))
        g.add((o, RDF.type, JAS.Grensoptie))
        g.add((o, JAS.soort, Literal(optie.get("soort", ""))))
        g.add((o, JAS.start, Literal(int(optie["start"]))))
        g.add((o, JAS.eind, Literal(int(optie["eind"]))))
        if bron:
            g.add((o, JAS.bron, URIRef(bron)))


def _prov(g: Graph, e: URIRef, spoor: dict, run: dict) -> None:
    """Herkomst als PROV-O, zonder personen en zonder domain/range (invariant 3).

    De ronde is een `prov:Activity` met het model als `prov:SoftwareAgent`; per element een eigen
    besluit-activiteit met wie besliste (regel/model/voorrangsregel), het bewijs (regels en codes als
    IRI's in de vocabulaire), twijfel, resolutie, validatie en de exacte modelvraag. Modelherkomst is
    geen juridische autoriteit; het zegt alleen hoe het voorstel ontstond."""
    if run:
        _ronde(g, run)
    if not spoor:
        if run:
            g.add((e, PROV.wasGeneratedBy, run_iri(run)))
        return
    beslissing = spoor.get("beslissing") or {}
    activiteit = BNode()
    g.add((e, PROV.wasGeneratedBy, activiteit))
    g.add((activiteit, RDF.type, PROV.Activity))
    g.add((activiteit, RDF.type, JAS.Besluit))
    g.add((activiteit, PROV.wasAssociatedWith, URIRef("urn:jas:agent:pijplijn:" + str(spoor.get("pijplijn", "onbekend")))))
    if run:
        g.add((activiteit, PROV.wasInformedBy, run_iri(run)))
    if beslissing.get("door"):
        g.add((activiteit, JAS.beslistDoor, _code_iri("besluit", beslissing["door"])))
    g.add((activiteit, JAS.jasVersie, Literal(str(spoor.get("jas_versie", "")))))
    _bewijs(g, activiteit, spoor.get("kandidaat") or {})
    for t in spoor.get("twijfel") or []:
        g.add((activiteit, JAS.twijfel, _code_iri("twijfel", t.get("reden", ""))))
    for t in spoor.get("resolutie") or []:
        if t.get("regel"):
            g.add((activiteit, JAS.resolutieregel, _code_iri("resolutie", t["regel"])))
    for v in spoor.get("validatie") or []:
        if v.get("code"):
            g.add((activiteit, JAS.validatie, _code_iri("validatie", v["code"])))
    if spoor.get("vraag"):
        g.add((activiteit, JAS.modelvraag, Literal(str(spoor["vraag"]))))


def _ronde(g: Graph, run: dict) -> None:
    """De ronde als `prov:Activity`, met het model als `prov:SoftwareAgent`."""
    r = run_iri(run)
    g.add((r, RDF.type, PROV.Activity))
    g.add((r, RDF.type, JAS.AgentRonde))
    if run.get("model"):
        agent = URIRef("urn:jas:agent:model:" + quote(str(run["model"]), safe="-_."))
        g.add((r, PROV.wasAssociatedWith, agent))
        g.add((agent, RDF.type, PROV.SoftwareAgent))
        g.add((agent, JAS.modelNaam, Literal(str(run["model"]))))
    for p, k in ((JAS.agentVersie, "agent_versie"), (JAS.promptHash, "prompt_hash"),
                 (JAS.methodeVersie, "methode_versie"), (JAS.provider, "provider"), (JAS.modus, "modus")):
        if run.get(k):
            g.add((r, p, Literal(str(run[k]))))
    taal = ((run.get("instellingen") or {}).get("meting") or {}).get("taal_model")
    if taal:
        g.add((r, JAS.taalModel, Literal(str(taal))))
    t = _tijd(run.get("tijd"))
    if t is not None:
        g.add((r, PROV.startedAtTime, t))


def _bewijs(g: Graph, activiteit: BNode, kandidaat: dict) -> None:
    for bewijs in kandidaat.get("bewijs") or []:
        if bewijs.get("code"):
            g.add((activiteit, JAS.bewijs, _code_iri("code", bewijs["code"])))
        if bewijs.get("regel"):
            g.add((activiteit, JAS.regel, _code_iri("regel", bewijs["regel"])))
        if bewijs.get("detector"):
            g.add((activiteit, JAS.detector, Literal(str(bewijs["detector"]))))
    for klasse in kandidaat.get("mogelijke_klassen") or []:
        g.add((activiteit, JAS.mogelijkeKlasse, klasse_iri(klasse)))


def _beoordelingen(g: Graph, e: URIRef, element: dict, spoor: dict) -> None:
    """Elke beslissing van een jurist als `jas:Beoordeling`: soort, tijdstip, reden en de klassewissel.
    Nooit de actor of vrije commentaartekst – de graaf heeft geen authenticatie; wie het deed staat
    in Postgres."""
    klasse = ((spoor.get("beslissing") or {}).get("klasse")) or element.get("klasse", "")
    for i, b in enumerate(element.get("beslissingen") or []):
        n = BNode()
        g.add((e, JAS.beoordeling, n))
        g.add((n, RDF.type, JAS.Beoordeling))
        g.add((n, JAS.volgorde, Literal(i)))
        g.add((n, JAS.soort, Literal(str(b.get("type", "")))))
        t = _tijd(b.get("tijd"))
        if t is not None:
            g.add((n, PROV.atTime, t))
        if b.get("review_reason"):
            g.add((n, JAS.reden, Literal(str(b["review_reason"]))))
        nieuw = (b.get("wijziging") or {}).get("klasse")
        if nieuw and nieuw != klasse:
            if klasse:                       # na een terugval kiest de jurist; er was geen 'van'
                g.add((n, JAS.van, klasse_iri(klasse)))
            g.add((n, JAS.naar, klasse_iri(nieuw)))
            klasse = nieuw


def _dekking(g: Graph, owner: URIRef, dekking: dict) -> None:
    """Per bronnode: de detectiedimensies en de zinsdelen zonder kandidaat (met selectors)."""
    for bron_iri, meting in sorted(dekking.items()):
        d = BNode()
        g.add((owner, JAS.dekking, d))
        g.add((d, RDF.type, JAS.Dekking))
        g.add((d, JAS.bron, URIRef(bron_iri)))
        aangetroffen = meting.get("aangetroffen") or {}
        for naam, stand in sorted((meting.get("dimensies") or {}).items()):
            dim = BNode()
            g.add((d, JAS.dimensie, dim))
            g.add((dim, JAS.naam, Literal(naam)))
            g.add((dim, JAS.stand, Literal(stand)))
            # Wat er gevonden werd ('uitgevoerd' zegt alleen dát er gezocht is). Alleen als de meting
            # het draagt: een oudere laag zonder telling krijgt geen 0, want 0 betekent iets anders.
            if isinstance(aangetroffen.get(naam), int):
                g.add((dim, JAS.aantal, Literal(aangetroffen[naam])))
        # Zinsdelen zonder treffer, en – als de meting het draagt – zinsdelen die alleen als geheel
        # geraakt werden (een kandidaat over de hele zin; binnen de zin niets gevonden).
        for predicaat, sleutel in ((JAS.ongedekt, "ongedekt"), (JAS.alleenAlsGeheel, "alleen_als_geheel")):
            for deel in meting.get(sleutel) or []:
                if isinstance(deel, dict):
                    _zinsdeel(g, d, predicaat, bron_iri, deel)


def _zinsdeel(g: Graph, dekking: BNode, predicaat: URIRef, bron_iri: str, deel: dict) -> None:
    o, pos, citaat = BNode(), BNode(), BNode()
    g.add((dekking, predicaat, o))
    g.add((o, RDF.type, OA.SpecificResource))
    g.add((o, OA.hasSource, URIRef(bron_iri)))
    g.add((o, OA.hasSelector, pos))
    g.add((pos, RDF.type, OA.TextPositionSelector))
    g.add((pos, OA.start, Literal(int(deel["start"]))))
    g.add((pos, OA.end, Literal(int(deel["eind"]))))
    g.add((o, OA.hasSelector, citaat))
    g.add((citaat, RDF.type, OA.TextQuoteSelector))
    g.add((citaat, OA.exact, Literal(str(deel.get("tekst", "")))))


def _lit(value: Any) -> str:
    # JSON escaping is the SPARQL string-literal subset; never executable query input.
    return json.dumps(str(value), ensure_ascii=False)


def zoek_query(filters: dict, limit: int = 10001) -> str:
    clauses = _bron_clausules(filters) + _veld_clausules(filters)
    text = filters.get("tekst") or filters.get("query")
    if text:
        clauses.append(_tekst_clausule(filters, text))
    # Scope is validated in PostgreSQL against the canonical snapshot. Fetch IDs only;
    # multi-target annotations cannot multiply rows or split a page.
    return f'''PREFIX jas: <urn:jas-ns:>
PREFIX oa: <http://www.w3.org/ns/oa#>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX bwb: <urn:bwb-ns:>
SELECT DISTINCT ?id WHERE {{
 GRAPH <{REGISTER}> {{ <{SCHEMA}> jas:versie {SCHEMA_VERSIE} . ?laag jas:inGraaf ?g ; jas:revisie ?rev . }}
 GRAPH ?g {{
  ?laag jas:revisie ?rev ; jas:status ?laagstatus .
  ?e a jas:Markering ; jas:inLaag ?laag ; jas:elementId ?id ;
     jas:lifecycle ?lifecycle ; jas:verouderd ?verouderd ;
     jas:tekst ?tekst ; jas:toelichting ?toelichting .
  OPTIONAL {{ ?e jas:klasseNaam ?klasse }}
  {' '.join(clauses)}
 }}
}} ORDER BY ?id LIMIT {max(1, min(10001, int(limit)))}'''


def _bron_clausules(filters: dict) -> list[str]:
    """Waar de markering op ankert: het bereik, de bronnode (met of zonder wat eronder hangt) of de regeling."""
    clauses = []
    if "scoped_nodes" in filters:
        iris = filters["scoped_nodes"]
        if not all(BRON_IRI.fullmatch(str(i)) for i in iris):
            raise ValueError("Ongeldige bronscope")
        values = " ".join(URIRef(i).n3() for i in iris)
        clauses.append(f"FILTER EXISTS {{ VALUES ?geraakt {{ {values} }} ?e oa:hasTarget/oa:hasSource ?geraakt }}")
    source = filters.get("bron_iri")
    if source:
        match = BRON_IRI.fullmatch(str(source))
        if not match:
            raise ValueError("Ongeldige bronnode")
        if filters.get("scope", "subtree") == "node":
            clauses.append(f"FILTER EXISTS {{ ?e oa:hasTarget/oa:hasSource <{source}> }}")
        else:
            from bronmodel import PAD
            clauses.append(f"FILTER EXISTS {{ ?e oa:hasTarget/oa:hasSource ?bron . "
                           f"GRAPH <urn:bwb:graph:{match.group(1)}> {{ <{source}> {PAD}* ?bron }} }}")
    elif filters.get("bwb_id"):
        bwb = str(filters["bwb_id"])
        if not re.fullmatch(r"BWB[RV]\d+", bwb):
            raise ValueError("Ongeldige regeling")
        clauses.append("FILTER EXISTS { ?e oa:hasTarget/oa:hasSource ?bron . FILTER("
                       f"STR(?bron) = {_lit('urn:bwb:' + bwb)} || STRSTARTS(STR(?bron), {_lit('urn:bwb:' + bwb + ':')})"
                       ") }")
    return clauses


def _veld_clausules(filters: dict) -> list[str]:
    """De filters op de velden van de markering en haar herkomst."""
    clauses = []
    for key, var in (("jas_klassen", "klasse"), ("lifecycle", "lifecycle"),
                     ("laagstatus", "laagstatus")):
        values = filters.get(key) or []
        if values:
            clauses.append(f"FILTER(?{var} IN ({', '.join(_lit(v) for v in values)}))")
    for key, pred in (("herkomst", "herkomst"), ("aandacht", "aandacht"), ("subtype", "subtype")):
        values = filters.get(key) or []
        if values:
            clauses.append(f"?e jas:{pred} ?{key} . FILTER(?{key} IN ({', '.join(_lit(v) for v in values)}))")
    if filters.get("beslist_door"):
        door = ", ".join(_code_iri("besluit", str(v)).n3() for v in filters["beslist_door"])
        clauses.append(f"?e prov:wasGeneratedBy/jas:beslistDoor ?door . FILTER(?door IN ({door}))")
    if filters.get("met_twijfel") is not None:
        clauses.append(("FILTER EXISTS" if filters["met_twijfel"] else "FILTER NOT EXISTS")
                       + " { ?e prov:wasGeneratedBy/jas:twijfel ?twijfel }")
    if not filters.get("inclusief_verouderd", False):
        clauses.append("FILTER(?verouderd = false)")
    if not filters.get("lifecycle"):
        clauses.append('FILTER(?lifecycle != "rejected")')
    return clauses


def _tekst_clausule(filters: dict, text: str) -> str:
    field = filters.get("tekstveld", "beide")
    variables = ["tekst", "toelichting"] if field == "beide" else ["tekst" if field == "citaat" else "toelichting"]
    if filters.get("match", "bevat") == "exact":
        expressions = [f"STR(?{v}) = {_lit(text)}" for v in variables]
    else:
        expressions = [f"CONTAINS(LCASE(STR(?{v})), LCASE({_lit(text)}))" for v in variables]
    return "FILTER(" + " || ".join(expressions) + ")"


async def zoek_kandidaten(filters: dict) -> dict:
    manifest_query = f'''PREFIX jas: <urn:jas-ns:>
SELECT ?id ?rev WHERE {{ GRAPH <{REGISTER}> {{ <{SCHEMA}> jas:versie {SCHEMA_VERSIE} .
 ?laag jas:inGraaf ?g ; jas:revisie ?rev ; jas:laagId ?id . }}
 GRAPH ?g {{ ?laag jas:revisie ?rev ; jas:schemaVersie {SCHEMA_VERSIE} . }} }}'''
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            if not await sparql_ask(client, f"ASK {{ GRAPH <{REGISTER}> {{ <{SCHEMA}> <{JAS.versie}> {SCHEMA_VERSIE} }} }}"):
                return {"ids": [], "manifest": {}, "beschikbaar": False, "reden": "projectie_herstelt"}
            before = await sparql_select(client, manifest_query)
            ids = await sparql_select(client, zoek_query(filters))
            after = await sparql_select(client, manifest_query)
        manifest = {r["id"]: int(r["rev"]) for r in after}
        return {"ids": [r["id"] for r in ids[:10000]], "manifest": manifest, "beschikbaar": True,
                "truncated": len(ids) > 10000,
                "gewijzigd": {r["id"]: int(r["rev"]) for r in before} != manifest}
    except (httpx.HTTPError, ConnectionError, ValueError) as exc:
        logger.warning("annotatiezoekgraaf_onbeschikbaar", extra={"fouttype": type(exc).__name__})
        return {"ids": [], "manifest": {}, "beschikbaar": False, "reden": "graaf_onbeschikbaar"}


# Na een schemawijziging staat de oude versie nog in het register; die hoort er niet naast te staan.
_OUDE_SCHEMAVERSIES = (f"DELETE {{ GRAPH <{REGISTER}> {{ <{SCHEMA}> <{JAS.versie}> ?v }} }} WHERE {{ "
                       f"GRAPH <{REGISTER}> {{ <{SCHEMA}> <{JAS.versie}> ?v FILTER(?v != {SCHEMA_VERSIE}) }} }};\n")


async def laag_invoer(conn, laag: dict) -> tuple[list[dict], dict, dict]:
    """Wat `bouw_graaf` voor deze laag nodig heeft: de elementen, de structurele dekking van de
    recentste batch op dezelfde bronstand (snapshot), en de relaties en impliciete partijen die de laag draagt.
    Eén functie voor projectie én graafcontrole, zodat die twee nooit uit verschillende invoer bouwen."""
    # Een vervangen element is niet actueel en hoort niet in de graaf (Postgres bewaart het als historie).
    elementen = [e for e in (await conn.execute(select(db.annotatie_v2_elementen.c.inhoud).where(
        db.annotatie_v2_elementen.c.laag_id == laag["id"]))).scalars().all() if not is_vervangen(e)]
    rijen = (await conn.execute(select(db.annotatie_v2_dekking.c.inhoud).where(
        db.annotatie_v2_dekking.c.snapshot_id == laag.get("snapshot_id", "")))).scalars().all()
    eigen = {i for e in elementen for i in [e.get("eigenaar_iri")] if i} | {laag["bron_iri"]}
    dekking: dict[str, tuple[str, dict]] = {}
    for inhoud in rijen:
        tijd = str(inhoud.get("tijd", ""))
        for iri, meting in (inhoud.get("structureel") or {}).items():
            if iri in eigen and tijd >= dekking.get(iri, ("", {}))[0]:
                dekking[iri] = (tijd, meting)
    # Een vervangen relatie gaat, net als een vervangen element, niet de graaf in (ADR-011, voorstellen van de keten).
    relaties = {naam: sorted((dict(r) for r in (await conn.execute(select(tabel.c.inhoud).where(
        tabel.c.laag_id == laag["id"]))).scalars().all() if r.get("lifecycle") != "vervangen"), key=lambda r: r["id"])
        for naam, tabel in (("relaties", db.annotatie_v2_relaties), ("impliciet", db.annotatie_v2_impliciet))}
    return elementen, {iri: m for iri, (_t, m) in dekking.items()}, relaties


def _turtle(laag: dict, elements: list, dekking: dict, relaties: dict) -> bytes:
    """De graph van één laag als Turtle; rekenwerk voor een thread."""
    return bouw_graaf(laag, elements, dekking=dekking, relaties=relaties).serialize(format="turtle").encode()


#: Hoe vaak een projectie opnieuw begint als de laag tijdens het schrijven veranderde. Daarna neemt de lus hem mee.
POGINGEN = 3


async def projecteer(laag_id: str) -> bool:
    """Schrijf één laag naar de graaf, zonder tijdens de HTTP naar GraphDB een rijslot of databaseverbinding vast te
    houden (F5, API-05): een hangende GraphDB blokkeert dan geen besluit van een jurist.

    Lezen, schrijven, en daarna pas vastleggen dat deze revisie geprojecteerd is, en alleen als de laag intussen niet
    veranderde. Veranderde hij wel, dan begint de projectie opnieuw met de nieuwe stand. Zo overschrijft een oudere
    projector een nieuwere laag hooguit even: hij ziet het bij de controle erna en schrijft de nieuwe stand alsnog,
    en valt hij uit, dan ziet de lus de oude revisie in het register."""
    async with _locks.setdefault(laag_id, asyncio.Lock()):
        for _ in range(POGINGEN):
            async with db.get_engine().connect() as conn:
                row = (await conn.execute(select(db.annotatie_v2_lagen).where(
                    db.annotatie_v2_lagen.c.id == laag_id))).mappings().first()
                if row is None:
                    return False
                laag = dict(row)
                elements, dekking, relaties = await laag_invoer(conn, laag)
            # rdflib is pure Python: in een thread, want deze lus deelt de event loop met elk verzoek.
            data = await asyncio.to_thread(_turtle, laag, elements, dekking, relaties)
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.put(repo() + "/rdf-graphs/service", params={"graph": str(graph_iri(laag_id))},
                                     content=data,
                                     headers={"Content-Type": "text/turtle"})
                r.raise_for_status()
                # Update only this registry entry: parallel different-layer projectors cannot
                # overwrite each other's registry contributions.
                owner = laag_iri(laag_id).n3()
                statement = _OUDE_SCHEMAVERSIES + f'''PREFIX jas: <urn:jas-ns:>
DELETE {{ GRAPH <{REGISTER}> {{ {owner} ?p ?o }} }}
INSERT {{ GRAPH <{REGISTER}> {{
 <{SCHEMA}> jas:versie {SCHEMA_VERSIE} . {owner} jas:inGraaf {graph_iri(laag_id).n3()} ;
 jas:laagId {_lit(laag_id)} ; jas:revisie {int(laag['revisie'])} .
}} }} WHERE {{ OPTIONAL {{ GRAPH <{REGISTER}> {{ {owner} ?p ?o }} }} }}'''
                r = await client.post(repo() + "/statements", data={"update": statement})
                r.raise_for_status()
            async with db.get_engine().begin() as conn:
                gezet = await conn.execute(update(db.annotatie_v2_lagen).where(
                    db.annotatie_v2_lagen.c.id == laag_id, db.annotatie_v2_lagen.c.revisie == laag["revisie"],
                ).values(geprojecteerd_revisie=laag["revisie"]))
                if gezet.rowcount:
                    return True
                bestaat = (await conn.execute(select(db.annotatie_v2_lagen.c.id).where(
                    db.annotatie_v2_lagen.c.id == laag_id))).first() is not None
            if not bestaat:
                # Gewist terwijl we schreven: dan hoort ook de graph die we net neerzetten weg.
                await verwijder_projecties([laag_id])
                return False
        return False


def activeer(aan: bool) -> None:
    global _actief
    _actief = aan


async def stop() -> None:
    activeer(False)
    for taak in list(_taken):
        taak.cancel()
    await asyncio.gather(*_taken, return_exceptions=True)


def na_mutatie(laag_ids) -> None:
    """Best-effort, op de achtergrond, direct na de commit. Een GraphDB die hapert mag geen beslissing
    van een jurist laten falen: mislukt het, dan blijft de laag vuil en neemt `lus` hem mee."""
    if not _actief:
        return

    async def _doe(laag_id: str):
        try:
            # Een bulkbesluit raakt veel lagen tegelijk: niet allemaal tegelijk naar GraphDB.
            async with _GELIJKTIJDIG:
                await projecteer(laag_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("annotatie_v2_projectie_uitgesteld",
                           extra={"laag_id": laag_id, "fouttype": type(exc).__name__})

    for laag_id in dict.fromkeys(laag_ids):
        taak = asyncio.get_running_loop().create_task(_doe(laag_id))
        _taken.add(taak)
        taak.add_done_callback(_taken.discard)


def is_verbindingsfout(exc: Exception) -> bool:
    """Ligt GraphDB of de database eruit? Dan raakt het elke volgende rij ook, en stopt de ronde: anders wacht elke
    rij een time-out af. Al het andere is een fout in die ene laag, en die houdt de rest niet op."""
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code >= 500
    return isinstance(exc, (httpx.TransportError, SQLAlchemyError, OSError))


async def reconcile() -> int:
    async with db.get_engine().connect() as conn:
        lagen = (await conn.execute(select(db.annotatie_v2_lagen))).mappings().all()
    # Actual graph revisions detect loss even if PostgreSQL still says 'projected'.
    state = await zoek_kandidaten({"limit": 1})
    manifest = state.get("manifest", {})
    count = 0
    for row in lagen:
        if manifest.get(row["id"]) != row["revisie"] or row["geprojecteerd_revisie"] != row["revisie"]:
            try:
                count += bool(await projecteer(row["id"]))
            except Exception as exc:  # noqa: BLE001
                if is_verbindingsfout(exc):
                    raise
                logger.warning("annotatie_v2_laag_niet_geprojecteerd",
                               extra={"laag_id": row["id"], "fouttype": type(exc).__name__})
    if not lagen:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(repo() + "/statements", data={"update":
                _OUDE_SCHEMAVERSIES + f"INSERT DATA {{ GRAPH <{REGISTER}> {{ <{SCHEMA}> <{JAS.versie}> {SCHEMA_VERSIE} }} }}"})
            r.raise_for_status()
    await verwijder_verweesde_projecties()
    async with httpx.AsyncClient(timeout=20) as client:
        await zorg_voor_vocabulaire(client)
    return count


def _verwijder_statement(layer_id: str) -> str:
    return f"""DROP SILENT GRAPH {graph_iri(layer_id).n3()};
DELETE WHERE {{ GRAPH <{REGISTER}> {{ {laag_iri(layer_id).n3()} ?p ?o }} }}"""


async def verwijder_projecties(laag_ids: list[str]) -> str:
    """Haal de graphs van verwijderde lagen direct weg, na de commit in Postgres.

    Best-effort: `"verwijderd"`, `"uit"` (geen graaf geconfigureerd) of `"volgt"` (GraphDB haperde;
    de reconcile-lus ruimt verweesde projecties op). Een laag-id is een uuid die nooit terugkomt, dus
    een nieuwe annotatie op dezelfde bepaling kan hier niet mee botsen."""
    if not get_settings().graphdb_url:
        return "uit"
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            for laag_id in laag_ids:
                r = await client.post(repo() + "/statements", data={"update": _verwijder_statement(laag_id)})
                r.raise_for_status()
    except (httpx.HTTPError, ConnectionError) as exc:
        logger.warning("annotatie_v2_verwijderen_uitgesteld", extra={"fouttype": type(exc).__name__,
                                                                     "aantal": len(laag_ids)})
        return "volgt"
    logger.info("annotatie_v2_projectie_verwijderd", extra={"aantal": len(laag_ids)})
    return "verwijderd"


async def verwijder_verweesde_projecties(limit: int = 50) -> int:
    """Ruim uitsluitend geregistreerde v2-afgeleiden zonder Postgres-laag op.

Het globale schrijversslot dekt alleen de toets of de laag bestaat; de DROP naar
GraphDB loopt erbuiten. Komt de laag intussen terug (terugzetten uit de
prullenbak houdt het laag-id), dan ziet de toets erna dat en projecteert hij haar
opnieuw.
"""
    from .annotatie_v2_store import schrijftransactie
    query = f'''PREFIX jas: <urn:jas-ns:>
SELECT ?id ?laag ?g WHERE {{ GRAPH <{REGISTER}> {{
  ?laag jas:laagId ?id ; jas:inGraaf ?g .
}} }} ORDER BY ?id'''
    removed = 0
    async with db.get_engine().connect() as conn:
        live_ids = set((await conn.execute(select(db.annotatie_v2_lagen.c.id))).scalars())
    async with httpx.AsyncClient(timeout=20) as client:
        registered = await sparql_select(client, query)
        for item in registered:
            if removed >= limit:
                break
            layer_id = item.get("id", "")
            if layer_id in live_ids:
                continue  # normale lagen vragen geen exclusief schrijversslot
            if (not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", layer_id)
                    or item.get("laag") != str(laag_iri(layer_id))
                    or item.get("g") != str(graph_iri(layer_id))):
                continue  # nooit een willekeurige of legacy-graaf uit registratiegegevens wissen
            # Onder het slot alleen de toets; de DROP naar GraphDB loopt erbuiten, zodat een hangende GraphDB geen besluit
            # van een jurist laat wachten (F5, API-05; review api 28 nov 2026).
            async with schrijftransactie() as conn:
                exists = (await conn.execute(select(db.annotatie_v2_lagen.c.id).where(
                    db.annotatie_v2_lagen.c.id == layer_id))).first()
            if exists:
                continue
            response = await client.post(repo() + "/statements", data={"update": _verwijder_statement(layer_id)})
            response.raise_for_status()
            removed += 1
            # Intussen teruggezet (de prullenbak houdt het laag-id): dan hoort de graph er weer te staan.
            async with db.get_engine().connect() as conn:
                terug = (await conn.execute(select(db.annotatie_v2_lagen.c.id).where(
                    db.annotatie_v2_lagen.c.id == layer_id))).first()
            if terug:
                await projecteer(layer_id)
    if removed:
        logger.info("annotatie_v2_verweesde_projecties_verwijderd", extra={"aantal": removed})
    return removed


async def lus(interval: float = 30, controle_elke: int = 10) -> None:
    ronde = 0
    while True:
        try:
            count = await reconcile()
            if count:
                logger.info("annotatie_v2_geprojecteerd", extra={"aantal": count})
            # Elke paar rondes de lichte graafcontrole (zonder SHACL): een logregel met
            # `annotatie_graaf_afwijking`, zodat Grafana een graaf die stil uit de pas loopt laat zien.
            ronde += 1
            if ronde % controle_elke == 0:
                from .graafcontrole import log_stand
                await log_stand()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("annotatie_v2_projectie_uitgesteld", extra={"fouttype": type(exc).__name__})
        # De begrippengraphs (fase F3) lopen in dezelfde lus mee, met een eigen vangnet: een fout in
        # de ene projectie houdt de andere niet op.
        try:
            from .begrip_projectie import reconcile as begrippen_reconcile
            await begrippen_reconcile()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("begrippen_projectie_uitgesteld", extra={"fouttype": type(exc).__name__})
        await asyncio.sleep(interval)
