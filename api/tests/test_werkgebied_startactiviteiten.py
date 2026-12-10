"""Startactiviteiten a–c op het werkgebied (G8): de codes naast de tekst, het advies uit code, de set van de jurist met
een reden per afwijking, de additieve migratie en de set in de verantwoording van het rapport."""
from __future__ import annotations

from sqlalchemy import inspect as sa_inspect, update

from app import db, jas_startactiviteiten as sa
from app.werkgebied_export import _startactiviteiten
from app.werkgebied_rapport import Startactiviteiten, startactiviteiten_regels
from gedeelde_bron import _nieuw, client, database, graaf  # noqa: F401

STARTKOLOMMEN = ("aanleiding_code", "doel_codes", "typologie", "activiteiten")


async def _met_codes(client, **velden) -> dict:
    r = await client.post("/v1/werkgebieden", json={"naam": "Box 3", "aanleiding": "Een wetswijziging",
                                                    "aanleiding_code": "it_volgens_wet", **velden})
    assert r.status_code == 201, r.text
    return r.json()


async def test_de_codes_staan_naast_de_tekst_en_het_advies_komt_uit_code(client):
    wg = await _met_codes(client, doel_codes=["traceerbaar", "webservices"], typologie="it_herbouw")
    assert (wg["aanleiding"], wg["aanleiding_code"]) == ("Een wetswijziging", "it_volgens_wet")
    # In de volgorde van de methode, niet die van de invoer.
    assert wg["doel_codes"] == ["webservices", "traceerbaar"] and wg["typologie"] == "it_herbouw"
    assert wg["activiteiten"] is None
    assert wg["activiteiten_advies"] == sa.advies("it_volgens_wet")
    assert wg["activiteiten_advies"]["notities"]["6"] == "alleen gegevensmodel en regelmodel"
    assert (wg["activiteiten_afwijkingen"], wg["activiteiten_zonder_reden"]) == ([], [])


async def test_onbekende_codes_zijn_een_422(client):
    for veld, waarde in (("aanleiding_code", "verzonnen"), ("doel_codes", ["verzonnen"]), ("typologie", "x")):
        r = await client.post("/v1/werkgebieden", json={"naam": "X", veld: waarde})
        assert r.status_code == 422, veld
    wg = await _nieuw(client)
    r = await client.patch(f"/v1/werkgebieden/{wg['id']}", json={"verwachte_revisie": 1, "typologie": "x"})
    assert r.status_code == 422


async def test_een_oud_werkgebied_heeft_lege_codes_en_geen_advies(client):
    wg = await _nieuw(client)
    assert {k: wg[k] for k in (*STARTKOLOMMEN, "activiteiten_advies")} == {
        "aanleiding_code": "", "doel_codes": [], "typologie": "", "activiteiten": None, "activiteiten_advies": None}


async def test_de_set_overnemen_en_afwijken_met_een_reden(client):
    wg = await _met_codes(client)
    advies = sa.advies("it_volgens_wet")["activiteiten"]
    # Overnemen: geen afwijking, geen reden nodig.
    r = await client.patch(f"/v1/werkgebieden/{wg['id']}",
                           json={"verwachte_revisie": 1, "activiteiten": {"gekozen": advies}})
    assert r.status_code == 200 and r.json()["activiteiten"] == {"gekozen": advies, "redenen": {}}
    # Afwijken mag zonder reden (besluit gebruiker 10 dec 2026): de lezing noemt de afwijking zonder reden.
    anders = [c for c in advies if c != "6"] + ["3c"]
    r = await client.patch(f"/v1/werkgebieden/{wg['id']}",
                           json={"verwachte_revisie": 2, "activiteiten": {"gekozen": anders, "redenen": {"6": "Geen model"}}})
    assert r.status_code == 200 and r.json()["activiteiten_zonder_reden"] == ["3c"], r.text
    r = await client.patch(f"/v1/werkgebieden/{wg['id']}", json={
        "verwachte_revisie": 3, "activiteiten": {"gekozen": anders, "redenen": {"6": "Geen  model nodig", "3c": "Scenario's lopen mee"}}})
    assert r.status_code == 200, r.text
    uit = r.json()
    assert uit["activiteiten"]["gekozen"] == [c for c in sa.ACTIVITEIT_CODES if c in anders]
    assert uit["activiteiten"]["redenen"]["6"] == "Geen model nodig"
    assert (uit["activiteiten_afwijkingen"], uit["activiteiten_zonder_reden"]) == (["3c", "6"], [])
    # Een andere aanleiding laat de set staan en zegt welke afwijking nu nog geen reden heeft.
    r = await client.patch(f"/v1/werkgebieden/{wg['id']}", json={"verwachte_revisie": 4, "aanleiding_code": "herleiden"})
    assert r.json()["activiteiten_zonder_reden"] and r.json()["activiteiten"]["gekozen"] == uit["activiteiten"]["gekozen"]
    # De set weghalen kan; dan geldt weer het advies.
    r = await client.patch(f"/v1/werkgebieden/{wg['id']}", json={"verwachte_revisie": 5, "activiteiten": None})
    assert r.json()["activiteiten"] is None and r.json()["activiteiten_advies"] == sa.advies("herleiden")


