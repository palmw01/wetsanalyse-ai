"""De rekenregels van de begrippen-evals: betekenisonderzoek (offline), kaartacties en uitleg (graaf en model nep).

`betekenisonderzoek_eval` is offline en deterministisch; de test draait hem zoals de meting. `kaartacties_eval` en
`uitleg_eval` vragen de graaf en het model: hier krijgen ze vaste antwoorden, zodat alleen de telling en het verslag
getoetst worden.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from eval import betekenisonderzoek_eval as bo
from eval import kaartacties_eval as kae
from eval import uitleg_eval as ue


# --- betekenisonderzoek ---------------------------------------------------------------------------------------------

def test_het_betekenisonderzoek_is_deterministisch_en_markeert_de_foutgevallen():
    r = bo.rapport()
    assert r["deterministisch"]
    assert [c["casus"] for c in r["casussen"]] == sorted(bo.FOUTGEVALLEN)
    assert all(c["markering"]["gevonden"] for c in r["casussen"])
    assert r["uitval"]["budget"]["ontbrekend"] and r["uitval"]["onbereikbaar"]["ontbrekend"]
    tekst = bo.tekst(r)
    assert tekst.startswith("# Betekenisonderzoek – oud tegenover nieuw") and "Deterministisch: ja" in tekst


def test_het_betekenisonderzoek_als_programma(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["betekenisonderzoek_eval"])
    assert bo.main() == 0
    assert "## Uitval" in capsys.readouterr().out
    monkeypatch.setattr("sys.argv", ["betekenisonderzoek_eval", "--json"])
    assert bo.main() == 0
    assert json.loads(capsys.readouterr().out)["deterministisch"] is True


# --- kaartacties ---------------------------------------------------------------------------------------------------

class _Graaf:
    gesloten = False

    def close(self):
        _Graaf.gesloten = True


def _voorstel(iri, soort, definitie):
    return {"definitie": {"definitie_bron_iri": iri, "vindplaats_soort": soort, "definitie": definitie,
                          "definitie_vindplaats": "art. 1"}}


@pytest.fixture
def brondefinities(monkeypatch):
    plaats = kae.ka.PLAATSEN
    antwoorden = {
        "goed": SimpleNamespace(voorstellen=[_voorstel("urn:a", plaats[0], "de ontvanger"),
                                             _voorstel("urn:b", plaats[1], "niet letterlijk")], melding=""),
        "leeg": SimpleNamespace(voorstellen=[], melding="geen definitie"),
    }
    monkeypatch.setattr(kae.bk, "zoek_brondefinities", lambda graph, invoer: antwoorden[invoer["begrip"]["inhoud"]["naam"]])
    monkeypatch.setattr(kae, "_brontekst", lambda graph, iri: "onder de ontvanger wordt verstaan" if iri == "urn:a" else "")
    return plaats


def test_kaartacties_telt_recall_plaats_volgorde_en_letterlijkheid(brondefinities):
    plaats = brondefinities
    cases = [{"id": "c1", "naam": "goed", "selecties": ["urn:a"], "verwacht": {"urn:a": plaats[0], "urn:c": plaats[0]}},
             {"id": "c2", "naam": "leeg", "selecties": [], "verwacht": {}}]
    r = kae.meet(None, cases)
    een, twee = r["cases"]
    assert een["recall"] == 0.5 and (een["plaats_goed"], een["plaats_van"]) == (1, 1)
    assert een["volgorde"] and not een["letterlijk"] and een["voorstellen"] == 2
    assert twee == {**twee, "recall": 1.0, "voorstellen": 0, "melding": "geen definitie", "letterlijk": True}
    assert r["totaal"] == {"recall": 0.75, "plaats": 1.0, "volgorde": 1.0, "letterlijk": 0.5}


def test_kaartacties_als_programma(brondefinities, monkeypatch, tmp_path, capsys):
    plaats = brondefinities
    monkeypatch.setattr(kae, "_graaf", _Graaf)
    cases = {"cases": [{"id": "c1", "naam": "goed", "selecties": ["urn:a"], "verwacht": {"urn:a": plaats[0]}}]}
    (tmp_path / "set.json").write_text(json.dumps(cases), encoding="utf-8")
    monkeypatch.setattr(kae, "SET", tmp_path / "set.json")
    uit = tmp_path / "r.json"
    assert kae.main(["--json", str(uit)]) == 1                  # niet alles letterlijk
    assert _Graaf.gesloten and "letterlijk NEE" in capsys.readouterr().out
    assert json.loads(uit.read_text(encoding="utf-8"))["totaal"]["recall"] == 1.0


# --- uitleg ---------------------------------------------------------------------------------------------------------

def test_uitleg_vat_de_pogingen_samen():
    code = ue.begrip_b1.CODES[0]
    pogingen = [{"uitleg": "a", "codes": [], "zinnen": 2, "woorden_per_zin": 8.0},
                {"uitleg": "b", "codes": [code], "zinnen": 4, "woorden_per_zin": 12.0},
                {"uitleg": "", "codes": []}]
    s = ue.vat_samen(pogingen)
    assert s["pogingen"] == 3 and s["voorstel"] == pytest.approx(2 / 3)
    assert s["schoon"] == 0.5 and s["per_code"][code] == 0.5
    assert (s["zinnen"], s["woorden_per_zin"]) == (3.0, 10.0)
    assert ue.vat_samen([])["voorstel"] == 0.0


def test_uitleg_zonder_brondefinitie_vraagt_geen_model(monkeypatch):
    monkeypatch.setattr(ue.bk, "zoek_brondefinities", lambda graph, invoer: SimpleNamespace(voorstellen=[], melding=""))
    case = {"id": "c1", "naam": "x", "selecties": []}
    assert ue.een_uitleg(None, "m", None, case) == {"case": "c1", "uitleg": "", "melding": "geen brondefinitie",
                                                     "codes": []}


def test_uitleg_met_een_voorstel_en_zonder(monkeypatch):
    monkeypatch.setattr(ue.bk, "zoek_brondefinities",
                        lambda graph, invoer: SimpleNamespace(voorstellen=[_voorstel("urn:a", "definitie", "de x")],
                                                              melding=""))
    monkeypatch.setattr(ue, "_brontekst", lambda graph, iri: "Onder x wordt verstaan: de x.")
    monkeypatch.setattr(ue.ka, "_vraag", lambda *a: {"nep": True})
    code = ue.begrip_b1.CODES[0]
    monkeypatch.setattr(ue.ka, "valideer_uitleg", lambda k, frs, item: SimpleNamespace(
        voorstellen=[{"tekst": "Een x is iets. Het is kort.", "aandachtspunten": [code, "ANDERS"]}], melding=""))
    monkeypatch.setattr(ue, "_woorden_per_zin", lambda tekst: (2, 3.0))
    case = {"id": "c1", "naam": "x", "selecties": ["urn:a"]}
    assert ue.een_uitleg(None, "m", None, case) == {"case": "c1", "uitleg": "Een x is iets. Het is kort.", "melding": "",
                                                     "zinnen": 2, "woorden_per_zin": 3.0, "codes": [code]}
    monkeypatch.setattr(ue.ka, "valideer_uitleg", lambda k, frs, item: SimpleNamespace(voorstellen=[], melding="weg"))
    assert ue.een_uitleg(None, "m", None, case)["melding"] == "weg"


def test_uitleg_als_programma(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(ue, "_instellingen", lambda: SimpleNamespace(llm_model="m"))
    monkeypatch.setattr(ue, "_graaf", lambda settings: _Graaf())
    monkeypatch.setattr(ue, "_llm", lambda settings: None)
    monkeypatch.setattr(ue, "een_uitleg", lambda llm, model, graph, c: {
        "case": c["id"], "uitleg": "u", "codes": [], "zinnen": 1, "woorden_per_zin": 5.0})
    (tmp_path / "set.json").write_text(json.dumps({"cases": [{"id": "c1"}, {"id": "c2"}]}), encoding="utf-8")
    monkeypatch.setattr(ue, "SET", tmp_path / "set.json")
    uit = tmp_path / "r.json"
    assert ue.main(["--runs", "2", "--json", str(uit)]) == 0
    out = capsys.readouterr().out
    assert "run 2: voorstel 1.00 · schoon 1.00" in out and "voorstel 1.00 · schoon 1.00" in out
    assert len(json.loads(uit.read_text(encoding="utf-8"))["pogingen"]) == 2
