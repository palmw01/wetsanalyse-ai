"""De prompt kent de bronnen van de beurt (ADR-013), uit de beschrijving en de bronstand.

Het stabiele deel van de prompt (binnen de cache) is generiek: BRONSOORTEN zegt hoe een bron naast de wet zich tot de
wet verhoudt, zonder één connector te noemen. Welke connectors aanstaan en waarom niet, staat in BRONNEN IN DEZE BEURT,
in het variabele deel. Zonder aangeboden connector en zonder genoemde bron is dat blok leeg: de prompt is dan gelijk
aan een straat zonder connectors.
"""
from __future__ import annotations

import asyncio

from bronmodel import connectors as bm

from agent import bronstand
from agent.agent import answer_stream
from agent.prompts import SYSTEM_PROMPT
from fakes import FakeGraph, FakeLLM, make_settings, response, text_block

AAN = make_settings(connector_kamerstukken=True, enable_planning=False)
UIT = make_settings(enable_planning=False)


def _system(settings, bronnen, vraag="Wat zegt artikel 9?"):
    llm = FakeLLM([response([text_block("Antwoord.")], "end_turn")])

    async def loop():
        async for _ in answer_stream(vraag, settings=settings, llm=llm, graph=FakeGraph(result=""), bronnen=bronnen,
                                     bronnen_herkomst="gesprek"):
            pass

    asyncio.run(loop())
    # De nep plakt [stabiel, variabel] aaneen; het stabiele deel begint met SYSTEM_PROMPT en het blok komt erna.
    tekst = llm.prompts[0]
    i = tekst.find("BRONNEN IN DEZE BEURT –")
    return (tekst, "") if i < 0 else (tekst[:i], tekst[i:])


def test_het_stabiele_deel_noemt_geen_connector():
    for c in bm.CONNECTORS.values():
        for woord in (c.label, c.groep):
            assert woord.lower() not in SYSTEM_PROMPT.lower(), f"{woord} hoort in het variabele blok"
    assert "BRONSOORTEN" in SYSTEM_PROMPT and "onderbouwt nooit wat de wet zegt" in SYSTEM_PROMPT


def test_het_stabiele_deel_is_gelijk_bij_elke_bronstand():
    for settings, bronnen in ((AAN, ["kamerstukken"]), (AAN, []), (UIT, None)):
        stabiel, _ = _system(settings, bronnen)
        assert stabiel.startswith(SYSTEM_PROMPT), "het blok hoort na het cachepunt, niet erin"


def test_aan_noemt_wat_de_bron_dekt_en_zijn_grenzen():
    variabel = _system(AAN, ["kamerstukken"])[1]
    c = bm.KAMERSTUKKEN
    assert "BRONNEN IN DEZE BEURT" in variabel and f"{c.label}: aan" in variabel
    assert c.dekt in variabel and c.grenzen in variabel and c.rol_in_antwoord in variabel and "kst-…" in variabel


def test_uit_zegt_waarom_en_wie_hem_aanzet():
    variabel = _system(AAN, [])[1]
    assert "Kamerstukken: uit" in variabel and "Bronnen en tools" in variabel and "eigen kennis" in variabel


def test_zonder_aangeboden_connector_geen_blok_tenzij_de_vraag_hem_noemt():
    assert _system(UIT, None)[1] == ""
    variabel = _system(UIT, None, "Wat zegt de memorie van toelichting bij artikel 9?")[1]
    assert "Kamerstukken: uit" in variabel and "niet beschikbaar" in variabel


def test_een_nieuwe_connector_staat_zonder_code_in_het_blok(monkeypatch):
    nep = bm.ConnectorBeschrijving(
        naam="testbron", label="Testbron", brontype="uitspraak", groep="Uitspraken", dekt="uitspraken van een test",
        signalen=(r"\btestgerecht\b",), tools=frozenset({"zoek_testbron"}), leestool="zoek_testbron", lees_argument="id",
        id_prefixen=("ECLI:",), rol_in_antwoord="onderbouwt een uitleg", kop_in_antwoord="Uit de testrechtspraak", levert=("uitspraken",), niet_in_tekst=(),
        werkwoorden={"zoek_testbron": ("zoekt uitspraken over “{zoekterm}”", "zoekt uitspraken")},
        grenzen="alleen een test", beheer="Nep.", voorbeeldvragen=("Wat zei het testgerecht?",))
    monkeypatch.setitem(bm.CONNECTORS, nep.naam, nep)
    s = AAN.model_copy(update={"connector_testbron": True}) if "connector_testbron" in AAN.model_fields else AAN
    stand = bronstand.bepaal(s, None)
    stand["testbron"] = {"naam": "testbron", "label": "Testbron", "aan": True, "reden": "aan"}
    blok = bronstand.prompt_blok(stand)
    assert "Testbron: aan. Dekt uitspraken van een test" in blok and "ECLI:…" in blok


