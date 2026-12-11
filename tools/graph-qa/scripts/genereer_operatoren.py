#!/usr/bin/env python3
"""Genereer de operatoren van de evaluator (G16 stap 2, besluit V5) uit de wetsanalyse-skill naar de api.

De bron is `.claude/skills/wetsanalyse/operatoren.json` (plan methode-gaten fase 5, deel 5a, besluit B2): per operator de
taalpatronen en de bewerking. De evaluator in de api (`api/app/regel_rekenen.py`) leest ze uit een gegenereerde kopie,
zoals de regelgaten. Wie een operator wil wijzigen, bewerkt de JSON en draait dit script; een met de hand bewerkte kopie
faalt op `--check`. `tests/poort/test_operatoren.py` toetst dat de skill (`references/afleidingsregels.md`, *Narekenen met
de operatoren*) dezelfde operatoren noemt.

Alleen de standaardbibliotheek: `tests/poort` gebruikt `genereer()` ook. `scripts/genereer_jas_klassen.py` roept dit
script mee aan, zodat de bestaande `--check` in CI het ook dekt.

Gebruik: python3 scripts/genereer_operatoren.py [--check]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pprint
import sys
from pathlib import Path

WORTEL = Path(__file__).resolve().parents[3]
BRON = WORTEL / ".claude" / "skills" / "wetsanalyse" / "operatoren.json"
API_DOEL = WORTEL / "api" / "app" / "jas_operatoren.py"
#: Dezelfde tabel voor de begrippenketen (plan begrippen-uit-markeringen S3.4: een operator wordt een operatorbegrip).
GRAPHQA_DOEL = WORTEL / "tools" / "graph-qa" / "agent" / "jas_operatoren.py"

BEWERKINGEN = ("som", "verschil", "groter_dan", "ten_minste", "kleiner_dan", "ten_hoogste", "termijn_na")
VELDEN = {"bewerking", "bron", "patronen"}

_API_FUNCTIES = '''

def normaal(tekst: str) -> str:
    """Een naam of term zoals de tabel hem vergelijkt: zonder hoofdletters en dubbele spaties."""
    return " ".join((tekst or "").casefold().split())


#: patroon → code van de operator (elk patroon hoort bij precies één operator).
PATROON = {p: code for code, o in OPERATOREN.items() for p in o["patronen"]}

#: de naam van een operatorbegrip (de code met spaties: "termijn na") → code. Een groep operatoren krijgt die naam
#: (`landing.operatornaam`), dus een geaccordeerd operatorbegrip rekent ook zonder alternatieve termen.
NAAM = {code.replace("_", " "): code for code in OPERATOREN}


def herken(*termen: str) -> str | None:
    """De code van de operator waarvan een taalpatroon of de naam precies een van deze termen is (naam, alternatieve
    termen), of None. Geen gedeeltelijke treffer: een operator die niet in de tabel staat, rekent de evaluator niet."""
    for t in termen:
        if (code := PATROON.get(normaal(t)) or NAAM.get(normaal(t))) is not None:
            return code
    return None
'''


def normaal(tekst: str) -> str:
    return " ".join((tekst or "").casefold().split())


def lees(bron: Path = BRON) -> dict:
    data = json.loads(bron.read_text(encoding="utf-8"))
    if tuple(data["bewerkingen"]) != BEWERKINGEN:
        raise ValueError(f"bewerkingen moeten precies {BEWERKINGEN} zijn")
    gezien: dict[str, str] = {}
    for code, o in data["operatoren"].items():
        if set(o) != VELDEN:
            raise ValueError(f"{code}: velden moeten precies {sorted(VELDEN)} zijn")
        if o["bewerking"] not in BEWERKINGEN or not o["bron"] or not o["patronen"]:
            raise ValueError(f"{code}: onbekende bewerking, of geen bron of patronen")
        for p in o["patronen"]:
            if p != normaal(p):
                raise ValueError(f"{code}: patroon {p!r} is niet genormaliseerd (kleine letters, enkele spaties)")
            if p in gezien:
                raise ValueError(f"patroon {p!r} staat bij {gezien[p]} en {code}")
            gezien[p] = code
    return {"versie": hashlib.sha256(bron.read_bytes()).hexdigest()[:12],
            "bewerkingen": dict(data["bewerkingen"]),
            "operatoren": {code: {"bewerking": o["bewerking"], "patronen": list(o["patronen"])}
                           for code, o in data["operatoren"].items()}}


def api_bron(v: dict) -> str:
    def blok(naam: str, waarde, uitleg: str) -> str:
        return f"#: {uitleg}\n{naam} = " + pprint.pformat(waarde, width=110, sort_dicts=False) + "\n\n"
    return ("# Gegenereerd uit .claude/skills/wetsanalyse/operatoren.json; niet handmatig bewerken.\n"
            "# Draai tools/graph-qa/scripts/genereer_operatoren.py.\n"
            '"""De operatoren van de evaluator (G16 stap 2): per operator de bewerking en de taalpatronen."""\n'
            "from __future__ import annotations\n\n"
            + blok("OPERATOREN_VERSIE", v["versie"], "De eerste twaalf tekens van de sha256 van de bron.")
            + blok("BEWERKINGEN", v["bewerkingen"], "bewerking → wat ze uitrekent, in woorden.")
            + blok("OPERATOREN", v["operatoren"], "code → bewerking en taalpatronen.").rstrip("\n")
            + "\n" + _API_FUNCTIES)


def genereer(bron: Path = BRON) -> dict[Path, str]:
    """Doelbestand → verwachte inhoud."""
    tekst = api_bron(lees(bron))
    return {API_DOEL: tekst, GRAPHQA_DOEL: tekst}


def main(argv: list[str] | None = None) -> int:
    """Schrijf de kopie, of toets haar met `--check` (exitcode 1 als ze niet bij de skill past)."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true", help="niets schrijven, alleen toetsen")
    toets = p.parse_args(argv).check
    verwacht = genereer()
    if not toets:
        for doel, inhoud in verwacht.items():
            doel.write_text(inhoud, encoding="utf-8")
        print("operatoren bijgewerkt uit de skill.")
        return 0
    oud = [d for d, inhoud in verwacht.items() if not d.exists() or d.read_text(encoding="utf-8") != inhoud]
    for doel in oud:
        print(f"{doel.relative_to(WORTEL)} loopt uit de pas met operatoren.json.", file=sys.stderr)
    print("Draai: python3 tools/graph-qa/scripts/genereer_operatoren.py" if oud
          else "operatoren komen overeen met de skill.", file=sys.stderr if oud else sys.stdout)
    return 1 if oud else 0


if __name__ == "__main__":
    raise SystemExit(main())
