"""De rooktest op acceptatie na de graafuitbreiding (29 nov 2026, run 1a6701d6): drie gaten tussen de graaf en de tools.

1. Een Romeins artikelnummer ("I", "Ia": de Overbruggingswet box 3) en een decimaal artikelnummer ("5.1", "10.6ter": de
   Wet IB 2001) werden als tikfout geweigerd, terwijl de importer ze als `…:artikel:I` en `…:artikel:5.1` schrijft.
2. Een fout als tekst had geen foutcode: het event zei `error` met een lege `foutcode`.
3. Een regeling in de graaf blokkeerde *Wetgeving buiten de kennisgraaf* ook voor een artikel dat de graaf niet heeft:
   twee tools die naar elkaar wijzen.
"""
from __future__ import annotations

import json

import pytest

from agent import tools
from agent.graph import queries as q
from agent.tools import wetgeving_tools as w

from fakes import FakeGraph, make_settings

IB, OBW, LEIDRAAD = "BWBR0011353", "BWBR0047702", "BWBR0024096"
_BOOL = "^^<http://www.w3.org/2001/XMLSchema#boolean>"


@pytest.mark.parametrize("nummer", ["5.1", "10.6ter", "I", "Ia", "XIV", "9", "22a", "5:2"])
def test_een_artikelnummer_zoals_de_importer_het_schrijft(nummer):
    assert q.artikel_iri(IB, nummer).endswith(f":artikel:{nummer.replace(':', '%3A')}")


@pytest.mark.parametrize("nummer", ["5 1", "via", "artikel 5", "5.", ""])
def test_geen_artikelnummer(nummer):
    with pytest.raises(ValueError):
        q.artikel_iri(IB, nummer)


def test_een_romeins_nummer_is_een_artikel_een_decimaal_nummer_zoekt_op_nummer():
    """Romeins gaat direct naar de IRI; een decimaal nummer kan een divisie van een beleidsregel zijn (Leidraad 25.1)."""
    assert q.is_artikelnummer("Ia") and not q.is_artikelnummer("5.1")
    assert "<urn:bwb:BWBR0047702:artikel:Ia>" in q.node_patroon(OBW, "Ia")
    assert 'bwb:nummer "25.1"' in q.node_patroon(LEIDRAAD, "25.1")


@pytest.mark.parametrize(("tool", "args", "iri"), [
    ("get_artikel", {"bwb_id": IB, "artikel": "5.1"}, "urn:bwb:BWBR0011353:artikel:5.1"),
    ("get_artikel", {"bwb_id": OBW, "artikel": "I"}, "urn:bwb:BWBR0047702:artikel:I"),
    ("get_lid", {"bwb_id": IB, "artikel": "5.2", "lid": "1"}, "urn:bwb:BWBR0011353:artikel:5.2:lid:1"),
])
def test_de_leestools_vragen_de_iri_van_de_importer(tool, args, iri):
    graaf = FakeGraph(result=json.dumps(f'?bestaat\t?tekst\n"true"{_BOOL}\t"Tekst."\n'))
    uit = json.loads(tools.dispatch(tool, graaf, args, make_settings()))
    assert uit["status"] == "ok", uit
    assert f"<{iri}>" in graaf.queries[0]


@pytest.mark.parametrize("nummer", ["I", "Ia"])
def test_get_bepaling_en_get_context_nemen_een_romeins_nummer(nummer):
    for tool, args in (("get_bepaling", {"bwb_id": OBW, "nummer": nummer}), ("get_context", {"bwb_id": OBW, "artikel": nummer})):
        uit = tools.dispatch(tool, FakeGraph(result=json.dumps("?x\n")), args, make_settings())
        assert "Ongeldig" not in uit, (tool, uit)


def test_een_artikel_dat_de_graaf_niet_kent_is_niet_gevonden_met_de_weg_die_wel_kan():
    """Een decimaal nummer van een beleidsregel heeft geen artikel-IRI: geen leeg 'ok', maar get_bepaling."""
    graaf = FakeGraph(results=lambda query: json.dumps(
        f'?bestaat\t?tekst\n"false"{_BOOL}\t\n' if "?bestaat" in query else "?r\n<urn:bwb:BWBR0024096>\n"))
    uit = json.loads(tools.dispatch("get_artikel", graaf, {"bwb_id": LEIDRAAD, "artikel": "25.1"}, make_settings()))
    assert uit["status"] == "error" and uit["reden"] == "niet_gevonden"
    assert uit["alternatief"] == {"tool": "get_bepaling", "args": {"bwb_id": LEIDRAAD, "nummer": "25.1"}}


@pytest.mark.parametrize(("args", "code"), [
    ({"bwb_id": IB, "artikel": "5 1"}, "ongeldige_invoer"),
    ({"artikel": "5.1"}, "ontbrekend_argument"),
])
def test_een_tekstfout_draagt_een_foutcode(args, code):
    uit = tools.dispatch("get_artikel", FakeGraph(), args, make_settings())
    assert uit.startswith("Fout bij tool 'get_artikel'") and tools.tekstfoutcode(uit) == code


@pytest.mark.parametrize(("raw", "code"), [
    ("Fout bij tool 'get_artikel' [ongeldige_invoer]: Ongeldig artikelnummer: '5 1'.", "ongeldige_invoer"),
    ("Fout bij tool get_artikel zonder code", "tool_fout"),
])
def test_het_event_van_een_tekstfout_heeft_een_foutcode(raw, code):
    from types import SimpleNamespace

    from agent.tool_execution import execute_tool

    events: list[dict] = []
    execute_tool(SimpleNamespace(begrippen=None, settings=None), {"run_id": "r"}, events.append,
                 {"id": "c1", "name": "get_artikel", "input": {"bwb_id": IB, "artikel": "5 1"}}, operation=lambda: raw)
    eind = [e for e in events if e.get("type") == "tool_execution" and e["phase"] == "end"][0]
    assert eind["status"] == "error" and eind["foutcode"] == code


def _graaf(heeft_artikel: bool):
    def antwoord(query: str) -> str:
        if "?n WHERE" in query:
            return json.dumps("?n\n" + ("<urn:bwb:BWBR0047702:artikel:I>\n" if heeft_artikel else ""))
        return json.dumps(f'?r\t?van\t?tot\n<urn:bwb:{OBW}>\t"2023-01-01"\t"9999-12-31"\n')
    return FakeGraph(results=antwoord)


def test_wetgeving_live_leest_wat_de_graaf_niet_heeft():
    """In de graaf en in de periode, maar het artikel staat er niet: dan blokkeert de graaf deze bron niet."""
    w._graaf_stand.clear()
    assert w._graafbesluit(_graaf(False), OBW, "2026-11-29", artikel="IV") is None
    w._graaf_stand.clear()
    weigering = json.loads(w._graafbesluit(_graaf(True), OBW, "2026-11-29", artikel="I"))
    assert weigering["reden"] == "in_graaf" and weigering["graaftool"]["tool"] == "get_artikel"
    w._graaf_stand.clear()


def test_een_storing_bij_de_peiling_houdt_het_besluit_uit_de_graaf():
    def antwoord(query: str) -> str:
        if "?n WHERE" in query:
            raise RuntimeError("weg")
        return json.dumps(f'?r\t?van\t?tot\n<urn:bwb:{OBW}>\t"2023-01-01"\t"9999-12-31"\n')
    w._graaf_stand.clear()
    assert json.loads(w._graafbesluit(FakeGraph(results=antwoord), OBW, "2026-11-29", artikel="I"))["reden"] == "in_graaf"
    w._graaf_stand.clear()
