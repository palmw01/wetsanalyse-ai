"""Relatievoorstellen van de keten (ADR-011, `jas_pipeline/relaties.py`): vier regels, geen model.

Per code vier testsoorten, zoals bij de detectorregels (ADR-001): positief, negatief, rand en overlap. De zinnen zijn
zelf bedacht. Regels 1–3 lezen alleen kandidaten, bewijs en nesting; die bouwen we hier met de hand, zodat de test
precies één regel raakt. Regel 4 leest de zinsontleding en draait daarom op het echte spaCy-model (anders overgeslagen).
"""
from __future__ import annotations

import json

import pytest
from bronmodel import CorpusMap, Span, tekst_hash

from agent.config import Settings
from agent.jas_pipeline import relaties as R
from agent.jas_pipeline.fusie import Fusie, relaties as nesting
from agent.jas_pipeline.kandidaten import Candidate, Evidence, label_kandidaten
from agent.jas_pipeline.keten import analyseer
from agent.jas_pipeline.taal import NullProvider, SpacyProvider
from agent.jas_relaties import toegestaan
from eval.onderzoek_invordering import KeuzeFake

IRI = "urn:test:lid:1"
AR, VW, OP, RB, RF = "Afleidingsregel", "Voorwaarde", "Operator", "Rechtsbetrekking", "Rechtsfeit"
VAR, PAR, TIJD, RS, RO = ("Variabele en variabelewaarde", "Parameter en parameterwaarde", "Tijdsaanduiding",
                          "Rechtssubject", "Rechtsobject")


@pytest.fixture(scope="module")
def parser():
    p = SpacyProvider("nl_core_news_md")
    if p.analyseer("x").gedegradeerd:
        pytest.skip("nl_core_news_md niet geïnstalleerd (uv sync --extra nlp)")
    return p


class Zin:
    """Eén bepaling met met de hand gekozen markeringen: `markeer(fragment, klasse, …)` maakt kandidaat én voorstel."""

    def __init__(self, tekst: str, analyse=None):
        self.tekst, self.analyse = tekst, analyse
        self.kandidaten: dict[str, Candidate] = {}
        self.voorstellen: list[dict] = []

    def span(self, fragment: str, nde: int = 1) -> Span:
        start = -1
        for _ in range(nde):
            start = self.tekst.index(fragment, start + 1)
        return Span(IRI, start, start + len(fragment), fragment, tekst_hash(self.tekst))

    def markeer(self, fragment: str, klasse: str, subtype: str = "", *, nde: int = 1, code: str = "TEST",
                detail: str = "") -> dict:
        span = self.span(fragment, nde)
        k = self.kandidaten.get(fragment) or Candidate.maak(span, [klasse], [Evidence(detector="test", code=code,
                                                                                       detail=detail)])
        self.kandidaten[fragment] = k
        v = {"id": f"{klasse[:3]}:{fragment}", "klasse": klasse, "jas_subtype": subtype, "tekst": fragment,
             "ankers": [span.anker()], "trace": {"kandidaat": {"id": k.id}}}
        self.voorstellen.append(v)
        return v

    def aantal(self, regel: str, uitkomst: str, invoer: str) -> str:
        """Het bewijs dat de functiedetector bij 'zoveel … als …' geeft: de spans van uitkomst en invoer."""
        def s(fragment):
            sp = self.span(fragment)
            return {"start": sp.start, "eind": sp.eind, "tekst": fragment}
        return json.dumps({"uitkomst": s(uitkomst), "invoer": s(invoer)}, sort_keys=True)

    def voorstel(self, verwijzingen: list[dict] | None = None) -> list[dict]:
        ks = label_kandidaten(list(self.kandidaten.values()))
        fusie = Fusie(kandidaten=ks, relaties=nesting(ks))
        return R.stel_voor(self.voorstellen, fusie, {IRI: self.analyse},
                           verwijzingen={IRI: verwijzingen} if verwijzingen else None, teksten={IRI: self.tekst})


def kort(relaties: list[dict]) -> set[tuple]:
    """(type, tekst van, tekst naar, volgorde)."""
    return {(r["type"], r["van_ankers"][0]["tekst"], r.get("naar_bron") or r["naar_ankers"][0]["tekst"], r["volgorde"])
            for r in relaties}


# --- 1. uitvoer en invoer uit de functiedetector -------------------------------------------------------------------

AANTAL = "Er worden zoveel termijnen in rekening gebracht als er volle maanden overblijven."
AR_SPAN = "zoveel termijnen in rekening gebracht als er volle maanden overblijven"
UITKOMST, INVOER = "termijnen in rekening gebracht", "er volle maanden overblijven"


def _aantal(code="CALCULATION_QUANTITY") -> Zin:
    z = Zin(AANTAL)
    z.markeer(AR_SPAN, AR, code=code, detail=z.aantal(AR_SPAN, UITKOMST, INVOER) if code == "CALCULATION_QUANTITY" else "")
    return z


def uitvoer_positief():
    z = _aantal()
    z.markeer("zoveel termijnen", VAR)
    z.markeer("volle maanden", VAR)
    assert ("uitvoer", AR_SPAN, "zoveel termijnen", None) in kort(z.voorstel())


def uitvoer_negatief():
    # Zonder het bewijs van de functiedetector geen uitvoer; en een rechtsbetrekking is geen uitvoer (catalogus).
    z = _aantal(code="CALCULATION_PASSIVE")
    z.markeer("zoveel termijnen", VAR)
    assert not z.voorstel()
    z = _aantal()
    z.markeer("termijnen in rekening gebracht", RB)
    assert not [r for r in z.voorstel() if r["type"] == "uitvoer"]


def uitvoer_rand():
    # Geneste markeringen zijn geen twijfel: de binnenste raakt de span het scherpst. Een markering buiten de regel
    # telt niet, ook al overlapt ze de span.
    z = _aantal()
    z.markeer("zoveel termijnen", VAR)
    z.markeer("termijnen", VAR)
    z.markeer("Er worden zoveel termijnen", RO)
    assert {r[2] for r in kort(z.voorstel()) if r[0] == "uitvoer"} == {"termijnen"}


def uitvoer_overlap():
    # Twee markeringen naast elkaar op de uitkomst: twijfel, dus geen uitvoer. Een markering over uitkomst én invoer
    # hoort bij geen van beide.
    z = _aantal()
    z.markeer("zoveel termijnen", VAR)
    z.markeer("rekening", RO)
    z.markeer("gebracht als er volle", VAR)
    assert not [r for r in z.voorstel() if r["type"] in ("uitvoer", "invoer")]


def invoer_positief():
    z = _aantal()
    z.markeer("volle maanden", VAR)
    assert kort(z.voorstel()) == {("invoer", "volle maanden", AR_SPAN, 1)}


def invoer_negatief():
    # Een operator is geen invoer (catalogus); een markering op de uitkomst evenmin.
    z = _aantal()
    z.markeer("overblijven", OP)
    z.markeer("termijnen", VAR)
    assert not [r for r in z.voorstel() if r["type"] == "invoer"]


def invoer_rand():
    # De bijzin eromheen telt niet naast de variabele erbinnen; 'als' grenst aan de invoer zonder hem te overlappen.
    z = _aantal()
    z.markeer("als er volle maanden overblijven", VW)
    z.markeer("volle maanden", VAR)
    z.markeer("gebracht als", VAR)
    assert {r[1] for r in kort(z.voorstel()) if r[0] == "invoer"} == {"volle maanden"}


def invoer_overlap():
    # Twee markeringen naast elkaar op de invoer zijn twee invoeren, in de volgorde van de tekst (L-2-2).
    z = _aantal()
    z.markeer("er", VAR, nde=2)
    z.markeer("volle maanden", VAR)
    gevonden = {r for r in kort(z.voorstel()) if r[0] == "invoer"}
    assert gevonden == {("invoer", "er", AR_SPAN, 1), ("invoer", "volle maanden", AR_SPAN, 2)}


# --- 2. waarde -----------------------------------------------------------------------------------------------------

TERMIJN = "De aanvraag wordt binnen 48 uur behandeld tegen een inkomen van 30.000 euro."


def waarde_positief():
    z = Zin(TERMIJN)
    z.markeer("binnen 48 uur", TIJD, "verbijzondert parameter")
    z.markeer("48", PAR, "parameterwaarde")
    z.markeer("een inkomen van 30.000 euro", VAR, "variabele")
    z.markeer("30.000 euro", VAR, "variabelewaarde")
    assert kort(z.voorstel()) == {("waarde", "48", "binnen 48 uur", None),
                                  ("waarde", "30.000 euro", "een inkomen van 30.000 euro", None)}


def waarde_negatief():
    # Zonder het subtype dat het verband draagt geen waarde: een kale tijdsaanduiding, een getal zonder subtype, of een
    # variabelewaarde in een parameter.
    z = Zin(TERMIJN)
    z.markeer("binnen 48 uur", TIJD)
    z.markeer("48", PAR, "parameterwaarde")
    z.markeer("een inkomen van 30.000 euro", PAR, "parameter")
    z.markeer("30.000 euro", VAR, "variabelewaarde")
    assert not z.voorstel()
    z = Zin(TERMIJN)
    z.markeer("binnen 48 uur", TIJD, "verbijzondert parameter")
    z.markeer("48", PAR)
    assert not z.voorstel()


def waarde_rand():
    # Twee tijdsaanduidingen om hetzelfde getal: alleen de binnenste is de grootheid.
    z = Zin(TERMIJN)
    z.markeer("binnen 48 uur", TIJD, "verbijzondert parameter")
    z.markeer("48 uur", TIJD, "verbijzondert parameter")
    z.markeer("48", PAR, "parameterwaarde")
    assert kort(z.voorstel()) == {("waarde", "48", "48 uur", None)}


def waarde_overlap():
    # Twee even kleine ouders (dezelfde span, twee klassen): twijfel, geen voorstel.
    z = Zin(TERMIJN)
    z.markeer("48 uur", TIJD, "verbijzondert parameter")
    z.markeer("48 uur", PAR, "parameter")
    z.markeer("48", PAR, "parameterwaarde")
    assert not z.voorstel()


# --- 3. operator en operanden --------------------------------------------------------------------------------------

DREMPEL = "Indien het inkomen meer bedraagt dan de drempel, is de aanvrager een bijdrage verschuldigd."
VOORW = "Indien het inkomen meer bedraagt dan de drempel"


def _drempel() -> Zin:
    z = Zin(DREMPEL)
    z.markeer(VOORW, VW)
    z.markeer("meer bedraagt dan", OP)
    return z


def operator_in_positief():
    assert ("operator_in", "meer bedraagt dan", VOORW, None) in kort(_drempel().voorstel())


