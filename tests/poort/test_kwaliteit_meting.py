"""De meting van `scripts/kwaliteit.py` zelf: git, ruff en coverage vervangen door vaste uitvoer.

`test_kwaliteit.py` bewaakt de koppeling met de poort en de rekenregels; hier staat hoe het script de uitvoer van de
tools leest en samenvoegt tot het rapport, zonder git, ruff of coverage te starten. Alleen de standaardbibliotheek,
zoals de andere poorttests.
"""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

from routeboek import WORTEL

sys.path.insert(0, str(WORTEL / "scripts"))
import kwaliteit  # noqa: E402
from test_kwaliteit import DIFF  # noqa: E402


def _fout(*args, **kw):
    raise subprocess.CalledProcessError(1, "git", stderr="kapot")


# ── git ─────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_de_basis_is_de_merge_base_of_head(monkeypatch):
    monkeypatch.setattr(kwaliteit, "_git", lambda *a, **kw: "abc\n")
    assert kwaliteit.standaardbasis() == "abc"
    monkeypatch.setattr(kwaliteit, "_git", _fout)
    assert kwaliteit.standaardbasis() == "HEAD"


def test_gewijzigd_zijn_de_diff_en_de_nieuwe_bestanden(monkeypatch, tmp_path):
    (tmp_path / "los.py").write_text("a\nb\n", encoding="utf-8")
    monkeypatch.setattr(kwaliteit, "WORTEL", tmp_path)
    uitvoer = {"diff": DIFF, "ls-files": "los.py\nweg-al.py\n"}
    monkeypatch.setattr(kwaliteit, "_git", lambda *a, **kw: uitvoer[a[0]])
    assert kwaliteit.gewijzigde_regels("abc") == {"api/app/x.py": {4, 5, 12}, "nieuw.py": {1, 2, 3}, "los.py": {1, 2}}


# ── ruff ────────────────────────────────────────────────────────────────────────────────────────────────────────────

RUFF = [
    {"filename": "{map}/b.py", "location": {"row": 9}, "code": "F401", "message": "ongebruikt"},
    {"filename": "{map}/a.py", "location": {"row": 3}, "code": None, "message": "syntaxfout"},
    {"filename": "/elders/c.py", "location": {"row": 1}, "code": "B905", "message": "zip"},
]


def test_ruff_bevindingen_relatief_en_gesorteerd(monkeypatch, tmp_path):
    uit = json.dumps(RUFF).replace("{map}", tmp_path.as_posix())
    monkeypatch.setattr(kwaliteit, "_tool", lambda *a, cwd: uit)
    bevindingen = kwaliteit.ruff_bevindingen(tmp_path, tmp_path / "ruff.toml")
    # Buiten de map blijft het pad absoluut (en op Windows met een stationsletter).
    assert bevindingen[0]["bestand"].endswith("/elders/c.py") and bevindingen[0]["code"] == "B905"
    assert [(b["bestand"], b["regel"], b["code"]) for b in bevindingen[1:]] == [("a.py", 3, "syntax"), ("b.py", 9, "F401")]
    monkeypatch.setattr(kwaliteit, "_tool", lambda *a, cwd: "")
    assert kwaliteit.ruff_bevindingen(tmp_path, tmp_path / "ruff.toml") == []


def test_ruff_in_de_basis(monkeypatch):
    monkeypatch.setattr(kwaliteit, "_git", _fout)
    assert kwaliteit.ruff_in_basis("abc") is None

    def worktree(*a, **kw):
        if a[:2] == ("worktree", "add"):
            from pathlib import Path
            Path(a[-2]).mkdir()
        return ""
    gezien = []
    monkeypatch.setattr(kwaliteit, "_git", worktree)
    monkeypatch.setattr(kwaliteit, "ruff_bevindingen", lambda map_, config: gezien.append(config.read_text()) or ["x"])
    monkeypatch.setattr(kwaliteit.subprocess, "run", lambda *a, **kw: None)
    assert kwaliteit.ruff_in_basis("abc") == ["x"]
    assert gezien == [kwaliteit.CONFIG.read_text()], "de basis krijgt de regels van nu"


