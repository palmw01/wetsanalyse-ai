"""Zoekt Lex in een werkgebied hetzelfde opnieuw, over gesprekken heen? (plan kennis en retrieval, X7a)

X7b (een zoekspoor per deelvraag in de api) komt er alleen als deze meting dat laat zien. Ze leest de
`tool_executions` die de api per bericht bewaart (het `tool_execution`-event van `execute_tool`, fase `end`) en telt per
groep gesprekken (een werkgebied, of alles van één account als ijkpunt):

- **vergelijkbaar**: een aanroep met een doel (`bwb_id`, `artikel`, `id`, …) of een filter met inhoud (een zoekterm van de
  annotatie- of begrippentools, de filters van een connector). Twee zulke aanroepen met dezelfde tool, hetzelfde doel en
  dezelfde filters (zonder bladeren: `limit`, `offset`, `cursor`, `aantal`) zijn *hetzelfde*;
- **niet te vergelijken**: een aanroep van een tool die een argument heeft dat het event niet bewaart (afgeleid uit het
  schema: alles buiten `tool_execution.FILTERS`, het doel en het bladeren), of zonder doel en zonder filter met inhoud.
  Het event draagt de zoekterm van de graafzoektools niet (`query` van `search_wetgeving` en `semantic_search`,
  `onderwerp` van `zoek_opbouw`, `term` van `zoek_definitie`), en het document van de documenttools ook niet. Zulke
  aanroepen telt dit script apart; of ze herhaald worden, is uit de events niet te zien;
- **herhaald in hetzelfde gesprek** (een latere beurt; in één beurt vangt `tools_node._al_gedaan` het al af) en
  **herhaald over gesprekken** (dezelfde aanroep in een ander gesprek van dezelfde groep, eerder in de tijd).

Geen model, geen tokens. De invoer is een lijst gesprekken zoals de api ze geeft (`GET /v1/gesprekken/{id}`), met
`werkgebied_id` en per bericht `tool_executions`; het ophaalscript staat bij de meting (`metingen/zoekherhaling-*`).

    cd tools/graph-qa && uv run python -m eval.zoekherhaling gesprekken.json [--groep werkgebied|account] [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from agent.tool_execution import FILTERS
from agent.tools import TOOLS

#: Argumenten die bladeren of begrenzen: dezelfde zoekvraag met een andere pagina is geen andere zoekvraag.
BLADEREN = frozenset({"limit", "offset", "cursor", "aantal", "vanaf_nr"})
#: Filters die alleen een soort of bereik kiezen, zonder inhoud: daarmee alleen is een zoekvraag niet te herkennen.
ZONDER_INHOUD = frozenset({"soort", "scope", "volgorde", "inhoud", "status", "lifecycle", "inclusief_verouderd"})
#: De argumenten die het event als `doel` bewaart (`tool_execution.execute_tool`).
DOEL = frozenset({"bron_iri", "bwb_id", "artikel", "lid", "id"})


def onzichtbaar(schema: Mapping[str, Any]) -> frozenset[str]:
    """De argumenten van een tool die het event niet bewaart: een aanroep met zo'n argument is niet te vergelijken."""
    return frozenset(set((schema.get("properties") or {})) - FILTERS - DOEL - BLADEREN)


#: Per tool de argumenten die het event niet bewaart (uit de schema's, zodat een nieuwe tool vanzelf meetelt).
ONZICHTBAAR = {t["name"]: onzichtbaar(t["input_schema"]) for t in TOOLS}


@dataclass(frozen=True)
class Aanroep:
    gesprek: str
    beurt: int
    tool: str
    sleutel: str  # leeg = niet te vergelijken


@dataclass
class Uitslag:
    groep: str
    gesprekken: int = 0
    met_aanroepen: int = 0
    aanroepen: int = 0
    vergelijkbaar: int = 0
    niet_te_vergelijken: int = 0
    herhaald_zelfde_gesprek: int = 0
    herhaald_over_gesprekken: int = 0
    per_tool_over: dict[str, int] = field(default_factory=dict)
    voorbeelden: list[str] = field(default_factory=list)

    @property
    def aandeel_over(self) -> float:
        return self.herhaald_over_gesprekken / self.vergelijkbaar if self.vergelijkbaar else 0.0


