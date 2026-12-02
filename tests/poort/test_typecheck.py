"""De typecheck (job `typecheck` in de poort): mypy op de PR en op de basis, alleen voor het kwaliteitsrapport (niet voor Sonar).

Wat stil mis kan gaan: een stap die de poort rood maakt (de job is een rapport), een onderdeel dat niet meer gemeten wordt
of onder een andere naam bewaard dan de scripts lezen, een basis met andere instellingen dan de PR (dan is elk verschil
"nieuw"), of een uitvoer die de parser niet meer herkent (dan meldt het rapport nul typefouten). Alleen de
standaardbibliotheek, zoals de andere poorttests.
"""
from __future__ import annotations

import re
import sys
import tomllib

from routeboek import WORTEL

sys.path.insert(0, str(WORTEL / "scripts"))
import kwaliteit  # noqa: E402
from test_poort_parallel import JOBS, RAPPORT  # noqa: E402

JOB = JOBS["typecheck"]


def _stappen(job: str) -> list[str]:
    return re.split(r"^      - ", job.partition("\n    steps:\n")[2], flags=re.M)[1:]


def test_een_rapport_dat_de_poort_niet_tegenhoudt():
    assert "typecheck" in RAPPORT
    for stap in _stappen(JOB):
        if stap.startswith("uses: actions/checkout@"):
            continue
        assert "continue-on-error: true" in stap, f"deze stap kan rood worden:\n{stap}"


def test_elk_onderdeel_met_dekking_wordt_getypecheckt():
    onderdelen = dict(re.findall(r"- \{ onderdeel: ([\w-]+), map: ([\w/-]+),", JOB))
    assert onderdelen == kwaliteit.PYTHON_DEKKING, "de matrix moet de onderdelen van het kwaliteitsrapport volgen"
    assert "name: dekking-mypy-${{ matrix.onderdeel }}" in JOB
    assert re.search(r"^          path: dekking$", JOB, re.M), "de artefactwortel moet `dekking/` zijn"
    assert '"$uit/mypy.txt"' in JOB and '"$uit/mypy-basis.txt"' in JOB


def test_de_basis_met_dezelfde_omgeving_en_instellingen():
    """Alleen de code mag verschillen: dezelfde venv (`--project` van de PR) en dezelfde `[tool.mypy]`."""
    assert "fetch-depth: 2" in JOB and "HEAD^1" in JOB
    assert '--project "$GITHUB_WORKSPACE/$MAP"' in JOB
    assert '--config-file "$GITHUB_WORKSPACE/$MAP/pyproject.toml"' in JOB


def test_een_versie_van_mypy_en_alleen_uit_de_lock():
    """De versie staat op één plek (`MYPY`); de rest komt uit uv.lock (supply chain, SonarQube S8544)."""
    assert re.findall(r"mypy==[\d.]+", JOB) == [re.search(r"^      MYPY: (mypy==[\d.]+)$", JOB, re.M).group(1)]
    assert JOB.count('--with "$MYPY"') == 2
    assert "uv sync --locked --no-build" in JOB
    assert all("--locked --no-build" in r for r in re.findall(r"uv run [^\n]*", JOB))


def test_de_instellingen_wijzen_naar_bestaande_code():
    for naam, map_ in kwaliteit.PYTHON_DEKKING.items():
        mypy = tomllib.loads((WORTEL / map_ / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["mypy"]
        assert mypy["files"], naam
        for pad in mypy["files"]:
            assert (WORTEL / map_ / pad).is_dir(), f"{naam}: [tool.mypy] files noemt {pad}, en die map bestaat niet"
        assert mypy["show_column_numbers"] is True and mypy["pretty"] is False, f"{naam}: de parser leest één regel per fout"
        genegeerd = {m for o in mypy.get("overrides", []) if o.get("ignore_errors") for m in o["module"]}
        assert "tests.*" in genegeerd, f"{naam}: de tests horen buiten de toets"


# ── de rekenregels ──────────────────────────────────────────────────────────────────────────────────────────────────

UITVOER = """\
app/a.py:3:5: error: Incompatible return value type (got "str", expected "int")  [return-value]
app/a.py:3:5: note: Zie de documentatie
app/b.py:10: error: Name "x" is not defined  [name-defined]
app/c.py:7:1: error: Iets zonder code
Success: no issues found in 3 source files
"""


def test_lees_mypy():
    fouten = kwaliteit.lees_mypy(UITVOER, "api")
    assert [(f["bestand"], f["regel"], f["kolom"], f["code"]) for f in fouten] == [
        ("api/app/a.py", 3, 5, "return-value"), ("api/app/b.py", 10, 1, "name-defined"), ("api/app/c.py", 7, 1, "mypy")]
    assert fouten[0]["melding"] == 'Incompatible return value type (got "str", expected "int")'


def test_nieuwe_typefouten_tegen_de_basis(tmp_path):
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "mypy-basis.txt").write_text(UITVOER, encoding="utf-8")
    (tmp_path / "api" / "mypy.txt").write_text(UITVOER + 'app/a.py:9:5: error: Nog een  [return-value]\n',
                                               encoding="utf-8")
    uit = kwaliteit.typecheck(tmp_path, {"api/app/a.py": {9}})
    assert set(uit) == {"api"}, "graph-qa heeft geen meting en valt weg"
    assert (uit["api"]["totaal"], uit["api"]["totaal_basis"]) == (4, 3)
    assert [(f["bestand"], f["regel"]) for f in uit["api"]["nieuw"]] == [("api/app/a.py", 9)]


def test_zonder_basis_geen_vergelijking(tmp_path):
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "mypy.txt").write_text(UITVOER, encoding="utf-8")
    uit = kwaliteit.typecheck(tmp_path, {"api/app/a.py": {3}})["api"]
    assert uit["totaal_basis"] is None and uit["nieuw"] == []
    assert len(uit["in_gewijzigde_bestanden"]) == 1


def test_het_rapport_noemt_de_nieuwe_typefouten():
    rapport = {
        "basis": "abc", "gewijzigde_bestanden": ["api/app/a.py"], "meldingen": [],
        "ruff": {"totaal": 0, "totaal_basis": 0, "per_code": {}, "per_onderdeel": {}, "nieuw": [],
                 "in_gewijzigde_bestanden": []},
        "complexiteit": {"grens": 15, "aantal": 0, "aantal_basis": 0, "hoogste": [], "in_gewijzigde_bestanden": []},
        "typecheck": {"api": {"totaal": 4, "totaal_basis": 3, "in_gewijzigde_bestanden": [], "nieuw": [
            {"bestand": "api/app/a.py", "regel": 9, "kolom": 5, "code": "return-value", "melding": "Nog een"}]}},
        "dekking": {},
    }
    tekst = kwaliteit.markdown(rapport)
    assert "| typefouten api (mypy) | 4 | 3 | +1 |" in tekst
    assert "| nieuwe typefouten api | 1 | | |" in tekst
    assert "### Nieuw in deze wijziging (mypy)" in tekst and "`api/app/a.py:9` **return-value** Nog een" in tekst
