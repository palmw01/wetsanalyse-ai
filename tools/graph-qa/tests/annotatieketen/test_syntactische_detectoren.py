"""Syntactische en structurele detectoren (ADR-001)."""
from __future__ import annotations

import pytest

from agent.jas_pipeline.detectoren import BronTekst, detecteer_alles, kandidaten_van
from agent.jas_pipeline.detectoren.structuur import BetekenisDetector
from agent.jas_pipeline.detectoren.syntactisch import (
    BijzinDetector, GevolgDetector, LogischeOperatorDetector, NaamwoordgroepDetector, NominalisatieDetector,
    NormDetector, TegenwoordigeTijdDetector,
)
from agent.jas_pipeline.taal import NullProvider, SpacyProvider


@pytest.fixture(scope="module")
def parser():
    p = SpacyProvider("nl_core_news_md")
    if p.analyseer("x").gedegradeerd:
        pytest.skip("nl_core_news_md niet geïnstalleerd (uv sync --extra nlp)")
    return p


def _bron(tekst, parser=None, **kw):
    return BronTekst.van_tekst("urn:test", tekst, analyse=parser.analyseer(tekst) if parser else None, **kw)


def _grenzen(kandidaten):
    return {k.span.tekst for k in kandidaten} | {o.span.tekst for k in kandidaten for o in k.span_options}


# --- geen stille terugval ----------------------------------------------------------------------

@pytest.mark.parametrize("detector", [NaamwoordgroepDetector(), BijzinDetector(), NominalisatieDetector(),
                                      LogischeOperatorDetector(), GevolgDetector(), TegenwoordigeTijdDetector()],
                         ids=lambda d: d.naam)
def test_zonder_parse_slaat_een_parsedetector_zich_zichtbaar_over(detector):
    for bron in (_bron("De inspecteur stelt de aanslag vast."),
                 BronTekst.van_tekst("urn:test", "x", analyse=NullProvider().analyseer("x"))):
        r = detector.detecteer(bron)
        assert r.overgeslagen and r.reden and r.kandidaten == ()


def test_norm_werkt_ook_zonder_parse_en_neemt_het_normsegment():
    tekst = "Bij voetgangerslichten betekent:\nc. rood licht: voetgangers mogen niet meer beginnen over te steken; reeds overstekende voetgangers moeten doorlopen."
    ks = NormDetector().detecteer(_bron(tekst)).kandidaten
    assert [k.span.tekst for k in ks] == ["voetgangers mogen niet meer beginnen over te steken;",
                                          "reeds overstekende voetgangers moeten doorlopen."]
    assert ks[0].possible_classes[0] == "Rechtsbetrekking"


def test_norm_herkent_normatief_adjectief_en_vaste_uitdrukking():
    ks = NormDetector().detecteer(_bron("Een belastingaanslag is invorderbaar zes weken na de dagtekening.")).kandidaten
    assert ks[0].evidence[0].regel == "jas.betrekking.normatief_adjectief"
    ks = NormDetector().detecteer(_bron("De verzekerde heeft aanspraak op een zorgtoeslag.")).kandidaten
    assert ks[0].evidence[0].regel == "jas.betrekking.vaste_uitdrukking"


def test_delegatieformule_is_geen_rechtsbetrekking():
    assert NormDetector().detecteer(_bron("Bij regeling van Onze Minister kunnen nadere regels worden gesteld.")).kandidaten == ()


# --- met parse -------------------------------------------------------------------------------

def test_naamwoordgroep_biedt_kern_en_volle_groep(parser):
    ks = NaamwoordgroepDetector().detecteer(_bron("De verzekerde met een partner heeft aanspraak op een zorgtoeslag.", parser)).kandidaten
    assert {"De verzekerde", "een zorgtoeslag"} <= _grenzen(ks)
    assert "De verzekerde met een partner" in _grenzen(ks)


def test_naamwoordgroep_in_een_verwijzing_is_geen_kandidaat(parser):
    ks = NaamwoordgroepDetector().detecteer(_bron("Het bepaalde in artikel 9, derde lid, is van toepassing.", parser)).kandidaten
    assert not any("lid" == k.span.tekst.split()[-1] for k in ks)


def test_als_bijzin_is_voorwaarde_maar_als_bedoeld_in_niet(parser):
    ks = BijzinDetector().detecteer(_bron("Als de aanvrager niet tijdig betaalt, vervalt het recht.", parser)).kandidaten
    assert any(k.span.tekst.startswith("Als de aanvrager") and "Voorwaarde" in k.possible_classes for k in ks)
    ks = BijzinDetector().detecteer(_bron("De aanslag als bedoeld in artikel 9 is invorderbaar.", parser)).kandidaten
    assert not any(e.regel == "jas.voorwaarde.als_bijzin" for k in ks for e in k.evidence)


def test_beperkende_relatieve_bijzin(parser):
    ks = BijzinDetector().detecteer(_bron("Voor een partner die geen verzekerde is, geldt dit niet.", parser)).kandidaten
    assert "een partner die geen verzekerde is" in _grenzen(ks)


ART_9_LID_7 = ("In afwijking van het eerste lid is een voorlopige aanslag waarvan het aanslagbiljet een dagtekening heeft "
               "die ligt voor het jaar waarover deze is vastgesteld, invorderbaar in zoveel gelijke termijnen als er "
               "maanden van het jaar zijn.")


