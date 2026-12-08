"""De meting van de scenario-opzet (G10c): oordelen per geval uit `eval/scenario_opzet.jsonl`.

Geen model in dit script: het beoordeelt uitkomsten. Die komen van de meting op acceptatie (de vraagkaart `scenario` en de
deelvragen uit de intake, met de acceptatie-MCP; `geschrapt` uit de logregel `scenario-opzet getoetst`), of lokaal met
`--lokaal` (één aanroep van `stel_op` en `deelvragen_bij_stappen` per geval, alleen met akkoord: het kost tokens).

Een uitkomst per geval: `{"stappen": [{gebeurtenis, moment, soort}], "vragen": [...], "geschrapt": n,
"deelvragen": [{"vraag", "stappen": [index]}]}`.

    uv run python -m eval.scenario_opzet_eval beoordeel uitkomsten.json
    uv run python -m eval.scenario_opzet_eval beoordeel --referentie      # de referentie zelf: alles hoort te kloppen
    uv run python -m eval.scenario_opzet_eval lokaal --naar uitkomsten.json   # met een echt model
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from agent import scenario_opzet as so

SET = Path(__file__).with_name("scenario_opzet.jsonl")


def gevallen(pad: Path = SET) -> list[dict[str, Any]]:
    return [json.loads(r) for r in pad.read_text(encoding="utf-8").splitlines() if r.strip() and not r.startswith("#")]


def _plek(gebeurtenis: str, geval: dict[str, Any]) -> int | None:
    """De referentiestap die deze gebeurtenis draagt: die met de term (als heel woord) die het eerst in de zin staat,
    want dat is het onderwerp ("Betaling van de naheffingsaanslag" is een betaling, geen naheffingsaanslag). Op dezelfde plek gaat de
    langste term voor ("uitspraak op bezwaar" voor "uitspraak"), daarna de eerste stap; zonder treffer geen."""
    g = gebeurtenis.casefold()
    treffers = [(m.start(), -len(t), i) for i, ref in enumerate(geval["stappen"]) for t in ref["termen"]
                if (m := re.search(rf"\b{re.escape(t.casefold())}\b", g))]
    return min(treffers)[2] if treffers else None


#: Een vraag naar het tijdstip, in andere woorden dan de trefwoorden van de set ("op welk moment").
TIJDSTIP = ("wanneer", "datum", "op welk moment", "welk moment", "tijdstip", "op welke dag")


def _gevraagd(vragen: str, trefwoorden: list[str]) -> bool:
    """Of een ontbrekend feit gevraagd is: een van de trefwoorden, en bij een tijdstip ook de andere woorden ervoor."""
    woorden = list(trefwoorden) + (list(TIJDSTIP) if set(trefwoorden) & {"wanneer", "datum"} else [])
    return any(w in vragen for w in woorden)


def beoordeel(geval: dict[str, Any], uit: dict[str, Any]) -> dict[str, Any]:
    stappen = uit.get("stappen") or []
    plekken = [p for p in (_plek(s.get("gebeurtenis", ""), geval) for s in stappen) if p is not None]
    gevonden = set(plekken)
    toegestaan = {f.sleutel for f in so.feiten(geval["praktijkvoorbeeld"])}
    verzonnen = [f.tekst for s in stappen for veld in ("gebeurtenis", "moment")
                 for f in so.feiten(s.get(veld, "")) if f.sleutel not in toegestaan]
    vragen = " ".join(uit.get("vragen") or []).casefold()
    gevraagd = [_gevraagd(vragen, trefwoorden) for trefwoorden in geval.get("ontbreekt") or []]
    oordeel: dict[str, Any] = {
        "id": geval["id"],
        "chronologisch": plekken == sorted(plekken),
        "term_van_de_wet": round(len(gevonden) / len(geval["stappen"]), 2),
        "verzonnen_in_stap": verzonnen,
        "geschrapt": int(uit.get("geschrapt") or 0),
        "ontbrekend_gevraagd": round(sum(gevraagd) / len(gevraagd), 2) if gevraagd else 1.0,
    }
    if "deelvragen" in uit:
        dv = uit.get("deelvragen") or []
        inhoudelijk = [d for d in dv if not d["vraag"].casefold().startswith("wat is")]
        gedekt = {i for d in dv for i in d.get("stappen") or []}
        oordeel["deelvraag_aan_stap"] = (round(sum(bool(d.get("stappen")) for d in inhoudelijk) / len(inhoudelijk), 2)
                                         if inhoudelijk else 1.0)
        oordeel["stap_gedekt"] = round(len(gedekt & set(range(len(stappen)))) / len(stappen), 2) if stappen else 0.0
    return oordeel


def _referentie(geval: dict[str, Any]) -> dict[str, Any]:
    """De referentie als uitkomst: de eerste term per stap, de vragen uit `ontbreekt`."""
    return {"stappen": [{"gebeurtenis": r["termen"][0][:1].upper() + r["termen"][0][1:], "moment": r.get("moment", ""),
                         "soort": "gebeurtenis"} for r in geval["stappen"]],
            "vragen": [f"Wat is de {w[0]}?" for w in geval.get("ontbreekt") or []], "geschrapt": 0,
            "deelvragen": geval.get("deelvragen") or []}


def samen(oordelen: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(oordelen) or 1
    uit = {"gevallen": len(oordelen),
           "chronologisch": sum(o["chronologisch"] for o in oordelen),
           "term_van_de_wet": round(sum(o["term_van_de_wet"] for o in oordelen) / n, 2),
           "verzonnen_in_stap": sum(len(o["verzonnen_in_stap"]) for o in oordelen),
           "geschrapt": sum(o["geschrapt"] for o in oordelen),
           "ontbrekend_gevraagd": round(sum(o["ontbrekend_gevraagd"] for o in oordelen) / n, 2)}
    met = [o for o in oordelen if "deelvraag_aan_stap" in o]
    if met:
        uit["deelvraag_aan_stap"] = round(sum(o["deelvraag_aan_stap"] for o in met) / len(met), 2)
        uit["stap_gedekt"] = round(sum(o["stap_gedekt"] for o in met) / len(met), 2)
    return uit


def _lokaal(naar: Path) -> None:
    from agent.config import Settings
    from agent.adapters.anthropic_llm import AnthropicLLM
    settings = Settings()
    llm = AnthropicLLM(settings)
    uitkomsten: dict[str, Any] = {}
    for g in gevallen():
        opzet = so.stel_op(llm, settings.llm_model, f"Analysevraag: {g['analysevraag']}", g["praktijkvoorbeeld"])
        werkgebied = {"naam": g["id"], "analysevraag": g["analysevraag"], "praktijkvoorbeeld": g["praktijkvoorbeeld"],
                      "deelvragen": []}
        dv = (so.deelvragen_bij_stappen(llm, settings.llm_model, werkgebied, opzet["stappen"], {})
              if opzet["stappen"] else [])
        uitkomsten[g["id"]] = {**opzet, "deelvragen": dv}
        print(g["id"], "klaar", file=sys.stderr)
    naar.write_text(json.dumps(uitkomsten, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("beoordeel")
    b.add_argument("uitkomsten", nargs="?", type=Path)
    b.add_argument("--referentie", action="store_true")
    lo = sub.add_parser("lokaal")
    lo.add_argument("--naar", type=Path, required=True)
    a = p.parse_args(argv)
    if a.cmd == "lokaal":
        _lokaal(a.naar)
        return 0
    if a.referentie:
        uitkomsten = {g["id"]: _referentie(g) for g in gevallen()}
    elif a.uitkomsten:
        uitkomsten = json.loads(a.uitkomsten.read_text(encoding="utf-8"))
    else:
        p.error("geef uitkomsten of --referentie")
    oordelen = [beoordeel(g, uitkomsten[g["id"]]) for g in gevallen() if g["id"] in uitkomsten]
    print(json.dumps({"per_geval": oordelen, "samen": samen(oordelen)}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
