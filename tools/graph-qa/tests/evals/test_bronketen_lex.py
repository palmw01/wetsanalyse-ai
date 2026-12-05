"""De ketenset met Lex (`eval/bronketen_lex.py`, X0b met model): de herkenning, de scorer en de bewaarde metingen.

Geen model en geen acceptatie: de scorer krijgt een opname, de bewaarde metingen herscoren tot dezelfde uitslagen.
"""
from __future__ import annotations

import json
import re

import pytest

from eval import bronketen, bronketen_lex
from eval.wortel import WORTEL

METINGEN = WORTEL / "docs" / "architectuur" / "metingen"


@pytest.fixture(scope="module")
def ketenset() -> dict:
    return bronketen.laad_set()


@pytest.fixture(scope="module")
def herkenning() -> dict:
    return bronketen_lex.laad_herkenning()


# --- de herkenning ---------------------------------------------------------------------------------------------------

def test_de_herkenning_hoort_bij_de_set_en_dekt_elke_gemeten_schakel(ketenset, herkenning):
    assert herkenning["set"] == ketenset["versie"]
    assert set(herkenning["casussen"]) == {c["casus_id"] for c in ketenset["casussen"]}
    for c in ketenset["casussen"]:
        regels = herkenning["casussen"][c["casus_id"]]
        assert len(regels) == len(c["schakels"]), c["casus_id"]
        for s, regel in zip(c["schakels"], regels, strict=True):
            # Een schakel die de api vraagt (een fictief document), meet deze meting niet: geen patroon.
            assert (regel is None) == (s.get("vereist") == "api"), c["casus_id"]
            if regel:
                assert set(regel) <= {"een_van", "en"} and regel["een_van"], c["casus_id"]
                for p in regel["een_van"] + regel.get("en", []):
                    re.compile(p)


# --- de scorer -------------------------------------------------------------------------------------------------------

def _casus(*schakels, anker="urn:bwb:BWBR0000001:artikel:9", **rest) -> dict:
    return {"casus_id": "T-01", "soort": "beleidsregel", "niveau": "makkelijk", "anker": {"bron": anker},
            "schakels": list(schakels), **rest}


def _schakel(naar, tool="verwijst_naar_deze", args=None, **rest) -> dict:
    return {"naar": naar, "verbinding": "werkt_uit_gepubliceerd", "label": "x",
            "aanroepen": [{"tool": tool, "args": args or {"bwb_id": "BWBR0000001", "artikel": "9"}}], **rest}


def _beurt(tekst="", doelen=(), bronnen=(), aanroepen=(), rondes=3) -> dict:
    return {"casus_id": "T-01", "modelrondes": rondes, "toolaanroepen": list(aanroepen), "profiel": "centraal",
            "uitkomst": "klaar", "grounding": "gegrond",
            "tokens": {"invoer": 1, "uitvoer": 100, "cache_lees": 1000, "cache_schrijf": 10},
            "antwoord": {"tekst": tekst, "doelen": list(doelen), "bronnen": list(bronnen)}}


def _h(regels, **rest) -> dict:
    return {"casussen": {"T-01": regels}, **rest}


def _aanroep(tool, ronde=1, **doel) -> dict:
    return {"ronde": ronde, "tool": tool, "doel": doel, "status": "ok", "aantal": 1, "has_more": False}


def test_een_schakel_is_bereikt_via_de_id_of_via_de_tekst_en_anders_gemist():
    c = _casus(_schakel("urn:bwb:BWBR0000002:artikel:9"), _schakel("urn:bwb:BWBR0000003"),
               _schakel("urn:bwb:BWBR0000004"))
    regels = [None, {"een_van": ["Leidraad X"]}, {"een_van": ["Besluit Y"]}]
    b = _beurt(tekst="Zie de Leidraad X.", doelen=["urn:bwb:BWBR0000001:artikel:9"],
               bronnen=["urn:bwb:BWBR0000002:artikel:9:lid:1"])
    uit = bronketen_lex.scoor_beurt(c, _h(regels), b)
    assert [(s["uitkomst"], s["via"]) for s in uit["schakels"]] == [("bereikt", "id"), ("bereikt", "tekst"),
                                                                     ("gemist", None)]
    assert uit["pad"] == "onderbroken" and uit["tokens"] == 1111