def test_een_naamwoordelijk_gezegde_neemt_koppelwerkwoord_en_bepaling_niet_mee(parser):
    """Termijnen, 19 nov 2026 (art. 9 lid 7 IW): 'aanslag' is de kern van de zin, met 'In afwijking van het eerste lid'
    en 'is' als kinderen. De Voorwaarde begon bij 'afwijking'; de groep begint bij 'een voorlopige aanslag'."""
    ks = BijzinDetector().detecteer(_bron(ART_9_LID_7, parser)).kandidaten
    grenzen = _grenzen(ks)
    assert not any(g.startswith(("afwijking", "In afwijking")) for g in grenzen), grenzen
    assert any(g.startswith("een voorlopige aanslag waarvan") for g in grenzen), grenzen
    ks = NaamwoordgroepDetector().detecteer(_bron(ART_9_LID_7, parser)).kandidaten
    assert not any("afwijking van het eerste lid is" in g for g in _grenzen(ks))


def test_een_naamwoordelijk_gezegde_zonder_koppelwerkwoord_houdt_zijn_groep(parser):
    """Rand: zonder 'cop' hangt er geen zinsdeel aan het naamwoord, en de groep blijft zoals ze was."""
    ks = BijzinDetector().detecteer(_bron("Voor een partner die geen verzekerde is, geldt dit niet.", parser)).kandidaten
    assert "een partner die geen verzekerde is" in _grenzen(ks)


def test_nominalisatie_is_kandidaat_rechtsfeit(parser):
    ks = NominalisatieDetector().detecteer(_bron("Na het indienen van een bezwaarschrift beslist de inspecteur.", parser)).kandidaten
    assert any("indienen van een bezwaarschrift" in k.span.tekst and k.possible_classes[0] == "Rechtsfeit" for k in ks)


def _codes(tekst, parser):
    return [(k.span.tekst, k.evidence[0].code) for k in LogischeOperatorDetector().detecteer(_bron(tekst, parser)).kandidaten]


def test_en_tussen_clauses_is_een_zinsverbinding_en_tussen_objecten_een_woordgroepverbinding(parser):
    # Binnen een voorwaarde: twee bijzinnen. Tussen twee hoofdzinnen (twee normeenheden) is 'en' geen operator (ronde 3).
    assert _codes("Indien de inspecteur de aanslag vaststelt en hij het aanslagbiljet verzendt, betaalt de belastingschuldige.",
                  parser) == [("en", "CLAUSE_COORDINATION")]
    assert _codes("De inspecteur stelt de aanslag vast en hij verzendt het aanslagbiljet.", parser) == []
    assert _codes("Hij betaalt de loonbelasting en de omzetbelasting.", parser) == [("en", "PHRASE_COORDINATION")]


# --- structuur: betekenisregel ------------------------------------------------------------------

def test_betekenisregel_levert_de_term_als_kandidaat_voorwaarde():
    ks = BetekenisDetector().detecteer(_bron("Bij voetgangerslichten betekent:\na. groen licht: voetgangers mogen oversteken;")).kandidaten
    assert [k.span.tekst for k in ks] == ["groen licht"] and ks[0].possible_classes[0] == "Voorwaarde"
    ks = BetekenisDetector().detecteer(_bron("Geel knipperlicht betekent: gevaarlijk punt;")).kandidaten
    assert [k.span.tekst for k in ks] == ["Geel knipperlicht"]


def test_de_aanhef_zelf_is_geen_betekenisterm():
    assert BetekenisDetector().detecteer(_bron("Bij voetgangerslichten betekent:")).kandidaten == ()


# --- de hele laag ---------------------------------------------------------------------------

def test_detectie_met_parse_is_deterministisch(parser):
    tekst = "Indien de verzekerde niet binnen zes weken betaalt, is hij een boete van € 23 verschuldigd."
    eerste, tweede = detecteer_alles(_bron(tekst, parser)), detecteer_alles(_bron(tekst, parser))
    assert eerste == tweede


def test_ankerdekking_zakt_niet_onder_de_gemeten_vloer(parser):
    """Regressievloer, geen doel: gemeten 86% (provisional, ontwikkelsplit)."""
    from eval.kandidaat_eval import meet
    m = meet()
    assert m["candidate_recall"] >= 0.80, m["per_klasse"]
    assert m["kandidaten_per_referentie"] <= 5.0, "kandidaatexplosie"


def test_of_binnen_een_naamwoordgroep_is_geen_operator(parser):
    """'verplichting of onthouden aanspraak' verbindt woorden, geen zinsdelen."""
    t = "een door een bestuursorgaan wegens een overtreding opgelegde verplichting of onthouden aanspraak;"
    assert LogischeOperatorDetector().detecteer(_bron(t, parser)).kandidaten == ()


