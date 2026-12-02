"""Na het verwijderen van een eigen document de gesprekken opschonen (ADR-019 D8.2, plan fase 4, stap 4a).

Een beurt leest een document; daarna schoont graph-qa de checkpoints van dat gesprek op (elke versie), en de events van
de runs. De tekst van het document staat daarna nergens meer, en het gesprek loopt door.
"""
from __future__ import annotations

import asyncio
import os
import sqlite3
import uuid
from typing import Any

import pytest
from bronmodel.document_opschonen import VERWIJDERD

from agent import document_opschoning
from agent.agent import _checkpointer_ctx, answer_stream
from agent.runstore import Run
from agent.runstore.geheugen import GeheugenStore
from tests.documenten.test_documenten import CITAAT, DOC, P2, FakeDocumenten, _antwoord_llm, _run
from tests.fakes import FakeGraph, FakeLLM, make_settings, response, text_block

#: Een stuk van de documenttekst dat in een toolresultaat staat, en niet in het antwoord.
UIT_HET_DOCUMENT = P2[:30]


def _beurt(settings, llm, vraag: str = "Wat zegt mijn beleidsnotitie over uitstel?", gesprek: str = "g-opschonen"):
    return _run(answer_stream(vraag, gesprek, llm=llm, graph=FakeGraph(result=""), settings=settings, user_id="u1",
                              documenten=FakeDocumenten()))


def _bytes(pad) -> bytes:
    with sqlite3.connect(pad) as conn:
        rijen = conn.execute("SELECT checkpoint, metadata FROM checkpoints").fetchall()
        rijen += conn.execute("SELECT value, NULL FROM writes").fetchall()
    return b"".join(bytes(x) for rij in rijen for x in rij if x is not None)


def test_de_checkpoints_van_een_gesprek_worden_opgeschoond_en_het_gesprek_loopt_door(tmp_path) -> None:
    pad = tmp_path / "cp.db"
    settings = make_settings(documenten=True, checkpoint_db_path=str(pad))
    _beurt(settings, _antwoord_llm())
    voor = _bytes(pad)
    assert UIT_HET_DOCUMENT.encode() in voor and CITAAT.encode() in voor and f"[document {DOC}".encode() in voor

    async def schoon() -> int:
        async with _checkpointer_ctx(settings) as saver:
            return await document_opschoning.schoon_checkpoints(saver, "g-opschonen", DOC)

    assert asyncio.run(schoon()) > 0
    na = _bytes(pad)
    assert UIT_HET_DOCUMENT.encode() not in na and CITAAT.encode() not in na
    assert f"[document {DOC}".encode() not in na and VERWIJDERD.encode() in na
    assert asyncio.run(schoon()) == 0  # nog eens: niets meer te doen
    # Een ander gesprek blijft ongemoeid.
    _beurt(settings, _antwoord_llm(), gesprek="g-ander")
    assert UIT_HET_DOCUMENT.encode() in _bytes(pad)

    # Het gesprek loopt door: de volgende beurt krijgt de opgeschoonde historie.
    llm = FakeLLM([response([text_block("Het document is verwijderd; ik kan het niet meer lezen.")], "end_turn")])
    _beurt(settings, llm, vraag="En wat stond er op pagina 2?")
    historie = str(llm.calls[0]["messages"])
    assert UIT_HET_DOCUMENT not in historie and CITAAT not in historie and VERWIJDERD in historie


def test_de_events_van_de_runs_in_het_geheugen() -> None:
    store = GeheugenStore()
    run = Run(run_id="r1", conversation_id="g1", user_id="u1")
    run.events = [{"type": "token", "content": f"Volgens doc:{DOC}:p2 is het zes weken."},
                  {"type": "sources", "sources": [{"uri": "urn:bwb:BWBR0004770:artikel:9"}]}]
    run.resultaat = {"source_trace": [("lees_document", f"[document {DOC} · p. 2] {P2}")]}
    ander = Run(run_id="r2", conversation_id="g2", user_id="u1")
    ander.events = [{"type": "token", "content": f"doc:{DOC}:p1"}]
    store._runs = {"r1": run, "r2": ander}
    assert asyncio.run(store.schoon_document("g1", DOC)) == 1
    assert "zes weken" not in str(run.events) and run.events[1]["sources"][0]["uri"].startswith("urn:bwb")
    assert run.resultaat["source_trace"][0] == ("lees_document", VERWIJDERD)
    assert ander.events == [{"type": "token", "content": f"doc:{DOC}:p1"}]


