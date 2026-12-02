# /// script
# requires-python = ">=3.11"
# dependencies = ["coverage==7.17.4", "ruff==0.17.6"]
# ///
"""De meetresultaten van de poort in de vorm die SonarQube Cloud leest.

De testjobs van `poort.yml` bewaren hun meting als artefact `dekking-*` (`dekking/<onderdeel>/`): per Python-shard een
datafile van coverage.py en een junit-XML, voor de frontend en de acceptatie-MCP een LCOV, en voor de frontend de
ESLint-uitvoer, en de Trivy-scan staat in `dekking/trivy.sarif`. Dit script maakt daar rapporten van (`<uit>/…`) en
schrijft `<uit>/scanner.args`: de `-D`-argumenten waarmee de scanner ze leest, met absolute paden (Sonar deelt de repo op
in modules en leest een relatief pad vanaf de map van elke module):

- `<onderdeel>.xml` – Cobertura-XML per Python-onderdeel (`sonar.python.coverage.reportPaths`); `bronmodel` meet mee
  onder `packages/bronmodel/`;
- `junit.xml` – de testresultaten van alle junit-rapporten samen (`sonar.python.xunit.reportPath`);
- `<onderdeel>.lcov` – LCOV (`sonar.javascript.lcov.reportPaths`); de frontend telt vitest en de shards van de
  browserregressie (`frontend-browser/lcov-<n>.info`) samen: per bestand en regel de som;
- `eslint.json` – de ESLint-uitvoer van de frontend (`sonar.eslint.reportPaths`), ongewijzigd;
- `trivy.sarif` – de Trivy-scan van de repo (`sonar.sarifReportPaths`), ongewijzigd;
- `ruff.json` – ruff met `ruff.toml` over de hele repo (`sonar.python.ruff.reportPaths`), de versie uit de kop hiervan;
- `mypy.txt` – de typefouten van de job `typecheck` (`<onderdeel>/mypy.txt`) samen, met absolute paden en zonder
  notities (`sonar.python.mypy.reportPaths`).

Een onderdeel zonder meting (de PR raakte het niet) krijgt geen rapport; Sonar meldt dat en gaat door.

Gebruik, vanuit de projectroot: `uv run --locked --no-build scripts/sonar_dekking.py --dekking dekking --uit sonar-dekking`.
"""
from __future__ import annotations

import argparse
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kwaliteit import PYTHON_DEKKING, WORTEL, lees_mypy  # noqa: E402

#: De Python-onderdelen met een dekkingsmeting: die van het kwaliteitsrapport, de importer, en de scripts in de
#: projectroot (gemeten in de kruistests, die `tests/poort` draaien vanuit de projectroot).
PYTHON = {**PYTHON_DEKKING, "bwb-import": "tools/bwb-import", "scripts": "."}
#: Waar pytest het `file`-attribuut van een junit-rapport relatief aan schrijft, als dat niet de map van het onderdeel is.
JUNIT_WORTEL = {"scripts": "tests/poort"}
#: De LCOV-onderdelen; hun paden zijn relatief aan deze map of absoluut eronder.
LCOV = {"frontend": "frontend", "acceptatie-mcp": "tools/wetsanalyse-acceptatie-mcp"}
#: Metingen die bij een LCOV-onderdeel horen maar uit een andere job komen: de browserregressie
#: (`scripts/browserdekking.mjs`, één `lcov-<n>.info` per shard) meet dezelfde frontend als vitest.
LCOV_ERBIJ = {"frontend": ("frontend-browser",)}


