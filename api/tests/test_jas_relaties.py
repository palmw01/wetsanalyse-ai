"""De gegenereerde relatiecatalogus (ADR-011, `app/jas_relaties.py`) tegen de klassen en subtypes van de api."""
from __future__ import annotations

import re

import pytest

from app import jas_relaties as rel
from app.annotatie_v2_contracts import Element
from app.validation import GELDIGE_JAS_KLASSEN

SUBTYPEN = set(re.search(r"\^\(\|([^)]*)\)\$", Element.model_fields["jas_subtype"].metadata[0].pattern)
               .group(1).split("|"))


@pytest.mark.parametrize("code", sorted(rel.RELATIETYPEN))
def test_elk_type_noemt_bestaande_klassen_en_subtypes(code):
    t = rel.RELATIETYPEN[code]
    assert set(t["van"]) | set(t["naar"]) <= GELDIGE_JAS_KLASSEN
    for paar in t["paren"]:
        assert {paar.get("van_subtype", ""), paar.get("naar_subtype", "")} - {""} <= SUBTYPEN
    assert rel.drager_kant(code) in ("van", "naar")


def test_de_lijsten_bovenaan_kennen_alleen_bestaande_klassen():
    assert set(rel.CENTRALE_KLASSEN) <= GELDIGE_JAS_KLASSEN
    assert rel.IMPLICIET_TOEGESTAAN == ("Rechtssubject",)
    assert set(rel.KARDINALITEIT) <= GELDIGE_JAS_KLASSEN


def test_toegestaan_volgt_de_klassen_van_het_type():
    assert rel.toegestaan("plichthebbende", "Rechtssubject", "Rechtsbetrekking")
    assert not rel.toegestaan("plichthebbende", "Rechtsbetrekking", "Rechtssubject")   # richting telt
    assert not rel.toegestaan("bestaat_niet", "Rechtssubject", "Rechtsbetrekking")
    assert rel.toegestaan("uitvoer", "Afleidingsregel", "Tijdsaanduiding")             # een regel levert een moment op


def test_waarde_eist_het_subtype_van_het_paar():
    par, tijd = "Parameter en parameterwaarde", "Tijdsaanduiding"
    assert rel.toegestaan("waarde", par, par, "parameterwaarde")
    assert not rel.toegestaan("waarde", par, par, "parameter")
    assert rel.toegestaan("waarde", par, tijd, "parameterwaarde", "verbijzondert parameter")
    assert not rel.toegestaan("waarde", par, tijd, "parameterwaarde", "")
    # Een variabelewaarde hoort niet bij een parameter.
    assert not rel.toegestaan("waarde", "Variabele en variabelewaarde", par, "variabelewaarde")


def test_een_tijdsaanduiding_neemt_de_relaties_over_van_wat_zij_verbijzondert():
    """H2:107; M01 h.4 §12: de analyse legt vast of de tijdsaanduiding een parameter of een variabele verbijzondert, en
    zij neemt de relaties van die klasse over. Art. 9 lid 1 Iw 1990: "de dagtekening van het aanslagbiljet" is een
    datum die per aanslag verschilt, dus kenmerk van het aanslagbiljet."""
    tijd, ro, var, par = "Tijdsaanduiding", "Rechtsobject", "Variabele en variabelewaarde", "Parameter en parameterwaarde"
    assert rel.als_klassen(tijd, "verbijzondert variabele") == [(tijd, "verbijzondert variabele"), (var, "variabele")]
    assert rel.als_klassen(tijd, "") == [(tijd, "")]
    assert rel.toegestaan("kenmerk", tijd, ro, "verbijzondert variabele")
    assert not rel.toegestaan("kenmerk", tijd, ro, "verbijzondert parameter")
    assert not rel.toegestaan("kenmerk", tijd, ro)
    assert rel.toegestaan("waarde", var, tijd, "variabelewaarde", "verbijzondert variabele")
    assert not rel.toegestaan("waarde", par, tijd, "parameterwaarde", "verbijzondert variabele")
    # De eigen relaties van een tijdsaanduiding blijven.
    assert rel.toegestaan("tijd", "Rechtsfeit", tijd, "", "verbijzondert parameter")
    assert rel.toegestaan("invoer", tijd, "Afleidingsregel", "verbijzondert variabele")


def test_volgorde_alleen_bij_invoer_en_operand():
    assert {c for c, t in rel.RELATIETYPEN.items() if t["volgorde"]} == {"invoer", "operand"}


def test_toegestaan_volgt_de_gedeelde_gevallen():
    """Dezelfde gevallen als `frontend/lib/jasRelaties.test.ts`: de werkplek filtert *Verbind met…* met dezelfde regel
    als de api toetst."""
    import json
    from app.config import PROJECT_ROOT
    pad = PROJECT_ROOT / "frontend" / "lib" / "jasRelaties.vectoren.json"
    if not pad.exists():
        pytest.skip("frontend niet aanwezig (api-only image)")
    for g in json.loads(pad.read_text(encoding="utf-8"))["gevallen"]:
        uit = rel.toegestaan(g["type"], g["van"], g["naar"], g.get("van_subtype", ""), g.get("naar_subtype", ""))
        assert uit is g["verwacht"], g


def test_een_plaatsaanduiding_verbijzondert_een_parameter_of_variabele():
    """M01 h.4 §13: net als de tijdsaanduiding verbijzondert een plaatsaanduiding een parameter of een variabele en
    neemt zij de relaties van die klasse over; zonder subtype alleen haar eigen relaties (H2:116)."""
    plaats = "Plaatsaanduiding"
    assert rel.als_klassen(plaats, "verbijzondert variabele")[1] == ("Variabele en variabelewaarde", "variabele")
    assert rel.toegestaan("kenmerk", plaats, "Rechtssubject", "verbijzondert variabele")
    assert not rel.toegestaan("kenmerk", plaats, "Rechtssubject", "verbijzondert parameter")
    assert not rel.toegestaan("kenmerk", plaats, "Rechtssubject")
    assert rel.toegestaan("invoer", plaats, "Voorwaarde", "verbijzondert parameter")
    assert rel.toegestaan("plaats", "Rechtsbetrekking", plaats, "", "verbijzondert parameter")


def test_een_plaatsaanduiding_als_variabele_is_een_kenmerk_voor_de_begripscontrole():
    from app.begrip_store import _is_kenmerk
    assert _is_kenmerk({"klasse": "Plaatsaanduiding", "jas_subtype": "verbijzondert variabele"})
    assert _is_kenmerk({"klasse": "Tijdsaanduiding", "jas_subtype": "verbijzondert variabele"})
    assert not _is_kenmerk({"klasse": "Plaatsaanduiding", "jas_subtype": "verbijzondert parameter"})
    assert not _is_kenmerk({"klasse": "Plaatsaanduiding"})
