"""De ketenset langs de omgevingstool (X2b, `eval/bronketen_omgeving.py`): de omzetting van de losse tools naar
`omgeving`, zonder graaf en zonder model."""
from __future__ import annotations

import json

import pytest

from agent import tools
from eval import bronketen, bronketen_omgeving
from eval.bronketen_omgeving import VERBINDING_NAAR_SOORT, omgezet
from agent.tools.omgeving import SOORTEN


@pytest.fixture(scope="module")
def ketenset():
    return bronketen.laad_set()


def test_elke_soort_bestaat_en_elke_verbinding_van_de_set_is_gekoppeld_of_bewust_niet(ketenset):
    assert set(VERBINDING_NAAR_SOORT.values()) <= set(SOORTEN)
    zonder = {s["verbinding"] for c in ketenset["casussen"] for s in c["schakels"]} - set(VERBINDING_NAAR_SOORT)
    # Zonder soort: een tekst op een peildatum (get_wettekst) en een passage die een bepaling noemt, gezocht op woorden.
    assert zonder == {"geldt_op", "noemt"}


@pytest.mark.parametrize("vorm", ["soort", "overzicht"])
def test_de_omzetting_vervangt_alleen_de_verbindingstools(ketenset, vorm):
    nieuw = omgezet(ketenset, vorm)
    schema = next(t for t in tools.TOOLS if t["name"] == "omgeving")["input_schema"]
    for c_oud, c_nieuw in zip(ketenset["casussen"], nieuw["casussen"], strict=True):
        for s_oud, s_nieuw in zip(c_oud["schakels"], c_nieuw["schakels"], strict=True):
            gebleven = [a for a in s_oud["aanroepen"] if a["tool"] not in bronketen_omgeving.VERVANGEN]
            assert [a for a in s_nieuw["aanroepen"] if a["tool"] != "omgeving"] == gebleven
            for a in s_nieuw["aanroepen"]:
                if a["tool"] == "omgeving":
                    assert set(a["args"]) <= set(schema["properties"]) and a["args"]["bwb_id"]
                    assert ("soorten" in a["args"]) == (vorm == "soort")
    assert ketenset != nieuw  # de set zelf blijft zoals hij was (deepcopy)


def test_een_schakel_kiest_de_soort_van_haar_verbinding(ketenset):
    nieuw = omgezet(ketenset, "soort")
    bk05 = next(c for c in nieuw["casussen"] if c["casus_id"] == "BK-05")
    assert bk05["schakels"][0]["aanroepen"] == [
        {"tool": "omgeving", "args": {"bwb_id": "BWBR0004770", "artikel": "25", "soorten": ["beleidsregels"]}}]
    bk17 = next(c for c in nieuw["casussen"] if c["casus_id"] == "BK-17")
    # De Kamerstukken: eerst de dossiers uit de omgeving, dan het stuk binnen het dossier met de connector.
    assert [a["tool"] for a in bk17["schakels"][2]["aanroepen"]] == ["omgeving", "zoek_kamerstukken"]


def test_main_meet_met_een_nep_aanroeper_en_legt_de_vorm_vast(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bronketen, "METINGEN", tmp_path)
    monkeypatch.setattr(bronketen, "_live_aanroeper",
                        lambda: ((lambda tool, args: json.dumps({"status": "ok", "volledig": True, "aantal": 0,
                                                                 "resultaten": []})), lambda: None))
    monkeypatch.setattr("eval.run_eval._laad_env", lambda: None)
    bronketen_omgeving.main(["--vorm", "overzicht", "--naar", "proef", "--datum", "2026-01-01"])
    opname = json.loads((tmp_path / "bronketen-2026-01-01-proef" / "opname.json").read_text(encoding="utf-8"))
    assert opname["omgeving"] == "overzicht"
    assert "Ketenset zonder model" in capsys.readouterr().out
