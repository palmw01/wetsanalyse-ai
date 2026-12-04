"""*Noemt* in de toolresultaten (plan kennis-retrieval X1b) en het signaal bij een vervallen of vernummerd artikel (X1c).

Dezelfde nep-graaf als `test_document_verwijzingen`: de regelingen, en per bronnode haar status. Een document gaat door
de echte upload en verwerking; daarna dragen zoektreffers en pagina's de bepalingen die ze noemen, en vindt
`/v1/documenten/noemt` de passages vanaf een bepaling.
"""
from __future__ import annotations

from sqlalchemy import select
from test_document_verwijzingen import AWR, IW, KNOPEN, REGELINGEN, graaf  # noqa: F401 – `graaf` is een fixture
from test_documenten import _ADMIN, A, B, C, client, maak_pdf  # noqa: F401 – `client` is een fixture
from test_documenten_tekst import klaar_tekst

from app import db
from app import document_verwijzingen as dv

MD = {"Content-Type": "text/markdown"}
#: Een fictieve notitie: artikel 25 bestaat, artikel 23 AWR is vervallen, artikel 99 Iw kent de graaf niet (vernummerd).
NOTITIE = """# Notitie aansprakelijkheid

Uitstel volgt uit artikel 25, derde lid, van de Invorderingswet 1990.

De boete rust op artikel 23 AWR, en de zekerheid op artikel 99 van de Invorderingswet 1990.

Een alinea zonder verwijzing over de werkwijze van het team.
""".encode()


def kort(noemt: list[dict]) -> list[tuple]:
    return [(n.get("bepaling") or n.get("regeling"), n["label"], n["status"], n.get("klopt_niet", False)) for n in noemt]


async def test_een_zoektreffer_noemt_zijn_bepalingen_en_wat_niet_meer_klopt(client, graaf):  # noqa: F811
    doc = await klaar_tekst(client, NOTITIE, "notitie.md", headers=MD)
    r = await client.get("/v1/documenten/zoek", params={"q": "boete zekerheid"}, headers=B)
    assert r.status_code == 200, r.text
    [treffer] = r.json()["treffers"]
    # Wat niet meer klopt gaat voor (X1c), dan de volgorde van de tekst.
    assert kort(treffer["noemt"]) == [
        (f"urn:bwb:{AWR}:artikel:23", "artikel 23 AWR", "vervallen", True),
        (f"urn:bwb:{IW}", "artikel 99 Invorderingswet 1990", "niet_in_regeling", True),
    ]
    uitstel = (await client.get("/v1/documenten/zoek", params={"q": "uitstel"}, headers=B)).json()["treffers"]
    assert kort(uitstel[0]["noemt"]) == [(f"urn:bwb:{IW}:artikel:25:lid:3",
                                          "artikel 25, lid 3 Invorderingswet 1990", "in_graaf", False)]
    # Een treffer zonder verwijzing heeft geen veld: het resultaat is dan gelijk aan vóór X1b.
    los = (await client.get("/v1/documenten/zoek", params={"q": "werkwijze"}, headers=B)).json()["treffers"]
    assert los and "noemt" not in los[0]
    assert doc["status"] == "klaar"


async def test_een_pagina_noemt_haar_bepalingen(client, graaf):  # noqa: F811
    doc = await klaar_tekst(client, NOTITIE, "notitie.md", headers=MD)
    paginas = (await client.get(f"/v1/documenten/{doc['id']}/paginas", headers=B)).json()["paginas"]
    per = {p["nummer"]: kort(p.get("noemt") or []) for p in paginas}
    assert per[1] == []
    assert [n[0] for n in per[3]] == [f"urn:bwb:{AWR}:artikel:23", f"urn:bwb:{IW}"]
    assert per[4] == []


async def test_vanaf_een_bepaling_de_passages_die_haar_noemen(client, graaf):  # noqa: F811
    doc = await klaar_tekst(client, NOTITIE, "notitie.md", headers=MD)
    # Het artikel vindt ook de passage die een lid eronder noemt.
    r = await client.get("/v1/documenten/noemt", params={"bepaling": f"urn:bwb:{IW}:artikel:25"}, headers=B)
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["aantal"], body["volledig"]) == (1, True)
    [t] = body["treffers"]
    assert (t["document_id"], t["vindplaats"]) == (doc["id"], f"doc:{doc['id']}:b{t['pagina']}")
    assert "artikel 25, derde lid" in t["tekst"] and t["noemt"][0]["bepaling"].endswith(":artikel:25:lid:3")
    assert "score" not in t and "alle_termen" not in t
    # Een vervallen artikel, en een artikel dat de graaf niet (meer) kent: via het BWB-id en het nummer.
    for bepaling in (f"urn:bwb:{AWR}:artikel:23", f"urn:bwb:{IW}:artikel:99"):
        r = await client.get("/v1/documenten/noemt", params={"bepaling": bepaling}, headers=B)
        assert r.json()["aantal"] == 1, bepaling
    # Een regeling vindt alles eronder; een bepaling die niemand noemt, niets.
    alles = (await client.get("/v1/documenten/noemt", params={"bepaling": f"urn:bwb:{IW}"}, headers=B)).json()
    assert alles["aantal"] >= 2
    niets = (await client.get("/v1/documenten/noemt", params={"bepaling": f"urn:bwb:{IW}:artikel:36"},
                              headers=B)).json()
    assert niets == {"bepaling": f"urn:bwb:{IW}:artikel:36", "treffers": [], "volledig": True, "aantal": 0}
    # Een limiet die kleiner is dan het aantal: niet volledig.
    een = (await client.get("/v1/documenten/noemt", params={"bepaling": f"urn:bwb:{IW}", "limiet": 1},
                            headers=B)).json()
    assert (len(een["treffers"]), een["volledig"]) == (1, False)


