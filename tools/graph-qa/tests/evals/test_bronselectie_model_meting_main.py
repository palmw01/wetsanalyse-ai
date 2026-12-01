"""De modelmeting van `eval.bronselectie_model_meting.main` als geheel, met een nep-model en een nep-graaf.

Geen model- of graafaanroep: de stappen van de meting zelf (route kiezen, meten, afval, keten, rangen) zijn vervangen door
vaste uitkomsten, zodat deze test alleen de optelling en de verslaglegging van `main` vastlegt.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from eval import bronselectie_model_meting as bm

SET = {"naam": "s"}


class _Meter:
    def __init__(self) -> None:
        self.totaal = 10

    def als_dict(self) -> dict[str, int]:
        return {"invoer": self.totaal}


class _Graaf:
    gesloten = False

    def close(self) -> None:
        _Graaf.gesloten = True


def _meting(route: str) -> dict:
    return {"recall_nodig": 0.5, "recall": 0.4, "precisie": 0.25, "aantal": 4, "verkeerde_deelvraag": 1,
            "verkeerd": [], "per_deelvraag": [{"opties": 3, "extra": "weg"}]}


@pytest.fixture
def nep(monkeypatch):
    from agent import config
    from agent.adapters import anthropic_llm, graphdb_graph

    monkeypatch.setenv("LEX_REVISIE", "abc123")
    monkeypatch.setattr(config.Settings, "from_env", classmethod(lambda cls: SimpleNamespace(llm_model="nep-model")))
    monkeypatch.setattr(anthropic_llm, "AnthropicLLM", lambda settings: SimpleNamespace(meter=_Meter()))
    monkeypatch.setattr(graphdb_graph, "make_graph", lambda settings: _Graaf())

    def kies(llm, model, meting, *, spoor=None, cache=None, werkgebied=False, vlaggen=None, limit=None):
        meting["llm_calls"] = meting.get("llm_calls", 0) + 1
        if spoor is not None:
            spoor.append({"set": "s"})
        return f"route {werkgebied} {vlaggen} {limit}"
    monkeypatch.setattr(bm, "model_kiest_route", kies)
    monkeypatch.setattr(bm, "lezer", lambda lokaal: None)
    monkeypatch.setattr(bm, "sets", lambda lees: [("set-een", SET), ("set-twee", SET)])
    monkeypatch.setattr(bm, "meet_intake", lambda graaf, s, routes: {k: _meting(k) for k in routes})
    monkeypatch.setattr(bm, "afval", lambda graaf, s, spoor: {
        "telling": {f: i + len(spoor) for i, f in enumerate(bm.FASEN)}, "voorbeelden": {bm.FASEN[0]: ["art. 1"]}})
    monkeypatch.setattr(bm, "keten", lambda graaf, s, sp, ketens: {
        "nodig": 3, "gekozen": 2, **{c: {"gevonden": 2, "kandidaten": 7} for c in ketens},
        "missers": [{"deelvraag": 1, "bron_iri": "urn:bwb:BWBR1:artikel:1", "op_de_lijst": True},
                    {"deelvraag": 2, "bron_iri": "urn:bwb:BWBR1:artikel:2", "op_de_lijst": False},
                    {"deelvraag": 3, "bron_iri": "urn:bwb:BWBR1:artikel:3", "op_de_lijst": False}]})
    monkeypatch.setattr(bm, "rangen", lambda graaf, s, llm, model, meting, cache: {"gemist": [
        {"deelvraag": 2, "bron_iri": "urn:bwb:BWBR1:artikel:2", "woorden": 4, "pool": 9, "buur": ""}]})


def test_de_volle_meting_telt_op_en_schrijft_het_rapport(nep, tmp_path, capsys):
    uit = tmp_path / "rapport.json"
    assert bm.main(["--rondes", "2", "--werkgebied", "--varianten", "kandidaten_120", "--keten", "standaard",
                    "--json", str(uit)]) == 0
    out = capsys.readouterr().out
    assert _Graaf.gesloten
    assert "model nep-model, commit abc123" in out
    assert "KETEN MIST set-een DV1 bwb:BWBR1:artikel:1: op de lijst, niet gekozen" in out
    assert "KETEN MIST set-een DV2 bwb:BWBR1:artikel:2: niet op de lijst (woorden 4, pool 9, buur -)" in out
    assert "KETEN MIST set-een DV3 bwb:BWBR1:artikel:3: niet op de lijst" in out
    assert "per werkgebied: nodig gem. 0.50" in out
    assert "KETEN TOTAAL (nodig gevonden / nodig, kandidaten): gekozen 4/6 | standaard 4/6 (14)" in out
    assert "AFVAL TOTAAL PER WERKGEBIED" in out
    assert "MODEL: 5 aanroepen" in out
    rapport = json.loads(uit.read_text())
    assert set(rapport) == {"verbruik", "afval", "afval_werkgebied", "verkeerde_deelvraag", "afval_varianten", "keten",
                            "sets"}
    assert rapport["afval"] == {f: 2 * (i + 1) for i, f in enumerate(bm.FASEN)}
    assert rapport["afval_varianten"] == {"kandidaten_120": {f: 2 * (i + 1) for i, f in enumerate(bm.FASEN)}}
    assert rapport["verkeerde_deelvraag"][bm.STANDAARD] == 2
    een = rapport["sets"]["set-een"]
    assert set(een) == {"routes", "afval", "afval_werkgebied", "keten", "afval kandidaten_120"}
    assert een["routes"][bm.STANDAARD]["per_deelvraag"] == [{"opties": 3}]
    assert set(rapport["keten"]) == {bm.MODEL, "variant kandidaten_120"}


def test_de_kale_meting_en_het_tokenplafond(nep, monkeypatch, capsys):
    assert bm.main([]) == 0
    out = capsys.readouterr().out
    assert "set-twee" in out and "KETEN" not in out and "PER WERKGEBIED" not in out
    monkeypatch.setattr(bm, "MAX_TOKENS", 5)
    assert bm.main([]) == 0
    out = capsys.readouterr().out
    assert "STOP: het verbruik (10) is boven 5; set-een en verder niet gemeten." in out


def test_zonder_model_gaan_de_kandidaten_en_afhankelijkheden_hun_eigen_weg(monkeypatch):
    monkeypatch.setattr(bm, "meet_kandidaten", lambda a: 7)
    monkeypatch.setattr(bm, "meet_afhankelijkheden", lambda a: 8)
    assert bm.main(["--kandidaten", "80"]) == 7
    assert bm.main(["--afhankelijkheden", "standaard"]) == 8
