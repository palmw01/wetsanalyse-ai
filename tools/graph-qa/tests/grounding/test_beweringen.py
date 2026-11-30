"""De toets op beweringen in de toelichting (`agent/beweringen.py`), en zijn herstelpad in `verify_node`.

Iteratie Rechtspraak ronde 4 (12 nov 2026): een feit in de toelichting dat niet in het opgehaalde staat, wordt gevangen,
voor elk sjabloon en vrije tekst, zonder lijst per connector. Eerst één correctieronde; staat het er dan nog, dan is het
onbevestigd.
"""
from __future__ import annotations

import asyncio
import json

import pytest

from agent.agent import answer_stream
from agent.beweringen import beweringen
from agent.grounding import check_grounding
from fakes import FakeGraph, FakeLLM, make_settings, response, text_block, tool_block

ART_IRI = "urn:bwb:BWBR0004770:artikel:36"

ZOEK = json.dumps({"status": "ok", "volledig": False, "aantal": 2, "totaal": 75,
                   "per_instantie": {"Hoge Raad": 75},
                   "resultaten": [{"id": "ECLI:NL:HR:2023:563", "label": "Hoge Raad 14 april 2023, ECLI:NL:HR:2023:563",
                                   "datum": "2023-04-14", "orgaan": "Hoge Raad", "nummer": "20/02401"},
                                  {"id": "ECLI:NL:HR:2023:1371", "label": "Hoge Raad 6 oktober 2023",
                                   "datum": "2023-10-06", "orgaan": "Hoge Raad"}]})
TRACE = [("zoek_uitspraken", ZOEK)]


def _bron(trace=TRACE) -> str:
    from agent.resultaat import waarden
    return "\n".join(f"{waarden(t)}\n{t}" for _, t in trace)


# --- wat telt als feit --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tekst,feit", [
    ("De memorie van toelichting staat in dossier 20588.", "20588"),                     # een nummer (K16)
    ("Er zijn 104 uitspraken van de Hoge Raad.", "104 uitspraken"),                      # een telling
    ("De Hoge Raad besliste op 1 maart 2021.", "1 maart 2021"),                           # een datum
    ("Het gerechtshof: Gerechtshof Arnhem-Leeuwarden oordeelde anders.", "Gerechtshof Arnhem-Leeuwarden"),  # instantie
    ("De Eerste Kamer nam het voorstel aan.", "Eerste Kamer"),
    ("Het stuk verscheen in 1989.", "1989"),                                             # een jaar
])
def test_een_feit_zonder_bron_is_een_bewering(tekst, feit):
    assert feit in beweringen(tekst, _bron())


@pytest.mark.parametrize("tekst", [
    "De Hoge Raad heeft 75 uitspraken bij dit artikel.",                 # totaal en instantie uit het resultaat
    "Hoge Raad 14 april 2023, ECLI:NL:HR:2023:563, zaak 20/02401.",      # datum voluit uit de ISO-datum, het zaaknummer
    "Zie ECLI:NL:HR:2099:12345 en BWBR0004770.",                         # ids hebben hun eigen toets (`unsupported`)
    "Artikel 103 en lid 3 van artikel 36 regelen dit.",                  # vindplaatsen: `onbevestigd`
    'De wet zegt: "binnen 1234 dagen na de aanslag betalen".',           # een citaat: `niet_letterlijk`
    "Zie [de uitspraak](https://deeplink.rechtspraak.nl/uitspraak?id=ECLI:NL:HR:2023:9999).",
])
def test_wat_een_eigen_toets_heeft_of_in_de_bron_staat_is_geen_bewering(tekst):
    assert beweringen(tekst, _bron()) == []


def test_duizendtallen_tellen_in_beide_vormen():
    assert beweringen("Er zijn 6.772 uitspraken.", "totaal 6772") == []
    assert beweringen("Er zijn 6772 uitspraken.", "totaal: 6.772") == []