def operator_in_negatief():
    # Een operator in een rechtsbetrekking krijgt geen ouder, en dus ook geen operanden.
    z = Zin(DREMPEL)
    z.markeer(DREMPEL, RB)
    z.markeer("meer bedraagt dan", OP)
    z.markeer("het inkomen", VAR)
    assert not z.voorstel()


def operator_in_rand():
    # Een voorwaarde binnen een afleidingsregel: de binnenste ouder gebruikt de operator.
    z = _drempel()
    z.markeer(DREMPEL.rstrip("."), AR)
    assert {r for r in kort(z.voorstel()) if r[0] == "operator_in"} == {("operator_in", "meer bedraagt dan", VOORW, None)}


def operator_in_overlap():
    # Dezelfde span als voorwaarde én als afleidingsregel: welke ouder? Twijfel, geen voorstel.
    z = _drempel()
    z.markeer(VOORW, AR)
    z.markeer("het inkomen", VAR)
    assert not z.voorstel()


def operand_positief():
    z = _drempel()
    z.markeer("het inkomen", VAR)
    z.markeer("de drempel", PAR, "parameter")
    assert {r for r in kort(z.voorstel()) if r[0] == "operand"} == {
        ("operand", "het inkomen", "meer bedraagt dan", 1), ("operand", "de drempel", "meer bedraagt dan", 2)}


def operand_negatief():
    # Een brondefinitie is geen operand (catalogus); wat buiten de voorwaarde staat evenmin.
    z = _drempel()
    z.markeer("de drempel", "Brondefinitie")
    z.markeer("de aanvrager", RS)
    assert not [r for r in z.voorstel() if r["type"] == "operand"]


def operand_rand():
    # Van twee markeringen die even dicht bij de operator eindigen telt de volle groep.
    z = _drempel()
    z.markeer("het inkomen", VAR)
    z.markeer("inkomen", VAR)
    assert {r for r in kort(z.voorstel()) if r[0] == "operand"} == {("operand", "het inkomen", "meer bedraagt dan", 1)}


def test_bij_een_tijdoperator_is_de_tijdsaanduiding_de_operand():
    """Hermeting 30 nov 2026 (Iw 9 lid 5): 'telkens een maand' (een variabele) en 'een maand' (de duur) eindigen allebei
    vlak vóór 'later'; de operand van een tijdoperator is de tijdsaanduiding, en die is dan ook de invoer."""
    tekst = "De eerste termijn vervalt na de dagtekening en elk van de volgende termijnen telkens een maand later."
    regel = tekst.rstrip(".")
    z = Zin(tekst)
    z.markeer(regel, AR)
    z.markeer("telkens een maand", VAR)
    z.markeer("een maand", TIJD, "verbijzondert parameter")
    z.markeer("later", OP)
    rel = kort(z.voorstel())
    assert ("operand", "een maand", "later", 1) in rel and ("operand", "telkens een maand", "later", 1) not in rel
    assert ("invoer", "een maand", regel, 1) in rel


def operand_overlap():
    # Twee operatoren: de korting staat tussen beide en is van allebei operand; het inkomen alleen van de eerste,
    # want er staat een operator tussen hem en de tweede.
    tekst = "Indien het inkomen verminderd met de korting meer bedraagt dan de drempel, is een bijdrage verschuldigd."
    z = Zin(tekst)
    z.markeer("Indien het inkomen verminderd met de korting meer bedraagt dan de drempel", VW)
    for fragment, klasse in (("verminderd met", OP), ("meer bedraagt dan", OP), ("het inkomen", VAR),
                             ("de korting", VAR), ("de drempel", PAR)):
        z.markeer(fragment, klasse)
    assert {r for r in kort(z.voorstel()) if r[0] == "operand"} == {
        ("operand", "het inkomen", "verminderd met", 1), ("operand", "de korting", "verminderd met", 2),
        ("operand", "de korting", "meer bedraagt dan", 1), ("operand", "de drempel", "meer bedraagt dan", 2)}


# --- 4. voorwaarde -------------------------------------------------------------------------------------------------

VERGUNNING = "De gemeente verleent een vergunning, indien de aanvrager een verklaring overlegt."


def voorwaarde_positief(parser):
    z = Zin(VERGUNNING, parser.analyseer(VERGUNNING))
    z.markeer("De gemeente verleent een vergunning", RB)
    z.markeer("indien de aanvrager een verklaring overlegt", VW)
    r, = z.voorstel()
    assert kort([r]) == {("voorwaarde", "De gemeente verleent een vergunning",
                          "indien de aanvrager een verklaring overlegt", None)}
    assert r["spoor"]["detail"]["ud_pad"] == "advcl+mark→root" and r["spoor"]["detail"]["predicaat"] == "verleent"


def voorwaarde_negatief(parser):
    # Een redengevende bijzin is geen voorwaarde-aanhechting; zonder zinsontleding komt er niets.
    tekst = "De gemeente verleent een vergunning, omdat de aanvrager een verklaring overlegt."
    z = Zin(tekst, parser.analyseer(tekst))
    z.markeer("De gemeente verleent een vergunning", RB)
    z.markeer("omdat de aanvrager een verklaring overlegt", VW)
    assert not z.voorstel()
    z = Zin(VERGUNNING, NullProvider().analyseer(VERGUNNING))
    z.markeer("De gemeente verleent een vergunning", RB)
    z.markeer("indien de aanvrager een verklaring overlegt", VW)
    assert not z.voorstel()


def voorwaarde_rand(parser):
    # Het predicaat wordt gedragen door een rechtsfeit, niet door een rechtsbetrekking of regel: geen drager.
    z = Zin(VERGUNNING, parser.analyseer(VERGUNNING))
    z.markeer("De gemeente verleent een vergunning", RF)
    z.markeer("indien de aanvrager een verklaring overlegt", VW)
    assert not z.voorstel()


def voorwaarde_overlap(parser):
    # Een rechtsbetrekking en een afleidingsregel om hetzelfde predicaat: de bepaling draagt beide (M-2-1, L-2-2), en
    # de voorwaarde geldt voor allebei. Twee rechtsbetrekkingen erom blijven twijfel: geen voorstel.
    z = Zin(VERGUNNING, parser.analyseer(VERGUNNING))
    z.markeer("De gemeente verleent een vergunning", RB)
    z.markeer(VERGUNNING.rstrip("."), AR)
    z.markeer("indien de aanvrager een verklaring overlegt", VW)
    rs = [r for r in z.voorstel() if r["type"] == "voorwaarde"]
    assert {r["van_ankers"][0]["tekst"] for r in rs} == {"De gemeente verleent een vergunning", VERGUNNING.rstrip(".")}
    assert all(r["spoor"]["detail"]["twee_dragers"] for r in rs)
    z = Zin(VERGUNNING, parser.analyseer(VERGUNNING))
    z.markeer("De gemeente verleent een vergunning", RB)
    z.markeer(VERGUNNING.rstrip("."), RB)
    z.markeer("indien de aanvrager een verklaring overlegt", VW)
    assert not [r for r in z.voorstel() if r["type"] == "voorwaarde"]


# --- 5–7. rollen en voorwerp -----------------------------------------------------------------------------------------

def _rb(parser, tekst: str, klasse: str = RB) -> Zin:
    z = Zin(tekst, parser.analyseer(tekst))
    z.markeer(tekst.rstrip("."), klasse)
    return z


def _rollen(z: Zin, *types: str) -> set[tuple]:
    return {r for r in kort(z.voorstel()) if r[0] in types}


ROLLEN = ("rechthebbende", "plichthebbende", "verricht")


def rol_onderwerp_positief(parser):
    z = _rb(parser, "De ontvanger kan de aanslag verminderen.")
    z.markeer("De ontvanger", RS)
    assert _rollen(z, *ROLLEN) == {("rechthebbende", "De ontvanger", "De ontvanger kan de aanslag verminderen", None)}
    z = _rb(parser, "De ontvanger moet de aanslag verminderen.")
    z.markeer("De ontvanger", RS)
    assert {r[0] for r in _rollen(z, *ROLLEN)} == {"plichthebbende"}


def rol_onderwerp_negatief(parser):
    # Geen bevoegdheid en geen plicht in de zin: welke rol het onderwerp heeft, zegt de tekst niet. Ook zonder ontleding niets.
    z = _rb(parser, "De ontvanger vermindert de aanslag.")
    z.markeer("De ontvanger", RS)
    assert not _rollen(z, *ROLLEN)
    tekst = "De ontvanger kan de aanslag verminderen."
    z = Zin(tekst, NullProvider().analyseer(tekst))
    z.markeer(tekst.rstrip("."), RB)
    z.markeer("De ontvanger", RS)
    assert not z.voorstel()


def rol_onderwerp_rand(parser):
    # Een rechtsfeit: het onderwerp verricht het.
    z = _rb(parser, "De belastingschuldige betaalt de aanslag.", RF)
    z.markeer("De belastingschuldige", RS)
    assert _rollen(z, *ROLLEN) == {("verricht", "De belastingschuldige", "De belastingschuldige betaalt de aanslag", None)}


def rol_onderwerp_overlap(parser):
    # Het onderwerp van een voorwaarde binnen de betrekking is niet het onderwerp van de betrekking.
    tekst = "Indien de inspecteur dat vraagt, moet de belastingschuldige de aangifte doen."
    z = _rb(parser, tekst)
    z.markeer("Indien de inspecteur dat vraagt", VW)
    z.markeer("de inspecteur", RS)
    z.markeer("de belastingschuldige", RS)
    assert _rollen(z, *ROLLEN) == {("plichthebbende", "de belastingschuldige", tekst.rstrip("."), None)}


def rol_voorzetsel_positief(parser):
    tekst = "De belastingschuldige moet de aanslag betalen aan de ontvanger."
    z = _rb(parser, tekst)
    z.markeer("De belastingschuldige", RS)
    z.markeer("de ontvanger", RS)
    assert ("rechthebbende", "de ontvanger", tekst.rstrip("."), None) in _rollen(z, *ROLLEN)


def rol_voorzetsel_negatief(parser):
    # Zonder modaliteit is "aan" geen tegenpartij van een recht of plicht.
    z = _rb(parser, "De belastingschuldige betaalt de aanslag aan de ontvanger.")
    z.markeer("de ontvanger", RS)
    assert not _rollen(z, *ROLLEN)


def rol_voorzetsel_rand(parser):
    # Op verzoek van iemand een plicht: die iemand kan haar inroepen, en is rechthebbende.
    tekst = "Op verzoek van de belastingschuldige is de ontvanger verplicht te verrekenen."
    z = _rb(parser, tekst)
    z.markeer("de belastingschuldige", RS)
    z.markeer("de ontvanger", RS)
    assert _rollen(z, *ROLLEN) == {("rechthebbende", "de belastingschuldige", tekst.rstrip("."), None),
                                   ("plichthebbende", "de ontvanger", tekst.rstrip("."), None)}


