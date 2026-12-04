"""De api-helft van de meting van X1b/X1c (`scripts/meet_noemt_ketens.py`): de fictieve stukken van de ketenset door de
echte verwerking en herkenning, op SQLite, zonder netwerk. Een fictief stuk dat een vervallen artikel noemt, krijgt die
status, en de omgekeerde vraag vindt het."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_PAD = Path(__file__).resolve().parent.parent / "scripts" / "meet_noemt_ketens.py"
_spec = importlib.util.spec_from_file_location("meet_noemt_ketens", _PAD)
meting = importlib.util.module_from_spec(_spec)
sys.modules["meet_noemt_ketens"] = meting
_spec.loader.exec_module(meting)


def test_de_vragen_komen_uit_de_set():
    _, ketenset = meting.laad()
    vragen = meting.vragen(ketenset)
    assert [(v["casus"], v["soort"]) for v in vragen] == [
        (c, s) for c in ("BK-13", "BK-14", "BK-15", "BK-16") for s in ("woorden", "bepaling")]
    assert vragen[1]["args"] == {"bepaling": "urn:bwb:BWBR0004770:artikel:25", "scope": "kennisbank"}
    assert vragen[5]["args"] == {"bepaling": "urn:bwb:BWBR0004770:artikel:27a"}


def test_de_meting_herkent_de_vervallen_artikelen_en_vindt_ze_terug(tmp_path, capsys):
    assert meting.main(["--uit", str(tmp_path)]) == 0
    u = json.loads((tmp_path / "api-antwoorden.json").read_text(encoding="utf-8"))
    status = {f: {r["bron_iri"]: r["status"] for r in rijen if r["bron_iri"]} for f, rijen in u["verwijzingen"].items()}
    assert status["fictief:DOC-NOTITIE-27A"] == {"urn:bwb:BWBR0004770:artikel:27a": "vervallen"}
    assert status["fictief:DOC-HANDLEIDING-42B"]["urn:bwb:BWBR0004770:artikel:42b"] == "vervallen"
    assert status["fictief:KB-BOETE"] == {"urn:bwb:BWBR0002320:artikel:67f": "in_graaf"}
    per = {(a["casus"], a["soort"]): a["antwoord"]["treffers"] for a in u["antwoorden"]}
    for casus in ("BK-13", "BK-14", "BK-15", "BK-16"):
        assert len(per[(casus, "bepaling")]) == 1, casus
    [notitie] = per[("BK-15", "bepaling")]
    assert u["ids"][notitie["document_id"]] == "fictief:DOC-NOTITIE-27A"
    assert notitie["noemt"] == [{"label": "artikel 27a Invorderingswet 1990", "status": "vervallen",
                                 "bepaling": "urn:bwb:BWBR0004770:artikel:27a", "klopt_niet": True}]
    assert {d["id"] for d in u["bijlagen"]} | {d["id"] for d in u["kennisbank"]} == set(u["ids"])
    assert "BK-15 bepaling" in capsys.readouterr().out


def test_de_bewaarde_antwoorden_horen_bij_deze_fixture():
    """De meetmap draagt de antwoorden van deze fixture: wie de fixture wijzigt, meet opnieuw."""
    map_ = Path(__file__).resolve().parents[2] / "docs" / "architectuur" / "metingen" / "bronketen-2026-12-04-x1b-na"
    bewaard = json.loads((map_ / "api-antwoorden.json").read_text(encoding="utf-8"))
    fixture, ketenset = meting.laad()
    assert set(bewaard["ids"].values()) == set(fixture["documenten"]) and bewaard["set"] == ketenset["versie"]