class _Api:
    def __init__(self, opdrachten: list[dict[str, Any]]) -> None:
        self.opdrachten, self.klaar = opdrachten, []

    async def opschoon_opdrachten(self, limiet: int) -> dict[str, Any]:
        return {"opdrachten": self.opdrachten[:limiet]}

    async def opschoning_klaar(self, opdracht_id: int, telling: dict[str, int]) -> dict[str, Any]:
        self.klaar.append((opdracht_id, telling))
        return {}


def test_een_ronde_meldt_af_wat_lukte_en_laat_open_wat_faalde(tmp_path) -> None:
    settings = make_settings(documenten=True, checkpoint_db_path=str(tmp_path / "cp.db"))
    store = GeheugenStore()
    api = _Api([{"id": 1, "document_id": DOC, "gesprek_id": "g1"}, {"id": 2, "document_id": DOC, "gesprek_id": "g2"}])

    def ctx(s):
        if ctx.keer == 1:
            raise RuntimeError("opslag even weg")
        ctx.keer += 1
        return _checkpointer_ctx(s)
    ctx.keer = 0

    assert asyncio.run(document_opschoning.ronde(settings, store, api, ctx)) == 1
    assert api.klaar == [(1, {"checkpoints": 0, "events": 0})]


DSN = os.environ.get("RUNSTORE_TEST_DSN", "")


@pytest.mark.integration
@pytest.mark.skipif(not DSN, reason="RUNSTORE_TEST_DSN niet gezet")
def test_postgres_checkpoints_en_events() -> None:
    from agent.runstore.postgres import PostgresStore

    gesprek = f"g-{uuid.uuid4().hex[:8]}"
    settings = make_settings(documenten=True, checkpoint_db_url=DSN)
    _beurt(settings, _antwoord_llm(), gesprek=gesprek)

    async def schoon() -> tuple[int, str]:
        async with _checkpointer_ctx(settings) as saver:
            aantal = await document_opschoning.schoon_checkpoints(saver, gesprek, DOC)
            async with saver.conn.cursor() as cur:
                await cur.execute("SELECT type, blob FROM checkpoint_blobs WHERE thread_id = %s", (gesprek,))
                blobs = [saver.serde.loads_typed((r["type"], bytes(r["blob"]))) for r in await cur.fetchall()
                         if r["blob"] is not None]
                await cur.execute("SELECT type, blob FROM checkpoint_writes WHERE thread_id = %s", (gesprek,))
                blobs += [saver.serde.loads_typed((r["type"], bytes(r["blob"]))) for r in await cur.fetchall()]
                await cur.execute("SELECT checkpoint::text AS c FROM checkpoints WHERE thread_id = %s", (gesprek,))
                blobs += [r["c"] for r in await cur.fetchall()]
        return aantal, str(blobs)

    aantal, rest = asyncio.run(schoon())
    assert aantal > 0 and UIT_HET_DOCUMENT not in rest and CITAAT not in rest and f"[document {DOC}" not in rest

    async def events() -> tuple[int, str]:
        store = PostgresStore(DSN)
        await store.setup()
        try:
            run_id = uuid.uuid4().hex
            async with store.pool.connection() as conn:
                await conn.execute("INSERT INTO agent_runs (run_id, conversation_id, user_id, status) "
                                   "VALUES (%s, %s, 'u1', 'klaar')", (run_id, gesprek))
                from psycopg.types.json import Jsonb
                await conn.execute("INSERT INTO agent_run_events (run_id, seq, type, payload) VALUES (%s, 1, 'token', %s)",
                                   (run_id, Jsonb({"type": "token", "content": f"Volgens doc:{DOC}:p2 zes weken."})))
            aantal = await store.schoon_document(gesprek, DOC)
            async with store.pool.connection() as conn:
                cur = await conn.execute("SELECT payload::text AS p FROM agent_run_events WHERE run_id = %s", (run_id,))
                tekst = str([r["p"] for r in await cur.fetchall()])
            return aantal, tekst
        finally:
            await store.sluit()

    aantal, tekst = asyncio.run(events())
    assert aantal == 1 and "zes weken" not in tekst
