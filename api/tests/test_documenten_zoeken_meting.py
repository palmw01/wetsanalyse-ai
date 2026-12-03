"""De retrieval-eval van de eigen documenten (ADR-019 fase 5a, `scripts/meet_documenten_zoeken.py`): de set is
bruikbaar (elke verwachte tekst staat letterlijk op zijn pagina), de maten rekenen goed, en de meting draait van begin
tot eind op SQLite en, met `ANNOTATIE_TEST_DSN`, op Postgres."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

from conftest import POSTGRES_DSN, vereis_postgres

_PAD = Path(__file__).resolve().parent.parent / "scripts" / "meet_documenten_zoeken.py"
_spec = importlib.util.spec_from_file_location("meet_documenten_zoeken", _PAD)
meting = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(meting)


def test_de_set_is_bruikbaar():
    s = meting.laad_set()
    assert meting.vormfouten(s) == []
    soorten = {v["soort"] for v in s["vragen"]}
    assert soorten == set(s["soorten"]), "elke soort heeft vragen"


def test_vormfouten_noemen_wat_niet_klopt():
    s = copy.deepcopy(meting.laad_set())
    v = s["vragen"]
    v[0]["verwacht"][0]["tekst"] = "dit staat er niet"
    v[1]["soort"] = "onbekend"
    v[2]["id"] = v[3]["id"]
    v[4]["zoekwoorden"] = " "
    v[5]["document"] = "bestaat-niet"
    v[6]["verwacht"][0]["pagina"] = 99
    geen = next(x for x in v if x["soort"] == "geen_antwoord")
    geen["verwacht"] = [{"pagina": 1, "tekst": "x"}]
    s["documenten"]["leeg"] = {"titel": ""}
    fouten = "\n".join(meting.vormfouten(s))
    for stuk in ("staat niet op p. 2", "onbekende soort", f"dubbel id {v[3]['id']}", "zoekwoorden zijn verplicht",
                 "onbekend document", "pagina 99 bestaat niet", "geen_antwoord heeft geen verwachting",
                 "leeg: titel en paginas"):
        assert stuk in fouten, stuk


def test_een_treffer_raakt_op_pagina_en_tekst_ook_over_een_afbreekteken():
    verwacht = [{"pagina": 3, "tekst": "betalingsachterstand van de aanvrager"}]
    t = {"document_id": "d", "pagina": 3, "tekst": "de betalings￾achterstand  van de\naanvrager liep op"}
    assert meting.raakt(t, "d", verwacht)
    assert not meting.raakt({**t, "pagina": 2}, "d", verwacht)
    assert not meting.raakt(t, "ander", verwacht)
    assert meting.rang([{**t, "pagina": 1}, t], "d", verwacht) == 2
    assert meting.rang([], "d", verwacht) is None


def test_maten():
    assert meting.maten([1, 2, None, 6]) == {"n": 4, "recall@5": 0.5, "recall@10": 0.75,
                                             "mrr": round((1 + 0.5 + 1 / 6) / 4, 3)}
    assert meting.maten([]) == {"n": 0, "recall@5": None, "recall@10": None, "mrr": None}


def test_rapport_noemt_de_missers_en_wat_er_bij_geen_antwoord_terugkwam():
    s = {"soorten": ["letterlijk", "geen_antwoord"]}
    uitslagen = [
        {"id": "A", "soort": "letterlijk", "vorm": "vraag", "tekst": "wat?", "aantal": 0, "rang": None},
        {"id": "A", "soort": "letterlijk", "vorm": "zoekwoorden", "tekst": "wat", "aantal": 2, "rang": 1},
        {"id": "G", "soort": "geen_antwoord", "vorm": "vraag", "tekst": "x", "aantal": 3, "rang": None},
        {"id": "G", "soort": "geen_antwoord", "vorm": "zoekwoorden", "tekst": "x", "aantal": 0, "rang": None},
    ]
    md = meting.rapport(s, uitslagen, "test")
    assert "niet gevonden: A (letterlijk: 'wat?')" in md
    assert "geen antwoord (treffers die toch terugkwamen): G 3" in md
    assert "recall@5 100%" in md and "recall@5 0%" in md


def _draai(tmp_path, *extra) -> dict:
    assert meting.main(["--uit", str(tmp_path), *extra]) == 0
    uit = json.loads((tmp_path / "uitslagen.json").read_text(encoding="utf-8"))
    assert (tmp_path / "rapport.md").read_text(encoding="utf-8").startswith("# Retrieval-eval")
    vragen = len(meting.laad_set()["vragen"])
    assert len(uit["uitslagen"]) == 2 * vragen
    return uit


def test_de_meting_draait_op_sqlite(tmp_path, monkeypatch):
    monkeypatch.delenv("ANNOTATIE_TEST_DSN", raising=False)
    uit = _draai(tmp_path, "--dsn", "")
    # Op SQLite telt `_zoek_python` de termen (een OF): een letterlijke vraag in zoekwoorden vindt zijn passage.
    letterlijk = uit["samenvatting"]["zoekwoorden"]["per_soort"]["letterlijk"]
    assert letterlijk["recall@10"] == 1.0


def test_een_set_met_fouten_meet_niet(tmp_path, capsys):
    s = meting.laad_set()
    s["vragen"][0]["soort"] = "onbekend"
    pad = tmp_path / "set.json"
    pad.write_text(json.dumps(s), encoding="utf-8")
    assert meting.main(["--set", str(pad), "--dsn", ""]) == 2
    assert "onbekende soort" in capsys.readouterr().err


@vereis_postgres()
def test_de_meting_draait_op_postgres(tmp_path):
    uit = _draai(tmp_path, "--dsn", POSTGRES_DSN)
    # Een nummer in zoekwoorden ("vraag 25a", "artikel 26 Invorderingswet 1990") vindt de fulltext altijd.
    assert uit["samenvatting"]["zoekwoorden"]["per_soort"]["nummer"]["recall@5"] == 1.0