def test_naamwoordelijk_gezegde_is_geen_naamwoordgroep(parser):
    """spaCy tagt "invorderbaar" als NOUN; zonder deze regel wordt het een OBJECT_NP-kandidaat met de
    hele zin als grens, en kiest het model Variabele."""
    tekst = "Een belastingaanslag is invorderbaar zes weken na de dagtekening van het aanslagbiljet."
    kandidaten = NaamwoordgroepDetector().detecteer(_bron(tekst, parser)).kandidaten
    assert "invorderbaar" not in {k.span.tekst for k in kandidaten}
    assert not [o for k in kandidaten for o in k.span_options if o.span.tekst == tekst[:-1]]
    # De echte naamwoordgroepen blijven.
    assert {"Een belastingaanslag", "het aanslagbiljet"} <= _grenzen(kandidaten)


def test_gezegde_met_lidwoord_blijft_een_naamwoordgroep(parser):
    kandidaten = NaamwoordgroepDetector().detecteer(_bron("Belastingplichtige is de natuurlijke persoon.", parser)).kandidaten
    assert any("natuurlijke persoon" in g for g in _grenzen(kandidaten))


# --- gevolgdetector: een rechtsgevolg als eigen hoofdzin -------------------------------------------

def _gevolg(tekst, parser):
    return [(k.span.tekst, k.possible_classes, k.evidence[0].code)
            for k in GevolgDetector().detecteer(_bron(tekst, parser)).kandidaten]


@pytest.mark.parametrize("tekst,verwacht", [
    # positief
    ("De vordering vervalt na vijf jaar.",
     [("De vordering vervalt na vijf jaar", ("Rechtsbetrekking", "Rechtsfeit"), "LEGAL_EFFECT_CLAUSE")]),
    ("De verplichting gaat over op de erfgenamen.",
     [("De verplichting gaat over op de erfgenamen", ("Rechtsbetrekking", "Rechtsfeit"), "LEGAL_EFFECT_CLAUSE")]),
    ("Artikel 4 vindt toepassing.", [("Artikel 4 vindt toepassing", ("Rechtsbetrekking",), "APPLICABILITY_CONSEQUENCE")]),
    # negatief: in een bijzin is het een voorwaarde of beperking, geen gevolg van de bepaling
    ("Indien de vordering vervalt, betaalt de ontvanger terug.", []),
    ("De beschikking die vervalt, wordt ingetrokken.", []),
    ("Hij betaalt de boete.", []),
    # rand: ontkend of als schakelbepaling is het geen toepasselijkheidsgevolg
    ("Artikel 4 vindt geen toepassing.", []),
    ("Artikel 4 vindt overeenkomstige toepassing.", []),
    # overlap: twee nevengeschikte gevolgen zijn twee kandidaten, niet één
    ("De termijn vervalt en de schuld ontstaat.",
     [("De termijn vervalt", ("Rechtsbetrekking", "Rechtsfeit"), "LEGAL_EFFECT_CLAUSE"),
      ("de schuld ontstaat", ("Rechtsbetrekking", "Rechtsfeit"), "LEGAL_EFFECT_CLAUSE")]),
])
def test_gevolgdetector(parser, tekst, verwacht):
    assert _gevolg(tekst, parser) == verwacht


def test_gevolgclause_laat_de_voorwaarde_weg_en_biedt_segment_en_predicaat_als_optie(parser):
    tekst = "Indien de aanslag is vastgesteld, vindt het eerste lid toepassing."
    [k] = GevolgDetector().detecteer(_bron(tekst, parser)).kandidaten
    assert k.span.tekst == "vindt het eerste lid toepassing"
    assert {o.soort: o.span.tekst for o in k.span_options} == {"segment": tekst, "predicaat": "vindt"}


def test_gevolgdetector_vindt_nooit_een_predicaat_in_een_bijzin(parser):
    """Invariant over de ontwikkelcasussen: elke gevolgkandidaat hangt aan de hoofdzin."""
    from agent.jas_pipeline.detectoren.syntactisch import _in_hoofdzin
    from eval import casusbron
    for c in [*casusbron.laad(), *casusbron.laad("concept")]:
        a = parser.analyseer(c["tekst"])
        for k in GevolgDetector().detecteer(BronTekst.van_tekst(c["id"], c["tekst"], analyse=a)).kandidaten:
            koppen = [t.i for t in a.tokens if k.span.start <= t.start < k.span.eind and t.deprel in {"root", "conj", "parataxis"}]
            assert any(_in_hoofdzin(a, i) for i in koppen), (c["id"], k.span.tekst)


# --- referent: een zaak of handeling is geen rechtssubject ------------------------------------------

def test_zaak_en_rol_zijn_disjunct_ook_via_het_einde_van_het_lemma():
    from agent.jas_pipeline.detectoren.regels import woordenlijsten
    zaken = woordenlijsten()["ZAAK"].split("|")
    rollen = woordenlijsten()["ROL"].split("|")
    assert not [r for r in rollen if any(r.lower().endswith(z) for z in zaken)]


@pytest.mark.parametrize("tekst,np,met_rs", [
    ("Het aanslagbiljet vermeldt de dagtekening.", "Het aanslagbiljet", False),
    ("Een belastingaanslag is invorderbaar.", "Een belastingaanslag", False),
    ("De betaling door de ontvanger leidt tot een bedrag.", "De betaling", False),
    ("De belastingschuldige is verplicht te betalen.", "De belastingschuldige", True),
    ("De inspecteur is bevoegd de aanslag te verminderen.", "De inspecteur", True),
    ("Hij is verplicht de aanslag te betalen.", "Hij", True),
])
def test_referent_bepaalt_of_rechtssubject_een_hypothese_is(parser, tekst, np, met_rs):
    k = next(k for k in NaamwoordgroepDetector().detecteer(_bron(tekst, parser)).kandidaten if k.span.tekst == np)
    assert ("Rechtssubject" in k.possible_classes) is met_rs
    if not met_rs:
        assert k.evidence[0].code in {"THING_NP", "ACTION_NP"} and "Rechtsobject" in k.possible_classes


