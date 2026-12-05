"""De ketenset van spoor X (X0b) en haar meting zonder model (`eval/bronketen.py`).

Drie dingen: de vorm van de set (twintig ketens, de soorten van het plan, alleen tools en argumenten die bestaan), de
scorer met een nep-aanroeper (bereikt, gemist, leemte, niet gemeten, fout, vervolg), en de bewaarde metingen: herscoren
van hun opname geeft dezelfde uitslagen. Geen graaf en geen model. Een registertest: een tool die van naam verandert of
een argument dat verdwijnt, maakt hem rood (`scripts/snelle_poort.sh`).
"""
from __future__ import annotations

import json
import re

import pytest

from agent import tools
from eval import bronketen
from eval.wortel import WORTEL

SET_PAD = WORTEL / "docs" / "lex-bench" / "bronketen" / "set.json"
METINGEN = WORTEL / "docs" / "architectuur" / "metingen"

#: De ketensoorten van plan-kennis-retrieval §6, X0b.
KETENSOORTEN = {"delegatie", "beleidsregel", "uitspraak", "standpunt", "kennisbank", "vervallen", "peildatum", "leemte"}
#: De vormen van een bron-id (plan §3.2), plus een fictief document dat niet in de repo staat.
ID_VORMEN = (
    r"urn:bwb:BWBR\d{7}(:[\w.%:-]+)?",
    r"bwbt:BWBR\d{7}:[\d-]+_\d+:[\w.:%-]+",
    r"ECLI:NL:[A-Z]+:(\d{4}:[\w.]+)?",
    r"kg:\d{3}:\d{4}:\d+",
    r"kst-\d+(-[\w]+)?",
    r"Stb\.\d{4}-\d+",
    r"fictief:[A-Z0-9-]+",
)


@pytest.fixture(scope="module")
def ketenset() -> dict:
    return json.loads(SET_PAD.read_text(encoding="utf-8"))


def _schakels(ketenset: dict):
    for c in ketenset["casussen"]:
        for s in c["schakels"]:
            yield c, s


# --- de vorm van de set ----------------------------------------------------------------------------------------------

def test_twintig_ketens_met_elke_soort_van_het_plan(ketenset):
    assert ketenset["meetas"] == "bronketen" and re.fullmatch(r"bench-bronketen-v\d+", ketenset["versie"])
    ids = [c["casus_id"] for c in ketenset["casussen"]]
    assert ids == [f"BK-{i:02d}" for i in range(1, 21)]
    assert set(ketenset["ketensoorten"]) == KETENSOORTEN
    per_soort = {s: sum(1 for c in ketenset["casussen"] if c["soort"] == s) for s in KETENSOORTEN}
    assert all(n >= 2 for n in per_soort.values()), per_soort


def test_de_verwachting_is_concept_tot_een_jurist_haar_vaststelt(ketenset):
    v = ketenset["verwachting"]
    assert v["status"] in {"concept", "vastgesteld"}
    assert (v["status"] == "vastgesteld") == bool(v["vastgesteld_door"])
    for c in ketenset["casussen"]:
        assert c["niveau"] in {"makkelijk", "gemiddeld", "moeilijk"} and c["gebruik"] == "ontwikkeling", c["casus_id"]


def test_elke_schakel_heeft_een_bekende_verbinding_en_een_id_in_een_bekende_vorm(ketenset):
    for c, s in _schakels(ketenset):
        assert s["verbinding"] in ketenset["verbindingen"], (c["casus_id"], s["verbinding"])
        if s.get("leemte"):
            assert s["naar"] is None, c["casus_id"]
            continue
        assert any(re.fullmatch(v, s["naar"]) for v in ID_VORMEN), (c["casus_id"], s["naar"])
        assert s["label"], c["casus_id"]


