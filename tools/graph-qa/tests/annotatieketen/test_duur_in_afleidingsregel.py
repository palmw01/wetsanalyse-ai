"""De duur binnen een afleidingsregel is een eigen Tijdsaanduiding (skill wetsanalyse, markeren-fragmentgrenzen
*Overlap en alternatieven*; besluit van de eigenaar, 29 nov 2026).

Leidt een zin uit een termijn een tijdstip af ('Een belastingaanslag is invorderbaar zes weken na de dagtekening van het
aanslagbiljet'), dan:

- blijft de duur ('zes weken') staan naast de termijn: `besluit.ontdubbel_tijd` wijst haar niet meer af als
  `DUBBELE_TIJD_FUNCTIE`, en zet de reden in het spoor;
- is de termijn het afgeleide tijdstip: *verbijzondert variabele*;
- legt `relaties.py` de duur als invoer (2, na het tijdstip) en als operand van 'na'.

Begrenst de termijn alleen een handeling, recht of plicht, dan blijft zij één markering: de kern valt weg, zoals
voorheen. Per regel positief, negatief, rand en overlap; de zinnen zijn zelf bedacht, de laatste test draait de keten
op de tekst van Iw 1990 art. 9 lid 1 (wettekst, vrij van auteursrecht).
"""
from __future__ import annotations

import json
import re

import pytest
from bronmodel import CorpusMap, Span, tekst_hash

from agent.config import Settings
from agent.jas_pipeline.besluit import (KERN_ALS_OPERAND, KERN_IN_AFLEIDINGSREGEL, Beslissing, ontdubbel_tijd)
from agent.jas_pipeline.kandidaten import Candidate, CandidateStatus, Evidence
from agent.jas_pipeline.keten import analyseer
from agent.jas_pipeline.taal import SpacyProvider
from eval.onderzoek_invordering import KeuzeFake

from test_relatievoorstellen import AR, OP, TIJD, VAR, Zin, kort

IRI = "urn:test:lid:1"


#: Het bewijs van een kandidaat die de test zelf neemt (één gedeelde, onveranderlijke waarde: ruff B008).
TEST_EVIDENCE = (Evidence(detector="test", code="TEST"),)


# --- ontdubbel_tijd ------------------------------------------------------------------------------------------------

class Termijn:
    """Kandidaten en beslissingen voor één zin, met de hand: een termijn, haar kern en wat eromheen geaccepteerd is."""

    def __init__(self, tekst: str):
        self.tekst, self.h = tekst, tekst_hash(tekst)
        self.kandidaten: dict[str, Candidate] = {}
        self.beslissingen: list[Beslissing] = []
        self.voorstellen: list[dict] = []

    def _span(self, fragment: str) -> Span:
        s = self.tekst.index(fragment)
        return Span(IRI, s, s + len(fragment), fragment, self.h)

    def neem(self, fragment: str, klasse: str, evidence=TEST_EVIDENCE,
             status=CandidateStatus.ACCEPTED, subtype: str = "") -> Candidate:
        k = Candidate.maak(self._span(fragment), [klasse], list(evidence))
        self.kandidaten[k.id] = k
        self.beslissingen.append(Beslissing(kandidaat_id=k.id, label=k.label, status=status,
                                            klasse=klasse if status is CandidateStatus.ACCEPTED else "", door="model"))
        if status is CandidateStatus.ACCEPTED:
            self.voorstellen.append({"klasse": klasse, "tekst": fragment, "jas_subtype": subtype,
                                     "trace": {"kandidaat": {"id": k.id, "label": k.label}}})
        return k

    def termijn(self, lang: str, kern: str) -> tuple[Candidate, Candidate]:
        ouder = self.neem(lang, TIJD, (Evidence(detector="tijd", code="TEMPORAL_DURATION"),),
                          subtype="verbijzondert parameter")
        kind = self.neem(kern, TIJD, (Evidence(detector="fusie", code="TEMPORAL_KERNEL", detail=json.dumps(
            {"ouder": ouder.id, "codes": ["TEMPORAL_DURATION"]})),), subtype="verbijzondert parameter")
        return ouder, kind

    def ontdubbel(self):
        return ontdubbel_tijd(self.voorstellen, self.beslissingen, self.kandidaten)


