"""Karakterisering van `bronselectie.verwerk` per stap van een kaartje (refactor van 28 nov 2026: de klik gaat via een
tabel per stap naar een eigen functie). Dezelfde nep-api als `test_bronselectie.py`."""
from __future__ import annotations

from test_bronselectie import WID, NepApi, _kandidaten, _klik, _paneel, _run, bs


def _opties(uit):
    return [o["waarde"] for o in (uit.get("kaart") or {}).get("opties") or []]


def _kies():
    api = NepApi(kandidaten=_kandidaten())
    return api, _run(bs.start(api, WID, api.zoek))["kaart"]


def _tot_afronden():
    api, k = _kies()
    uit = _klik(api, k, "d1")
    _paneel(api, "d1", "k1", "analyseren")
    uit = _klik(api, uit["kaart"], actie="klaar")
    _paneel(api, "d1", "a1", "context")
    return api, _klik(api, uit["kaart"], actie="klaar")["kaart"]


def _verder():
    api, af = _tot_afronden()
    return api, _klik(api, af, "afronden")["kaart"]


def test_kiezen_op_nummer_in_de_tekst():
    api, k = _kies()
    uit = _klik(api, k, tekst="deelvraag 3")
    assert uit["deelvraag"] == "d3" and uit["zinnen"][0] == "Dan deelvraag 3: Welke afwijkende betalingstermijnen bestaan er?"


def test_een_deelvraag_die_er_niet_is_vraagt_opnieuw_te_kiezen():
    api, k = _kies()
    uit = _klik(api, k, "d9")
    assert uit["kaart"]["stap"] == "bs_kies" and uit["zinnen"] == ["Kies een van de deelvragen."]


def test_afronden_beoordelen_en_onderzoeken():
    api, af = _tot_afronden()
    assert _opties({"kaart": af}) == ["afronden", "beoordelen", "onderzoeken", "overzicht"]
    uit = _klik(api, af, "beoordelen")
    assert (uit["kaart"]["stap"], uit["zinnen"]) == ("bs_verder", ["Deelvraag 1 is beoordeeld."])
    assert _opties(uit) == ["verder:d2", "heropen:d1", "overzicht"]
    uit = _klik(api, af, tekst="Kijk ook naar art. 10.")
    assert uit["zinnen"] == ["Deze deelvraag is afgerond; heropen haar om een onderzoekspunt toe te voegen."]
    api, af = _tot_afronden()
    uit = _klik(api, af, "onderzoeken")
    assert (uit["kaart"]["stap"], uit["zinnen"], uit["deelvraag"]) == ("bs_bepalingen", ["We kijken nog eens."], "d1")


def test_hoe_wil_je_verder():
    api, verder = _verder()
    uit = _klik(api, verder, "verder:d2")
    assert (uit["kaart"]["stap"], uit["deelvraag"]) == ("bs_bepalingen", "d2")
    assert uit["zinnen"] == ["Dan deelvraag 2: Welke termijnen gelden voor voorlopige aanslagen?"]
    api, verder = _verder()
    uit = _klik(api, verder, "heropen:d1")
    assert uit["zinnen"] == ["We kijken nog eens naar deelvraag 1."] and api.rijen["d1"]["status"] == "in_behandeling"
    api, verder = _verder()
    uit = _klik(api, verder, "controle")
    assert uit["zinnen"][0].startswith("**Zoekdekking.**") and uit["kaart"]["stap"] == "bs_kies"
    uit = _klik(api, verder, "iets")
    assert uit["kaart"]["stap"] == "bs_kies" and uit["zinnen"] == []


def test_een_verdwenen_deelvraag_en_een_onbekende_stap():
    api, k = _kies()
    uit = _run(bs.verwerk(api, {"intake_id": k["intake_id"], "stap": "bs_bepalingen", "deelvraag_id": "dx",
                                "actie": "klaar", "keuzes": []}, api.zoek))
    assert uit["zinnen"] == ["Deze deelvraag is er niet meer (of niet meer actief)."] and uit["kaart"]["stap"] == "bs_kies"
    uit = _run(bs.verwerk(api, {"intake_id": k["intake_id"], "stap": "bs_iets", "deelvraag_id": "d1", "keuzes": []},
                          api.zoek))
    assert uit["kaart"]["stap"] == "bs_kies" and uit["zinnen"] == []
