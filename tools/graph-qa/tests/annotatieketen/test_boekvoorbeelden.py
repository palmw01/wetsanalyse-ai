"""Wat het boek doet en de keten nu ook (skill wetsanalyse, ronde 2 naast boek en handleiding, 30 nov 2026).

De ruimere toets legde de geclassificeerde formuleringen uit M01 h.4, h.6 en h.7 langs de keten. Hier de generieke
uitbreidingen in code, elk met positief, negatief, rand en overlap. De zinnen zijn zelf bedacht; de regels in YAML
hebben hun vier testsoorten in hun eigen definitie (`test_detectoren.py`).

- De propositie in een voorwaardelijke bijzin is een ja/nee-variabele of een rechtsfeit (M01 h.7, Awb 2:7, 2:10, 2:11),
  met grenzen zonder onderwerp, zonder de wijze, en als kenmerk zonder hulpwerkwoord en ontkenning.
- Een verwijzing gaat mee in de groep: 'Het percentage, bedoeld in artikel 4, …' (M02 p. 33).
- Een onderdeel zonder werkwoord: de groep tot de eerste komma (Zvw 43 lid 2 onderdeel b in het boek).
- Een telwoord in de oude spelling: 'een en twintig'.
- Een regel die de aanhef nodig heeft (`alleen_bij`), vuurt alleen met die aanhef, en is geen signaal voor de
  bronselectie, die de aanhef niet kent.
"""
from __future__ import annotations

import pytest

from agent.jas_pipeline.detectoren import BronTekst, detecteer_alles
from agent.jas_pipeline.fusie import fuseer
from agent.jas_pipeline.taal import SpacyProvider
from agent.jas_pipeline.taal.telwoorden import waarde

VAR, RF, PAR, OP, VW = ("Variabele en variabelewaarde", "Rechtsfeit", "Parameter en parameterwaarde", "Operator",
                        "Voorwaarde")


@pytest.fixture(scope="module")
def parser():
    p = SpacyProvider("nl_core_news_md")
    if p.analyseer("x").gedegradeerd:
        pytest.skip("nl_core_news_md niet geïnstalleerd (uv sync --extra nlp)")
    return p


def _kandidaten(parser, tekst: str, context: str = ""):
    return fuseer(detecteer_alles(BronTekst.van_tekst("urn:test", tekst, analyse=parser.analyseer(tekst),
                                                      context=context))).kandidaten


def _grenzen(k) -> set[str]:
    return {k.span.tekst} | {o.span.tekst for o in k.span_options}


def _met(parser, tekst, code, context=""):
    return [k for k in _kandidaten(parser, tekst, context) if any(e.code == code for e in k.evidence)]


# --- de propositie in een voorwaardelijke bijzin -------------------------------------------------------------------

def test_propositie_positief_ja_nee_variabele_zonder_onderwerp(parser):
    ks = _met(parser, "Indien de ontvanger een brief niet kan bezorgen bij de schuldenaar, verstuurt hij de brief opnieuw.",
              "CONDITION_PROPOSITION")
    # 'kan … bezorgen' is een toestand (een vermogen), dus alleen een ja/nee-variabele (M01 h.7, Awb 2:11).
    assert len(ks) == 1 and ks[0].possible_classes == (VAR,)
    assert "de ontvanger een brief niet kan bezorgen bij de schuldenaar" in _grenzen(ks[0])
    assert "een brief niet kan bezorgen bij de schuldenaar" in _grenzen(ks[0])


def test_propositie_negatief_geen_voorwaardelijke_bijzin(parser):
    """Een vergelijkend 'als' of een betrekkelijke bijzin is geen voorwaarde, dus ook geen propositie."""
    assert not _met(parser, "De ontvanger handelt als vertegenwoordiger van de Staat.", "CONDITION_PROPOSITION")
    assert not _met(parser, "De brief die de ontvanger verstuurt, bevat een datum.", "CONDITION_PROPOSITION")