# ── dekking ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_de_dekkingsbestanden_in_de_poort_en_lokaal(monkeypatch, tmp_path):
    (tmp_path / "api").mkdir()
    for n in ("api-2.coverage", "api-1.coverage", "iets.txt"):
        (tmp_path / "api" / n).write_text("", encoding="utf-8")
    assert [p.name for p in kwaliteit._dekkingsbestanden(tmp_path, "api", "api")] == ["api-1.coverage", "api-2.coverage"]
    monkeypatch.setattr(kwaliteit, "WORTEL", tmp_path)
    assert kwaliteit._dekkingsbestanden(None, "api", "api") == []
    (tmp_path / "api" / ".coverage").write_text("", encoding="utf-8")
    assert kwaliteit._dekkingsbestanden(None, "api", "api") == [tmp_path / "api" / ".coverage"]


def test_python_dekking_voegt_samen_per_bestand(monkeypatch, tmp_path):
    assert kwaliteit.python_dekking("api", "api", []) is None
    data = {"files": {"app/a.py": {"executed_lines": [1, 2], "missing_lines": [3]},
                      "../packages/bronmodel/bronmodel/b.py": {"executed_lines": [], "missing_lines": [5]}},
            "totals": {"num_statements": 4, "covered_lines": 2}}
    aanroepen = []

    def tool(*args, cwd):
        aanroepen.append(args[:2])
        if args[1] == "json":
            uit = next(a for i, a in enumerate(args) if args[i - 1] == "-o")
            from pathlib import Path
            Path(uit).write_text(json.dumps(data), encoding="utf-8")
        return ""
    monkeypatch.setattr(kwaliteit, "_tool", tool)
    meting = kwaliteit.python_dekking("api", "api", [tmp_path / "api-1.coverage"])
    assert aanroepen == [("coverage", "combine"), ("coverage", "json")]
    assert meting == {"regels": 4, "gedekt": 2, "per_bestand": {
        "api/app/a.py": {"regels": {1, 2, 3}, "ongedekt": {3}},
        "packages/bronmodel/bronmodel/b.py": {"regels": {5}, "ongedekt": {5}}}}


def test_frontend_dekking_per_statement(monkeypatch, tmp_path):
    assert kwaliteit.frontend_dekking(tmp_path) is None
    monkeypatch.setattr(kwaliteit, "WORTEL", tmp_path)
    (tmp_path / "frontend").mkdir()
    istanbul = {f"{tmp_path}/frontend/lib/a.ts": {
        "statementMap": {"0": {"start": {"line": 1}}, "1": {"start": {"line": 1}}, "2": {"start": {"line": 4}}},
        "s": {"0": 0, "1": 3, "2": 0}}}
    (tmp_path / "frontend" / "coverage-final.json").write_text(json.dumps(istanbul), encoding="utf-8")
    assert kwaliteit.frontend_dekking(tmp_path) == {
        "regels": 3, "gedekt": 1, "eenheid": "statements",
        "per_bestand": {"frontend/lib/a.ts": {"regels": {1, 4}, "ongedekt": {4}}}}
    (tmp_path / "frontend" / "coverage").mkdir()
    (tmp_path / "frontend" / "coverage" / "coverage-final.json").write_text("{}", encoding="utf-8")
    assert kwaliteit.frontend_dekking(None) == {"regels": 0, "gedekt": 0, "per_bestand": {}, "eenheid": "statements"}


# ── het rapport ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _cx(regel):
    return {"bestand": "a.py", "regel": regel, "code": "C901", "melding": f"`f{regel}` is too complex (20 > 15)"}


@pytest.fixture
def nepmeting(monkeypatch):
    monkeypatch.setattr(kwaliteit, "gewijzigde_regels", lambda basis: {"a.py": {1, 2}, "api/app/a.py": {1}})
    monkeypatch.setattr(kwaliteit, "ruff_bevindingen", lambda map_, config: [_cx(1), _cx(2)])

    def python_dekking(naam, map_, bestanden):
        if naam == "graph-qa":
            raise subprocess.CalledProcessError(1, "coverage", stderr="geen data")
        return {"regels": 2, "gedekt": 1, "per_bestand": {"api/app/a.py": {"regels": {1, 2}, "ongedekt": {1}}}}
    monkeypatch.setattr(kwaliteit, "python_dekking", python_dekking)
    monkeypatch.setattr(kwaliteit, "frontend_dekking", lambda dekking: {"regels": 0, "gedekt": 0, "per_bestand": {}})
    # shellcheck en hadolint draaien echte programma's; die hebben hun eigen tests (`test_kwaliteit_statisch.py`).
    monkeypatch.setattr(kwaliteit, "statisch", lambda basis, gewijzigd: ({}, []))


