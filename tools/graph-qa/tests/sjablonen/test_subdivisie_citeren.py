"""Een gelezen subdivisie van een beleidsregel is te citeren (eindmeting spoor X, BK-05, 4 dec 2026).

Lex las de Leidraad Invordering 2008 bij divisie 25, 25.1, 25.4, 25.5 en 25.6: allemaal containers. `get_bepaling` gaf per
subdivisie alleen de eerste 200 tekens, en een subdivisie hangt niet onder de iri van haar ouder (25 is `…:artikel:25`,
25.1 is `…:id:BWBR0024096%2FCirculaire.divisie25%2F…`). Alle negen passages vielen weg. Nu draagt een subdivisie haar
tekst, en telt een passage in een subdivisie onder de bepaling die haar bevat, met de subdivisie als vindplaats.
"""
from __future__ import annotations

import json

import pytest

from agent.resultaat import VOORPROEF
from agent.sjablonen import duiding
from agent.sjablonen.vullen import Onvulbaar, bevat, bron_rijen, subdivisies
from agent.tools import MAX_SUBTEKST, dispatch
from tests.fakes import FakeGraph

LEIDRAAD = "BWBR0024096"
D25 = f"urn:bwb:{LEIDRAAD}:artikel:25"
ID = f"urn:bwb:{LEIDRAAD}:id:{LEIDRAAD}%2FCirculaire.divisie25"
D251 = ID + "%2FCirculaire.divisie25.1"
D2511 = D251 + "%2FCirculaire.divisie25.1.1"
D2513 = D251 + "%2FCirculaire.divisie25.1.3"
D2514 = D251 + "%2FCirculaire.divisie25.1.4"
TEKST_2511 = ("Bij de beoordeling van een verzoek om uitstel van betaling gaat de ontvanger uit van de betalingscapaciteit "
              "van de belastingschuldige.")
TEKST_2513 = "De ontvanger wijst een verzoek om uitstel af als de belastingschuldige niet meewerkt aan het onderzoek."


def _tsv(kop: list[str], *rijen: list[str]) -> str:
    regels = ["\t".join(f"?{k}" for k in kop)] + ["\t".join(f'"{w}"' if w else "" for w in r) for r in rijen]
    return json.dumps("\n".join(regels))


KOP = ["node", "nummer", "tekst", "label", "sub", "subnummer", "sublabel", "subtekst", "subdieper"]


def _graaf(bepalingen: dict[str, list[list[str]]]):
    def antwoord(query: str) -> str:
        if "heeftOnderdeel+" in query:
            return _tsv(["o", "onummer", "otekst", "ovolg"])
        nummer = next(n for n in sorted(bepalingen, key=len, reverse=True) if f'bwb:nummer "{n}"' in query)
        return _tsv(KOP, *bepalingen[nummer])
    return antwoord


LANG = "x " * (MAX_SUBTEKST // 2 + 10)
GRAAF = _graaf({
    "25": [[D25, "25", "", "Uitstel van betaling", D251, "25.1", "Algemene uitgangspunten", "", "true"]],
    "25.1": [[D251, "25.1", "", "Algemene uitgangspunten", D2511, "25.1.1", "Betalingscapaciteit", TEKST_2511, "false"],
             [D251, "25.1", "", "Algemene uitgangspunten", D2513, "25.1.3", "Redenen afwijzing", TEKST_2513, "true"],
             [D251, "25.1", "", "Algemene uitgangspunten", D2514, "25.1.4", "Lang", LANG.strip(), "false"]],
})


def _lees(nummer: str) -> str:
    return dispatch("get_bepaling", FakeGraph(results=GRAAF), {"bwb_id": LEIDRAAD, "nummer": nummer})


def test_een_subdivisie_draagt_haar_tekst_en_een_te_lange_alleen_het_begin():
    uit = json.loads(_lees("25.1"))
    rijen = {r["sub"]: r for r in uit["resultaten"]}
    assert rijen[D2511]["tekst"] == TEKST_2511 and VOORPROEF not in rijen[D2511] and "openen" not in rijen[D2511]
    # Een subdivisie met eigen onderdelen of subdivisies: haar tekst hier is alleen de aanhef.
    assert rijen[D2513]["openen"] == {"tool": "get_bepaling", "args": {"bwb_id": LEIDRAAD, "nummer": "25.1.3"}}
    assert "tekst" not in rijen[D2514] and len(rijen[D2514][VOORPROEF]) == 200
    assert rijen[D2514]["openen"]["args"]["nummer"] == "25.1.4"
    assert "citeer uit een subdivisie" in uit["toelichting"]


def test_een_subdivisie_hangt_onder_haar_bepaling_ook_over_twee_niveaus():
    trace = [("get_bepaling", _lees("25")), ("get_bepaling", _lees("25.1"))]
    boven = subdivisies(trace)
    assert boven[D251] == D25 and boven[D2513] == D251
    assert bevat(boven, D2513, D25) and bevat(boven, D2513, D251) and not bevat(boven, D2511, D2513)
    assert TEKST_2513 in bron_rijen(trace)[D2513]["tekst"]


@pytest.mark.parametrize("aangewezen", [D25, D251, D2513])
def test_een_passage_in_een_subdivisie_is_een_citaat_met_de_subdivisie_als_vindplaats(aangewezen):
    trace = [("get_bepaling", _lees("25")), ("get_bepaling", _lees("25.1"))]
    antwoord = duiding.vul({"kort_antwoord": "De ontvanger kan een verzoek afwijzen.", "twijfel": [],
                            "onderbouwing": [{"bepaling": aangewezen, "van": "De ontvanger wijst", "tot": "aan het onderzoek.",
                                              "waarom": "De reden voor afwijzen."}]}, trace)
    citaat = next(b for b in antwoord.blokken if getattr(b, "items", None)).items[0]
    assert citaat.tekst == TEKST_2513
    assert citaat.vindplaats.iri == D2513 and citaat.vindplaats.label == "Artikel 25.1.3"
    assert [d.iri for d in antwoord.doelen] == [D2513]


def test_alleen_het_begin_is_geen_tekst_om_uit_te_citeren():
    trace = [("get_bepaling", _lees("25.1"))]
    with pytest.raises(Onvulbaar):
        duiding.vul({"kort_antwoord": "Lang.", "twijfel": [],
                     "onderbouwing": [{"bepaling": D2514, "van": "x x x", "tot": "x x x", "waarom": "."}]}, trace)