def sleutel(event: Mapping[str, Any]) -> str:
    """De vorm waarin twee aanroepen 'hetzelfde' zijn; leeg als het event te weinig draagt om dat te zeggen."""
    doel = {k: v for k, v in (event.get("doel") or {}).items() if v not in (None, "", [])}
    filters = {k: v for k, v in (event.get("filters") or {}).items() if k not in BLADEREN and v not in (None, "", [])}
    if ONZICHTBAAR.get(str(event.get("tool", ""))) or (not doel and not set(filters) - ZONDER_INHOUD):
        return ""
    return json.dumps({"tool": event.get("tool", ""), "doel": doel, "filters": filters}, sort_keys=True,
                      ensure_ascii=False)


def aanroepen(gesprek: Mapping[str, Any]) -> list[Aanroep]:
    """De geslaagde aanroepen van één gesprek, in volgorde, met het nummer van de beurt (het assistentbericht)."""
    uit: list[Aanroep] = []
    beurt = 0
    for bericht in gesprek.get("berichten") or []:
        events = [e for e in bericht.get("tool_executions") or [] if e.get("phase", "end") == "end"]
        if not events:
            continue
        beurt += 1
        for e in events:
            if e.get("status", "ok") != "ok":
                continue
            uit.append(Aanroep(str(gesprek.get("id", "")), beurt, str(e.get("tool", "")), sleutel(e)))
    return uit


def _groep_van(gesprek: Mapping[str, Any], groep: str) -> str:
    if groep == "werkgebied":
        return str(gesprek.get("werkgebied_id") or "")
    return str(gesprek.get("account") or "alles")


def meet(gesprekken: Iterable[Mapping[str, Any]], groep: str = "werkgebied") -> list[Uitslag]:
    """Per groep de tellingen. Gesprekken zonder groep (een los gesprek bij `werkgebied`) vallen erbuiten; de volgorde
    in de tijd is die van `created`, anders de volgorde van de invoer."""
    per_groep: dict[str, list[Mapping[str, Any]]] = {}
    for g in gesprekken:
        naam = _groep_van(g, groep)
        if naam:
            per_groep.setdefault(naam, []).append(g)
    uitslagen = []
    for naam, lijst in sorted(per_groep.items()):
        lijst = sorted(lijst, key=lambda g: str(g.get("created") or ""))
        u = Uitslag(groep=naam, gesprekken=len(lijst))
        gezien_elders: dict[str, str] = {}  # sleutel → het eerste gesprek waarin hij voorkwam
        over: Counter[str] = Counter()
        for g in lijst:
            eigen: set[str] = set()
            lijst_aanroepen = aanroepen(g)
            u.met_aanroepen += bool(lijst_aanroepen)
            for a in lijst_aanroepen:
                u.aanroepen += 1
                if not a.sleutel:
                    u.niet_te_vergelijken += 1
                    continue
                u.vergelijkbaar += 1
                if a.sleutel in eigen:
                    u.herhaald_zelfde_gesprek += 1
                elif gezien_elders.get(a.sleutel, a.gesprek) != a.gesprek:
                    u.herhaald_over_gesprekken += 1
                    over[a.tool] += 1
                    if len(u.voorbeelden) < 5:
                        u.voorbeelden.append(a.sleutel)
                eigen.add(a.sleutel)
                gezien_elders.setdefault(a.sleutel, a.gesprek)
        u.per_tool_over = dict(over.most_common())
        uitslagen.append(u)
    return uitslagen


def rapport(uitslagen: list[Uitslag], groep: str) -> str:
    if not uitslagen:
        return f"Geen gesprekken met een {groep}: niets te meten.\n"
    regels = [f"| {groep} | gesprekken (met aanroepen) | aanroepen | vergelijkbaar | niet te vergelijken | "
              "herhaald zelfde gesprek | herhaald over gesprekken |", "|---|---|---|---|---|---|---|"]
    for u in uitslagen:
        regels.append(f"| {u.groep[:12]} | {u.gesprekken} ({u.met_aanroepen}) | {u.aanroepen} | {u.vergelijkbaar} | "
                      f"{u.niet_te_vergelijken} | {u.herhaald_zelfde_gesprek} | {u.herhaald_over_gesprekken} "
                      f"({u.aandeel_over:.0%}) |")
    return "\n".join(regels) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("invoer", type=Path)
    p.add_argument("--groep", choices=("werkgebied", "account"), default="werkgebied")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    uitslagen = meet(json.loads(a.invoer.read_text(encoding="utf-8")), a.groep)
    if a.json:
        json.dump([asdict(u) | {"aandeel_over": round(u.aandeel_over, 3)} for u in uitslagen], sys.stdout,
                  ensure_ascii=False, indent=1)
        sys.stdout.write("\n")
    else:
        sys.stdout.write(rapport(uitslagen, a.groep))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
