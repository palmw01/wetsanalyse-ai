#!/usr/bin/env python3
"""Genereer de startactiviteiten (G8) uit de wetsanalyse-skill naar de api, graph-qa en de werkplek.

De bron is `.claude/skills/wetsanalyse/references/startactiviteiten.json`: de vaste aanleidingen en doelen
(startactiviteit a), de projecttypologie (b) en per aanleiding de minimale set activiteiten (c), in eigen woorden naar
M03 §2.2 en h. 3. De intake van graph-qa leest de aanleidingen en doelen uit zijn kopie (`agent/jas_startactiviteiten.py`),
de api rekent er het advies mee uit en toetst de set van de jurist, de werkplek toont het advies. Wie iets wil wijzigen,
bewerkt de JSON en draait dit script; een met de hand bewerkte kopie faalt op `--check`.

Alleen de standaardbibliotheek: `tests/poort` gebruikt `genereer()` ook. `scripts/genereer_jas_klassen.py` roept dit
script mee aan, zodat de bestaande `--check` in CI het ook dekt.

Gebruik: python3 scripts/genereer_startactiviteiten.py [--check]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pprint
import sys
from pathlib import Path

WORTEL = Path(__file__).resolve().parents[3]
BRON = WORTEL / ".claude" / "skills" / "wetsanalyse" / "references" / "startactiviteiten.json"
API_DOEL = WORTEL / "api" / "app" / "jas_startactiviteiten.py"
GRAPHQA_DOEL = WORTEL / "tools" / "graph-qa" / "agent" / "jas_startactiviteiten.py"
FRONTEND_DOEL = WORTEL / "frontend" / "lib" / "jasStartactiviteiten.ts"

LIJSTEN = ("aanleidingen", "doelen", "typologieen")

_API_FUNCTIES = '''

def advies(aanleiding_code: str | None) -> dict | None:
    """De minimale set bij deze aanleiding (`activiteiten`, `notities`, eventueel `open_punt`), of None zonder advies."""
    a = ADVIES.get(aanleiding_code or "")
    return None if a is None else {**a, "activiteiten": list(a["activiteiten"]), "notities": dict(a["notities"])}


def afwijkingen(gekozen: list[str], aanleiding_code: str | None) -> list[str]:
    """De activiteiten waarin de gekozen set afwijkt van het advies (erbij of eraf), in de volgorde van de methode.
    Zonder advies is er niets om van af te wijken."""
    a = ADVIES.get(aanleiding_code or "")
    if a is None:
        return []
    verschil = set(gekozen) ^ set(a["activiteiten"])
    return [c for c in ACTIVITEIT_CODES if c in verschil]
'''

_TS_FUNCTIES = """
/** De minimale set bij deze aanleiding, of null zonder advies. */
export function advies(aanleidingCode: string | null | undefined): Advies | null {
  return (aanleidingCode && ADVIES[aanleidingCode]) || null;
}