def test_elke_keten_noemt_meer_dan_een_laag_of_een_leemte(ketenset):
    """Een ketenvraag gaat over meer dan één bron: twee of meer schakels, of één schakel die een laag oversteekt."""
    for c in ketenset["casussen"]:
        assert c["schakels"], c["casus_id"]
        if len(c["schakels"]) == 1:
            assert c["schakels"][0]["verbinding"] in {"werkt_uit_gepubliceerd", "past_toe", "gaat_over"}, c["casus_id"]


def test_aanroepen_gebruiken_alleen_tools_en_argumenten_die_bestaan(ketenset):
    """Het register: een hernoemde tool of een verdwenen argument maakt de set stil onmeetbaar."""
    schema = {t["name"]: t["input_schema"] for t in tools.TOOLS}
    for c, s in _schakels(ketenset):
        assert s["aanroepen"], f"{c['casus_id']}: een schakel zonder aanroep meet niets"
        for a in s["aanroepen"]:
            assert a["tool"] in schema, (c["casus_id"], a["tool"])
            eigen = schema[a["tool"]].get("properties", {})
            assert set(a["args"]) <= set(eigen), (c["casus_id"], a["tool"], set(a["args"]) - set(eigen))
            assert set(schema[a["tool"]].get("required", [])) <= set(a["args"]), (c["casus_id"], a["tool"])


def test_een_schakel_die_de_api_vraagt_zegt_dat_en_alleen_die(ketenset):
    for c, s in _schakels(ketenset):
        documenttool = any(a["tool"] in tools.DOCUMENT_TOOL_NAMEN for a in s["aanroepen"])
        assert documenttool == (s.get("vereist") == "api"), c["casus_id"]


def test_een_fictief_document_staat_er_alleen_als_beschrijving(ketenset):
    """Plan X0b: het fictieve kennisbankstuk komt niet in de repo, alleen een beschrijving."""
    for c in ketenset["casussen"]:
        fictief = c.get("fictief")
        ids = {s["naar"] for s in c["schakels"]} | {s["van"] for s in c["schakels"]}
        heeft_fictief = any(str(i).startswith("fictief:") for i in ids)
        assert heeft_fictief == bool(fictief), c["casus_id"]
        if fictief:
            assert set(fictief) == {"id", "scope", "beschrijving"}, c["casus_id"]
            assert fictief["id"] in ids and fictief["scope"] in {"kennisbank", "eigen"}


# --- de scorer -------------------------------------------------------------------------------------------------------

def _contract(resultaten: list, vervolg: dict | None = None) -> str:
    return json.dumps({"status": "ok", "volledig": vervolg is None, "aantal": len(resultaten), "resultaten": resultaten,
                       **({"vervolg": vervolg} if vervolg else {})})


def _set(*schakels: dict) -> dict:
    return {"versie": "test", "casussen": [{"casus_id": "T-01", "soort": "delegatie", "schakels": list(schakels)}]}


def _schakel(naar, tool="grondslagen", args=None, **rest):
    return {"naar": naar, "verbinding": "berust_op", "label": "x",
            "aanroepen": [{"tool": tool, "args": args or {"bwb_id": "BWBR0000001"}}], **rest}


def _meet(ketenset: dict, antwoorden: dict) -> dict:
    gezien = []

    def aanroep(tool, args):
        gezien.append((tool, args))
        sleutel = tool + json.dumps(args, sort_keys=True)
        uit = antwoorden.get(sleutel)
        return uit.pop(0) if isinstance(uit, list) else (uit if uit is not None else _contract([]))

    opname = bronketen.voer_uit(ketenset, aanroep, wacht=0)
    return {"uit": bronketen.scoor(ketenset, opname), "gezien": gezien, "opname": opname}


def _k(tool, args):
    return tool + json.dumps(args, sort_keys=True)


