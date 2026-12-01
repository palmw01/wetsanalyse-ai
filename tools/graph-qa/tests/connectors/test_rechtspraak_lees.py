"""Karakterisering van `lees` (Sonar G4): de metadata en de rijen van een document van de Rechtspraak, vastgelegd vóór
de functie in stukken werd geknipt. Elke tak staat erin: meerdere waarden van één veld (ontdubbeld of eerste wint), een
onbekend of leeg veld, een conclusie, een titel zonder tekst, een paragroup met en zonder nummer, en een onbekend deel."""
from __future__ import annotations

from agent.tools.rechtspraak_tools import lees

_DOC = """<open-rechtspraak xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
  xmlns:dcterms="http://purl.org/dc/terms/" xmlns:psi="http://psi.rechtspraak.nl/"
  xmlns="http://www.rechtspraak.nl/schema/rechtspraak-1.0">
<rdf:RDF><rdf:Description>
  <dcterms:identifier>ECLI:NL:PHR:2022:1</dcterms:identifier><dcterms:identifier>ECLI:NL:PHR:2022:2</dcterms:identifier>
  <dcterms:creator>  Parket bij de   Hoge Raad </dcterms:creator><dcterms:date></dcterms:date>
  <dcterms:spatial>Den Haag</dcterms:spatial>
  <psi:procedure>Cassatie</psi:procedure><psi:procedure>Cassatie</psi:procedure><psi:procedure>Prejudicieel</psi:procedure>
  <dcterms:subject>Belastingrecht</dcterms:subject><dcterms:subject>Bestuursrecht</dcterms:subject>
</rdf:Description></rdf:RDF>
<inhoudsindicatie><para>Kort<?linebreak?>samengevat.</para><para>   </para></inhoudsindicatie>
<conclusie><section><title><nr>1</nr></title><para>Zonder kop.</para>
<paragroup><title>Losse kop</title><para>In een groep zonder nummer.</para>
<paragroup><nr>1.1</nr><para>Genest.</para></paragroup></paragroup></section>
<section><title></title><para>Lege titel houdt de kop.</para></section></conclusie>
<bijlage><para>Telt niet.</para></bijlage>
</open-rechtspraak>"""


def _rijen(top: str) -> list[dict]:
    return [
        {"nr": 1, "kop": "Inhoudsindicatie", "tekst": "Kort samengevat."},
        {"nr": 2, "kop": f"{top} › 1", "tekst": "Zonder kop."},
        {"nr": 3, "kop": f"{top} › Losse kop", "tekst": "In een groep zonder nummer."},
        {"nr": 4, "kop": f"{top} › Losse kop", "plek": "r.o. 1.1", "tekst": "Genest."},
        {"nr": 5, "kop": f"{top} › Losse kop", "tekst": "Lege titel houdt de kop."},
    ]


def test_een_conclusie_met_alle_vormen_van_metadata_en_secties():
    meta, rijen = lees(_DOC.encode())
    assert meta == {"identifier": "ECLI:NL:PHR:2022:1", "creator": "Parket bij de Hoge Raad",
                    "procedure": "Cassatie; Prejudicieel", "subject": "Belastingrecht; Bestuursrecht"}
    assert rijen == _rijen("Conclusie")


def test_een_uitspraak_zonder_beschrijving_heeft_geen_metadata():
    doc = (_DOC.replace("<conclusie>", "<uitspraak>").replace("</conclusie>", "</uitspraak>")
           .replace("<rdf:Description>", "<rdf:X>").replace("</rdf:Description>", "</rdf:X>"))
    meta, rijen = lees(doc.encode())
    assert meta == {}
    assert rijen == _rijen("Uitspraak")
