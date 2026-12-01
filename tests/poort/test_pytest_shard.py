"""De plugin `scripts/pytest_shard.py` als plugin: de shard uit de env, de keuze van de items, de tijden en de kop.

`test_poort_parallel.py` bewaakt dat de verdeling niets verliest; hier staan de haken die pytest aanroept. Alleen de
standaardbibliotheek, zoals de andere poorttests.
"""
from __future__ import annotations

import json
import sys
from types import SimpleNamespace

import pytest

from routeboek import WORTEL

sys.path.insert(0, str(WORTEL / "scripts"))
import pytest_shard  # noqa: E402


def _item(nodeid: str) -> SimpleNamespace:
    return SimpleNamespace(nodeid=nodeid)


class _Config:
    def __init__(self, rootpath) -> None:
        self.rootpath = rootpath
        self.weg: list = []
        self.hook = SimpleNamespace(pytest_deselected=lambda items: self.weg.extend(items))


@pytest.mark.parametrize("waarde, verwacht", [("", None), ("  ", None), ("1/3", (1, 3)), (" 3/3 ", (3, 3))])
def test_de_shard_komt_uit_de_env(monkeypatch, waarde, verwacht):
    monkeypatch.setenv("PYTEST_SHARD", waarde)
    assert pytest_shard._lees_shard() == verwacht


@pytest.mark.parametrize("waarde", ["0/3", "4/3", "2/0"])
def test_een_shard_buiten_het_bereik_is_een_fout(monkeypatch, waarde):
    monkeypatch.setenv("PYTEST_SHARD", waarde)
    with pytest.raises(ValueError, match="1 <= i <= n"):
        pytest_shard._lees_shard()


def test_de_gewichten_zonder_en_met_metingen():
    assert pytest_shard.gewichten({"a": 3, "b": 1}, None) == {"a": 3.0, "b": 1.0}
    assert pytest_shard.gewichten({"a": 3, "b": 1, "c": 2}, {"a": 10.0, "b": 2.0, "x": 4.0}) == {
        "a": 10.0, "b": 2.0, "c": 4.0}                     # c weegt als de mediaan van de metingen


def test_elke_shard_neemt_zijn_bestanden_en_meldt_de_rest(monkeypatch, tmp_path):
    items = [_item(f"tests/test_{b}.py::t{i}") for b in "abcd" for i in range(2)]
    gekozen = []
    for i in (1, 2):
        monkeypatch.setenv("PYTEST_SHARD", f"{i}/2")
        mijn, config = list(items), _Config(tmp_path)
        pytest_shard.pytest_collection_modifyitems(config, mijn)
        assert {x.nodeid for x in mijn} | {x.nodeid for x in config.weg} == {x.nodeid for x in items}
        gekozen += [x.nodeid for x in mijn]
    assert sorted(gekozen) == sorted(x.nodeid for x in items)


def test_de_tijden_van_de_suite_komen_uit_het_bestand():
    tijden = json.loads((WORTEL / "scripts" / "pytest_shard_duur.json").read_text(encoding="utf-8"))
    suite = next(s for s in tijden if not s.startswith("_"))
    assert pytest_shard._gemeten(WORTEL / suite) == tijden[suite]
    assert pytest_shard._gemeten(WORTEL / "geen-suite") is None


def test_buiten_de_projectroot_zijn_er_geen_tijden(tmp_path):
    assert pytest_shard._gemeten(tmp_path) is None


def test_de_duur_per_bestand_en_de_kop(monkeypatch):
    monkeypatch.setattr(pytest_shard, "_DUUR", {})
    regels: list[str] = []
    verslag = SimpleNamespace(write_line=regels.append)
    monkeypatch.delenv("PYTEST_SHARD", raising=False)
    pytest_shard.pytest_runtest_logreport(SimpleNamespace(nodeid="tests/test_a.py::t", duration=1.0))
    pytest_shard.pytest_terminal_summary(verslag)
    assert pytest_shard._DUUR == {} and regels == []
    assert pytest_shard.pytest_report_header(None) is None

    monkeypatch.setenv("PYTEST_SHARD", "1/2")
    for duur in (0.25, 0.5):
        pytest_shard.pytest_runtest_logreport(SimpleNamespace(nodeid="tests/test_a.py::t", duration=duur))
    pytest_shard.pytest_terminal_summary(verslag)
    assert regels == ['pytest_shard duur per bestand: {"tests/test_a.py": 0.8}']
    assert pytest_shard.pytest_report_header(None) == "shard 1/2 (scripts/pytest_shard.py)"
