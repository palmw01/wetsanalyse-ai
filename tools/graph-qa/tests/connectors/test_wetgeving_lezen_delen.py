"""De delen van `get_wettekst` (Sonar G4) die de opnames niet raken: een boekartikel op zijn korte nummer, de enige
divisie met een nummer, en de toelichting bij een ontbrekend onderdeel, een onvolledige toestand en een niet XSD-geldige
toestand."""
from __future__ import annotations

from types import SimpleNamespace

from bronmodel.bwb.models import Divisie

from agent.tools import wetgeving_tools as w


def _divisie(nummer: str) -> Divisie:
    return Divisie(id=f"d{nummer}", nummer=nummer, label="§", titel="", tekst="x")


def test_een_boekartikel_vindt_zijn_korte_nummer():
    kandidaten = [(":artikel:609", "p1", "b609"), (":artikel:610", "p2", "b610")]
    assert w._zoek_treffer(kandidaten, ":artikel:7%3A610", "7:610") == (":artikel:610", "p2", "b610")
    assert w._zoek_treffer(kandidaten, ":artikel:7%3A611", "7:611") is None


def test_een_nummer_dat_precies_een_divisie_draagt_is_die_divisie():
    een, twee = _divisie("1."), _divisie("2")
    kandidaten = [(":divisie:a", "p", een), (":divisie:b", "p", twee)]
    assert w._zoek_treffer(kandidaten, ":artikel:%C2%A7%201", "§ 1") == (":divisie:a", "p", een)
    dubbel = [*kandidaten, (":divisie:c", "p", _divisie("1"))]
    assert w._zoek_treffer(dubbel, ":artikel:1", "1") is None, "twee divisies met dat nummer: geen keuze"
    assert w._zoek_treffer(kandidaten, ":staart", "") is None, "zonder artikel geen divisie"


def test_de_toelichting_noemt_wat_er_mis_is_met_de_gelezen_tekst():
    g = SimpleNamespace(volledig=False, dekking=0.5, xsd_geldig=False)
    t = SimpleNamespace(geldig_vanaf="2020-01-01", geldig_tot="9999-12-31")
    b = SimpleNamespace(label="Artikel", nummer="9")
    tekst = w._leestoelichting(g, t, b, "huidige tekst", "bwbt:X", "geldend", [{"tekst": "a"}], "2", "c")
    assert tekst == (
        "Deze tekst komt van overheid.nl (huidige tekst, geldig van 2020-01-01 tot nu) en staat niet in de kennisgraaf. "
        "Citeer letterlijk met het id bwbt:X; voor een werkgebied of een annotatie moet de regeling eerst in de graaf. "
        "Artikel 9 heeft in deze tekst geen onderdeel c in lid 2. "
        "De toestand als geheel is niet volledig te lezen (dekking 50.0%); Artikel 9 wel: die tekst is volledig en te "
        "citeren. De toestand valideert niet tegen de XSD van de BWB; de tekst is wel volledig gelezen.")
    zonder_lid = w._leestoelichting(SimpleNamespace(volledig=True, dekking=1, xsd_geldig=True), t, b, "huidige tekst",
                                    "bwbt:X", "geldend", [], "", "c")
    assert zonder_lid.endswith("Artikel 9 heeft in deze tekst geen onderdeel c.")
