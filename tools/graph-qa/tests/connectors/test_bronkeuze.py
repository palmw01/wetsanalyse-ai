"""Alleen de connectors die de vraag of het gesprek noemt (`agent/bronkeuze.py`, ronde 6, 12 nov 2026).

Elke aangezette connector kostte per modelronde ~2k tokens aan toolschema's, ook als de vraag over één bron ging
(Staatsblad ronde 5: +7k per leesbeurt met alle vier aan). Nu krijgt alleen een genoemde bron haar tools; zonder genoemde
bron blijft alles aan, en een vervolgvraag houdt de keuze van het gesprek. De bronstand zegt het eerlijk (reden `vraag`).
"""
from __future__ import annotations

import asyncio
import re
import json
from pathlib import Path

import pytest

from bronmodel.connectors import CONNECTORS, herkende

from agent import bronkeuze
from agent.agent import answer_stream
from agent.bronstand import bepaal, prompt_blok
from fakes import FakeGraph, FakeLLM, make_settings, response, text_block

ALLE_NAMEN = ("kamerstukken", "rechtspraak", "bekendmakingen", "wetgeving_live", "kennisgroepen")
ALLE = dict(connector_kamerstukken=True, connector_rechtspraak=True, connector_bekendmakingen=True,
            connector_wetgeving_live=True, connector_kennisgroepen=True)
MVT = "Wat zegt de memorie van toelichting over de bestuurdersaansprakelijkheid?"
ZONDER = "Hoe werkt de bestuurdersaansprakelijkheid?"


def _stand():
    return bepaal(make_settings(**ALLE), None)


def _run(vraag, gid=None, settings=None, *rondes):
    llm = FakeLLM([*(rondes or [response([text_block("Klaar.")], "end_turn")])])

    async def alles():
        return [e async for e in answer_stream(vraag, gid, settings=settings or make_settings(enable_planning=True, **ALLE),
                                               llm=llm, graph=FakeGraph(result=""))]

    return asyncio.run(alles()), llm


def _toolnamen(llm) -> set[str]:
    return {t["name"] for t in llm.calls[0]["tools"]}


def _connectortools(*namen: str) -> set[str]:
    return {t for n in namen for t in CONNECTORS[n].tools}


def test_de_testvragen_noemen_wat_ze_moeten_noemen():
    assert herkende(MVT) == ("kamerstukken",)
    assert herkende(ZONDER) == ()


def test_een_genoemde_bron_houdt_alleen_zijn_eigen_tools():
    stand, keuze = bronkeuze.kies(_stand(), {"kamerstukken"}, None)
    assert keuze == ["kamerstukken"]
    assert bronkeuze.actief(stand) == ["kamerstukken"]
    assert {n: s["reden"] for n, s in stand.items() if not s["aan"]} == {
        "rechtspraak": "niet_nodig", "bekendmakingen": "niet_nodig", "kennisgroepen": "niet_nodig",
        "wetgeving_live": "niet_nodig"}


def test_zonder_genoemde_bron_blijft_alles_aan():
    stand = _stand()
    nieuw, keuze = bronkeuze.kies(stand, set(), None)
    assert nieuw is stand and keuze is None


def test_een_vervolgvraag_houdt_de_keuze_van_het_gesprek():
    nieuw, keuze = bronkeuze.kies(_stand(), set(), ["rechtspraak"])
    assert keuze == ["rechtspraak"] and bronkeuze.actief(nieuw) == ["rechtspraak"]


def test_een_nieuwe_genoemde_bron_vervangt_de_keuze():
    _, keuze = bronkeuze.kies(_stand(), {"bekendmakingen"}, ["rechtspraak"])
    assert keuze == ["bekendmakingen"]


