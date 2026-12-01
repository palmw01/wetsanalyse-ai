"""De rekenregels van `eval.criteria`: elke regelsoort geslaagd, gezakt en niet gemeten, zonder model of graaf."""
from __future__ import annotations

import json

import pytest
import yaml

from eval import criteria

TEKST = "De ontvanger kan uitstel verlenen."


def _rij(start, eind, *klassen, rid="k1"):
    return {"id": rid, "start": start, "eind": eind, "possible_classes": list(klassen)}


def _audit(rijen, *, gedekt=(), per_klasse=None, ankers=(), diagnostiek=(), extra_casus=None):
    per_casus = {"c1": {"tekst": TEKST, "scenario": {"S0": rijen}}}
    per_casus.update(extra_casus or {})
    return {"per_casus": per_casus, "scenario": {"S0": {"gedekte_ankers": list(gedekt)}},
            "kandidaat_eval": {"per_klasse": per_klasse or {}}, "referentieankers": list(ankers),
            "diagnostiek": list(diagnostiek)}


ONTVANGER = (3, 12)          # "ontvanger"
ANKER = {"id": "c1/a1", "bron": "c1", "start": 3, "eind": 12, "klasse": "Rechtssubject"}


# --- recall_niet_lager ---------------------------------------------------------------------------

def test_recall_niet_lager():
    regel = {"soort": "recall_niet_lager"}
    voor = _audit([], per_klasse={"Rechtssubject": {"candidate_recall": 0.8, "met_klasse": 0.5}})
    gelijk = _audit([], per_klasse={"Rechtssubject": {"candidate_recall": 0.8, "met_klasse": 0.6}})
    assert criteria.toets(regel, voor, gelijk, None, None) == ("geslaagd", "")
    lager = _audit([], per_klasse={"Rechtssubject": {"candidate_recall": 0.7, "met_klasse": 0.5}})
    uitslag, detail = criteria.toets(regel, voor, lager, None, None)
    assert uitslag == "gezakt" and "Rechtssubject candidate_recall: 0.8 → 0.7" in detail
    weg = _audit([], per_klasse={})
    assert criteria.toets(regel, voor, weg, None, None)[0] == "gezakt"


# --- geen_verloren_ankers -------------------------------------------------------------------------

def test_geen_verloren_ankers():
    regel = {"soort": "geen_verloren_ankers"}
    voor = _audit([], gedekt=["a", "b"])
    assert criteria.toets(regel, voor, _audit([], gedekt=["a", "b", "c"]), None, None) == ("geslaagd", "")
    assert criteria.toets(regel, voor, _audit([], gedekt=["b"]), None, None) == ("gezakt", "a")


# --- anker_klasse_behouden ------------------------------------------------------------------------

def test_anker_klasse_behouden():
    regel = {"soort": "anker_klasse_behouden", "klasse": "Rechtssubject"}
    voor = _audit([_rij(*ONTVANGER, "Rechtssubject")], ankers=[ANKER])
    behouden = _audit([_rij(*ONTVANGER, "Rechtssubject", "Rechtsobject")], ankers=[ANKER])
    assert criteria.toets(regel, voor, behouden, None, None) == ("geslaagd", "")
    kwijt = _audit([_rij(*ONTVANGER, "Rechtsobject")], ankers=[ANKER])
    assert criteria.toets(regel, voor, kwijt, None, None) == ("gezakt", "c1/a1")
    zonder_kandidaat = _audit([], ankers=[ANKER])
    assert criteria.toets(regel, voor, zonder_kandidaat, None, None) == ("gezakt", "c1/a1")


def test_anker_klasse_behouden_had_hem_niet_of_andere_klasse():
    regel = {"soort": "anker_klasse_behouden", "klasse": "Rechtssubject"}
    voor = _audit([], ankers=[ANKER])                       # voor geen kandidaat: niets te verliezen
    assert criteria.toets(regel, voor, _audit([], ankers=[ANKER]), None, None) == ("geslaagd", "")
    ander = {**ANKER, "klasse": "Rechtsobject"}
    na = _audit([], ankers=[ander])
    assert criteria.toets(regel, _audit([_rij(*ONTVANGER, "Rechtsobject")]), na, None, None) == ("geslaagd", "")


