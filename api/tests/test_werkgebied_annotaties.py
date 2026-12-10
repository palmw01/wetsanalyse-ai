"""Het annotatieoverzicht van één werkgebied (plan annotaties-en-begrippen-scheiden, A1)."""
from __future__ import annotations

from app import annotatie_v2_store as store
from gedeelde_bron import ART, LAW, ONE, TWO, element, request, snapshot
from gedeelde_bron import ART2, LAW2, _bron, _nieuw, client, database, graaf  # noqa: F401


async def _overzicht(client, wg, **params) -> dict:
    r = await client.get("/v1/annotatie/node-lagen", params={"werkgebied_id": wg["id"], **params})
    assert r.status_code == 200, r.text
    return r.json()


async def _annoteer(iri):
    snap = snapshot(iri)
    await store.batch(request(snap, [element(snap)], batch_id=iri), snap, "lex")


async def test_lid_onder_een_artikelselectie_en_een_laag_buiten(client):
    await _annoteer(ONE)
    wg = (await _bron(client, await _nieuw(client), bron_iri=TWO, bereik="node"))["werkgebied"]
    o = await _overzicht(client, wg)
    assert o["lagen"] == [] and o["volledig"] is True                         # de laag op lid 1 valt erbuiten
    assert [(e["bron_iri"], e["stand"]["status"], e["lagen"]) for e in o["eenheden"]] == [(TWO, "nieuw", [])]

    wg = (await _bron(client, wg, bron_iri=ART))["werkgebied"]
    o = await _overzicht(client, wg)
    assert [(l["laag_sleutel"], l["werkgebied"], l["rol"]) for l in o["lagen"]] == [(ONE, "Invorderbaarheid", "analyseren")]
    assert {e["bron_iri"]: e["lagen"] for e in o["eenheden"]} == {ONE: [ONE], TWO: []}


async def test_een_laag_op_het_artikel_hoort_bij_de_eenheden_van_zijn_leden(client, monkeypatch):
    from app import werkgebied_annotaties

    async def lagen(*_):                    # een artikel zonder eigen tekst draagt hier geen laag; de regel geldt wel
        return [{"laag_sleutel": ART}, {"laag_sleutel": LAW}]
    monkeypatch.setattr(werkgebied_annotaties.store, "overzicht", lagen)
    wg = (await _bron(client, await _nieuw(client), bron_iri=ONE, bereik="node"))["werkgebied"]
    o = await _overzicht(client, wg)
    assert [l["laag_sleutel"] for l in o["lagen"]] == [ART]                   # de regeling zelf telt niet
    assert o["eenheden"][0]["lagen"] == [ART]


async def test_een_structuurdeel_als_selectie(client):
    await _annoteer(ONE)
    wg = (await _bron(client, await _nieuw(client), bron_iri=LAW, bereik="onderliggend"))["werkgebied"]
    o = await _overzicht(client, wg)
    assert [l["laag_sleutel"] for l in o["lagen"]] == [ONE]
    assert [e["bron_iri"] for e in o["eenheden"]] == [ONE, TWO]


async def test_context_alleen_met_een_annotatie(client):
    wg = (await _bron(client, await _nieuw(client), bron_iri=ART, rol="context"))["werkgebied"]
    o = await _overzicht(client, wg)
    assert o["lagen"] == [] and o["eenheden"] == []                           # niets "nog niet geannoteerd"
    await _annoteer(ONE)
    o = await _overzicht(client, wg)
    assert [(l["laag_sleutel"], l["rol"]) for l in o["lagen"]] == [(ONE, "context")]
    assert [(e["bron_iri"], e["rol"]) for e in o["eenheden"]] == [(ONE, "context")]


async def test_onbereikbare_regeling_is_niet_volledig(client, graaf):
    wg = (await _bron(client, await _nieuw(client), bron_iri=ART))["werkgebied"]
    wg = (await _bron(client, wg, bron_iri=ART2))["werkgebied"]
    graaf.weg.add(LAW2)
    o = await _overzicht(client, wg)
    assert o["volledig"] is False and len(o["open_punten"]) == 1
    assert [e["bron_iri"] for e in o["eenheden"]] == [ONE, TWO]


async def test_onbekend_werkgebied_is_404_en_zonder_werkgebied_de_lijst(client):
    r = await client.get("/v1/annotatie/node-lagen", params={"werkgebied_id": "bestaat-niet"})
    assert r.status_code == 404
    await _annoteer(ONE)
    r = await client.get("/v1/annotatie/node-lagen")
    assert isinstance(r.json(), list) and r.json()[0]["werkgebied"] == ""


async def test_bladzijden_met_totaal(client, monkeypatch):
    """Meer lagen dan `limit`: het antwoord zegt hoeveel er zijn, zodat de werkplek doorbladert in plaats van stil af te
    kappen (review van #2267)."""
    from app import werkgebied_annotaties

    async def lagen(*_):
        return [{"laag_sleutel": ONE}, {"laag_sleutel": TWO}]
    monkeypatch.setattr(werkgebied_annotaties.store, "overzicht", lagen)
    wg = (await _bron(client, await _nieuw(client), bron_iri=ART))["werkgebied"]
    eerste = await _overzicht(client, wg, limit=1)
    tweede = await _overzicht(client, wg, limit=1, offset=1)
    assert eerste["totaal"] == tweede["totaal"] == 2
    assert [l["laag_sleutel"] for l in eerste["lagen"] + tweede["lagen"]] == [ONE, TWO]
    assert eerste["eenheden"] == tweede["eenheden"]