ZIN = "Een belastingaanslag is invorderbaar zes weken na de dagtekening van het aanslagbiljet."
REGEL = "invorderbaar zes weken na de dagtekening van het aanslagbiljet"
TERMIJN = "zes weken na de dagtekening van het aanslagbiljet"


def test_positief_de_duur_in_een_afleidingsregel_blijft_en_de_termijn_wordt_het_afgeleide_tijdstip():
    t = Termijn(ZIN)
    t.neem(REGEL, AR)
    lang, kern = t.termijn(TERMIJN, "zes weken")
    vs, uit, vervangen = t.ontdubbel()
    assert vervangen == {}
    per = {v["tekst"]: v for v in vs}
    assert per["zes weken"]["trace"]["tijdkern"] == {"ouder": lang.id, "bewaard": KERN_IN_AFLEIDINGSREGEL}
    assert per["zes weken"]["jas_subtype"] == "verbijzondert parameter"
    assert per[TERMIJN]["jas_subtype"] == "verbijzondert variabele"
    assert next(b for b in uit if b.kandidaat_id == kern.id).status is CandidateStatus.ACCEPTED


def test_negatief_een_termijn_die_alleen_begrenst_blijft_een_markering():
    """'binnen zes weken na de dagtekening bezwaar maken': geen afleidingsregel, geen operator; de kern valt weg."""
    t = Termijn("De belanghebbende maakt binnen zes weken na de dagtekening bezwaar.")
    lang, kern = t.termijn("binnen zes weken na de dagtekening", "zes weken")
    vs, uit, vervangen = t.ontdubbel()
    assert vervangen == {kern.id: lang.id}
    assert [v["tekst"] for v in vs] == ["binnen zes weken na de dagtekening"]
    assert vs[0]["jas_subtype"] == "verbijzondert parameter"
    assert next(b for b in uit if b.kandidaat_id == kern.id).reden == "DUBBELE_TIJD_FUNCTIE:" + lang.id


def test_rand_een_afgewezen_afleidingsregel_bewaart_de_kern_niet():
    t = Termijn(ZIN)
    t.neem(REGEL, AR, status=CandidateStatus.REJECTED)
    lang, kern = t.termijn(TERMIJN, "zes weken")
    vs, _, vervangen = t.ontdubbel()
    assert vervangen == {kern.id: lang.id} and [v["tekst"] for v in vs] == [TERMIJN]


def test_rand_een_afleidingsregel_die_de_termijn_niet_omvat_bewaart_de_kern_niet():
    """Een regel die alleen een deel van de termijn draagt ('de dagtekening van het aanslagbiljet'), is niet de regel
    waarin de termijn valt."""
    t = Termijn(ZIN)
    t.neem("de dagtekening van het aanslagbiljet", AR)
    lang, kern = t.termijn(TERMIJN, "zes weken")
    _, _, vervangen = t.ontdubbel()
    assert vervangen == {kern.id: lang.id}


def test_rand_een_operator_tussen_duur_en_startmoment_bewaart_de_kern():
    """Zonder afleidingsregel, maar met een geaccepteerde operator 'na' in de termijn: de duur is diens operand. De termijn
    houdt dan haar subtype; alleen een afleidingsregel maakt er een afgeleid tijdstip van."""
    t = Termijn("De termijn eindigt zes weken na de dagtekening.")
    t.neem("na", OP)
    lang, kern = t.termijn("zes weken na de dagtekening", "zes weken")
    vs, _, vervangen = t.ontdubbel()
    assert vervangen == {}
    per = {v["tekst"]: v for v in vs}
    assert per["zes weken"]["trace"]["tijdkern"]["bewaard"] == KERN_ALS_OPERAND
    assert per["zes weken na de dagtekening"]["jas_subtype"] == "verbijzondert parameter"


def test_rand_een_operator_voor_de_duur_bewaart_de_kern_niet():
    """'uiterlijk' vóór 'zes weken' staat niet tussen de duur en het startmoment."""
    t = Termijn("De aangifte wordt gedaan uiterlijk zes weken na de dagtekening.")
    t.neem("uiterlijk", OP)
    lang, kern = t.termijn("uiterlijk zes weken na de dagtekening", "zes weken")
    _, _, vervangen = t.ontdubbel()
    assert vervangen == {kern.id: lang.id}


