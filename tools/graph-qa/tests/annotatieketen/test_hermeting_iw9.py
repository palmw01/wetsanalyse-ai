"""Wat de hermeting op acceptatie (30 nov 2026, Iw 1990 art. 9 lid 1, 5, 6, 7 en boekbepalingen) nog liet zien.

- "Annoteer … opnieuw" in de vraag telt als nieuwe ronde: Lex zegt bij hergebruik zelf "vraag dan om opnieuw
  annoteren", en die vraag hergebruikte toch.
- Een propositie in een voorwaarde met een toestand (lijdende vorm, koppelwerkwoord, modaal hulpwerkwoord) is een
  ja/nee-variabele, geen rechtsfeit (M01 h.4 §7, h.7; MRB 23 lid 5 werd een Rechtsfeit).
- Een tijdkern blijft alleen staan als zij een duur is: "de eerste maand van het jaar" (Iw 9 lid 7) is geen vaste
  waarde van de regel.

Per regel positief, negatief, rand en overlap; de zinnen zijn zelf bedacht.
"""
from __future__ import annotations

import json

import pytest
from bronmodel import Span, tekst_hash

from agent.agent import vraagt_opnieuw
from agent.jas_pipeline.besluit import (KERN_IN_AFLEIDINGSREGEL, MOMENT_VAN_OBJECT, Beslissing, moment_van_object,
                                        ontdubbel_tijd)
from agent.jas_pipeline.detectoren import BronTekst, detecteer_alles
from agent.jas_pipeline.fusie import fuseer
from agent.jas_pipeline.kandidaten import Candidate, CandidateStatus, Evidence
from agent.jas_pipeline.taal import SpacyProvider

VAR, RF, TIJD, AR = "Variabele en variabelewaarde", "Rechtsfeit", "Tijdsaanduiding", "Afleidingsregel"


# --- "opnieuw" in de vraag -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("vraag, verwacht", [
    ("Annoteer artikel 9, vijfde lid, van de Invorderingswet 1990 opnieuw.", True),     # positief
    ("Annoteer artikel 9 van de Invorderingswet 1990.", False),                         # negatief
    ("Kun je lid 5 nog een keer annoteren?", True),                                     # rand: andere woorden
    ("Wat betekent artikel 9 opnieuw invorderbaar?", False),                            # overlap: geen annotatievraag
])
def test_opnieuw_in_de_vraag(vraag, verwacht):
    assert vraagt_opnieuw(vraag) is verwacht


# --- propositie met een toestand -----------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def parser():
    p = SpacyProvider("nl_core_news_md")
    if p.analyseer("x").gedegradeerd:
        pytest.skip("nl_core_news_md niet geïnstalleerd (uv sync --extra nlp)")
    return p


def _proposities(parser, tekst):
    ks = fuseer(detecteer_alles(BronTekst.van_tekst("urn:test", tekst, analyse=parser.analyseer(tekst)))).kandidaten
    return [k for k in ks if any(e.code == "CONDITION_PROPOSITION" for e in k.evidence)]


def test_toestand_positief_lijdende_vorm_is_alleen_variabele(parser):
    ks = _proposities(parser, "Indien de uitstoot niet is geregistreerd in het register, geldt een toeslag.")
    assert ks and all(k.possible_classes == (VAR,) for k in ks)


def test_toestand_negatief_een_handeling_kan_ook_rechtsfeit_zijn(parser):
    ks = _proposities(parser, "Indien de inspecteur een aanslag oplegt, betaalt de belastingschuldige binnen een maand.")
    assert ks and all(set(k.possible_classes) == {VAR, RF} for k in ks)


def test_toestand_rand_een_modaal_werkwoord_is_een_toestand(parser):
    ks = _proposities(parser, "Indien de ontvanger een brief niet kan bezorgen bij de schuldenaar, verstuurt hij hem opnieuw.")
    assert ks and all(k.possible_classes == (VAR,) for k in ks)


def test_toestand_overlap_twee_proposities_elk_hun_eigen_klassen(parser):
    ks = _proposities(parser, "Indien de auto is verkocht, dan wel indien de eigenaar de auto sloopt, vervalt de belasting.")
    per = {k.span.tekst: k.possible_classes for k in ks}
    assert per.get("de auto is verkocht") == (VAR,)
    assert set(per.get("de eigenaar de auto sloopt", ())) == {VAR, RF}


# --- de tijdkern alleen als duur -----------------------------------------------------------------------------------