def rol_voorzetsel_overlap(parser):
    # Bij een heffing noemt "van" de plichtige; bij een gewone zin zonder heffing niet.
    tekst = "Het winstaandeel wordt geheven van de houder."
    z = _rb(parser, tekst)
    z.markeer("de houder", RS)
    assert _rollen(z, *ROLLEN) == {("plichthebbende", "de houder", tekst.rstrip("."), None)}
    z = _rb(parser, "Het bericht wordt verstuurd van de houder.")
    z.markeer("de houder", RS)
    assert not _rollen(z, *ROLLEN)


def voorwerp_zinsdeel_positief(parser):
    tekst = "De ontvanger kan de aanslag verminderen."
    z = _rb(parser, tekst)
    z.markeer("de aanslag", RO)
    assert _rollen(z, "voorwerp") == {("voorwerp", tekst.rstrip("."), "de aanslag", None)}


def voorwerp_zinsdeel_negatief(parser):
    # Een rechtsobject in een voorzetselgroep is geen voorwerp.
    z = _rb(parser, "De ontvanger kan bij de aanslag een korting verlenen.")
    z.markeer("de aanslag", RO)
    assert not _rollen(z, "voorwerp")


def voorwerp_zinsdeel_rand(parser):
    # Een lijdende zin: het onderwerp is het voorwerp; de voorzetselgroep niet.
    tekst = "De belasting wordt geheven bij wege van aanslag."
    z = _rb(parser, tekst)
    z.markeer("De belasting", RO)
    z.markeer("aanslag", RO)
    assert _rollen(z, "voorwerp") == {("voorwerp", tekst.rstrip("."), "De belasting", None)}


def voorwerp_zinsdeel_overlap(parser):
    # Twee geneste rechtsobjecten: het kleinste dat het lijdend voorwerp draagt, niet de naamwoordgroep erin.
    tekst = "De ontvanger kan het bedrag van de aanslag verminderen."
    z = _rb(parser, tekst)
    z.markeer("het bedrag van de aanslag", RO)
    z.markeer("de aanslag", RO)
    assert _rollen(z, "voorwerp") == {("voorwerp", tekst.rstrip("."), "het bedrag van de aanslag", None)}


# --- 1b. kenmerk binnen de invoer (L-2-2) ------------------------------------------------------------------------------

DAGTEKENING = "De termijn vervalt in zoveel delen als er dagen na de dagtekening van het aanslagbiljet zijn."
DT_SPAN = "zoveel delen als er dagen na de dagtekening van het aanslagbiljet zijn"
DT_INVOER = "er dagen na de dagtekening van het aanslagbiljet zijn"


def _dagtekening() -> Zin:
    z = Zin(DAGTEKENING)
    z.markeer(DT_SPAN, AR, code="CALCULATION_QUANTITY", detail=z.aantal(DT_SPAN, "delen", DT_INVOER))
    return z


def kenmerk_positief():
    # De variabele is de invoer, het rechtsobject erin niet: dat krijgt een kenmerk ("geen waarde, weg").
    z = _dagtekening()
    z.markeer("de dagtekening van het aanslagbiljet", VAR)
    z.markeer("het aanslagbiljet", RO)
    assert {r for r in kort(z.voorstel()) if r[0] in ("invoer", "kenmerk")} == {
        ("invoer", "de dagtekening van het aanslagbiljet", DT_SPAN, 1),
        ("kenmerk", "de dagtekening van het aanslagbiljet", "het aanslagbiljet", None)}


def kenmerk_negatief():
    # Een rechtsobject dat alleen staat, blijft invoer: er is geen waarde om het kenmerk van te zijn.
    z = _dagtekening()
    z.markeer("het aanslagbiljet", RO)
    assert kort(z.voorstel()) == {("invoer", "het aanslagbiljet", DT_SPAN, 1)}


def kenmerk_rand():
    # Een tijdsaanduiding is ook een waarde en dus de invoer, maar de catalogus kent alleen een variabele als kenmerk.
    z = _dagtekening()
    z.markeer("de dagtekening van het aanslagbiljet", TIJD)
    z.markeer("het aanslagbiljet", RO)
    assert kort(z.voorstel()) == {("invoer", "de dagtekening van het aanslagbiljet", DT_SPAN, 1)}


def kenmerk_overlap():
    # Twee waarden naast elkaar zijn twee invoeren op volgorde; het object hoort bij de variabele waar het in staat.
    z = _dagtekening()
    z.markeer("dagen", VAR)
    z.markeer("de dagtekening van het aanslagbiljet", VAR)
    z.markeer("het aanslagbiljet", RO)
    assert {r for r in kort(z.voorstel()) if r[0] in ("invoer", "kenmerk")} == {
        ("invoer", "dagen", DT_SPAN, 1), ("invoer", "de dagtekening van het aanslagbiljet", DT_SPAN, 2),
        ("kenmerk", "de dagtekening van het aanslagbiljet", "het aanslagbiljet", None)}


# --- 8. uitzondering en toepassing naar een hele bepaling (M-1-1) -----------------------------------------------------

LID1 = "urn:bwb:BWBR0000001:artikel:9:lid:1"
AFWIJKING = "In afwijking van het eerste lid is de aanslag invorderbaar in termijnen."
EERSTE_LID = [{"anker": "het eerste lid", "naar": LID1}]


def uitzondering_positief():
    z = Zin(AFWIJKING)
    z.markeer(AFWIJKING.rstrip("."), RB)
    assert kort(z.voorstel(EERSTE_LID)) == {("uitzondering_op", AFWIJKING.rstrip("."), LID1, None)}


def uitzondering_negatief():
    # Zonder verwijzing uit de graaf geen doel; een anker ver van de formule hoort er niet bij.
    z = Zin(AFWIJKING)
    z.markeer(AFWIJKING.rstrip("."), RB)
    assert not [r for r in z.voorstel() if r["type"] == "uitzondering_op"]
    tekst = "In afwijking van de regels die hierna volgen en die gelden voor alle aanslagen, geldt het eerste lid."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RB)
    assert not [r for r in z.voorstel(EERSTE_LID) if r["type"] == "uitzondering_op"]


def uitzondering_rand():
    # De kleinste drager om de formule: een voorwaarde binnen de rechtsbetrekking.
    tekst = "Indien in afwijking in zoverre van het eerste lid wordt betaald, vervalt de aanslag."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RB)
    z.markeer("Indien in afwijking in zoverre van het eerste lid wordt betaald", VW)
    assert {r for r in kort(z.voorstel(EERSTE_LID)) if r[0] == "uitzondering_op"} == {
        ("uitzondering_op", "Indien in afwijking in zoverre van het eerste lid wordt betaald", LID1, None)}


def uitzondering_overlap():
    # Twee dragers op precies dezelfde span: welke? Twijfel, geen voorstel.
    z = Zin(AFWIJKING)
    z.markeer(AFWIJKING.rstrip("."), RB)
    z.markeer(AFWIJKING.rstrip("."), AR)
    assert not [r for r in z.voorstel(EERSTE_LID) if r["type"] == "uitzondering_op"]


TOEPASSING = "Indien de toepassing niet leidt tot meer dan één termijn, vindt het eerste lid toepassing."
TOEP_AR = "vindt het eerste lid toepassing"


def _toepassing(code="CALCULATION_APPLICABILITY", klasse=AR) -> Zin:
    z = Zin(TOEPASSING)
    regel = z.span("het eerste lid")
    detail = json.dumps({"toepasselijke_regel": {"start": regel.start, "eind": regel.eind, "tekst": "het eerste lid"}})
    z.markeer(TOEP_AR, klasse, code=code, detail=detail)
    return z


def toepassing_positief():
    assert kort(_toepassing().voorstel(EERSTE_LID)) == {("toepassing", TOEP_AR, LID1, None)}


def toepassing_negatief():
    # Een ander bewijs dan de toepassingskeuze, of een verwijzing buiten de regel: geen voorstel.
    assert not _toepassing(code="CALCULATION_PASSIVE").voorstel(EERSTE_LID)
    assert not _toepassing().voorstel([{"anker": "artikel 4", "naar": LID1}])


def toepassing_rand():
    # Alleen een afleidingsregel kiest een regel (catalogus: van Afleidingsregel).
    assert not [r for r in _toepassing(klasse=RB).voorstel(EERSTE_LID) if r["type"] == "toepassing"]


def toepassing_overlap():
    # Twee verwijzingen in de bepaling: die in de span van de regel telt.
    lid2 = "urn:bwb:BWBR0000001:artikel:9:lid:2"
    gevonden = kort(_toepassing().voorstel([{"anker": "termijn", "naar": lid2}, *EERSTE_LID]))
    assert gevonden == {("toepassing", TOEP_AR, LID1, None)}


# --- 9. tijd uit de nesting ----------------------------------------------------------------------------------------

BEHANDELING = "De aanvraag wordt binnen 48 uur behandeld door de inspecteur."


def tijd_positief():
    z = Zin(BEHANDELING)
    z.markeer(BEHANDELING.rstrip("."), RB)
    z.markeer("binnen 48 uur", TIJD)
    assert ("tijd", BEHANDELING.rstrip("."), "binnen 48 uur", None) in kort(z.voorstel())


def tijd_negatief():
    # Een tijdsaanduiding buiten elke rechtsbetrekking, en een die al operand is van een operator in de regel.
    z = Zin(BEHANDELING)
    z.markeer("binnen 48 uur", TIJD)
    assert not z.voorstel()
    tekst = "Indien de dag later valt dan 1 april, is de rente verschuldigd."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RB)
    z.markeer("Indien de dag later valt dan 1 april", VW)
    z.markeer("later valt dan", OP)
    z.markeer("1 april", TIJD)
    assert not [r for r in z.voorstel() if r["type"] == "tijd"]


def tijd_rand():
    # Een tijdsaanduiding in een tijdsaanduiding: alleen de buitenste.
    z = Zin(BEHANDELING)
    z.markeer(BEHANDELING.rstrip("."), RB)
    z.markeer("binnen 48 uur", TIJD)
    z.markeer("48 uur", TIJD)
    assert {r for r in kort(z.voorstel()) if r[0] == "tijd"} == {("tijd", BEHANDELING.rstrip("."), "binnen 48 uur", None)}


