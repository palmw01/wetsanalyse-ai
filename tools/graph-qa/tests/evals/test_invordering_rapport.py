"""`eval.invordering_rapport` rekent de bevroren proef na: dezelfde invoer geeft dezelfde rapporten als in de meetmap.

De meetmap is bewijs en wordt niet gewijzigd; deze tests lezen hem alleen. Geen model- of graafaanvragen.
"""
from __future__ import annotations

import copy

import pytest

from eval import invordering_rapport as ir
from eval.invordering_proef import MEETMAP


@pytest.fixture(scope="module")
def proef():
    pakket, manifest = ir.lees(MEETMAP / "proef-bronnen.json"), ir.lees(MEETMAP / "modelruns/manifest.json")
    runs = ir.laad_runs()
    for r in runs:                       # het rapport noemt het pad met `/`, ook op Windows
        r["_bestand"] = r["_bestand"].replace("\\", "/")
    return pakket, runs, manifest


def _bevroren(naam: str) -> str:
    return (MEETMAP / naam).read_text(encoding="utf-8")


def test_detectierapport_is_het_bevroren_rapport():
    assert ir.detectierapport() == _bevroren("detectieverschillen.md")


def test_modelrapport_en_dossier_zijn_de_bevroren_rapporten(proef):
    pakket, runs, manifest = proef
    _, md = ir.modelrapport(pakket, runs, manifest)
    assert md == _bevroren("model-vergelijking.md")
    assert ir.dossier(pakket, runs) == _bevroren("model-dossier.md")


def test_de_bevroren_runs_valideren(proef):
    pakket, runs, manifest = proef
    ir.valideer_runs(pakket, runs, manifest)
    ir.valideer_runs(pakket, runs[:10], manifest, volledig=False)
    with pytest.raises(ValueError, match="72 unieke"):
        ir.valideer_runs(pakket, runs[:10], manifest)


def _eerste_ok(runs):
    return next(i for i, r in enumerate(runs) if r["status"] == "ok" and r["variant"] == "C_context")


@pytest.mark.parametrize("sabotage, fout", [
    (lambda r: r.__setitem__("casussen_sha256", "x"), "andere bronnen"),
    (lambda r: r.__setitem__("model", "ander-model"), "code/model"),
    (lambda r: r.__setitem__("tokens", {**r["tokens"], "input_tokens": -1}), "tokentelling"),
    (lambda r: r["meting"].__setitem__("gedegradeerd", True), "terugvalparse"),
    (lambda r: r["voorstellen"][0]["ankers"][0].__setitem__("start", -1), "brongetrouw"),
    (lambda r: r["fusie"]["kandidaten"][0]["span"].__setitem__("tekst", "?"), "brongetrouw"),
    (lambda r: r["meting"]["broncontext"].__setitem__("passages", [{"bron_iri": "x", "bron_hash": "y"}]), "context wijkt af"),
    (lambda r: r["fusie"]["bijdragen"][0].__setitem__("versie", "v0"), "detectorversie"),
    (lambda r: r["fusie"].__setitem__("extra", 1), "reproduceerbaar"),
])
def test_een_afwijkende_run_wordt_geweigerd(proef, sabotage, fout):
    pakket, runs, manifest = proef
    runs = copy.deepcopy(runs)
    sabotage(runs[_eerste_ok(runs)])
    with pytest.raises(ValueError, match=fout):
        ir.valideer_runs(pakket, runs, manifest)


def test_kandidaatverschillen_verklaart_per_bewijs():
    def k(start, *codes, klassen=("Rechtssubject",), route="model", label="K1"):
        return {"bron": "b", "start": start, "eind": start + 3, "tekst": "abc", "label": label,
                "bewijs": [{"code": c} for c in codes], "possible_classes": list(klassen), "route": route}
    voor = [k(0, "TEMPORAL_KERNEL"), k(10, "X"), k(20, "CALCULATION_OTHER"), k(30, "TEMPORAL_PERIOD_NOUN"),
            k(40, "Y")]
    na = [k(0, "TEMPORAL_KERNEL", route="regel"), k(10, "X", label="K9"), k(20, "CALCULATION_OTHER", klassen=()),
          k(30, "TEMPORAL_PERIOD_NOUN", route="regel")]
    md = ir.kandidaatverschillen(voor, na)
    rijen = md[2:-1]
    assert len(rijen) == 4                     # alleen een ander label is geen verschil
    assert "Expliciete temporele kernhypothese" in rijen[0]
    assert "beschermde segmentgrenzen" in rijen[1]
    assert "kalenderperiodeherkenning" in rijen[2]
    assert rijen[3].endswith("| Rechtssubject / model | — | Bewijs/klasseruimte gewijzigd; zie volledige voor/na-rijen "
                             "in het meetbestand. |")
