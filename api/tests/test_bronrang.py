"""De rang en de geldigheid per brontype (ADR-020, F1): `bronmodel.rang` is de enige tabel."""
from __future__ import annotations

import pytest

from bronmodel.connectors import CONNECTORS
from bronmodel.extern import BRONTYPEN
from bronmodel.rang import (AFGELEID, DRAAGT, IN_TABEL, RANGNAAM, Geldigheid, Rang, brontype_van_id, draagt,
                            geldigheid, is_vindplaats, rang)


def test_elk_brontype_heeft_een_rang():
    assert set(BRONTYPEN) <= IN_TABEL
    for b in BRONTYPEN:
        assert rang(b) in set(Rang)


def test_elke_connector_heeft_een_brontype_met_rang():
    for c in CONNECTORS.values():
        assert c.brontype in IN_TABEL, c.naam
        assert rang(c.brontype) is not None


def test_eu_is_norm_zonder_connector():
    """R8: `eu` staat in de tabel als norm, maar nog geen connector levert een `eu`-blok."""
    assert rang("eu") is Rang.NORM
    assert not any(c.brontype == "eu" for c in CONNECTORS.values())
    assert geldigheid("eu") == Geldigheid(aard="onbekend")


@pytest.mark.parametrize(("brontype", "kw", "verwacht"), [
    ("wettekst", {}, Rang.NORM),
    ("wettekst", {"soort": "wet"}, Rang.NORM),
    ("wettekst", {"soort": "Beleidsregel"}, Rang.GEPUBLICEERD_BELEID),
    ("wettekst", {"soort": "circulaire"}, Rang.GEPUBLICEERD_BELEID),
    ("wettekst_live", {}, Rang.NORM),
    ("wettekst_live", {"soort": "beleidsregel"}, Rang.GEPUBLICEERD_BELEID),
    ("eu", {}, Rang.NORM),
    ("uitspraak", {}, Rang.UITLEG),
    ("kamerstuk", {}, Rang.UITLEG),
    ("bekendmaking", {}, Rang.UITLEG),
    ("standpunt", {}, Rang.INTERN_BELEID),
    ("document", {"scope": "platform"}, Rang.INTERN_BELEID),
    ("document", {"scope": "gebruiker"}, Rang.CONTEXT),
    ("document", {"scope": "werkgebied"}, Rang.CONTEXT),
    ("document", {}, Rang.CONTEXT),
])
def test_rang_per_brontype(brontype, kw, verwacht):
    assert rang(brontype, **kw) is verwacht


def test_afgeleid_heeft_geen_rang_en_draagt_niets():
    assert rang(AFGELEID) is None
    assert not is_vindplaats(None)
    assert not any(draagt(None, s) for s in ("recht", "toepassing", "uitleg", "volgens_beleid", "context"))


def test_onbekend_brontype_is_een_fout():
    with pytest.raises(ValueError):
        rang("blog")
    with pytest.raises(ValueError):
        geldigheid("blog")


@pytest.mark.parametrize("r", list(Rang))
def test_een_rang_draagt_alleen_zijn_eigen_soort(r):
    """De regel is smal (ADR-020 §1): elke rang draagt precies één soort, en geen twee rangen dezelfde."""
    assert len(DRAAGT[r]) == 1
    assert r in RANGNAAM
    andere = set().union(*(DRAAGT[x] for x in Rang if x is not r))
    assert not DRAAGT[r] & andere


def test_alleen_de_norm_draagt_recht_en_context_is_geen_vindplaats():
    assert [r for r in Rang if draagt(r, "recht")] == [Rang.NORM]
    assert [r for r in Rang if not is_vindplaats(r)] == [Rang.CONTEXT]


@pytest.mark.parametrize(("ident", "verwacht"), [
    ("doc:0b5f1c2e-1111-2222-3333-444455556666:p3", "document"),
    ("DOC:kapot", "document"),
    ("kst-36123-3", "kamerstuk"),
    ("stb-2023-123", "bekendmaking"),
    ("ECLI:NL:HR:2020:1234", "uitspraak"),
    ("kg:013:2026:4", "standpunt"),
    ("CELEX:32016R0679", "eu"),
    ("bwbt:BWBR0015703:2026-07-01_0:artikel:31", "wettekst_live"),
    ("urn:bwb:BWBR0004770:artikel:9", "wettekst"),
    ("", "wettekst"),
])
def test_brontype_van_id(ident, verwacht):
    assert brontype_van_id(ident) == verwacht


