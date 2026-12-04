"""De ankerstap op de ketenset, zonder model: krijgt een vraag die een bepaling omschrijft het juiste anker?

Per casus van de set (`docs/lex-bench/bronketen/set.json`) draait `anker.herken` op de vraag, tegen de graaf, en kijkt
waar het anker van de set staat: als anker (de vraag noemt het), als kandidaat (de vraag omschrijft het, eindmeting spoor
X §2–3) en op welke plek, of nergens. Een anker dat een regeling is, telt als gevonden als de regeling een anker is.
Geen model, geen tokens.

    uv run python -m eval.anker_kandidaten --naar <map>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from eval.bronketen import laad_set


def beoordeel(casus: dict[str, Any], ankers: list[dict[str, Any]]) -> dict[str, Any]:
    """Waar het anker van de set staat tussen de ankers en kandidaten van de vraag."""
    doel = casus["anker"]["bron"]
    gewoon = [a["id"] for a in ankers if a["soort"] != "kandidaat"]
    kandidaten = [a["id"] for a in ankers if a["soort"] == "kandidaat"]
    if doel in gewoon:
        uitkomst, plek = "anker", None
    elif doel in kandidaten:
        uitkomst, plek = "kandidaat", kandidaten.index(doel) + 1
    else:
        uitkomst, plek = "niet", None
    return {"casus_id": casus["casus_id"], "vraag": casus["vraag"], "verwacht": doel, "uitkomst": uitkomst,
            "plek": plek, "ankers": gewoon, "kandidaten": [{"id": a["id"], "label": a["label"]} for a in ankers
                                                           if a["soort"] == "kandidaat"]}


def rapport(uitslagen: list[dict[str, Any]]) -> str:
    regels = ["| casus | verwacht | uitkomst | kandidaten |", "|---|---|---|---|"]
    for u in uitslagen:
        uitkomst = u["uitkomst"] + (f" ({u['plek']})" if u["plek"] else "")
        kand = "; ".join(k["id"].split(":", 2)[-1] for k in u["kandidaten"]) or "–"
        regels.append(f"| {u['casus_id']} | {u['verwacht'].split(':', 2)[-1]} | {uitkomst} | {kand} |")
    return "\n".join(regels)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--naar", type=Path, help="map voor uitslagen.json en rapport.md")
    a = p.parse_args(argv)
    from agent import anker
    from agent.adapters.graphdb_graph import make_graph
    from agent.config import Settings
    from eval.run_eval import _laad_env

    _laad_env()
    settings = Settings.from_env()
    graph = make_graph(settings)
    try:
        uitslagen = [beoordeel(c, anker.als_state(anker.herken(c["vraag"], graph)))
                     for c in laad_set()["casussen"]]
    finally:
        graph.close()
    md = rapport(uitslagen)
    if a.naar:
        a.naar.mkdir(parents=True, exist_ok=True)
        (a.naar / "uitslagen.json").write_text(json.dumps(uitslagen, ensure_ascii=False, indent=1) + "\n",
                                               encoding="utf-8")
        (a.naar / "rapport.md").write_text(md + "\n", encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