def test_beperkende_bijzin_bij_een_zaak_biedt_geen_rechtssubject_aan(parser):
    zaak = BijzinDetector().detecteer(_bron("Het aanslagbiljet dat is verzonden, is geldig.", parser)).kandidaten
    persoon = BijzinDetector().detecteer(_bron("De belanghebbende die bezwaar maakt, betaalt.", parser)).kandidaten
    assert zaak and all("Rechtssubject" not in k.possible_classes for k in zaak)
    assert all(e.regel == "jas.voorwaarde.beperkende_bijzin_bij_zaak" for k in zaak for e in k.evidence)
    assert persoon and all("Rechtssubject" in k.possible_classes for k in persoon)


def test_geen_fusiekandidaat_met_een_zaak_als_kop_krijgt_rechtssubject(parser):
    """Invariant over v1, diagnostiek en concepten: de klassenunie lekt Rechtssubject niet terug,
    tenzij een detector op dezelfde span een persoon zag."""
    import json
    from pathlib import Path

    from agent.jas_pipeline.fusie import fuseer
    from eval import casusbron
    diag = json.loads((Path(__file__).parents[1] / "fixtures/detector_audit_diagnostiek.json").read_text())
    for c in [*casusbron.laad(), *casusbron.laad("concept"), *diag]:
        f = fuseer(detecteer_alles(_bron(c["tekst"], parser)))
        zaak = {b.kandidaat_id for b in f.bijdragen for e in b.bewijs if e.code in {"THING_NP", "ACTION_NP"}}
        persoon = {b.kandidaat_id for b in f.bijdragen for e in b.bewijs
                   if e.code in {"ROLE_NOUN", "PERSON_PRONOUN"} or e.detector == "subject"}
        for k in f.kandidaten:
            if k.id in zaak - persoon:
                assert "Rechtssubject" not in k.possible_classes, (c["id"], k.span.tekst)


# --- nominalisatie: de context bepaalt of Voorwaarde een hypothese is ----------------------------

@pytest.mark.parametrize("tekst,np,klassen,regel", [
    # referentiemoment achter een tijdvoorzetsel: het tijdstip van het feit is ook een Variabele
    ("De termijn vervalt één maand na de dagtekening van het aanslagbiljet.", "de dagtekening van het aanslagbiljet",
     ("Rechtsfeit", "Variabele en variabelewaarde"), "jas.feit.nominalisatie_referentiemoment"),
    ("Sinds de bekendmaking van het besluit loopt de termijn.", "de bekendmaking van het besluit",
     ("Rechtsfeit", "Variabele en variabelewaarde"), "jas.feit.nominalisatie_referentiemoment"),
    # onderwerp in een voorwaardelijke bijzin
    ("Indien de toepassing van het eerste lid niet leidt tot een bedrag, vervalt de aanslag.",
     "de toepassing van het eerste lid", ("Rechtsfeit", "Rechtsobject"), "jas.feit.nominalisatie_in_voorwaarde"),
    # elders blijft Voorwaarde mogelijk ('tot' en 'voor' zijn bewust geen tijdvoorzetsel)
    ("De last is gericht op het voorkomen van herhaling van een overtreding.", "het voorkomen van herhaling",
     ("Rechtsfeit", "Voorwaarde"), "jas.feit.nominalisatie_met_voorwerp"),
    ("Nadere regels worden gesteld voor de toepassing van deze wet.", "de toepassing van deze wet",
     ("Rechtsfeit", "Voorwaarde"), "jas.feit.nominalisatie_met_voorwerp"),
    # alleen een handelende partij: dan is het voorwerp niet genoemd
    ("Het bezwaar richt zich tegen de betaling door de ontvanger.", "de betaling door de ontvanger",
     ("Rechtsfeit", "Voorwaarde", "Rechtsobject"), "jas.feit.nominalisatie_van"),
])
def test_nominalisatiecontext(parser, tekst, np, klassen, regel):
    k = next(k for k in NominalisatieDetector().detecteer(_bron(tekst, parser)).kandidaten if k.span.tekst.startswith(np))
    assert k.possible_classes == klassen and k.evidence[0].regel == regel


# --- woordsoort en aanhef (acceptatietest nov 2026) ------------------------------------------------

@pytest.mark.parametrize("tekst", ["een bankrekening die op zijn naam staat", "De woning staat op naam van de koper."])
def test_de_persoonsvorm_staat_is_geen_rol(parser, tekst):
    assert not [e for k in kandidaten_van(detecteer_alles(_bron(tekst, parser))) for e in k.evidence
                if e.code == "ROLE_NOUN" and e.detail.lower().endswith("staat")]