def test_een_leemte_is_juist_als_het_antwoord_haar_noemt():
    c = _casus(_schakel(None, leemte=True, tool="zoek_standpunten"))
    regel = [{"een_van": ["geen[^.]{0,40}standpunt"]}]
    assert bronketen_lex.scoor_beurt(c, _h(regel), _beurt("Er is geen gepubliceerd standpunt."))["pad"] == "volledig"
    gemist = bronketen_lex.scoor_beurt(c, _h(regel), _beurt("Het standpunt KG:1 zegt dit."))
    assert gemist["schakels"][0]["uitkomst"] == "leemte_gemist"


def test_een_fictief_document_is_niet_gemeten():
    c = _casus(_schakel("fictief:KB-X", tool="zoek_in_document", args={"vraag": "x"}, vereist="api"),
               _schakel("urn:bwb:BWBR0000002"), fictief={"id": "fictief:KB-X"})
    uit = bronketen_lex.scoor_beurt(c, _h([None, None]), _beurt(bronnen=["urn:bwb:BWBR0000002:artikel:1"]))
    assert [s["uitkomst"] for s in uit["schakels"]] == ["niet_gemeten", "bereikt"]
    assert uit["pad"] == "niet_volledig_gemeten"


def test_een_kenmerk_moet_in_de_tekst_staan_bij_een_treffer_op_id():
    c = _casus(_schakel("Stb.2023-499", tool="geldigheid", kenmerk="vervallen"))
    zonder = bronketen_lex.scoor_beurt(c, _h([None]), _beurt("Zie Stb.2023-499.", bronnen=["Stb.2023-499"]))
    met = bronketen_lex.scoor_beurt(c, _h([None]), _beurt("Vervallen bij Stb.2023-499.", bronnen=["Stb.2023-499"]))
    assert (zonder["schakels"][0]["uitkomst"], met["schakels"][0]["uitkomst"]) == ("gemist", "bereikt")


def test_en_patronen_moeten_allemaal_treffen():
    c = _casus(_schakel("x:1"))
    regel = [{"een_van": ["Stb 2015, 455"], "en": ["vervallen"]}]
    assert bronketen_lex.scoor_beurt(c, _h(regel), _beurt("Stb 2015, 455"))["schakels"][0]["uitkomst"] == "gemist"
    assert bronketen_lex.scoor_beurt(c, _h(regel), _beurt("vervallen bij Stb 2015, 455"))["pad"] == "volledig"


def test_geraadpleegd_vraagt_dezelfde_tool_met_hetzelfde_doel():
    c = _casus(_schakel("urn:bwb:BWBR0000002"))
    ander_artikel = _beurt(aanroepen=[_aanroep("verwijst_naar_deze", bwb_id="BWBR0000001", artikel="10")])
    zelfde = _beurt(aanroepen=[_aanroep("verwijst_naar_deze", bwb_id="BWBR0000001", artikel="9")])
    assert bronketen_lex.scoor_beurt(c, _h([None]), ander_artikel)["schakels"][0]["geraadpleegd"] is False
    assert bronketen_lex.scoor_beurt(c, _h([None]), zelfde)["schakels"][0]["geraadpleegd"] is True


def test_het_anker_is_juist_als_de_eerste_aanroep_met_een_doel_erheen_gaat():
    c = _casus(_schakel("urn:bwb:BWBR0000002"))
    juist = _beurt(aanroepen=[_aanroep("search_wetgeving"), _aanroep("get_artikel", 2, bwb_id="BWBR0000001",
                                                                       artikel="9")])
    later = _beurt(aanroepen=[_aanroep("get_artikel", 1, bwb_id="BWBR0000001", artikel="8"),
                              _aanroep("get_lid", 3, bwb_id="BWBR0000001", artikel="9", lid="1")])
    nooit = _beurt(aanroepen=[_aanroep("get_artikel", 1, bwb_id="BWBR0000005", artikel="9")])
    assert [(u["anker_juist"], u["anker_ronde"]) for u in
            (bronketen_lex.scoor_beurt(c, _h([None]), b) for b in (juist, later, nooit))] == [(True, 2), (False, 3),
                                                                                          (False, None)]
    regeling = _casus(_schakel("urn:bwb:BWBR0000002"), anker="urn:bwb:BWBR0000001")
    assert bronketen_lex.scoor_beurt(regeling, _h([None]), later)["anker_juist"] is True


