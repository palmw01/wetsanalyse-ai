"""De bronboom staat in de volgorde van het document, niet in die van nummers of IRI's.

Een structuurdeel of onderdeel zonder `bwb:volgtOp` kreeg zijn plek uit de sortering op nummer, met de IRI als
tiebreak. Gemeten over de 22 regelingen op Azure ging dat op vier manieren mis:

- BW Boek 6 en 7 en de Mijnbouwwet tellen door van "z." naar "aa."; op nummer stond "aa." tussen "a." en "b.";
- een opsomming met streepjes of zonder nummer (Leidraad 1.1.2, Rv art. 475ab lid 1) viel terug op de IRI, waar
  `Onderdeel_10` vóór `Onderdeel_2` staat;
- hoofdstukken: in de AWR staat IVbis vóór IVA, en de Wet LB heeft een hoofdstuk IIC dat als Romeins getal 98 las;
- in de Leidraad stonden subdivisies vóór de opsomming in de tekst van hun divisie.

De parser geeft elke node zijn plek in het document mee, de importer schrijft die als `bwb:volgnummer`, en `bronmodel`
sorteert erop.
"""

from __future__ import annotations

import bronmodel
from bronmodel.bwb.parser import ToestandParser
from rdflib import Dataset, URIRef

from app.graphdb_writer import GraphDbWriter
from app.rdf_vocab import Vocab

BWB = "BWBR0099999"
HOOFDSTUKKEN = ["I", "II", "IIC", "III", "IV", "IVbis", "IVA", "V"]


def _li(pad: str, nr: str, tekst: str) -> str:
    nummer = f"<li.nr>{nr}</li.nr>" if nr else ""
    return f'<li bwb-ng-variabel-deel="{pad}">{nummer}<al>{tekst}</al></li>'


def _toestand() -> bytes:
    letters = [chr(c) for c in range(ord("a"), ord("z") + 1)] + ["aa", "bb"]
    genummerd = "".join(_li(f"/Artikel1/Lid1/Lijst/Li{i}", f"{x}.", f"onderdeel {x}") for i, x in enumerate(letters, 1))
    streepjes = "".join(_li(f"/Artikel1/Lid2/Onderdeel_{i}", "–", f"streepje {i}") for i in range(1, 13))
    # De volgorde van de AWR en de Wet LB: IVbis vóór IVA, IIC vóór III.
    hoofdstukken = "".join(
        f'<hoofdstuk bwb-ng-variabel-deel="/Hoofdstuk{nr}"><kop><label>Hoofdstuk</label><nr>{nr}</nr></kop>'
        f'<meta-data><jcis><jci verwijzing="jci1.3:c:{BWB}&amp;hoofdstuk={nr}"/></jcis></meta-data>'
        f'<artikel bwb-ng-variabel-deel="/Hoofdstuk{nr}/Artikel{i}"><kop><label>Artikel</label><nr>{i}</nr></kop>'
        f'<meta-data><jcis><jci verwijzing="jci1.3:c:{BWB}&amp;artikel={i}"/></jcis></meta-data>'
        f"<al>Tekst van hoofdstuk {nr}.</al></artikel></hoofdstuk>"
        for i, nr in enumerate(HOOFDSTUKKEN, start=2)
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<toestand bwb-id="{BWB}" inwerkingtreding="2026-01-01"><wetgeving soort="wet">
<citeertitel>Proefwet</citeertitel>
<wet-besluit><wettekst>
<artikel bwb-ng-variabel-deel="/Artikel1" label="Artikel 1">
<kop><label>Artikel</label><nr>1</nr></kop>
<meta-data><jcis><jci verwijzing="jci1.3:c:{BWB}&amp;artikel=1"/></jcis></meta-data>
<lid bwb-ng-variabel-deel="/Artikel1/Lid1"><lidnr>1</lidnr><al>In deze wet wordt verstaan onder:</al>
<lijst>{genummerd}</lijst></lid>
<lid bwb-ng-variabel-deel="/Artikel1/Lid2"><lidnr>2</lidnr><al>Het gaat om:</al>
<lijst>{streepjes}</lijst></lid>
</artikel>
{hoofdstukken}
</wettekst></wet-besluit></wetgeving></toestand>""".encode()


def _snapshot() -> dict:
    wet = ToestandParser().parse(_toestand())
    graaf, _ = GraphDbWriter(url="offline", repository="offline", vocab=Vocab()).build_graph(wet)
    data = Dataset()
    benoemd = data.graph(URIRef(f"urn:bwb:graph:{BWB}"))
    for triple in graaf:
        benoemd.add(triple)
    rijen = [{str(k): str(v) for k, v in rij.asdict().items()} for rij in data.query(bronmodel.bron_query(BWB))]
    return bronmodel.bouw_snapshot(rijen, bwb_id=BWB)


def _onder(snapshot: dict, lid: str) -> list[str]:
    ouder = next(n for n in snapshot["nodes"] if n["type"] == "Lid" and n["nummer"] == lid)
    return [n["tekst"] for n in snapshot["nodes"] if n["parent_iri"] == ouder["bron_iri"]]


def test_aa_volgt_op_z() -> None:
    teksten = _onder(_snapshot(), "1")

    assert teksten[0] == "onderdeel a" and teksten[1] == "onderdeel b"
    assert teksten[-3:] == ["onderdeel z", "onderdeel aa", "onderdeel bb"]


def test_streepjes_staan_in_bronvolgorde() -> None:
    assert _onder(_snapshot(), "2") == [f"streepje {i}" for i in range(1, 13)]


def test_hoofdstukken_staan_in_bronvolgorde() -> None:
    snapshot = _snapshot()
    regeling = f"urn:bwb:{BWB}"

    assert [n["nummer"] for n in snapshot["nodes"] if n["parent_iri"] == regeling and n["type"] == "Hoofdstuk"] == (
        HOOFDSTUKKEN
    )


def test_het_volgnummer_telt_niet_mee_als_identiteit() -> None:
    """Het volgnummer staat op de node, maar alleen de volgorde zelf telt mee in de snapshot-id."""
    snapshot = _snapshot()
    for soort in ("Hoofdstuk", "Artikel", "Lid", "Onderdeel"):
        assert next(n for n in snapshot["nodes"] if n["type"] == soort)["volgnummer"].isdigit(), soort
    assert "volgnummer" in bronmodel.PLEK
