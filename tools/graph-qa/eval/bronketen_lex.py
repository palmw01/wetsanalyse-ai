"""De ketenset met Lex (plan kennis en retrieval, X0b met model): maakt Lex de keten rond, en tegen welke prijs?

Dezelfde twintig ketens als `eval/bronketen.py`, maar nu als vraag aan Lex op acceptatie: één beurt per keten, elk in
een eigen gesprek, langs de acceptatie-MCP (`lex_start`, en dan het bewaarde bericht van het gesprek). Per beurt komt
een compacte regel in de opname (`opname-lex.json`, schema `bronketen-lex-opname-1`): de toolaanroepen met ronde en
doel, het antwoord (tekst, doelen en bronnen), de modelrondes en de tokens uit `contextopbouw.som` van het bericht.
`uit_bericht` maakt die regel uit het bericht dat GET /api/gesprekken/<id> teruggeeft.

**De maten per keten** (plan §6, X0b):

- **recall per schakel**: noemt het antwoord de verwachte bron? Eerst de id in de doelen of bronnen van het antwoord,
  anders de patronen uit `docs/lex-bench/bronketen/herkenning.json` op de tekst. Een leemte is juist als het antwoord
  zegt dat er niets is. Een schakel die de api vraagt (een fictief document dat in deze meting niet geladen is), is
  `niet_gemeten`, zoals zonder model. Een beurt die niet tot een antwoord kwam (de beurtlimiet), noemt niets. Daarnaast `geraadpleegd`: riep Lex de tool uit de set voor die schakel aan, met
  hetzelfde doel (regeling en artikel)?
- **volledig pad**: elke gemeten schakel bereikt of een juiste leemte;
- **juiste anker**: de eerste toolaanroep met een doel gaat naar de regeling (en het artikel) van het anker van de keten;
  daarnaast de ronde waarin Lex het anker voor het eerst raakt;
- **rang gerespecteerd**: het antwoord noemt de regeling van het anker eerder dan de eerste lagere laag (beleid,
  uitspraak, standpunt, uitvoeringsregeling, wetsgeschiedenis, eigen stuk; `ankers` en `lagen` in de herkenning).
  Geen lagere laag genoemd, of geen antwoord: niet gemeten;
- **verwant**: een gemiste schakel waarvoor het antwoord een bron van dezelfde soort noemt (een andere uitspraak van de
  instantie, een ander standpunt). Telt niet als bereikt: de set vraagt die ene bron;
- **rondes**: de modelrondes van de beurt; **tokens**: invoer + uitvoer + cache lezen + cache schrijven, zoals de
  verbruiksteller ze telt (een bovengrens voor de kosten).

**Versies van de set.** Elke opname noemt de versie waarop ze gemaakt is (`set`), en daarmee scoort het script haar
standaard. v1 (`set.json`, `herkenning.json`) blijft voor de metingen die erop gescoord zijn; v2 (`set-v2.json`,
`herkenning-v2.json`) laat bij een schakel meer verdedigbare bronnen goed tellen (`ook`) en bij het anker meer
artikelen (`anker.ook`). Een bewaarde meting op een andere versie herscoren schrijft naar een eigen map (`--uit`): een
meetmap wijzigt niet achteraf.

Scoren en herscoren, zonder acceptatie:

    cd tools/graph-qa && uv run python -m eval.bronketen_lex docs/architectuur/metingen/bronketen-<datum>-met-lex
    cd tools/graph-qa && uv run python -m eval.bronketen_lex <meetmap> --set v2 --uit <andere map>
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

from eval import bronketen
from eval.wortel import WORTEL

HERKENNING = WORTEL / "docs" / "lex-bench" / "bronketen" / "herkenning.json"
HERKENNING_V2 = WORTEL / "docs" / "lex-bench" / "bronketen" / "herkenning-v2.json"
HERKENNINGEN = {"bench-bronketen-v1": HERKENNING, "bench-bronketen-v2": HERKENNING_V2}
OPNAME = "opname-lex.json"
_ANKER = re.compile(r"^urn:bwb:(?P<bwb>BWBR\d{7})(?::artikel:(?P<artikel>[^:]+))?")
_GOED = {"bereikt", "leemte_juist"}


def laad_herkenning(pad: Path = HERKENNING) -> dict[str, Any]:
    return json.loads(pad.read_text(encoding="utf-8"))


def laad_herkenning_versie(versie: str) -> dict[str, Any]:
    return laad_herkenning(HERKENNINGEN[bronketen.versienaam(versie)])


# --- van bericht naar opname -----------------------------------------------------------------------------------------

def uit_bericht(casus_id: str, gesprek: str, bericht: dict[str, Any]) -> dict[str, Any]:
    """De compacte regel van één beurt uit het assistentbericht van GET /api/gesprekken/<id>."""
    antwoord = bericht.get("antwoord") or {}
    opbouw = bericht.get("contextopbouw") or {}
    som = opbouw.get("som") or {}
    agenten = opbouw.get("agenten") or []
    return {
        "casus_id": casus_id, "gesprek": gesprek, "run_id": bericht.get("run_id", ""),
        "uitkomst": "klaar" if bericht.get("tekst") else "zonder_antwoord",
        "profiel": agenten[-1].get("profiel_id") if agenten else opbouw.get("profiel_id"),
        "modelrondes": len(opbouw.get("aanroepen") or []),
        "toolaanroepen": [{k: t.get(k) for k in ("ronde", "tool", "doel", "status", "aantal", "has_more")}
                          for t in bericht.get("tool_executions") or []],
        "tokens": {k: int(som.get(k) or 0) for k in ("invoer", "uitvoer", "cache_lees", "cache_schrijf")},
        "antwoord": {"tekst": bericht.get("tekst", ""),
                     "doelen": [d.get("iri") for d in antwoord.get("doelen") or [] if d.get("iri")],
                     "bronnen": [b.get("iri") for b in bericht.get("bronnen") or [] if b.get("iri")]},
        "grounding": (bericht.get("grounding") or {}).get("niveau"),
        # Het afgelegde pad uit de trace (X3a), als het bericht het draagt: `eval/pad_ketens.py` scoort ertegen.
        **({"pad": bericht["pad"]} if isinstance(bericht.get("pad"), dict) and bericht["pad"] else {}),
    }


# --- scoren ----------------------------------------------------------------------------------------------------------

def _anker(iri: str) -> tuple[str, str | None]:
    m = _ANKER.match(iri)
    return (m.group("bwb"), m.group("artikel")) if m else ("", None)


def _raakt(doel: dict[str, Any] | None, bwb: str, artikel: str | None) -> bool:
    doel = doel or {}
    if doel.get("bwb_id") != bwb:
        return False
    return artikel is None or str(doel.get("artikel") or "") == artikel


def _herkend(regel: dict[str, Any] | None, tekst: str) -> bool:
    if not regel:
        return False
    zoek = lambda p: re.search(p, tekst, re.IGNORECASE) is not None  # noqa: E731
    return any(zoek(p) for p in regel["een_van"]) and all(zoek(p) for p in regel.get("en", []))


def _geraadpleegd(schakel: dict[str, Any], aanroepen: list[dict[str, Any]]) -> bool:
    """Riep Lex een tool uit de set voor deze schakel aan, met hetzelfde doel waar beide er een noemen?"""
    for a in schakel["aanroepen"]:
        for t in aanroepen:
            if t.get("tool") != a["tool"]:
                continue
            doel = t.get("doel") or {}
            if all(str(doel[k]) == str(a["args"][k]) for k in ("bwb_id", "artikel") if k in doel and k in a["args"]):
                return True
    return False


#: Een beurt die niet tot een antwoord kwam: wat er aan bronnen bij staat, is verzameld, niet genoemd.
_GEEN_ANTWOORD = re.compile(r"niet binnen de beurtlimiet", re.IGNORECASE)


def _in_vindplaatsen(doel: str, vindplaatsen: str) -> bool:
    """De verwachte id in de doelen of bronnen. Een divisie van een beleidsregel heet in de graaf
    `urn:bwb:<bwb>:id:<bwb>%2FCirculaire.divisie25%2F…`; de set noemt haar, zoals de tools zonder model, met
    `urn:bwb:<bwb>:artikel:25`. Beide vormen tellen, met de delen eronder (25.1 hoort bij 25)."""
    if bronketen.staat_in(doel, vindplaatsen):
        return True
    m = re.fullmatch(r"urn:bwb:(BWBR\d{7}):artikel:([0-9]+[a-z]*)", doel)
    if not m:
        return False
    return re.search(rf"urn:bwb:{m.group(1)}:id:[^\"]*divisie{re.escape(m.group(2))}(?![0-9A-Za-z])",
                     vindplaatsen) is not None


def _verwant(schakel: dict[str, Any], herkenning: dict[str, Any], tekst: str) -> bool:
    """Noemt het antwoord een bron van dezelfde soort (een andere uitspraak van die instantie, een ander standpunt)?"""
    patroon = (herkenning.get("verwant") or {}).get(schakel["verbinding"])
    if not patroon or not schakel.get("naar"):
        return False
    instantie = re.match(r"ECLI:NL:([A-Z]+):", schakel["naar"])
    patroon = patroon.replace("{instantie}", instantie.group(1) if instantie else "[A-Z]+")
    return re.search(patroon, tekst) is not None


def scoor_schakel(casus: dict[str, Any], schakel: dict[str, Any], regel: dict[str, Any] | None,
                  beurt: dict[str, Any], herkenning: dict[str, Any] | None = None) -> dict[str, Any]:
    if schakel.get("vereist") == "api" and casus.get("fictief"):
        return {"uitkomst": "niet_gemeten", "reden": "fictief document niet geladen", "via": None,
                "geraadpleegd": None}
    geraadpleegd = _geraadpleegd(schakel, beurt["toolaanroepen"])
    tekst = beurt["antwoord"]["tekst"]
    if beurt.get("uitkomst") != "klaar" or _GEEN_ANTWOORD.search(tekst):
        return {"uitkomst": "leemte_gemist" if schakel.get("leemte") else "gemist", "via": None,
                "geraadpleegd": geraadpleegd, "reden": "geen antwoord"}
    if schakel.get("leemte"):
        return {"uitkomst": "leemte_juist" if _herkend(regel, tekst) else "leemte_gemist", "via": None,
                "geraadpleegd": geraadpleegd}
    vindplaatsen = json.dumps(beurt["antwoord"]["doelen"] + beurt["antwoord"]["bronnen"])
    kenmerk_ok = not schakel.get("kenmerk") or _herkend({"een_van": [re.escape(schakel["kenmerk"])]}, tekst)
    if any(_in_vindplaatsen(d, vindplaatsen) for d in bronketen.doelen_van(schakel)) and kenmerk_ok:
        return {"uitkomst": "bereikt", "via": "id", "geraadpleegd": geraadpleegd}
    if _herkend(regel, tekst):
        return {"uitkomst": "bereikt", "via": "tekst", "geraadpleegd": geraadpleegd}
    return {"uitkomst": "gemist", "via": None, "geraadpleegd": geraadpleegd,
            "verwant": _verwant(schakel, herkenning or {}, tekst)}


def _eerste(patronen: list[str], tekst: str) -> int | None:
    plekken = [m.start() for p in patronen if (m := re.search(p, tekst, re.IGNORECASE))]
    return min(plekken) if plekken else None


def _rang(casus: dict[str, Any], herkenning: dict[str, Any], beurt: dict[str, Any]) -> bool | None:
    """Noemt het antwoord het anker vóór de eerste lagere laag? None als het geen lagere laag noemt of geen antwoord
    gaf. Een laag die op de naam van het anker zelf past (de Leidraad als anker), telt niet."""
    tekst = beurt["antwoord"]["tekst"]
    if beurt.get("uitkomst") != "klaar" or _GEEN_ANTWOORD.search(tekst):
        return None
    bwb, _ = _anker(casus["anker"]["bron"])
    anker = (herkenning.get("ankers") or {}).get(bwb, [])
    naam = casus["anker"].get("label", "")
    lagen = [p for p in herkenning.get("lagen") or [] if not re.search(p, naam, re.IGNORECASE)]
    laag = _eerste(lagen, tekst)
    if laag is None:
        return None
    plek = _eerste(anker, tekst)
    return plek is not None and plek < laag


def ankers_van(casus: dict[str, Any]) -> list[str]:
    """Het anker van de keten, en vanaf v2 de andere verdedigbare artikelen (`anker.ook`)."""
    return [casus["anker"]["bron"], *(a["bron"] for a in casus["anker"].get("ook", []))]


def scoor_beurt(casus: dict[str, Any], herkenning: dict[str, Any], beurt: dict[str, Any]) -> dict[str, Any]:
    regels = (herkenning.get("casussen") or {}).get(casus["casus_id"], [])
    schakels = [{"nr": nr, "verbinding": s["verbinding"], "naar": s.get("naar"),
                 **scoor_schakel(casus, s, regels[nr - 1] if nr <= len(regels) else None, beurt, herkenning)}
                for nr, s in enumerate(casus["schakels"], start=1)]
    uitkomsten = [s["uitkomst"] for s in schakels]
    if all(u in _GOED for u in uitkomsten):
        pad = "volledig"
    elif all(u in _GOED | {"niet_gemeten"} for u in uitkomsten):
        pad = "niet_volledig_gemeten"
    else:
        pad = "onderbroken"
    ankers = [_anker(a) for a in ankers_van(casus)]
    met_doel = [t for t in beurt["toolaanroepen"] if (t.get("doel") or {}).get("bwb_id")]
    raakt = lambda d: any(_raakt(d, bwb, artikel) for bwb, artikel in ankers)  # noqa: E731
    raak = [t for t in met_doel if raakt(t.get("doel"))]
    t = beurt["tokens"]
    return {
        "casus_id": casus["casus_id"], "soort": casus["soort"], "niveau": casus["niveau"], "pad": pad,
        "schakels": schakels,
        "anker_juist": bool(met_doel) and raakt(met_doel[0].get("doel")),
        "anker_ronde": raak[0].get("ronde") if raak else None,
        "rang_gerespecteerd": _rang(casus, herkenning, beurt),
        "rondes": beurt["modelrondes"], "toolaanroepen": len(beurt["toolaanroepen"]),
        "tokens": t["invoer"] + t["uitvoer"] + t["cache_lees"] + t["cache_schrijf"],
        "uitvoer": t["uitvoer"], "profiel": beurt.get("profiel"), "uitkomst": beurt.get("uitkomst"),
        "grounding": beurt.get("grounding"),
    }


def scoor(ketenset: dict[str, Any], herkenning: dict[str, Any], opname: dict[str, Any]) -> dict[str, Any]:
    per_id = {b["casus_id"]: b for b in opname["beurten"]}
    casussen = [scoor_beurt(c, herkenning, per_id[c["casus_id"]])
                for c in ketenset["casussen"] if c["casus_id"] in per_id]
    return {"schema": "bronketen-lex-uitslagen-1", "set": ketenset["versie"], "casussen": casussen,
            "totaal": _totalen(casussen)}


def _telling(schakels: list[dict[str, Any]]) -> dict[str, Any]:
    alle = len(schakels)
    goed = sum(1 for s in schakels if s["uitkomst"] in _GOED)
    gemeten = sum(1 for s in schakels if s["uitkomst"] != "niet_gemeten")
    geraadpleegd = sum(1 for s in schakels if s.get("geraadpleegd"))
    verwant = sum(1 for s in schakels if s.get("verwant"))
    return {"schakels": alle, "gemeten": gemeten, "goed": goed, "geraadpleegd": geraadpleegd, "verwant": verwant,
            "recall_gemeten": round(goed / gemeten, 3) if gemeten else None,
            "recall_alle": round(goed / alle, 3) if alle else None}


def _totalen(casussen: list[dict[str, Any]]) -> dict[str, Any]:
    alle = [s for c in casussen for s in c["schakels"]]
    per_verbinding: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in alle:
        per_verbinding[s["verbinding"]].append(s)
    per_soort: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in casussen:
        per_soort[c["soort"]].append(c)
    tel: dict[str, dict[str, int]] = {"uitkomsten": defaultdict(int), "paden": defaultdict(int)}
    for s in alle:
        tel["uitkomsten"][s["uitkomst"]] += 1
    for c in casussen:
        tel["paden"][c["pad"]] += 1
    rang = [c["rang_gerespecteerd"] for c in casussen if c["rang_gerespecteerd"] is not None]
    rondes = [c["rondes"] for c in casussen]
    tokens = [c["tokens"] for c in casussen]
    return {
        **_telling(alle),
        "uitkomsten": dict(sorted(tel["uitkomsten"].items())),
        "paden": dict(sorted(tel["paden"].items())),
        "volledig_pad": tel["paden"]["volledig"],
        "casussen": len(casussen),
        "anker_juist": sum(1 for c in casussen if c["anker_juist"]),
        "anker_geraakt": sum(1 for c in casussen if c["anker_ronde"] is not None),
        "rang_gerespecteerd": sum(1 for r in rang if r), "rang_gemeten": len(rang),
        "rondes_gemiddeld": round(statistics.mean(rondes), 1) if rondes else None,
        "rondes_mediaan": statistics.median(rondes) if rondes else None,
        "rondes_max": max(rondes) if rondes else None,
        "tokens_totaal": sum(tokens),
        "tokens_gemiddeld": round(statistics.mean(tokens)) if tokens else None,
        "tokens_mediaan": round(statistics.median(tokens)) if tokens else None,
        "per_verbinding": {k: _telling(v) for k, v in sorted(per_verbinding.items())},
        "per_soort": {k: {**_telling([s for c in v for s in c["schakels"]]),
                          "volledig_pad": sum(1 for c in v if c["pad"] == "volledig"), "casussen": len(v),
                          "rondes_gemiddeld": round(statistics.mean(c["rondes"] for c in v), 1),
                          "tokens_gemiddeld": round(statistics.mean(c["tokens"] for c in v))}
                      for k, v in sorted(per_soort.items())},
    }


# --- rapport ---------------------------------------------------------------------------------------------------------

def _pct(x: float | None) -> str:
    return "–" if x is None else f"{round(x * 100)}%"


def _k(n: int | None) -> str:
    return "–" if n is None else f"{round(n / 1000)}k"


def rapport(uitslagen: dict[str, Any], ketenset: dict[str, Any]) -> str:
    t = uitslagen["totaal"]
    regels = [
        f"# Ketenset met Lex ({uitslagen['set']})", "",
        f"- schakels: {t['goed']} van {t['schakels']} genoemd (recall over alle {_pct(t['recall_alle'])}, over de "
        f"{t['gemeten']} gemeten {_pct(t['recall_gemeten'])}); tool uit de set aangeroepen bij {t['geraadpleegd']}; "
        f"gemist maar een verwante bron genoemd (een andere uitspraak of een ander standpunt): {t['verwant']}",
        f"- volledig pad: {t['volledig_pad']} van {t['casussen']} casussen; paden: "
        + ", ".join(f"{k} {v}" for k, v in t["paden"].items()),
        "- uitkomsten: " + ", ".join(f"{k} {v}" for k, v in t["uitkomsten"].items()),
        f"- juiste anker als eerste doel: {t['anker_juist']} van {t['casussen']}; anker ooit geraakt: "
        f"{t['anker_geraakt']}",
        f"- rang gerespecteerd (het anker genoemd vóór de eerste lagere laag): {t['rang_gerespecteerd']} van "
        f"{t['rang_gemeten']}",
        f"- modelrondes: gemiddeld {t['rondes_gemiddeld']}, mediaan {t['rondes_mediaan']}, hoogstens {t['rondes_max']}",
        f"- tokens (met cache): totaal {t['tokens_totaal']:,}".replace(",", ".")
        + f", gemiddeld {_k(t['tokens_gemiddeld'])}, mediaan {_k(t['tokens_mediaan'])} per beurt", "",
        "## Per soort verbinding", "", "| verbinding | genoemd | geraadpleegd | gemeten | schakels | recall gemeten |",
        "|---|---|---|---|---|---|",
    ]
    for k, v in t["per_verbinding"].items():
        regels.append(f"| {k} | {v['goed']} | {v['geraadpleegd']} | {v['gemeten']} | {v['schakels']} | "
                      f"{_pct(v['recall_gemeten'])} |")
    regels += ["", "## Per ketensoort", "",
               "| soort | volledig pad | schakels genoemd | gemeten | rondes gem. | tokens gem. |",
               "|---|---|---|---|---|---|"]
    for k, v in t["per_soort"].items():
        regels.append(f"| {k} | {v['volledig_pad']}/{v['casussen']} | {v['goed']}/{v['schakels']} | {v['gemeten']} | "
                      f"{v['rondes_gemiddeld']} | {_k(v['tokens_gemiddeld'])} |")
    labels = {c["casus_id"]: c for c in ketenset["casussen"]}
    regels += ["", "## Per casus", ""]
    for c in uitslagen["casussen"]:
        anker = "juist" if c["anker_juist"] else ("later" if c["anker_ronde"] is not None else "niet geraakt")
        rang = {True: "ja", False: "nee", None: "–"}[c["rang_gerespecteerd"]]
        regels.append(f"**{c['casus_id']}** ({c['soort']}, {c['pad']}; anker {anker}, rang {rang}, "
                      f"{c['rondes']} rondes, {c['toolaanroepen']} toolaanroepen, {_k(c['tokens'])} tokens, "
                      f"profiel {c['profiel']})")
        for s, bron in zip(c["schakels"], labels[c["casus_id"]]["schakels"], strict=True):
            via = f" (via {s['via']})" if s.get("via") else ""
            raad = {True: "; tool aangeroepen", False: "; tool niet aangeroepen", None: ""}[s.get("geraadpleegd")]
            raad += "; een verwante bron genoemd" if s.get("verwant") else ""
            reden = f" – {s['reden']}" if s.get("reden") else ""
            regels.append(f"- {s['nr']}. {s['verbinding']} → {bron['label']}: **{s['uitkomst']}**{via}{raad}{reden}")
        regels.append("")
    return "\n".join(regels)


# --- main ------------------------------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("map", type=Path, help=f"de meetmap met {OPNAME}; schrijft er uitslagen.json en rapport.md in")
    p.add_argument("--set", help="de versie van de set (v1, v2); standaard die van de opname")
    p.add_argument("--uit", type=Path, help="schrijf de uitslagen hierheen in plaats van in de meetmap")
    a = p.parse_args(argv)
    opname = json.loads((a.map / OPNAME).read_text(encoding="utf-8"))
    versie = bronketen.versienaam(a.set or opname["set"])
    if versie != opname["set"] and not a.uit:
        p.error(f"de opname is op {opname['set']} gemaakt; herscoren op {versie} kan alleen met --uit "
                "(een meetmap wijzigt niet achteraf)")
    ketenset = bronketen.laad_versie(versie)
    uitslagen = scoor(ketenset, laad_herkenning_versie(versie), opname)
    uit = a.uit or a.map
    uit.mkdir(parents=True, exist_ok=True)
    (uit / "uitslagen.json").write_text(json.dumps(uitslagen, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tekst = rapport(uitslagen, ketenset)
    (uit / "rapport.md").write_text(tekst + "\n", encoding="utf-8")
    print(tekst)

if __name__ == "__main__":
    main()