async def test_zonder_aanleiding_vraagt_een_set_geen_reden(client):
    wg = await _nieuw(client)
    r = await client.patch(f"/v1/werkgebieden/{wg['id']}",
                           json={"verwachte_revisie": 1, "activiteiten": {"gekozen": ["2a", "1a"]}})
    assert r.status_code == 200 and r.json()["activiteiten"]["gekozen"] == ["1a", "2a"]
    assert (await client.patch(f"/v1/werkgebieden/{wg['id']}", json={
        "verwachte_revisie": 2, "activiteiten": {"gekozen": ["9z"]}})).status_code == 422
    assert (await client.patch(f"/v1/werkgebieden/{wg['id']}", json={
        "verwachte_revisie": 2, "activiteiten": {"gekozen": [], "extra": 1}})).status_code == 422


async def test_de_migratie_is_additief(client):
    """Een database van vóór G8: de kolommen ontbreken, de start voegt ze toe, en het oude werkgebied leest lege codes."""
    wg = await _nieuw(client)

    def kolommen(sync_conn) -> set[str]:
        return {c["name"] for c in sa_inspect(sync_conn).get_columns("werkgebieden")}

    async with db.get_engine().begin() as conn:
        for k in STARTKOLOMMEN:
            await conn.exec_driver_sql(f"ALTER TABLE werkgebieden DROP COLUMN {k}")
        assert not set(STARTKOLOMMEN) & await conn.run_sync(kolommen)
    await db.reconcile_schema()
    await db.reconcile_schema()
    async with db.get_engine().begin() as conn:
        assert set(STARTKOLOMMEN) <= await conn.run_sync(kolommen)
    oud = (await client.get(f"/v1/werkgebieden/{wg['id']}")).json()
    assert {k: oud[k] for k in STARTKOLOMMEN} == {"aanleiding_code": "", "doel_codes": [], "typologie": "",
                                                  "activiteiten": None}


async def test_de_set_staat_in_de_verantwoording(client):
    wg = await _met_codes(client, doel_codes=["webservices"], typologie="it_herbouw")
    async with db.get_engine().begin() as conn:
        await conn.execute(update(db.werkgebieden).where(db.werkgebieden.c.id == wg["id"]).values(
            activiteiten={"gekozen": ["1a", "2a"], "redenen": {"2b": "Classificeren doet het team later"}}))
    wg = (await client.get(f"/v1/werkgebieden/{wg['id']}")).json()
    s = _startactiviteiten(wg)
    assert s.aanleiding == "Bestaande IT vernieuwen, rechtstreeks op de wet" and s.typologie == "IT vernieuwen of herbouwen"
    assert s.doelen == ["Bruikbaar voor de bouw van webservices"] and s.gekozen == ["1a Hoofdvraag formuleren", "2a Markeren"]
    reden = {a.activiteit: a.reden for a in s.afwijkingen}
    assert reden["2b Classificeren"] == "Classificeren doet het team later" and reden["1c Juridische scenario's opstellen"] == ""
    tekst = "\n".join(t for _, t in startactiviteiten_regels(s))
    assert "Afwijking – 2b Classificeren: Classificeren doet het team later." in tekst
    assert "Afwijking – 1c Juridische scenario's opstellen: nog geen reden gegeven." in tekst
    assert s.open_punt in tekst
    assert s.geldt == "gekozen" and "Activiteiten in deze analyse: 1a Hoofdvraag formuleren; 2a Markeren." in tekst
    assert "De regie van Lex volgt deze set" in tekst


def test_zonder_keuze_zegt_de_verantwoording_dat():
    tekst = "\n".join(t for _, t in startactiviteiten_regels(Startactiviteiten()))
    assert "Aanleiding: niet gekozen." in tekst and "geen advies" in tekst and "nog geen set" in tekst
    assert "Zonder set doet de regie van Lex alle fasen." in tekst


async def test_zonder_keuze_geldt_het_advies_in_de_verantwoording(client):
    wg = await _met_codes(client, doel_codes=["webservices"], typologie="it_herbouw")
    s = _startactiviteiten((await client.get(f"/v1/werkgebieden/{wg['id']}")).json())
    assert s.gekozen is None and s.advies and s.geldt == "advies"
    assert s.aanleiding and s.doelen and s.typologie
    tekst = "\n".join(t for _, t in startactiviteiten_regels(s))
    assert "Geldende set: advies, niet gekozen." in tekst and "Advies bij deze aanleiding: " in tekst
    assert "De regie van Lex volgt deze set" in tekst and "Activiteiten in deze analyse" not in tekst
    # Het JSON-document draagt de herkomst, zodat PDF en Markdown hetzelfde zeggen.
    assert s.model_dump()["geldt"] == "advies"


async def test_de_keuze_uit_de_intake_gaat_mee_bij_het_aanmaken(client):
    """De vraagkaart van startactiviteit c (9 dec 2026): de keuze gaat mee bij het aanmaken, een afwijking zonder reden
    is een 422."""
    advies = sa.advies("it_volgens_wet")["activiteiten"]
    weg = advies[-1]
    wg = await _met_codes(client, activiteiten={"gekozen": advies[:-1], "redenen": {weg: "Niet nodig."}})
    assert wg["activiteiten"]["gekozen"] == advies[:-1]
    assert wg["activiteiten_zonder_reden"] == [] and wg["activiteiten_afwijkingen"]
    r = await client.post("/v1/werkgebieden", json={"naam": "X", "aanleiding_code": "it_volgens_wet",
                                                    "activiteiten": {"gekozen": advies[:-1], "redenen": {}}})
    assert r.status_code == 201 and r.json()["activiteiten_zonder_reden"], r.text