def test_propositie_rand_komma_voor_tenzij_en_het_kenmerk(parser):
    """De komma vóór 'tenzij' hoort er niet bij; en bij een lijdende vorm met ontkenning is het kenmerk het deelwoord
    met zijn bepaling (M01 h.4 §7: 'geregistreerd in het kentekenregister'; besluit eigenaar 24 nov 2026)."""
    ks = _met(parser, "Een bericht kan elektronisch worden verzonden, tenzij een voorschrift zich daartegen verzet.",
              "CONDITION_PROPOSITION")
    assert any("een voorschrift zich daartegen verzet" in _grenzen(k) for k in ks)
    ks = _met(parser, "Indien de uitstoot niet is geregistreerd in het register, geldt een toeslag.", "CONDITION_PROPOSITION")
    assert any("geregistreerd in het register" in _grenzen(k) for k in ks)


def test_propositie_overlap_de_wijze_en_een_geneste_bijzin(parser):
    """Met en zonder de wijze ('door het bericht te plaatsen …'), en een geneste 'dan wel indien …' is een eigen
    propositie, niet een deel van de eerste."""
    ks = _met(parser, "Indien het college een vergunning verleent door een besluit te nemen, wordt de aanvrager ingelicht.",
              "CONDITION_PROPOSITION")
    assert any({"een vergunning verleent", "een vergunning verleent door een besluit te nemen"} <= _grenzen(k) for k in ks)
    ks = _met(parser, "Indien de auto is verkocht, dan wel indien de auto is gesloopt, vervalt de belasting.",
              "CONDITION_PROPOSITION")
    teksten = {g for k in ks for g in _grenzen(k)}
    assert "de auto is verkocht" in teksten and "de auto is gesloopt" in teksten
    assert not any("verkocht" in t and "gesloopt" in t for t in teksten)


# --- de groep met haar verwijzing en tot de komma -------------------------------------------------------------------

def test_groep_positief_met_verwijzing(parser):
    ks = [k for k in _kandidaten(parser, "Het tarief, bedoeld in artikel 4, eerste lid, wordt vastgesteld op 3,5.")
          if k.span.tekst == "Het tarief"]
    assert ks and PAR in ks[0].possible_classes
    assert "Het tarief, bedoeld in artikel 4, eerste lid" in _grenzen(ks[0])


def test_groep_negatief_zonder_verwijzing_geen_extra_grens(parser):
    ks = [k for k in _kandidaten(parser, "Het tarief wordt vastgesteld op 3,5.") if k.span.tekst == "Het tarief"]
    assert ks and not any(o.soort == "np_met_verwijzing" for o in ks[0].span_options)


def test_groep_rand_onderdeel_zonder_werkwoord_tot_de_komma(parser):
    ks = [k for k in _kandidaten(parser, "belaste winst uit arbeid, met uitzondering van de reserve;",
                                 "Het inkomen is het gezamenlijke bedrag van:") if k.span.tekst.startswith("belaste winst")]
    assert any("belaste winst uit arbeid" in _grenzen(k) for k in ks)


def test_groep_overlap_waarde_en_operator_blijven_naast_de_groep(parser):
    ks = _kandidaten(parser, "belaste winst uit arbeid, met uitzondering van de reserve;",
                     "Het inkomen is het gezamenlijke bedrag van:")
    assert any(k.span.tekst == "met uitzondering van" and OP in k.possible_classes for k in ks)
    assert any(k.span.tekst.startswith("met uitzondering van de reserve") and VW in k.possible_classes for k in ks)


# --- het telwoord in de oude spelling -------------------------------------------------------------------------------

@pytest.mark.parametrize("tekst, getal", [
    ("een en twintig", 21),            # positief
    ("eenentwintig", 21),              # de gewone spelling blijft
    ("drie  en   veertig", 43),        # rand: meer witruimte
    ("twintig", 20),                   # overlap: alleen het tiental
])
def test_telwoord_oude_spelling(tekst, getal):
    assert waarde(tekst) == getal


def test_telwoord_negatief():
    assert waarde("een en een") is None


# --- alleen_bij: de aanhef beslist -----------------------------------------------------------------------------------

def test_alleen_bij_vuurt_niet_zonder_de_aanhef(parser):
    zin = "de naam en het adres van de indiener;"
    assert not _met(parser, zin, "ENUMERATED_REQUIREMENT")
    assert _met(parser, zin, "ENUMERATED_REQUIREMENT", "Het verzoek bevat ten minste:")


def test_de_bronselectie_leest_geen_regel_die_de_aanhef_nodig_heeft():
    from agent.zoekvragen import _jas_regels
    assert _jas_regels() and all(r.alleen_bij is None for r in _jas_regels())