async def test_noemt_blijft_binnen_wat_de_gebruiker_leest(client, graaf):  # noqa: F811
    doc = await klaar_tekst(client, NOTITIE, "notitie.md", headers=MD)
    bepaling = {"bepaling": f"urn:bwb:{AWR}:artikel:23"}
    assert (await client.get("/v1/documenten/noemt", params=bepaling, headers=C)).json()["aantal"] == 0
    met_id = await client.get("/v1/documenten/noemt", params={**bepaling, "document": doc["id"]}, headers=C)
    assert met_id.json()["aantal"] == 0
    assert (await client.get("/v1/documenten/noemt", params={**bepaling, "kennisbank": "true"},
                             headers=B)).json()["aantal"] == 0
    assert (await client.get("/v1/documenten/noemt", params={**bepaling, "document": doc["id"]},
                             headers=B)).json()["aantal"] == 1


async def test_een_ongeldige_bepaling_is_een_422(client, graaf):  # noqa: F811
    for bepaling in ("artikel 25", "urn:bwb:BWBR1> } DROP", "urn:bwb:BWBR0004770:artikel:25 x"):
        r = await client.get("/v1/documenten/noemt", params={"bepaling": bepaling}, headers=B)
        assert r.status_code == 422, bepaling


async def test_na_een_import_toetst_de_bewaartaak_opnieuw(client, graaf, monkeypatch):  # noqa: F811
    doc = await klaar_tekst(client, NOTITIE, "notitie.md", headers=MD)
    assert await dv.herken_open() == 0  # dezelfde graaf: niets te doen
    # Een import: artikel 25 is vervallen, en de toestand van de Invorderingswet is een andere.
    monkeypatch.setitem(KNOPEN, f"urn:bwb:{IW}:artikel:25", "vervallen")
    monkeypatch.setitem(KNOPEN, f"urn:bwb:{IW}:artikel:25:lid:3", "vervallen")
    nieuw = [{**r, "toestand": "https://wetten.overheid.nl/BWBR0004770/2027-01-01"} if r["r"].endswith(IW) else r
             for r in REGELINGEN]
    monkeypatch.setattr("test_document_verwijzingen.REGELINGEN", nieuw)
    dv._cache.clear()
    assert await dv.herken_open() == 1
    assert await dv.herken_open() == 0
    rijen = {r["artikel"]: r["status"] for r in await dv.van_document(doc["id"])}
    assert rijen["25"] == "vervallen"
    async with db.get_engine().connect() as conn:
        graafversie = (await conn.execute(select(db.documenten.c.verwijzingen_graaf)
                                          .where(db.documenten.c.id == doc["id"]))).scalar()
    assert graafversie == dv.graafstand_uit(nieuw).versie != dv.graafstand_uit(REGELINGEN).versie


async def test_zonder_graaf_toetst_de_bewaartaak_niets(client, graaf):  # noqa: F811
    await klaar_tekst(client, NOTITIE, "notitie.md", headers=MD)
    graaf.weg = True
    dv._cache.clear()
    assert await dv.herken_open() == 0


async def test_de_kennisbank_telt_per_stuk_wat_niet_meer_klopt(client, graaf):  # noqa: F811
    pdf = maak_pdf(["Werkinstructie\nDe boete rust op artikel 23 AWR, uitstel op artikel 25 Iw 1990.",
                    "Bijlage\nZie ook artikel 99 van de Invorderingswet 1990."])
    params = {"bestandsnaam": "werkinstructie.pdf", "versie": "2026-1", "datum": "2026-01-15", "soort": "handleiding"}
    r = await client.post("/v1/admin/kennisbank", params=params, content=pdf,
                          headers={"Content-Type": "application/pdf", **_ADMIN, **A})
    assert r.status_code == 202, r.text
    [stuk] = (await client.get("/v1/admin/kennisbank", headers=_ADMIN)).json()
    assert stuk["kennisbank"]["verwijzingen"] == {"aantal": 3, "kloppen_niet": 2, "getoetst": True}
    # Zoeken in de kennisbank vanaf het vervallen artikel.
    r = await client.get("/v1/documenten/noemt", params={"bepaling": f"urn:bwb:{AWR}:artikel:23", "kennisbank": "true"},
                         headers=B)
    [t] = r.json()["treffers"]
    assert t["kennisbank"]["versie"] == "2026-1" and t["noemt"][0]["klopt_niet"] is True


async def test_tellingen_zonder_documenten():
    assert await dv.tellingen(None, []) == {}


def test_het_label_van_een_regeling_en_een_artikel():
    assert dv.label({"soort": "regeling", "naam": "", "bwb_id": IW, "artikel": "", "lid": ""}) == IW
    assert dv.label({"soort": "artikel", "naam": "", "bwb_id": IW, "artikel": "4", "lid": ""}) == "artikel 4"
    assert dv.noemt_item({"soort": "artikel", "naam": "Iw", "bwb_id": "", "artikel": "4", "lid": "",
                          "bron_iri": "", "status": "afgeleid"}) == {"label": "artikel 4 Iw", "status": "afgeleid"}