def test_bereikt_en_gemist_hangen_af_van_de_hele_id():
    s = _set(_schakel("urn:bwb:BWBR0000002"), _schakel("urn:bwb:BWBR0000002:artikel:2", tool="get_context"))
    m = _meet(s, {
        _k("grondslagen", {"bwb_id": "BWBR0000001"}): _contract([{"doel": "urn:bwb:BWBR0000002"}]),
        _k("get_context", {"bwb_id": "BWBR0000001"}): _contract([{"bron": "urn:bwb:BWBR0000002:artikel:25"}]),
    })
    schakels = m["uit"]["casussen"][0]["schakels"]
    assert [x["uitkomst"] for x in schakels] == ["bereikt", "gemist"]
    assert m["uit"]["casussen"][0]["pad"] == "onderbroken"


def test_een_vervolg_wordt_gevolgd_en_de_pagina_geteld():
    s = _set(_schakel("urn:bwb:BWBR0000009", tool="verwijst_naar_deze"))
    eerste = {"bwb_id": "BWBR0000001"}
    tweede = {"bwb_id": "BWBR0000001", "offset": 50}
    m = _meet(s, {
        _k("verwijst_naar_deze", eerste): _contract([{"bron": "urn:bwb:BWBR0000003"}],
                                                   vervolg={"tool": "verwijst_naar_deze", "args": tweede}),
        _k("verwijst_naar_deze", tweede): _contract([{"bron": "urn:bwb:BWBR0000009:artikel:1"}]),
    })
    schakel = m["uit"]["casussen"][0]["schakels"][0]
    assert (schakel["uitkomst"], schakel["pagina"], schakel["nodig"]) == ("bereikt", 2, 2)
    assert m["uit"]["totaal"]["goed_op_pagina_1"] == 0 and m["uit"]["totaal"]["na_pagina_1"] == ["T-01.1 (p. 2)"]


def test_een_leemte_is_juist_bij_een_leeg_resultaat_en_gemist_bij_rijen():
    leeg = _set(_schakel(None, leemte=True))
    assert _meet(leeg, {})["uit"]["casussen"][0]["schakels"][0]["uitkomst"] == "leemte_juist"
    vol = _meet(leeg, {_k("grondslagen", {"bwb_id": "BWBR0000001"}): _contract([{"doel": "iets"}])})
    assert vol["uit"]["casussen"][0]["schakels"][0]["uitkomst"] == "leemte_gemist"


def test_een_bron_die_uit_staat_is_niet_gemeten_en_geen_gemist():
    s = _set(_schakel("urn:bwb:BWBR0000002"),
             _schakel("fictief:KB-X", tool="zoek_in_document", args={"vraag": "x", "scope": "kennisbank"},
                      vereist="api"))
    uit_staat = json.dumps({"status": "error", "reden": "documenten_uit", "melding": "uit"})
    m = _meet(s, {_k("grondslagen", {"bwb_id": "BWBR0000001"}): _contract([{"doel": "urn:bwb:BWBR0000002"}]),
                  _k("zoek_in_document", {"vraag": "x", "scope": "kennisbank"}): uit_staat})
    c = m["uit"]["casussen"][0]
    assert [x["uitkomst"] for x in c["schakels"]] == ["bereikt", "niet_gemeten"]
    assert c["pad"] == "niet_volledig_gemeten"
    t = m["uit"]["totaal"]
    assert (t["recall_gemeten"], t["recall_alle"]) == (1.0, 0.5)


def test_een_tijdelijke_fout_krijgt_een_tweede_poging_en_een_blijvende_is_fout():
    s = _set(_schakel("urn:bwb:BWBR0000002"))
    tijdelijk = "Fout bij tool 'grondslagen' [graaf_onbereikbaar]: weg"
    m = _meet(s, {_k("grondslagen", {"bwb_id": "BWBR0000001"}):
                  [tijdelijk, _contract([{"doel": "urn:bwb:BWBR0000002"}])]})
    assert m["uit"]["casussen"][0]["schakels"][0]["uitkomst"] == "bereikt" and len(m["gezien"]) == 2
    blijvend = _meet(s, {_k("grondslagen", {"bwb_id": "BWBR0000001"}):
                         json.dumps({"status": "error", "reden": "niet_gevonden", "melding": "x"})})
    schakel = blijvend["uit"]["casussen"][0]["schakels"][0]
    assert (schakel["uitkomst"], schakel["reden"]) == ("fout", "niet_gevonden") and len(blijvend["gezien"]) == 1