def test_anker_klasse_behouden_alleen_gekozen_ankers():
    tweede = {**ANKER, "id": "c1/a2"}
    voor = _audit([_rij(*ONTVANGER, "Rechtssubject")], ankers=[ANKER, tweede])
    na = _audit([], ankers=[ANKER, tweede])
    regel = {"soort": "anker_klasse_behouden", "klasse": "Rechtssubject", "ankers": ["c1/a2"]}
    assert criteria.toets(regel, voor, na, None, None) == ("gezakt", "c1/a2")
    onbekend = {**regel, "ankers": ["c1/zz"]}
    uitslag, detail = criteria.toets(onbekend, voor, na, None, None)
    assert uitslag == "gezakt" and "onbekende ankers: ['c1/zz']" in detail


# --- element_kandidaat -----------------------------------------------------------------------------

@pytest.fixture
def concept(monkeypatch):
    c = {"tekst": TEKST, "gold": [{"gid": "g1", "start": 3, "eind": 13}]}   # met spatie: kern is 3–12
    monkeypatch.setattr(criteria, "_concept", lambda casus: c)
    return c


def test_element_kandidaat(concept):
    regel = {"soort": "element_kandidaat", "element": "c1/g1", "klasse": "Rechtssubject"}
    na = _audit([_rij(*ONTVANGER, "Rechtssubject")])
    assert criteria.toets(regel, {}, na, None, None) == ("geslaagd", "['Rechtssubject']")
    uitslag, detail = criteria.toets(regel, {}, _audit([]), None, None)
    assert uitslag == "gezakt" and "geen kandidaat op 3–12 ('ontvanger')" in detail
    verkeerd = _audit([_rij(*ONTVANGER, "Rechtsobject")])
    assert criteria.toets(regel, {}, verkeerd, None, None) == ("gezakt", "klassen op de plek: ['Rechtsobject']")
    verboden = {**regel, "zonder_klasse": ["Rechtsobject"]}
    beide = _audit([_rij(*ONTVANGER, "Rechtssubject", "Rechtsobject")])
    assert criteria.toets(verboden, {}, beide, None, None) == ("gezakt", "draagt nog ['Rechtsobject']")
    zonder_klasse = {"soort": "element_kandidaat", "element": "c1/g1"}
    assert criteria.toets(zonder_klasse, {}, beide, None, None)[0] == "geslaagd"


# --- geen_klasse_op_tekst ---------------------------------------------------------------------------

def test_geen_klasse_op_tekst():
    regel = {"soort": "geen_klasse_op_tekst", "casus": "c1", "tekst": "ontvanger", "klasse": "Rechtsobject"}
    goed = _audit([_rij(*ONTVANGER, "Rechtssubject")])
    assert criteria.toets(regel, {}, goed, None, None) == ("geslaagd", "1 kandidaten")
    fout = _audit([_rij(*ONTVANGER, "Rechtsobject")])
    assert criteria.toets(regel, {}, fout, None, None) == ("gezakt", "3–12")
    uitslag, detail = criteria.toets(regel, {}, _audit([]), None, None)
    assert uitslag == "gezakt" and "verdwenen" in detail
    mag_weg = {**regel, "moet_bestaan": False}
    assert criteria.toets(mag_weg, {}, _audit([]), None, None) == ("geslaagd", "0 kandidaten")


def test_geen_klasse_op_tekst_alleen_op_start():
    regel = {"soort": "geen_klasse_op_tekst", "casus": "c1", "tekst": "ontvanger", "klasse": "Rechtsobject",
             "start": 99}
    fout = _audit([_rij(*ONTVANGER, "Rechtsobject")])
    assert criteria.toets(regel, {}, fout, None, None)[0] == "gezakt"      # geen kandidaat op 99
    assert criteria.toets({**regel, "start": 3}, {}, fout, None, None) == ("gezakt", "3–12")


# --- alleen_toegestane_wijzigingen ---------------------------------------------------------------------

def test_alleen_toegestane_wijzigingen():
    regel = {"soort": "alleen_toegestane_wijzigingen"}
    voor = _audit([_rij(*ONTVANGER, "Rechtssubject")])
    assert criteria.toets(regel, voor, voor, None, None) == ("geslaagd", "")
    na = _audit([_rij(*ONTVANGER, "Rechtssubject", "Rechtsobject")])
    uitslag, detail = criteria.toets(regel, voor, na, None, None)
    assert uitslag == "gezakt" and "c1 klassen 'ontvanger' +['Rechtsobject'] -[]" in detail
    toegestaan = {**regel, "toegestaan": {"c1": ["ontvanger"]}}
    assert criteria.toets(toegestaan, voor, na, None, None) == ("geslaagd", "")