def test_een_bron_die_uit_staat_gaat_niet_aan():
    stand = bepaal(make_settings(**ALLE), ["rechtspraak"])
    nieuw, keuze = bronkeuze.kies(stand, {"kamerstukken"}, None)
    assert nieuw is stand and keuze is None
    assert bronkeuze.actief(nieuw) == ["rechtspraak"]


def test_het_promptblok_zegt_waarom_een_bron_deze_beurt_niet_meedoet():
    stand, _ = bronkeuze.kies(_stand(), {"kamerstukken"}, None)
    blok = prompt_blok(stand, MVT)
    assert "- Kamerstukken: aan." in blok
    assert "- Rechtspraak: staat aan, maar is niet nodig voor deze vraag" in blok
    assert "Rechtspraak: uit" not in blok, "niet nodig is iets anders dan uit (Staatsblad ronde 6, B18)"


def test_de_beurt_biedt_alleen_de_genoemde_connector_aan():
    events, llm = _run(MVT)
    tools = _toolnamen(llm)
    assert _connectortools("kamerstukken") <= tools
    assert not tools & _connectortools("rechtspraak", "bekendmakingen", "wetgeving_live")
    standen = [e for e in events if e["type"] == "bronstand"]
    assert standen[-1]["bronnen"] == list(bronkeuze.kies(_stand(), {"kamerstukken"}, None)[0].values())


def test_zonder_genoemde_bron_krijgt_de_beurt_alle_connectors():
    events, llm = _run(ZONDER)
    assert _connectortools("kamerstukken", "rechtspraak", "bekendmakingen", "wetgeving_live") <= _toolnamen(llm)
    assert len([e for e in events if e["type"] == "bronstand"]) == 1, "geen tweede stand als er niets verandert"


def test_een_vervolgvraag_in_het_gesprek_houdt_de_bron(tmp_path):
    settings = make_settings(enable_planning=True, checkpoint_db_path=str(tmp_path / "cp.db"), **ALLE)
    _run(MVT, "g-bron", settings)
    _, llm = _run("En wat staat er over de meldingsplicht?", "g-bron", settings,
                  response([text_block("Klaar.")], "end_turn"))
    tools = _toolnamen(llm)
    assert _connectortools("kamerstukken") <= tools
    assert not tools & _connectortools("rechtspraak", "bekendmakingen", "wetgeving_live")


def test_een_orgaan_noemt_zijn_bron():
    """Uit de beschrijving (`organen`), niet uit een lijst per vraag: Kamerstukken K03."""
    assert bronkeuze.genoemd(["de laatste vijf moties van de Eerste Kamer"]) == {"kamerstukken"}
    assert bronkeuze.genoemd(["Hoeveel uitspraken deed de Hoge Raad?"]) == {"rechtspraak"}


def test_een_wet_buiten_de_graaf_of_een_filter_beperkt_alleen_niet():
    """B23: een wijzigingswet die de graaf niet kent, kan over het Staatsblad gaan; een filterwaarde zegt wat er gezocht
    wordt, niet waar. Ze komen alleen bij een keuze, en beperken nooit zelf."""
    stand, keuze = bronkeuze.kies(_stand(), set(), None, erbij={"wetgeving_live", "rechtspraak"})
    assert keuze is None and len(bronkeuze.actief(stand)) == len(ALLE)
    stand, _ = bronkeuze.kies(_stand(), {"kamerstukken"}, None, erbij={"wetgeving_live"})
    assert bronkeuze.actief(stand) == ["kamerstukken", "wetgeving_live"]


B18 = "Welke publicaties horen bij Kamerdossier 36602?"
K16 = "Wat bedoelde de wetgever met artikel 36 van de Invorderingswet 1990?"


