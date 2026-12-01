"""Karakterisering van `dispatch_annotatie` (Sonar G4): elke weigering met haar melding, en welke poortmethode elke
tool aanroept. Vastgelegd vóór de functie in stukken werd geknipt; de meldingen zijn wat de agent terugkrijgt."""
from __future__ import annotations

import json

import pytest

from agent.tools.annotatie_tools import dispatch_annotatie


class Poort:
    def __init__(self):
        self.aanroepen: list[tuple[str, object]] = []

    def zoeken(self, filters):
        self.aanroepen.append(("zoeken", filters))
        return {"status": "ok", "volledig": True, "resultaten": [], "volgende_offset": None}

    def element(self, id_):
        self.aanroepen.append(("element", id_))
        return {"status": "ok", "element": {"id": id_}}

    def dekking(self, args):
        self.aanroepen.append(("dekking", args))
        return {"status": "ok", "voltooid": True}


@pytest.mark.parametrize(("naam", "args", "melding"), [
    ("search_annotaties", {"onbekend": "x"}, "Ongeldige argumenten voor annotatiezoektool"),
    ("get_annotatie", {}, "Ongeldige argumenten voor annotatiezoektool"),
    ("search_annotaties", {"limit": "10"}, "Ongeldige paginatie"),
    ("search_annotaties", {"limit": True}, "Ongeldige paginatie"),
    ("search_annotaties", {"limit": 0}, "Ongeldige paginatie"),
    ("search_annotaties", {"offset": -1}, "Ongeldige paginatie"),
    ("search_annotaties", {"limit": 101}, "Maximaal 100 resultaten per pagina"),
    ("search_annotaties", {"lifecycle": "voorgesteld"}, "Ongeldige filterlijst"),
    ("search_annotaties", {"lifecycle": ["x"] * 31}, "Ongeldige filterlijst"),
    ("search_annotaties", {"lifecycle": [1]}, "Ongeldige filterlijst"),
    ("search_annotaties", {"lifecycle": ["x" * 201]}, "Ongeldige filterlijst"),
    ("search_annotaties", {"herkomst": ["robot"]}, "Onbekende filterkeuze"),
    ("overzicht_annotaties", {"max_groepen": 0}, "Ongeldige waarde voor max_groepen"),
    ("overzicht_annotaties", {"max_groepen": 101}, "Ongeldige waarde voor max_groepen"),
    ("overzicht_annotaties", {"max_groepen": 5.0}, "Ongeldige waarde voor max_groepen"),
    ("search_annotaties", {"met_twijfel": 1}, "Ongeldige boolean"),
    ("search_annotaties", {"tekst": 3}, "Ongeldige filterwaarde"),
    ("search_annotaties", {"tekst": "x" * 2001}, "Ongeldige filterwaarde"),
    ("search_annotaties", {"cursor": "x" * 2049}, "Ongeldige filterwaarde"),
    ("search_annotaties", {"match": "ongeveer"}, "Onbekende filterkeuze"),
    ("get_annotatiedekking", {"bwb_id": "BWBR0004770"}, "Geef een bronnode of regeling en bepaling"),
])
def test_een_ongeldig_argument_wordt_geweigerd_met_zijn_melding(naam, args, melding):
    poort = Poort()
    with pytest.raises(ValueError) as fout:
        dispatch_annotatie(naam, args, poort)
    assert str(fout.value) == melding
    assert poort.aanroepen == [], "een weigering raakt de poort niet"


def test_grenswaarden_mogen_wel():
    poort = Poort()
    dispatch_annotatie("search_annotaties", {"limit": 100, "offset": 0, "cursor": "x" * 2048, "tekst": "x" * 2000,
                                             "lifecycle": ["x" * 200] * 30, "met_twijfel": False,
                                             "match": "exact", "herkomst": ["agent"]}, poort)
    dispatch_annotatie("overzicht_annotaties", {"max_groepen": 100}, poort)
    assert [a for a, _ in poort.aanroepen] == ["zoeken", "zoeken"]


def test_zonder_poort_is_de_api_niet_ingesteld():
    uit = json.loads(dispatch_annotatie("get_annotatie", {"id": "e1"}, None))
    assert uit["bewijssoort"] == "annotatie"
    assert uit["status"] == "unavailable" and uit["reden"] == "annotatie_api_niet_ingesteld"


def test_elke_tool_roept_haar_eigen_poortmethode_aan():
    poort = Poort()
    dispatch_annotatie("get_annotatie", {"id": "e1"}, poort)
    dispatch_annotatie("get_annotatiedekking", {"bron_iri": "urn:bwb:X:artikel:1"}, poort)
    dispatch_annotatie("get_annotatiedekking", {"bwb_id": "BWBR0004770", "artikel": "9"}, poort)
    # Op een bepaling zonder offset/cursor haalt de code de pagina's zelf; met een offset is het één pagina.
    dispatch_annotatie("search_annotaties", {"bron_iri": "urn:bwb:X:artikel:1"}, poort)
    dispatch_annotatie("search_annotaties", {"bron_iri": "urn:bwb:X:artikel:1", "offset": 100}, poort)
    assert poort.aanroepen == [
        ("element", "e1"),
        ("dekking", {"bron_iri": "urn:bwb:X:artikel:1"}),
        ("dekking", {"bwb_id": "BWBR0004770", "artikel": "9"}),
        ("zoeken", {"bron_iri": "urn:bwb:X:artikel:1", "limit": 100, "offset": 0}),
        ("zoeken", {"bron_iri": "urn:bwb:X:artikel:1", "offset": 100}),
    ]
