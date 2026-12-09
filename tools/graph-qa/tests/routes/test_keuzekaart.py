"""De keuzekaart voor open punten (plan methode-gaten fase 4a, R3-rest): herkennen, bouwen, en de route zonder model.

Lex legt de open punten voor en kiest niets; de werkplek toont per punt de rij van de regelkaart en schrijft het besluit
met het userid van de jurist. Hier: welke vraag de kaart oproept, welke punten erop staan, en dat de beurt geen model en
geen schrijfroute raakt.
"""
from __future__ import annotations

import asyncio
import json

import pytest

from agent import keuzekaart as km
from agent.models import KEUZE_ACTIES, ChatRequest
from fakes import FakeGraph, FakeLLM, make_settings

WG = {
    "id": "wg1", "naam": "Termijnen",
    "regels": {"regels": [{"id": "r1", "naam": "R4 Vervaldag van de termijn", "uitvoer": "vervaldag", "status": "concept"},
                          {"id": "r2", "naam": "R40 Termijnbedrag", "uitvoer": "termijnbedrag", "status": "concept"}]},
    "open_punten": {"punten": [
        {"id": "op1", "soort": "interpretatiekeuze", "soort_naam": "interpretatiekeuze", "status": "open",
         "vraag": "Telt de dag van verzending mee?", "hangt_aan": [{"soort": "regel", "id": "r1"}]},
        {"id": "op2", "soort": "onderzoekspunt", "soort_naam": "onderzoekspunt", "status": "open",
         "vraag": "Wat zegt de Leidraad?", "hangt_aan": [{"soort": "geval", "id": "r2", "geval": "1"}]},
        {"id": "op3", "soort": "interpretatiekeuze", "soort_naam": "interpretatiekeuze", "status": "gekozen",
         "vraag": "Al besloten", "hangt_aan": [{"soort": "regel", "id": "r1"}]},
    ]},
}


@pytest.mark.parametrize("vraag", [
    "Welke keuzes staan open bij regel R4?",
    "welke interpretatiekeuzes staan er nog open?",
    "Welke open punten zijn er nog?",
    "Kies een lezing",
    "Ik wil een lezing kiezen bij regel R4",
    "Wat zijn de openstaande keuzes?",
])
def test_de_vaste_vormen_worden_herkend(vraag):
    assert km.is_keuzevraag(vraag)


@pytest.mark.parametrize("vraag", [
    "Welke lezingen laat artikel 9 lid 2 Invorderingswet open?",   # wettekst: geen open punt
    "Leg een open punt vast bij regel R4",                          # maken, niet kiezen
    "Voeg een open punt toe over de vervaldag",
    "Welke afleidingsregels zijn er?",
    "Wat is de vervaldag van een termijn?",
])
def test_andere_vragen_niet(vraag):
    assert not km.is_keuzevraag(vraag)


def test_de_genoemde_regel():
    assert km.genoemde_regel("Welke keuzes staan open bij regel R4?") == "R4"
    assert km.genoemde_regel("bij afleidingsregel 'Vervaldag van de termijn'") == "Vervaldag van de termijn"
    assert km.genoemde_regel("Welke open punten zijn er?") == ""
    regels = WG["regels"]["regels"]
    assert km.kies_regel(regels, "R4")["id"] == "r1"        # R4 past op "R4 Vervaldag", niet op "R40"
    assert km.kies_regel(regels, "termijnbedrag")["id"] == "r2"
    assert km.kies_regel(regels, "r2")["id"] == "r2"
    assert km.kies_regel(regels, "R9") is None


def test_de_kaart_van_een_regel_draagt_alleen_zijn_open_punten():
    kaart = km.bouw(WG, "Welke keuzes staan open bij regel R4?")
    assert kaart["regel"] == {"id": "r1", "naam": "R4 Vervaldag van de termijn"}
    assert [p["id"] for p in kaart["punten"]] == ["op1"] and kaart["open"] == 1
    # De kaart draagt geen lezing en geen keuze: die toont de werkplek live, en Lex kiest niets.
    assert set(kaart["punten"][0]) == {"id", "soort", "soort_naam", "vraag"}
    zin = km.samenvatting(kaart)
    assert "1 keuze open" in zin and "ik kies niet voor je" in zin


def test_het_onderwerp_van_vraag_lex_wijst_de_regel_aan():
    """*Kies een lezing* bij een regel (Vraag Lex per artefact): de regel komt uit het onderwerp, niet uit de tekst."""
    kaart = km.bouw(WG, "Kies een lezing", regel_id="r1")
    assert kaart["regel"] == {"id": "r1", "naam": "R4 Vervaldag van de termijn"} and [p["id"] for p in kaart["punten"]] == ["op1"]
    # Een onbekend id valt terug op wat de vraag noemt, en anders het hele werkgebied.
    assert [p["id"] for p in km.bouw(WG, "Kies een lezing", regel_id="weg")["punten"]] == ["op1", "op2"]


