"""Het afgelegde pad tegen het verwachte pad van de ketenset (plan kennis-retrieval X3a), zonder model.

Per beurt van een opname met Lex (`bronketen-lex-opname-1`, `eval/bronketen_lex.py`) en per schakel van de keten:

- **met pad** (een beurt die het veld `pad` draagt, `agent/pad.py`, vanaf de uitrol van X3a): staat de verwachte bron
  op het pad, langs een verbinding van de goede soort (`VERBINDING`)? Een schakel die een leemte verwacht: staat de
  soort bij de leemtes?
- **bovengrens** (een oudere opname zonder pad, zoals de nulmeting): kón het pad de schakel tonen? Het pad toont een
  stap alleen als de verbinding gelegd is (de tool van die soort is aangeroepen, `bronketen_lex._geraadpleegd`) en de
  bron gebruikt is (in de doelen of bronnen van het antwoord, of gelezen). Dat is de grens van wat X3a uit die trace
  kan halen; de resultaten zelf staan niet in de opname.

Geen model, geen tokens:

    cd tools/graph-qa && uv run python -m eval.pad_ketens ../../docs/architectuur/metingen/bronketen-2026-12-04-met-lex
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from eval import bronketen, bronketen_lex

#: De soort verbinding van de set (plan §3.3) → de soorten van het pad die haar leggen (`agent/pad.py`).
VERBINDING: dict[str, frozenset[str]] = {
    "berust_op": frozenset({"grondslag"}),
    "verwijst_naar": frozenset({"verwezen_door", "verwijst_naar"}),
    "werkt_uit_gepubliceerd": frozenset({"beleidsregels", "verwezen_door"}),
    "past_toe": frozenset({"uitspraken"}),
    "gaat_over": frozenset({"standpunten"}),
    "gewijzigd_door": frozenset({"wijzigingen"}),
    "wetsgeschiedenis_van": frozenset({"kamerstukken"}),
    "noemt": frozenset({"kennisbank", "documenten", "noemt"}),
}


def _op_pad(schakel: dict[str, Any], pad: dict[str, Any]) -> str:
    soorten = VERBINDING.get(schakel["verbinding"])
    if soorten is None:
        return "geen_verbinding"
    if schakel.get("leemte"):
        return "leemte_juist" if any(l.get("verbinding") in soorten for l in pad.get("leemtes") or []) else "gemist"
    stappen = [s for s in pad.get("stappen") or [] if s.get("verbinding") in soorten]
    vindplaatsen = json.dumps([s.get("naar") for s in stappen])
    return "op_pad" if schakel.get("naar") and bronketen_lex._in_vindplaatsen(schakel["naar"], vindplaatsen) else "gemist"


def _bovengrens(schakel: dict[str, Any], beurt: dict[str, Any]) -> str:
    if VERBINDING.get(schakel["verbinding"]) is None:
        return "geen_verbinding"
    gelegd = bronketen_lex._geraadpleegd(schakel, beurt.get("toolaanroepen") or []) or any(
        t.get("tool") == "omgeving" for t in beurt.get("toolaanroepen") or [])
    if schakel.get("leemte"):
        return "kan" if gelegd else "gemist"
    vindplaatsen = json.dumps((beurt.get("antwoord") or {}).get("doelen", []) + (beurt.get("antwoord") or {}).get("bronnen", []))
    naar = schakel.get("naar") or ""
    tekst = (beurt.get("antwoord") or {}).get("tekst", "")
    gebruikt = bool(naar) and (bronketen_lex._in_vindplaatsen(naar, vindplaatsen)
                               or (not naar.startswith("urn:") and naar.rstrip(":") in tekst))
    return "kan" if gelegd and gebruikt else "niet_gebruikt" if gelegd else "niet_gelegd"


def scoor(ketenset: dict[str, Any], opname: dict[str, Any]) -> dict[str, Any]:
    per_id = {c["casus_id"]: c for c in ketenset["casussen"]}
    beurten = []
    for b in opname.get("beurten") or []:
        casus = per_id.get(b["casus_id"])
        if casus is None:
            continue
        pad = b.get("pad") if isinstance(b.get("pad"), dict) else None
        schakels = [{"nr": nr, "verbinding": s["verbinding"],
                     "uitkomst": _op_pad(s, pad) if pad is not None else _bovengrens(s, b)}
                    for nr, s in enumerate(casus["schakels"], start=1)]
        beurten.append({"casus_id": b["casus_id"], "vorm": "pad" if pad is not None else "bovengrens", "schakels": schakels,
                        **({"route": pad.get("route", "")} if pad else {})})
    goed = {"op_pad", "leemte_juist", "kan"}
    meetbaar = [s for b in beurten for s in b["schakels"] if s["uitkomst"] != "geen_verbinding"]
    return {"schema": "pad-ketens-1", "beurten": beurten,
            "totaal": {"schakels_met_verbinding": len(meetbaar), "goed": sum(s["uitkomst"] in goed for s in meetbaar),
                       "per_uitkomst": {u: sum(s["uitkomst"] == u for s in meetbaar)
                                        for u in sorted({s["uitkomst"] for s in meetbaar})},
                       "volledig": sum(all(s["uitkomst"] in goed | {"geen_verbinding"} for s in b["schakels"])
                                       for b in beurten), "beurten": len(beurten)}}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("map", type=Path, help=f"de meetmap met {bronketen_lex.OPNAME}")
    a = p.parse_args(argv)
    uit = scoor(bronketen.laad_set(), json.loads((a.map / bronketen_lex.OPNAME).read_text(encoding="utf-8")))
    print(json.dumps(uit["totaal"], ensure_ascii=False, indent=1))
    for b in uit["beurten"]:
        print(b["casus_id"], b["vorm"], " ".join(f"{s['nr']}:{s['verbinding']}={s['uitkomst']}" for s in b["schakels"]))


if __name__ == "__main__":
    main()