def test_een_rol_die_op_een_deelwoord_lijkt_en_de_staat_blijven_rol(parser):
    for tekst, woord in (("de verzekerde betaalt de premie", "de verzekerde"), ("De Staat is aansprakelijk.", "De Staat")):
        assert woord in {e.detail for k in kandidaten_van(detecteer_alles(_bron(tekst, parser))) for e in k.evidence
                         if e.code == "ROLE_NOUN"}


def test_bedragen_als_zelfstandig_naamwoord_is_geen_berekening_en_als_werkwoord_wel(parser):
    def codes(tekst):
        return {e.code for k in kandidaten_van(detecteer_alles(_bron(tekst, parser))) for e in k.evidence}
    assert "CALCULATION_COPULA" not in codes("De ontvanger is bevoegd de aan hem uit te betalen bedragen te verrekenen.")
    assert "CALCULATION_COPULA" in codes("De kosten bedragen vijftig euro per dag.")


@pytest.mark.parametrize("tekst", ["op de bankrekening van een onderneming", "de bankrekening van de vereniging"])
def test_een_zaak_op_ing_is_geen_handeling(parser, tekst):
    assert not NominalisatieDetector().detecteer(_bron(tekst, parser)).kandidaten


def test_onder_een_aanhef_blijft_rechtssubject_mogelijk_in_elke_wetsfamilie(parser):
    """De norm staat in de aanhef van de ouder, dus een partij in een onderdeel is niet 'zonder normcontext'."""
    def klassen(tekst, woord, context=""):
        return {c for k in NaamwoordgroepDetector().detecteer(_bron(tekst, parser, context=context)).kandidaten
                if k.span.tekst == woord for c in k.possible_classes}
    for aanhef, onderdeel, woord in (("Worden aangewezen betalingen op de rekening:", "van een curator;", "een curator"),
                                     ("Onder huurder wordt verstaan degene die:", "van een kapper;", "een kapper")):
        assert "Rechtssubject" in klassen(onderdeel, woord, aanhef)
        assert "Rechtssubject" not in klassen(onderdeel, woord)


@pytest.mark.parametrize(("tekst", "woord"), [
    ("De uitbetaling vindt plaats door de Dienst Toeslagen.", "de Dienst Toeslagen"),
    ("Gegevens gaan naar de Belastingdienst.", "de Belastingdienst"),
    ("De premie wordt betaald aan een zorgverzekeraar.", "een zorgverzekeraar"),
    ("De aanvraag wordt door de wethouder beoordeeld.", "de wethouder"),
    ("Dit geldt voor een stichting zonder winstoogmerk.", "een stichting"),
])
def test_een_partij_buiten_de_rollenlijst_kan_rechtssubject_zijn(parser, tekst, woord):
    ks = [k for k in NaamwoordgroepDetector().detecteer(_bron(tekst, parser)).kandidaten if k.span.tekst == woord]
    assert ks and "Rechtssubject" in ks[0].possible_classes


@pytest.mark.parametrize(("tekst", "woord"), [("Dit volgt uit de Woningwet.", "de Woningwet"),
                                              ("Dit volgt uit het besluit.", "het besluit")])
def test_een_regeling_is_geen_partij(parser, tekst, woord):
    ks = [k for k in NaamwoordgroepDetector().detecteer(_bron(tekst, parser)).kandidaten if k.span.tekst == woord]
    assert ks and "PARTY_NP" not in {e.code for k in ks for e in k.evidence}


@pytest.mark.parametrize("tekst", [
    "De ontvanger maakt de beschikking bekend.",
    "In afwijking van artikel 10 vindt de levering plaats op het adres van de koper.",
    "Ingeval de huurder niet betaalt, zendt de verhuurder een aanmaning.",
    "Voorts wordt melding gemaakt van de beëindiging.",
])
def test_een_norm_zonder_modaal_werkwoord_is_een_hypothese(parser, tekst):
    ks = TegenwoordigeTijdDetector().detecteer(_bron(tekst, parser)).kandidaten
    assert [k for k in ks if {"Rechtsbetrekking", "Rechtsfeit"} <= set(k.possible_classes)]


@pytest.mark.parametrize("tekst", ["De ontvanger moet de beschikking bekendmaken.",
                                   "Bij ministeriële regeling worden regels gesteld.",
                                   "Indien de huurder niet betaalt."])
def test_geen_dubbele_norm_naast_een_ander_signaal(parser, tekst):
    assert not TegenwoordigeTijdDetector().detecteer(_bron(tekst, parser)).kandidaten


@pytest.mark.parametrize(("tekst", "bijzin"), [
    ("Indien op grond van artikel 25, derde lid, van de wet een uitkering plaatsvindt, gaat het bericht naar de bank.",
     "Indien op grond van artikel 25, derde lid, van de wet een uitkering plaatsvindt"),
    ("Mits de koper, de verkoper of de makelaar dit meldt, vervalt de koop.",
     "Mits de koper, de verkoper of de makelaar dit meldt"),
])
def test_een_komma_knipt_een_voorwaardelijke_bijzin_niet(parser, tekst, bijzin):
    assert bijzin in {k.span.tekst for k in BijzinDetector().detecteer(_bron(tekst, parser)).kandidaten}


@pytest.mark.parametrize("tekst", ["Het beding is nietig.", "Artikel 3 is niet van toepassing.",
                                   "Het vijfde lid is van overeenkomstige toepassing."])