def test_een_filterwaarde_neemt_elke_connector_met_dat_filter_mee():
    """B18: het dossiernummer is een filter van Kamerstukken én van het Staatsblad (`w.behandeldDossier`). Uit de
    beschrijving, niet per connector: elke connector waarvan een veld het filter `dossier` draagt."""
    met_dossier = {n for n, c in CONNECTORS.items() if any("dossier" in v.filters for v in c.metadata)}
    assert bronkeuze.filters_in([B18]) == met_dossier == {"kamerstukken", "bekendmakingen"}
    stand, _ = bronkeuze.kies(_stand(), bronkeuze.genoemd([B18]), None, bronkeuze.filters_in([B18]))
    assert set(bronkeuze.actief(stand)) == {"kamerstukken", "bekendmakingen"}
    assert bronkeuze.filters_in(["uitspraken in het belastingrecht"]) == {"rechtspraak"}


def test_een_artikel_of_datum_is_geen_filter_van_een_bron():
    """Daar gaat elke vraag aan Lex over; anders zou elke vraag over een artikel Rechtspraak en het Staatsblad erbij nemen."""
    assert bronkeuze.filters_in(["Wat zegt de MvT over artikel 29 van de Invorderingswet 1990 sinds 2024?"]) == set()


def test_een_aanwijzing_noemt_geen_bron():
    """K16: "wat bedoelde de wetgever" wijst naar Kamerstukken, maar een uitspraak is net zo goed de weg (een memorie van
    vóór 1994 staat niet bij KOOP). Het mechanisme: een `aanwijzing` in de beschrijving telt bij `herkent`, niet bij `noemt`."""
    assert herkende(K16) == ("kamerstukken",)
    assert bronkeuze.genoemd([K16]) == set()
    assert all(not c.noemt(K16) or not any(re.search(p, K16, re.IGNORECASE) for p in c.aanwijzingen)
               for c in CONNECTORS.values())
    stand, keuze = bronkeuze.kies(_stand(), bronkeuze.genoemd([K16]), None, bronkeuze.filters_in([K16]))
    assert keuze is None and len(bronkeuze.actief(stand)) == len(ALLE)


def test_de_vraag_van_k16_krijgt_alle_connectors():
    events, llm = _run(K16)
    assert _connectortools("kamerstukken", "rechtspraak", "bekendmakingen", "wetgeving_live") <= _toolnamen(llm)
    assert len([e for e in events if e["type"] == "bronstand"]) == 1


def test_het_denkproces_zegt_wat_niet_nodig_is():
    events, _ = _run(MVT)
    regels = [e["message"] for e in events if e["type"] == "status"]
    assert any("zoekt voor deze vraag in de wetgeving en Kamerstukken" in r and "niet nodig" in r for r in regels), regels
    assert not any("uit" in r.split(";")[-1].split() for r in regels if "niet nodig" in r)


@pytest.mark.parametrize("bestand,eigen", [
    ("kamerstukken_vragenset_30", "kamerstukken"), ("rechtspraak_vragenset_30", "rechtspraak"),
    ("bekendmakingen_vragenset", "bekendmakingen"), ("wetgeving_live_vragenset", "wetgeving_live")])
def test_geen_vraag_uit_de_vragensets_verliest_haar_eigen_bron(bestand, eigen):
    vragen = json.loads((Path(__file__).parents[1] / "data" / f"{bestand}.json").read_text(encoding="utf-8"))["vragen"]
    for q in vragen:
        vraag = q.get("vraag") or q.get("tekst") or ""
        for buiten in (False, True):
            erbij = bronkeuze.filters_in([vraag]) | ({"wetgeving_live"} if buiten else set())
            stand, _ = bronkeuze.kies(_stand(), bronkeuze.genoemd([vraag]), None, erbij)
            assert eigen in bronkeuze.actief(stand), (q.get("id"), vraag)


