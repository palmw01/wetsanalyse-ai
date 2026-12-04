"""Eigen documenten op PostgreSQL (ADR-019, fase 1): de fulltext (`tsvector` met `dutch` en `simple`, een GIN-index)
en de sloten (twee gelijke uploads tegelijk zijn één document; de limiet per gebruiker houdt ook bij gelijktijdige
uploads). De client van `test_documenten.py` draait hier ongewijzigd op een eigen schema (`conftest.op_postgres`)."""
from __future__ import annotations

import asyncio

import pytest
from sqlalchemy import text

from conftest import op_postgres, vereis_postgres
from test_documenten import AFGEBROKEN, B, C, MEMO, klaar, maak_pdf, tel, upload, zet_beleid
from test_documenten import client as documenten_client  # noqa: F401

pytestmark = [vereis_postgres()]


@pytest.fixture(autouse=True)
async def database(monkeypatch):
    async for _ in op_postgres("documenten", monkeypatch):
        yield


async def test_fulltext_gestemd_en_exact(documenten_client):
    memo = await klaar(documenten_client)
    assert memo["status"] == "klaar"
    from app import db

    async with db.get_engine().connect() as conn:
        leeg = (await conn.execute(text("SELECT count(*) FROM document_chunks WHERE tsv IS NULL"))).scalar()
        index = (await conn.execute(text(
            "SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_document_chunks_tsv'"))).scalar()
    assert leeg == 0 and "gin" in index.lower()
    # Gestemd (`dutch`): "betalingen" vindt "betaling".
    r = (await documenten_client.get("/v1/documenten/zoek", params={"q": "betalingen"}, headers=B)).json()
    assert [t["pagina"] for t in r["treffers"]] == [1]
    t = r["treffers"][0]
    assert t["vindplaats"] == f"doc:{memo['id']}:p1" and t["score"] > 0
    pagina = (await documenten_client.get(f"/v1/documenten/{memo['id']}/paginas", headers=B)).json()["paginas"][0]
    assert pagina["tekst"][t["start"]:t["eind"]] == t["tekst"]
    # Websearch-syntax: een frase en een uitsluiting.
    r = (await documenten_client.get("/v1/documenten/zoek", params={"q": '"verzoek van de belastingschuldige"'},
                                     headers=B)).json()
    assert [t["pagina"] for t in r["treffers"]] == [2]
    r = (await documenten_client.get("/v1/documenten/zoek", params={"q": "kwijtschelding -verzoek"},
                                     headers=B)).json()
    assert r["treffers"] == []
    # De OF-terugval (plan fase 5, 5b): een vraag als zin vindt de chunk met de meeste termen, ook als er één ontbreekt;
    # een stopwoord telt niet, en een uitsluiting blijft gelden.
    r = (await documenten_client.get("/v1/documenten/zoek", params={
        "q": "Wanneer verleent de ontvanger uitstel aan een ondernemer?"}, headers=B)).json()
    assert [(t["pagina"], t["alle_termen"]) for t in r["treffers"]] == [(1, False)]
    r = (await documenten_client.get("/v1/documenten/zoek", params={"q": "betalingen ontvanger"}, headers=B)).json()
    assert [(t["pagina"], t["alle_termen"]) for t in r["treffers"]] == [(1, True)]
    r = (await documenten_client.get("/v1/documenten/zoek", params={"q": "kwijtschelding uitstel -ontvanger"},
                                     headers=B)).json()
    assert [(t["pagina"], t["alle_termen"]) for t in r["treffers"]] == [(2, False)]
    r = (await documenten_client.get("/v1/documenten/zoek", params={"q": '"uitstel van betaling" kwijtschelding'},
                                     headers=B)).json()
    assert [(t["pagina"], t["alle_termen"]) for t in r["treffers"]] == [(1, False), (2, False)]
    ander = await klaar(documenten_client, maak_pdf(["Ook hier gaat het over kwijtschelding."]))
    r = (await documenten_client.get("/v1/documenten/zoek", params={"q": "kwijtschelding", "document": [ander["id"]]},
                                     headers=B)).json()
    assert {t["document_id"] for t in r["treffers"]} == {ander["id"]}


