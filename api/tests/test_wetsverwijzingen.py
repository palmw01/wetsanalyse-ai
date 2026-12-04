"""De herkenning van wetsverwijzingen in een tekst (`bronmodel.wetsverwijzingen`, plan kennis-retrieval X1a).

Zuiver, zonder graaf: de namen komen uit een kleine lijst regelingen zoals de graaf ze kent. De meting op de set met
handgelabelde verwijzingen staat in `scripts/meet_wetsverwijzingen.py`; hier de vormen en de grenzen één voor één.
"""
from __future__ import annotations

import pytest

from bronmodel import regelingnamen
from bronmodel.wetsverwijzingen import (AFBREEKTEKEN, ARTIKEL, REGELING, Namen, Regeling, Wetsverwijzing, herken,
                                        met_context, regeling_uit)

IW, AWR, AWB, LEIDRAAD, VPB, BW6, BW2 = ("BWBR0004770", "BWBR0002320", "BWBR0005537", "BWBR0024096", "BWBR0002672",
                                         "BWBR0005289", "BWBR0003045")
NAMEN = Namen([
    Regeling(IW, "Invorderingswet 1990", ("IW", "Iw 1990")),
    Regeling(AWR, "Algemene wet inzake rijksbelastingen", ("AWR",)),
    Regeling(AWB, "Algemene wet bestuursrecht", ("Awb",)),
    Regeling(LEIDRAAD, "Leidraad Invordering 2008", ("Leidr. Inv.",)),
    Regeling(VPB, "Wet op de vennootschapsbelasting 1969", ("Vpb", "Wet Vpb 1969")),
    Regeling(BW6, "Burgerlijk Wetboek Boek 6", ("BW", "BW6")),
    Regeling(BW2, "Burgerlijk Wetboek Boek 2", ("BW", "BW2")),
])


def kort(tekst: str, namen: Namen = NAMEN) -> list[tuple[str, str, str, str, str]]:
    return [(tekst[v.start:v.eind], v.soort, v.bwb_id, v.artikel, v.lid) for v in herken(tekst, namen)]


@pytest.mark.parametrize("tekst, verwacht", [
    ("op grond van artikel 36 van de Invorderingswet 1990.",
     ("artikel 36 van de Invorderingswet 1990", ARTIKEL, IW, "36", "")),
    ("het vermoeden uit artikel 36, derde lid, van de Invorderingswet 1990 geldt",
     ("artikel 36, derde lid, van de Invorderingswet 1990", ARTIKEL, IW, "36", "3")),
    ("bij beschikking (art. 49 Iw 1990).", ("art. 49 Iw 1990", ARTIKEL, IW, "49", "")),
    ("zie artikel 26 AWR.", ("artikel 26 AWR", ARTIKEL, AWR, "26", "")),
    ("zie artikel 6:7 Awb.", ("artikel 6:7 Awb", ARTIKEL, AWB, "6:7", "")),
    ("binnen de termijn van artikel 7:10, eerste lid, Awb.", ("artikel 7:10, eerste lid, Awb", ARTIKEL, AWB, "7:10", "1")),
    ("in samenhang met artikel 6:127 BW.", ("artikel 6:127 BW", ARTIKEL, BW6, "127", "")),
    ("Op de vordering is 6:162 BW van toepassing.", ("6:162 BW", ARTIKEL, BW6, "162", "")),
    ("een pandrecht volgens art. 3:236 BW;", ("art. 3:236 BW", ARTIKEL, "BWBR0005291", "236", "")),
    ("ingevolge artikel 120, eerste lid, van Boek 6 van het Burgerlijk Wetboek bepaald",
     ("artikel 120, eerste lid, van Boek 6 van het Burgerlijk Wetboek", ARTIKEL, BW6, "120", "1")),
    ("Gelijke behandeling volgt uit artikel 1 Gw.", ("artikel 1 Gw", ARTIKEL, "BWBR0001840", "1", "")),
    ("bedoeld in artikel 10, eerste lid, onderdeel d, van de Wet op de vennootschapsbelasting 1969, indien",
     ("artikel 10, eerste lid, onderdeel d, van de Wet op de vennootschapsbelasting 1969", ARTIKEL, VPB, "10", "1")),
])
def test_een_artikel_met_zijn_regeling(tekst, verwacht):
    assert kort(tekst) == [verwacht]


