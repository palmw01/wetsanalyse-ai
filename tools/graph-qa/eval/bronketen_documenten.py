"""De ketens met een fictief stuk, zonder model (plan kennis-retrieval X1b/X1c): wet → kennisbank en wet → eigen document.

De nulmeting van X0b mat deze schakels niet: de documenttools vragen de api, en die stond uit. Dit script speelt af wat
de api voor die aanroepen antwoordt (`api/scripts/meet_noemt_ketens.py`: de fictieve stukken door de echte verwerking en
herkenning, `api-antwoorden.json`) door de echte documenttools (`document_tools.dispatch_document`), in twee standen:

- `voor`: zoals vóór X1b. De api-antwoorden zonder `noemt`, en geen omgekeerde vraag (die tool bestond niet);
- `na`: met X1b en X1c.

De andere aanroepen van de set (de graaf en de connectors) komen uit de opname van de nulmeting: X1b verandert ze niet.
Zo ontstaat per stand een gewone opname van de ketenset, die `eval.bronketen` scoort en herscoort. Daarnaast meet het per
casus de omgekeerde weg (vanaf het anker de passage vinden, zonder zoekwoorden), die de set zelf niet als aanroep draagt.

    cd tools/graph-qa && uv run python -m eval.bronketen_documenten <api-antwoorden.json> --naar x1b
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from eval import bronketen

NULMETING = bronketen.METINGEN / "bronketen-2026-12-04-zonder-model" / "opname.json"
STANDEN = ("voor", "na")
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


class AfspeelPoort:
    """De `DocumentPort` uit de vastgelegde api-antwoorden. Een vraag die niet is vastgelegd, is een fout: nooit een
    leeg resultaat dat als "niets gevonden" telt."""

    al_gelezen = 0
    al_bekeken = 0
    user_id = "meting"

    def __init__(self, api: dict[str, Any], stand: str):
        self.api, self.stand = api, stand
        if stand == "voor":
            self.noemt = None  # type: ignore[assignment] – de omgekeerde vraag bestond niet

    def bijlagen(self) -> dict[str, Any]:
        return {"status": "ok", "documenten": self.api["bijlagen"]}

    def kennisbank(self) -> dict[str, Any]:
        return {"status": "ok", "documenten": self.api["kennisbank"]}

    def _antwoord(self, soort: str, sleutel: str, waarde: str, kennisbank: bool) -> dict[str, Any]:
        for a in self.api["antwoorden"]:
            if a["soort"] == soort and a["args"].get(sleutel) == waarde \
                    and (a["args"].get("scope") == "kennisbank") == kennisbank:
                antwoord = a["antwoord"]
                if self.stand == "voor":
                    antwoord = {**antwoord, "treffers": [{k: v for k, v in t.items() if k != "noemt"}
                                                         for t in antwoord["treffers"]]}
                return {"status": "ok", **antwoord}
        return {"status": "unavailable", "reden": "niet_vastgelegd"}

    def zoek(self, vraag: str, documenten: list[str], limiet: int, *, kennisbank: bool = False) -> dict[str, Any]:
        return self._antwoord("woorden", "vraag", vraag, kennisbank)

    def noemt(self, bepaling: str, documenten: list[str], limiet: int, *,  # type: ignore[no-redef]
              kennisbank: bool = False) -> dict[str, Any]:
        return self._antwoord("bepaling", "bepaling", bepaling, kennisbank)

    def paginas(self, document_id: str, van: int, tot: int) -> dict[str, Any]:
        return {"status": "unavailable", "reden": "niet_vastgelegd"}

    def beeld(self, document_id: str, pagina: int) -> dict[str, Any]:
        return {"status": "unavailable", "reden": "niet_vastgelegd"}


def met_fictieve_ids(tekst: str, ids: dict[str, str]) -> str:
    """De uuid's van de meting als de fictieve id's van de set, zodat `staat_in` ze herkent."""
    return _UUID.sub(lambda m: ids.get(m.group(0), m.group(0)), tekst)


def aanroeper(api: dict[str, Any], stand: str) -> bronketen.Aanroeper:
    from agent.tools import document_tools as dt

    poort = AfspeelPoort(api, stand)

    def roep(tool: str, args: dict[str, Any]) -> str:
        if tool not in dt.DOCUMENT_TOOL_NAMEN:
            raise ValueError(f"{tool} hoort niet bij deze meting")
        return met_fictieve_ids(dt.dispatch_document(tool, args, poort), api["ids"])

    return roep


def documentaanroepen(ketenset: dict[str, Any]) -> dict[str, Any]:
    """De set met alleen de schakels die de api vragen (de rest komt uit de nulmeting)."""
    return {**ketenset, "casussen": [{**c, "schakels": [s for s in c["schakels"] if s.get("vereist") == "api"]}
                                     for c in ketenset["casussen"]]}


def opname(ketenset: dict[str, Any], api: dict[str, Any], stand: str, nulmeting: dict[str, Any]) -> dict[str, Any]:
    """De opname van de hele set: de documentaanroepen afgespeeld, de rest uit de nulmeting."""
    eigen = bronketen.voer_uit(documentaanroepen(ketenset), aanroeper(api, stand), pogingen=1)
    nieuw = {a["sleutel"]: a for a in eigen["aanroepen"]}
    aanroepen = [nieuw.pop(a["sleutel"], a) for a in nulmeting["aanroepen"]] + list(nieuw.values())
    return {**eigen, "aanroepen": aanroepen}


def omgekeerd(ketenset: dict[str, Any], api: dict[str, Any], stand: str) -> list[dict[str, Any]]:
    """Per casus met een fictief stuk: vindt `zoek_in_document` vanaf het anker (een bepaling, zonder woorden) de passage
    in het fictieve stuk, en noemt die passage het anker?"""
    roep = aanroeper(api, stand)
    uit = []
    for c in ketenset["casussen"]:
        if not c.get("fictief"):
            continue
        anker, fictief = c["anker"]["bron"], c["fictief"]["id"]
        args = {"bepaling": anker, **({"scope": "kennisbank"} if c["fictief"]["scope"] == "kennisbank" else {})}
        tekst = roep("zoek_in_document", args)
        code = bronketen.foutcode(tekst)
        uit.append({"casus_id": c["casus_id"], "anker": anker, "fictief": fictief,
                    "uitkomst": ("geen_tool" if code == "documenten_api_niet_ingesteld" else "fout" if code else
                                 "bereikt" if bronketen.staat_in(fictief, tekst) and bronketen.staat_in(anker, tekst)
                                 else "gemist"),
                    "signaal_vervallen": "noemt_vervallen" in tekst})
    return uit


def rapport_omgekeerd(per_stand: dict[str, list[dict[str, Any]]]) -> str:
    regels = ["## De omgekeerde weg: vanaf het anker de passage", "",
              "| casus | anker | " + " | ".join(STANDEN) + " | signaal vervallen (na) |", "|---|---|---|---|---|"]
    for i, r in enumerate(per_stand["na"]):
        regels.append(f"| {r['casus_id']} | {r['anker']} | " + " | ".join(per_stand[s][i]["uitkomst"] for s in STANDEN)
                      + f" | {'ja' if r['signaal_vervallen'] else 'nee'} |")
    return "\n".join(regels)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("api", type=Path, help="api-antwoorden.json van api/scripts/meet_noemt_ketens.py")
    p.add_argument("--naar", metavar="NAAM", help="schrijf de metingen als bronketen-<datum>-<NAAM>-voor en -na")
    p.add_argument("--datum")
    a = p.parse_args(argv)
    ketenset = bronketen.laad_set()
    api = json.loads(a.api.read_text(encoding="utf-8"))
    if api["set"] != ketenset["versie"]:
        raise SystemExit(f"de api-antwoorden horen bij {api['set']}, de set is {ketenset['versie']}")
    nulmeting = json.loads(NULMETING.read_text(encoding="utf-8"))
    per_stand = {}
    for stand in STANDEN:
        o = opname(ketenset, api, stand, nulmeting)
        uitslagen = bronketen.scoor(ketenset, o)
        per_stand[stand] = omgekeerd(ketenset, api, stand)
        if a.naar:
            bronketen._schrijf(bronketen.METINGEN / f"bronketen-{a.datum or date.today().isoformat()}-{a.naar}-{stand}",
                               o, uitslagen, ketenset)
        print(f"# {stand}\n\n{bronketen.rapport(uitslagen, ketenset)}\n")
    print(rapport_omgekeerd(per_stand))


if __name__ == "__main__":
    main()
