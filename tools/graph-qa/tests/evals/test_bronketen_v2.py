"""Versie 2 van de ketenset (`set-v2.json`, `herkenning-v2.json`): meer verdedigbare bronnen tellen goed.

v1 blijft voor de metingen die erop gescoord zijn; het script kiest de versie uit de opname of met `--set`.
"""
from __future__ import annotations

import json
import re

import pytest

from eval import bronketen, bronketen_lex
from eval.wortel import WORTEL

METINGEN = WORTEL / "docs" / "architectuur" / "metingen"
HERSCORING = METINGEN / "bronketen-2026-12-04-set-v2"
HERZIEN = {"BK-07", "BK-17", "BK-20"}


@pytest.fixture(scope="module")
def v1() -> dict:
    return bronketen.laad_versie("v1")


@pytest.fixture(scope="module")
def v2() -> dict:
    return bronketen.laad_versie("v2")


def test_de_versies_hebben_een_eigen_bestand_en_een_onbekende_versie_is_een_fout(v1, v2):
    assert v1 == bronketen.laad_set() and v1["versie"] == "bench-bronketen-v1"
    assert v2["versie"] == bronketen.NIEUWSTE == "bench-bronketen-v2"
    assert bronketen.versienaam("v2") == bronketen.versienaam("bench-bronketen-v2") == "bench-bronketen-v2"
    with pytest.raises(ValueError, match="onbekende versie"):
        bronketen.versienaam("v9")


def test_v2_wijkt_alleen_af_in_de_drie_herziene_ketens_en_noemt_ze(v1, v2):
    een = {c["casus_id"]: c for c in v1["casussen"]}
    twee = {c["casus_id"]: c for c in v2["casussen"]}
    assert set(een) == set(twee)
    assert {k for k in een if een[k] != twee[k]} == HERZIEN == set(v2["herzien"]["casussen"])
    assert v2["verwachting"]["status"] == "concept"


def test_v2_houdt_de_aanroepen_van_v1_zodat_een_oude_opname_herscoorbaar_blijft(v1, v2):
    """Een herziene schakel mag aanroepen toevoegen, niet weghalen of wijzigen: de opname zonder model kent ze."""
    een = {c["casus_id"]: c for c in v1["casussen"]}
    for c in v2["casussen"]:
        for oud, nieuw in zip(een[c["casus_id"]]["schakels"], c["schakels"], strict=True):
            assert nieuw["aanroepen"][: len(oud["aanroepen"])] == oud["aanroepen"], c["casus_id"]


def test_een_alternatief_heeft_de_vorm_van_een_id_en_het_anker_van_een_artikel(v2):
    for c in v2["casussen"]:
        for a in c["anker"].get("ook", []):
            assert re.fullmatch(r"urn:bwb:BWBR\d{7}:artikel:\w+", a["bron"]) and a["label"], c["casus_id"]
        for s in c["schakels"]:
            for d in s.get("ook", []):
                assert re.fullmatch(r"(urn:bwb:BWBR\d{7}(:artikel:\w+)?|ECLI:NL:[A-Z]+:\d{4}:\w+)", d), (c["casus_id"], d)
                assert d != s["naar"]


def test_de_herkenning_van_v2_hoort_bij_v2_en_dekt_elke_gemeten_schakel(v2):
    h = bronketen_lex.laad_herkenning_versie("v2")
    assert h["set"] == v2["versie"]
    for c in v2["casussen"]:
        regels = h["casussen"][c["casus_id"]]
        assert len(regels) == len(c["schakels"])
        for s, regel in zip(c["schakels"], regels, strict=True):
            assert (regel is None) == (s.get("vereist") == "api")
            for p in (regel or {}).get("een_van", []):
                re.compile(p)


def test_doelen_van_geeft_naar_en_de_alternatieven():
    assert bronketen.doelen_van({"naar": "a", "ook": ["b", "c"]}) == ["a", "b", "c"]
    assert bronketen.doelen_van({"naar": None, "leemte": True}) == []


