"""Waar een markering landt zonder groep met een ander (plan begrippen-uit-markeringen, S3 stap 1, 4 en 5)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent.begrippen_pipeline import landing
from agent.begrippen_pipeline.landing import Landing, bepaal, is_waarde, operator_van, operatornaam
from agent.begrippen_pipeline.model import Bron, Formulering, Manifest, Taalanalyse

SKILL = Path(__file__).resolve().parents[4] / ".claude" / "skills" / "wetsanalyse" / "begripverwachting.json"

TEKST = ("De belastingaanslag is invorderbaar zes weken na de dagtekening, vermeerderd met de rente van "
         "4 procent over het tijdvak.")
IRI = "urn:bwb:BWBR0004770:artikel:9:lid:1"
LOS = "urn:bwb:BWBR0004770:artikel:10"
LOS_TEKST = "Het bedrag is € 50."


def _f(eid: str, tekst: str, klasse: str, *, iri: str = IRI, bron: str = TEKST) -> Formulering:
    s = bron.index(tekst)
    return Formulering(element_id=eid, bron_iri=iri, start=s, eind=s + len(tekst), tekst=tekst, jas_klasse=klasse)


def _taal(f: Formulering, *, zin: bool = False) -> Taalanalyse:
    term = f.tekst.lower()
    return Taalanalyse(element_id=f.element_id, kern=term.split()[-1], term=term, zin=zin)


def _manifest(*fs: Formulering) -> Manifest:
    bronnen = (Bron(bron_iri=IRI, tekst=TEKST, bron_hash="h1"), Bron(bron_iri=LOS, tekst=LOS_TEKST, bron_hash="h2"))
    return Manifest(bronnen=bronnen, formuleringen=fs)


def test_de_klassen_zijn_die_van_de_skill():
    skill = json.loads(SKILL.read_text(encoding="utf-8"))
    verwacht = {k for k, v in skill["klassen"].items() if v["verwacht"] == "begrip"}
    assert verwacht == landing.VERWACHT_BEGRIP
    assert set(skill["klassen"]) >= landing.OOK_WAARDE


@pytest.mark.parametrize(("tekst", "klasse", "waarde"), [
    ("zes weken", "Tijdsaanduiding", True),
    ("telkens twee maanden", "Tijdsaanduiding", True),
    ("4 procent", "Parameter en parameterwaarde", True),
    ("€ 50", "Parameter en parameterwaarde", True),
    ("nihil", "Variabele en variabelewaarde", True),
    ("het tijdvak", "Tijdsaanduiding", False),
    ("zes weken", "Rechtsobject", False),
])
def test_is_waarde(tekst, klasse, waarde):
    f = Formulering(element_id="x", bron_iri=IRI, start=0, eind=len(tekst), tekst=tekst, jas_klasse=klasse)
    assert is_waarde(f) is waarde


def test_operator_uit_de_uitdrukkingstabel():
    op = _f("o", "vermeerderd met", "Operator")
    assert operator_van(op) == "som"
    assert operator_van(_f("x", "vermeerderd met", "Rechtsobject")) == ""
    assert operatornaam("groter_dan") == "groter dan"


def test_bepaal_groep_van_een_operator_en_waarden():
    aanslag = _f("a", "belastingaanslag", "Rechtsobject")
    duur = _f("d", "zes weken", "Tijdsaanduiding")
    op = _f("o", "vermeerderd met", "Operator")
    rente = _f("r", "de rente", "Variabele en variabelewaarde")
    pct = _f("p", "4 procent", "Parameter en parameterwaarde")
    tijdvak = _f("t", "het tijdvak", "Tijdsaanduiding")
    zin = _f("z", "is invorderbaar", "Rechtsfeit")
    los = _f("l", "€ 50", "Parameter en parameterwaarde", iri=LOS, bron=LOS_TEKST)
    fs = (aanslag, duur, op, rente, pct, tijdvak, zin, los)
    taal = {f.element_id: _taal(f, zin=f is zin) for f in fs}
    uit = bepaal(_manifest(*fs), taal)
    assert isinstance(uit, Landing)
    assert uit.enkel == {"a", "r", "t"}
    assert uit.operator == {"o": "som"}
    # De duur vóór de eerste ankerklasse landt op het eerstvolgende anker; het percentage op het dichtstbijzijnde ervoor.
    assert uit.anker == {"d": "r", "p": "r"}
    assert uit.zonder_anker == ("l",)


def test_omvattend_anker_wint():
    tekst = "het tijdvak van zes weken"
    bron = Bron(bron_iri=IRI, tekst=tekst, bron_hash="h")
    tv = Formulering(element_id="t", bron_iri=IRI, start=0, eind=len(tekst), tekst=tekst, jas_klasse="Tijdsaanduiding")
    duur = Formulering(element_id="d", bron_iri=IRI, start=tekst.index("zes"), eind=len(tekst), tekst="zes weken",
                       jas_klasse="Tijdsaanduiding")
    uit = bepaal(Manifest(bronnen=(bron,), formuleringen=(tv, duur)), {"t": _taal(tv), "d": _taal(duur)})
    assert uit.anker == {"d": "t"}


def test_zonder_taalanalyse_geen_landing():
    a = _f("a", "belastingaanslag", "Rechtsobject")
    assert bepaal(_manifest(a), {}) == Landing()
