"""De ketenset zonder model (plan kennis en retrieval, X0b): bereiken de tools in code elke schakel van een keten?

De set (`docs/lex-bench/bronketen/set.json`) legt per ketenvraag een verwacht pad vast: per schakel de bron (id) waar Lex
moet uitkomen, de soort verbinding (plan §3.3) en de aanroepen van de getypeerde toollaag die die schakel in code
leggen. Dit script voert die aanroepen uit via `tools.dispatch` (dezelfde uitvoering als Lex en `graph-qa-mcp`), volgt
een `vervolg` tot `MAX_PAGINAS`, en kijkt of de verwachte id in het resultaat staat.

**Wat dit meet, en wat niet.** Het meet de *bovengrens* van wat de tools vandaag bereiken als je het juiste begin en de
juiste tool kiest: geen model, geen tokens. Een schakel die hier gemist wordt, kan Lex ook niet leggen; een schakel die
hier bereikt wordt, legt Lex nog niet vanzelf. Dat laatste meet de nulmeting met Lex (X0b met model), met de maten die
hier leeg blijven: het juiste anker, de rang, rondes en tokens.

**Uitkomst per schakel:**

- `bereikt`: de verwachte id (en het kenmerk, als de schakel er een noemt) staat in een resultaat;
- `gemist`: alle aanroepen gelukt, de id staat er niet in;
- `leemte_juist` / `leemte_gemist`: bij een schakel die niet bestaat, een leeg resultaat (juist) of toch rijen;
- `fout`: elke aanroep gaf een fout;
- `niet_gemeten`: de schakel vraagt de api (eigen documenten, kennisbank) of een connector die hier uit staat.

**De maten:** recall per schakel (over de gemeten schakels, en over alle), een volledig pad (elke schakel van de casus
bereikt of een juiste leemte), hoeveel ervan op de eerste pagina staan (een model bladert zelden verder), per soort
verbinding en per ketensoort, en het aantal aanroepen dat een pad zonder model minstens kost.

**De opname.** Per aanroep en pagina bewaart het script alleen welke id's en kenmerken uit de set in het resultaat
staan, de status en of het leeg was; geen tekst. Daarmee herscoort `--herscoor` een meting zonder graaf, en blijft er
geen tekst van derden in de repo.

Draaien tegen een graaf (GRAPHDB_MCP_URL, GRAPHDB_TOKEN, de connectors met CONNECTOR_<NAAM>=true):

    cd tools/graph-qa && uv run python -m eval.bronketen --naar <naam>
    uv run python -m eval.bronketen --herscoor docs/architectuur/metingen/bronketen-<datum>-<naam>/opname.json
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import defaultdict
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from eval.wortel import WORTEL

SET = WORTEL / "docs" / "lex-bench" / "bronketen" / "set.json"
SET_V2 = WORTEL / "docs" / "lex-bench" / "bronketen" / "set-v2.json"
#: De versies van de set. v1 blijft voor de metingen die erop gescoord zijn; een opname noemt haar versie (`set`).
SETS = {"bench-bronketen-v1": SET, "bench-bronketen-v2": SET_V2}
NIEUWSTE = "bench-bronketen-v2"
METINGEN = WORTEL / "docs" / "architectuur" / "metingen"
#: Hoeveel pagina's het script een `vervolg` volgt. Ruim: een model leest er zelden meer dan twee, dus wat pas na
#: pagina vijf staat, is voor Lex in de praktijk niet bereikbaar; het rapport noemt de pagina waarop iets staat.
MAX_PAGINAS = 20
#: Fouten van een externe dienst die een tweede poging verdienen; een fout in het verzoek herhaalt zich.
_TIJDELIJK = {"bwb_verzoek_mislukt", "rechtspraak_verzoek_mislukt", "kamerstukken_verzoek_mislukt",
              "bekendmakingen_verzoek_mislukt", "graaf_onbereikbaar"}
#: Een schakel die hierop stuit, is niet gemeten: de bron staat in deze omgeving uit.
_NIET_GEMETEN = {"documenten_uit", "connector_uit", "bron_uit"}
_TEKSTFOUT = re.compile(r"^Fout bij tool '[^']*' \[(?P<code>[^\]]+)\]")

#: De maten die alleen met Lex te meten zijn (plan X0b); de meting zonder model laat ze leeg.
MATEN_MET_MODEL = ("anker_juist", "rang_gerespecteerd", "rondes", "tokens")

Aanroeper = Callable[[str, dict[str, Any]], str]


# --- de set ----------------------------------------------------------------------------------------------------------

def laad_set(pad: Path = SET) -> dict[str, Any]:
    return json.loads(pad.read_text(encoding="utf-8"))


def versienaam(versie: str) -> str:
    """`v2` of `bench-bronketen-v2` → `bench-bronketen-v2`; een onbekende versie is een fout."""
    naam = versie if versie.startswith("bench-") else f"bench-bronketen-{versie}"
    if naam not in SETS:
        raise ValueError(f"onbekende versie van de ketenset: {versie} (bekend: {', '.join(SETS)})")
    return naam


def laad_versie(versie: str) -> dict[str, Any]:
    return laad_set(SETS[versienaam(versie)])


def doelen_van(schakel: dict[str, Any]) -> list[str]:
    """De bronnen die voor een schakel goed tellen: `naar`, en vanaf v2 de verdedigbare alternatieven in `ook`."""
    return [d for d in [schakel.get("naar"), *schakel.get("ook", [])] if d]


def doelen(ketenset: dict[str, Any]) -> list[str]:
    """Alles waar de opname naar kijkt: elke verwachte id en elk kenmerk uit de set."""
    uit: set[str] = set()
    for c in ketenset["casussen"]:
        for s in c["schakels"]:
            uit.update(doelen_van(s))
            if s.get("kenmerk"):
                uit.add(s["kenmerk"])
    return sorted(uit)


def staat_in(doel: str, tekst: str) -> bool:
    """Staat deze id in de tekst, als hele id? `urn:bwb:BWBR0024096:artikel:25` telt niet in `…:artikel:250`, wel in
    `…:artikel:25:o:1` (een deel ervan). Een doel dat op een dubbele punt eindigt is een voorvoegsel."""
    if doel.endswith(":"):
        return doel in tekst
    return re.search(re.escape(doel) + r"(?![A-Za-z0-9])", tekst) is not None


# --- uitvoeren -------------------------------------------------------------------------------------------------------

def foutcode(tekst: str) -> str:
    """De code van een fout, of "" als het resultaat geen fout is."""
    if m := _TEKSTFOUT.match(tekst):
        return m.group("code")
    if tekst.startswith(("Fout bij tool", "Onbekende tool")):
        return "tool_fout"
    try:
        data = json.loads(tekst)
    except ValueError:
        return ""
    if isinstance(data, dict) and data.get("status") in {"error", "unavailable", "invalid_request"}:
        return str(data.get("reden") or data.get("status"))
    return ""


def _is_leeg(tekst: str) -> bool:
    try:
        data = json.loads(tekst)
    except ValueError:
        return False
    return isinstance(data, dict) and data.get("status") == "ok" and not data.get("resultaten")


def _vervolg(tekst: str) -> dict[str, Any] | None:
    try:
        data = json.loads(tekst)
    except ValueError:
        return None
    v = data.get("vervolg") if isinstance(data, dict) else None
    return v if isinstance(v, dict) and isinstance(v.get("args"), dict) else None


def _roep(aanroep: Aanroeper, tool: str, args: dict[str, Any], pogingen: int, wacht: float) -> str:
    tekst = ""
    for poging in range(pogingen):
        tekst = aanroep(tool, dict(args))
        if foutcode(tekst) not in _TIJDELIJK:
            break
        if poging + 1 < pogingen:
            time.sleep(wacht)
    return tekst


def voer_uit(ketenset: dict[str, Any], aanroep: Aanroeper, *, max_paginas: int = MAX_PAGINAS,
             pogingen: int = 2, wacht: float = 2.0) -> dict[str, Any]:
    """Voer elke aanroep van de set uit en leg per pagina vast welke doelen uit de set erin staan. Een aanroep die
    in de set dubbel voorkomt, draait één keer."""
    alle_doelen = doelen(ketenset)
    cache: dict[str, list[dict[str, Any]]] = {}
    for c in ketenset["casussen"]:
        for s in c["schakels"]:
            for a in s["aanroepen"]:
                sleutel = _sleutel(a)
                if sleutel in cache:
                    continue
                paginas: list[dict[str, Any]] = []
                args = dict(a["args"])
                while len(paginas) < max_paginas:
                    tekst = _roep(aanroep, a["tool"], args, pogingen, wacht)
                    code = foutcode(tekst)
                    paginas.append({"status": code or "ok", "leeg": not code and _is_leeg(tekst),
                                    "gevonden": [d for d in alle_doelen if not code and staat_in(d, tekst)]})
                    v = None if code else _vervolg(tekst)
                    if v is None:
                        break
                    args = v["args"]
                cache[sleutel] = paginas
    return {"schema": "bronketen-opname-1", "set": ketenset["versie"], "max_paginas": max_paginas,
            "aanroepen": [{"sleutel": k, "paginas": p} for k, p in cache.items()]}


def _sleutel(a: dict[str, Any]) -> str:
    return a["tool"] + " " + json.dumps(a["args"], sort_keys=True, ensure_ascii=False)


# --- scoren ----------------------------------------------------------------------------------------------------------

def scoor_schakel(schakel: dict[str, Any], opname: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """De uitkomst van één schakel uit de opname van haar aanroepen."""
    paginas_per_aanroep = [opname.get(_sleutel(a), []) for a in schakel["aanroepen"]]
    statussen = [p["status"] for ps in paginas_per_aanroep for p in ps]
    aanroepen = sum(len(ps) for ps in paginas_per_aanroep)
    uit: dict[str, Any] = {"aanroepen": aanroepen, "pagina": None, "nodig": aanroepen}
    if not schakel["aanroepen"]:
        return {**uit, "uitkomst": "gemist", "reden": "geen tool legt deze verbinding"}
    if statussen and all(s in _NIET_GEMETEN for s in statussen):
        return {**uit, "uitkomst": "niet_gemeten", "reden": sorted(set(statussen))[0]}
    gelukt = [ps for ps in paginas_per_aanroep if ps and all(p["status"] == "ok" for p in ps)]
    if schakel.get("leemte"):
        if not gelukt:
            return {**uit, "uitkomst": "fout", "reden": ", ".join(sorted(set(statussen)))}
        leeg = all(p["leeg"] for ps in gelukt for p in ps)
        return {**uit, "uitkomst": "leemte_juist" if leeg else "leemte_gemist"}
    goed, kenmerk = doelen_van(schakel), schakel.get("kenmerk")
    eerder = 0
    for ps in paginas_per_aanroep:
        for i, p in enumerate(ps, start=1):
            if any(d in p["gevonden"] for d in goed) and (not kenmerk or kenmerk in p["gevonden"]):
                # `nodig`: de aanroepen tot en met de pagina waarop de bron staat, met de aanroepen ervóór helemaal.
                return {**uit, "uitkomst": "bereikt", "pagina": i, "nodig": eerder + i}
        eerder += len(ps)
    if not gelukt and not any(p["status"] == "ok" for ps in paginas_per_aanroep for p in ps):
        return {**uit, "uitkomst": "fout", "reden": ", ".join(sorted(set(statussen)))}
    return {**uit, "uitkomst": "gemist"}


_GOED = {"bereikt", "leemte_juist"}


def scoor(ketenset: dict[str, Any], opname: dict[str, Any]) -> dict[str, Any]:
    """De uitslagen per casus en de maten over de set."""
    per_sleutel = {a["sleutel"]: a["paginas"] for a in opname["aanroepen"]}
    casussen = []
    for c in ketenset["casussen"]:
        schakels = []
        for nr, s in enumerate(c["schakels"], start=1):
            schakels.append({"nr": nr, "verbinding": s["verbinding"], "naar": s.get("naar"),
                             **scoor_schakel(s, per_sleutel)})
        uitkomsten = [s["uitkomst"] for s in schakels]
        if all(u in _GOED for u in uitkomsten):
            pad = "volledig"
        elif any(u == "niet_gemeten" for u in uitkomsten) and all(u in _GOED | {"niet_gemeten"} for u in uitkomsten):
            pad = "niet_volledig_gemeten"
        else:
            pad = "onderbroken"
        casussen.append({"casus_id": c["casus_id"], "soort": c["soort"], "pad": pad,
                         "nodig": sum(s["nodig"] for s in schakels), "schakels": schakels,
                         **{m: None for m in MATEN_MET_MODEL}})
    return {"schema": "bronketen-uitslagen-1", "set": ketenset["versie"], "casussen": casussen,
            "totaal": _totalen(casussen)}


def _telling(schakels: list[dict[str, Any]]) -> dict[str, Any]:
    alle = len(schakels)
    goed = sum(1 for s in schakels if s["uitkomst"] in _GOED)
    gemeten = sum(1 for s in schakels if s["uitkomst"] != "niet_gemeten")
    # Een model leest zelden verder dan de eerste pagina: wat daar staat, is de realistische bovengrens.
    eerste = sum(1 for s in schakels if s["uitkomst"] == "leemte_juist" or (s["uitkomst"] == "bereikt" and s["pagina"] == 1))
    return {"schakels": alle, "gemeten": gemeten, "goed": goed, "goed_op_pagina_1": eerste,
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
    uitkomsten: dict[str, int] = defaultdict(int)
    for s in alle:
        uitkomsten[s["uitkomst"]] += 1
    paden: dict[str, int] = defaultdict(int)
    for c in casussen:
        paden[c["pad"]] += 1
    return {
        **_telling(alle),
        "uitkomsten": dict(sorted(uitkomsten.items())),
        "paden": dict(sorted(paden.items())),
        "volledig_pad": paden["volledig"],
        "casussen": len(casussen),
        "nodig_per_pad": round(sum(c["nodig"] for c in casussen) / len(casussen), 1) if casussen else None,
        "na_pagina_1": sorted(f"{c['casus_id']}.{s['nr']} (p. {s['pagina']})" for c in casussen for s in c["schakels"]
                              if s["uitkomst"] == "bereikt" and s["pagina"] > 1),
        "per_verbinding": {k: _telling(v) for k, v in sorted(per_verbinding.items())},
        "per_soort": {k: {**_telling([s for c in v for s in c["schakels"]]),
                          "volledig_pad": sum(1 for c in v if c["pad"] == "volledig"), "casussen": len(v)}
                      for k, v in sorted(per_soort.items())},
    }


# --- rapport ---------------------------------------------------------------------------------------------------------

def _pct(x: float | None) -> str:
    return "–" if x is None else f"{round(x * 100)}%"


def rapport(uitslagen: dict[str, Any], ketenset: dict[str, Any]) -> str:
    t = uitslagen["totaal"]
    regels = [
        f"# Ketenset zonder model ({uitslagen['set']})", "",
        f"- schakels: {t['goed']} van {t['schakels']} goed (recall over alle {_pct(t['recall_alle'])}, "
        f"over de {t['gemeten']} gemeten {_pct(t['recall_gemeten'])})",
        f"- volledig pad: {t['volledig_pad']} van {t['casussen']} casussen; paden: "
        + ", ".join(f"{k} {v}" for k, v in t["paden"].items()),
        "- uitkomsten: " + ", ".join(f"{k} {v}" for k, v in t["uitkomsten"].items()),
        f"- goed op de eerste pagina: {t['goed_op_pagina_1']} van {t['gemeten']} gemeten; pas later: "
        + (", ".join(t["na_pagina_1"]) or "geen"),
        f"- aanroepen per pad tot de laatste schakel (pagina's meegeteld, zonder model): {t['nodig_per_pad']}", "",
        "## Per soort verbinding", "", "| verbinding | goed | op p. 1 | gemeten | schakels | recall gemeten |",
        "|---|---|---|---|---|---|",
    ]
    for k, v in t["per_verbinding"].items():
        regels.append(f"| {k} | {v['goed']} | {v['goed_op_pagina_1']} | {v['gemeten']} | {v['schakels']} | "
                      f"{_pct(v['recall_gemeten'])} |")
    regels += ["", "## Per ketensoort", "", "| soort | volledig pad | schakels goed | gemeten | recall gemeten |",
               "|---|---|---|---|---|"]
    for k, v in t["per_soort"].items():
        regels.append(f"| {k} | {v['volledig_pad']}/{v['casussen']} | {v['goed']}/{v['schakels']} | {v['gemeten']} | "
                      f"{_pct(v['recall_gemeten'])} |")
    labels = {c["casus_id"]: c for c in ketenset["casussen"]}
    regels += ["", "## Per casus", ""]
    for c in uitslagen["casussen"]:
        regels.append(f"**{c['casus_id']}** ({c['soort']}, {c['pad']}, {c['nodig']} aanroepen nodig)")
        for s, bron in zip(c["schakels"], labels[c["casus_id"]]["schakels"], strict=True):
            waar = f", pagina {s['pagina']}" if s.get("pagina") else ""
            reden = f" – {s['reden']}" if s.get("reden") else ""
            regels.append(f"- {s['nr']}. {s['verbinding']} → {bron['label']}: **{s['uitkomst']}**{waar}{reden}")
        regels.append("")
    return "\n".join(regels)


# --- main ------------------------------------------------------------------------------------------------------------

def _live_aanroeper() -> tuple[Aanroeper, Callable[[], None]]:
    from agent import tools
    from agent.adapters.graphdb_graph import make_graph
    from agent.config import Settings

    settings = Settings.from_env()
    graph = make_graph(settings)
    return (lambda tool, args: tools.dispatch(tool, graph, args, settings)), graph.close


def _schrijf(map_: Path, opname: dict[str, Any], uitslagen: dict[str, Any], ketenset: dict[str, Any]) -> None:
    map_.mkdir(parents=True, exist_ok=True)
    (map_ / "opname.json").write_text(json.dumps(opname, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (map_ / "uitslagen.json").write_text(json.dumps(uitslagen, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (map_ / "rapport.md").write_text(rapport(uitslagen, ketenset) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--naar", metavar="NAAM", help="schrijf de meting als meetmap bronketen-<datum>-<NAAM>")
    p.add_argument("--datum", help="de datum van de meting (standaard vandaag)")
    p.add_argument("--herscoor", type=Path, metavar="OPNAME", help="scoor een bewaarde opname, zonder graaf")
    p.add_argument("--max-paginas", type=int, default=MAX_PAGINAS)
    p.add_argument("--set", help="de versie van de set (v1, v2); standaard die van de opname, en live de nieuwste")
    a = p.parse_args(argv)
    if a.herscoor:
        opname = json.loads(a.herscoor.read_text(encoding="utf-8"))
        ketenset = laad_versie(a.set or opname["set"])
    else:
        ketenset = laad_versie(a.set or NIEUWSTE)
        from eval.run_eval import _laad_env

        _laad_env()
        aanroep, sluit = _live_aanroeper()
        try:
            opname = voer_uit(ketenset, aanroep, max_paginas=a.max_paginas)
        finally:
            sluit()
    uitslagen = scoor(ketenset, opname)
    if a.naar:
        _schrijf(METINGEN / f"bronketen-{a.datum or date.today().isoformat()}-{a.naar}", opname, uitslagen, ketenset)
    print(rapport(uitslagen, ketenset))


if __name__ == "__main__":
    main()
