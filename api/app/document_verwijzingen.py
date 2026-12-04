"""De wetsverwijzingen in een document (plan kennis-retrieval, X1a): *noemt*, door code, bij het verwerken.

Na de extractie herkent de api in elke pagina of elk blok, in elke scope, welke bepalingen en regelingen de tekst noemt
(`bronmodel.wetsverwijzingen`: de vormen van de importer en van graph-qa, geen tweede herkenning). Per verwijzing komt
er een rij in `document_verwijzingen`, bij de chunk waarin ze begint (KR2): offsets, bronnode en status. Geen model, en
Lex ziet er nog niets van (X1b volgt).

De status zegt wat de graaf van de bronnode weet:

- `in_graaf`: de regeling staat in de graaf en het artikel (of lid) ook;
- `buiten_graaf`: het BWB-id is bekend, maar de regeling staat niet in de graaf;
- `vervallen`: het artikel staat in de graaf met de status vervallen (KR4: melden, niet weigeren);
- `onbekend`: de regeling is niet te bepalen, of de graaf kent dit artikel van die regeling niet;
- `afgeleid`: de verwijzing noemt geen regeling, maar de titel of de kop van het document precies één, en de graaf kent
  het artikel daarin.

Een lid dat de graaf niet kent, wijst naar zijn artikel: dat is minder precies, niet verkeerd. Zonder graaf herkent de
api niets (een BWB-id zonder graaf zegt niets over de status): het document houdt `verwijzingen_versie` 0 en de
bewaartaak probeert het later opnieuw (`herken_open`). Herkennen is idempotent: de rijen van een document worden
vervangen.
"""
from __future__ import annotations

import logging
import re
import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import httpx
from bronmodel.wetsverwijzingen import ARTIKEL, Namen, Regeling, Wetsverwijzing, herken, met_context, regeling_uit
from sqlalchemy import delete, insert, select, update

from . import db
from .graaf_client import sparql_select

logger = logging.getLogger("wetsanalyse.documenten")

#: Een hogere versie laat de bewaartaak de verwijzingen van elk document opnieuw herkennen.
VERSIE = 1
#: Zo lang geldt de lijst regelingen uit de graaf in dit proces (een herimport verandert hem zelden).
GELDIG_S = 600.0
#: Zoveel bronnodes per graafvraag.
PER_VRAAG = 200
#: Zoveel documenten per ronde van de bewaartaak.
PER_RONDE = 20
IN_GRAAF, BUITEN_GRAAF, VERVALLEN, ONBEKEND, AFGELEID = "in_graaf", "buiten_graaf", "vervallen", "onbekend", "afgeleid"
STATUSSEN = (IN_GRAAF, BUITEN_GRAAF, VERVALLEN, ONBEKEND, AFGELEID)
#: Alleen een bronnode in deze vorm gaat een query in (hij komt uit `bronmodel.vindplaats`, maar de graaf is de grens).
_IRI = re.compile(r"urn:bwb:BWB[RV]\d+(?::[a-z]+:[A-Za-z0-9%._~-]+)*")
_PREFIX = "PREFIX bwb: <urn:bwb-ns:>\n"


@dataclass(frozen=True)
class Graafstand:
    """Wat de herkenning van de graaf nodig heeft: de namen van de regelingen en welke erin staan."""

    namen: Namen
    regelingen: frozenset[str]


_cache: dict[str, Any] = {}


def _regelingen_query() -> str:
    return _PREFIX + (
        "SELECT ?r (SAMPLE(?c) AS ?citeertitel) (GROUP_CONCAT(DISTINCT ?a; separator=\"|\") AS ?afkortingen) "
        "WHERE { ?r a bwb:Regeling . OPTIONAL { ?r bwb:citeertitel ?c } OPTIONAL { ?r bwb:afkorting ?a } } GROUP BY ?r")


def graafstand_uit(rijen: Iterable[dict[str, str]]) -> Graafstand:
    regelingen = [Regeling(r["r"].removeprefix("urn:bwb:"), r.get("citeertitel") or "",
                           tuple(a for a in (r.get("afkortingen") or "").split("|") if a))
                  for r in rijen if (r.get("r") or "").startswith("urn:bwb:BWB")]
    return Graafstand(Namen(regelingen), frozenset(r.bwb_id for r in regelingen))