def test_wat_de_jurist_zelf_noemt_is_geen_bewering():
    """"Wat heeft de Hoge Raad gezegd over dossier 20588?" — het antwoord mag dat herhalen zonder bron."""
    vraag = "Wat zegt de Hoge Raad over dossier 20588 sinds 1 maart 2021?"
    assert beweringen("Over dossier 20588 vond ik bij de Hoge Raad sinds 1 maart 2021 niets.", "", bekend=vraag) == []


def test_parket_bij_de_hoge_raad_telt_niet_ook_als_hoge_raad():
    assert beweringen("Het Parket bij de Hoge Raad concludeerde.", "orgaan: Parket bij de Hoge Raad") == []


def test_een_bewering_maakt_het_rapport_onbepaald_maar_niet_ongegrond():
    rapport = check_grounding("Er zijn 104 uitspraken van de Hoge Raad.", TRACE)
    assert rapport.beweringen == ["104 uitspraken"] and rapport.grounded and rapport.niveau == "onbepaald"


def test_een_ecli_zonder_bron_staat_niet_dubbel():
    rapport = check_grounding("Zie ECLI:NL:HR:2099:12345.", TRACE)
    assert rapport.unsupported and rapport.beweringen == []


# --- het herstelpad --------------------------------------------------------------------------------------------------

def _run(gen):
    async def collect():
        return [ev async for ev in gen]
    return asyncio.run(collect())


def test_een_bewering_krijgt_eerst_een_correctieronde():
    settings = make_settings(enable_planning=False, grounding_correct=True)
    graph = FakeGraph(result=f"<{ART_IRI}> bwb:tekst 'Hoofdelijk aansprakelijk is ieder van de bestuurders.' .")
    llm = FakeLLM([
        response([tool_block("t1", "get_artikel", {"bwb_id": "BWBR0004770", "artikel": "36"})], "tool_use"),
        response([text_block(f"Zie {ART_IRI}. De memorie van toelichting staat in dossier 20588.")], "end_turn"),
        response([text_block(f"Zie {ART_IRI}. Bestuurders zijn hoofdelijk aansprakelijk.")], "end_turn"),
    ])
    events = _run(answer_stream("vraag", settings=settings, llm=llm, graph=graph))
    assert llm.index == 3, "de correctieronde hoort te zijn gedraaid"
    instructie = llm.calls[-1]["messages"][-1]["content"]
    assert "20588" in instructie and "eigen kennis" in instructie
    grounding = next(e for e in events if e["type"] == "grounding")
    assert grounding["grounded"] is True and not grounding.get("onbevestigd")


def test_blijft_de_bewering_staan_dan_is_ze_onbevestigd():
    settings = make_settings(enable_planning=False, grounding_correct=True)
    graph = FakeGraph(result=f"<{ART_IRI}> bwb:tekst 'Hoofdelijk aansprakelijk is ieder van de bestuurders.' .")
    fout = f"Zie {ART_IRI}. De memorie van toelichting staat in dossier 20588."
    llm = FakeLLM([
        response([tool_block("t1", "get_artikel", {"bwb_id": "BWBR0004770", "artikel": "36"})], "tool_use"),
        response([text_block(fout)], "end_turn"),
        response([text_block(fout)], "end_turn"),
    ])
    events = _run(answer_stream("vraag", settings=settings, llm=llm, graph=graph))
    assert llm.index == 3
    grounding = next(e for e in events if e["type"] == "grounding")
    assert grounding["grounded"] is True and grounding["niveau"] == "onbepaald" and "20588" in grounding["onbevestigd"]


def test_zonder_correctie_is_een_bewering_meteen_onbevestigd():
    settings = make_settings(enable_planning=False, grounding_correct=False)
    graph = FakeGraph(result=f"<{ART_IRI}> bwb:tekst 'x' .")
    llm = FakeLLM([
        response([tool_block("t1", "get_artikel", {"bwb_id": "BWBR0004770", "artikel": "36"})], "tool_use"),
        response([text_block(f"Zie {ART_IRI}. Dossier 20588.")], "end_turn"),
    ])
    events = _run(answer_stream("vraag", settings=settings, llm=llm, graph=graph))
    assert llm.index == 2
    assert "20588" in next(e for e in events if e["type"] == "grounding")["onbevestigd"]