def test_meet_zonder_basis(nepmeting, monkeypatch):
    monkeypatch.setattr(kwaliteit, "ruff_in_basis", lambda basis: None)
    rapport = kwaliteit.meet("abc", None)
    assert rapport["meldingen"] == ["de basis `abc` is niet uit te checken: geen vergelijking voor ruff",
                                    "dekking graph-qa: coverage faalde (geen data)"]
    assert rapport["ruff"]["totaal_basis"] is None and rapport["ruff"]["nieuw"] == []
    assert rapport["complexiteit"]["aantal"] == 2 and rapport["complexiteit"]["aantal_basis"] is None
    assert rapport["dekking"]["api"]["procent"] == 50.0
    assert rapport["dekking"]["api"]["gewijzigd_zonder_test"] == [{"bestand": "api/app/a.py", "gewijzigd": 1,
                                                                   "ongedekt": [1]}]
    assert rapport["dekking"]["frontend"]["procent"] is None
    tekst = kwaliteit.markdown(rapport)
    assert "> de basis `abc` is niet uit te checken" in tekst
    assert "| ruff-bevindingen | 2 | – | – |" in tekst
    assert "### Complexiteit > 15 in gewijzigde bestanden" in tekst and "- `a.py:1` `f1`: 20" in tekst
    assert "De complexste functies:" in tekst
    assert "testdekking niet gemeten | graph-qa |" in tekst


def test_meet_met_basis(nepmeting, monkeypatch):
    monkeypatch.setattr(kwaliteit, "ruff_in_basis", lambda basis: [_cx(1)])
    rapport = kwaliteit.meet("abc", None)
    assert rapport["ruff"]["nieuw"] == [_cx(1), _cx(2)], "het aantal steeg, en beide staan op een gewijzigde regel"
    assert rapport["complexiteit"]["aantal_basis"] == 1
    assert "| functies met complexiteit > 15 | 2 | 1 | +1 |" in kwaliteit.markdown(rapport)


def test_lange_lijsten_worden_afgekapt():
    regels = [f"- {i}" for i in range(kwaliteit.MAX_REGELS + 3)]
    assert kwaliteit._afkappen(regels)[-1] == "- … en nog 3 (zie `kwaliteit.json`)"
    assert kwaliteit._afkappen(regels[:2]) == regels[:2]
    assert kwaliteit._rij("x", 3, 3) == "| x | 3 | 3 | 0 |"


def test_main_schrijft_md_en_json(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(kwaliteit, "_git", lambda *a, **kw: "abc\n")
    gevraagd = []
    rapport = {"basis": "abc", "gewijzigde_bestanden": [], "meldingen": [],
               "ruff": {"totaal": 0, "totaal_basis": 0, "per_code": {}, "per_onderdeel": {}, "nieuw": [],
                        "in_gewijzigde_bestanden": []},
               "complexiteit": {"grens": 15, "aantal": 0, "aantal_basis": 0, "hoogste": [],
                                "in_gewijzigde_bestanden": []},
               "dekking": {}, "set": {2, 1}}
    monkeypatch.setattr(kwaliteit, "meet", lambda basis, dekking: gevraagd.append((basis, dekking)) or rapport)
    uit = tmp_path / "rapport"
    assert kwaliteit.main(["--basis", "HEAD^1", "--dekking", str(tmp_path), "--uit", str(uit)]) == 0
    assert gevraagd == [("abc", tmp_path.resolve())]
    assert "## Kwaliteitsrapport" in capsys.readouterr().out
    assert (uit / "kwaliteit.md").read_text(encoding="utf-8").startswith("## Kwaliteitsrapport")
    assert json.loads((uit / "kwaliteit.json").read_text(encoding="utf-8"))["set"] == [1, 2]
    assert kwaliteit.main([]) == 0 and gevraagd[-1] == ("abc", None)
