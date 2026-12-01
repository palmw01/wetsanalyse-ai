"""SonarQube Cloud in de poort (job `sonar`, `scripts/sonar_dekking.py`, `sonar-project.properties`).

De quality gate is sinds fase F7 (1 dec 2026) een poort. Wat stil mis kan gaan: `poort` die niet op Sonar wacht (dan is
de gate een rapport zonder dat iemand dat besloot), een scan die niet op de gate wacht (dan is de job groen terwijl de
gate rood is), een rapport onder een andere naam dan de properties lezen, of paden die Sonar niet op een bestand kan
leggen (dan staat alles op 0% terwijl er gemeten is: Sonar meldt dat alleen als waarschuwing). Alleen de
standaardbibliotheek.
"""
from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

from routeboek import WORTEL

sys.path.insert(0, str(WORTEL / "scripts"))
import sonar_dekking  # noqa: E402
from test_poort_parallel import JOBS, RAPPORT, TEKST  # noqa: E402

JOB = JOBS["sonar"]
PROPERTIES = (WORTEL / "sonar-project.properties").read_text(encoding="utf-8")


def _eigenschap(naam: str) -> list[str]:
    m = re.search(rf"^{re.escape(naam)}=(.*)$", PROPERTIES, re.M)
    assert m, f"{naam} ontbreekt in sonar-project.properties"
    return [w.strip() for w in m.group(1).split(",")]


def _stappen(job: str) -> list[str]:
    return re.split(r"^      - ", job.partition("\n    steps:\n")[2], flags=re.M)[1:]


def test_de_quality_gate_is_een_poort():
    assert "sonar" not in RAPPORT
    assert "sonar" in re.search(r"^    needs: \[(.*)\]\s*$", JOBS["poort"], re.M).group(1)
    scan = next(s for s in _stappen(JOB) if "sonarqube-scan-action@" in s)
    assert "-Dsonar.qualitygate.wait=true" in scan, "zonder wachten is de job groen bij een rode gate"
    assert "continue-on-error" not in scan
    assert "if: env.SONAR_TOKEN != ''" in scan, "zonder token (fork, Dependabot) slaat de scan zich over"


def test_alleen_de_voorbereiding_mag_falen():
    for stap in _stappen(JOB)[1:]:
        if "sonarqube-scan-action@" not in stap:
            assert "continue-on-error: true" in stap, f"deze stap mag niet falen: {stap.splitlines()[0]}"


def test_de_trivy_scan_is_een_rapport_en_geen_tweede_poort():
    trivy = next(s for s in _stappen(JOB) if "trivy-action@" in s)
    assert "exit-code" not in trivy
    assert "output: sonar-dekking/trivy.sarif" in trivy and "format: sarif" in trivy


def test_sonar_draait_na_alle_testjobs_ook_op_master():
    nodig = {n.strip() for n in re.search(r"^    needs: \[(.*)\]\s*$", JOB, re.M).group(1).split(",")}
    assert nodig == {"raakt", "mcp-tools", "frontend", "graph-qa", "api", "bwb-import"}
    kop = TEKST.partition("\njobs:\n")[0]
    assert re.search(r"^  push:\n    branches: \[master\]", kop, re.M), "master krijgt anders geen volledige meting"
    assert 'github.event_name }}" = push' in JOBS["raakt"], "op een push draaien alle suites"


def test_elk_onderdeel_bewaart_zijn_meting_waar_het_script_zoekt():
    for naam in sonar_dekking.PYTHON:
        job = JOBS[naam]
        assert f'"$GITHUB_WORKSPACE/dekking/{naam}/' in job and "--cov --cov-report=" in job, naam
        assert f'--junitxml="$GITHUB_WORKSPACE/dekking/{naam}/junit-{naam}-' in job, naam
        assert "-o junit_family=xunit1" in job, naam
        upload = next(s for s in _stappen(job) if "name: dekking-" in s)
        assert re.search(r"^          path: dekking$", upload, re.M), naam
    assert 'cp coverage/coverage-final.json coverage/lcov.info "$GITHUB_WORKSPACE/dekking/frontend/"' in JOBS["frontend"]
    assert '-f json -o "$GITHUB_WORKSPACE/dekking/frontend/eslint.json"' in JOBS["frontend"]
    assert 'naam="${map#tools/wetsanalyse-}"' in JOBS["mcp-tools"]
    assert "name: dekking-mcp-tools" in JOBS["mcp-tools"]
    for naam, map_ in sonar_dekking.LCOV.items():
        if naam != "frontend":
            assert (WORTEL / map_).name == f"wetsanalyse-{naam}", naam
            assert "--test-reporter-destination=lcov.info" in (WORTEL / map_ / "package.json").read_text(encoding="utf-8")
    assert '"lcovonly"' in (WORTEL / "frontend" / "vitest.config.ts").read_text(encoding="utf-8")