def test_een_regeling_bij_haar_volle_naam():
    tekst = "Zie de Leidraad Invordering 2008 en de leidraad invordering, maar niet de Uitvoeringsbesluit Invorderingswet."
    assert kort(tekst) == [("Leidraad Invordering 2008", REGELING, LEIDRAAD, "", ""),
                           ("leidraad invordering", REGELING, LEIDRAAD, "", ""),
                           ("Uitvoeringsbesluit Invorderingswet", REGELING, "", "", "")]


def test_een_regeling_buiten_de_graaf_heeft_een_naam_maar_geen_bwb_id():
    assert kort("telt als inkomen volgens artikel 31 van de Participatiewet.") == [
        ("artikel 31 van de Participatiewet", ARTIKEL, "", "31", "")]
    assert kort("de Wet langdurige zorg (Wlz) en de Participatiewet") == [
        ("Wet langdurige zorg", REGELING, "", "", ""), ("Participatiewet", REGELING, "", "", "")]


@pytest.mark.parametrize("tekst", [
    "Artikel 5 van de arbeidsovereenkomst speelt geen rol.",
    "Artikel 3 van het reglement van de vereniging noemt de bestuurders.",
    "Paragraaf 4.2 van deze instructie is vervallen. Bij vraag 12 vult hij zijn adres in.",
    "artikel 3 van die notitie is ingetrokken; zie artikel 36, tweede lid, van die wet.",
    "artikel 5 van richtlijn (EU) 2017/1132.",
    "Volgens de wet moet de ontvanger zorgvuldig handelen; de laatst vastgestelde WOZ-waarde.",
])
def test_geen_wetsverwijzing(tekst):
    assert kort(tekst) == []


def test_een_kaal_artikel_houdt_zijn_lid_en_geen_regeling():
    tekst = "Op grond van artikel 25, derde lid, kan hij zekerheid eisen; zie ook artikel 9 voor de termijn en artikel 9 lid 2."
    assert kort(tekst) == [("artikel 25, derde lid", ARTIKEL, "", "25", "3"), ("artikel 9", ARTIKEL, "", "9", ""),
                           ("artikel 9 lid 2", ARTIKEL, "", "9", "2")]


def test_een_hoofdletter_achter_het_nummer_is_geen_afkorting_van_een_regeling():
    assert kort("volgens artikel 12 Bij de aanvraag") == [("artikel 12", ARTIKEL, "", "12", "")]


def test_een_opsomming_geeft_elk_artikel_de_naam_erachter():
    tekst = "bedoeld in artikel 6a of artikel 28 van de Wet op de vennootschapsbelasting 1969, of"
    assert kort(tekst) == [("artikel 6a", ARTIKEL, VPB, "6a", ""),
                           ("artikel 28 van de Wet op de vennootschapsbelasting 1969", ARTIKEL, VPB, "28", "")]


def test_een_afgebroken_woord_is_een_woord_en_de_offsets_blijven():
    tekst = f"een uitkering volgens de Wet arbeids{AFBREEKTEKEN}ongeschiktheidsvoorziening jonggehandicapten (Wajong) of"
    [v] = herken(tekst, NAMEN)
    assert (v.naam, tekst[v.start:v.eind]) == (
        "Wet arbeidsongeschiktheidsvoorziening jonggehandicapten",
        f"Wet arbeids{AFBREEKTEKEN}ongeschiktheidsvoorziening jonggehandicapten")
    assert herken(f"artikel 36 van de Invorderings{AFBREEKTEKEN}wet 1990", NAMEN)[0].bwb_id == IW


