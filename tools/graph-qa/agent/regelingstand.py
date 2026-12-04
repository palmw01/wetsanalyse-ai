"""De rang en de geldigheid van een regeling uit de graaf, op de bepalingen van een antwoord (ADR-020, F2).

De graaftools geven per bepaling de tekst, niet de `bwb:soort` en de toestand van haar regeling. Die haalt de code hier
op, met één SPARQL-query per antwoord voor de regelingen die het toont, en zet `rang` en `geldigheid` op elke bepaling van
een wettekstblok en `rang` op elke bron van de contenttoets. Het model ziet de query niet: het verzoek, de trace en de
tekst van het antwoord blijven gelijk. Een fout of een regeling die de graaf niet kent, laat de velden leeg (None): een
onbekende rang is eerlijker dan een geraden.

De soort van een regeling verandert niet binnen een graafstand, de toestand wel bij de wekelijkse import: de cache houdt
een uur (`VERS_S`).
"""
from __future__ import annotations

import copy
import logging
import re
import time
from collections.abc import Iterator
from typing import Any

from bronmodel.rang import geldigheid, rang

from . import procestoestand
from .graph.results import parse_select
from .ports import GraphPort

logger = logging.getLogger(__name__)

VERS_S = 3600
_BWB_IN_IRI = re.compile(r"^urn:bwb:(BWB[RV]\d+)(?::|$)")
#: BWB-id → (tijd, stand); None als de graaf de regeling niet kende (ook dat hoeft niet elke beurt opnieuw).
_CACHE: dict[str, tuple[float, dict[str, str] | None]] = {}
_CACHE_MAX = 2048


def reset_cache() -> None:
    """Leeg de stand van dit proces (voor tests; `procestoestand`)."""
    _CACHE.clear()


procestoestand.registreer(__name__, reset_cache)


def _query(bwbs: list[str]) -> str:
    waarden = " ".join(f"(<urn:bwb:{b}> <urn:bwb:graph:{b}>)" for b in bwbs)
    return (
        "PREFIX bwb: <urn:bwb-ns:>\n"
        "SELECT ?r (MIN(?s) AS ?soort) (MIN(?v) AS ?geldigVanaf) (MIN(?t) AS ?geldigTot) WHERE {\n"
        f"  VALUES (?r ?g) {{ {waarden} }}\n"
        "  GRAPH ?g { OPTIONAL { ?r bwb:soort ?s } OPTIONAL { ?r bwb:geldigVanaf ?v }"
        " OPTIONAL { ?r bwb:geldigTot ?t } }\n"
        "} GROUP BY ?r"
    )


def stand(graph: GraphPort, bwbs: list[str]) -> dict[str, dict[str, str]]:
    """BWB-id → {soort, geldigVanaf, geldigTot} voor de regelingen die de graaf kent. Een fout kost alleen de velden."""
    nu = time.monotonic()
    gevraagd = sorted(set(bwbs))
    if nieuw := [b for b in gevraagd if b not in _CACHE or nu - _CACHE[b][0] > VERS_S]:
        try:
            rijen = parse_select(graph.sparql(_query(nieuw)))
        except Exception:  # noqa: BLE001 - een rang mag het antwoord nooit breken
            logger.warning("regelingstand niet opgehaald", extra={"aantal": len(nieuw)}, exc_info=True)
            rijen = []
        if len(_CACHE) + len(nieuw) > _CACHE_MAX:
            _CACHE.clear()
        if rijen:  # een fout is geen "kent de graaf niet": dan niets bewaren
            _CACHE.update((b, (nu, None)) for b in nieuw)
        for rij in rijen if isinstance(rijen, list) else []:
            if isinstance(rij, dict) and (m := _BWB_IN_IRI.match(str(rij.get("r", "")))):
                _CACHE[m.group(1)] = (nu, {k: str(rij.get(k) or "") for k in ("soort", "geldigVanaf", "geldigTot")})
    return {b: s for b in gevraagd if b in _CACHE and (s := _CACHE[b][1]) is not None}


def _wettekst(antwoord: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Elke bepaling van een wettekstblok."""
    for blok in antwoord.get("blokken") or []:
        if isinstance(blok, dict) and blok.get("soort") == "wettekst":
            yield from (x for x in blok.get("items") or [] if isinstance(x, dict))


def _toetsbronnen(antwoord: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Elke bron van een bevinding of een ontbrekend punt van de contenttoets."""
    for blok in antwoord.get("blokken") or []:
        if isinstance(blok, dict) and blok.get("soort") == "contenttoets":
            for deel in [*(blok.get("bevindingen") or []), *(blok.get("ontbreekt") or [])]:
                yield from (x for x in (deel.get("bronnen") if isinstance(deel, dict) else None) or [] if isinstance(x, dict))


def _bwb(item: dict[str, Any]) -> str:
    m = _BWB_IN_IRI.match(str((item.get("vindplaats") or {}).get("iri", "")))
    return m.group(1) if m else ""


def met_rang(antwoord: dict[str, Any], graph: GraphPort | None) -> dict[str, Any]:
    """Het antwoord met `rang` en `geldigheid` op de bepalingen en `rang` op de bronnen van de contenttoets, uit de graaf.
    Zonder bepaling of zonder graaf is het antwoord ongewijzigd (en volgt er geen query)."""
    if not antwoord or graph is None:
        return antwoord
    uit = copy.deepcopy(antwoord)
    bepalingen, bronnen = list(_wettekst(uit)), list(_toetsbronnen(uit))
    bwbs = [b for x in (*bepalingen, *bronnen) if (b := _bwb(x))]
    if not bwbs:
        return antwoord
    standen = stand(graph, bwbs)
    is_bepaling = {id(x) for x in bepalingen}
    for x in (*bepalingen, *bronnen):
        if (s := standen.get(_bwb(x))) is None:
            continue
        r = rang("wettekst", soort=s["soort"])
        x["rang"] = int(r) if r is not None else None
        if id(x) in is_bepaling:
            x["geldigheid"] = geldigheid("wettekst", s).model_dump()
    return uit