def tijd_overlap():
    # In een voorwaarde binnen de rechtsbetrekking: de rechtsbetrekking is de ouder (een voorwaarde heeft geen tijd).
    tekst = "Indien binnen 48 uur geen bericht komt, vervalt de aanvraag."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RB)
    z.markeer("Indien binnen 48 uur geen bericht komt", VW)
    z.markeer("binnen 48 uur", TIJD)
    assert {r for r in kort(z.voorstel()) if r[0] == "tijd"} == {("tijd", tekst.rstrip("."), "binnen 48 uur", None)}


# --- invoer via de operator (v11, hermeting 30 nov 2026) ------------------------------------------------------------

VERVAL = "De eerste termijn vervalt één maand na de dagtekening van het besluit."
VERVAL_REGEL = VERVAL.rstrip(".")


def _verval(code="DATE_ASSIGNMENT") -> Zin:
    """Een datumregel zoals de functiedetector hem geeft: zonder invoerspan in het bewijs."""
    z = Zin(VERVAL)
    z.markeer(VERVAL_REGEL, AR, code=code, detail="één maand na de dagtekening van het besluit")
    z.markeer("één maand", TIJD, "verbijzondert parameter")
    z.markeer("na", OP)
    z.markeer("de dagtekening van het besluit", TIJD)
    return z


def invoer_operand_positief():
    # Het moment eerst, dan de duur (een tijdoperator), zoals in de skill (voorbeeld 1).
    assert {r for r in kort(_verval().voorstel()) if r[0] == "invoer"} == {
        ("invoer", "de dagtekening van het besluit", VERVAL_REGEL, 1), ("invoer", "één maand", VERVAL_REGEL, 2)}


def invoer_operand_negatief():
    # Een rechtsobject als operand is geen waarde, ook niet in een voorwaarde: geen invoer.
    tekst = "Indien de aanslag meer bedraagt dan de drempel, vervalt de toeslag."
    z = Zin(tekst)
    z.markeer("Indien de aanslag meer bedraagt dan de drempel", VW)
    z.markeer("de aanslag", RO)
    z.markeer("meer bedraagt dan", OP)
    z.markeer("de drempel", PAR, "parameter")
    assert {r for r in kort(z.voorstel()) if r[0] == "invoer"} == {
        ("invoer", "de drempel", "Indien de aanslag meer bedraagt dan de drempel", 1)}


def test_wat_een_voorwaarde_vergelijkt_is_haar_invoer():
    """Skill relaties.md: een voorwaarde vergelijkt operanden, en wat zij vergelijkt is haar invoer (M04 H2:62). Zo heeft
    het diagram 'wat zij toetst' (§Wanneer is een diagram sluitend). Woordvolgorde: links eerst."""
    tekst = "Indien het inkomen meer bedraagt dan de drempel, vervalt de toeslag."
    z = Zin(tekst)
    vw = "Indien het inkomen meer bedraagt dan de drempel"
    z.markeer(vw, VW)
    z.markeer("het inkomen", VAR)
    z.markeer("meer bedraagt dan", OP)
    z.markeer("de drempel", PAR, "parameter")
    assert {r for r in kort(z.voorstel()) if r[0] == "invoer"} == {("invoer", "het inkomen", vw, 1), ("invoer", "de drempel", vw, 2)}


def test_een_lange_naamwoordelijke_zin_die_de_ontleding_verkeerd_ophangt_houdt_haar_voorwerp(parser):
    """Iw 1990 art. 9 lid 5 (30 nov 2026): spaCy maakt 'aanslag' onderwerp van de bijzin aan het eind, met het
    koppelwerkwoord eronder. Het ene zelfstandig naamwoord met het koppelwerkwoord is dan het onderwerp van de
    naamwoordelijke zin, dus het voorwerp, met wat daarmee is nevengeschikt (skill relaties.md: een rechtsbetrekking
    heeft altijd een voorwerp)."""
    tekst = ("In afwijking van het eerste lid is een voorlopige aanslag in de inkomstenbelasting of in de "
             "vennootschapsbelasting en een voorlopige conserverende aanslag in de inkomstenbelasting, waarvan het "
             "aanslagbiljet een dagtekening heeft die ligt in het jaar waarover deze is vastgesteld, invorderbaar in zoveel "
             "gelijke termijnen als er na de maand, die in de dagtekening van het aanslagbiljet is vermeld, nog maanden van "
             "het jaar overblijven.")
    z = _rb(parser, tekst)
    z.markeer("een voorlopige aanslag", RO)
    z.markeer("een voorlopige conserverende aanslag", RO)
    assert {r[2] for r in _rollen(z, "voorwerp")} == {"een voorlopige aanslag", "een voorlopige conserverende aanslag"}


def invoer_operand_rand():
    # Gaf de functiedetector al invoer, dan komt de operand er niet nog eens bij, en de rest volgt die nummering.
    z = Zin(VERVAL)
    tijdstip = z.span("de dagtekening van het besluit")
    z.markeer(VERVAL_REGEL, AR, code="DATE_ASSIGNMENT", detail=json.dumps(
        {"invoer": {"start": tijdstip.start, "eind": tijdstip.eind, "tekst": tijdstip.tekst}}))
    z.markeer("één maand", TIJD, "verbijzondert parameter")
    z.markeer("na", OP)
    z.markeer("de dagtekening van het besluit", TIJD)
    rel = kort(z.voorstel())
    assert {r for r in rel if r[0] == "invoer"} == {
        ("invoer", "de dagtekening van het besluit", VERVAL_REGEL, 1), ("invoer", "één maand", VERVAL_REGEL, 2)}


def invoer_operand_overlap():
    # Een rekenkundige operator houdt de woordvolgorde; een rechtsobject als operand is geen invoer (geen waarde).
    tekst = "Het loon is het inkomen verminderd met de aftrek van de werkgever."
    regel = tekst.rstrip(".")
    z = Zin(tekst)
    z.markeer(regel, AR)
    z.markeer("het inkomen", VAR)
    z.markeer("verminderd met", OP)
    z.markeer("de aftrek", VAR)
    rel = kort(z.voorstel())
    assert {r for r in rel if r[0] == "invoer"} == {("invoer", "het inkomen", regel, 1), ("invoer", "de aftrek", regel, 2)}


# --- 10. kenmerk van een object (v13, bevinding eigenaar bij Iw 9 lid 1, 30 nov 2026) ------------------------------

BEGIN = "De termijn begint op de dagtekening van het aanslagbiljet."


def kenmerk_van_positief():
    # Een variabele met het object erachter: kenmerk van dat object.
    z = Zin(BEGIN)
    z.markeer("de dagtekening", VAR)
    z.markeer("het aanslagbiljet", RO)
    assert kort(z.voorstel()) == {("kenmerk", "de dagtekening", "het aanslagbiljet", None)}


def kenmerk_van_negatief():
    # Een tijdsaanduiding zonder subtype is geen variabele (de catalogus), en zonder "van" geen eigenschap.
    z = Zin(BEGIN)
    z.markeer("de dagtekening", TIJD)
    z.markeer("het aanslagbiljet", RO)
    assert not z.voorstel()
    z = Zin("De dagtekening staat op het aanslagbiljet.")
    z.markeer("De dagtekening", VAR)
    z.markeer("het aanslagbiljet", RO)
    assert not z.voorstel()


def kenmerk_van_rand():
    # Een tijdsaanduiding die een variabele verbijzondert, met het object erin aan het eind.
    z = Zin(BEGIN)
    z.markeer("de dagtekening van het aanslagbiljet", TIJD, "verbijzondert variabele")
    z.markeer("het aanslagbiljet", RO)
    assert kort(z.voorstel()) == {("kenmerk", "de dagtekening van het aanslagbiljet", "het aanslagbiljet", None)}


def test_een_tijdsaanduiding_binnen_een_waarde_is_geen_tijd_van_de_uitspraak():
    """Nameting 30 nov 2026, Iw 9 lid 6: de maand en het jaar in de invoervariabele zijn geen tijd van de rechtsbetrekking."""
    tekst = "De aanslag is invorderbaar in zoveel termijnen als er nog maanden van het jaar overblijven."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RB)
    z.markeer("er nog maanden van het jaar overblijven", VAR)
    z.markeer("het jaar", TIJD)
    assert not [r for r in z.voorstel() if r["type"] == "tijd"]


def test_kenmerk_van_alleen_de_binnenste_eigenschap():
    """Nameting 30 nov 2026, Iw 9 lid 1: de termijn en de dagtekening eindigen allebei op 'van het aanslagbiljet'; alleen
    de dagtekening is het kenmerk."""
    z = Zin(VB1)
    z.markeer("zes weken na de dagtekening van het aanslagbiljet", TIJD, "verbijzondert variabele")
    z.markeer("de dagtekening van het aanslagbiljet", TIJD, "verbijzondert variabele")
    z.markeer("het aanslagbiljet", RO)
    assert {r for r in kort(z.voorstel()) if r[0] == "kenmerk"} == {
        ("kenmerk", "de dagtekening van het aanslagbiljet", "het aanslagbiljet", None)}


def kenmerk_van_overlap():
    # Binnen de invoer van een regel: het object is geen eigen invoer meer, wel het kenmerk van de dagtekening.
    tekst = "De termijn vervalt één maand na de dagtekening van het aanslagbiljet."
    regel = tekst.rstrip(".")
    z = Zin(tekst)
    tijdstip = z.span("de dagtekening van het aanslagbiljet")
    z.markeer(regel, AR, code="DATE_ASSIGNMENT", detail=json.dumps(
        {"invoer": {"start": tijdstip.start, "eind": tijdstip.eind, "tekst": tijdstip.tekst}}))
    z.markeer("de dagtekening", TIJD, "verbijzondert variabele")
    z.markeer("het aanslagbiljet", RO)
    rel = kort(z.voorstel())
    assert {r for r in rel if r[0] in ("invoer", "kenmerk")} == {
        ("invoer", "de dagtekening", regel, 1), ("kenmerk", "de dagtekening", "het aanslagbiljet", None)}


GEZEGDE = "Een belastingaanslag is invorderbaar."


def kenmerk_gezegde_positief(parser):
    z = Zin(GEZEGDE, parser.analyseer(GEZEGDE))
    z.markeer("Een belastingaanslag", RO)
    z.markeer("invorderbaar", VAR)
    assert kort(z.voorstel()) == {("kenmerk", "invorderbaar", "Een belastingaanslag", None)}


def kenmerk_gezegde_negatief(parser):
    # Geen koppelwerkwoord: een variabele als lijdend voorwerp is geen kenmerk van het onderwerp.
    tekst = "De ontvanger berekent de rente."
    z = Zin(tekst, parser.analyseer(tekst))
    z.markeer("De ontvanger", RS)
    z.markeer("de rente", VAR)
    assert not z.voorstel()


