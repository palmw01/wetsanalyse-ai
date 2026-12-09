"""De keuzekaart voor open punten (plan methode-gaten fase 4a, `agent/keuzekaart.py`), zonder model.

Leest het werkgebied van het gesprek bij de api (de open punten en regels in het kort), bouwt de kaart en de vaste zin,
en gaat dan meteen naar `finalize`, net als de lijstroute: er is geen modeltekst om te toetsen. De kaart gaat verder:

- als **`keuzekaart`-event**: de werkplek toont per punt de rij van de regelkaart (live uit de api) en bewaart de kaart
  bij het bericht, zodat je ook na herladen kiest;
- als **`tool_use`/`tool_result`-paar** in de historie: een vervolgvraag kent de punten.

Lukt het lezen niet (de api is weg), dan zegt een vaste zin dat; er komt geen model aan te pas.
"""
from __future__ import annotations

import logging
from typing import Any
from uuid import uuid4

from langgraph.config import get_stream_writer

from .. import keuzekaart as km
from ..resultaat import fout
from ..state import State
from ..tool_execution import execute_tool

logger = logging.getLogger(__name__)

TOOL = "open_punten_voorleggen"


def bouw_keuzekaart_node(b, state: State) -> dict[str, Any]:
    from ..agents.uitvoering import draai
    from .context import met_api

    writer = get_stream_writer()
    wid = state.get("werkgebied_id", "") or ""
    vraag = state.get("zelfstandige_vraag") or state.get("question", "") or ""
    gebouwd: dict[str, Any] = {}

    def bouw() -> str:
        async def lees(_stuur) -> dict[str, Any]:
            async with met_api(b, state.get("user_id", "")) as api:
                return await api.haal_werkgebied(wid)

        onderwerp = state.get("onderwerp") or {}
        regel_id = str(onderwerp.get("id") or "") if onderwerp.get("soort") == "regel" else ""
        kaart = km.bouw(draai(lees, loop=b.loop, schrijf=lambda _e: None), vraag, regel_id=regel_id)
        gebouwd["kaart"] = kaart
        return km.voor_model(kaart)

    call_id = uuid4().hex
    try:
        raw = execute_tool(b, state, writer, {"id": call_id, "name": TOOL, "input": {}}, operation=bouw)
    except Exception:  # noqa: BLE001 – een storing wordt een vaste zin, geen kapotte beurt
        logger.warning("keuzekaart niet opgebouwd", extra={"werkgebied_id": wid}, exc_info=True)
        gebouwd.clear()
        raw = ""
    if "kaart" not in gebouwd:
        tekst = "De open punten kon ik nu niet ophalen. Probeer het straks opnieuw, of kies op het artefact *Open punten*."
        return {"answer": tekst, "messages": [*_paar(call_id, fout("open_punten_niet_gelezen", tekst)),
                                              {"role": "assistant", "content": tekst}]}
    kaart = gebouwd["kaart"]
    if kaart["punten"]:
        writer({"type": "keuzekaart", "keuzekaart": kaart})
    tekst = km.samenvatting(kaart)
    return {"keuzekaart": kaart if kaart["punten"] else {}, "answer": tekst,
            "messages": [*_paar(call_id, raw), {"role": "assistant", "content": tekst}]}


def _paar(call_id: str, raw: str) -> list[dict[str, Any]]:
    return [
        {"role": "assistant", "content": [{"type": "tool_use", "id": call_id, "name": TOOL, "input": {}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call_id, "content": raw}]},
    ]