def _python(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-m", *args], cwd=cwd, check=False, capture_output=True, text=True)


def _vanaf_wortel(pad: str, map_: str, wortel: Path) -> str:
    """Een pad uit een rapport vanaf de projectroot: absoluut onder de checkout, of relatief aan het onderdeel."""
    pad = pad.replace("\\", "/")
    basis = wortel.as_posix().rstrip("/") + "/"
    if pad.startswith(basis):
        return pad[len(basis):]
    if PurePosixPath(pad).is_absolute():
        return pad
    return posixpath.normpath(f"{map_}/{pad}")


def _absoluut(pad: str, map_: str, wortel: Path) -> str:
    """Een absoluut pad onder de checkout. Sonar deelt de repo op in modules (één per `pyproject.toml`) en leest een
    relatief pad in een LCOV- of junit-rapport vanaf de map van de module; een absoluut pad werkt in elke module."""
    rel = _vanaf_wortel(pad, map_, wortel)
    return rel if PurePosixPath(rel).is_absolute() else f"{wortel.as_posix().rstrip('/')}/{rel}"


def herschrijf_cobertura(xml: str, map_: str, wortel: Path) -> str:
    """Bestandsnamen vanaf de projectroot (`app/x.py` → `api/app/x.py`, `../packages/…` → `packages/…`) en de
    projectroot als enige bron. Een tekstvervanging en geen XML-parser: het rapport komt van coverage.py zelf."""
    xml = re.sub(r'filename="([^"]*)"', lambda m: f'filename="{_vanaf_wortel(m.group(1), map_, wortel)}"', xml)
    bron = f"<sources><source>{escape(wortel.as_posix())}</source></sources>"
    xml, n = re.subn(r"<sources>.*?</sources>", lambda _: bron, xml, count=1, flags=re.S)
    return xml if n else xml.replace("<packages>", bron + "<packages>", 1)


def herschrijf_junit(xml: str, map_: str, wortel: Path) -> str:
    """Het `file`-attribuut van pytest (`junit_family=xunit1`) absoluut, zodat Sonar de test in elke module vindt."""
    return re.sub(r'\bfile="([^"]*)"', lambda m: f'file="{escape(_absoluut(m.group(1), map_, wortel))}"', xml)


def herschrijf_lcov(lcov: str, map_: str, wortel: Path) -> str:
    """`SF:`-regels absoluut, om dezelfde reden als bij junit."""
    regels = [f"SF:{_absoluut(r[3:], map_, wortel)}" if r.startswith("SF:") else r for r in lcov.splitlines()]
    return "\n".join(regels) + "\n"


def python_rapport(naam: str, map_: str, dekking: Path, uit: Path) -> Path | None:
    bestanden = sorted((dekking / naam).glob("*.coverage"))
    if not bestanden:
        return None
    cwd = WORTEL / map_
    with tempfile.TemporaryDirectory() as tmp:
        samen = Path(tmp) / "samen.coverage"
        ruw = Path(tmp) / "ruw.xml"
        # Samenvoegen met de configuratie van het onderdeel (`[tool.coverage.paths]` legt bronmodel terug op de repo),
        # het XML-rapport zonder: met `source` schrijft coverage.py elk pad relatief aan zijn bronmap (`app/x.py` en
        # `scripts/x.py` worden allebei `x.py`). De nooit geïmporteerde bestanden staan al in de data.
        rc = Path(tmp) / "coveragerc"
        rc.write_text("[run]\nrelative_files = true\n", encoding="utf-8")
        for args in (("combine", "--keep", "--quiet", f"--data-file={samen}", *map(str, bestanden)),
                     ("xml", f"--rcfile={rc}", "--quiet", "--ignore-errors", f"--data-file={samen}", "-o", str(ruw))):
            stap = _python("coverage", *args, cwd=cwd)
            if stap.returncode:
                raise RuntimeError(f"coverage {args[0]}: {(stap.stderr or stap.stdout).strip()}")
        doel = uit / f"{naam}.xml"
        doel.write_text(herschrijf_cobertura(ruw.read_text(encoding="utf-8"), map_, WORTEL), encoding="utf-8")
    return doel


def junit_rapporten(naam: str, map_: str, dekking: Path, uit: Path) -> list[Path]:
    doelen = []
    for bron in sorted((dekking / naam).glob("junit-*.xml")):
        doel = uit / "junit" / bron.name
        doel.parent.mkdir(parents=True, exist_ok=True)
        tekst = herschrijf_junit(bron.read_text(encoding="utf-8"), JUNIT_WORTEL.get(naam, map_), WORTEL)
        doel.write_text(tekst, encoding="utf-8")
        doelen.append(doel)
    return doelen


def _lcov_records(teksten: list[str]) -> dict[str, list[list[str]]]:
    """Per bestand de records (hun regels) uit alle rapporten; een regel buiten een record valt weg."""
    records: dict[str, list[list[str]]] = {}
    huidig = None
    for tekst in teksten:
        for regel in tekst.splitlines():
            sleutel, _, waarde = regel.partition(":")
            if sleutel == "SF":
                huidig = []
                records.setdefault(waarde, []).append(huidig)
            elif sleutel == "end_of_record":
                huidig = None
            elif huidig is not None:
                huidig.append(regel)
    return records


def _geraakt(record: list[str]) -> bool:
    return any(r.startswith("DA:") and int(r.split(",")[1]) > 0 for r in record)


def _tel_op(records: list[list[str]]) -> dict[str, dict]:
    d: dict[str, dict] = {"FN": {}, "FNDA": {}, "DA": {}, "BRDA": {}}
    for regel in (r for record in records for r in record):
        sleutel, _, waarde = regel.partition(":")
        if sleutel == "FN":
            lijn, _, functie = waarde.partition(",")
            d["FN"][functie] = lijn
        elif sleutel == "FNDA":
            n, _, functie = waarde.partition(",")
            d["FNDA"][functie] = d["FNDA"].get(functie, 0) + int(n)
        elif sleutel == "DA":
            lijn, n = waarde.split(",")[:2]
            d["DA"][int(lijn)] = d["DA"].get(int(lijn), 0) + int(n)
        elif sleutel == "BRDA":
            lijn, blok, tak, n = waarde.split(",")
            oud = d["BRDA"].get((int(lijn), blok, tak), "-")
            d["BRDA"][(int(lijn), blok, tak)] = n if oud == "-" else (oud if n == "-" else str(int(oud) + int(n)))
    return d


def voeg_lcov_samen(teksten: list[str]) -> str:
    """LCOV-rapporten samen tot één record per bestand: de som van de treffers per regel, per tak en per functie.
    De shards van de browserregressie meten dezelfde componenten; Sonar telt dubbele records niet betrouwbaar op.

    Een record zonder één geraakte regel valt weg als een ander rapport hetzelfde bestand wél raakte: vitest meldt elk
    component dat het nooit laadde met al zijn regels op 0, en telt regels anders dan de browsermeting. Die spookregels
    zouden een gemeten component weer omlaag trekken."""
    uit = []
    for pad, records in _lcov_records(teksten).items():
        if any(map(_geraakt, records)):
            records = [r for r in records if _geraakt(r)]
        d = _tel_op(records)
        uit += ["TN:", f"SF:{pad}"]
        uit += [f"FN:{lijn},{f}" for f, lijn in d["FN"].items()]
        uit += [f"FNDA:{n},{f}" for f, n in d["FNDA"].items()]
        if d["FN"]:
            uit += [f"FNF:{len(d['FN'])}", f"FNH:{sum(1 for f in d['FN'] if d['FNDA'].get(f, 0) > 0)}"]
        uit += [f"BRDA:{lijn},{blok},{tak},{n}" for (lijn, blok, tak), n in sorted(d["BRDA"].items())]
        if d["BRDA"]:
            uit += [f"BRF:{len(d['BRDA'])}", f"BRH:{sum(1 for n in d['BRDA'].values() if n not in ('-', '0'))}"]
        uit += [f"DA:{lijn},{n}" for lijn, n in sorted(d["DA"].items())]
        uit += [f"LF:{len(d['DA'])}", f"LH:{sum(1 for n in d['DA'].values() if n > 0)}", "end_of_record"]
    return "\n".join(uit) + "\n"


def lcov_rapport(naam: str, map_: str, dekking: Path, uit: Path) -> Path | None:
    bronnen = [b for map_naam in (naam, *LCOV_ERBIJ.get(naam, ())) for b in sorted((dekking / map_naam).glob("lcov*.info"))]
    if not bronnen:
        return None
    # Eerst absoluut, dan samen: vitest schrijft absolute paden, de browserregressie paden vanaf `frontend/`.
    teksten = [herschrijf_lcov(b.read_text(encoding="utf-8"), map_, WORTEL) for b in bronnen]
    doel = uit / f"{naam}.lcov"
    doel.write_text(teksten[0] if len(teksten) == 1 else voeg_lcov_samen(teksten), encoding="utf-8")
    return doel


def kopie(bron: Path, uit: Path) -> Path | None:
    """Een rapport dat Sonar leest zoals het is (ESLint-JSON, Trivy-SARIF): met absolute paden, of vanaf de root."""
    return Path(shutil.copy(bron, uit / bron.name)) if bron.is_file() else None


def ruff_rapport(uit: Path) -> Path:
    """ruff over de hele repo; Sonar neemt alleen de bevindingen op bestanden die hij analyseert (`sonar.sources`)."""
    doel = uit / "ruff.json"
    stap = _python("ruff", "check", "--config", str(WORTEL / "ruff.toml"), "--output-format=json", "--exit-zero",
                   "--no-cache", "-o", str(doel), ".", cwd=WORTEL)
    if stap.returncode:
        raise RuntimeError(f"ruff: {(stap.stderr or stap.stdout).strip()}")
    return doel


def mypy_rapport(dekking: Path, uit: Path) -> Path | None:
    """De typefouten van api en graph-qa in één rapport, met absolute paden: mypy schrijft ze relatief aan het onderdeel,
    en Sonar leest een relatief pad vanaf de map van elke module. Notities laten we weg (geen bevinding)."""
    regels = [f"{(WORTEL / b['bestand']).as_posix()}:{b['regel']}:{b['kolom']}: error: {b['melding']}  [{b['code']}]"
              for naam, map_ in PYTHON_DEKKING.items() if (dekking / naam / "mypy.txt").is_file()
              for b in lees_mypy((dekking / naam / "mypy.txt").read_text(encoding="utf-8"), map_)]
    if not regels:
        return None
    doel = uit / "mypy.txt"
    doel.write_text("\n".join(regels) + "\n", encoding="utf-8")
    return doel


#: Welke scannereigenschap welk rapport leest (een patroon in `<uit>`). Absoluut meegegeven: Sonar deelt de repo op in
#: modules en leest een relatief pad in `sonar-project.properties` vanaf de map van elke module.
EIGENSCHAPPEN = {
    "sonar.python.coverage.reportPaths": "*.xml",
    "sonar.javascript.lcov.reportPaths": "*.lcov",
    "sonar.python.xunit.reportPath": "junit.xml",
    "sonar.python.ruff.reportPaths": "ruff.json",
    "sonar.python.mypy.reportPaths": "mypy.txt",
    "sonar.eslint.reportPaths": "eslint.json",
    "sonar.sarifReportPaths": "trivy.sarif",
}


def junit_samenvoegen(uit: Path) -> Path | None:
    """Alle junit-rapporten in één `junit.xml`: xunit leest één pad, en een absoluut patroon vindt Sonar niet."""
    suites = [s for bron in sorted((uit / "junit").glob("*.xml"))
              for s in re.findall(r"<testsuite\b.*?</testsuite>", bron.read_text(encoding="utf-8"), flags=re.S)]
    if not suites:
        return None
    doel = uit / "junit.xml"
    doel.write_text('<?xml version="1.0" encoding="utf-8"?>\n<testsuites>' + "".join(suites) + "</testsuites>\n",
                    encoding="utf-8")
    return doel


def scannerargumenten(uit: Path) -> list[str]:
    """`-D`-argumenten voor de scanner met de rapporten die er zijn. Een eigenschap zonder rapport valt weg."""
    args = []
    for eigenschap, patroon in EIGENSCHAPPEN.items():
        paden = sorted(p.as_posix() for p in uit.glob(patroon))
        if paden:
            args.append(f"-D{eigenschap}={','.join(paden)}")
    return args


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dekking", type=Path, required=True, help="de artefacten `dekking-*`, samengevoegd")
    parser.add_argument("--uit", type=Path, required=True, help="waar de rapporten voor Sonar komen")
    args = parser.parse_args(argv)
    # Absoluut: coverage draait vanuit de map van het onderdeel, niet vanuit de projectroot (in de poort zijn beide
    # paden relatief, en dan vond `coverage combine` niets).
    args.dekking, args.uit = args.dekking.resolve(), args.uit.resolve()
    args.uit.mkdir(parents=True, exist_ok=True)
    taken = [(f"dekking {naam}", lambda n=naam, m=map_: python_rapport(n, m, args.dekking, args.uit))
             for naam, map_ in PYTHON.items()]
    taken += [(f"tests {naam}", lambda n=naam, m=map_: junit_rapporten(n, m, args.dekking, args.uit))
              for naam, map_ in PYTHON.items()]
    taken += [(f"dekking {naam}", lambda n=naam, m=map_: lcov_rapport(n, m, args.dekking, args.uit))
              for naam, map_ in LCOV.items()]
    taken += [("eslint", lambda: kopie(args.dekking / "frontend" / "eslint.json", args.uit)),
              ("trivy", lambda: kopie(args.dekking / "trivy.sarif", args.uit)),
              ("ruff", lambda: ruff_rapport(args.uit)),
              ("mypy", lambda: mypy_rapport(args.dekking, args.uit)),
              ("tests samen", lambda: junit_samenvoegen(args.uit))]
    fout = False
    for wat, taak in taken:
        try:
            print(f"{wat}: {taak() or 'niet gemeten'}")
        except RuntimeError as e:
            print(f"{wat}: {e}", file=sys.stderr)
            fout = True
    args_ = scannerargumenten(args.uit)
    (args.uit / "scanner.args").write_text(" ".join(args_) + "\n", encoding="utf-8")
    print("scanner:", *args_, sep="\n  ")
    return 1 if fout else 0


if __name__ == "__main__":
    raise SystemExit(main())