def kenmerk_gezegde_rand(parser):
    # Het onderwerp is een rechtssubject: ook dat kan een kenmerk dragen.
    tekst = "De belastingschuldige is aansprakelijk."
    z = Zin(tekst, parser.analyseer(tekst))
    z.markeer("De belastingschuldige", RS)
    z.markeer("aansprakelijk", VAR)
    assert kort(z.voorstel()) == {("kenmerk", "aansprakelijk", "De belastingschuldige", None)}


def kenmerk_gezegde_overlap(parser):
    # Een onderwerp dat geen object of subject is, levert niets; een tweede variabele ernaast niet ook.
    z = Zin(GEZEGDE, parser.analyseer(GEZEGDE))
    z.markeer("Een belastingaanslag", VAR)
    z.markeer("invorderbaar", VAR)
    assert not [r for r in z.voorstel() if r["type"] == "kenmerk"]



# --- 11. voorwaarde bij het antecedent (diagram sluitend, Iw 1990 art. 9 lid 7) ----------------------------------------

LID7 = ("In afwijking van het eerste lid is een voorlopige aanslag waarvan het aanslagbiljet een dagtekening heeft die "
        "ligt voor het jaar waarover deze is vastgesteld, invorderbaar in zoveel gelijke termijnen als er maanden van het "
        "jaar zijn.")
LID7_VW = "een voorlopige aanslag waarvan het aanslagbiljet een dagtekening heeft die ligt voor het jaar waarover deze is vastgesteld"


def voorwaarde_antecedent_positief():
    z = Zin(LID7)
    z.markeer(LID7_VW, VW)
    z.markeer("een voorlopige aanslag", RO)
    assert {r for r in kort(z.voorstel()) if r[0] == "voorwaarde"} == {("voorwaarde", "een voorlopige aanslag", LID7_VW, None)}


def voorwaarde_antecedent_negatief():
    # Geen betrekkelijk voornaamwoord na het rechtsobject: geen beperkende bijzin, geen relatie.
    tekst = "Indien de aanslag is vastgesteld, is zij invorderbaar."
    z = Zin(tekst)
    z.markeer("Indien de aanslag is vastgesteld", VW)
    z.markeer("de aanslag", RO)
    assert not [r for r in z.voorstel() if r["spoor"]["regel"] == R.REL_VOORWAARDE_ANTECEDENT]


def voorwaarde_antecedent_rand():
    # Een rechtsobject dat niet aan het begin van de voorwaarde staat, is niet haar antecedent.
    z = Zin(LID7)
    z.markeer(LID7_VW, VW)
    z.markeer("het aanslagbiljet", RO)
    assert not [r for r in z.voorstel() if r["spoor"]["regel"] == R.REL_VOORWAARDE_ANTECEDENT]


def voorwaarde_antecedent_overlap():
    # Twee rechtsobjecten op het begin ("een voorlopige aanslag" en "aanslag" erin): het grootste is het antecedent.
    z = Zin(LID7)
    z.markeer(LID7_VW, VW)
    z.markeer("een voorlopige aanslag", RO)
    z.markeer("een voorlopige", RO)
    assert {r[1] for r in kort(z.voorstel()) if r[0] == "voorwaarde"} == {"een voorlopige aanslag"}


def test_het_antecedent_blijft_het_voorwerp_van_de_rechtsbetrekking(parser):
    """Lid 7: de voorwaarde (een beperkende bijzin) begint met de aanslag. Die hoort bij de rechtsbetrekking als
    voorwerp, en de voorwaarde hangt aan haar (skill relaties.md §Wanneer is een diagram sluitend)."""
    z = _rb(parser, LID7)
    z.markeer(LID7_VW, VW)
    z.markeer("een voorlopige aanslag", RO)
    rel = kort(z.voorstel())
    assert ("voorwerp", LID7.rstrip("."), "een voorlopige aanslag", None) in rel
    assert ("voorwaarde", "een voorlopige aanslag", LID7_VW, None) in rel


# --- 12. de enige passende kandidaat (diagram sluitend, catalogus `verwacht`) ----------------------------------------

def _enig(z: Zin) -> set[tuple]:
    return {kort([r]).pop() for r in z.voorstel() if r["spoor"]["regel"] == R.REL_ENIGE_KANDIDAAT}


def enige_kandidaat_positief():
    # Eén rechtsobject in een rechtsfeit zonder zinsontleding: het voorwerp (geen parse nodig, de plek beslist). En de enige
    # waarde in een voorwaarde is wat zij toetst; de enige afleidingsregel om de voorwaarde heen is haar drager.
    tekst = "Bij overlijden vervalt de aanslag."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RF)
    z.markeer("de aanslag", RO)
    assert _enig(z) == {("voorwerp", tekst.rstrip("."), "de aanslag", None)}
    tekst = "Het bedrag is nihil indien het inkomen lager is."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), AR)
    z.markeer("indien het inkomen lager is", VW)
    z.markeer("het inkomen", VAR, "variabele")
    rel = _enig(z)
    assert ("voorwaarde", tekst.rstrip("."), "indien het inkomen lager is", None) in rel
    assert ("invoer", "het inkomen", "indien het inkomen lager is", 1) in rel


def enige_kandidaat_negatief():
    # Twee rechtsobjecten: twijfel, geen voorwerp. Een rechtsobject in een voorwaarde binnen het rechtsfeit telt niet.
    tekst = "Bij overlijden vervallen de aanslag en de beschikking."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RF)
    z.markeer("de aanslag", RO)
    z.markeer("de beschikking", RO)
    assert not _enig(z)
    tekst = "De aanslag vervalt indien de beschikking is ingetrokken."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RF)
    z.markeer("indien de beschikking is ingetrokken", VW)
    z.markeer("de beschikking", RO)
    assert not [r for r in _enig(z) if r[0] == "voorwerp"]


def enige_kandidaat_rand():
    # Ligt het verband er al (een andere regel legde het), dan niets erbij: hier de invoer van de datumregel.
    assert not [r for r in _verval().voorstel() if r["spoor"]["regel"] == R.REL_ENIGE_KANDIDAAT and r["type"] == "invoer"]


def enige_kandidaat_overlap():
    # Geneste waarden in een voorwaarde: de buitenste is de invoer, niet wat erin ligt.
    tekst = "Indien het bedrag van de aanslag hoger is, vervalt de korting."
    vw = "Indien het bedrag van de aanslag hoger is"
    z = Zin(tekst)
    z.markeer(vw, VW)
    z.markeer("het bedrag van de aanslag", VAR, "variabele")
    z.markeer("het bedrag", VAR, "variabele")
    assert ("invoer", "het bedrag van de aanslag", vw, 1) in _enig(z)
    assert not [r for r in _enig(z) if r[1] == "het bedrag"]


# --- 6b. de tegenpartij als meewerkend voorwerp, en het onderwerp zonder ontleding (v17, diagram sluitend) -------------

IW22BIS = "De belastingschuldige is gehouden de ontvanger mededeling te doen van het voornemen."
AWR50 = "De gebruiker van het gebouw of de grond is verplicht desgevraagd de aanwijzingen te geven."


def rol_meewerkend_positief(parser):
    # Iw 1990 art. 22bis lid 3: "is gehouden" (lemma 'houden') is een plicht, het onderwerp (nsubj:pass) de
    # plichthebbende, en de ontvanger als meewerkend voorwerp de rechthebbende.
    z = _rb(parser, IW22BIS)
    z.markeer("De belastingschuldige", RS)
    z.markeer("de ontvanger", RS)
    z.markeer("mededeling", RO)
    assert _rollen(z, *ROLLEN) == {("plichthebbende", "De belastingschuldige", IW22BIS.rstrip("."), None),
                                   ("rechthebbende", "de ontvanger", IW22BIS.rstrip("."), None)}


def rol_meewerkend_negatief(parser):
    # Eén lijdend voorwerp is het voorwerp, geen partij.
    tekst = "De ontvanger moet de belastingschuldige horen."
    z = _rb(parser, tekst)
    z.markeer("De ontvanger", RS)
    z.markeer("de belastingschuldige", RS)
    assert not [r for r in z.voorstel() if r["spoor"]["regel"] == R.REL_ROL_MEEWERKEND]


def rol_meewerkend_rand(parser):
    # Zonder recht of plicht in de zin zegt een meewerkend voorwerp niets over een rol.
    tekst = "De belastingschuldige doet de ontvanger mededeling van het voornemen."
    z = _rb(parser, tekst)
    z.markeer("De belastingschuldige", RS)
    z.markeer("de ontvanger", RS)
    assert not [r for r in z.voorstel() if r["spoor"]["regel"] == R.REL_ROL_MEEWERKEND]


def rol_meewerkend_overlap(parser):
    # Het meewerkend voorwerp krijgt de tegenrol één keer, ook als het ook na een voorzetsel staat elders in de zin.
    z = _rb(parser, IW22BIS)
    z.markeer("De belastingschuldige", RS)
    z.markeer("de ontvanger", RS)
    rollen = [r for r in z.voorstel() if r["type"] in ROLLEN and r["van_ankers"][0]["tekst"] == "de ontvanger"]
    assert len(rollen) == 1


def test_zonder_onderwerp_in_de_ontleding_is_het_rechtssubject_vooraan_de_partij(parser):
    """AWR art. 50 lid 4: spaCy maakt 'gebruiker' tot kern van de zin en vindt geen onderwerp. Het ene rechtssubject
    waarmee de normzin begint, is dan het onderwerp (spoor `zinsbegin`); een rechtssubject verderop niet."""
    z = _rb(parser, AWR50)
    z.markeer("De gebruiker", RS)
    rel = [r for r in z.voorstel() if r["spoor"]["regel"] == R.REL_ROL_ONDERWERP]
    assert kort(rel) == {("plichthebbende", "De gebruiker", AWR50.rstrip("."), None)}
    assert rel[0]["spoor"]["detail"].get("zinsbegin") is True or rel[0]["spoor"]["detail"]["modaliteit"] == "plicht"


# --- 13. kenmerk via de drager (v18, diagram sluitend) -----------------------------------------------------------------

TERMIJNEN = "De aanslag is invorderbaar in zoveel gelijke termijnen als er maanden overblijven."


def _met_regel(z: Zin, regel: str) -> Zin:
    z.markeer(regel, AR, code="CALCULATION_QUANTITY", detail=z.aantal(regel, "zoveel gelijke termijnen", "er maanden overblijven"))
    return z


def _kd(z: Zin) -> set[tuple]:
    return {kort([r]).pop() for r in z.voorstel() if r["spoor"]["regel"] == R.REL_KENMERK_DRAGER}


