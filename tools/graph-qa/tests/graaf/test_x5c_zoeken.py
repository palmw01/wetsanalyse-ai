"""Toolreview X5 V7 en V9: wat een zoekresultaat zegt, en een lijst die niet groter is dan de vraag.

- V7: `semantic_search` gaf per treffer het label uit de index ("Lid 1", "Onderdeel a."), zonder artikel of regeling;
  het model las daarna elke treffer opnieuw om te weten waar hij stond. Nu de plek uit de IRI, het BWB-id en de
  citeertitel.
- V9: `list_regelingen` gaf standaard een pagina van ±60 regelingen (8k tekens) voor "het BWB-id van de Awb". Nu een
  filter `naam` en een standaard van 25.
"""
from __future__ import annotations

import json
from pathlib import Path

from agent.graph import queries
from agent.regelingnamen import reset_cache
from agent.tools import TOOLS, dispatch
from tests.fakes import FakeGraph, make_settings

FIXTURE = Path(__file__).parents[1] / "fixtures" / "semantic_search_turtle.txt"


def _namen(query: str) -> str:
    return json.dumps('?r\t?citeertitel\t?opschrift\n<urn:bwb:BWBR0004766>\t"Uitvoeringsregeling Invorderingswet 1990"\t')


def test_semantic_search_noemt_de_plek_de_regeling_en_haar_naam():
    reset_cache()
    g = FakeGraph(result=FIXTURE.read_text(encoding="utf-8"), results=_namen)
    g.semantic_search = lambda q, limit=10: FIXTURE.read_text(encoding="utf-8")  # type: ignore[method-assign]
    uit = json.loads(dispatch("semantic_search", g, {"query": "uitstel"}, make_settings(similarity_index="x")))
    onderdeel = uit["resultaten"][1]
    assert onderdeel["label"] == "Artikel 2, lid 3, onderdeel a"
    assert onderdeel["bwb_id"] == "BWBR0004766"
    assert onderdeel["citeertitel"] == "Uitvoeringsregeling Invorderingswet 1990"
    assert uit["resultaten"][0]["bwb_id"] == "BWBR0024096" and "citeertitel" not in uit["resultaten"][0]
    assert "begin van de tekst" in uit["toelichting"]


def test_semantic_search_zonder_namen_houdt_het_bwb_id():
    reset_cache()

    def kapot(_query: str) -> str:
        raise RuntimeError("graaf weg")

    g = FakeGraph(results=kapot)
    g.semantic_search = lambda q, limit=10: FIXTURE.read_text(encoding="utf-8")  # type: ignore[method-assign]
    uit = json.loads(dispatch("semantic_search", g, {"query": "uitstel"}, make_settings(similarity_index="x")))
    assert uit["status"] == "ok" and all("citeertitel" not in r for r in uit["resultaten"])
    assert {r["bwb_id"] for r in uit["resultaten"]} == {"BWBR0024096", "BWBR0004766"}


def test_list_regelingen_filtert_op_naam_zonder_hoofdlettergevoeligheid():
    q = queries.list_regelingen(25, naam='Awb"')
    assert 'CONTAINS(LCASE(STR(?n)), "awb\\"")' in q
    assert "bwb:afkorting ?n" in q and "bwb:citeertitel ?n" in q
    assert "FILTER EXISTS" not in queries.list_regelingen(25)


def test_list_regelingen_standaard_25_en_naam_in_het_schema():
    g = FakeGraph(result=json.dumps("?regeling\t?citeertitel"))
    dispatch("list_regelingen", g, {})
    assert "LIMIT 26" in g.queries[-1]
    schema = next(t for t in TOOLS if t["name"] == "list_regelingen")["input_schema"]
    assert "naam" in schema["properties"] and "default 25" in schema["properties"]["limit"]["description"]


def test_list_regelingen_zonder_treffer_op_naam_wijst_verder():
    uit = json.loads(dispatch("list_regelingen", FakeGraph(result=json.dumps("?regeling\t?citeertitel")),
                              {"naam": "Belastingwet"}))
    assert uit["status"] == "error" and uit["reden"] == "niet_gevonden"
    assert uit["alternatief"] == {"tool": "list_regelingen", "args": {}}