async def graafstand(client: httpx.AsyncClient) -> Graafstand:
    """De regelingen in de graaf, per proces `GELDIG_S` bewaard."""
    if (stand := _cache.get("stand")) and time.monotonic() - _cache["op"] < GELDIG_S:
        return stand
    stand = graafstand_uit(await sparql_select(client, _regelingen_query()))
    if not stand.regelingen:
        raise ConnectionError("De graaf heeft geen regelingen")
    _cache.update(stand=stand, op=time.monotonic())
    return stand


async def knoopstanden(client: httpx.AsyncClient, iris: Iterable[str]) -> dict[str, str]:
    """Per bronnode die de graaf kent zijn `bwb:status` (leeg als hij er geen heeft); een onbekende iri ontbreekt."""
    geldig = sorted({i for i in iris if _IRI.fullmatch(i)})
    uit: dict[str, str] = {}
    for i in range(0, len(geldig), PER_VRAAG):
        waarden = " ".join(f"<{iri}>" for iri in geldig[i:i + PER_VRAAG])
        query = _PREFIX + (f"SELECT ?n (SAMPLE(?s) AS ?status) WHERE {{ VALUES ?n {{ {waarden} }} ?n a ?t . "
                           "OPTIONAL { ?n bwb:status ?s } } GROUP BY ?n")
        for r in await sparql_select(client, query):
            uit[r["n"]] = r.get("status") or ""
    return uit


def te_vragen(verwijzingen: Iterable[Wetsverwijzing]) -> set[str]:
    """De bronnodes waarvan de status de graaf moet zeggen: van elk artikel het artikel en, met een lid, het lid."""
    uit: set[str] = set()
    for v in verwijzingen:
        if v.soort == ARTIKEL and v.bwb_id:
            uit |= {v.artikel_iri, v.bron_iri} - {""}
    return uit


def status_van(v: Wetsverwijzing, stand: Graafstand, knopen: dict[str, str]) -> tuple[str, str, str]:
    """(status, bronnode, graafstatus) van één verwijzing."""
    if not v.bwb_id:
        return ONBEKEND, "", ""
    if v.bwb_id not in stand.regelingen:
        return (ONBEKEND if v.afgeleid else BUITEN_GRAAF), ("" if v.afgeleid else v.bron_iri), ""
    if v.soort != ARTIKEL:
        return IN_GRAAF, v.bron_iri, ""
    artikel = v.artikel_iri
    if artikel not in knopen:
        return ONBEKEND, "", ""
    graafstatus = knopen[artikel]
    bron = v.bron_iri if v.bron_iri in knopen else artikel
    if v.afgeleid:
        return AFGELEID, bron, graafstatus
    return (VERVALLEN if graafstatus == "vervallen" else IN_GRAAF), bron, graafstatus


@dataclass(frozen=True)
class Pagina:
    nummer: int
    tekst: str
    kop: str | None
    chunks: tuple[tuple[int, int], ...]


def herken_paginas(titel: str, paginas: list[Pagina], namen: Namen) -> list[tuple[Pagina, Wetsverwijzing, int]]:
    """Per pagina de verwijzingen met de chunk waarin ze beginnen. Een verwijzing buiten elke chunk (in een kop- of
    voetregel die het masker wegliet) telt niet: die staat op elke pagina en is geen inhoud."""
    titelregeling = regeling_uit([titel], namen)
    uit = []
    for p in paginas:
        context = titelregeling or regeling_uit([p.kop], namen)
        for v in met_context(herken(p.tekst, namen), context):
            chunk = next((s for s, e in p.chunks if s <= v.start < e), None)
            if chunk is not None:
                uit.append((p, v, chunk))
    return uit


async def _lees(conn, document_id: str) -> tuple[str, list[Pagina]] | None:
    d = db.documenten.c
    titel = (await conn.execute(select(d.titel).where(d.id == document_id))).scalar()
    if titel is None:
        return None
    p, c = db.document_paginas.c, db.document_chunks.c
    per_pagina: dict[int, list[tuple[int, int]]] = {}
    for r in await conn.execute(select(c.pagina, c.start, c.eind).where(c.document_id == document_id)):
        per_pagina.setdefault(r.pagina, []).append((r.start, r.eind))
    rijen = (await conn.execute(select(p.nummer, p.tekst, p.soort).where(p.document_id == document_id)
                                .order_by(p.nummer))).all()
    from .documenten_store import koppen  # hier: documenten_store roept deze module aan na het verwerken

    soorten = [r.soort for r in rijen]
    per_kop = koppen([r.tekst for r in rijen], soorten if any(soorten) else None)
    return titel, [Pagina(r.nummer, r.tekst, kop, tuple(sorted(per_pagina.get(r.nummer, []))))
                   for r, kop in zip(rijen, per_kop, strict=True)]