def test_een_route_in_code_houdt_haar_connector():
    """Meting ronde 6, B18: de vraag noemt het Staatsblad, de lijstroute koos Kamerstukken. Die connector hoort erbij."""
    upd = {"bron_lijst": {"connector": "kamerstukken", "tool": "zoek_kamerstukken", "args": {"dossier": "36602"}}}
    assert bronkeuze.van_route(upd) == {"kamerstukken"}
    assert bronkeuze.van_route({"bron_lezen": [{"name": "get_bekendmaking", "input": {"id": "stb-2010-176"}}]}) == {"bekendmakingen"}
    stand, _ = bronkeuze.kies(_stand(), {"bekendmakingen"} | bronkeuze.van_route(upd), None)
    assert set(bronkeuze.actief(stand)) == {"bekendmakingen", "kamerstukken"}


def test_de_lijstroute_krijgt_haar_eigen_bron_ook_als_de_vraag_een_andere_noemt(monkeypatch):
    from agent.nodes import supervisie

    monkeypatch.setattr(supervisie, "get_stream_writer", lambda: (lambda _e: None))
    state = {"question": "Welke publicaties horen bij Kamerdossier 36602?", "bronstand": _stand()}
    upd = {"bron_lijst": {"connector": "kamerstukken", "tool": "zoek_kamerstukken", "args": {"dossier": "36602"}}}

    class _B:
        graph = FakeGraph(result="")

    uit = supervisie._bronkeuze(_B(), state, upd)
    assert set(uit["bronnen"]) == {"bekendmakingen", "kamerstukken"}



def test_standpunten_noemen_de_kennisgroepen():
    """Meting kennisgroepen 14 nov 2026, vraag 3 en 14: een route in code (wettekst buiten de graaf, een genoemde
    uitspraak) beperkte de beurt, en "standpunten" alleen telde niet. Nu wel; "beleid" alleen niet."""
    assert "kennisgroepen" in bronkeuze.genoemd(["Zijn er standpunten over artikel 3.111 Wet IB 2001?"])
    assert bronkeuze.genoemd(["Welke standpunten noemen ECLI:NL:HR:2013:64, en wat zegt die uitspraak?"]) >= {
        "kennisgroepen", "rechtspraak"}
    assert "kennisgroepen" in bronkeuze.genoemd(["Heeft de Belastingdienst een standpunt over de reisbureauregeling?"])
    assert "kennisgroepen" not in bronkeuze.genoemd(["Wat is het beleid bij uitstel van betaling?"])


D01 = ("Klopt het uitstelbeleid in mijn notitie met artikel 25 van de Invorderingswet 1990? Zeg wat uit de wet komt en "
       "wat uit de notitie.")


def _graaf_kent(monkeypatch, *namen: str) -> None:
    from agent import buiten_graaf

    monkeypatch.setattr(buiten_graaf, "_graafnamen", lambda _g: {n.casefold() for n in namen})


def _bronkeuze_van(monkeypatch, vraag: str, vorige=None) -> dict:
    from agent.nodes import supervisie

    monkeypatch.setattr(supervisie, "get_stream_writer", lambda: (lambda _e: None))

    class _B:
        graph = FakeGraph(result="")

    return supervisie._bronkeuze(_B(), {"question": vraag, "bronstand": _stand(), "bronkeuze": vorige}, {})


def test_een_regeling_in_de_graaf_heeft_de_bron_buiten_de_graaf_niet_nodig(monkeypatch):
    """Eval D01 (acceptatie 3 dec 2026): de vraag noemt geen bron, dus alles bleef aan, en het model zocht de
    Invorderingswet 1990 eerst met `zoek_regelingen` op overheid.nl. Die staat in de graaf; de huidige tekst komt daar
    altijd vandaan (W08). De andere bronnen blijven: de vraag noemt er geen."""
    _graaf_kent(monkeypatch, "Invorderingswet 1990")
    uit = _bronkeuze_van(monkeypatch, D01)
    assert "wetgeving_live" not in uit["bronnen"]
    assert set(uit["bronnen"]) == set(ALLE_NAMEN) - {"wetgeving_live"}
    assert uit["bronstand"]["wetgeving_live"]["reden"] == bronkeuze.NIET_NODIG
    assert uit["bronkeuze"] is None, "geen keuze voor de vervolgvraag: die mag de bron weer gebruiken"


