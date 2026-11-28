"""De toetsen die Kamerstukken en Staatsblad en Staatscourant delen (`sru_zoeken`, 28 nov 2026): dezelfde fout met dezelfde
melding in beide zoektools."""
from __future__ import annotations

import json

import pytest

from agent.tools import bekendmaking_tools as bm, kamerstuk_tools as ks
from agent.tools.sru_zoeken import LIMIT, eerste_fout, toets_aantal, toets_periode, toets_relevantie, toets_tekst


def _reden(uit: str) -> str:
    return json.loads(uit)["reden"] if uit else ""


def test_de_periode_wordt_datums():
    assert toets_periode("2024", "2024-02") == ("2024-01-01", "2024-02-29")
    assert toets_periode("", "") == ("", "")
    assert _reden(toets_periode("gisteren", "")) == "ongeldige_datum"
    assert _reden(toets_periode("2024", "2023")) == "ongeldige_datum"


@pytest.mark.parametrize("aantal, goed", [(None, True), (1, True), (LIMIT, True), (0, False), (LIMIT + 1, False),
                                          (True, False), ("3", False)])
def test_het_aantal(aantal, goed):
    assert (toets_aantal(aantal) == "") is goed


def test_de_tekst_en_relevantie():
    assert toets_tekst("", "x") == "" and toets_tekst("leidraad invordering", "x") == ""
    assert "\"tekst\": \"mijn voorbeeld\"" in json.loads(toets_tekst("a b", "mijn voorbeeld"))["melding"]
    assert toets_relevantie("relevantie", True) == "" and toets_relevantie("nieuwste", False) == ""
    assert _reden(toets_relevantie("relevantie", False)) == "ongeldige_volgorde"


def test_eerste_fout_toetst_op_volgorde_en_stopt_bij_de_eerste():
    gezien = []
    uit = eerste_fout(lambda: gezien.append(1) or "", lambda: gezien.append(2) or "fout2", lambda: gezien.append(3) or "f3")
    assert uit == "fout2" and gezien == [1, 2]


@pytest.mark.parametrize("args, reden", [
    ({"vanaf": "2024", "tot": "2023"}, "ongeldige_datum"),
    ({"woorden": "belasting", "aantal": 0}, "ongeldig_aantal"),
    ({"tekst": "a b"}, "ongeldige_tekst"),
    ({"soort": "motie", "volgorde": "relevantie"}, "ongeldige_volgorde"),
])
def test_beide_zoektools_geven_dezelfde_fout(args, reden):
    assert _reden(bm._zoek(object(), None, dict(args))) == reden == _reden(ks._zoek(object(), dict(args)))