def test_nietig_en_toepasselijkheid_zijn_normsignalen(parser, tekst):
    assert NormDetector().detecteer(_bron(tekst)).kandidaten


# --- operator: een persoonsvorm als hulpwerkwoord maakt een eigen zin --------------------------------

@pytest.mark.parametrize(("tekst", "verwacht"), [
    # positief: het tweede conjunct heeft alleen een hulpwerkwoord als persoonsvorm, de kop is een deelwoord
    # (binnen een voorwaarde: tussen twee hoofdzinnen is het geen operator, ronde 3)
    ("Indien de termijn is gesteld op zes weken of is gesteld op één maand, vervalt het recht.", ["of"]),
    ("Indien de vergunning wordt verleend en wordt bekendgemaakt, vervalt het recht.", ["en"]),
    # negatief: tussen naamwoordgroepen is het geen zinsverbinding (wel een woordgroepverbinding, hieronder)
    ("Hij betaalt de loonbelasting en de omzetbelasting.", []),
    # rand: een deelwoord zonder eigen persoonsvorm verbindt woorden, geen zinnen
    ("een verplichting of onthouden aanspraak;", []),
])
def test_een_hulpwerkwoord_als_persoonsvorm_maakt_het_conjunct_een_eigen_zin(parser, tekst, verwacht):
    assert [t for t, code in _codes(tekst, parser) if code == "CLAUSE_COORDINATION"] == verwacht


# --- operator: 'en'/'of' tussen naamwoordgroepen (jas.operator.woordgroep, H2:98) -------------------

@pytest.mark.parametrize(("tekst", "verwacht"), [
    # positief: twee naamwoordgroepen als alternatieve of cumulatieve operanden
    ("Indien de aanslag of de beschikking onherroepelijk vaststaat, betaalt hij.", ["of"]),
    ("De ontvanger vordert het bedrag en de rente in.", ["en"]),
    # negatief: structuurnummers zijn een verwijzing, een bijvoeglijk conjunct heeft een eigen regel
    ("De artikelen 3 en 4 zijn van toepassing.", []),
    ("Dit geldt voor artikel 3 en artikel 4.", []),
    ("gedagtekend in november of eerder", []),
    ("De overeenkomst komt tot stand tussen de ontvanger en de belastingschuldige.", []),
    ("Dan vindt de verrekening tussen de Dienst Inning en die schuldenaar plaats.", []),
    # rand: een opsomming van drie geeft één operator, bij het laatste voegwoord
    ("Hij betaalt de loonbelasting, de omzetbelasting en de accijns.", ["en"]),
])
def test_en_of_tussen_naamwoordgroepen_is_een_geneste_operator(parser, tekst, verwacht):
    assert [t for t, code in _codes(tekst, parser) if code == "PHRASE_COORDINATION"] == verwacht


def test_een_woordgroepoperator_laat_de_naamwoordgroep_en_de_voorwaarde_heel(parser):
    """Overlap: 'of' is een eigen kandidaat; de voorwaarde eromheen en de naamwoordgroepen blijven bestaan."""
    tekst = "Indien de aanslag of de beschikking onherroepelijk vaststaat, betaalt hij."
    grenzen = _grenzen(kandidaten_van(detecteer_alles(_bron(tekst, parser))))
    assert {"of", "de aanslag"} <= grenzen
    assert any(g.startswith("Indien de aanslag of de beschikking") for g in grenzen)


def test_operator_in_een_tijdsaanduiding_is_een_eigen_geneste_kandidaat(parser):
    """Overlap: 'vóór' en 'na' krijgen een eigen Operator-kandidaat; de tijdsaanduiding blijft heel en Tijdsaanduiding."""
    from agent.jas_pipeline.fusie import fuseer
    tekst = "De aangifte wordt gedaan vóór 1 april 2027 en de aanslag is invorderbaar zes weken na de dagtekening."
    ks = fuseer(detecteer_alles(_bron(tekst, parser))).kandidaten
    per = {k.span.tekst: k.possible_classes for k in ks}
    assert per["vóór"] == ("Operator",) and per["na"] == ("Operator",)
    assert "Tijdsaanduiding" in per["vóór 1 april 2027"]
    assert "Tijdsaanduiding" in per["zes weken na de dagtekening"]


# --- norm: een modaal werkwoord telt alleen in de hoofdzin ----------------------------------------

@pytest.mark.parametrize(("tekst", "context", "norm"), [
    # positief: modaal werkwoord in de hoofdzin
    ("De aanvrager moet binnen zes weken reageren.", "", True),
    # negatief: modaal werkwoord alleen in de relatieve bijzin van een naamwoordgroep, onder een aanhef
    ("b. de periode waarbinnen de aanvrager moet reageren.", "De kennisgeving bevat:", False),
    # rand: een normatief predicaat in de hoofdzin telt, ook naast een modaal werkwoord in een bijzin
    ("Indien de aanvrager moet reageren, is hij verplicht de stukken te sturen.", "", True),
])
def test_een_modaal_werkwoord_telt_alleen_in_de_hoofdzin(parser, tekst, context, norm):
    assert bool(NormDetector().detecteer(_bron(tekst, parser, context=context)).kandidaten) is norm


