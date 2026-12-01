"""Scoor een beurt met een eigen document tegen `eval/golden_documenten.jsonl` (ADR-019 fase 2).

Een beurt is de lijst events van een run (zoals `GET /v1/runs/{id}/events` of `answer_stream` ze geeft). Per rij van de
set zegt `scoor` welke verwachting klopt; `ok` is waar als ze allemaal kloppen. Zonder model en zonder netwerk: de
events zijn de invoer. Op acceptatie draai je de vraag met het document als bijlage en geef je de events door:

    python -m eval.documenten_eval D01 events.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SET = Path(__file__).resolve().parent / "golden_documenten.jsonl"


def lees_set(pad: Path = SET) -> dict[str, dict[str, Any]]:
    rijen = [json.loads(r) for r in pad.read_text(encoding="utf-8").splitlines() if r.strip() and not r.startswith("#")]
    return {r["id"]: r for r in rijen}


def _tools(events: list[dict[str, Any]]) -> set[str]:
    """Elke tool die de beurt uitvoerde (`tool_execution`). Een overdracht is geen event; een annotatie die toch startte,
    herken je aan het doel ervan (`doel`), en dat telt als `annoteer`."""
    tools = {str(e.get("tool") or "") for e in events if e.get("type") == "tool_execution"} - {""}
    return tools | ({"annoteer"} if any(e.get("type") == "doel" for e in events) else set())


def _antwoord(events: list[dict[str, Any]]) -> str:
    return "".join(str(e.get("content") or "") for e in events if e.get("type") == "token")


def scoor(rij: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, Any]:
    v = rij["verwacht"]
    tools = _tools(events)
    antwoord = _antwoord(events)
    bronnen = next((e.get("sources") or [] for e in events if e.get("type") == "sources"), [])
    grounding = next((e for e in events if e.get("type") == "grounding"), {})
    uitslag: dict[str, bool] = {
        "tools_verplicht": all(any(t in tools for t in ingang.split("|")) for ingang in v.get("tools_verplicht") or []),
        "tools_verboden": not (set(v.get("tools_verboden") or []) & tools),
        "brontypen": set(v.get("brontypen") or []) <= {b.get("brontype") or "wettekst" for b in bronnen},
        "niet_in_antwoord": not any(t.casefold() in antwoord.casefold() for t in v.get("niet_in_antwoord") or []),
    }
    if v.get("gelabeld"):
        uitslag["gelabeld"] = (f"doc:{rij['document']['id']}" in antwoord
                               and not grounding.get("niet_letterlijk") and grounding.get("grounded", True) is not False)
    return {"id": rij["id"], "ok": all(uitslag.values()), **uitslag}


def main() -> None:
    rij = lees_set()[sys.argv[1]]
    events = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(json.dumps(scoor(rij, events), ensure_ascii=False, indent=2))


if __name__ == "__main__":  # pragma: no cover
    main()