def _termijn(kerncode: str):
    tekst = "De termijn vervalt aan het eind van de eerste maand van het jaar."
    h = tekst_hash(tekst)

    def span(f):
        s = tekst.index(f)
        return Span("urn:x", s, s + len(f), f, h)
    regel = Candidate.maak(span("vervalt aan het eind van de eerste maand van het jaar"), [AR],
                           [Evidence(detector="t", code="DATE_ASSIGNMENT")])
    lang = Candidate.maak(span("de eerste maand van het jaar"), [TIJD], [Evidence(detector="t", code=kerncode)])
    kort = Candidate.maak(span("de eerste maand"), [TIJD], [Evidence(detector="fusie", code="TEMPORAL_KERNEL",
                                                                     detail=json.dumps({"ouder": lang.id, "codes": [kerncode]}))])
    ks = {k.id: k for k in (regel, lang, kort)}
    bs = [Beslissing(kandidaat_id=k.id, label=k.label, status=CandidateStatus.ACCEPTED, klasse=k.possible_classes[0],
                     door="model") for k in ks.values()]
    vs = [{"tekst": k.span.tekst, "jas_subtype": "", "trace": {"kandidaat": {"id": k.id, "label": k.label}}}
          for k in ks.values()]
    return ontdubbel_tijd(vs, bs, ks), kort, lang


def test_kern_positief_een_duur_blijft():
    (vs, _, vervangen), kort, _ = _termijn("TEMPORAL_DURATION")
    assert vervangen == {} and next(v for v in vs if v["tekst"] == "de eerste maand")["trace"]["tijdkern"]["bewaard"] \
        == KERN_IN_AFLEIDINGSREGEL


def test_kern_negatief_een_rangtelwoordperiode_valt_weg():
    (vs, _, vervangen), kort, lang = _termijn("TEMPORAL_RELATIVE_PERIOD")
    assert vervangen == {kort.id: lang.id}


def test_kern_rand_een_herhaling_is_een_duur():
    (_, _, vervangen), _, _ = _termijn("TEMPORAL_RECURRENCE")
    assert vervangen == {}


def test_kern_overlap_een_periodewoord_valt_weg():
    (_, _, vervangen), kort, lang = _termijn("TEMPORAL_PERIOD_NOUN")
    assert vervangen == {kort.id: lang.id}


# --- een moment van een object verbijzondert een variabele ------------------------------------------------------

def _moment(tekst: str, *markeringen: tuple[str, str, str]) -> dict[str, dict]:
    vs = []
    for fragment, klasse, subtype in markeringen:
        s = tekst.index(fragment)
        vs.append({"klasse": klasse, "jas_subtype": subtype, "tekst": fragment, "trace": {},
                   "ankers": [{"bron_iri": "urn:x", "start": s, "eind": s + len(fragment), "tekst": fragment}]})
    moment_van_object(vs, {"urn:x": tekst})
    return {v["tekst"]: v for v in vs}


LID1 = "Een belastingaanslag is invorderbaar zes weken na de dagtekening van het aanslagbiljet."


def test_moment_positief_van_een_object_erachter():
    v = _moment(LID1, ("de dagtekening", TIJD, ""), ("het aanslagbiljet", "Rechtsobject", ""))["de dagtekening"]
    assert v["jas_subtype"] == "verbijzondert variabele" and v["trace"]["subtype"]["reden"] == MOMENT_VAN_OBJECT


def test_moment_negatief_zonder_voorgesteld_object_of_met_subtype():
    assert _moment(LID1, ("de dagtekening", TIJD, ""))["de dagtekening"]["jas_subtype"] == ""
    assert _moment(LID1, ("zes weken", TIJD, "verbijzondert parameter"),
                   ("het aanslagbiljet", "Rechtsobject", ""))["zes weken"]["jas_subtype"] == "verbijzondert parameter"


def test_moment_rand_het_object_aan_het_eind():
    v = _moment(LID1, ("de dagtekening van het aanslagbiljet", TIJD, ""), ("het aanslagbiljet", "Rechtsobject", ""))
    assert v["de dagtekening van het aanslagbiljet"]["jas_subtype"] == "verbijzondert variabele"


def test_moment_overlap_van_hoort_bij_de_markering_ervoor():
    """'na de dagtekening van het aanslagbiljet': het object hoort bij de dagtekening, niet bij het moment eromheen."""
    v = _moment(LID1, ("na de dagtekening van het aanslagbiljet", TIJD, ""), ("de dagtekening", TIJD, ""),
                ("het aanslagbiljet", "Rechtsobject", ""))
    assert v["na de dagtekening van het aanslagbiljet"]["jas_subtype"] == ""
    assert v["de dagtekening"]["jas_subtype"] == "verbijzondert variabele"


def test_moment_overlap_ook_als_de_binnenste_het_object_omvat():
    v = _moment(LID1, ("na de dagtekening van het aanslagbiljet", TIJD, ""),
                ("de dagtekening van het aanslagbiljet", TIJD, ""), ("het aanslagbiljet", "Rechtsobject", ""))
    assert v["na de dagtekening van het aanslagbiljet"]["jas_subtype"] == ""
    assert v["de dagtekening van het aanslagbiljet"]["jas_subtype"] == "verbijzondert variabele"