def test_geldigheid_wettekst_uit_de_toestand():
    g = geldigheid("wettekst", {"geldigVanaf": "2026-01-01", "geldigTot": ""})
    assert (g.aard, g.van, g.tot, g.herkomst) == ("geldt", "2026-01-01", "", "geldigVanaf")
    assert (g.op("2025-12-31"), g.op("2026-01-01"), g.op("2030-01-01")) == ("nee", "ja", "ja")
    assert geldigheid("wettekst", {}).aard == "onbekend"


def test_geldigheid_wettekst_live_uit_de_tekststand():
    g = geldigheid("wettekst_live", {"tekst_vanaf": "2024-01-01", "tekst_tot": "2024-12-31"})
    assert (g.van, g.tot, g.herkomst) == ("2024-01-01", "2024-12-31", "tekst_vanaf, tekst_tot")
    assert (g.op("2024-12-31"), g.op("2025-01-01")) == ("ja", "nee")


@pytest.mark.parametrize("brontype", ["uitspraak", "kamerstuk", "bekendmaking"])
def test_een_verklarend_stuk_verloopt_niet(brontype):
    """R1/R5: niet van toepassing, met de datum als stand; ja vanaf de stand."""
    g = geldigheid(brontype, {"datum": "2023-05-04"})
    assert (g.aard, g.stand, g.van, g.tot) == ("niet_van_toepassing", "2023-05-04", "", "")
    assert (g.op("2023-05-03"), g.op("2040-01-01")) == ("nee", "ja")
    assert geldigheid(brontype, {}).op("2023-01-01") == "onbekend"


def test_standpunt_geldt_tot_intrekking():
    """R4: van de vaststelling tot de eerste intrekking of het verval uit de gebeurtenissen."""
    rij = {"vastgesteld": "2024-03-01", "datum": "2024-03-01", "gebeurtenissen": [
        {"soort": "gepubliceerd", "datum": "2024-03-02"}, {"soort": "ingetrokken", "datum": "2025-06-30"},
        {"soort": "vervallen", "datum": "2025-09-01"}, "geen gebeurtenis"]}
    g = geldigheid("standpunt", rij)
    assert (g.aard, g.van, g.tot, g.herkomst) == ("geldt", "2024-03-01", "2025-06-30", "vastgesteld, gebeurtenissen")
    assert (g.op("2024-02-28"), g.op("2025-01-01"), g.op("2025-07-01")) == ("nee", "ja", "nee")
    assert geldigheid("standpunt", {"datum": "2024-03-01"}) == Geldigheid(aard="onbekend", stand="2024-03-01")


def test_kennisbank_zonder_begin_is_onbekend():
    """R3: `geldig_vanaf` is het begin; `datum` is geen terugval."""
    zonder = geldigheid("document", {"scope": "platform", "datum": "2024-01-01", "geldig_tot": "2025-01-01"})
    assert (zonder.aard, zonder.van, zonder.stand) == ("onbekend", "", "2024-01-01")
    met = geldigheid("document", {"kennisbank": True, "geldig_vanaf": "2024-02-01", "ingetrokken_op": "2025-03-01T10:00:00"})
    assert (met.aard, met.van, met.tot, met.herkomst) == ("geldt", "2024-02-01", "2025-03-01", "geldig_vanaf, ingetrokken_op")


def test_eigen_document_heeft_alleen_een_uploaddatum():
    g = geldigheid("document", {"scope": "gebruiker", "aangemaakt_op": "2026-11-30T09:00:00Z"})
    assert (g.aard, g.stand) == ("onbekend", "2026-11-30")
    assert g.op("2026-12-01") == "onbekend"


def test_op_zonder_peildatum_is_onbekend():
    g = Geldigheid(aard="geldt", van="2020-01-01")
    assert (g.op(""), g.op("gisteren")) == ("onbekend", "onbekend")
    assert Geldigheid(aard="geldt", tot="2020-01-01").op("2019-01-01") == "ja"


def test_de_rangtekst_komt_uit_de_tabel():
    """F5: de regel `BRONSOORTEN` van de prompt en de omhulsels noemen elke rang met wat ze draagt, uit één tabel."""
    from bronmodel.rang import RANGBRONNEN, RANGNAAM, RANGREGEL, Rang, rangtekst, rangzin

    assert set(RANGREGEL) == set(RANGBRONNEN) == set(RANGNAAM) == set(Rang)
    assert rangzin(Rang.UITLEG) == ("uitleg (een uitspraak, een stuk van het parlement, een officiële publicatie): hoe de "
                                    "norm wordt uitgelegd of tot stand kwam")
    tekst = rangtekst()
    assert all(rangzin(r) in tekst for r in Rang)
    assert tekst.endswith("Een bron van lagere rang onderbouwt nooit wat een bron van hogere rang zegt.")
