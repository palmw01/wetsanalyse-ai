"""De ketens met een fictief stuk, zonder model (plan kennis-retrieval X1b/X1c; `eval/bronketen_documenten.py`).

Speelt de vastgelegde api-antwoorden (`bronketen-2026-12-04-x1b-na/api-antwoorden.json`) af door de echte documenttools:
vóór X1b mist de schakel *noemt* van een eigen document, na X1b niet, en de omgekeerde weg bestaat alleen na X1b.
"""
from __future__ import annotations

import json

import pytest

from eval import bronketen
from eval import bronketen_documenten as bd

API = bronketen.METINGEN / "bronketen-2026-12-04-x1b-na" / "api-antwoorden.json"


@pytest.fixture(scope="module")
def api() -> dict:
    return json.loads(API.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def ketenset() -> dict:
    return bronketen.laad_set()


def _noemt(uitslagen: dict) -> list[tuple[str, str]]:
    return [(c["casus_id"], s["uitkomst"]) for c in uitslagen["casussen"] for s in c["schakels"]
            if s["verbinding"] == "noemt"]


def test_voor_mist_de_schakel_van_een_eigen_document_en_na_niet(api, ketenset):
    nul = json.loads(bd.NULMETING.read_text(encoding="utf-8"))
    voor = bronketen.scoor(ketenset, bd.opname(ketenset, api, "voor", nul))
    na = bronketen.scoor(ketenset, bd.opname(ketenset, api, "na", nul))
    assert _noemt(voor) == [("BK-13", "bereikt"), ("BK-14", "bereikt"), ("BK-15", "gemist"), ("BK-16", "gemist")]
    assert _noemt(na) == [("BK-13", "bereikt"), ("BK-14", "bereikt"), ("BK-15", "bereikt"), ("BK-16", "bereikt")]
    assert na["totaal"]["volledig_pad"] == 20 and voor["totaal"]["volledig_pad"] == 18


def test_de_omgekeerde_weg_bestaat_pas_na_x1b_en_draagt_het_signaal(api, ketenset):
    voor = bd.omgekeerd(ketenset, api, "voor")
    na = bd.omgekeerd(ketenset, api, "na")
    assert {r["uitkomst"] for r in voor} == {"geen_tool"}
    assert [(r["casus_id"], r["uitkomst"], r["signaal_vervallen"]) for r in na] == [
        ("BK-13", "bereikt", False), ("BK-14", "bereikt", False), ("BK-15", "bereikt", True),
        ("BK-16", "bereikt", True)]
    tabel = bd.rapport_omgekeerd({"voor": voor, "na": na})
    assert "| BK-15 | urn:bwb:BWBR0004770:artikel:27a | geen_tool | bereikt | ja |" in tabel


def test_de_bewaarde_metingen_zijn_deze_afspeling(api, ketenset):
    nul = json.loads(bd.NULMETING.read_text(encoding="utf-8"))
    for stand in bd.STANDEN:
        map_ = bronketen.METINGEN / f"bronketen-2026-12-04-x1b-{stand}"
        assert json.loads((map_ / "opname.json").read_text(encoding="utf-8")) == bd.opname(ketenset, api, stand, nul)


def test_een_vraag_die_niet_is_vastgelegd_is_een_fout_geen_leeg_resultaat(api):
    poort = bd.AfspeelPoort(api, "na")
    assert poort.zoek("iets anders", [], 10)["reden"] == "niet_vastgelegd"
    assert poort.paginas("x", 1, 1)["status"] == "unavailable" and poort.beeld("x", 1)["status"] == "unavailable"
    assert bd.AfspeelPoort(api, "voor").noemt is None
    roep = bd.aanroeper(api, "na")
    with pytest.raises(ValueError):
        roep("get_artikel", {})


def test_uuids_worden_de_fictieve_ids():
    ids = {"0b9e2c1a-3f4d-4e5f-8a9b-0c1d2e3f4a5b": "fictief:X"}
    assert bd.met_fictieve_ids("doc:0b9e2c1a-3f4d-4e5f-8a9b-0c1d2e3f4a5b:p2 en 11111111-2222-4333-8444-555555555555",
                               ids) == "doc:fictief:X:p2 en 11111111-2222-4333-8444-555555555555"


def test_main_schrijft_beide_standen(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bronketen, "METINGEN", tmp_path)
    bd.main([str(API), "--naar", "proef", "--datum", "2026-12-04"])
    assert {p.name for p in tmp_path.iterdir()} == {"bronketen-2026-12-04-proef-voor", "bronketen-2026-12-04-proef-na"}
    assert "De omgekeerde weg" in capsys.readouterr().out


def test_main_weigert_antwoorden_van_een_andere_set(tmp_path, api):
    ander = tmp_path / "api.json"
    ander.write_text(json.dumps({**api, "set": "bench-bronketen-v0"}), encoding="utf-8")
    with pytest.raises(SystemExit):
        bd.main([str(ander)])
