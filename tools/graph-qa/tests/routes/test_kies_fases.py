"""Karakterisering van `supervisie._kies` op takken die de andere suites niet raken (refactor van 28 nov 2026: de
router is in fases gesplitst, `_FASES_ZONDER_GESPREK` en `_FASES_MET_GESPREK`; de volgorde en de routes bleven gelijk)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from agent.kaart_beurt import KAARTPREFIX
from agent.nodes import supervisie

#: Een lopend gesprek: één eerdere beurt, zodat `_vervolgcontext` niet leeg is.
GESPREK = [{"role": "user", "content": "Wat regelt artikel 9 Iw 1990?"},
           {"role": "assistant", "content": [{"type": "text", "text": "Artikel 9 regelt de betaaltermijn."}]}]


def _kies(monkeypatch, **state):
    events: list[dict] = []
    monkeypatch.setattr(supervisie, "get_stream_writer", lambda: events.append)
    b = SimpleNamespace(settings=SimpleNamespace(legt_zelf_vast=True), graph=None, kinderen=None)
    vraag = state.pop("question", "Wat regelt artikel 9?")
    berichten = state.pop("messages", [{"role": "user", "content": vraag}])
    return supervisie._kies(b, {"question": vraag, "messages": berichten, "modus": "auto", **state}), events


def test_een_klik_op_de_keuzekaart_van_de_begrippen_is_de_begrippentaak_zonder_model(monkeypatch):
    upd, _ = _kies(monkeypatch, intake_actie={"intake_id": f"{KAARTPREFIX}w1", "actie": "antwoord",
                                              "keuzes": ["vergelijken:b1:b2"]})
    assert upd["specialist"] == "agent_taak" and upd["plan"] == "begrippen: vergelijken"


def test_bepaling_toevoegen_is_de_bronselectie(monkeypatch):
    upd, events = _kies(monkeypatch, actie="bepaling_toevoegen", werkgebied_id="w1")
    assert upd["specialist"] == "bronselectie"
    assert any("zoekt met je een bepaling op" in str(e) for e in events)


@pytest.mark.parametrize("vraag, specialist", [
    ("welke begrippen hebben we al geaccordeerd?", "begrippen_lezen"),
    ("Welke regels zijn al geaccordeerd?", "regels_lezen"),
])
def test_een_leesvraag_in_een_gesprek_gaat_na_de_vaste_routes_naar_de_leesroute(monkeypatch, vraag, specialist):
    upd, _ = _kies(monkeypatch, question=vraag, messages=[*GESPREK, {"role": "user", "content": vraag}])
    assert upd["specialist"] == specialist


@pytest.mark.parametrize("vraag, specialist", [
    ("welke begrippen hebben we al geaccordeerd?", "begrippen_lezen"),
    ("Welke regels zijn al geaccordeerd?", "regels_lezen"),
])
def test_een_leesvraag_zonder_gesprek_gaat_meteen_naar_de_leesroute(monkeypatch, vraag, specialist):
    upd, _ = _kies(monkeypatch, question=vraag)
    assert upd["specialist"] == specialist


def test_een_subagent_kiest_geen_route(monkeypatch):
    upd, _ = _kies(monkeypatch, opdracht=True, specialist="retrieval")
    assert (upd["specialist"], upd["worker_plan"]) == ("retrieval", ["retrieval"])


def test_een_gewone_vraag_gaat_naar_de_centrale_agent(monkeypatch):
    upd, _ = _kies(monkeypatch, question="Hoe verhoudt de invordering zich tot de heffing?")
    assert upd["specialist"] in ("centraal", "centraal_breed")
