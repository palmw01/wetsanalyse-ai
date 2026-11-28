"""Karakterisering van `agent_node` op de takken die de andere suites niet raken (refactor van 28 nov 2026: de node is
in benoemde stappen gesplitst, het gedrag bleef gelijk). Een nep-agent levert de modelronde; de rest is de echte code."""
from __future__ import annotations

import json
from types import SimpleNamespace

from agent.nodes import antwoord as antwoordnodes
from fakes import make_settings

REGEL = "regel-1"
ZOEK_REGELS = ("search_regels", json.dumps({"status": "ok", "volledig": True, "aantal": 1, "resultaten": [
    {"id": REGEL, "naam": "Termijn van betaling", "werkgebied_id": "wg", "werkgebied": "Termijnen",
     "uitvoer": "betaaltermijn", "regel_status": "concept", "soort": "afleidingsregel"}]}))


def _blok(tekst: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=tekst)


def _node(monkeypatch, state: dict, tekst: str, sjablonen=frozenset()):
    """Draai `agent_node` met een agent die `tekst` antwoordt; (de update, de events, wat het model kreeg)."""
    events: list[dict] = []
    gekregen: dict = {}

    def ronde(_llm, _settings, **k):
        gekregen.update(k)
        return SimpleNamespace(content=[_blok(tekst)], stop_reason="end_turn")

    agent = SimpleNamespace(profiel=SimpleNamespace(connectors=()), extern=lambda _b: [], systeemtekst="SYSTEEM",
                            sjablonen=lambda _b: sjablonen, eigen_tools=frozenset(), ronde=ronde)
    monkeypatch.setattr(antwoordnodes, "get_stream_writer", lambda: events.append)
    monkeypatch.setattr(antwoordnodes, "agent_van", lambda _s: agent)
    b = SimpleNamespace(settings=make_settings(), llm=None, memory_context=lambda _s: "", advies_context=lambda _s: "")
    vraag = state.get("question", "Welke regels gelden?")
    upd = antwoordnodes.agent_node(b, {"question": vraag, "messages": [{"role": "user", "content": vraag}],
                                       "specialist": "centraal", "turns": 0, **state})
    return upd, events, gekregen


def test_een_rapport_van_een_subagent_staat_in_de_context_van_de_beurt(monkeypatch):
    _, _, gekregen = _node(monkeypatch, {"rapporten": "\n\nRAPPORT VAN DE SUBAGENT: drie stukken gelezen."}, "Klaar.")
    assert "RAPPORT VAN DE SUBAGENT: drie stukken gelezen." in json.dumps(gekregen["berichten"], ensure_ascii=False)
    assert gekregen["systeem"] == ["SYSTEEM"]


def test_zonder_rapport_staat_er_geen_rapport_in_de_context(monkeypatch):
    _, _, gekregen = _node(monkeypatch, {}, "Klaar.")
    assert "RAPPORT" not in json.dumps(gekregen["berichten"], ensure_ascii=False)


def test_de_meetvlag_zet_de_context_in_de_systeemprompt(monkeypatch):
    _, _, gekregen = _node(monkeypatch, {"rapporten": "RAPPORT X", "beurtcontext_plek": "systeem"}, "Klaar.")
    assert gekregen["systeem"][0] == "SYSTEEM" and "RAPPORT X" in gekregen["systeem"][1]
    assert gekregen["berichtpunten"] == ()


def test_de_leesroute_voor_regels_zet_de_tekst_om_naar_het_sjabloon_zonder_modelronde(monkeypatch):
    upd, _, _ = _node(monkeypatch, {"regels_lezen": True, "source_trace": [ZOEK_REGELS]},
                      "De Termijn van betaling geldt hier.", sjablonen=frozenset({"antwoord_regels"}))
    [aanroep] = upd["pending_tools"]
    assert aanroep["name"] == "antwoord_regels" and aanroep["input"]["regels"] == [REGEL]
    assert aanroep["input"]["kort_antwoord"] == "De Termijn van betaling geldt hier."
    assert upd["messages"][0]["content"][0]["type"] == "tool_use" and "answer" not in upd


def test_zonder_regel_in_de_trace_blijft_de_tekst_het_antwoord(monkeypatch):
    upd, _, _ = _node(monkeypatch, {"regels_lezen": True, "source_trace": []}, "Er is geen regel.",
                      sjablonen=frozenset({"antwoord_regels"}))
    assert upd["pending_tools"] == [] and upd["answer"] == "Er is geen regel."


def test_een_corrigeerde_beurt_zet_niet_om(monkeypatch):
    upd, _, _ = _node(monkeypatch, {"regels_lezen": True, "corrected": True, "source_trace": [ZOEK_REGELS]},
                      "De Termijn van betaling geldt hier.", sjablonen=frozenset({"antwoord_regels"}))
    assert upd["pending_tools"] == [] and upd["answer"] == "De Termijn van betaling geldt hier."


def test_een_tekstantwoord_wordt_het_antwoord_en_gaat_als_tekst_de_historie_in(monkeypatch):
    upd, _, _ = _node(monkeypatch, {}, "Artikel 9 regelt de betaling.")
    assert upd["answer"] == "Artikel 9 regelt de betaling." and upd["pending_tools"] == []
    assert upd["messages"] == [{"role": "assistant", "content": [{"type": "text", "text": "Artikel 9 regelt de betaling."}]}]
    assert (upd["turns"], upd["afgekapt"], upd["sjabloon_nu"], upd["ophalen_nu"]) == (1, False, False, False)