def test_de_rang_vraagt_het_anker_voor_de_eerste_lagere_laag():
    c = _casus(_schakel("urn:bwb:BWBR0000002"), anker="urn:bwb:BWBR0000001:artikel:9")
    c["anker"]["label"] = "Wet X, artikel 9"
    h = _h([None], ankers={"BWBR0000001": ["Wet X"]}, lagen=["Leidraad", "ECLI:"])
    uit = [bronketen_lex.scoor_beurt(c, h, _beurt(t))["rang_gerespecteerd"] for t in
           ("Artikel 9 Wet X regelt dit; de Leidraad werkt het uit.", "De Leidraad zegt het; zie Wet X.",
            "Alleen de Leidraad.", "Wet X, en verder niets.")]
    assert uit == [True, False, False, None]
    # Een laag die het anker zelf is (de Leidraad als anker), telt niet als lagere laag.
    leidraad = _casus(_schakel("ECLI:NL:HR:2000:X"), anker="urn:bwb:BWBR0000001")
    leidraad["anker"]["label"] = "Leidraad X"
    h2 = _h([None], ankers={"BWBR0000001": ["Leidraad X"]}, lagen=["Leidraad", "ECLI:"])
    assert bronketen_lex.scoor_beurt(leidraad, h2, _beurt("De Leidraad X wordt genoemd in ECLI:NL:HR:2000:X."))[
        "rang_gerespecteerd"] is True


def test_een_divisie_van_een_beleidsregel_telt_voor_het_artikelnummer():
    c = _casus(_schakel("urn:bwb:BWBR0024096:artikel:25"))
    divisie = "urn:bwb:BWBR0024096:id:BWBR0024096%2FCirculaire.divisie25%2FCirculaire.divisie25.1"
    assert bronketen_lex.scoor_beurt(c, _h([None]), _beurt(bronnen=[divisie]))["pad"] == "volledig"
    ander = "urn:bwb:BWBR0024096:id:BWBR0024096%2FCirculaire.divisie250"
    assert bronketen_lex.scoor_beurt(c, _h([None]), _beurt(bronnen=[ander]))["pad"] == "onderbroken"


def test_zonder_antwoord_noemt_een_beurt_niets_ook_niet_haar_bronnen():
    c = _casus(_schakel("urn:bwb:BWBR0000002"), _schakel(None, leemte=True))
    b = _beurt("Ik kon deze vraag niet binnen de beurtlimiet afronden.", bronnen=["urn:bwb:BWBR0000002"])
    uit = bronketen_lex.scoor_beurt(c, _h([None, {"een_van": ["niet"]}]), b)
    assert [s["uitkomst"] for s in uit["schakels"]] == ["gemist", "leemte_gemist"]
    assert uit["rang_gerespecteerd"] is None


def test_een_verwante_bron_telt_apart_en_niet_als_bereikt():
    c = _casus({**_schakel("ECLI:NL:HR:2006:AW2093"), "verbinding": "past_toe"})
    h = _h([{"een_van": ["AW2093"]}], verwant={"past_toe": "ECLI:NL:{instantie}:\\d{4}:\\w+"})
    hr = bronketen_lex.scoor_beurt(c, h, _beurt("Zie ECLI:NL:HR:2026:586."))["schakels"][0]
    rb = bronketen_lex.scoor_beurt(c, h, _beurt("Zie ECLI:NL:RBAMS:2026:1."))["schakels"][0]
    assert (hr["uitkomst"], hr["verwant"], rb["verwant"]) == ("gemist", True, False)


def test_uit_bericht_neemt_de_velden_van_het_bewaarde_bericht():
    bericht = {
        "run_id": "r1", "tekst": "Antwoord", "bronnen": [{"iri": "urn:bwb:BWBR0000001:artikel:9"}, {"label": "x"}],
        "antwoord": {"doelen": [{"iri": "urn:bwb:BWBR0000001:artikel:9", "label": "a"}]},
        "tool_executions": [{"ronde": 1, "tool": "get_artikel", "doel": {"bwb_id": "BWBR0000001"}, "status": "ok",
                             "aantal": 2, "has_more": False, "duur_ms": 5}],
        "grounding": {"niveau": "gegrond"},
        "contextopbouw": {"som": {"invoer": 1, "uitvoer": 2, "cache_lees": 3, "cache_schrijf": 4},
                          "aanroepen": [{}, {}], "agenten": [{"profiel_id": "centraal_breed"}]},
    }
    uit = bronketen_lex.uit_bericht("T-01", "g1", bericht)
    assert uit["modelrondes"] == 2 and uit["profiel"] == "centraal_breed" and uit["uitkomst"] == "klaar"
    assert uit["antwoord"]["bronnen"] == ["urn:bwb:BWBR0000001:artikel:9"]
    assert uit["toolaanroepen"][0] == {"ronde": 1, "tool": "get_artikel", "doel": {"bwb_id": "BWBR0000001"},
                                       "status": "ok", "aantal": 2, "has_more": False}
    assert bronketen_lex.uit_bericht("T-01", "g1", {})["uitkomst"] == "zonder_antwoord"