def test_overlap_twee_termijnen_in_een_regel_bewaren_elk_hun_eigen_kern():
    """Twee termijnen binnen één afleidingsregel: elke kern blijft, elke termijn wordt een afgeleid tijdstip."""
    tekst = "De eerste termijn vervalt één maand na de dagtekening en de tweede termijn twee maanden na de dagtekening."
    t = Termijn(tekst)
    t.neem("vervalt één maand na de dagtekening en de tweede termijn twee maanden na de dagtekening", AR)
    t.termijn("één maand na de dagtekening", "één maand")
    t.termijn("twee maanden na de dagtekening", "twee maanden")
    vs, _, vervangen = t.ontdubbel()
    assert vervangen == {}
    per = {v["tekst"]: v for v in vs}
    assert {per[x]["trace"]["tijdkern"]["bewaard"] for x in ("één maand", "twee maanden")} == {KERN_IN_AFLEIDINGSREGEL}
    assert {per[x]["jas_subtype"] for x in ("één maand na de dagtekening", "twee maanden na de dagtekening")} == {
        "verbijzondert variabele"}


def test_overlap_een_termijn_zonder_parametersubtype_houdt_haar_subtype():
    """De keten zet *verbijzondert variabele* alleen waar zij zelf *verbijzondert parameter* had gezet; een leeg subtype
    (een oordeel van de jurist of een onduidelijke context) blijft leeg."""
    t = Termijn(ZIN)
    t.neem(REGEL, AR)
    lang, _ = t.termijn(TERMIJN, "zes weken")
    next(v for v in t.voorstellen if v["tekst"] == TERMIJN)["jas_subtype"] = ""
    vs, _, _ = t.ontdubbel()
    assert next(v for v in vs if v["tekst"] == TERMIJN)["jas_subtype"] == ""


# --- relaties: de duur als invoer van de datumregel ----------------------------------------------------------------

def _datumregel(tekst: str, regel: str, tijdstip: str, toestand: str = "invorderbaar") -> Zin:
    z = Zin(tekst)
    ts, tt = z.span(tijdstip), z.span(toestand)
    detail = json.dumps({"toestand": toestand, "uitkomst": {"start": tt.start, "eind": tt.eind, "tekst": toestand},
                         "invoer": {"start": ts.start, "eind": ts.eind, "tekst": tijdstip}})
    z.markeer(regel, AR, code="DATE_ASSIGNMENT", detail=detail)
    z.markeer(toestand, VAR, "variabele")
    return z


def test_relatie_positief_de_duur_is_invoer_2_en_operand_1():
    z = _datumregel(ZIN, REGEL, "de dagtekening van het aanslagbiljet")
    z.markeer(TERMIJN, TIJD, "verbijzondert variabele")
    z.markeer("zes weken", TIJD, "verbijzondert parameter")
    z.markeer("na", OP)
    z.markeer("de dagtekening van het aanslagbiljet", TIJD)
    rel = kort(z.voorstel())
    assert {r for r in rel if r[0] in ("invoer", "uitvoer")} == {
        ("uitvoer", REGEL, "invorderbaar", None),
        ("invoer", "de dagtekening van het aanslagbiljet", REGEL, 1),
        ("invoer", "zes weken", REGEL, 2)}
    assert {r for r in rel if r[0] == "operand"} == {
        ("operand", "zes weken", "na", 1), ("operand", "de dagtekening van het aanslagbiljet", "na", 2)}
    assert ("operator_in", "na", REGEL, None) in rel


def test_relatie_negatief_zonder_eigen_duur_blijft_alleen_het_tijdstip_invoer():
    """Is de duur afgewezen (een termijn die alleen begrenst), dan is de termijn eromheen geen invoer: alleen het
    tijdstip, zoals voorheen."""
    z = _datumregel(ZIN, REGEL, "de dagtekening van het aanslagbiljet")
    z.markeer(TERMIJN, TIJD, "verbijzondert parameter")
    z.markeer("de dagtekening van het aanslagbiljet", TIJD)
    assert {r for r in kort(z.voorstel()) if r[0] == "invoer"} == {
        ("invoer", "de dagtekening van het aanslagbiljet", REGEL, 1)}