def test_de_rapporten_heten_zoals_de_properties_ze_lezen():
    assert "uv run --locked --no-build scripts/sonar_dekking.py --dekking dekking --uit sonar-dekking" in JOB
    assert set(_eigenschap("sonar.python.coverage.reportPaths")) == {f"sonar-dekking/{n}.xml" for n in sonar_dekking.PYTHON}
    assert set(_eigenschap("sonar.javascript.lcov.reportPaths")) == {f"sonar-dekking/{n}.lcov" for n in sonar_dekking.LCOV}
    assert _eigenschap("sonar.python.xunit.reportPath") == ["sonar-dekking/junit/*.xml"]
    assert _eigenschap("sonar.python.ruff.reportPaths") == ["sonar-dekking/ruff.json"]
    assert _eigenschap("sonar.eslint.reportPaths") == ["sonar-dekking/eslint.json"]
    assert _eigenschap("sonar.sarifReportPaths") == ["sonar-dekking/trivy.sarif"]


def test_bronmodel_meet_mee_waar_hij_getest_wordt():
    for naam, map_ in sonar_dekking.PYTHON.items():
        config = tomllib.loads((WORTEL / map_ / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["coverage"]
        assert config["run"]["relative_files"] is True, naam
        assert config["run"]["source_pkgs"] == ["bronmodel"], naam
        repo, geinstalleerd = config["paths"]["bronmodel"]
        assert (WORTEL / map_ / repo).resolve() == WORTEL / "packages" / "bronmodel" / "bronmodel", naam
        assert geinstalleerd == "*/site-packages/bronmodel", naam


def test_de_lock_van_het_script_volgt_zijn_kop():
    kop = re.search(r"^# dependencies = \[(.*)\]$", (WORTEL / "scripts/sonar_dekking.py").read_text(encoding="utf-8"), re.M)
    gevraagd = sorted(d.strip().strip('"') for d in kop.group(1).split(","))
    lock = tomllib.loads((WORTEL / "scripts/sonar_dekking.py.lock").read_text(encoding="utf-8"))
    vastgelegd = sorted(f"{r['name']}{r['specifier']}" for r in lock["manifest"]["requirements"])
    assert gevraagd == vastgelegd, f"draai `uv lock --script scripts/sonar_dekking.py`: kop {gevraagd}, lock {vastgelegd}"


# ── de herschrijfregels ─────────────────────────────────────────────────────────────────────────────────────────────

WORTEL_CI = Path("/repo")

COBERTURA = """<?xml version="1.0" ?>
<coverage version="7.17.4"><sources><source>/ergens/api</source></sources>
<packages><package name="app"><classes>
<class name="main.py" filename="app/main.py"><lines><line number="1" hits="1"/></lines></class>
<class name="b.py" filename="../packages/bronmodel/bronmodel/b.py"><lines/></class>
<class name="x.py" filename="/repo/api/app/x.py"><lines/></class>
<class name="y.py" filename="/elders/y.py"><lines/></class>
</classes></package></packages></coverage>"""


def test_cobertura_paden_vanaf_de_projectroot():
    uit = sonar_dekking.herschrijf_cobertura(COBERTURA, "api", WORTEL_CI)
    assert re.findall(r'filename="([^"]*)"', uit) == [
        "api/app/main.py", "packages/bronmodel/bronmodel/b.py", "api/app/x.py", "/elders/y.py"]
    assert re.findall(r"<source>(.*?)</source>", uit) == ["/repo"]


def test_junit_paden_vanaf_de_projectroot():
    xml = '<testsuite><testcase classname="tests.test_a" file="tests/test_a.py" name="t"/></testsuite>'
    assert 'file="tools/bwb-import/tests/test_a.py"' in sonar_dekking.herschrijf_junit(xml, "tools/bwb-import", WORTEL_CI)


def test_lcov_paden_vanaf_de_projectroot():
    lcov = "TN:\nSF:/repo/frontend/lib/a.ts\nDA:1,1\nend_of_record\nSF:lib/b.ts\nend_of_record\nSF:src\\c.ts\n"
    uit = sonar_dekking.herschrijf_lcov(lcov, "frontend", WORTEL_CI)
    assert re.findall(r"^SF:(.*)$", uit, re.M) == ["frontend/lib/a.ts", "frontend/lib/b.ts", "frontend/src/c.ts"]
    assert "DA:1,1" in uit


def test_relatieve_paden_werken_vanuit_de_projectroot(tmp_path, monkeypatch):
    """De poort geeft `--dekking dekking --uit sonar-dekking` relatief aan de projectroot, en coverage draait vanuit de
    map van het onderdeel. Het script maakt de paden absoluut, anders vindt `coverage combine` niets."""
    gezien = {}

    def python_rapport(naam, map_, dekking, uit):
        gezien[naam] = (dekking, uit)

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sonar_dekking, "python_rapport", python_rapport)
    monkeypatch.setattr(sonar_dekking, "ruff_rapport", lambda uit: None)
    assert sonar_dekking.main(["--dekking", "dekking", "--uit", "sonar-dekking"]) == 0
    assert gezien and all(d.is_absolute() and u.is_absolute() for d, u in gezien.values())