def kenmerk_drager_positief():
    # De uitvoer van de regel in de rechtsbetrekking is een kenmerk van haar enige voorwerp.
    z = Zin(TERMIJNEN)
    z.markeer(TERMIJNEN.rstrip("."), RB)
    z.markeer("De aanslag", RO)
    _met_regel(z, "zoveel gelijke termijnen als er maanden overblijven")
    z.markeer("zoveel gelijke termijnen", VAR, "variabele")
    assert _kd(z) == {("kenmerk", "zoveel gelijke termijnen", "De aanslag", None)}


def kenmerk_drager_negatief():
    # Twee voorwerpen die niet nevengeschikt zijn: twijfel, niets. Zonder voorwerp ook niets.
    tekst = "De aanslag en het bedrag zijn invorderbaar in zoveel gelijke termijnen als er maanden overblijven."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RB)
    _met_regel(z, "zoveel gelijke termijnen als er maanden overblijven")
    z.markeer("zoveel gelijke termijnen", VAR, "variabele")
    assert not _kd(z)


def kenmerk_drager_rand():
    # Een variabele die al een kenmerk heeft, krijgt er via de drager geen tweede bij.
    tekst = "De aanslag is invorderbaar in zoveel termijnen van het aanslagbiljet als er maanden overblijven."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RB)
    z.markeer("De aanslag", RO)
    z.markeer("zoveel termijnen van het aanslagbiljet", VAR, "variabele")
    z.markeer("het aanslagbiljet", RO)
    assert not _kd(z)


def kenmerk_drager_overlap():
    # Een variabele in een voorwaarde binnen de drager hoort bij die voorwaarde, niet bij het voorwerp.
    tekst = "De aanslag is invorderbaar indien het bedrag hoger is."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), RB)
    z.markeer("De aanslag", RO)
    z.markeer("indien het bedrag hoger is", VW)
    z.markeer("het bedrag", VAR, "variabele")
    assert not _kd(z)


# --- 14. het object van een subject (v19, betrokken_object, M01 h.4 §1) --------------------------------------------

def _ovs(z: Zin) -> set[tuple]:
    return {kort([r]).pop() for r in z.voorstel() if r["spoor"]["regel"] == R.REL_OBJECT_VAN_SUBJECT}


def object_van_subject_positief():
    # AWR art. 50 lid 4: de gebruiker van het gebouw of de grond.
    z = Zin("De gebruiker van het gebouw of de grond is verplicht inlichtingen te geven.")
    z.markeer("De gebruiker", RS)
    z.markeer("het gebouw", RO)
    z.markeer("de grond", RO)
    assert _ovs(z) == {("betrokken_object", "De gebruiker", "het gebouw", None),
                       ("betrokken_object", "De gebruiker", "de grond", None)}


def object_van_subject_negatief():
    # Een ander woord dan 'van' ertussen, of iets anders tussen de objecten: niets (meer).
    z = Zin("De gebruiker met het gebouw is verplicht inlichtingen te geven.")
    z.markeer("De gebruiker", RS)
    z.markeer("het gebouw", RO)
    assert not _ovs(z)
    z = Zin("De gebruiker van het gebouw is verplicht de grond te tonen.")
    z.markeer("De gebruiker", RS)
    z.markeer("het gebouw", RO)
    z.markeer("de grond", RO)
    assert _ovs(z) == {("betrokken_object", "De gebruiker", "het gebouw", None)}


def object_van_subject_rand():
    # Een rechtsobject vóór het subject telt niet.
    z = Zin("Het gebouw van de gebruiker wordt onderzocht.")
    z.markeer("Het gebouw", RO)
    z.markeer("de gebruiker", RS)
    assert not _ovs(z)


def object_van_subject_overlap():
    # Geneste objecten na 'van': het grootste direct erna telt, het geneste overslaan.
    z = Zin("De houder van het kenteken van de auto moet betalen.")
    z.markeer("De houder", RS)
    z.markeer("het kenteken van de auto", RO)
    z.markeer("de auto", RO)
    assert _ovs(z) == {("betrokken_object", "De houder", "het kenteken van de auto", None)}

GEVALLEN = {
    R.REL_INVOER_OPERAND: (invoer_operand_positief, invoer_operand_negatief, invoer_operand_rand, invoer_operand_overlap),
    R.REL_UITVOER_FUNCTIE: (uitvoer_positief, uitvoer_negatief, uitvoer_rand, uitvoer_overlap),
    R.REL_INVOER_FUNCTIE: (invoer_positief, invoer_negatief, invoer_rand, invoer_overlap),
    R.REL_KENMERK_INVOER: (kenmerk_positief, kenmerk_negatief, kenmerk_rand, kenmerk_overlap),
    R.REL_KENMERK_VAN: (kenmerk_van_positief, kenmerk_van_negatief, kenmerk_van_rand, kenmerk_van_overlap),
    R.REL_KENMERK_GEZEGDE: (kenmerk_gezegde_positief, kenmerk_gezegde_negatief, kenmerk_gezegde_rand,
                            kenmerk_gezegde_overlap),
    R.REL_UITZONDERING_VERWIJZING: (uitzondering_positief, uitzondering_negatief, uitzondering_rand, uitzondering_overlap),
    R.REL_TOEPASSING_VERWIJZING: (toepassing_positief, toepassing_negatief, toepassing_rand, toepassing_overlap),
    R.REL_TIJD_NESTING: (tijd_positief, tijd_negatief, tijd_rand, tijd_overlap),
    R.REL_WAARDE_NESTING: (waarde_positief, waarde_negatief, waarde_rand, waarde_overlap),
    R.REL_OPERATOR_IN_NESTING: (operator_in_positief, operator_in_negatief, operator_in_rand, operator_in_overlap),
    R.REL_OPERAND_WOORDVOLGORDE: (operand_positief, operand_negatief, operand_rand, operand_overlap),
    R.REL_VOORWAARDE_AANHECHTING: (voorwaarde_positief, voorwaarde_negatief, voorwaarde_rand, voorwaarde_overlap),
    R.REL_ENIGE_KANDIDAAT: (enige_kandidaat_positief, enige_kandidaat_negatief, enige_kandidaat_rand, enige_kandidaat_overlap),
    R.REL_VOORWAARDE_ANTECEDENT: (voorwaarde_antecedent_positief, voorwaarde_antecedent_negatief, voorwaarde_antecedent_rand,
                                  voorwaarde_antecedent_overlap),
    R.REL_ROL_ONDERWERP: (rol_onderwerp_positief, rol_onderwerp_negatief, rol_onderwerp_rand, rol_onderwerp_overlap),
    R.REL_OBJECT_VAN_SUBJECT: (object_van_subject_positief, object_van_subject_negatief, object_van_subject_rand,
                               object_van_subject_overlap),
    R.REL_KENMERK_DRAGER: (kenmerk_drager_positief, kenmerk_drager_negatief, kenmerk_drager_rand, kenmerk_drager_overlap),
    R.REL_ROL_MEEWERKEND: (rol_meewerkend_positief, rol_meewerkend_negatief, rol_meewerkend_rand, rol_meewerkend_overlap),
    R.REL_ROL_VOORZETSEL: (rol_voorzetsel_positief, rol_voorzetsel_negatief, rol_voorzetsel_rand, rol_voorzetsel_overlap),
    R.REL_VOORWERP_ZINSDEEL: (voorwerp_zinsdeel_positief, voorwerp_zinsdeel_negatief, voorwerp_zinsdeel_rand,
                              voorwerp_zinsdeel_overlap),
}
#: De regels die de zinsontleding lezen; de rest draait zonder model.
MET_ONTLEDING = (R.REL_VOORWAARDE_AANHECHTING, R.REL_ROL_ONDERWERP, R.REL_ROL_VOORZETSEL, R.REL_VOORWERP_ZINSDEEL,
                 R.REL_KENMERK_GEZEGDE, R.REL_ROL_MEEWERKEND)
SOORTEN = ("positief", "negatief", "rand", "overlap")


def test_een_datumregel_heeft_het_tijdstip_als_invoer_en_geen_uitvoer():
    """Meting bundel 3 (IW art. 52 lid 1): de datumregel kreeg geen invoer. De invoer is wat binnen het tijdstip ligt
    (de dagtekening), niet de tijdsaanduiding met de duur die het omvat; een uitvoer is er niet."""
    tekst = "Het bedrag is invorderbaar zes weken na de dagtekening van de beschikking."
    regel = "invorderbaar zes weken na de dagtekening van de beschikking"
    z = Zin(tekst)
    tijdstip = z.span("de dagtekening van de beschikking")
    detail = json.dumps({"toestand": "invorderbaar", "moment": "zes weken na de dagtekening van de beschikking",
                         "invoer": {"start": tijdstip.start, "eind": tijdstip.eind, "tekst": tijdstip.tekst}})
    z.markeer(regel, AR, code="DATE_ASSIGNMENT", detail=detail)
    z.markeer("zes weken na de dagtekening van de beschikking", TIJD, "verbijzondert parameter")
    z.markeer("de dagtekening van de beschikking", TIJD)
    assert {r for r in kort(z.voorstel()) if r[0] in ("invoer", "uitvoer")} == {
        ("invoer", "de dagtekening van de beschikking", regel, 1)}


def test_een_datumregel_heeft_de_toestand_als_uitvoer():
    """Keten-termijnpatroon (24 nov 2026, art. 9 lid 1): de toestand die op de datum intreedt ('invorderbaar') is de
    uitvoer, als die als variabele gemarkeerd is; de invoer blijft het tijdstip, niet de duur eromheen."""
    tekst = "Het bedrag is invorderbaar zes weken na de dagtekening van de beschikking."
    regel = "invorderbaar zes weken na de dagtekening van de beschikking"
    z = Zin(tekst)
    tijdstip, toestand = z.span("de dagtekening van de beschikking"), z.span("invorderbaar")
    detail = json.dumps({"toestand": "invorderbaar", "moment": "zes weken na de dagtekening van de beschikking",
                         "uitkomst": {"start": toestand.start, "eind": toestand.eind, "tekst": toestand.tekst},
                         "invoer": {"start": tijdstip.start, "eind": tijdstip.eind, "tekst": tijdstip.tekst}})
    z.markeer(regel, AR, code="DATE_ASSIGNMENT", detail=detail)
    z.markeer("invorderbaar", VAR, "variabele")
    z.markeer("zes weken na de dagtekening van de beschikking", TIJD, "verbijzondert parameter")
    z.markeer("de dagtekening van de beschikking", TIJD)
    assert {r for r in kort(z.voorstel()) if r[0] in ("invoer", "uitvoer")} == {
        ("uitvoer", regel, "invorderbaar", None), ("invoer", "de dagtekening van de beschikking", regel, 1)}


