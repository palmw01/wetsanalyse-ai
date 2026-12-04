"""`agent/ketenmeting.py`: schakels, leemtes en de rang van de bronnen per beurt, als veld `keten` van `beurt_meting`."""
from __future__ import annotations

import asyncio
import json
import logging
from types import SimpleNamespace

import pytest

from agent import tools
from agent.beurtmeting import gemeten
from agent.ketenmeting import ALLEEN_MET_DOEL, RANGEN, VERBINDINGEN, Ketenteller
from agent.models import Verbruiksmeter
from agent.observability import JsonFormatter
from eval import bronketen


def _einde(tool, aantal=1, status="ok", doel=None):
    return {"type": "tool_execution", "phase": "end", "tool": tool, "status": status, "aantal": aantal,
            "doel": {"bwb_id": "BWBR0004770", "artikel": "25"} if doel is None else doel}


def _teller(*events) -> dict:
    t = Ketenteller()
    for e in events:
        t.zie(e)
    return t.als_dict()


def test_elke_tool_bestaat_en_elke_verbinding_staat_in_de_ketenset():
    assert set(VERBINDINGEN) <= {t["name"] for t in tools.TOOLS}
    assert ALLEEN_MET_DOEL <= set(VERBINDINGEN)
    assert set(VERBINDINGEN.values()) <= set(bronketen.laad_set()["verbindingen"])


def test_een_schakel_vond_iets_en_een_leemte_niets():
    uit = _teller(_einde("verwijst_naar_deze", 3), _einde("grondslagen", 0), _einde("follow_verwijzingen", 2),
                  _einde("get_artikel", 4))
    assert (uit["schakels"], uit["leemtes"]) == (2, 1)
    assert uit["per_verbinding"] == {"berust_op": {"gevonden": 0, "leeg": 1},
                                     "verwijst_naar": {"gevonden": 2, "leeg": 0}}


def test_een_start_een_fout_of_vrij_zoeken_telt_niet():
    uit = _teller({**_einde("verwijst_naar_deze"), "phase": "start"}, _einde("geldigheid", status="error"),
                  _einde("zoek_uitspraken", 5, doel={}), _einde("zoek_uitspraken", 5))
    assert (uit["schakels"], uit["leemtes"]) == (1, 0)
    assert uit["per_verbinding"] == {"past_toe": {"gevonden": 1, "leeg": 0}}


def test_de_rang_komt_van_de_blokken_en_elke_bron_telt_een_keer():
    antwoord = {"blokken": [
        {"soort": "wettekst", "bepalingen": [
            {"vindplaats": {"iri": "urn:bwb:BWBR0004770:artikel:25"}, "rang": 1},
            {"vindplaats": {"iri": "urn:bwb:BWBR0004770:artikel:25"}, "rang": 1},
            {"vindplaats": {"iri": "urn:bwb:BWBR0024096:artikel:25"}, "rang": 2}]},
        {"soort": "extern", "id": "ECLI:NL:HR:2023:1", "rang": 3, "passages": []},
        {"soort": "extern", "id": "doc:x", "rang": None},
        {"soort": "toelichting", "rang": True, "tekst": "geen bron"},
        {"soort": "leemte", "tekst": "Lex vond geen standpunt."}]}
    uit = _teller({"type": "antwoord", "antwoord": antwoord})
    assert uit["rang"] == {"1": 1, "2": 1, "3": 1} and uit["leemteblokken"] == 1
    assert set(uit["rang"]) <= set(RANGEN)


def test_zonder_rang_op_de_blokken_en_zonder_antwoord_is_de_rang_leeg():
    assert _teller({"type": "antwoord", "antwoord": {"blokken": [{"soort": "wettekst", "bepalingen": []}]}})["rang"] == {}
    assert _teller({"type": "token", "content": "tekst"}) == {
        "schakels": 0, "leemtes": 0, "leemteblokken": 0, "per_verbinding": {}, "rang": {}}


def test_het_laatste_antwoord_van_de_beurt_telt():
    eerste = {"blokken": [{"soort": "leemte", "tekst": "a"}, {"soort": "extern", "id": "x", "rang": 5}]}
    tweede = {"blokken": [{"soort": "extern", "id": "y", "rang": 1}]}
    uit = _teller({"type": "antwoord", "antwoord": eerste}, {"type": "antwoord", "antwoord": tweede})
    assert uit["rang"] == {"1": 1} and uit["leemteblokken"] == 0


# --- op de logregel en het meting-event ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _log(caplog):
    caplog.set_level(logging.INFO, logger="graph_qa.beurt")


def _draai(*events):
    meter = Verbruiksmeter()
    meter.route = "centraal"

    async def stroom():
        for e in events:
            yield e

    async def lus():
        return [e async for e in gemeten(stroom(), meter=meter, run=SimpleNamespace(run_id="r1", stop_gevraagd=False),
                                         gesprek_id="g1", model="m")]

    return asyncio.run(lus())


def test_de_keten_staat_op_de_regel_en_het_event_zonder_inhoud(caplog):
    geheim = "artikel 25 van de Invorderingswet 1990 zegt"
    uit = _draai(_einde("verwijst_naar_deze", 2), _einde("grondslagen", 0),
                 {"type": "antwoord", "antwoord": {"blokken": [
                     {"soort": "extern", "id": "ECLI:NL:HR:2023:1", "rang": 3, "passages": [{"tekst": geheim}]}]}},
                 {"type": "token", "content": geheim}, {"type": "done"})
    [meting] = [e for e in uit if e["type"] == "meting"]
    [regel] = [r for r in caplog.records if r.getMessage() == "beurt_meting"]
    verwacht = {"schakels": 1, "leemtes": 1, "leemteblokken": 0, "rang": {"3": 1},
                "per_verbinding": {"berust_op": {"gevonden": 0, "leeg": 1}, "verwijst_naar": {"gevonden": 1, "leeg": 0}}}
    assert meting["keten"] == regel.keten == verwacht
    tekst = JsonFormatter().format(regel)
    assert geheim not in tekst and "ECLI" not in tekst
    assert json.loads(tekst)["keten"]["rang"] == {"3": 1}