def test_de_antwoordregels_staan_een_keer_in_het_blok_en_niet_in_de_tools():
    """Toolreview X5 V8: hoe het antwoord een bron noemt en citeert, stond per bron in de zoek- én de leestool."""
    from agent.tools import TOOLS
    from bronmodel.connectors import CONNECTORS

    connectortools = {t for c in CONNECTORS.values() for t in c.tools}
    variabel = _system(AAN, ["kamerstukken"])[1]
    assert variabel.count(bronstand.ANTWOORDREGELS_EXTERN) == 1
    assert bronstand.ANTWOORDREGELS_EXTERN not in _system(AAN, [])[1], "zonder bron aan geen regel"
    beschrijvingen = {t["name"]: t["description"] for t in TOOLS if t["name"] in connectortools}
    assert len(beschrijvingen) >= 10
    for naam, tekst in beschrijvingen.items():
        for regel in ("Citeer letterlijk uit 'tekst'", "uit 'stuk', niet uit de tekst",
                      "alleen op grond van de opgehaalde bepaling"):
            assert regel not in tekst, (naam, regel)


# --- ADR-020 F5: de teksten volgen de tabel in `bronmodel.rang` ------------------------------------------------------

import re  # noqa: E402

from bronmodel.rang import RANGNAAM, Rang, rang, rangtekst, rangzin  # noqa: E402

from agent.tools.document_tools import OMHULSEL, OMHULSEL_KENNISBANK  # noqa: E402


def test_bronsoorten_noemt_elke_rang_uit_de_tabel():
    assert rangtekst() in SYSTEM_PROMPT
    for r in Rang:
        assert rangzin(r) in SYSTEM_PROMPT, RANGNAAM[r]
    assert "lagere rang onderbouwt nooit wat een bron van hogere rang zegt" in SYSTEM_PROMPT


def test_de_omhulsels_noemen_de_rang_van_het_stuk():
    assert rangzin(Rang.INTERN_BELEID) in OMHULSEL_KENNISBANK
    assert rangzin(Rang.CONTEXT) in OMHULSEL


#: Wat een bron zegt die de wet onderbouwt, zonder ontkenning ervoor.
_ONDERBOUWT_DE_WET = re.compile(r"(?<!nooit )(?<!niet )onderbouwt (?:de wet|wat de wet (?:nu )?zegt)")


def _past_bij_rang(brontype: str, rol: str) -> bool:
    """Een connector van rang 1 zegt wat de wet zegt; een van lagere rang zegt dat hij dat niet onderbouwt."""
    tekst = rol.lower()
    if rang(brontype) == Rang.NORM:
        return tekst.startswith("wat de wet zegt")
    return not _ONDERBOUWT_DE_WET.search(tekst) and (
        "nooit wat de wet zegt" in tekst or "onderbouwt alleen de opgehaalde bepaling" in tekst)


def test_de_rol_van_een_connector_gaat_niet_tegen_zijn_rang_in():
    for c in bm.CONNECTORS.values():
        assert _past_bij_rang(c.brontype, c.rol_in_antwoord), c.naam
        assert not _ONDERBOUWT_DE_WET.search(c.status_regel.lower()), c.naam


def test_een_connector_van_rang_3_die_de_wet_onderbouwt_is_rood():
    assert not _past_bij_rang("uitspraak", "een uitspraak onderbouwt wat de wet zegt")
    assert not _past_bij_rang("kamerstuk", "een Kamerstuk laat zien wat de wetgever bedoelde")
    assert _past_bij_rang("uitspraak", "een uitspraak onderbouwt nooit wat de wet zegt")