def test_een_kenmerk_moet_op_dezelfde_pagina_staan():
    s = _set(_schakel("Stb.2023-499", tool="geldigheid", kenmerk="vervallen"))
    zonder = _meet(s, {_k("geldigheid", {"bwb_id": "BWBR0000001"}): _contract([{"bron": "Stb.2023-499",
                                                                               "status": "goed"}])})
    assert zonder["uit"]["casussen"][0]["schakels"][0]["uitkomst"] == "gemist"
    met = _meet(s, {_k("geldigheid", {"bwb_id": "BWBR0000001"}): _contract([{"bron": "Stb.2023-499",
                                                                            "status": "vervallen"}])})
    assert met["uit"]["casussen"][0]["schakels"][0]["uitkomst"] == "bereikt"


def test_staat_in_kent_hele_ids_en_voorvoegsels():
    assert bronketen.staat_in("urn:bwb:BWBR0024096:artikel:25", '"urn:bwb:BWBR0024096:artikel:25:o:1"')
    assert not bronketen.staat_in("urn:bwb:BWBR0024096:artikel:25", '"urn:bwb:BWBR0024096:artikel:250"')
    assert bronketen.staat_in("ECLI:NL:HR:", '"ECLI:NL:HR:2005:AR7930"')
    assert bronketen.staat_in("kst-34220", '"kst-34220-3"') and not bronketen.staat_in("kst-3422", '"kst-34220-3"')


def test_de_opname_bewaart_geen_tekst_van_de_bron():
    s = _set(_schakel("urn:bwb:BWBR0000002"))
    m = _meet(s, {_k("grondslagen", {"bwb_id": "BWBR0000001"}):
                  _contract([{"doel": "urn:bwb:BWBR0000002", "tekst": "letterlijke wettekst"}])})
    assert "letterlijke wettekst" not in json.dumps(m["opname"])


def test_maten_met_model_blijven_leeg_zonder_model():
    m = _meet(_set(_schakel("urn:bwb:BWBR0000002")), {})
    assert all(m["uit"]["casussen"][0][k] is None for k in bronketen.MATEN_MET_MODEL)


# --- de bewaarde metingen --------------------------------------------------------------------------------------------

METINGMAPPEN = sorted(p for p in METINGEN.glob("bronketen-*") if (p / "opname.json").exists())


def test_er_is_een_meting_vastgelegd():
    assert METINGMAPPEN, "de nulmeting zonder model hoort als meetmap in het meetlogboek"


@pytest.mark.parametrize("map_", METINGMAPPEN, ids=lambda p: p.name)
def test_herscoren_van_een_bewaarde_opname_geeft_dezelfde_uitslagen(map_, ketenset):
    """Een wijziging aan de scorer verandert een oude uitkomst niet stil (plan lex-bench §14.5). Verandert de set,
    dan hoort er een nieuwe versie en een nieuwe meting bij."""
    opname = json.loads((map_ / "opname.json").read_text(encoding="utf-8"))
    bewaard = json.loads((map_ / "uitslagen.json").read_text(encoding="utf-8"))
    assert opname["set"] == ketenset["versie"]
    if vorm := opname.get("omgeving"):  # een meting langs de omgevingstool (X2b) scoort de omgezette set
        from eval import bronketen_omgeving

        ketenset = bronketen_omgeving.omgezet(ketenset, vorm)
    assert bronketen.scoor(ketenset, opname) == bewaard


# --- de foutvormen, het rapport en main ------------------------------------------------------------------------------