def test_een_naam_over_twee_regels():
    assert kort("op grond van de Algemene wet\ninzake rijksbelastingen") == [
        ("Algemene wet\ninzake rijksbelastingen", REGELING, AWR, "", "")]


def test_een_dubbelzinnige_naam_wijst_niets_aan():
    namen = Namen([Regeling("BWBR0000001", "Wet een", ("WE",)), Regeling("BWBR0000002", "Wet twee", ("WE",))])
    assert namen.bwb("WE") is None and namen.bwb("Wet een") == "BWBR0000001"
    assert namen.bwb("BW") is None and namen.bwb("BW", "6:162") == BW6
    assert Namen().op_plek("Invorderingswet", 0) is None and list(Namen().vermeldingen("Invorderingswet")) == []


def test_een_afkorting_telt_alleen_zoals_ze_geschreven_is():
    assert NAMEN.bwb("IW") == IW and NAMEN.bwb("Iw") == IW and NAMEN.bwb("iw") is None
    assert NAMEN.bwb("invorderingswet") == IW


def test_de_bronnode_komt_uit_de_vindplaats():
    assert Wetsverwijzing(0, 1, ARTIKEL, bwb_id=AWB, artikel="7:10", lid="1").bron_iri == (
        "urn:bwb:BWBR0005537:artikel:7%3A10:lid:1")
    v = Wetsverwijzing(0, 1, ARTIKEL, bwb_id=IW, artikel="36", lid="3")
    assert (v.bron_iri, v.artikel_iri) == ("urn:bwb:BWBR0004770:artikel:36:lid:3", "urn:bwb:BWBR0004770:artikel:36")
    assert Wetsverwijzing(0, 1, REGELING, bwb_id=IW).bron_iri == "urn:bwb:BWBR0004770"
    assert Wetsverwijzing(0, 1, ARTIKEL, artikel="4").bron_iri == ""


def test_een_kaal_artikel_krijgt_de_regeling_uit_titel_of_kop_als_afgeleid():
    regeling = regeling_uit(["Beleidsnotitie uitstel onder de Invorderingswet 1990 (fictief)"], NAMEN)
    assert regeling == IW
    tekst = "Artikel 25 regelt het uitstel; artikel 6:7 Awb de termijn."
    [a, b] = met_context(herken(tekst, NAMEN), regeling)
    assert (a.bwb_id, a.artikel, a.afgeleid, b.bwb_id, b.afgeleid) == (IW, "25", True, AWB, False)
    assert met_context(herken(tekst, NAMEN), "") == herken(tekst, NAMEN)


def test_twee_regelingen_in_de_titel_leiden_niets_af():
    assert regeling_uit(["Wijziging van de Invorderingswet 1990 en de Algemene wet bestuursrecht"], NAMEN) == ""
    assert regeling_uit([None, ""], NAMEN) == ""


def test_een_kaal_bw_artikel_in_een_titel_over_het_bw_draagt_het_boek():
    [v] = met_context(herken("zie artikel 6:162.", NAMEN), BW6)
    assert (v.bwb_id, v.artikel, v.afgeleid) == (BW6, "162", True)


def test_regelingnamen_zijn_de_vormen_van_graph_qa():
    """De vormen verhuisden uit graph-qa (`agent/buiten_graaf.py`); hun kandidaten bleven gelijk."""
    assert regelingnamen.kandidaten("Wat zegt art. 1 Pw over de Wet op de loonbelasting 1964 ook, en 7:610 BW?") == [
        ("Pw", "Pw", "1"),
        ("Wet op de loonbelasting 1964", "Wet op de loonbelasting 1964", ""),
        ("7:610 BW", "Burgerlijk Wetboek Boek 7", "610")]
    assert regelingnamen.titel("Wet tegenbewijsregeling box 3.") == "Wet tegenbewijsregeling box 3"
