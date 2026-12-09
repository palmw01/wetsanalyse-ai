"""Echte PostgreSQL-races; nooit op publieke/default-tabellen schrijven.

CI levert ANNOTATIE_TEST_DSN; iedere test maakt een eigen willekeurig schema en
verwijdert uitsluitend dat schema. SQLite kan SELECT FOR UPDATE niet bewijzen.
"""
import asyncio
import os

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app import db
from app import annotatie_v2_store as store
from app.annotatie_v2_contracts import Beslissing
from gedeelde_bron import ONE, TWO, element, request, snapshot

from conftest import postgres_schema as eigen_schema

pytestmark = [pytest.mark.skipif(not os.getenv("ANNOTATIE_TEST_DSN"), reason="PostgreSQL-test DSN ontbreekt"), pytest.mark.risico("R07")]


@pytest.fixture(autouse=True)
async def postgres_schema():
    """Elke test een eigen schema (`conftest.postgres_schema`, testplan api V7)."""
    async for _ in eigen_schema("annotatie_test"):
        yield


async def test_compacte_elementen_laten_het_spoor_in_de_query_weg():
    snap = snapshot(ONE)
    await store.batch(request(snap, [element(snap)]), snap, "a")
    async with db.get_engine().connect() as conn:
        [compact] = await store.compacte_elementen(conn)
        [vol] = (await conn.execute(select(db.annotatie_v2_elementen.c.inhoud))).scalars().all()
    assert store.ZWAAR.isdisjoint(compact) and compact == store.compact_element(vol)


async def test_graaf_elementen_rekenen_het_spoor_in_de_query_klein():
    """`/graaf` leest de hele tabel bij elk verzoek: de query geeft dezelfde vorm als `graaf_element` in Python, ook
    zonder beslissing of twijfel in het spoor."""
    snap = snapshot(ONE)
    await store.batch(request(snap, [element(snap, trace={"beslissing": {"door": "model", "status": "AUTO"},
                                                          "twijfel": [{"reden": "R"}], "kandidaat": {"x": 1}}),
                                     element(snap, start=7, end=9, trace={})]), snap, "a")
    nodes = store.nodes_van(snap)
    async with db.get_engine().connect() as conn:
        vol = (await conn.execute(select(db.annotatie_v2_elementen.c.inhoud))).scalars().all()
    verwacht = {e["id"]: store._met_veroudering(store.graaf_element(e), nodes) for e in vol}
    assert {e["id"]: e for e in await store.graaf_elementen(nodes)} == verwacht


async def test_replicas_verwarmen_de_graaf_om_de_beurt():
    """Na een import halen drie replica's elk de hele graaf uit GraphDB; het advisory lock laat ze dat na elkaar doen."""
    from app import graaf
    binnen, hoogst = 0, 0

    async def replica():
        nonlocal binnen, hoogst
        async with graaf._verwarmslot():
            binnen += 1
            hoogst = max(hoogst, binnen)
            await asyncio.sleep(0.05)
            binnen -= 1
    await asyncio.gather(*(replica() for _ in range(3)))
    assert hoogst == 1


async def test_concurrent_retry_commits_once():
    snap = snapshot(ONE)
    req = request(snap, [element(snap)])
    a, b = await asyncio.gather(store.batch(req, snap, "a"), store.batch(req, snap, "a"))
    assert a == b
    async with db.get_engine().connect() as conn:
        assert len((await conn.execute(select(db.annotatie_v2_elementen))).all()) == 1
        assert len((await conn.execute(select(db.annotatie_v2_batches))).all()) == 1
        # element-gemaakt, batch en de revisieregel van de laag – één keer, ook bij twee gelijktijdige pogingen.
        assert len((await conn.execute(select(db.annotatie_v2_audit))).all()) == 3


async def test_detectiebijdragen_en_afwijzingen_overleven_postgres_roundtrip():
    # Dezelfde contractcontrole als SQLite, nu met de echte JSON-opslag van PostgreSQL.
    from test_annotatie_v2 import test_afgewezen_kandidaten_zijn_na_de_batch_terug_te_lezen as controle
    await controle()


