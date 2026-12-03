"""De lijstroute: een lijstcommando van de werkplek (`/regelingen`, `/klassen`, …), zonder model.

De actie kiest de lijst (`agent.models.LIJST_ACTIES`); `agent/lijsten.py` bouwt haar in code. Net als de overzichtsroute
(`nodes/overzicht.py`) gaat de lijst op drie manieren verder:

- als **`lijst`-event**: de werkplek toont het kaartje en het paneel en bewaart de lijst bij het bericht;
- als **`tool_use`/`tool_result`-paar** in de historie: een vervolgvraag kent de lijst;
- in de **`source_trace`**: de bronnen komen uit de rijen (alleen wat de tekst noemt, `finalize_node`).

Daarna gaat de beurt meteen naar `finalize`, zonder `verify`: de tekst is een vaste zin uit de code, en een
correctieronde zou juist het model laten schrijven.

Lukt het bouwen niet (de graaf of de api is weg), dan zegt een vaste zin dat; er komt geen model aan te pas.
"""
from __future__ import annotations

import logging
from typing import Any
from uuid import uuid4

from bronmodel.lijsten import soort
from langgraph.config import get_stream_writer

from .. import lijsten
from ..resultaat import fout
from ..state import State
from ..tool_execution import execute_tool

logger = logging.getLogger(__name__)


def tool_van(naam: str) -> str:
    s = soort(naam)
    return s.toolnaam if s else f"lijst_{naam}"


def bouw_lijst_node(b, state: State) -> dict[str, Any]:
    writer = get_stream_writer()
    naam = state.get("lijst_route") or ""
    s = soort(naam)
    titel = s.titel if s else naam
    gebouwd: dict[str, Any] = {}

    def bouw() -> str:
        lijst = lijsten.bouw(b, dict(state), naam)
        gebouwd["lijst"] = lijst
        return lijsten.voor_model(lijst)

    call_id = uuid4().hex
    tool = {"id": call_id, "name": tool_van(naam), "input": {}}
    try:
        raw = execute_tool(b, state, writer, tool, operation=bouw)
    except Exception:  # noqa: BLE001 – een storing wordt een vaste zin, geen kapotte beurt
        logger.warning("lijst niet opgebouwd", extra={"lijst": naam}, exc_info=True)
        gebouwd.clear()
        raw = ""
    if "lijst" not in gebouwd:
        tekst = f"{titel}: de lijst kon ik nu niet ophalen. Probeer het straks opnieuw."
        raw = fout("lijst_niet_opgebouwd", tekst)
        return {"answer": tekst, "messages": [*_paar(call_id, naam, raw), {"role": "assistant", "content": tekst}]}

    lijst = gebouwd["lijst"]
    vorm = lijst.model_dump()
    writer({"type": "lijst", "lijst": vorm})
    tekst = lijsten.samenvatting(lijst)
    return {
        "lijst": vorm,
        "answer": tekst,
        "source_trace": [*state.get("source_trace", []), (tool_van(naam), raw)],
        "messages": [*_paar(call_id, naam, raw), {"role": "assistant", "content": tekst}],
    }


def _paar(call_id: str, naam: str, raw: str) -> list[dict[str, Any]]:
    return [
        {"role": "assistant", "content": [{"type": "tool_use", "id": call_id, "name": tool_van(naam), "input": {}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call_id, "content": raw}]},
    ]
