"""Rang en geldigheid op de antwoordblokken (ADR-020, F2): door de code gevuld, nooit door het model."""
from __future__ import annotations

import json

import pytest

from agent import regelingstand as rs
from agent.sjablonen import SJABLONEN
from agent.sjablonen.extern import heel_stuk, rang_velden
from bronmodel.antwoord import Antwoord, Bepaling, Contenttoets, Extern, ToetsBron, Toetsbevinding, Vindplaats, Wettekst
from tests.fakes import FakeGraph

_TSV = (
    "?r\t?soort\t?geldigVanaf\t?geldigTot\n"
    "<urn:bwb:BWBR0004770>\t\"wet\"\t\"2026-01-01\"^^<http://www.w3.org/2001/XMLSchema#date>\t\n"
    "<urn:bwb:BWBR0024096>\t\"beleidsregel\"\t\"2025-07-01\"\t\"2026-06-30\"\n"
)

_IW = Vindplaats(iri="urn:bwb:BWBR0004770:artikel:9:lid:1", label="Artikel 9, lid 1")
_LEIDRAAD = Vindplaats(iri="urn:bwb:BWBR0024096:id:25.1", label="Artikel 25.1")
_ONBEKEND = Vindplaats(iri="urn:bwb:BWBR0099999:artikel:1", label="Artikel 1")


@pytest.fixture(autouse=True)
def _lege_cache():
    rs.reset_cache()
    yield
    rs.reset_cache()


def _antwoord() -> dict:
    return Antwoord(sjabloon="bepaling", blokken=[Wettekst(items=[
        Bepaling(tekst="a", vindplaats=_IW), Bepaling(tekst="b", vindplaats=_LEIDRAAD),
        Bepaling(tekst="c", vindplaats=_ONBEKEND)])]).model_dump()


def test_geen_veld_in_een_sjabloonschema():
    """Het model geeft rang en geldigheid nooit mee: geen sjabloonschema biedt ze aan."""
    for s in SJABLONEN.values():
        tekst = json.dumps(s.schema)
        assert '"rang"' not in tekst and '"geldigheid"' not in tekst, s.schema["name"]


def test_een_ouder_bericht_zonder_rang_blijft_geldig():
    b = Bepaling.model_validate({"tekst": "x", "vindplaats": _IW.model_dump()})
    assert (b.rang, b.geldigheid) == (None, None)
    assert ToetsBron.model_validate({"tekst": "x", "vindplaats": _IW.model_dump()}).rang is None


def test_bepalingen_krijgen_rang_en_geldigheid_uit_de_graaf():
    graph = FakeGraph(result=_TSV)
    uit = rs.met_rang(_antwoord(), graph)
    iw, leidraad, onbekend = uit["blokken"][0]["items"]
    assert iw["rang"] == 1 and iw["geldigheid"]["aard"] == "geldt" and iw["geldigheid"]["van"] == "2026-01-01"
    assert leidraad["rang"] == 2 and (leidraad["geldigheid"]["van"], leidraad["geldigheid"]["tot"]) == ("2025-07-01", "2026-06-30")
    assert (onbekend["rang"], onbekend["geldigheid"]) == (None, None)
    assert len(graph.queries) == 1 and "BWBR0099999" in graph.queries[0]
    Antwoord.model_validate(uit)
    # Uit de cache: geen tweede query.
    rs.met_rang(_antwoord(), graph)
    assert len(graph.queries) == 1


def test_contenttoets_krijgt_alleen_rang():
    blok = Contenttoets(content="x", bevindingen=[Toetsbevinding(nr=1, citaat="x", begin=0, eind=1, oordeel="juist",
                                                                  bronnen=[ToetsBron(tekst="t", vindplaats=_LEIDRAAD)])])
    uit = rs.met_rang(Antwoord(sjabloon="contenttoets", blokken=[blok]).model_dump(), FakeGraph(result=_TSV))
    bron = uit["blokken"][0]["bevindingen"][0]["bronnen"][0]
    assert bron["rang"] == 2 and "geldigheid" not in bron


def test_zonder_bepaling_of_graaf_geen_query_en_een_fout_laat_de_velden_leeg():
    graph = FakeGraph(result=_TSV)
    leeg = Antwoord(sjabloon="extern", blokken=[Extern(brontype="kamerstuk", id="kst-1-2", label="x", kop="k",
                                                       passages=[])]).model_dump()
    assert rs.met_rang(leeg, graph) is leeg and not graph.queries
    assert rs.met_rang(_antwoord(), None) == _antwoord()
    assert rs.met_rang({}, graph) == {}

    def stuk(_q: str) -> str:
        raise RuntimeError("graaf weg")

    uit = rs.met_rang(_antwoord(), FakeGraph(results=stuk))
    assert all(x["rang"] is None for x in uit["blokken"][0]["items"])


def test_de_cache_verloopt(monkeypatch):
    graph = FakeGraph(result=_TSV)
    rs.stand(graph, ["BWBR0004770"])
    monkeypatch.setattr(rs, "VERS_S", -1)
    rs.stand(graph, ["BWBR0004770"])
    assert len(graph.queries) == 2


@pytest.mark.parametrize(("brontype", "stuk", "rang", "aard"), [
    ("kamerstuk", {"datum": "2023-01-02"}, 3, "niet_van_toepassing"),
    ("uitspraak", {"datum": "2024-05-06"}, 3, "niet_van_toepassing"),
    ("bekendmaking", {"datum": "2009-12-01"}, 3, "niet_van_toepassing"),
    ("standpunt", {"vastgesteld": "2025-01-01", "datum": "2025-01-01"}, 4, "geldt"),
    ("wettekst_live", {"soort": "beleidsregel", "tekst_vanaf": "2024-01-01"}, 2, "geldt"),
    ("wettekst_live", {"soort": "wet", "tekst_vanaf": "2024-01-01", "tekst_tot": "2024-12-31"}, 1, "geldt"),
])
def test_extern_rang_uit_brontype_en_rij(brontype, stuk, rang, aard):
    v = rang_velden(brontype, stuk)
    assert v["rang"] == rang and v["geldigheid"].aard == aard
    Extern(brontype=brontype, id="x", label="x", kop="k", passages=[], **v)


def test_extern_het_stuk_gaat_voor_de_zoekrij():
    """Bij een uitspraak zegt de tekststand iets over het artikel, niet over de uitspraak (R5)."""
    v = rang_velden("uitspraak", {"datum": "2024-05-06"}, {"tekst_vanaf": "2020-01-01", "tekst_tot": "2023-12-31"})
    assert (v["geldigheid"].aard, v["geldigheid"].stand, v["geldigheid"].van) == ("niet_van_toepassing", "2024-05-06", "")
    live = rang_velden("wettekst_live", {"tekst_vanaf": "2025-01-01"}, {"tekst_vanaf": "2020-01-01"})
    assert live["geldigheid"].van == "2025-01-01"


def test_heel_stuk_draagt_rang_en_geldigheid():
    ident = "bwbt:BWBR0015703:2026-07-01_0:artikel:31"
    lezing = {"status": "ok", "volledig": True, "aantal": 1,
              "stuk": {"id": ident, "label": "Artikel 31", "soort": "wet", "tekst_vanaf": "2026-07-01"},
              "resultaten": [{"nr": 1, "tekst": "De tekst."}]}
    blok = heel_stuk([("get_wettekst", json.dumps(lezing))], ident)
    assert blok is not None and blok.rang == 1
    assert blok.geldigheid is not None and (blok.geldigheid.aard, blok.geldigheid.van) == ("geldt", "2026-07-01")