def test_het_jaar_in_een_wetsnaam_is_geen_bewering():
    """Ronde 2, R28b: "artikel 36 Invorderingswet 1990" in de toelichting, en de uitspraak noemde de wet als "IW"."""
    for naam in ("Invorderingswet 1990", "Leidraad Invordering 2008", "Wet IB 2001", "de AWR 1959"):
        assert beweringen(f"Dit volgt uit de {naam}.", "") == [], naam
    assert beweringen("In 1989 verscheen de memorie.", "") == ["1989"]


def test_een_afkorting_van_een_gerecht_is_geen_bewering():
    """Ronde 2, R22: "CRvB en CBb" in de toelichting, de bron noemt ze voluit."""
    assert beweringen("De CRvB en het CBb komen weinig voor.", "Centrale Raad van Beroep") == []


BRON_TELLING = '{"totaal": 623, "per_instantie": {"Hoge Raad": 75, "Parket bij de Hoge Raad": 91, "gerechtshof": 222, ' \
               '"rechtbank": 232}}'


def test_een_afgeleid_getal_zonder_de_som_in_de_tekst_is_een_bewering():
    """Ronde 2, R22 en K17-R22: "samen: 166" zonder de getallen waaruit het volgt; de jurist kan het niet nalopen."""
    assert beweringen("Hoge Raad en Parket bij de Hoge Raad samen: 166.", BRON_TELLING) == ["166"]


@pytest.mark.parametrize("tekst", [
    "75 van de Hoge Raad en 91 van het Parket, samen 166 uitspraken.",                    # een som (X4, ronde 4)
    "Van de 623 uitspraken komen er 75 van de Hoge Raad, ruim 12 procent.",              # een percentage (X3)
    "Rechtbanken (232) en gerechtshoven (222) samen: 454, bijna 73% van de 623.",        # som én percentage (R22)
    "Van de 623 noemen er 75 de Hoge Raad; de overige 548 komen van andere instanties.",  # een verschil (R17)
])
def test_een_som_of_percentage_van_genoemde_getallen_uit_de_bron_is_geen_bewering(tekst):
    assert beweringen(tekst, BRON_TELLING) == []


@pytest.mark.parametrize("tekst,feit", [
    ("75 van de Hoge Raad en 91 van het Parket, samen 170 uitspraken.", "170 uitspraken"),   # een verkeerde som
    ("Van de 623 uitspraken komen er 75 van de Hoge Raad, zo'n 20 procent.", "20 procent"),  # een verkeerd percentage
    ("Van de 623 komen er 400 van rechtbanken, 64 procent.", "400"),                          # een operand zonder bron
])
def test_een_verkeerde_rekensom_blijft_een_bewering(tekst, feit):
    assert feit in beweringen(tekst, BRON_TELLING)


# --- aantallen (Staatsblad ronde 5, B03 en B26) ---------------------------------------------------------------------

LIJST = json.dumps({"status": "ok", "totaal": 4, "resultaten": [{"id": f"stb-2024-{i}"} for i in range(4)]})


@pytest.mark.parametrize("tekst,feit", [
    ("De wet is gewijzigd door vijf wetten.", "vijf wetten"),           # B03: vier in de lijst
    ("Er zijn 5 wetten die het wijzigen.", "5 wetten"),
    ("Dit leverde vier aanpassingen op, waaronder 12 publicaties.", "12 publicaties"),
])
def test_een_aantal_dat_niet_uit_de_trace_komt_is_een_bewering(tekst, feit):
    from agent.beweringen import tellingen_uit
    assert feit in beweringen(tekst, LIJST, tellingen=tellingen_uit([LIJST]))


@pytest.mark.parametrize("tekst", [
    "De wet is gewijzigd door vier wetten.",           # de lengte van de lijst
    "Er zijn 4 publicaties gevonden.",                  # het totaal
    "Er zijn 2 wetten genoemd in de vraag.",            # uit de vraag (hieronder)
])
def test_een_aantal_uit_de_trace_of_de_vraag_is_geen_bewering(tekst):
    from agent.beweringen import tellingen_uit
    assert beweringen(tekst, LIJST, bekend="Welke 2 wetten?", tellingen=tellingen_uit([LIJST])) == []