def test_zonder_model_telt_een_alternatief_als_bereikt():
    s = {"naar": "urn:bwb:BWBR0000001:artikel:1", "ook": ["urn:bwb:BWBR0000002:artikel:5"], "verbinding": "verwijst_naar",
         "aanroepen": [{"tool": "verwijst_naar_deze", "args": {"bwb_id": "BWBR0000001", "artikel": "1"}}]}
    sleutel = bronketen._sleutel(s["aanroepen"][0])
    pagina = {"status": "ok", "leeg": False, "gevonden": ["urn:bwb:BWBR0000002:artikel:5"]}
    assert bronketen.scoor_schakel(s, {sleutel: [pagina]})["uitkomst"] == "bereikt"
    assert bronketen.scoor_schakel({**s, "ook": []}, {sleutel: [pagina]})["uitkomst"] == "gemist"


def _beurt(bronnen=(), aanroepen=()) -> dict:
    return {"casus_id": "T-01", "modelrondes": 2, "toolaanroepen": list(aanroepen), "uitkomst": "klaar",
            "tokens": {"invoer": 0, "uitvoer": 0, "cache_lees": 0, "cache_schrijf": 0},
            "antwoord": {"tekst": "", "doelen": [], "bronnen": list(bronnen)}}


def test_met_lex_telt_een_alternatieve_bron_en_een_alternatief_anker():
    casus = {"casus_id": "T-01", "soort": "leemte", "niveau": "makkelijk",
             "anker": {"bron": "urn:bwb:BWBR0000001:artikel:16",
                       "ook": [{"bron": "urn:bwb:BWBR0000001:artikel:21", "label": "x"}]},
             "schakels": [{"naar": "urn:bwb:BWBR0000009:artikel:5", "ook": ["urn:bwb:BWBR0000008:artikel:9a"],
                           "verbinding": "verwijst_naar", "aanroepen": []}]}
    beurt = _beurt(bronnen=["urn:bwb:BWBR0000008:artikel:9a:o:c"],
                   aanroepen=[{"ronde": 1, "tool": "get_artikel", "doel": {"bwb_id": "BWBR0000001", "artikel": "21"}}])
    uit = bronketen_lex.scoor_beurt(casus, {"casussen": {}}, beurt)
    assert uit["schakels"][0]["uitkomst"] == "bereikt" and uit["schakels"][0]["via"] == "id"
    assert uit["anker_juist"] is True and uit["anker_ronde"] == 1
    zonder = {**casus, "anker": {"bron": casus["anker"]["bron"]}}
    assert bronketen_lex.scoor_beurt(zonder, {"casussen": {}}, beurt)["anker_juist"] is False


def test_main_herscoort_op_een_andere_versie_alleen_naar_een_eigen_map(tmp_path):
    bron = METINGEN / "bronketen-2026-12-04-hermeting"
    with pytest.raises(SystemExit):
        bronketen_lex.main([str(bron), "--set", "v2"])
    bronketen_lex.main([str(bron), "--set", "v2", "--uit", str(tmp_path / "v2")])
    assert json.loads((tmp_path / "v2" / "uitslagen.json").read_text())["set"] == "bench-bronketen-v2"


@pytest.mark.parametrize("naam,map_", [("nulmeting", "bronketen-2026-12-04-met-lex"),
                                       ("eindmeting", "bronketen-2026-12-04-eindmeting"),
                                       ("hermeting", "bronketen-2026-12-04-hermeting")])
def test_de_vastgelegde_herscoring_op_v2_volgt_uit_de_opname(naam, map_, v2):
    opname = json.loads((METINGEN / map_ / bronketen_lex.OPNAME).read_text(encoding="utf-8"))
    bewaard = json.loads((HERSCORING / naam / "uitslagen.json").read_text(encoding="utf-8"))
    assert bronketen_lex.scoor(v2, bronketen_lex.laad_herkenning_versie("v2"), opname) == bewaard


def test_de_vastgelegde_herscoring_zonder_model_op_v2_volgt_uit_de_opname(v2):
    opname = json.loads((METINGEN / "bronketen-2026-12-04-zonder-model" / "opname.json").read_text(encoding="utf-8"))
    bewaard = json.loads((HERSCORING / "zonder-model" / "uitslagen.json").read_text(encoding="utf-8"))
    assert bronketen.scoor(v2, opname) == bewaard
