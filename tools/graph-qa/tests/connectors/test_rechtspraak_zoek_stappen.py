"""Karakterisering van `zoek_uitspraken` bij een artikel, op takken die `test_rechtspraak_tools.py` niet raakt
(refactor van 28 nov 2026: `_zoek` is gesplitst in toetsen, de rijen van de bepaling, de tellingen en de toelichting)."""
from __future__ import annotations

from test_rechtspraak_tools import IW, LINKS, _zoek


def test_een_aantal_dat_geen_getal_is_wordt_geweigerd():
    uit = _zoek({"bwb_id": IW, "artikel": "9", "aantal": "veel"})
    assert uit["status"] == "error" and uit["reden"] == "ongeldig_aantal"


def test_een_rechtsgebied_valt_weg_met_een_kanttekening_en_een_toelichting():
    uit = _zoek({"bwb_id": IW, "artikel": "9", "rechtsgebied": "belastingrecht"})
    assert uit["status"] == "ok"
    assert "LiDO kent geen rechtsgebied: het filter op 'belastingrecht' is niet toegepast; zeg dat." in uit["toelichting"]
    assert "het filter op “belastingrecht” is niet toegepast" in uit["kanttekening"]
    assert "rechtsgebied" not in uit["zoekvraag"]


def test_zonder_versies_kent_lido_het_artikel_niet():
    uit = _zoek({"bwb_id": IW, "artikel": "9"}, links=[], versies=())
    assert uit["status"] == "ok" and uit["resultaten"] == []
    assert uit["toelichting"].startswith("LiDO kent ") and "dat zegt niet dat er geen uitspraken over zijn" in uit["toelichting"]
    assert uit["kanttekening"] == uit["toelichting"]


def test_geen_uitspraak_binnen_de_filters_is_een_eigen_zin():
    uit = _zoek({"bwb_id": IW, "artikel": "9", "vanaf": "2030"})
    assert uit["totaal"] == 0
    assert uit["toelichting"].startswith("LiDO noemt bij dit artikel geen uitspraken die aan de filters voldoen.")


def test_de_tellingen_tellen_binnen_de_andere_filters():
    uit = _zoek({"bwb_id": IW, "artikel": "9", "instantie": "Hoge Raad"})
    alle = _zoek({"bwb_id": IW, "artikel": "9"})
    # De telling per instantie negeert het instantiefilter zelf; de koppelingen tellen de lijst.
    assert uit["per_instantie"] == alle["per_instantie"]
    assert sum(uit["koppelingen"].values()) == uit["totaal"] < alle["totaal"] == len({ln.ecli for ln in LINKS})