def test_een_telwoord_uit_de_gelezen_tekst_is_geen_eigen_telling():
    from agent.beweringen import tellingen_uit
    bron = json.dumps({"resultaten": [{"tekst": "De Hoge Raad stelt het Hof van Justitie twee vragen."}]})
    assert beweringen("De Hoge Raad stelt twee prejudiciële vragen.", bron, tellingen=tellingen_uit([bron])) == []


def test_een_verkeerd_aantal_in_de_toelichting_krijgt_een_correctieronde():
    rapport = check_grounding("De wet is gewijzigd door vijf wetten.", [("zoek_bekendmakingen", LIJST)])
    assert "vijf wetten" in rapport.beweringen


# --- dossier en vergaderjaar (Kamerstukken ronde 6, K16) ------------------------------------------------------------

KST = json.dumps({"status": "ok", "resultaten": [{"tekst": "Kamerstukken II 1987/88, 20 588, nr. 3, p. 12"}]})


def test_een_getal_voor_een_komma_en_een_vergaderjaar_zijn_beweringen():
    """"dossier 20588, 1988-1989" ving de toets niet: de komma achter het nummer en het streepje in het jaar sloten
    allebei het getal uit, ook zonder bron."""
    assert beweringen("Zie dossier 20588, waarin het staat.", "") == ["20588"]
    assert beweringen("Het stuk is uit 1988-1989.", "") == ["vergaderjaar 1988-1989"]
    assert beweringen("Een aandeel van 4,5 procent.", "4,5 procent") == []


@pytest.mark.parametrize("vorm", ["1987/88", "1987-1988", "1987/1988", "1987–88"])
def test_elke_vorm_van_een_vergaderjaar_is_hetzelfde_jaar(vorm):
    assert beweringen(f"Uit het vergaderjaar {vorm}.", KST) == []


def test_dossier_en_vergaderjaar_moeten_samen_in_een_bron_staan():
    from agent.beweringen import tellingen_uit

    goed = "De memorie van toelichting staat in dossier 20588, 1987-1988."
    fout = "De memorie van toelichting staat in dossier 20588, 1988-1989."
    assert beweringen(goed, KST, tellingen=tellingen_uit([KST]), bronnen=[KST]) == []
    assert "dossier 20588 in 1988-1989" in beweringen(fout, KST, tellingen=tellingen_uit([KST]), bronnen=[KST])
    los = [json.dumps({"t": "dossier 20588"}), json.dumps({"t": "vergaderjaar 1987/88"})]
    assert beweringen(goed, "\n".join(los), tellingen=set(), bronnen=los) == ["dossier 20588 in 1987-1988"]


def test_een_fout_vergaderjaar_krijgt_een_correctieronde():
    rapport = check_grounding("De memorie staat in dossier 20588, 1988-1989.", [("get_uitspraak", KST)])
    assert "vergaderjaar 1988-1989" in rapport.beweringen


def test_een_citeervorm_van_een_connector_heeft_een_eigen_toets():
    """"Stb. 2009, 610" is een id ("stb-2009-610"); zijn getallen tellen hier niet (de komma-fix van K16 ving ze anders)."""
    assert beweringen("De wet is gewijzigd bij Stb. 2009, 610.", "") == []


def test_een_dossier_in_de_notatie_met_een_spatie_is_een_getal():
    assert beweringen("Zie 20 588, nr. 3.", "Kamerstukken II 1987/88, 20588") == []
    assert beweringen("Zie 20 588, nr. 3.", "") == ["20588"]


def test_een_nummer_uit_de_bron_met_een_werkwoord_erachter_is_geen_telling():
    """Ronde 5, X5: "Dossier 20588 valt daarvoor" telde als telling ("20588 valt")."""
    from agent.beweringen import tellingen_uit

    bron = json.dumps({"resultaten": [{"bron": "Kamerstukken II 20588"}]})
    assert beweringen("Dossier 20588 valt daarbuiten.", bron, tellingen=tellingen_uit([bron])) == []


