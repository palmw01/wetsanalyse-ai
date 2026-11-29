"""De classifier krijgt de uitleg van elk signaal in de vraag (acceptatie 29 nov 2026).

Het model zag alleen een code als `DATE_ASSIGNMENT` of `CALCULATION_DIVISION` en wees de afleidingsregel in
Iw art. 9 lid 1 ("invorderbaar zes weken na de dagtekening …") en de verdeling "in zoveel gelijke termijnen" in lid
5–7 af met "geen annotatie". De uitleg komt uit dezelfde catalogus als de werkplek, dus elke detectorcode met een
uitleg krijgt haar, zonder een lijst per geval.
"""
from __future__ import annotations

from bronmodel import Span, tekst_hash

from agent.jas_pipeline import classificatie, verklaringen
from agent.jas_pipeline.kandidaten import Candidate, Evidence


def _kandidaat(klassen, codes, tekst="invorderbaar zes weken na de dagtekening van het aanslagbiljet"):
    return Candidate.maak(Span("urn:x", 0, len(tekst), tekst, tekst_hash(tekst)), klassen,
                          [Evidence(detector="x", code=c) for c in codes])


def test_de_uitleg_van_elk_signaal_staat_in_de_systeemprompt():
    k = _kandidaat(["Afleidingsregel"], ["DATE_ASSIGNMENT"])
    prompt = classificatie.systeemprompt([k])
    uitleg = verklaringen.laad()["detectie"]["DATE_ASSIGNMENT"]
    assert classificatie.SIGNALEN_KOP in prompt
    assert f"- DATE_ASSIGNMENT ({uitleg['naam']}): {uitleg['uitleg']}" in prompt


def test_alleen_de_signalen_van_deze_vraag_en_elk_een_keer():
    a = _kandidaat(["Afleidingsregel"], ["CALCULATION_DIVISION"], "in zoveel gelijke termijnen")
    b = _kandidaat(["Afleidingsregel"], ["CALCULATION_DIVISION", "PRIORITY_APPLIED"], "voor gelijke delen")
    prompt = classificatie.systeemprompt([a, b])
    assert prompt.count("- CALCULATION_DIVISION (") == 1
    assert "DATE_ASSIGNMENT" not in prompt
    assert "PRIORITY_APPLIED" not in prompt


def test_een_code_zonder_uitleg_geeft_geen_leeg_blok():
    k = _kandidaat(["Afleidingsregel"], ["ONBEKENDE_CODE_ZONDER_UITLEG"])
    assert classificatie.SIGNALEN_KOP not in classificatie.systeemprompt([k])


def test_elke_detectorcode_die_een_kandidaat_kan_dragen_heeft_een_uitleg():
    """Anders ziet het model weer een kale code. De regels in de YAML-catalogus van de detectoren zijn de bron."""
    from agent.jas_pipeline.detectoren.regels import alle_regels
    detectie = verklaringen.laad()["detectie"]
    zonder = sorted({r.code for r in alle_regels() if not detectie.get(r.code, {}).get("uitleg")})
    assert not zonder, f"detectorcodes zonder uitleg in verklaringen.yaml: {zonder}"


def test_de_promptversie_volgt_de_kop():
    assert classificatie.promptversie(False) != classificatie.promptversie(True)
