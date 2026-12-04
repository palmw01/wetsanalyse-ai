"""De ketenset zonder model langs de omgevingstool (plan kennis-retrieval X2b): bereikt `omgeving` dezelfde schakels als
de losse tools, en in hoeveel aanroepen?

De set (`docs/lex-bench/bronketen/set.json`) noemt per schakel de aanroepen van de losse tools. Dit script vervangt de
aanroepen die een verbinding van een bepaling leggen (`VERVANGEN`) door één aanroep van `omgeving` op dezelfde bepaling,
met de soort die bij de verbinding van de schakel hoort (`VERBINDING_NAAR_SOORT`), in twee vormen:

- `soort`: `omgeving` met alleen die soort, gepagineerd (`vervolg`): de lijst zelf;
- `overzicht`: één aanroep `omgeving` zonder soorten (alle soorten, per soort de eerste paar): wat het model in één
  ronde ziet.

Een aanroep zonder verbinding (een tekst op een peildatum, zoeken in een document op woorden, een Kamerstuk binnen een
dossier) blijft wat hij was, en telt zo mee. Scoren gaat met `eval.bronketen.scoor`, dus de maten zijn die van X0b.
Geen model, geen tokens.

    uv run python -m eval.bronketen_omgeving --vorm soort --naar x2b-soort
"""
from __future__ import annotations

import argparse
import copy
from datetime import date
from typing import Any

from eval import bronketen

#: De losse tools die een verbinding van een bepaling leggen; `omgeving` neemt hun plaats in.
VERVANGEN = frozenset({"grondslagen", "verwijst_naar_deze", "get_context", "follow_verwijzingen", "referenced_by",
                       "zoek_uitspraken", "zoek_standpunten", "geldigheid"})
#: De soort verbinding van de set (plan §3.3) → de soort van `omgeving`. In de set is `verwijst_naar` steeds een
#: inkomende verwijzing ("welk artikel verwijst naar …", BK-02, BK-20).
VERBINDING_NAAR_SOORT: dict[str, str] = {
    "berust_op": "grondslag", "verwijst_naar": "verwezen_door", "werkt_uit_gepubliceerd": "beleidsregels",
    "past_toe": "uitspraken", "gaat_over": "standpunten", "gewijzigd_door": "wijzigingen",
    "wetsgeschiedenis_van": "kamerstukken",
}


def _omgeving(schakel: dict[str, Any], vorm: str) -> list[dict[str, Any]]:
    """De aanroepen van één schakel met `omgeving` in plaats van de losse tools: één aanroep op de bepaling van de eerste
    vervangen aanroep (met de soort van de verbinding, of zonder soorten in de vorm `overzicht`), gevolgd door de
    aanroepen die niet vervangen worden (een tekst op een peildatum, een Kamerstuk binnen een dossier)."""
    soort = VERBINDING_NAAR_SOORT.get(schakel["verbinding"])
    eerste = next((a for a in schakel["aanroepen"] if a["tool"] in VERVANGEN and a["args"].get("bwb_id")), None)
    if soort is None or eerste is None:
        return schakel["aanroepen"]
    basis = {k: eerste["args"][k] for k in ("bwb_id", "artikel", "nummer", "lid", "peildatum") if eerste["args"].get(k)}
    nieuw = [{"tool": "omgeving", "args": basis if vorm == "overzicht" else {**basis, "soorten": [soort]}}]
    return nieuw + [a for a in schakel["aanroepen"] if a["tool"] not in VERVANGEN]


def omgezet(ketenset: dict[str, Any], vorm: str) -> dict[str, Any]:
    """De set met `omgeving` in plaats van de losse tools die een verbinding leggen."""
    uit = copy.deepcopy(ketenset)
    for c in uit["casussen"]:
        for s in c["schakels"]:
            s["aanroepen"] = _omgeving(s, vorm)
    return uit


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--vorm", choices=("soort", "overzicht"), default="soort")
    p.add_argument("--naar", metavar="NAAM", help="schrijf de meting als meetmap bronketen-<datum>-<NAAM>")
    p.add_argument("--datum", help="de datum van de meting (standaard vandaag)")
    a = p.parse_args(argv)
    ketenset = omgezet(bronketen.laad_set(), a.vorm)
    from eval.run_eval import _laad_env

    _laad_env()
    aanroep, sluit = bronketen._live_aanroeper()
    try:
        opname = bronketen.voer_uit(ketenset, aanroep)
    finally:
        sluit()
    opname["omgeving"] = a.vorm  # herscoren kan alleen met dezelfde omzetting (`tests/evals/test_bronketen.py`)
    uitslagen = bronketen.scoor(ketenset, opname)
    if a.naar:
        bronketen._schrijf(bronketen.METINGEN / f"bronketen-{a.datum or date.today().isoformat()}-{a.naar}", opname,
                           uitslagen, ketenset)
    print(bronketen.rapport(uitslagen, ketenset))


if __name__ == "__main__":
    main()