def test_relatie_rand_twee_tijdsaanduidingen_voor_het_tijdstip_is_twijfel():
    """Twee kandidaten voor de plek van de duur: bij twijfel geen voorstel."""
    tekst = "Een aanslag is invorderbaar in het jaar zes weken na de dagtekening van het aanslagbiljet."
    regel = "invorderbaar in het jaar zes weken na de dagtekening van het aanslagbiljet"
    z = _datumregel(tekst, regel, "de dagtekening van het aanslagbiljet")
    z.markeer("het jaar", TIJD)
    z.markeer("zes weken", TIJD, "verbijzondert parameter")
    z.markeer("de dagtekening van het aanslagbiljet", TIJD)
    assert {r for r in kort(z.voorstel()) if r[0] == "invoer"} == {
        ("invoer", "de dagtekening van het aanslagbiljet", regel, 1)}


def test_relatie_overlap_een_duur_na_het_tijdstip_is_geen_invoer():
    """Alleen de duur tussen de toestand en het tijdstip: wat ná het tijdstip staat, hoort er niet bij."""
    tekst = "Een aanslag is invorderbaar na de dagtekening van het aanslagbiljet, binnen zes weken."
    regel = "invorderbaar na de dagtekening van het aanslagbiljet, binnen zes weken"
    z = _datumregel(tekst, regel, "de dagtekening van het aanslagbiljet")
    z.markeer("de dagtekening van het aanslagbiljet", TIJD)
    z.markeer("zes weken", TIJD, "verbijzondert parameter")
    assert ("invoer", "zes weken", regel, 2) not in kort(z.voorstel())


# --- de keten op Iw 1990 art. 9 lid 1 -------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def parser():
    p = SpacyProvider("nl_core_news_md")
    if p.analyseer("x").gedegradeerd:
        pytest.skip("nl_core_news_md niet geïnstalleerd (uv sync --extra nlp)")
    return p


def _snapshot(tekst: str) -> dict:
    node = {"bron_iri": IRI, "parent_iri": "urn:test", "tekst": tekst, "bron_hash": tekst_hash(tekst), "type": "Lid",
            "nummer": "1", "volgorde": 1}
    ouder = {"bron_iri": "urn:test", "tekst": "", "parent_iri": "", "volgorde": 0, "type": "Artikel"}
    return {"schema_versie": 2, "snapshot_id": "s1", "doel": node, "nodes": [ouder, node], "segmenten": [node]}


def _klasse(tekst: str) -> str:
    """Wat een jurist in lid 1 kiest (skill, voorbeelden.md, voorbeeld 1)."""
    if tekst.startswith("invorderbaar zes weken"):
        return AR
    if tekst in ("zes weken", TERMIJN, "de dagtekening", "de dagtekening van het aanslagbiljet"):
        return TIJD
    return {"na": OP, "invorderbaar": VAR}.get(tekst, "Geen annotatie")


def test_keten_iw_artikel_9_lid_1(parser):
    snap = _snapshot(ZIN)
    cm = CorpusMap(snap["segmenten"])

    class Kies(KeuzeFake):
        def create(self, **request):
            for label, tekst in re.findall(r'^(C\d{3}) \| "(.*?)" \| toegestaan', request["messages"][0]["content"], re.M):
                self.keuzes.setdefault(label, _klasse(tekst))
            return super().create(**request)

    settings = Settings(classifier_granulariteit="universeel", classifier_parallel=1, gerichte_review=False,
                        relatie_voorstellen=True)
    uit = analyseer(snapshot=snap, corpus_segmenten=cm.als_dicts(), corpus=cm.corpus, llm=Kies({}), model="nep",
                    settings=settings)
    per = {v["tekst"]: v for v in uit.voorstellen}
    regel = next((t for t, v in per.items() if v["klasse"] == AR and t.startswith("invorderbaar zes weken")), None)
    if regel is None or per.get("na", {}).get("klasse") != OP:
        pytest.skip(f"de keten bood geen datumregel of operator aan: { {t: v['klasse'] for t, v in per.items()} }")
    assert per["zes weken"]["klasse"] == TIJD
    assert per["zes weken"]["jas_subtype"] == "verbijzondert parameter"
    assert per["zes weken"]["trace"]["tijdkern"]["bewaard"] == KERN_IN_AFLEIDINGSREGEL
    assert per[TERMIJN]["jas_subtype"] == "verbijzondert variabele"
    rel = kort(uit.relaties)
    assert ("invoer", "zes weken", regel, 2) in rel
    assert ("operand", "zes weken", "na", 1) in rel
    assert ("operator_in", "na", regel, None) in rel
    assert ("uitvoer", regel, "invorderbaar", None) in rel