async def test_concurrent_same_node_revision_conflict_without_lost_update():
    snap = snapshot(ONE)
    a = request(snap, [element(snap)], batch_id="a")
    b = request(snap, [element(snap, start=7, end=11)], batch_id="b")
    results = await asyncio.gather(store.batch(a, snap, "a"), store.batch(b, snap, "b"), return_exceptions=True)
    assert sum(isinstance(r, dict) for r in results) == 1
    errors = [r for r in results if isinstance(r, HTTPException)]
    assert len(errors) == 1 and errors[0].status_code == 412
    view = await store.weergave(snap)
    assert len(view["elementen"]) == 1
    assert view["lagen"][0]["revisie"] == 1


async def test_concurrent_move_and_review_cannot_split_owner_or_history():
    snap = snapshot()
    created = await store.batch(request(snap, [element(snap)]), snap, "a")
    element_id = created["elementen"][0]["id"]
    moved = element(snap, TWO, 0, 4)
    change = Beslissing(type="edit", snapshot_id=snap["snapshot_id"], verwachte_revisies={ONE: 1, TWO: 0},
                        wijziging={"tekst": moved["tekst"], "ankers": moved["ankers"]})
    approve = Beslissing(type="approve", snapshot_id=snap["snapshot_id"], verwachte_revisies={ONE: 1})
    results = await asyncio.gather(store.beslis(element_id, change, snap, "a"),
                                   store.beslis(element_id, approve, snap, "b"), return_exceptions=True)
    assert sum(isinstance(r, dict) for r in results) == 1
    errors = [r for r in results if isinstance(r, HTTPException)]
    assert len(errors) == 1 and errors[0].status_code == 412
    result = await store.detail(element_id)
    assert result["element"]["laag_id"] == result["laag"]["id"]
    assert result["element"]["eigenaar_iri"] == result["laag"]["bron_iri"]
    assert len(result["element"]["beslissingen"]) == 1


async def test_twee_relaties_op_dezelfde_drager_tegelijk_geven_een_412_en_geen_verloren_revisie():
    """Een relatie raakt de laag van haar drager onder het schrijfslot (ADR-011): twee gelijktijdige relaties met
    dezelfde verwachte revisie leveren één relatie en één 412, nooit twee relaties op één revisie."""
    import test_annotatie_relaties as t
    from app import annotatie_v2_relaties as rel

    s1 = t.snapshot(t.ONE)
    await store.batch(t.batch(s1, [t.element(s1, t.ONE, 0, 34, "zin", t.RB), t.element(s1, t.ONE, 3, 12, "ontvanger", t.RS),
                                   t.element(s1, t.ONE, 19, 29, "aanslag", t.RO)], "lex-1"), s1, "lex")
    results = await asyncio.gather(rel.leg(t.leg("ontvanger", "zin", "plichthebbende", {t.ONE: 1}), "a"),
                                   rel.leg(t.leg("zin", "aanslag", "voorwerp", {t.ONE: 1}), "b"), return_exceptions=True)
    assert sum(isinstance(r, dict) for r in results) == 1
    assert [r.status_code for r in results if isinstance(r, HTTPException)] == [412]
    view = await store.weergave(s1)
    assert len(view["relaties"]) == 1 and view["lagen"][0]["revisie"] == 2


async def test_een_relatievoorstel_en_dezelfde_relatie_van_de_jurist_tegelijk_geven_een_rij():
    """Het id volgt uit de inhoud, en batch en `leg` delen het schrijfslot (ADR-011, 4C): wie ook wint, er staat één
    relatie, nooit een IntegrityError of een dubbele rij."""
    import test_relatievoorstellen_batch as t
    from app import annotatie_v2_relaties as rel
    from app.annotatie_v2_contracts import RelatieInvoer

    await store.batch(t.batch("b1", []), t.SNAP, "lex")
    jurist = RelatieInvoer(van={"soort": "element", "id": "zin"}, naar={"soort": "element", "id": "aanslag"},
                           type="voorwerp", verwachte_revisies={t.ONE: 1})
    results = await asyncio.gather(store.batch(t.batch("b2", [t.voorstel(t.ZIN, t.AANSLAG, "voorwerp")], revisie=1),
                                               t.SNAP, "lex"),
                                   rel.leg(jurist, "jurist"), return_exceptions=True)
    assert not [r for r in results if isinstance(r, Exception) and not isinstance(r, HTTPException)]
    async with db.get_engine().connect() as conn:
        rijen = (await conn.execute(select(db.annotatie_v2_relaties.c.id))).scalars().all()
    assert len(rijen) == 1
