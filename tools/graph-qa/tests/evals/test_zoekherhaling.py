"""X7a: de telling van herhaald zoeken over gesprekken (`eval/zoekherhaling.py`), zonder model."""
from __future__ import annotations

import json

from eval import zoekherhaling as z


def _ev(tool, doel=None, filters=None, status="ok", phase="end"):
    return {"type": "tool_execution", "tool": tool, "doel": doel or {}, "filters": filters or {}, "status": status,
            "phase": phase}


def _gesprek(gid, werkgebied, *beurten, created="2026-12-01", account="analist"):
    return {"id": gid, "werkgebied_id": werkgebied, "created": created, "account": account,
            "berichten": [{"rol": "user"}] + [{"rol": "assistant", "tool_executions": list(b)} for b in beurten]}


LID = _ev("get_lid", {"bwb_id": "BWBR0004770", "artikel": "9", "lid": "1"})


def test_sleutel_negeert_bladeren_en_lege_waarden():
    a = z.sleutel(_ev("get_lid", {"bwb_id": "B", "artikel": "9"}, {"offset": 0, "limit": 5}))
    b = z.sleutel(_ev("get_lid", {"bwb_id": "B", "artikel": "9", "lid": ""}, {"offset": 20}))
    assert a and a == b


def test_een_zoekterm_die_het_event_niet_draagt_is_niet_te_vergelijken():
    # search_wetgeving heeft `query`, en die staat niet in het event: met alleen een bwb-id is het niet dezelfde vraag.
    assert "query" in z.ONZICHTBAAR["search_wetgeving"]
    assert z.sleutel(_ev("search_wetgeving", {"bwb_id": "B"}, {"soort": "Artikel"})) == ""
    assert z.sleutel(_ev("lees_document")) == ""


def test_een_zoekvraag_met_alleen_een_soort_is_niet_te_vergelijken():
    assert z.sleutel(_ev("zoek_kamerstukken", filters={"volgorde": "nieuwste", "aantal": 10})) == ""
    assert z.sleutel(_ev("zoek_kamerstukken", filters={"dossier": "32140"})) != ""


def test_herhaald_in_hetzelfde_gesprek_en_over_gesprekken():
    g1 = _gesprek("g1", "w1", [LID], [LID], created="2026-12-01")
    g2 = _gesprek("g2", "w1", [LID, _ev("search_wetgeving")], created="2026-12-02")
    g3 = _gesprek("g3", "", [LID])  # los gesprek: valt erbuiten
    [u] = z.meet([g2, g1, g3])
    assert (u.groep, u.gesprekken, u.met_aanroepen, u.aanroepen) == ("w1", 2, 2, 4)
    assert (u.vergelijkbaar, u.niet_te_vergelijken) == (3, 1)
    assert (u.herhaald_zelfde_gesprek, u.herhaald_over_gesprekken) == (1, 1)
    assert u.per_tool_over == {"get_lid": 1} and len(u.voorbeelden) == 1
    assert round(u.aandeel_over, 2) == 0.33


def test_fouten_en_starts_tellen_niet():
    g = _gesprek("g1", "w1", [LID | {"phase": "start"}, _ev("get_lid", {"bwb_id": "B"}, status="error"), LID])
    [u] = z.meet([g])
    assert u.aanroepen == 1


def test_per_account_als_ijkpunt():
    uit = z.meet([_gesprek("g1", "", [LID]), _gesprek("g2", "", [LID], account="b")], groep="account")
    assert [u.groep for u in uit] == ["analist", "b"]
    assert all(u.herhaald_over_gesprekken == 0 for u in uit)


def test_rapport_en_main(tmp_path, capsys):
    assert "niets te meten" in z.rapport([], "werkgebied")
    pad = tmp_path / "g.json"
    pad.write_text(json.dumps([_gesprek("g1", "w1", [LID]), _gesprek("g2", "w1", [LID], created="2026-12-03")]))
    assert z.main([str(pad)]) == 0
    assert "| w1 | 2 (2) | 2 | 2 | 0 | 0 | 1 (50%) |" in capsys.readouterr().out
    assert z.main([str(pad), "--json"]) == 0
    [u] = json.loads(capsys.readouterr().out)
    assert u["herhaald_over_gesprekken"] == 1 and u["aandeel_over"] == 0.5
