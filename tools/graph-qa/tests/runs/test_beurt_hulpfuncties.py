"""De hulpfuncties die uit de beurtstromen kwamen (Sonar G4): de takken die de stromen zelf zelden raken.

Bewaakt:
1. `answer_stream` bouwt zonder meegegeven graaf of model de standaard, met de meter van de aanroeper, en laat
   een leesvraag door als de brongraaf niet opkomt (een andere vraag niet);
2. de kaartactie: stoppen tijdens het wachten op een lopende run, en een fout uit de kaart-run is een `fout`;
3. de kaart-run: de budgetpoort van de api, de eigen graaf die weer dicht gaat, en een uitkomst zonder voorstel;
4. de bronnenrun: dezelfde budgetpoort;
5. de werkgebied-annotatie: de ouder van de reeks en de budgetpoort met een aandeel.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from agent import agent as agent_mod
from agent import begrip_kaart, bronnen_run, kaart_beurt, werkgebied_annotatie
from agent.models import Verbruiksmeter


# --- answer_stream --------------------------------------------------------------------------------------------------


def test_zonder_graaf_en_model_de_standaard_met_de_meter(monkeypatch):
    import agent.adapters.anthropic_llm as llm_mod
    import agent.adapters.graphdb_graph as graaf_mod

    graaf = object()
    monkeypatch.setattr(graaf_mod, "make_graph", lambda settings: graaf)
    monkeypatch.setattr(llm_mod, "AnthropicLLM", lambda settings: SimpleNamespace(meter=None))
    meter = Verbruiksmeter()

    assert agent_mod._graaf_of_standaard(None, settings=object()) is graaf
    assert agent_mod._llm_of_standaard(None, object(), meter).meter is meter
    assert agent_mod._llm_of_standaard(None, object(), None).meter is None
    eigen = SimpleNamespace(meter=None)
    assert agent_mod._llm_of_standaard(eigen, object(), meter) is eigen and eigen.meter is None


class _DodeGraaf:
    def initialize(self):
        raise RuntimeError("graaf weg")


def test_een_leesvraag_gaat_door_zonder_brongraaf_een_andere_vraag_niet():
    asyncio.run(agent_mod._initialiseer(_DodeGraaf(), "welke annotaties zijn er?", "annotaties_lezen"))
    with pytest.raises(RuntimeError, match="graaf weg"):
        asyncio.run(agent_mod._initialiseer(_DodeGraaf(), "wat is de termijn?", "auto"))


# --- de kaartactie (kaart_beurt) ------------------------------------------------------------------------------------


def _ctx(api, *, gestopt=False, meldingen=None):
    return SimpleNamespace(api=api, run=None, settings=SimpleNamespace(), user_id="u1",
                           melding=(meldingen if meldingen is not None else []).append,
                           gestopt=lambda: gestopt)


def test_stoppen_tijdens_het_wachten_geeft_de_stand_van_dat_moment():
    class Api:
        async def haal_kaartrun_stand(self, *args):  # pragma: no cover - mag niet geraakt worden
            raise AssertionError("na een stopverzoek peilt Lex niet meer")

    kr = {"id": "kr1", "status": "loopt"}
    assert asyncio.run(kaart_beurt._wacht_op_andere_run(_ctx(Api(), gestopt=True), "wg1", "b1", kr)) is kr


def test_een_fout_uit_de_kaart_run_is_een_fout_van_de_actie(monkeypatch):
    async def stroom(*args, **kwargs):
        yield {"type": "status", "message": "Lex · iets anders"}
        yield {"type": "error", "message": ""}

    class Api:
        async def start_kaart_run(self, *args, **kwargs):
            return {"id": "kr1", "nieuw": True, "status": "loopt"}

    monkeypatch.setattr(kaart_beurt, "kaart_stroom", stroom)
    meldingen: list[str] = []
    b = {"id": "b1", "naam": "termijn", "werkgebied_id": "wg1"}
    uit = asyncio.run(kaart_beurt.kaart_kern(_ctx(Api(), meldingen=meldingen), "brondefinitie", b))
    assert uit.status == "fout"
    assert uit.reden == "De actie op het begrip mislukte; probeer het opnieuw."
    assert "iets anders" in meldingen


# --- de kaart-run (begrip_kaart) ------------------------------------------------------------------------------------


def _poort(open_: bool):
    async def toegestaan() -> bool:
        return open_
    return toegestaan


@pytest.mark.parametrize("module", [begrip_kaart, bronnen_run])
def test_zonder_eigen_poort_telt_de_budgetpoort_van_de_api(monkeypatch, module):
    import agent.verbruik as verbruik

    gevraagd: list[tuple] = []

    def budget_poort(settings, user_id):
        gevraagd.append((settings, user_id))
        return _poort(False)

    monkeypatch.setattr(verbruik, "budget_poort", budget_poort)
    vastleggen = SimpleNamespace(legt_zelf_vast=True)
    assert asyncio.run(module._budget_op(vastleggen, "u1", None)) is True
    assert gevraagd == [(vastleggen, "u1")]
    # Een eigen poort gaat voor; zonder vastleggen is er geen poort, dus ook geen grens.
    assert asyncio.run(module._budget_op(vastleggen, "u1", _poort(True))) is False
    assert asyncio.run(module._budget_op(SimpleNamespace(legt_zelf_vast=False), "u1", None)) is False
    assert len(gevraagd) == 1


def test_de_eigen_graaf_van_de_kaart_run_gaat_weer_dicht(monkeypatch):
    gesloten: list[bool] = []
    graaf = SimpleNamespace(close=lambda: gesloten.append(True))
    monkeypatch.setattr(begrip_kaart, "_graaf", lambda settings: graaf)
    monkeypatch.setattr(begrip_kaart, "zoek_brondefinities", lambda g, invoer: ("gevonden", g))
    actie = next(a for a in begrip_kaart.NAAM if a not in begrip_kaart.MODEL_ACTIES)
    assert begrip_kaart._reken(actie, {}, None, object(), None, "", {}) == ("gevonden", graaf)
    assert gesloten == [True]


def test_een_uitkomst_zonder_voorstel_noemt_haar_melding():
    leeg = SimpleNamespace(voorstellen=[], melding="", onderzoek={})
    regel, opgeslagen, done = begrip_kaart._slot(leeg, "kr1")
    assert regel == {"type": "status", "message": "Lex · Geen voorstel"}
    assert opgeslagen == {"type": "opgeslagen", "kaart_run": "kr1", "voorstellen": 0, "melding": ""}
    assert done == {"type": "done"}


# --- de werkgebied-annotatie ----------------------------------------------------------------------------------------


def test_de_ouder_van_de_reeks():
    assert werkgebied_annotatie._ouder({}, "wg1", "", "Inv") == {
        "bron_iri": "urn:wa:werkgebied:wg1", "label": "werkgebied Inv"}
    met = {"bereik": "deelvragen", "deelvragen": [{"id": "d1", "vraag": "Wanneer?"}]}
    assert werkgebied_annotatie._ouder(met, "wg1", "d1", "Inv") == {
        "bron_iri": "urn:wa:werkgebied:wg1:deelvraag:d1", "label": "deelvraag Wanneer?"}
    assert werkgebied_annotatie._ouder(met, "wg1", "", "Inv") == {
        "bron_iri": "urn:wa:werkgebied:wg1:deelvragen", "label": "deelvragen van Inv"}


def test_de_budgetpoort_van_de_api_onder_het_aandeel(monkeypatch):
    poort = _poort(True)
    monkeypatch.setattr(werkgebied_annotatie, "budget_poort", lambda settings, user_id: poort)
    vastleggen = SimpleNamespace(legt_zelf_vast=True)
    zonder = SimpleNamespace(budget_aandeel=None)
    assert werkgebied_annotatie._budget(zonder, {}, [0], None, settings=vastleggen, user_id="u1") is poort

    aandeel = werkgebied_annotatie._budget(SimpleNamespace(budget_aandeel=100), {"schatting": {"per_bepaling": 60}},
                                           [0], None, settings=vastleggen, user_id="u1")
    assert aandeel is not poort
    assert asyncio.run(aandeel()) is True      # 0 + 60 past in 100