def test_de_uitvoer_van_een_regel_is_geen_operand_van_een_operator_erin():
    """Meting na de uitrol van #1837 (Awir 33 lid 4): 'invorderbaar' was de uitvoer van de datumregel en ook operand 1
    van 'na', omdat de operanden op positie binnen de regel gekozen worden. Een operator verbindt invoer; de uitvoer van
    de regel waarin hij staat, telt nooit mee. De invoer en de andere operand blijven."""
    tekst = "Het bedrag is invorderbaar zes weken na de dagtekening van de beschikking."
    regel = "invorderbaar zes weken na de dagtekening van de beschikking"
    z = Zin(tekst)
    tijdstip, toestand = z.span("de dagtekening van de beschikking"), z.span("invorderbaar")
    detail = json.dumps({"uitkomst": {"start": toestand.start, "eind": toestand.eind, "tekst": toestand.tekst},
                         "invoer": {"start": tijdstip.start, "eind": tijdstip.eind, "tekst": tijdstip.tekst}})
    z.markeer(regel, AR, code="DATE_ASSIGNMENT", detail=detail)
    z.markeer("invorderbaar", VAR, "variabele")
    z.markeer("na", OP)
    z.markeer("de dagtekening van de beschikking", TIJD)
    rel = kort(z.voorstel())
    assert ("uitvoer", regel, "invorderbaar", None) in rel
    assert {r for r in rel if r[0] == "operand"} == {("operand", "de dagtekening van de beschikking", "na", 2)}


def test_zonder_uitvoer_blijft_de_naaste_links_de_operand():
    """De uitsluiting geldt alleen de uitvoer: is dezelfde variabele geen uitvoer (geen `uitkomst` in het bewijs), dan
    blijft de woordvolgorde gelden."""
    tekst = "Het bedrag is invorderbaar zes weken na de dagtekening van de beschikking."
    regel = "invorderbaar zes weken na de dagtekening van de beschikking"
    z = Zin(tekst)
    z.markeer(regel, AR)
    z.markeer("invorderbaar", VAR, "variabele")
    z.markeer("na", OP)
    z.markeer("de dagtekening van de beschikking", TIJD)
    assert ("operand", "invorderbaar", "na", 1) in kort(z.voorstel())


def test_een_datumregel_zonder_variabele_op_de_toestand_heeft_geen_uitvoer():
    """Wees de jurist of het model de variabele af, dan wordt geen ander voorstel de uitvoer."""
    tekst = "Het bedrag is invorderbaar zes weken na de dagtekening van de beschikking."
    regel = "invorderbaar zes weken na de dagtekening van de beschikking"
    z = Zin(tekst)
    tijdstip, toestand = z.span("de dagtekening van de beschikking"), z.span("invorderbaar")
    detail = json.dumps({"uitkomst": {"start": toestand.start, "eind": toestand.eind, "tekst": toestand.tekst},
                         "invoer": {"start": tijdstip.start, "eind": tijdstip.eind, "tekst": tijdstip.tekst}})
    z.markeer(regel, AR, code="DATE_ASSIGNMENT", detail=detail)
    z.markeer("de dagtekening van de beschikking", TIJD)
    assert not {r for r in kort(z.voorstel()) if r[0] == "uitvoer"}


def test_een_ontkenning_heeft_een_operand_en_breekt_de_reeks_niet():
    """Termijnen (art. 9 lid 5 IW): 'niet' kreeg twee operanden, en 'meer dan' miste zijn eerste."""
    tekst = "Indien de toepassing van de eerste volzin niet leidt tot meer dan één termijn, vindt het eerste lid toepassing."
    vw = "Indien de toepassing van de eerste volzin niet leidt tot meer dan één termijn"
    z = Zin(tekst)
    z.markeer(vw, VW)
    for fragment, klasse in (("niet", OP), ("meer dan", OP), ("de toepassing van de eerste volzin", VAR),
                             ("één termijn", PAR)):
        z.markeer(fragment, klasse)
    assert {r for r in kort(z.voorstel()) if r[0] == "operand"} == {
        ("operand", "meer dan", "niet", 1),
        ("operand", "de toepassing van de eerste volzin", "meer dan", 1), ("operand", "één termijn", "meer dan", 2)}


def test_elke_regel_heeft_vier_testsoorten():
    assert set(GEVALLEN) == set(R.CODES)
    for code, gevallen in GEVALLEN.items():
        assert [g.__name__.rsplit("_", 1)[1] for g in gevallen] == list(SOORTEN), code


@pytest.mark.parametrize("geval", [g for code in R.CODES if code not in MET_ONTLEDING
                                   for g in GEVALLEN[code]], ids=lambda g: g.__name__)
def test_regel_zonder_zinsontleding(geval):
    geval()


@pytest.mark.parametrize("geval", [g for code in MET_ONTLEDING for g in GEVALLEN[code]], ids=lambda g: g.__name__)
def test_regel_met_zinsontleding(geval, parser):
    geval(parser)


def test_elk_voorstel_past_in_de_catalogus_en_draagt_zijn_regel():
    z = _drempel()
    z.markeer("het inkomen", VAR)
    z.markeer("de drempel", PAR, "parameter")
    for r in z.voorstel():
        van = next(v for v in z.voorstellen if v["ankers"] == r["van_ankers"])
        naar = next(v for v in z.voorstellen if v["ankers"] == r["naar_ankers"])
        assert toegestaan(r["type"], van["klasse"], naar["klasse"], van["jas_subtype"], naar["jas_subtype"])
        assert r["spoor"]["door"] == "regel" and r["spoor"]["regel"] in R.CODES
        assert (r["spoor"]["van_element"], r["spoor"]["naar_element"]) == (van["id"], naar["id"])


def test_een_markering_zonder_klasse_is_geen_eindpunt():
    z = _drempel()
    z.markeer("het inkomen", VAR)["klasse"] = ""
    assert not [r for r in z.voorstel() if r["type"] == "operand"]


def test_deterministisch():
    def een():
        z = _drempel()
        z.markeer("het inkomen", VAR)
        z.markeer("de drempel", PAR)
        return z.voorstel()
    eerste, tweede = een(), een()
    assert eerste == tweede


# --- de keten: zonder vlag bitgelijk, met vlag de voorstellen -------------------------------------------------------

def _snapshot(tekst: str) -> dict:
    node = {"bron_iri": IRI, "parent_iri": "urn:test", "tekst": tekst, "bron_hash": tekst_hash(tekst), "type": "Lid",
            "nummer": "1", "volgorde": 1}
    ouder = {"bron_iri": "urn:test", "tekst": "", "parent_iri": "", "volgorde": 0, "type": "Artikel"}
    return {"schema_versie": 2, "snapshot_id": "s1", "doel": node, "nodes": [ouder, node], "segmenten": [node]}


def _keten(vlag: bool):
    snap = _snapshot(VERGUNNING)
    cm = CorpusMap(snap["segmenten"])
    keuzes = {"De gemeente verleent een vergunning": RB, "indien de aanvrager een verklaring overlegt": VW}

    class Kies(KeuzeFake):
        """Kiest per label de klasse uit `keuzes` op de tekst van de kandidaat (de labels bestaan pas na de fusie)."""

        def create(self, **request):
            import re
            for label, tekst in re.findall(r'^(C\d{3}) \| "(.*?)" \| toegestaan', request["messages"][0]["content"], re.M):
                self.keuzes.setdefault(label, keuzes.get(tekst, "Geen annotatie"))
            return super().create(**request)

    llm = Kies({})
    settings = Settings(classifier_granulariteit="universeel", classifier_parallel=1, gerichte_review=False,
                        relatie_voorstellen=vlag)
    return analyseer(snapshot=snap, corpus_segmenten=cm.als_dicts(), corpus=cm.corpus, llm=llm, model="nep",
                     settings=settings)


def _zonder_duur(meting: dict) -> dict:
    return {k: v for k, v in meting.items() if k != "fasen"} | {"fasen": [
        {k: v for k, v in f.items() if k != "ms"} for f in meting.get("fasen", [])]}


def test_zonder_vlag_is_de_uitkomst_bitgelijk(parser):
    uit, aan = _keten(False), _keten(True)
    assert uit.relaties == [] and "relaties" not in uit.meting
    assert "Relaties" not in [f["fase"] for f in uit.meting["fasen"]]
    assert uit.voorstellen == aan.voorstellen
    assert uit.beslissingen == aan.beslissingen
    zonder = _zonder_duur(aan.meting)
    zonder.pop("relaties")
    zonder["fasen"] = [f for f in zonder["fasen"] if f["fase"] != "Relaties"]
    assert _zonder_duur(uit.meting) == zonder


def test_met_vlag_levert_de_keten_de_voorstellen(parser):
    aan = _keten(True)
    klassen = {v["tekst"]: v["klasse"] for v in aan.voorstellen}
    if klassen.get("De gemeente verleent een vergunning") != RB or VW not in klassen.values():
        pytest.skip(f"de nep-classifier koos anders dan verwacht: {klassen}")
    assert ("voorwaarde", "De gemeente verleent een vergunning") in {(r["type"], r["van_ankers"][0]["tekst"])
                                                                    for r in aan.relaties}
    assert aan.meting["relaties"]["per_regel"].get(R.REL_VOORWAARDE_AANHECHTING, 0) >= 1


# --- emit en de driver ---------------------------------------------------------------------------------------------

def test_emit_neemt_alleen_relaties_naar_uitgestuurde_elementen_mee_in_contractvorm():
    from agent.bron_annotatie import lokale_relaties
    from agent.models import RelatieVoorstel
    z = _drempel()
    z.markeer("het inkomen", VAR)
    z.markeer("de drempel", PAR, "parameter")
    relaties = z.voorstel()
    snap = _snapshot(DREMPEL)
    uitgestuurd = [v for v in z.voorstellen if v["tekst"] != "de drempel"]       # bv. een hergebruikte bronnode
    lokaal = lokale_relaties(relaties, uitgestuurd, {"bron_snapshot": snap})
    assert lokaal and all("de drempel" not in (r["van_ankers"][0]["tekst"], r["naar_ankers"][0]["tekst"])
                          for r in lokaal)
    # Weg vallen precies de relaties met 'de drempel' (operand en, sinds v15, invoer van de voorwaarde).
    assert len(lokaal) == len(relaties) - sum("de drempel" in (r["van_ankers"][0]["tekst"], r["naar_ankers"][0]["tekst"])
                                              for r in relaties)
    assert [RelatieVoorstel.model_validate(r).model_dump() for r in lokaal] == lokaal
    assert lokale_relaties([], uitgestuurd, {}) == []