def test_foutcode_kent_elke_vorm_van_een_fout():
    assert bronketen.foutcode("Fout bij tool 'x' [connector_uit]: uit") == "connector_uit"
    assert bronketen.foutcode("Fout bij tool 'x': kapot") == "tool_fout"
    assert bronketen.foutcode("Onbekende tool: x") == "tool_fout"
    assert bronketen.foutcode(json.dumps({"status": "unavailable"})) == "unavailable"
    assert bronketen.foutcode("gewone tekst") == "" and bronketen.foutcode(_contract([])) == ""


def test_een_schakel_zonder_aanroep_is_gemist_met_reden():
    uit = bronketen.scoor_schakel({"naar": "x", "aanroepen": []}, {})
    assert (uit["uitkomst"], uit["reden"]) == ("gemist", "geen tool legt deze verbinding")


def test_een_leemte_met_alleen_fouten_is_fout():
    s = _set(_schakel(None, leemte=True))
    m = _meet(s, {_k("grondslagen", {"bwb_id": "BWBR0000001"}): "Fout bij tool 'grondslagen' [niet_gevonden]: x"})
    assert m["uit"]["casussen"][0]["schakels"][0]["uitkomst"] == "fout"


def test_tekst_zonder_contract_is_geen_leeg_resultaat_en_heeft_geen_vervolg():
    s = _set(_schakel(None, leemte=True))
    m = _meet(s, {_k("grondslagen", {"bwb_id": "BWBR0000001"}): "geen json"})
    assert m["uit"]["casussen"][0]["schakels"][0]["uitkomst"] == "leemte_gemist"


def _rapportset() -> dict:
    s = _set(_schakel("urn:bwb:BWBR0000002"), _schakel(None, leemte=True, tool="zoek_standpunten",
                                                       args={"bwb_id": "BWBR0000001"}))
    s["casussen"][0]["schakels"][0]["label"] = "Het besluit"
    return s


def test_het_rapport_noemt_de_maten_en_elke_schakel():
    s = _rapportset()
    m = _meet(s, {_k("grondslagen", {"bwb_id": "BWBR0000001"}): _contract([{"doel": "urn:bwb:BWBR0000002"}])})
    tekst = bronketen.rapport(m["uit"], s)
    assert "2 van 2 goed" in tekst and "volledig pad: 1 van 1" in tekst
    assert "| berust_op |" in tekst and "| delegatie |" in tekst
    assert "1. berust_op → Het besluit: **bereikt**, pagina 1" in tekst and "**leemte_juist**" in tekst


def test_main_herscoort_een_opname_en_schrijft_een_meetmap(tmp_path, monkeypatch, capsys):
    s = _rapportset()
    m = _meet(s, {})
    opname = tmp_path / "opname.json"
    opname.write_text(json.dumps(m["opname"]), encoding="utf-8")
    monkeypatch.setattr(bronketen, "laad_versie", lambda versie: s)
    monkeypatch.setattr(bronketen, "METINGEN", tmp_path)
    bronketen.main(["--herscoor", str(opname), "--naar", "proef", "--datum", "2026-01-01"])
    map_ = tmp_path / "bronketen-2026-01-01-proef"
    assert {p.name for p in map_.iterdir()} == {"opname.json", "uitslagen.json", "rapport.md"}
    assert json.loads((map_ / "uitslagen.json").read_text())["totaal"]["schakels"] == 2
    assert "Ketenset zonder model" in capsys.readouterr().out


def test_main_meet_live_met_de_aanroeper_en_sluit_hem(monkeypatch, capsys):
    s = _rapportset()
    gesloten = []
    monkeypatch.setattr(bronketen, "laad_versie", lambda versie: s)
    monkeypatch.setattr(bronketen, "_live_aanroeper",
                        lambda: ((lambda tool, args: _contract([])), lambda: gesloten.append(True)))
    monkeypatch.setattr("eval.run_eval._laad_env", lambda: None)
    bronketen.main([])
    assert gesloten == [True] and "0 van 2 gemeten" not in capsys.readouterr().out