# --- een regeling die nergens vandaan komt (ADR-016 ronde 3, K12) -----------------------------------------------------

#: De namen zoals de kennisgraaf ze geeft, klein geschreven (`buiten_graaf._graafnamen`).
GRAAFNAMEN = {"invorderingswet 1990", "invorderingswet", "iw", "iw 1990", "algemene wet bestuursrecht", "awb",
              "leidraad invordering 2008", "leidraad invordering", "algemene wet inzake rijksbelastingen", "awr",
              "uitvoeringsregeling invorderingswet 1990", "wet op de omzetbelasting 1968", "wet op de omzetbelasting"}
K12_VRAAG = "wat is bekend over het milieu in de milieuwet?"
K12_ZOEK = json.dumps({"status": "ok", "volledig": True, "aantal": 0, "resultaten": []})


def test_een_regeling_die_de_graaf_niet_kent_en_nergens_is_opgehaald_is_een_bewering():
    """K12: geen regeling met die naam in de graaf; het antwoord noemde daarbij "de Belastingwet" als voorbeeld, uit
    eigen kennis. De regelingen die de graaf wel kent, en de naam uit de vraag, zijn geen bewering."""
    antwoord = ("In de kennisgraaf staat geen regeling met de naam Milieuwet. De graaf bevat fiscale regelingen, "
                "bijvoorbeeld de Invorderingswet 1990 en de Belastingwet.")
    assert beweringen(antwoord, K12_ZOEK, bekend=K12_VRAAG, regelingen=GRAAFNAMEN) == ["de regeling Belastingwet"]
    # Zonder de namen van de graaf (geen graaf, een storing) geldt de toets niet.
    assert beweringen(antwoord, K12_ZOEK, bekend=K12_VRAAG) == []
    assert beweringen(antwoord, K12_ZOEK, bekend=K12_VRAAG, regelingen=set()) == []


@pytest.mark.parametrize("antwoord, bron, vraag", [
    # Een regeling uit de graaf, met en zonder jaartal, en met een langere naam.
    ("De Invorderingswet 1990 regelt de invordering; de Invorderingswet kent ook rente.", "", "wat regelt de wet?"),
    ("De Wet op de omzetbelasting 1968 staat in de kennisgraaf.",
     json.dumps({"resultaten": [{"citeertitel": "Wet op de omzetbelasting 1968"}]}), "welke wetten zijn er?"),
    ("De Uitvoeringsregeling Invorderingswet 1990 berust op de wet.", "", "wat berust erop?"),
    # Een regeling buiten de graaf die de jurist zelf noemde.
    ("De Wet op de loonbelasting 1964 staat niet in de kennisgraaf.", "", "Wat zegt de Wet op de loonbelasting 1964?"),
    ("De Milieuwet staat niet in de kennisgraaf.", "", K12_VRAAG),
    # Een regeling buiten de graaf die in een toolresultaat staat (gezocht bij overheid.nl, of genoemd in een gelezen tekst).
    ("De Wet inkomstenbelasting 2001 is gevonden bij overheid.nl.",
     json.dumps({"resultaten": [{"titel": "Wet inkomstenbelasting 2001", "bwb_id": "BWBR0011353"}]}), "zoek de wet ib"),
    ("Artikel 9 verwijst naar de Faillissementswet.", json.dumps({"tekst": "onverminderd de Faillissementswet"}), "artikel 9"),
    # Geen naam van een regeling: een gewoon woord, een afkorting, een citaat.
    ("De wet regelt dit in artikel 9. Deze wetgeving is omvangrijk.", "", "wat regelt de wet?"),
    ("Volgens de Awb en de AWR geldt dit ook.", "", "wat geldt?"),
    ('De tekst luidt: "de Belastingwet is van toepassing".', "", "wat staat er?"),
])
def test_een_bekende_of_gevraagde_regeling_is_geen_bewering(antwoord, bron, vraag):
    """Tegenvoorbeelden die goed moeten blijven: een juist antwoord mag hier niet op afgekeurd worden."""
    assert beweringen(antwoord, bron, bekend=vraag, regelingen=GRAAFNAMEN) == []