def test_de_driver_verzamelt_het_relaties_event():
    from agent.beurt import BeurtSchrijver
    s = BeurtSchrijver()
    assert s.relaties == []
    s.verwerk({"type": "relaties", "relaties": [{"type": "operand"}]})
    assert s.relaties == [{"type": "operand"}]


def test_de_proefvlag_staat_standaard_uit():
    assert Settings().relatie_voorstellen is False
    assert Settings.from_env({"RELATIE_VOORSTELLEN": "true"}).relatie_voorstellen is True


# --- ronde 1 annotatie-iteraties (29 nov 2026): tegenwoordige tijd en de partij na "door" ---------------------------

def _rb_tt(parser, tekst: str) -> Zin:
    """Een rechtsbetrekking zoals de normdetector haar aanbiedt: een norm in de tegenwoordige tijd."""
    z = Zin(tekst, parser.analyseer(tekst))
    z.markeer(tekst.rstrip("."), RB, code="NORM_IN_PRESENT_TENSE")
    return z


def test_lijdende_zin_in_de_tegenwoordige_tijd_maakt_de_partij_na_door_plichthebbende(parser):
    # positief: Wet op de accijns art. 43 lid 1 (vereenvoudigd)
    tekst = "Een verzoek om een vergunning wordt door de inspecteur toegewezen."
    z = _rb_tt(parser, tekst)
    z.markeer("de inspecteur", RS)
    assert _rollen(z, *ROLLEN) == {("plichthebbende", "de inspecteur", tekst.rstrip("."), None)}


def test_tegenwoordige_tijd_met_onderwerp_is_een_plicht(parser):
    # rand: bedrijvende zin, het onderwerp draagt de plicht (Awir art. 16 lid 3, derde zin)
    tekst = "De Dienst Toeslagen stelt de belanghebbende schriftelijk in kennis."
    z = _rb_tt(parser, tekst)
    z.markeer("De Dienst Toeslagen", RS)
    assert ("plichthebbende", "De Dienst Toeslagen", tekst.rstrip("."), None) in _rollen(z, *ROLLEN)


def test_zonder_normbewijs_geeft_de_tegenwoordige_tijd_geen_rol(parser):
    # negatief: dezelfde zin, maar niet als norm aangeboden (een gevolg of toestand): geen rol
    tekst = "Een verzoek om een vergunning wordt door de inspecteur toegewezen."
    z = _rb(parser, tekst)
    z.markeer("de inspecteur", RS)
    assert not _rollen(z, *ROLLEN)


def test_twee_partijen_na_door_is_twijfel(parser):
    # overlap: twee kandidaten voor de handelende partij, dan geen voorstel
    tekst = "Het bezwaar wordt door de inspecteur of door de ontvanger behandeld."
    z = _rb_tt(parser, tekst)
    z.markeer("de inspecteur", RS)
    z.markeer("de ontvanger", RS)
    assert not {r for r in _rollen(z, *ROLLEN) if r[0] == "plichthebbende"}


# --- ronde 2 annotatie-iteraties: toepassing vanuit een toepasselijkheidsregel ('is van toepassing') ---------------

SCHAKEL = ("Bij de beoordeling of sprake is van een omissie als bedoeld in lid 2, zijn artikel 193d en artikel 193e "
           "van overeenkomstige toepassing.")
A193D, A193E, L2 = "urn:bwb:X:artikel:193d", "urn:bwb:X:artikel:193e", "urn:bwb:X:artikel:194:lid:2"
SCHAKEL_VERW = [{"anker": "lid 2", "naar": L2}, {"anker": "artikel 193d", "naar": A193D},
                {"anker": "artikel 193e", "naar": A193E}]


def _schakel(code="APPLICABILITY_RULE", klasse=AR) -> Zin:
    z = Zin(SCHAKEL)
    z.markeer(SCHAKEL.rstrip("."), klasse, code=code)
    return z


def test_toepasselijkheidsregel_wijst_de_geschakelde_bepalingen_aan():
    # positief: beide geschakelde bepalingen, niet het begrip na 'als bedoeld in'
    assert {r[2] for r in kort(_schakel().voorstel(SCHAKEL_VERW)) if r[0] == "toepassing"} == {A193D, A193E}


def test_toepasselijkheidsregel_zonder_bewijs_of_als_rechtsbetrekking_geeft_geen_toepassing():
    # negatief: een ander bewijs, of een rechtsbetrekking (catalogus: toepassing alleen vanuit een Afleidingsregel)
    assert not [r for r in _schakel(code="TEST").voorstel(SCHAKEL_VERW) if r["type"] == "toepassing"]
    assert not [r for r in _schakel(klasse=RB).voorstel(SCHAKEL_VERW) if r["type"] == "toepassing"]


def test_toepasselijkheidsregel_met_de_bepaling_vooraan():
    # rand: het onderwerp staat vóór 'is van toepassing'
    tekst = "Artikel 2.16, derde lid, van de Wet is van overeenkomstige toepassing."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), AR, code="APPLICABILITY_RULE")
    doel = "urn:bwb:Y:artikel:2.16:lid:3"
    assert kort(z.voorstel([{"anker": "Artikel 2.16, derde lid", "naar": doel}])) == {
        ("toepassing", tekst.rstrip("."), doel, None)}


def test_toepasselijkheidsregel_noemt_een_verwijzing_na_de_formule_niet():
    # overlap: 'op artikel 18a' na de formule is waarop de regel werkt, niet de regel die (niet) geldt
    tekst = "De eerste zin is niet van toepassing op artikel 18a."
    z = Zin(tekst)
    z.markeer(tekst.rstrip("."), AR, code="APPLICABILITY_RULE")
    assert not [r for r in z.voorstel([{"anker": "artikel 18a", "naar": "urn:bwb:Z:artikel:18a"}])
                if r["type"] == "toepassing"]


def test_ten_behoeve_van_wijst_de_rechthebbende_van_een_plicht_aan(parser):
    # BW 4:229 lid 1 (vereenvoudigd): de plicht van de erfgenamen bestaat ten behoeve van de mede-erfgenamen
    tekst = "Erfgenamen zijn verplicht ten behoeve van hun mede-erfgenamen de giften in te brengen."
    z = _rb(parser, tekst)
    z.markeer("Erfgenamen", RS)
    z.markeer("hun mede-erfgenamen", RS)
    assert _rollen(z, *ROLLEN) == {("plichthebbende", "Erfgenamen", tekst.rstrip("."), None),
                                   ("rechthebbende", "hun mede-erfgenamen", tekst.rstrip("."), None)}


# --- voorbeeld 1 (skill voorbeelden.md, Iw 1990 art. 9 lid 1): R01–R04 en het regelskelet --------------------------

VB1 = "Een belastingaanslag is invorderbaar zes weken na de dagtekening van het aanslagbiljet."
VB1_REGEL = "invorderbaar zes weken na de dagtekening van het aanslagbiljet"


def _lid1(parser, dagtekening_subtype="verbijzondert variabele", dagtekening="de dagtekening") -> Zin:
    z = Zin(VB1, parser.analyseer(VB1))
    tijdstip, toestand = z.span("de dagtekening van het aanslagbiljet"), z.span("invorderbaar")
    z.markeer(VB1.rstrip("."), RF)
    z.markeer("Een belastingaanslag", RO)
    z.markeer(VB1_REGEL, AR, code="DATE_ASSIGNMENT", detail=json.dumps(
        {"uitkomst": {"start": toestand.start, "eind": toestand.eind, "tekst": toestand.tekst},
         "invoer": {"start": tijdstip.start, "eind": tijdstip.eind, "tekst": tijdstip.tekst}}))
    z.markeer("invorderbaar", VAR)
    z.markeer("zes weken na de dagtekening van het aanslagbiljet", TIJD, "verbijzondert variabele")
    z.markeer("zes weken", TIJD, "verbijzondert parameter")
    z.markeer("na", OP)
    z.markeer(dagtekening, TIJD, dagtekening_subtype)
    z.markeer("het aanslagbiljet", RO)
    return z


def test_voorbeeld_1_voorwerp_tijd_en_kenmerken_bij_de_drager(parser):
    """De afleidingsregel valt binnen het rechtsfeit: voorwerp en tijd horen bij het rechtsfeit (R01, R03), de
    variabelen zijn kenmerk van hun object (R02, R04), en de regel houdt alleen haar skelet (R12–R17)."""
    rf = VB1.rstrip(".")
    assert kort(_lid1(parser).voorstel()) == {
        ("voorwerp", rf, "Een belastingaanslag", None),                                           # R01
        ("kenmerk", "invorderbaar", "Een belastingaanslag", None),                                # R02
        ("tijd", rf, "zes weken na de dagtekening van het aanslagbiljet", None),                  # R03
        ("kenmerk", "de dagtekening", "het aanslagbiljet", None),                                 # R04
        ("uitvoer", VB1_REGEL, "invorderbaar", None),                                            # R12
        ("invoer", "de dagtekening", VB1_REGEL, 1), ("invoer", "zes weken", VB1_REGEL, 2),      # R13, R14
        ("operator_in", "na", VB1_REGEL, None),                                                  # R15
        ("operand", "zes weken", "na", 1), ("operand", "de dagtekening", "na", 2)}                # R16, R17


def test_voorbeeld_1_zonder_drager_krijgt_de_regel_de_tijd():
    z = Zin(VB1)
    z.markeer(VB1_REGEL, AR)
    z.markeer("zes weken na de dagtekening van het aanslagbiljet", TIJD, "verbijzondert variabele")
    assert ("tijd", VB1_REGEL, "zes weken na de dagtekening van het aanslagbiljet", None) in kort(z.voorstel())


def test_voorbeeld_1_zoals_op_acceptatie_de_dagtekening_omvat_het_aanslagbiljet(parser):
    """Nameting 30 nov 2026 (laag 220ccd93, rev 2): de dagtekening is 'de dagtekening van het aanslagbiljet'. Ook dan
    alleen R01–R04 en het skelet; de termijn eromheen is geen kenmerk van het aanslagbiljet."""
    rf, dt = VB1.rstrip("."), "de dagtekening van het aanslagbiljet"
    assert kort(_lid1(parser, dagtekening=dt).voorstel()) == {
        ("voorwerp", rf, "Een belastingaanslag", None),
        ("kenmerk", "invorderbaar", "Een belastingaanslag", None),
        ("tijd", rf, "zes weken na de dagtekening van het aanslagbiljet", None),
        ("kenmerk", dt, "het aanslagbiljet", None),
        ("uitvoer", VB1_REGEL, "invorderbaar", None),
        ("invoer", dt, VB1_REGEL, 1), ("invoer", "zes weken", VB1_REGEL, 2),
        ("operator_in", "na", VB1_REGEL, None),
        ("operand", "zes weken", "na", 1), ("operand", dt, "na", 2)}