def _set_en_opname():
    s = {"versie": "test", "casussen": [_casus(_schakel("urn:bwb:BWBR0000002"),
                                               _schakel(None, leemte=True, tool="zoek_standpunten"))]}
    s["casussen"][0]["schakels"][0]["label"] = "Het besluit"
    herkenning = {"casussen": {"T-01": [None, {"een_van": ["geen standpunt"]}]}}
    opname = {"schema": "bronketen-lex-opname-1", "set": "test",
              "beurten": [_beurt("Er is geen standpunt.", doelen=["urn:bwb:BWBR0000001:artikel:9"],
                                 bronnen=["urn:bwb:BWBR0000002:artikel:1"],
                                 aanroepen=[_aanroep("get_artikel", bwb_id="BWBR0000001", artikel="9")])]}
    return s, herkenning, opname


def test_het_rapport_noemt_de_maten_en_elke_schakel():
    s, herkenning, opname = _set_en_opname()
    uit = bronketen_lex.scoor(s, herkenning, opname)
    t = uit["totaal"]
    assert (t["volledig_pad"], t["anker_juist"], t["rang_gerespecteerd"], t["tokens_totaal"], t["rang_gemeten"]) == (1, 1, 0, 1111, 0)
    tekst = bronketen_lex.rapport(uit, s)
    assert "2 van 2 genoemd" in tekst and "juiste anker als eerste doel: 1 van 1" in tekst
    assert "1. werkt_uit_gepubliceerd → Het besluit: **bereikt** (via id); tool niet aangeroepen" in tekst
    assert "**leemte_juist**" in tekst and "| beleidsregel | 1/1 |" in tekst


def test_main_scoort_een_meetmap(tmp_path, monkeypatch, capsys):
    s, herkenning, opname = _set_en_opname()
    (tmp_path / bronketen_lex.OPNAME).write_text(json.dumps(opname), encoding="utf-8")
    monkeypatch.setattr(bronketen, "versienaam", lambda versie: versie)
    monkeypatch.setattr(bronketen, "laad_versie", lambda versie: s)
    monkeypatch.setattr(bronketen_lex, "laad_herkenning_versie", lambda versie: herkenning)
    bronketen_lex.main([str(tmp_path)])
    assert {p.name for p in tmp_path.iterdir()} == {bronketen_lex.OPNAME, "uitslagen.json", "rapport.md"}
    assert "Ketenset met Lex" in capsys.readouterr().out


# --- de bewaarde metingen --------------------------------------------------------------------------------------------

METINGMAPPEN = sorted(p for p in METINGEN.glob("bronketen-*") if (p / bronketen_lex.OPNAME).exists())


def test_er_is_een_meting_met_lex_vastgelegd():
    assert METINGMAPPEN, "de nulmeting met Lex hoort als meetmap in het meetlogboek"


@pytest.mark.parametrize("map_", METINGMAPPEN, ids=lambda p: p.name)
def test_herscoren_van_een_bewaarde_meting_met_lex_geeft_dezelfde_uitslagen(map_):
    """Elke meetmap scoort op de versie van de set die haar opname noemt."""
    opname = json.loads((map_ / bronketen_lex.OPNAME).read_text(encoding="utf-8"))
    bewaard = json.loads((map_ / "uitslagen.json").read_text(encoding="utf-8"))
    ketenset = bronketen.laad_versie(opname["set"])
    herkenning = bronketen_lex.laad_herkenning_versie(opname["set"])
    assert opname["set"] == ketenset["versie"] == herkenning["set"] == bewaard["set"]
    assert bronketen_lex.scoor(ketenset, herkenning, opname) == bewaard