def test_een_titel_loopt_niet_over_een_regelovergang():
    """Acceptatie, 30 nov 2026 (contenttoets): in een rapport met kopjes las "Wet inkomstenbelasting 2001" als "Wet
    inkomstenbelasting 2001\n\nToelichting". Zo'n naam kent de graaf niet, en elke regeling kreeg zo een correctieronde
    van twee minuten. Een titel eindigt bij het eind van de regel."""
    from agent.beweringen import regelingen_genoemd

    tekst = ("Getoetst tegen de Wet inkomstenbelasting 2001\n\nToelichting: de bron zegt iets anders.\n\n"
             "De bron:\n\nWet rechtsherstel box 3\n\nDe bron: artikel 2.\n\nZie de Wet\nop de loonbelasting.")
    assert regelingen_genoemd(tekst) == ["Wet inkomstenbelasting 2001", "Wet rechtsherstel box 3"]
    bron = json.dumps({"resultaten": [{"citeertitel": "Wet inkomstenbelasting 2001"},
                                      {"citeertitel": "Wet rechtsherstel box 3"}]})
    assert beweringen(tekst, bron, regelingen=GRAAFNAMEN) == []


def test_de_controle_meldt_de_regeling_als_bewering_en_keurt_niet_af():
    """In `check_grounding`: een bewering is een signaal voor één correctieronde, geen afkeuring van het antwoord."""
    antwoord = "In de kennisgraaf staat geen Milieuwet. Wel bijvoorbeeld de Belastingwet."
    rapport = check_grounding(antwoord, [("search_wetgeving", K12_ZOEK)], bekend=K12_VRAAG, regelingen=GRAAFNAMEN)
    assert rapport.beweringen == ["de regeling Belastingwet"] and rapport.grounded is True
    assert check_grounding(antwoord, [("search_wetgeving", K12_ZOEK)], bekend=K12_VRAAG).beweringen == []


def test_in_de_keten_krijgt_een_verzonnen_regeling_een_correctieronde():
    """K12 in de keten: na de zoekvraag noemt het antwoord "de Belastingwet". De controle haalt de namen uit de graaf,
    vraagt één correctieronde, en het herstelde antwoord is niet afgekeurd."""
    from agent import overzicht
    namen = ("?regeling\t?citeertitel\t?soort\t?afkortingen\n"
             "<urn:bwb:BWBR0004770>\tInvorderingswet 1990\twet\tIW | Iw 1990\n")
    graph = FakeGraph(results=lambda q: namen if "?afkortingen" in q or "bwb:afkorting" in q else "?hit\n")
    llm = FakeLLM([
        response([tool_block("t1", "search_wetgeving", {"query": "milieu"})], "tool_use"),
        response([text_block("In de kennisgraaf staat geen Milieuwet. Wel bijvoorbeeld de Invorderingswet 1990 en de Belastingwet.")], "end_turn"),
        response([text_block("In de kennisgraaf staat geen Milieuwet. Wel bijvoorbeeld de Invorderingswet 1990.")], "end_turn"),
    ])
    overzicht._REGELINGEN_CACHE.clear()
    try:
        events = _run(answer_stream(K12_VRAAG, settings=make_settings(enable_planning=False, grounding_correct=True), llm=llm, graph=graph))
    finally:
        overzicht._REGELINGEN_CACHE.clear()
    assert llm.index == 3, "de correctieronde hoort te zijn gedraaid"
    assert "de regeling Belastingwet" in llm.calls[-1]["messages"][-1]["content"]
    grounding = next(e for e in events if e["type"] == "grounding")
    assert grounding["grounded"] is True and not grounding.get("onbevestigd")
    tekst = json.dumps([e for e in events if e["type"] == "token"], ensure_ascii=False)
    assert "Belastingwet" not in tekst and "Invorderingswet 1990" in tekst