async def leg_vast(document_id: str, client: httpx.AsyncClient | None = None) -> int | None:
    """Herken de verwijzingen van één document en zet ze in `document_verwijzingen` (de vorige gaan weg). Geeft het
    aantal, of None als de graaf niet te bereiken is: dan blijft alles staan en volgt een nieuwe poging."""
    engine = db.get_engine()
    async with engine.connect() as conn:
        gelezen = await _lees(conn, document_id)
    if gelezen is None:
        return None
    titel, paginas = gelezen
    try:
        async with (httpx.AsyncClient(timeout=30) if client is None else _zelfde(client)) as c:
            stand = await graafstand(c)
            gevonden = herken_paginas(titel, paginas, stand.namen)
            knopen = await knoopstanden(c, te_vragen(v for _, v, _ in gevonden))
    except (ConnectionError, httpx.HTTPError, KeyError, ValueError):
        logger.warning("document_verwijzingen_graaf_weg", extra={"categorie": "documenten", "document_id": document_id})
        return None
    rijen = []
    for p, v, chunk in gevonden:
        status, bron, graafstatus = status_van(v, stand, knopen)
        rijen.append({"document_id": document_id, "pagina": p.nummer, "start": v.start, "eind": v.eind,
                      "chunk_start": chunk, "soort": v.soort, "naam": v.naam[:300], "bwb_id": v.bwb_id,
                      "artikel": v.artikel[:32], "lid": v.lid[:16], "bron_iri": bron, "status": status,
                      "graafstatus": graafstatus})
    d = db.documenten.c
    async with engine.begin() as conn:
        # Alleen een document dat nog inhoud heeft: een verwijderd of geweigerd document krijgt geen rijen terug.
        status = (await conn.execute(select(d.status).where(d.id == document_id).with_for_update())).scalar()
        if status not in ("klaar", "ingetrokken"):
            return None
        await conn.execute(delete(db.document_verwijzingen).where(db.document_verwijzingen.c.document_id == document_id))
        if rijen:
            await conn.execute(insert(db.document_verwijzingen), rijen)
        await conn.execute(update(db.documenten).where(d.id == document_id).values(verwijzingen_versie=VERSIE))
    logger.info("document_verwijzingen_herkend", extra={
        "categorie": "documenten", "document_id": document_id, "aantal": len(rijen),
        **{f"status_{s}": sum(1 for r in rijen if r["status"] == s) for s in STATUSSEN}})
    return len(rijen)


class _zelfde:
    """Een meegegeven client als context, zonder hem te sluiten."""

    def __init__(self, client: httpx.AsyncClient):
        self.client = client

    async def __aenter__(self) -> httpx.AsyncClient:
        return self.client

    async def __aexit__(self, *_: object) -> None:
        return None


async def herken_open(limiet: int = PER_RONDE) -> int:
    """De documenten met een oudere versie van de verwijzingen opnieuw (ook wat bij het verwerken de graaf niet bereikte).
    Geeft hoeveel er lukten; 0 als er niets is, of als de graaf weg is (dan de volgende ronde)."""
    d = db.documenten.c
    async with db.get_engine().connect() as conn:
        ids = list((await conn.execute(select(d.id).where(
            d.status.in_(("klaar", "ingetrokken")), d.verwijzingen_versie < VERSIE).order_by(d.id).limit(limiet))).scalars())
    gelukt = 0
    for document_id in ids:
        if await leg_vast(document_id) is None:
            break
        gelukt += 1
    return gelukt


async def van_document(document_id: str) -> list[dict[str, Any]]:
    """De verwijzingen van één document, in volgorde (voor de meting en later voor de tools van X1b)."""
    v = db.document_verwijzingen.c
    async with db.get_engine().connect() as conn:
        rijen = await conn.execute(select(db.document_verwijzingen).where(v.document_id == document_id)
                                   .order_by(v.pagina, v.start))
        return [dict(r._mapping) for r in rijen]