@pytest.mark.parametrize("vraag", [
    "Wat zei artikel 9 van de Invorderingswet 1990 op 1 januari 2020?",       # W07: een andere peildatum
    "Wat is de eerdere tekst van artikel 25 van de Invorderingswet 1990?",    # een eerdere versie
    "Wat stond er in 2019 in artikel 25 van de Invorderingswet 1990?",
    "Lees artikel 25 van de Invorderingswet 1990 in het basiswettenbestand",  # de jurist noemt de bron zelf
    "Verschilt artikel 33 van de Invorderingswet 1990 van artikel 31 van de Participatiewet?",  # één regeling erbuiten
    "Welke wet gaat over de langdurige zorg?",                                # geen regeling bij naam
])
def test_de_bron_buiten_de_graaf_blijft_als_de_vraag_haar_nodig_kan_hebben(monkeypatch, vraag):
    _graaf_kent(monkeypatch, "Invorderingswet 1990")
    uit = _bronkeuze_van(monkeypatch, vraag)
    assert "wetgeving_live" in uit.get("bronnen", bronkeuze.actief(_stand())), vraag


def test_de_keuze_van_het_gesprek_houdt_de_bron_buiten_de_graaf(monkeypatch):
    """Een vervolgvraag in een gesprek dat over de eerdere tekst ging, houdt de bron."""
    _graaf_kent(monkeypatch, "Invorderingswet 1990")
    uit = _bronkeuze_van(monkeypatch, "En artikel 26 van de Invorderingswet 1990?", vorige=["wetgeving_live"])
    assert uit["bronnen"] == ["wetgeving_live"]


def test_zonder_namenlijst_blijft_de_bron_buiten_de_graaf(monkeypatch):
    """Een storing bij de namen van de graaf: dan kent de graaf niets, en blijft de bron aan (geen gok)."""
    _graaf_kent(monkeypatch)
    assert "wetgeving_live" in _bronkeuze_van(monkeypatch, D01).get("bronnen", bronkeuze.actief(_stand()))


def test_zonder_valt_alleen_wat_niet_genoemd_is():
    stand, keuze = bronkeuze.kies(_stand(), set(), None, zonder={"wetgeving_live"})
    assert "wetgeving_live" not in bronkeuze.actief(stand) and keuze is None
    stand, keuze = bronkeuze.kies(_stand(), {"wetgeving_live"}, None, zonder={"wetgeving_live"})
    assert bronkeuze.actief(stand) == ["wetgeving_live"] == keuze
    stand, keuze = bronkeuze.kies(_stand(), {"kamerstukken"}, None, zonder={"wetgeving_live"})
    assert bronkeuze.actief(stand) == ["kamerstukken"] == keuze


def test_geen_vraag_uit_de_vragenset_wetgeving_live_verliest_de_bron_als_de_graaf_de_invorderingswet_kent(monkeypatch):
    """De vragenset van de connector: alleen W08 (de huidige tekst van een regeling in de graaf) laat de bron vallen; daar
    zegt de set zelf "de connector wordt niet gebruikt"."""
    _graaf_kent(monkeypatch, "Invorderingswet 1990", "Invorderingswet")
    vragen = json.loads((Path(__file__).parents[1] / "data" / "wetgeving_live_vragenset.json").read_text(encoding="utf-8"))
    vallen = {q["id"] for q in vragen["vragen"]
              if "wetgeving_live" not in _bronkeuze_van(monkeypatch, q["vraag"]).get("bronnen", ["wetgeving_live"])}
    assert vallen == {"W08"}


BK17 = ("Hoe luidde de regeling van de bestuurdersaansprakelijkheid op 1 juni 2009, welke uitspraken van de Hoge Raad "
        "gaan over die tekst, en waarom is hij later gewijzigd?")