def test_alleen_toegestane_wijzigingen_slaat_diagnostiek_over():
    regel = {"soort": "alleen_toegestane_wijzigingen"}
    extra = {"c2": {"tekst": TEKST, "diagnostisch": True, "scenario": {"S0": [_rij(*ONTVANGER, "Rechtsobject")]}}}
    voor = _audit([], extra_casus={"c2": {"tekst": TEKST, "scenario": {"S0": []}}})
    na = _audit([_rij(*ONTVANGER, "Rechtsobject")], extra_casus=extra, diagnostiek=["c1"])
    assert criteria.toets(regel, voor, na, None, None) == ("geslaagd", "")


# --- model_min_niet_lager ---------------------------------------------------------------------------

@pytest.fixture
def spreiding(monkeypatch):
    from eval import vergelijk_rapporten

    def analyse(m):
        return {"routes": {vergelijk_rapporten.ROUTE: {"spreiding": m}}}
    monkeypatch.setattr(vergelijk_rapporten, "_analyse", analyse)


def test_model_min_niet_lager(spreiding):
    regel = {"soort": "model_min_niet_lager", "metric": "micro_f1"}
    assert criteria.toets(regel, {}, {}, None, None)[0] == "niet_gemeten"
    voor, beter, slechter = ({"micro_f1": {"min": x}} for x in (0.5, 0.6, 0.4))
    assert criteria.toets(regel, {}, {}, voor, beter) == ("geslaagd", "min 0.5 → 0.6")
    assert criteria.toets(regel, {}, {}, voor, slechter) == ("gezakt", "min 0.5 → 0.4")
    assert criteria.toets(regel, {}, {}, voor, {})[0] == "niet_gemeten"


def test_model_min_niet_lager_per_klasse(spreiding):
    regel = {"soort": "model_min_niet_lager", "metric": "per_klasse_f1", "klasse": "Rechtssubject"}
    voor = {"per_klasse_f1": {"Rechtssubject": {"min": 0.5}}}
    na = {"per_klasse_f1": {"Rechtssubject": {"min": 0.5}}}
    assert criteria.toets(regel, {}, {}, voor, na)[0] == "geslaagd"
    assert criteria.toets(regel, {}, {}, voor, {"per_klasse_f1": {}})[0] == "niet_gemeten"


def test_onbekende_soort():
    with pytest.raises(ValueError, match="onbekende regelsoort"):
        criteria.toets({"soort": "raden"}, {}, {}, None, None)


# --- evalueer en main ---------------------------------------------------------------------------------

def test_evalueer_poort_en_waarneming():
    voor = _audit([], gedekt=["a"])
    na = _audit([], gedekt=[])
    crit = {"naam": "proef", "regels": [
        {"id": "r1", "soort": "geen_verloren_ankers", "poort": False},
        {"id": "r2", "soort": "geen_klasse_op_tekst", "casus": "onbekend", "tekst": "x", "klasse": "y"},
    ]}
    u = criteria.evalueer(crit, voor, na)
    assert [r["uitslag"] for r in u["regels"]] == ["gezakt", "gezakt"]
    assert u["regels"][1]["detail"].startswith("ontbreekt:")
    assert u["geslaagd"] is False
    crit["regels"] = crit["regels"][:1]
    assert criteria.evalueer(crit, voor, na)["geslaagd"] is True    # alleen een waarneming zakte


def test_main(tmp_path, monkeypatch, capsys):
    voor, na = tmp_path / "voor.json", tmp_path / "na.json"
    voor.write_text(json.dumps(_audit([], gedekt=["a"])))
    na.write_text(json.dumps(_audit([], gedekt=["a"])))
    crit = tmp_path / "c.yaml"
    crit.write_text(yaml.safe_dump({"naam": "proef", "regels": [{"id": "r1", "soort": "geen_verloren_ankers"}]}))
    uit = tmp_path / "uit.json"
    monkeypatch.setattr("sys.argv", ["criteria", str(crit), "--audit-voor", str(voor), "--audit-na", str(na),
                                     "--json", str(uit)])
    assert criteria.main() == 0
    assert "proef: GESLAAGD" in capsys.readouterr().out
    assert json.loads(uit.read_text())["geslaagd"] is True
    na.write_text(json.dumps(_audit([], gedekt=[])))
    assert criteria.main() == 1


def test_elke_soort_heeft_een_rekenregel():
    assert set(criteria.SOORTEN) == set(criteria.AUDITREGELS) | {"model_min_niet_lager"}
