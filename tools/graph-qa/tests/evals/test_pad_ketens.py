"""Het afgelegde pad tegen het verwachte pad van de ketenset (X3a, `eval/pad_ketens.py`), zonder model."""
from __future__ import annotations

import json

from eval import bronketen, bronketen_lex, pad_ketens
from eval.wortel import WORTEL

NULMETING = WORTEL / "docs" / "architectuur" / "metingen" / "bronketen-2026-12-04-met-lex"
IW25 = "urn:bwb:BWBR0004770:artikel:25"


def _beurt(casus_id: str, **velden):
    return {"casus_id": casus_id, "uitkomst": "klaar", "modelrondes": 1, "toolaanroepen": [],
            "tokens": {"invoer": 0, "uitvoer": 0, "cache_lees": 0, "cache_schrijf": 0},
            "antwoord": {"tekst": "", "doelen": [], "bronnen": []}, **velden}


def test_elke_verbinding_van_de_set_heeft_een_soort_op_het_pad_behalve_een_tekst_op_een_peildatum():
    verbindingen = {s["verbinding"] for c in bronketen.laad_set()["casussen"] for s in c["schakels"]}
    assert verbindingen - set(pad_ketens.VERBINDING) == {"geldt_op"}


def test_met_pad_telt_de_bron_op_het_pad_langs_de_goede_soort():
    pad = {"stappen": [{"van": IW25, "verbinding": "beleidsregels", "naar": "urn:bwb:BWBR0024096:artikel:25"}],
           "leemtes": [], "route": "r"}
    uit = pad_ketens.scoor(bronketen.laad_set(), {"beurten": [_beurt("BK-05", pad=pad)]})
    assert uit["beurten"][0] == {"casus_id": "BK-05", "vorm": "pad", "schakels": [
        {"nr": 1, "verbinding": "werkt_uit_gepubliceerd", "uitkomst": "op_pad"}], "route": "r"}
    # Langs een andere soort telt niet.
    pad["stappen"][0]["verbinding"] = "grondslag"
    assert pad_ketens.scoor(bronketen.laad_set(), {"beurten": [_beurt("BK-05", pad=pad)]})["totaal"]["goed"] == 0


def test_een_leemte_op_het_pad_is_een_juiste_leemte():
    pad = {"stappen": [], "leemtes": [{"van": "urn:bwb:BWBR0002320:artikel:67f", "verbinding": "standpunten"}]}
    uit = pad_ketens.scoor(bronketen.laad_set(), {"beurten": [_beurt("BK-19", pad=pad)]})
    assert [s["uitkomst"] for s in uit["beurten"][0]["schakels"]] == ["gemist", "leemte_juist"]


def test_zonder_pad_de_bovengrens_uit_de_aanroepen_en_het_antwoord():
    gelegd = {"ronde": 1, "tool": "zoek_uitspraken", "doel": {"bwb_id": "BWBR0004770", "artikel": "36"}}
    beurt = _beurt("BK-08", toolaanroepen=[gelegd], antwoord={"tekst": "Zie ECLI:NL:HR:2005:AR7930.", "doelen": [], "bronnen": []})
    assert pad_ketens.scoor(bronketen.laad_set(), {"beurten": [beurt]})["beurten"][0]["schakels"][0]["uitkomst"] == "kan"
    beurt["antwoord"]["tekst"] = ""
    assert pad_ketens.scoor(bronketen.laad_set(), {"beurten": [beurt]})["beurten"][0]["schakels"][0]["uitkomst"] == "niet_gebruikt"
    beurt["toolaanroepen"] = []
    assert pad_ketens.scoor(bronketen.laad_set(), {"beurten": [beurt]})["beurten"][0]["schakels"][0]["uitkomst"] == "niet_gelegd"


def test_de_nulmeting_als_bovengrens(capsys):
    """De opgenomen nulmeting draagt geen pad: wat een pad uit die trace had kunnen tonen (0 tokens)."""
    uit = pad_ketens.scoor(bronketen.laad_set(), json.loads((NULMETING / bronketen_lex.OPNAME).read_text(encoding="utf-8")))
    t = uit["totaal"]
    assert t["beurten"] == 20 and t["schakels_met_verbinding"] == 35
    assert t["goed"] == 8 and t["per_uitkomst"] == {"kan": 8, "niet_gebruikt": 9, "niet_gelegd": 18}
    pad_ketens.main([str(NULMETING)])
    assert '"goed": 8' in capsys.readouterr().out


def test_uit_bericht_neemt_het_pad_mee():
    pad = {"stappen": [], "leemtes": [{"van": IW25, "verbinding": "standpunten"}], "route": "r"}
    assert bronketen_lex.uit_bericht("BK-19", "g", {"tekst": "t", "pad": pad})["pad"] == pad
    assert "pad" not in bronketen_lex.uit_bericht("BK-19", "g", {"tekst": "t"})