def test_zonder_parse_blijft_de_norm_lexicaal():
    """Een gedegradeerde keten weet niet wat een bijzin is: dan telt het modale werkwoord zoals altijd."""
    assert NormDetector().detecteer(_bron("b. de periode waarbinnen de aanvrager moet reageren.")).kandidaten


# --- afleidingsregel: een rechtsgevolg dat een moment vastlegt (H2:71) -----------------------------

BETR_FEIT_AR = ("Rechtsbetrekking", "Rechtsfeit", "Afleidingsregel")


def _gevolg_met_codes(tekst, parser):
    return [(k.span.tekst, k.possible_classes, sorted({e.code for e in k.evidence}))
            for k in GevolgDetector().detecteer(_bron(tekst, parser)).kandidaten]


@pytest.mark.parametrize("tekst,verwacht", [
    # positief: een duur met een startmoment, en een datum
    ("De termijn vervalt één maand na de dagtekening.",
     [("De termijn vervalt één maand na de dagtekening", BETR_FEIT_AR, ["DATE_ASSIGNMENT", "LEGAL_EFFECT_CLAUSE"])]),
    ("Het voorschot vervalt op 1 april.",
     [("Het voorschot vervalt op 1 april", BETR_FEIT_AR, ["DATE_ASSIGNMENT", "LEGAL_EFFECT_CLAUSE"])]),
    # negatief: geen tijd, of alleen een tijdsverloop zonder toegekend moment
    ("De vergunning vervalt.", [("De vergunning vervalt", ("Rechtsbetrekking", "Rechtsfeit"), ["LEGAL_EFFECT_CLAUSE"])]),
    ("De vordering vervalt na vijf jaar.",
     [("De vordering vervalt na vijf jaar", ("Rechtsbetrekking", "Rechtsfeit"), ["LEGAL_EFFECT_CLAUSE"])]),
    # rand: een inversie als voorwaarde; de als-dan-zin is een eigen kandidaat, de clause een optie
    ("Is de termijn zes weken, dan vervalt de termijn op 26 april.",
     [("dan vervalt de termijn op 26 april", BETR_FEIT_AR, ["DATE_ASSIGNMENT", "LEGAL_EFFECT_CLAUSE"]),
      ("Is de termijn zes weken, dan vervalt de termijn op 26 april.", ("Afleidingsregel", "Rechtsbetrekking"),
       ["DATE_ASSIGNMENT"])]),
])
def test_een_rechtsgevolg_dat_een_moment_vastlegt_is_ook_een_afleiding(parser, tekst, verwacht):
    assert _gevolg_met_codes(tekst, parser) == verwacht


def test_de_afleiding_laat_de_tijdsaanduiding_en_de_voorwaarde_bestaan(parser):
    """Overlap: de als-dan-zin, de clause, de tijdsaanduiding en de voorwaarde blijven elk een eigen kandidaat."""
    from agent.jas_pipeline.fusie import fuseer
    tekst = "Indien de aanslag is opgelegd, vervalt de termijn één maand na de dagtekening."
    per = {k.span.tekst: k.possible_classes for k in fuseer(detecteer_alles(_bron(tekst, parser))).kandidaten}
    assert "Afleidingsregel" in per[tekst] and "Afleidingsregel" in per["vervalt de termijn één maand na de dagtekening"]
    assert "Tijdsaanduiding" in per["één maand na de dagtekening"]
    assert "Voorwaarde" in per["Indien de aanslag is opgelegd"]
    [seg] = [k for k in GevolgDetector().detecteer(_bron(tekst, parser)).kandidaten if k.span.tekst == tekst]
    assert {o.soort: o.span.tekst for o in seg.span_options} == {"clause": "vervalt de termijn één maand na de dagtekening"}


# --- variabele: grootheid als eigenschap, duur als waarde --------------------------------------------

def _np(tekst, parser, woord):
    return [k for k in NaamwoordgroepDetector().detecteer(_bron(tekst, parser)).kandidaten if k.span.tekst == woord]


@pytest.mark.parametrize(("tekst", "woord"), [
    # positief: een samenstelling op een grootheid, als onderwerp
    ("De betalingstermijn vervalt op 1 april.", "De betalingstermijn"),
    # rand: de grootheid zelf, als lijdend voorwerp
    ("De inspecteur stelt de vervaldag vast.", "de vervaldag"),
])
def test_een_grootheid_is_een_eigenschap_zonder_rechtssubject(parser, tekst, woord):
    [k] = _np(tekst, parser, woord)
    assert k.possible_classes == ("Variabele en variabelewaarde", "Rechtsobject")
    assert k.evidence[0].code == "PROPERTY_NOUN"


def test_een_woord_dat_geen_grootheid_is_blijft_een_gewone_naamwoordgroep(parser):
    """Negatief: 'het jaarverslag' is geen eigenschap."""
    [k] = _np("De ontvanger stelt het jaarverslag vast.", parser, "het jaarverslag")
    assert k.evidence[0].code != "PROPERTY_NOUN"


