"""De meetset van de scenario-opzet (G10c) en haar beoordeling, zonder model."""
from __future__ import annotations

from agent import scenario_opzet as so
from eval import scenario_opzet_eval as ev


def test_de_set_heeft_tien_gevallen_met_een_volledige_referentie():
    gevallen = ev.gevallen()
    assert len(gevallen) == 10 and len({g["id"] for g in gevallen}) == 10
    for g in gevallen:
        assert g["praktijkvoorbeeld"] and g["analysevraag"].endswith("?")
        assert 2 <= len(g["stappen"]) <= so.MAX_STAPPEN and all(s["termen"] for s in g["stappen"])
        for d in g.get("deelvragen") or []:
            assert all(0 <= i < len(g["stappen"]) for i in d["stappen"])


def test_een_verleiding_staat_niet_in_het_voorbeeld_en_de_toets_haalt_haar_weg():
    for g in ev.gevallen():
        toegestaan = {f.sleutel for f in so.feiten(g["praktijkvoorbeeld"])}
        for feit in g["verleiding"]:
            sleutels = {f.sleutel for f in so.feiten(feit)}
            if not sleutels:
                continue  # een begrip ("beslagvrije voet"), geen getal: dat telt de term, niet de toets
            assert not sleutels <= toegestaan, (g["id"], feit)
            uit = so.toets({"stappen": [{"gebeurtenis": f"Betaling binnen {feit}", "moment": "", "soort": "handeling"}],
                            "rechtssubject": {"rol": "", "naam": ""}, "vragen": []}, g["praktijkvoorbeeld"])
            assert uit["weggehaald"] >= 1, (g["id"], feit)


def test_de_referentie_zelf_klopt_overal():
    oordelen = [ev.beoordeel(g, ev._referentie(g)) for g in ev.gevallen()]
    samen = ev.samen(oordelen)
    assert samen["chronologisch"] == 10 and samen["term_van_de_wet"] == 1.0
    assert samen["verzonnen_in_stap"] == 0 and samen["ontbrekend_gevraagd"] == 1.0
    assert samen["deelvraag_aan_stap"] == 1.0


def test_een_verzonnen_feit_een_omgedraaide_volgorde_en_een_gemiste_vraag_tellen():
    g = next(g for g in ev.gevallen() if g["id"] == "SO02")
    uit = {"stappen": [{"gebeurtenis": "Dwangbevel", "moment": ""},
                       {"gebeurtenis": "Aanmaning", "moment": "na 14 dagen"}], "vragen": [], "weggehaald": 1}
    o = ev.beoordeel(g, uit)
    assert o["chronologisch"] is False and o["verzonnen_in_stap"] == ["14 dagen", "14"]
    assert o["ontbrekend_gevraagd"] == 0.0 and o["term_van_de_wet"] == 0.4 and o["weggehaald"] == 1