/** De activiteiten waarin de gekozen set afwijkt van het advies (erbij of eraf), in de volgorde van de methode. */
export function afwijkingen(gekozen: readonly string[], aanleidingCode: string | null | undefined): string[] {
  const a = advies(aanleidingCode);
  if (!a) return [];
  const g = new Set(gekozen);
  const v = new Set(a.activiteiten);
  return ACTIVITEIT_CODES.filter((c) => g.has(c) !== v.has(c));
}
"""


def lees(bron: Path = BRON) -> dict:
    data = json.loads(bron.read_text(encoding="utf-8"))
    for lijst in LIJSTEN:
        codes = [x["code"] for x in data[lijst]]
        if len(set(codes)) != len(codes):
            raise ValueError(f"dubbele code in {lijst}")
        for x in data[lijst]:
            if set(x) != {"code", "label", "omschrijving"} or not all(x.values()):
                raise ValueError(f"{lijst}: {x.get('code')} moet precies code, label en omschrijving hebben")
    codes = [a["code"] for a in data["activiteiten"]]
    if len(set(codes)) != len(codes):
        raise ValueError("dubbele activiteit")
    for a in data["activiteiten"]:
        if a["hoofd"] not in data["hoofdactiviteiten"]:
            raise ValueError(f"activiteit {a['code']}: onbekende hoofdactiviteit {a['hoofd']}")
    aanleidingen = {x["code"] for x in data["aanleidingen"]}
    if set(data["advies"]) != aanleidingen:
        raise ValueError(f"advies moet precies de aanleidingen dekken: {sorted(set(data['advies']) ^ aanleidingen)}")
    advies = {}
    for code in (x["code"] for x in data["aanleidingen"]):
        a = data["advies"][code]
        if set(a) - {"activiteiten", "notities", "open_punt"}:
            raise ValueError(f"advies {code}: onbekend veld")
        set_ = list(codes) if a["activiteiten"] == "alle" else a["activiteiten"]
        onbekend = [c for c in set_ if c not in codes] + [c for c in a["notities"] if c not in set_]
        if onbekend:
            raise ValueError(f"advies {code}: onbekende of niet gekozen activiteit {onbekend}")
        advies[code] = {"activiteiten": [c for c in codes if c in set_], "notities": a["notities"],
                        **({"open_punt": a["open_punt"]} if a.get("open_punt") else {})}
    return {
        "versie": hashlib.sha256(bron.read_bytes()).hexdigest()[:12],
        "aanleidingen": data["aanleidingen"], "doelen": data["doelen"], "typologieen": data["typologieen"],
        "activiteiten": data["activiteiten"], "hoofdactiviteiten": data["hoofdactiviteiten"],
        "advies": advies, "open_punten": data["open_punten"],
    }


def api_bron(v: dict) -> str:
    def blok(naam: str, waarde, uitleg: str) -> str:
        return f"#: {uitleg}\n{naam} = " + pprint.pformat(waarde, width=110, sort_dicts=False) + "\n\n"
    return ("# Gegenereerd uit .claude/skills/wetsanalyse/references/startactiviteiten.json; niet handmatig bewerken.\n"
            "# Draai tools/graph-qa/scripts/genereer_startactiviteiten.py.\n"
            '"""De startactiviteiten (G8): aanleidingen, doelen, typologie en de minimale set activiteiten per aanleiding."""\n'
            "from __future__ import annotations\n\n"
            + blok("STARTACTIVITEITEN_VERSIE", v["versie"], "De eerste twaalf tekens van de sha256 van de bron.")
            + blok("AANLEIDINGEN", v["aanleidingen"], "Startactiviteit a: de aanleidingen, in de volgorde van de methode.")
            + blok("DOELEN", v["doelen"], "Startactiviteit a: de doelen.")
            + blok("TYPOLOGIEEN", v["typologieen"], "Startactiviteit b: de projecttypologie.")
            + blok("ACTIVITEITEN", v["activiteiten"], "De activiteiten van de methode waaruit startactiviteit c kiest.")
            + blok("ACTIVITEIT_CODES", tuple(a["code"] for a in v["activiteiten"]), "Hun codes, in volgorde.")
            + blok("HOOFDACTIVITEITEN", v["hoofdactiviteiten"], "hoofdactiviteit → naam.")
            + blok("ADVIES", v["advies"], "aanleiding → de minimale set (M03 h. 3), met notities per activiteit.")
            + blok("OPEN_PUNTEN", v["open_punten"], "Wat de bron openlaat.").rstrip("\n")
            + "\n" + _API_FUNCTIES)


def frontend_bron(v: dict) -> str:
    def j(waarde) -> str:
        return json.dumps(waarde, ensure_ascii=False, indent=2)
    return ("// Gegenereerd uit .claude/skills/wetsanalyse/references/startactiviteiten.json; niet handmatig bewerken.\n"
            "// Draai tools/graph-qa/scripts/genereer_startactiviteiten.py.\n\n"
            "export type Keuze = { code: string; label: string; omschrijving: string };\n"
            "export type Activiteit = { code: string; hoofd: string; label: string };\n"
            "export type Advies = { activiteiten: string[]; notities: Record<string, string>; open_punt?: string };\n\n"
            f"export const STARTACTIVITEITEN_VERSIE = {j(v['versie'])};\n\n"
            f"export const AANLEIDINGEN: Keuze[] = {j(v['aanleidingen'])};\n\n"
            f"export const DOELEN: Keuze[] = {j(v['doelen'])};\n\n"
            f"export const TYPOLOGIEEN: Keuze[] = {j(v['typologieen'])};\n\n"
            f"export const ACTIVITEITEN: Activiteit[] = {j(v['activiteiten'])};\n\n"
            f"export const ACTIVITEIT_CODES: string[] = ACTIVITEITEN.map((a) => a.code);\n\n"
            f"export const HOOFDACTIVITEITEN: Record<string, string> = {j(v['hoofdactiviteiten'])};\n\n"
            f"export const ADVIES: Record<string, Advies> = {j(v['advies'])};\n\n"
            f"export const OPEN_PUNTEN: string[] = {j(v['open_punten'])};\n"
            + _TS_FUNCTIES)


def genereer(bron: Path = BRON) -> dict[Path, str]:
    """Doelbestand → verwachte inhoud."""
    v = lees(bron)
    return {API_DOEL: api_bron(v), GRAPHQA_DOEL: api_bron(v), FRONTEND_DOEL: frontend_bron(v)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true",
                   help="niets schrijven; exitcode 1 als een kopie niet bij de skill past")
    args = p.parse_args(argv)
    afwijkend = []
    for doel, inhoud in genereer().items():
        if args.check:
            if not doel.exists() or doel.read_text(encoding="utf-8") != inhoud:
                afwijkend.append(doel)
        else:
            doel.write_text(inhoud, encoding="utf-8")
    if afwijkend:
        for doel in afwijkend:
            print(f"{doel.relative_to(WORTEL)} loopt uit de pas met startactiviteiten.json.", file=sys.stderr)
        print("Draai: python3 tools/graph-qa/scripts/genereer_startactiviteiten.py", file=sys.stderr)
        return 1
    print("startactiviteiten " + ("komt overeen met de skill." if args.check else "bijgewerkt uit de skill."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
