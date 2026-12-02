"""Na het verwijderen van een eigen document de gesprekken van graph-qa opschonen (ADR-019 D8.2, plan fase 4, stap 4a).

De api schoont zijn eigen berichten op en zet per gesprek een opdracht klaar (`GET /v1/opschoning/documenten`); de api kent
graph-qa niet, dus graph-qa haalt de opdrachten op, voert ze uit en meldt ze af. Per gesprek (= thread):

- **de checkpoints**: elke versie van de thread, niet alleen de laatste. LangGraph bewaart elke checkpoint, en
  `adelete_thread` zou ook het gesprek wissen. Elke blob van de thread wordt met de serializer van de saver gelezen,
  ontdaan van het document (`bronmodel.document_opschonen.schoon`: de berichten, het bronregister, de trace) en
  teruggeschreven. De vorm en het aantal berichten blijven gelijk, dus het gesprek loopt door. Postgres en SQLite; het
  geheugen van een proces (`MemorySaver`) verdwijnt vanzelf en wordt overgeslagen.
- **de events van de runs** (`RunStore.schoon_document`).

De logregels dragen geen inhoud, alleen aantallen.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from bronmodel.document_opschonen import raakt, schoon

logger = logging.getLogger("graph_qa.documenten")

#: Hoe vaak graph-qa de opdrachten ophaalt. Verwijderen is zeldzaam; een minuut is ruim op tijd.
INTERVAL_S = 60.0
#: Zoveel opdrachten per ronde.
PER_RONDE = 50


async def schoon_checkpoints(saver: Any, gesprek_id: str, document_id: str) -> int:
    """Schoon elke checkpoint-blob van één thread op. Geeft het aantal herschreven rijen."""
    soort = type(saver).__name__
    if soort == "AsyncPostgresSaver":
        return await _postgres(saver, gesprek_id, document_id)
    if soort == "AsyncSqliteSaver":
        return await _sqlite(saver, gesprek_id, document_id)
    return 0  # MemorySaver: het geheugen van één proces, weg bij een herstart


def _schoon_typed(serde: Any, soort: str | None, blob: bytes | None, document_id: str) -> tuple[str, bytes] | None:
    """Een geserialiseerde waarde opgeschoond terug, of None als ze het document niet raakt."""
    if blob is None or soort in (None, "empty"):
        return None
    waarde = serde.loads_typed((soort, bytes(blob)))
    if not raakt(waarde, document_id):
        return None
    return serde.dumps_typed(schoon(waarde, document_id))


async def _postgres(saver: Any, gesprek_id: str, document_id: str) -> int:
    from psycopg.types.json import Jsonb

    herschreven = 0
    # De verbinding van de saver levert rijen als dict (`dict_row`): lees de kolommen op naam.
    async with saver.conn.cursor() as cur:
        await cur.execute("SELECT checkpoint_ns, channel, version, type, blob FROM checkpoint_blobs WHERE thread_id = %s",
                          (gesprek_id,))
        for r in await cur.fetchall():
            if (nieuw := _schoon_typed(saver.serde, r["type"], r["blob"], document_id)) is not None:
                await cur.execute("UPDATE checkpoint_blobs SET type = %s, blob = %s WHERE thread_id = %s AND "
                                  "checkpoint_ns = %s AND channel = %s AND version = %s",
                                  (nieuw[0], nieuw[1], gesprek_id, r["checkpoint_ns"], r["channel"], r["version"]))
                herschreven += 1
        await cur.execute("SELECT checkpoint_ns, checkpoint_id, task_id, idx, type, blob FROM checkpoint_writes "
                          "WHERE thread_id = %s", (gesprek_id,))
        for r in await cur.fetchall():
            if (nieuw := _schoon_typed(saver.serde, r["type"], r["blob"], document_id)) is not None:
                await cur.execute("UPDATE checkpoint_writes SET type = %s, blob = %s WHERE thread_id = %s AND "
                                  "checkpoint_ns = %s AND checkpoint_id = %s AND task_id = %s AND idx = %s",
                                  (nieuw[0], nieuw[1], gesprek_id, r["checkpoint_ns"], r["checkpoint_id"],
                                   r["task_id"], r["idx"]))
                herschreven += 1
        await cur.execute("SELECT checkpoint_ns, checkpoint_id, checkpoint, metadata FROM checkpoints "
                          "WHERE thread_id = %s", (gesprek_id,))
        for r in await cur.fetchall():
            if raakt(r["checkpoint"], document_id) or raakt(r["metadata"], document_id):
                await cur.execute("UPDATE checkpoints SET checkpoint = %s, metadata = %s WHERE thread_id = %s AND "
                                  "checkpoint_ns = %s AND checkpoint_id = %s",
                                  (Jsonb(schoon(r["checkpoint"], document_id)), Jsonb(schoon(r["metadata"], document_id)),
                                   gesprek_id, r["checkpoint_ns"], r["checkpoint_id"]))
                herschreven += 1
    return herschreven


async def _sqlite(saver: Any, gesprek_id: str, document_id: str) -> int:
    herschreven = 0
    await saver.setup()
    conn = saver.conn
    async with conn.execute("SELECT checkpoint_ns, checkpoint_id, type, checkpoint, metadata FROM checkpoints "
                            "WHERE thread_id = ?", (gesprek_id,)) as cur:
        rijen = await cur.fetchall()
    for ns, cid, soort, checkpoint, metadata in rijen:
        nieuw = _schoon_typed(saver.serde, soort, checkpoint, document_id)
        meta = json.loads(metadata) if metadata else {}
        meta_nieuw = schoon(meta, document_id) if raakt(meta, document_id) else None
        if nieuw is None and meta_nieuw is None:
            continue
        await conn.execute("UPDATE checkpoints SET type = ?, checkpoint = ?, metadata = ? WHERE thread_id = ? AND "
                           "checkpoint_ns = ? AND checkpoint_id = ?",
                           (nieuw[0] if nieuw else soort, nieuw[1] if nieuw else checkpoint,
                            json.dumps(meta_nieuw, ensure_ascii=False).encode() if meta_nieuw is not None else metadata,
                            gesprek_id, ns, cid))
        herschreven += 1
    async with conn.execute("SELECT checkpoint_ns, checkpoint_id, task_id, idx, type, value FROM writes "
                            "WHERE thread_id = ?", (gesprek_id,)) as cur:
        rijen = await cur.fetchall()
    for ns, cid, taak, idx, soort, waarde in rijen:
        if (nieuw := _schoon_typed(saver.serde, soort, waarde, document_id)) is not None:
            await conn.execute("UPDATE writes SET type = ?, value = ? WHERE thread_id = ? AND checkpoint_ns = ? AND "
                               "checkpoint_id = ? AND task_id = ? AND idx = ?",
                               (nieuw[0], nieuw[1], gesprek_id, ns, cid, taak, idx))
            herschreven += 1
    await conn.commit()
    return herschreven


async def voer_uit(settings: Any, runs: Any, opdracht: dict[str, Any], checkpointer_ctx: Any) -> dict[str, int]:
    """Eén opdracht: de checkpoints en de events van één gesprek. Geeft de telling voor de api."""
    gesprek_id, document_id = str(opdracht["gesprek_id"]), str(opdracht["document_id"])
    async with checkpointer_ctx(settings) as saver:
        checkpoints = await schoon_checkpoints(saver, gesprek_id, document_id)
    schoon_events = getattr(runs, "schoon_document", None)
    events = await schoon_events(gesprek_id, document_id) if schoon_events is not None else 0
    return {"checkpoints": checkpoints, "events": events}


async def ronde(settings: Any, runs: Any, api: Any, checkpointer_ctx: Any) -> int:
    """Haal de open opdrachten op en voer ze uit. Een opdracht die faalt, blijft open voor de volgende ronde."""
    opdrachten = (await api.opschoon_opdrachten(PER_RONDE)).get("opdrachten") or []
    gedaan = 0
    for opdracht in opdrachten:
        try:
            telling = await voer_uit(settings, runs, opdracht, checkpointer_ctx)
            await api.opschoning_klaar(int(opdracht["id"]), telling)
            gedaan += 1
            logger.info("document opgeschoond", extra={"categorie": "functioneel", "opdracht": opdracht["id"], **telling})
        except Exception:  # noqa: BLE001 – de volgende ronde probeert het opnieuw; de opdracht blijft open bij de api
            logger.warning("document opschonen mislukt", extra={"categorie": "technisch", "opdracht": opdracht.get("id")},
                           exc_info=True)
    return gedaan


async def lus(settings: Any, runs: Any, checkpointer_ctx: Any, interval_s: float = INTERVAL_S) -> None:
    """De achtergrondtaak van de lifespan: elke `interval_s` een ronde, alleen met de proefvlag en een api."""
    from .wetsanalyse_api import WetsanalyseApi

    while True:
        await asyncio.sleep(interval_s)
        if not (getattr(settings, "documenten", False) and settings.wetsanalyse_api_url and settings.wetsanalyse_api_token):
            continue
        api = WetsanalyseApi(settings, "")
        try:
            await ronde(settings, runs, api, checkpointer_ctx)
        except Exception:  # noqa: BLE001 – een storing van de api: de volgende ronde
            logger.warning("opschoonopdrachten niet opgehaald", extra={"categorie": "technisch"}, exc_info=True)
        finally:
            await api.aclose()