async def test_fulltext_in_een_gedeeld_document_maar_niet_in_een_prive_van_een_ander(documenten_client):
    """Plan fase 5, 5e: een gedeeld document is op id te doorzoeken door iedereen; een privédocument van een ander niet,
    ook niet op id. Zonder id zoekt iedereen alleen in zijn eigen documenten."""
    wg = (await documenten_client.post("/v1/werkgebieden", json={"naam": "W", "analysevraag": "?"}, headers=B)).json()["id"]
    gedeeld = await klaar(documenten_client)
    prive = await klaar(documenten_client, maak_pdf(["Ook hier gaat het over kwijtschelding."]))
    await documenten_client.put(f"/v1/documenten/{gedeeld['id']}/werkgebied", json={"werkgebied_id": wg}, headers=B)
    r = (await documenten_client.get("/v1/documenten/zoek", params={
        "q": "kwijtschelding", "document": [gedeeld["id"], prive["id"]]}, headers=C)).json()
    assert {t["document_id"] for t in r["treffers"]} == {gedeeld["id"]}
    r = (await documenten_client.get("/v1/documenten/zoek", params={"q": "kwijtschelding"}, headers=C)).json()
    assert r["treffers"] == []


async def test_fulltext_vindt_een_afgebroken_woord_aaneen_en_met_streepje(documenten_client):
    """Een afbreekstreepje aan het regeleinde is in de tekstlaag U+FFFE (meting 4d, 3 dec 2026): de index neemt het woord
    aaneen op ("pachtovereenkomst") en met een streepje ("WOZ-waarde")."""
    doc = await klaar(documenten_client, maak_pdf([AFGEBROKEN]))
    for vraag in ("pachtovereenkomst", "WOZ-waarde", '"geeft u de WOZ-waarde aan"'):
        r = (await documenten_client.get("/v1/documenten/zoek", params={"q": vraag, "document": [doc["id"]]},
                                         headers=B)).json()
        assert [t["pagina"] for t in r["treffers"]] == [1], vraag


async def test_twee_gelijke_uploads_tegelijk_zijn_een_document(documenten_client):
    a, b = await asyncio.gather(upload(documenten_client), upload(documenten_client))
    assert sorted([a.status_code, b.status_code]) == [200, 202], (a.text, b.text)
    assert a.json()["id"] == b.json()["id"]
    assert await tel("documenten") == 1


async def test_de_limiet_houdt_bij_gelijktijdige_uploads(documenten_client):
    await zet_beleid(documenten_client, max_per_gebruiker=1)
    a, b = await asyncio.gather(upload(documenten_client, MEMO),
                                upload(documenten_client, maak_pdf(["Een ander document."])))
    assert sorted([a.status_code, b.status_code]) == [202, 409], (a.text, b.text)
    assert await tel("documenten") == 1


async def test_fulltext_in_de_kennisbank_en_opschonen_op_postgres(documenten_client):
    """De kennisbank (5f) op Postgres: zoeken met `kennisbank` vindt alleen geldende stukken, met versie en datum, en
    verwijderen vindt de gesprekken die het stuk noemen in de JSON van hun berichten."""
    from test_documenten import _bericht, _gesprek, _inhoud
    from test_kennisbank import BEHEER, NIEUW, stuk

    oud = await stuk(documenten_client)
    nieuw = await stuk(documenten_client, NIEUW, versie="2", datum="2026-06-01", vervangt=oud["id"])
    r = (await documenten_client.get("/v1/documenten/zoek", params={"q": "uitstel maanden", "kennisbank": "true"},
                                     headers=C)).json()
    assert {t["document_id"] for t in r["treffers"]} == {nieuw["id"]}
    assert r["treffers"][0]["kennisbank"]["versie"] == "2"
    assert (await documenten_client.get("/v1/documenten/zoek", params={"q": "uitstel"}, headers=C)).json()["treffers"] == []
    await _gesprek("g1", "gebruiker-c")
    noemt = await _bericht("g1", "assistant", {"tekst": f"Zie (doc:{nieuw['id']}:p1): \"Geheime zin.\""})
    await documenten_client.delete(f"/v1/admin/documenten/{nieuw['id']}", params={"reden": "vergissing"}, headers=BEHEER)
    assert "Geheime zin" not in (await _inhoud(noemt))["tekst"]