def test_een_peildatum_en_een_wijziging_komen_erbij_naast_een_genoemde_bron(monkeypatch):
    """Hermeting spoor X, BK-17: "uitspraken van de Hoge Raad" beperkte de beurt tot de rechtspraak. De peildatum ("op 1
    juni 2009") en de vraag naar de wijziging tellen nu als *erbij*: de bron buiten de graaf voor de tekst van toen, de
    Kamerstukken voor de wetsgeschiedenis. Ze beperken niet: de rest blijft buiten de beurt."""
    uit = _bronkeuze_van(monkeypatch, BK17)
    assert set(uit["bronnen"]) == {"rechtspraak", "wetgeving_live", "kamerstukken"}
    assert uit["bronstand"]["bekendmakingen"]["reden"] == bronkeuze.NIET_NODIG
    # Zonder datum en zonder de vraag naar de wijziging blijft het bij de genoemde bron.
    _graaf_kent(monkeypatch, "Invorderingswet 1990")
    alleen = _bronkeuze_van(monkeypatch, "Welke uitspraken van de Hoge Raad gaan over artikel 36 van de Invorderingswet 1990?")
    assert set(alleen["bronnen"]) == {"rechtspraak"}


def test_een_aanwijzing_beperkt_niet():
    """K16: een aanwijzing ("wat bedoelde de wetgever", "waarom gewijzigd") wijst een bron aan, maar noemt haar niet."""
    assert bronkeuze.aangewezen(["Wat bedoelde de wetgever met artikel 9?"]) == {"kamerstukken"}
    assert bronkeuze.aangewezen(["Waarom is artikel 36 Iw in 2010 gewijzigd?"]) == {"kamerstukken"}
    assert bronkeuze.genoemd(["Waarom is artikel 36 Iw in 2010 gewijzigd?"]) == set()
    assert bronkeuze.aangewezen(["Wat zegt de memorie van toelichting?"]) == set()  # genoemd, niet aangewezen
    assert bronkeuze.vraagt_andere_tekst(["Wat gold op 1 juni 2009?"]) and not bronkeuze.vraagt_andere_tekst(["Wat zegt artikel 9?"])


def test_met_de_bron_aan_draagt_het_label_de_aanroep_voor_de_tekst_van_toen(monkeypatch):
    """Zonder model, van de bronkeuze van de beurt tot het label van X4c: in BK-17 staat de bron buiten de graaf aan, dus
    draagt het peildatumlabel op `get_artikel` de aanroep `get_wettekst` met de peildatum (`lees_toen`)."""
    import json

    from agent import peildatum as pd

    uit = _bronkeuze_van(monkeypatch, BK17)
    monkeypatch.setattr(pd, "stand", lambda _g, bwbs: {b: {"soort": "wet", "geldigVanaf": "2026-10-01", "geldigTot": ""}
                                                         for b in bwbs})
    state = {"question": BK17, "bronnen": uit["bronnen"]}
    raw = json.dumps({"status": "ok", "volledig": True, "aantal": 1,
                      "resultaten": [{"iri": "urn:bwb:BWBR0004770:artikel:36:lid:1", "tekst": "Hoofdelijk aansprakelijk …"}]})
    label = json.loads(pd.label("get_artikel", raw, state, object(), make_settings(**ALLE)))["peildatum"]
    assert label["lees_toen"] == [{"tool": "get_wettekst", "args": {"bwb_id": "BWBR0004770", "artikel": "36",
                                                                    "peildatum": "2009-06-01"}}]
    # En met de beurt van vóór deze wijziging (alleen rechtspraak) geen aanroep: dat was de hermeting.
    zonder = json.loads(pd.label("get_artikel", raw, {**state, "bronnen": ["rechtspraak"]}, object(),
                                 make_settings(**ALLE)))["peildatum"]
    assert "lees_toen" not in zonder
