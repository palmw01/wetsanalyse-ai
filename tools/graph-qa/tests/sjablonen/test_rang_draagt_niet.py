"""F4 van ADR-020: de toets `rang_draagt_niet` op alle blokken. Een test per rang die geweigerd wordt, en per rang waar
hij past."""
from __future__ import annotations

import json

import pytest

from agent.sjablonen import Onvulbaar, vul
from agent.sjablonen.rangtoets import (CODE, NAAST_DE_WET, ONDERBOUWING, TOETSBRON, aanwijzingen, brontype_en_rang,
                                       kennisbankstukken, toets)
from agent.tools.document_tools import HERKOMST, HERKOMST_KENNISBANK
from bronmodel.rang import Rang, draagt

_KB = "0b5f1c2e-aaaa-bbbb-cccc-444455556666"
_EIGEN = "0b5f1c2e-1111-2222-3333-444455556666"
_WET = "urn:bwb:BWBR0004770:artikel:9:lid:1"


def _doc_trace(document: str, herkomst: str) -> tuple[str, str]:
    return ("lees_document", json.dumps({"bewijssoort": "document", "herkomst": herkomst, "status": "ok",
                                         "resultaten": [{"pagina": 1, "vindplaats": f"doc:{document}:p1", "tekst": "x"}]}))


def _code(naam: str, invoer: dict, trace=()) -> str:
    try:
        vul(naam, invoer, list(trace))
    except Onvulbaar as fout:
        return fout.code
    return ""


def _duiding(bepaling: str) -> dict:
    return {"kort_antwoord": "x", "twijfel": [], "onderbouwing": [{"bepaling": bepaling, "van": "a", "tot": "b",
                                                                   "waarom": ""}]}


def _toets(bepaling: str) -> dict:
    return {"kort_antwoord": "x", "niet_getoetst": [], "ontbreekt": [],
            "bevindingen": [{"citaat": "c", "oordeel": "juist", "criterium": "", "toelichting": "t", "twijfel": "",
                             "voorstel": "", "wijziging": "", "bron": [{"bepaling": bepaling, "van": "a", "tot": "b"}]}]}


# --- rang 3: uitleg draagt geen recht ----------------------------------------------------------------------------------

@pytest.mark.parametrize("ident", ["ECLI:NL:HR:2020:1234", "kst-36123-3", "stb-2023-123"])
def test_uitleg_in_de_onderbouwing_wordt_geweigerd(ident):
    assert _code("antwoord_duiding", _duiding(ident)) == CODE
    assert _code("antwoord_bepaling", {"bepalingen": [ident], "toelichting": ""}) == CODE


@pytest.mark.parametrize("ident", ["ECLI:NL:HR:2020:1234", "kst-36123-3"])
def test_uitleg_als_bron_van_een_toetsoordeel_wordt_geweigerd(ident):
    assert _code("antwoord_contenttoets", _toets(ident)) == CODE


# --- rang 4: intern beleid draagt geen recht ---------------------------------------------------------------------------

def test_een_standpunt_in_de_onderbouwing_wordt_geweigerd():
    assert _code("antwoord_duiding", _duiding("kg:013:2026:4")) == CODE


def test_een_kennisbankstuk_mag_een_toetsoordeel_volgens_beleid_dragen():
    trace = [_doc_trace(_KB, HERKOMST_KENNISBANK)]
    toets(_toets(f"doc:{_KB}:p1"), trace)  # geen weigering op de rang


def test_een_kennisbankstuk_in_de_onderbouwing_houdt_de_weigering_van_f3():
    trace = [_doc_trace(_KB, HERKOMST_KENNISBANK)]
    assert _code("antwoord_duiding", _duiding(f"doc:{_KB}:p1"), trace) == "document_als_wettekst"


# --- rang 5: context is nooit een vindplaats ---------------------------------------------------------------------------

def test_een_eigen_document_houdt_in_de_blokken_de_code_van_f3():
    assert _code("antwoord_duiding", _duiding(f"doc:{_EIGEN}:p1")) == "document_als_wettekst"


def test_een_eigen_document_als_bron_van_een_toetsoordeel_laat_de_toets_aan_de_contenttoets():
    """T4 beslist: een eigen document is daar "niet in de bron" (een zachte uitkomst), geen rangfout."""
    trace = [_doc_trace(_EIGEN, HERKOMST)]
    toets(_toets(f"doc:{_EIGEN}:p1"), trace)
    assert _code("antwoord_contenttoets", _toets(f"doc:{_EIGEN}:p1"), trace) != CODE


# --- afgeleid werk: geen rang, draagt niets ----------------------------------------------------------------------------