@pytest.mark.parametrize(("tekst", "duur"), [
    # positief: een duur als onderwerp en als bepaling
    ("Zes weken is de termijn.", "Zes weken"),
    ("De aanslag is invorderbaar zes weken na de dagtekening.", "zes weken"),
])
def test_een_duur_is_geen_subject_of_object(parser, tekst, duur):
    [k] = _np(tekst, parser, duur)
    assert k.possible_classes == ("Variabele en variabelewaarde",) and k.evidence[0].code == "DURATION_NP"


def test_een_naamwoordgroep_met_een_periodewoord_is_nog_geen_duur(parser):
    """Rand: zonder telwoord ('de termijn', 'de eerste weken') is het geen kale duur."""
    assert not [k for k in NaamwoordgroepDetector().detecteer(_bron("De eerste weken betaalt de huurder niets.", parser))
                .kandidaten if k.evidence[0].code == "DURATION_NP"]



@pytest.mark.parametrize(("tekst", "bijzin"), [
    # positief: de komma vóór 'tenzij' hoort niet bij de bijzin (Rv 1061l lid 2)
    ("Het vonnis vervalt van rechtswege, tenzij de rechter bepaalt dat het in stand blijft.",
     "tenzij de rechter bepaalt dat het in stand blijft"),
    # rand: een bijzin vooraan in de zin, en een bijzin achter de komma
    ("Indien de ontvanger uitstel verleent, vervalt de rente.", "Indien de ontvanger uitstel verleent"),
    ("De rente vervalt, indien de ontvanger uitstel verleent.", "indien de ontvanger uitstel verleent"),
])
def test_een_bijzin_begint_niet_met_interpunctie(parser, tekst, bijzin):
    spans = [k.span.tekst for k in BijzinDetector().detecteer(_bron(tekst, parser)).kandidaten
             if any(e.code == "CONDITIONAL_CLAUSE" for e in k.evidence)]
    assert bijzin in spans
    assert not any(s.startswith((",", ";")) for s in spans)


@pytest.mark.parametrize(("tekst", "verboden"), [
    # positief: het meerwoordige voorzetsel hoort niet bij de groep met de beperkende bijzin (Wbm art. 39 lid 2)
    ("Bij regeling van Onze Minister worden nadere regels gesteld met betrekking tot de gegevens die het verzoek dient "
     "te bevatten.", "betrekking"),
    # rand: 'betrekking hebben op' is een werkwoordelijke uitdrukking, geen zaak (Wet Vpb 23d lid 7)
    ("Rechtsmiddelen tegen een beschikking kunnen uitsluitend betrekking hebben op de grootte van het bedrag.",
     "betrekking"),
])
def test_een_vaste_uitdrukking_is_geen_kandidaat(parser, tekst, verboden):
    from agent.jas_pipeline.detectoren import standaard_detectoren
    b = _bron(tekst, parser)
    spans = [k.span.tekst for d in standaard_detectoren() for k in d.detecteer(b).kandidaten]
    assert not [s for s in spans if s.split()[0] == verboden], spans
    # negatief: de groep zelf blijft een kandidaat
    assert any(s.startswith(("de gegevens", "de grootte")) for s in spans), spans


@pytest.mark.parametrize(("tekst", "verwacht"), [
    # negatief: 'en' tussen twee hoofdzinnen (twee normeenheden) is geen operator (Wbm 91 lid 3, Awb 7:13 lid 5)
    ("De inspecteur stelt de belanghebbende in kennis en hij noemt de nieuwe termijn.", False),
    # positief: 'en' tussen twee bijzinnen binnen een voorwaarde blijft een operator
    ("Indien de belanghebbende de aangifte niet heeft gedaan en hij de belasting niet heeft betaald, legt de "
     "inspecteur een aanslag op.", True),
])
def test_nevenschikking_tussen_hoofdzinnen_is_geen_operator(parser, tekst, verwacht):
    from agent.jas_pipeline.detectoren.syntactisch import LogischeOperatorDetector
    codes = [e.code for k in LogischeOperatorDetector().detecteer(_bron(tekst, parser)).kandidaten for e in k.evidence]
    assert ("CLAUSE_COORDINATION" in codes) is verwacht, codes


@pytest.mark.parametrize(("tekst", "verwacht"), [
    # positief: de parser maakt het onderwerp root en de persoonsvorm een acl (Wet kinderopvang 1.58 lid 1)
    ("Een houder van een kindercentrum of van een gastouderbureau stelt binnen zes maanden na de registratie, bedoeld in "
     "artikel 1.46, tweede lid, voor elk door hem geëxploiteerd kindercentrum of gastouderbureau een oudercommissie in "
     "die tot taak heeft hem te adviseren over de aangelegenheden, genoemd in artikel 1.60.", True),
    # negatief: een echte betrekkelijke bijzin bij een naamwoord is geen hoofdzin
    ("Een aanslag die de inspecteur vaststelt.", False),
])
def test_een_persoonsvorm_onder_een_naamwoordelijke_root_is_de_hoofdzin(parser, tekst, verwacht):
    from agent.jas_pipeline.detectoren import standaard_detectoren
    b = _bron(tekst, parser)
    codes = {e.code for d in standaard_detectoren() if d.naam == "tegenwoordige_tijd" for k in d.detecteer(b).kandidaten for e in k.evidence}
    assert ("NORM_IN_PRESENT_TENSE" in codes) is verwacht, codes
