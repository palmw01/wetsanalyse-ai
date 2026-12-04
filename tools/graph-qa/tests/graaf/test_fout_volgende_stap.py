"""Toolreview X5 V4 en V10: elke fout zegt wat het model nu moet doen, en de schema's leggen hun velden uit.

`get_bepaling` en `bijlagen` gaven bij een onbekend nummer een kale zin, en een zoekterm die Lucene niet leest kwam als
ruwe `graaf_fout`. Nu een foutresultaat met `alternatief`, of een eigen code met de stap erbij.
"""
from __future__ import annotations

import json

from agent.mcp_client import MCPError
from agent.overdracht import OVERDRACHT
from agent.tools import TOOLS, dispatch, tekstfoutcode
from agent.tools.begrip_tools import BEGRIP_TOOLS
from agent.tools.document_tools import DOCUMENT_TOOLS
from agent.tools.regel_tools import REGEL_TOOLS
from tests.fakes import FakeGraph

LEIDRAAD = "BWBR0024096"


def _regeling_bestaat_maar_bepaling_niet(query: str) -> str:
    if "a bwb:Regeling" in query and "BIND(" in query:
        return json.dumps(f"?r\n<urn:bwb:{LEIDRAAD}>")
    return json.dumps("?node\t?nummer")


def test_get_bepaling_met_een_onbekend_decimaal_nummer_wijst_de_inhoudsopgave():
    uit = json.loads(dispatch("get_bepaling", FakeGraph(results=_regeling_bestaat_maar_bepaling_niet),
                              {"bwb_id": LEIDRAAD, "nummer": "99.9"}))
    assert uit["status"] == "error" and uit["reden"] == "niet_gevonden"
    assert uit["alternatief"] == {"tool": "inhoudsopgave", "args": {"bwb_id": LEIDRAAD}}
    assert "raad geen nummer" in uit["melding"]


def test_get_bepaling_met_een_heel_getal_wijst_get_artikel():
    uit = json.loads(dispatch("get_bepaling", FakeGraph(results=_regeling_bestaat_maar_bepaling_niet),
                              {"bwb_id": LEIDRAAD, "nummer": "12a"}))
    assert uit["alternatief"] == {"tool": "get_artikel", "args": {"bwb_id": LEIDRAAD, "artikel": "12a"}}


def test_een_onbekende_bijlage_wijst_de_lijst_van_bijlagen():
    uit = json.loads(dispatch("bijlagen", FakeGraph(result=json.dumps("?nummer\t?titel")),
                              {"bwb_id": LEIDRAAD, "nummer": "7"}))
    assert uit["reden"] == "niet_gevonden"
    assert uit["alternatief"] == {"tool": "bijlagen", "args": {"bwb_id": LEIDRAAD}}


def test_een_lucene_fout_zegt_hoe_het_wel_moet():
    def kapot(_query: str) -> str:
        raise MCPError("org.apache.lucene.queryparser.classic.ParseException: Cannot parse 'art 3:40 (': "
                       "Encountered \"<EOF>\"")

    out = dispatch("search_wetgeving", FakeGraph(results=kapot), {"query": "art 3:40 ("})
    assert tekstfoutcode(out) == "zoekterm_ongeldig"
    assert "gewone woorden" in out and "ParseException" not in out


def test_een_andere_graaffout_blijft_een_graaffout():
    def kapot(_query: str) -> str:
        raise MCPError("The following IRIs are not used in the data stored in GraphDB")

    assert tekstfoutcode(dispatch("search_wetgeving", FakeGraph(results=kapot), {"query": "x"})) == "graaf_fout"


def _eigenschap(tools: list[dict], naam: str, veld: str) -> dict:
    return next(t for t in tools if t["name"] == naam)["input_schema"]["properties"][veld]


def test_limit_heeft_een_uitleg_met_de_standaard():
    for tools, naam in ((BEGRIP_TOOLS, "search_begrippen"), (REGEL_TOOLS, "search_regels"),
                        (DOCUMENT_TOOLS, "zoek_in_document")):
        assert "standaard" in _eigenschap(tools, naam, "limit")["description"], naam


def test_de_velden_van_toon_bepaling_en_lees_skill_zijn_uitgelegd():
    per_naam = OVERDRACHT
    for veld in ("bwb_id", "artikel", "lid"):
        assert per_naam["toon_bepaling"].invoer[veld].get("description"), veld
    assert per_naam["lees_skill"].invoer["sectie"].get("description")


def test_elke_graaftool_met_een_zoekterm_bestaat():
    from agent.tools import _ZOEKTERM_TOOLS

    assert _ZOEKTERM_TOOLS <= {t["name"] for t in TOOLS}