@pytest.mark.parametrize("ident", ["urn:jas:element:1", "urn:wa:begrip:12"])
def test_afgeleid_werk_wordt_overal_geweigerd(ident):
    assert _code("antwoord_duiding", _duiding(ident)) == CODE
    with pytest.raises(Onvulbaar) as fout:
        toets({"extern": [{"id": ident, "van_nr": 1, "tot_nr": 1}]}, [])
    assert "afgeleid werk" in str(fout.value)


# --- waar de rang past, weigert de toets niet --------------------------------------------------------------------------

@pytest.mark.parametrize("ident", ["ECLI:NL:HR:2020:1234", "kst-36123-3", "stb-2023-123", "kg:013:2026:4",
                                   "bwbt:BWBR0015703:2026-07-01_0:artikel:31"])
def test_een_stuk_naast_de_wet_past_in_extern(ident):
    toets({"extern": [{"id": ident, "van_nr": 1, "tot_nr": 2}], "stukken": [ident]}, [])


@pytest.mark.parametrize("ident", [_WET, "jci1.3:c:BWBR0004770&artikel=9", "urn:bwb:BWBR0024096:id:abc"])
def test_wettekst_uit_de_graaf_past_in_de_onderbouwing(ident):
    toets(_duiding(ident), [])
    toets({"bepalingen": [ident]}, [])
    toets(_toets(ident), [])


def test_gepubliceerd_beleid_draagt_toepassing_in_de_onderbouwing():
    """R2: een beleidsregel uit de BWB mag in een wettekstblok staan. De rij draagt de `bwb:soort` niet (F2), maar ook
    met de soort is er geen weigering."""
    assert draagt(Rang.GEPUBLICEERD_BELEID, "toepassing")
    assert "toepassing" in ONDERBOUWING and "toepassing" in TOETSBRON


def test_elke_rang_met_een_vindplaats_past_in_extern():
    for r in (Rang.NORM, Rang.GEPUBLICEERD_BELEID, Rang.UITLEG, Rang.INTERN_BELEID):
        assert any(draagt(r, s) for s in NAAST_DE_WET), r
    assert not any(draagt(Rang.CONTEXT, s) for s in NAAST_DE_WET)


# --- de vorm van de weigering ------------------------------------------------------------------------------------------

def test_alle_fouten_in_een_weigering():
    invoer = {"kort_antwoord": "x", "onderbouwing": [{"bepaling": "ECLI:NL:HR:2020:1234"}, {"bepaling": "kst-1-2"},
                                                     {"bepaling": _WET}]}
    with pytest.raises(Onvulbaar) as fout:
        toets(invoer, [])
    assert "ECLI:NL:HR:2020:1234" in str(fout.value) and "kst-1-2" in str(fout.value) and _WET not in str(fout.value)
    assert fout.value.code == CODE


def test_een_gelezen_uitspraak_wijst_naar_extern():
    trace = [("get_uitspraak", json.dumps({"status": "ok", "volledig": True, "aantal": 1,
                                           "stuk": {"id": "ECLI:NL:HR:2020:1234", "label": "HR"},
                                           "resultaten": [{"nr": 1, "tekst": "r.o."}]}))]
    with pytest.raises(Onvulbaar) as fout:
        toets(_duiding("ECLI:NL:HR:2020:1234"), trace)
    assert "'extern'" in str(fout.value) and "Lees het niet opnieuw" in str(fout.value)


def test_de_velden_en_de_scope_uit_de_trace():
    assert {v for v, _, _ in aanwijzingen({**_toets("a"), "ontbreekt": [{"bron": [{"bepaling": "b"}]}],
                                           "stukken": ["c"], "bepalingen": ["d"]})} == \
        {"bevindingen", "ontbreekt", "stukken", "bepalingen"}
    assert kennisbankstukken([_doc_trace(_KB, HERKOMST_KENNISBANK), _doc_trace(_EIGEN, HERKOMST)]) == {_KB}
    # Zoals de contenttoets (T4) het leest: `document.kennisbank` in het resultaat van lees_document.
    lees = json.dumps({"status": "ok", "document": {"id": f"doc:{_EIGEN}", "kennisbank": {"versie": "3"}},
                       "resultaten": [{"pagina": 2, "vindplaats": f"doc:{_EIGEN}:p2", "tekst": "x"}]})
    assert kennisbankstukken([("lees_document", lees), ("lees_document", "geen json")]) == {_EIGEN}
    assert brontype_en_rang(f"doc:{_KB}:p1", {_KB}) == ("document", Rang.INTERN_BELEID)
    assert brontype_en_rang(f"doc:{_KB}:p1", set()) == ("document", Rang.CONTEXT)