def test_zonder_regel_alle_open_punten_van_het_werkgebied():
    kaart = km.bouw(WG, "Kies een lezing")
    assert kaart["regel"] is None and [p["id"] for p in kaart["punten"]] == ["op1", "op2"]
    assert "*Termijnen*" in km.samenvatting(kaart)


def test_een_regel_die_er_niet_is_is_een_vaste_zin_zonder_punten():
    kaart = km.bouw(WG, "Welke keuzes staan open bij regel R9?")
    assert kaart["punten"] == [] and "R9" in kaart["melding"] and "R4 Vervaldag" in km.samenvatting(kaart)


def test_veel_punten_worden_begrensd_en_de_zin_zegt_het():
    veel = {**WG, "open_punten": {"punten": [{**WG["open_punten"]["punten"][0], "id": f"p{i}"} for i in range(20)]}}
    kaart = km.bouw(veel, "Welke open punten zijn er nog?")
    assert len(kaart["punten"]) == km.MAX_PUNTEN and kaart["open"] == 20
    assert "artefact *Open punten*" in km.samenvatting(kaart)


def test_de_actie_vraagt_een_werkgebied():
    assert KEUZE_ACTIES == (km.ACTIE,)
    assert ChatRequest(question="Kies een lezing", actie="kies_lezing", werkgebied_id="wg1").actie == "kies_lezing"
    with pytest.raises(ValueError):
        ChatRequest(question="Kies een lezing", actie="kies_lezing")


class NepApi:
    """Alleen lezen: een schrijfaanroep laat de test falen (K1: het besluit is van de jurist, nooit van het agent-token)."""

    def __init__(self, werkgebied=WG, kapot=False) -> None:
        self.werkgebied, self.kapot = werkgebied, kapot

    async def haal_werkgebied(self, werkgebied_id):
        assert werkgebied_id == "wg1"
        if self.kapot:
            raise RuntimeError("api weg")
        return self.werkgebied

    async def aclose(self):
        return None

    def __getattr__(self, naam):
        raise AssertionError(f"de keuzekaart roept {naam} aan")


def _beurt(vraag: str, *, actie=None, api=None, onderwerp=None):
    from agent.agent import answer_stream

    llm = FakeLLM([])

    async def run():
        return [e async for e in answer_stream(vraag, settings=make_settings(), llm=llm, graph=FakeGraph(results=""),
                                               actie=actie, user_id="u1", werkgebied_id="wg1", onderwerp=onderwerp,
                                               agent_api=lambda s, u: api or NepApi())]
    return asyncio.run(run()), llm


@pytest.mark.parametrize("vraag,actie", [("Welke keuzes staan open bij regel R4?", None), ("Kies een lezing", "kies_lezing")])
def test_de_route_legt_de_kaart_voor_zonder_model(vraag, actie):
    events, llm = _beurt(vraag, actie=actie)
    assert llm.calls == [], "geen model: de code legt de punten voor"
    [ev] = [e for e in events if e["type"] == "keuzekaart"]
    kaart = ev["keuzekaart"]
    assert kaart["werkgebied_id"] == "wg1" and kaart["punten"]
    tekst = "".join(e["content"] for e in events if e["type"] == "token")
    assert tekst == km.samenvatting(kaart)
    assert not [e for e in events if e["type"] == "error"]


def test_de_klik_bij_een_regel_legt_alleen_haar_punten_voor():
    class MetRegel(NepApi):
        async def haal_regel(self, wid, rid):
            return {"id": rid, "naam": "R4 Vervaldag van de termijn", "status": "concept"}

    events, llm = _beurt("Kies een lezing", actie="kies_lezing", api=MetRegel(),
                         onderwerp={"soort": "regel", "werkgebied_id": "wg1", "id": "r1", "label": "R4"})
    assert llm.calls == []
    [ev] = [e for e in events if e["type"] == "keuzekaart"]
    assert ev["keuzekaart"]["regel"]["id"] == "r1" and [p["id"] for p in ev["keuzekaart"]["punten"]] == ["op1"]


def test_zonder_open_punten_geen_kaart_wel_een_zin():
    leeg = {**WG, "open_punten": {"punten": []}}
    events, llm = _beurt("Welke open punten zijn er nog?", api=NepApi(leeg))
    assert llm.calls == [] and not [e for e in events if e["type"] == "keuzekaart"]
    assert "geen keuzes open" in "".join(e["content"] for e in events if e["type"] == "token")


def test_een_storing_is_een_vaste_zin():
    events, llm = _beurt("Kies een lezing", actie="kies_lezing", api=NepApi(kapot=True))
    assert llm.calls == [] and not [e for e in events if e["type"] == "keuzekaart"]
    assert "niet ophalen" in "".join(e["content"] for e in events if e["type"] == "token")


def test_het_toolresultaat_in_de_historie_noemt_geen_lezing():
    data = json.loads(km.voor_model(km.bouw(WG, "Kies een lezing")))
    assert data["open"] == 2 and "lezingen" not in json.dumps(data["punten"])