async def test_zoeken_met_een_peildatum_op_postgres(documenten_client):
    """ADR-020 §7 (F6) op Postgres: met een peildatum vindt zoeken (de EN en de OF-terugval) ook een ingetrokken versie
    die toen gold, met `op_peildatum` op elk stuk; een peildatum na de intrekking laat haar weg."""
    from test_kennisbank import NIEUW, stuk

    oud = await stuk(documenten_client, geldig_vanaf="2026-01-15")
    nieuw = await stuk(documenten_client, NIEUW, versie="2", datum="2026-06-01", geldig_vanaf="2026-06-01",
                       vervangt=oud["id"])
    for q in ("uitstel maanden", "uitstel maanden kwijtschelding zeldzaam"):  # de tweede valt terug op OF
        toen = (await documenten_client.get("/v1/documenten/zoek", params={
            "q": q, "kennisbank": "true", "peildatum": "2026-03-01"}, headers=C)).json()
        per = {t["document_id"]: t["kennisbank"]["op_peildatum"] for t in toen["treffers"]}
        assert per == {oud["id"]: "ja", nieuw["id"]: "nee"}, q
    later = (await documenten_client.get("/v1/documenten/zoek", params={
        "q": "uitstel maanden", "kennisbank": "true", "peildatum": "2099-01-01"}, headers=C)).json()
    assert {t["document_id"] for t in later["treffers"]} == {nieuw["id"]}


async def test_titel_en_kop_staan_met_een_lager_gewicht_in_de_index(documenten_client):
    """Plan fase 5, 5g: de kop (B) en de titel (C) gaan mee in de `tsv`, de tekst (A) weegt zwaarder. Een treffer op de
    tekst gaat voor een treffer op de kop, en herindexeren bouwt dezelfde index opnieuw op zonder extractie."""
    from sqlalchemy import update

    from app import db
    from app import documenten_store as store
    from test_documenten_tekst import KOPPEN, klaar_tekst

    doc = await klaar_tekst(documenten_client, KOPPEN, "uitstel.md", headers={"Content-Type": "text/markdown"})
    zoek = {"q": "termijn uitstel aanmaning", "document": [doc["id"]]}
    r = (await documenten_client.get("/v1/documenten/zoek", params=zoek, headers=B)).json()["treffers"]
    assert (r[0]["pagina"], r[0]["kop"], r[0]["alle_termen"]) == (4, "Termijn voor het verzoek", True)
    assert r[0]["tekst"] == "Binnen vier weken na de aanmaning."
    # "zekerheid" is de tekst van blok 5 en de kop van blok 6: de kop vindt blok 6 ook, met een lagere score.
    kop = (await documenten_client.get("/v1/documenten/zoek", params={"q": "zekerheid"}, headers=B)).json()["treffers"]
    tekst = (await documenten_client.get("/v1/documenten/zoek", params={"q": "bankgarantie"}, headers=B)).json()["treffers"]
    assert [t["pagina"] for t in kop] == [5, 6] and kop[-1]["score"] < tekst[0]["score"]
    async with db.get_engine().begin() as conn:
        await conn.execute(update(db.document_chunks).values(tsv=None, kop=None))
        await conn.execute(update(db.documenten).values(index_versie=1))
    assert (await documenten_client.get("/v1/documenten/zoek", params=zoek, headers=B)).json()["treffers"] == []
    assert await store.herindexeer() == 1
    assert (await documenten_client.get("/v1/documenten/zoek", params=zoek, headers=B)).json()["treffers"] == r


async def test_de_of_terugval_rangschikt_een_zeldzame_term_eerst(documenten_client):
    """Plan fase 5, 5g: de idf telt binnen het zoekbereik, op Postgres zoals op SQLite."""
    from test_documenten_tekst import ZELDZAAM, klaar_tekst

    await klaar_tekst(documenten_client, ZELDZAAM, "werkinstructie.md", headers={"Content-Type": "text/markdown"})
    r = (await documenten_client.get("/v1/documenten/zoek", params={"q": "staat exploot"}, headers=B)).json()["treffers"]
    assert "exploot" in r[0]["tekst"] and not r[0]["alle_termen"]
    # Een ander bereik (de documenten van C) telt niet mee: daar is niets.
    assert (await documenten_client.get("/v1/documenten/zoek", params={"q": "staat exploot"},
                                        headers=C)).json()["treffers"] == []
