"""Eigen documenten zonder pagina's (ADR-019 fase 4, 4c): TXT en Markdown in blokken, met de vindplaats `doc:<id>:b<n>`.

Een blok is een alinea, kop, lijstitem, codeblok of tabel (`documenten_extractie.blokken_md`). De blokken staan in
dezelfde tabel als pagina's, zonder masker en zonder afbeeldingen; zoeken geeft de vindplaats van het blok, en een
blokdocument heeft geen paginabeeld.
"""
from __future__ import annotations

import pytest
from test_documenten import B, C, client, tel, upload  # noqa: F401 – `client` is een fixture

from bronmodel import tekst_hash

TXT = {"Content-Type": "text/plain"}
MD = """# Memo uitstel van betaling

Het project heeft de **codenaam** IJsvogel-5823.
De termijn is zes weken.

- eerste punt over `kwijtschelding`
- tweede punt, zie [de wet](https://wetten.overheid.nl)

| termijn | weken |
|---|---|
| uitstel | 6 |
""".encode()


async def klaar_tekst(client, inhoud: bytes, naam: str, headers=TXT, wie=B) -> dict:  # noqa: F811
    r = await upload(client, inhoud, wie, naam=naam, headers=headers)
    assert r.status_code == 202, r.text
    return (await client.get(f"/v1/documenten/{r.json()['id']}", headers=wie)).json()


async def blokken(client, doc_id: str, wie=B) -> list[dict]:  # noqa: F811
    return (await client.get(f"/v1/documenten/{doc_id}/paginas", headers=wie)).json()["paginas"]


async def test_markdown_wordt_blokken_met_hun_soort(client):  # noqa: F811
    doc = await klaar_tekst(client, MD, "memo.md", headers={"Content-Type": "application/octet-stream"})
    assert (doc["status"], doc["eenheid"], doc["mimetype"]) == ("klaar", "blok", "text/markdown"), doc
    assert doc["titel"] == "Memo uitstel van betaling" and doc["extractor_versie"] == "blokken-1"
    assert doc["beelden"] is None and doc["paginas"] == 5
    b = await blokken(client, doc["id"])
    assert [(x["nummer"], x["soort"]) for x in b] == [(1, "kop"), (2, "alinea"), (3, "lijst"), (4, "lijst"), (5, "tabel")]
    assert b[1]["tekst"] == "Het project heeft de codenaam IJsvogel-5823.\nDe termijn is zes weken."
    assert b[2]["tekst"] == "eerste punt over kwijtschelding"
    assert b[3]["tekst"] == "tweede punt, zie de wet (https://wetten.overheid.nl)"
    assert b[4]["tekst"] == "termijn | weken\nuitstel | 6"
    assert all(x["teksthash"] == tekst_hash(x["tekst"]) and x["masker"] == [] for x in b)


async def test_een_tekstbestand_heeft_alineas_en_de_bestandsnaam_als_titel(client):  # noqa: F811
    doc = await klaar_tekst(client, "﻿Eerste alinea\nmet twee regels.\r\n\r\nTweede alinea.\n".encode(), "notitie.txt")
    assert (doc["status"], doc["eenheid"], doc["titel"], doc["mimetype"]) == ("klaar", "blok", "notitie", "text/plain")
    assert [x["tekst"] for x in await blokken(client, doc["id"])] == ["Eerste alinea\nmet twee regels.", "Tweede alinea."]


async def test_zoeken_geeft_de_vindplaats_van_het_blok(client):  # noqa: F811
    doc = await klaar_tekst(client, MD, "memo.md", headers={"Content-Type": "text/markdown"})
    r = (await client.get("/v1/documenten/zoek", params={"q": "IJsvogel"}, headers=B)).json()["treffers"]
    assert [(t["pagina"], t["eenheid"], t["vindplaats"]) for t in r] == [(2, "blok", f"doc:{doc['id']}:b2")]
    assert "IJsvogel-5823" in r[0]["tekst"]


async def test_een_blokdocument_heeft_geen_paginabeeld_en_het_bestand_houdt_zijn_type(client):  # noqa: F811
    doc = await klaar_tekst(client, MD, "memo.md", headers={"Content-Type": "text/markdown"})
    r = await client.get(f"/v1/documenten/{doc['id']}/paginas/1/beeld", headers=B)
    assert r.status_code == 404 and "geen pagina" in r.json()["detail"]["melding"]
    r = await client.get(f"/v1/documenten/{doc['id']}/bestand", headers=B)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/markdown")
    assert r.content == MD and "attachment" in r.headers["content-disposition"]


async def test_een_leeg_tekstbestand_wordt_geweigerd(client):  # noqa: F811
    doc = await klaar_tekst(client, b"\n   \n\n", "leeg.txt")
    assert doc["status"] == "geweigerd" and "geen tekst" in doc["weigerreden"]
    assert await tel("document_paginas", document_id=doc["id"]) == 0


async def test_een_blokdocument_van_een_ander_is_niet_te_lezen(client):  # noqa: F811
    doc = await klaar_tekst(client, MD, "memo.md", headers={"Content-Type": "text/markdown"})
    assert (await client.get(f"/v1/documenten/{doc['id']}/paginas", headers=C)).status_code == 404


@pytest.mark.parametrize("md, verwacht", [
    ("```\ncode **blijft**\n```", [("code", "code **blijft**")]),
    ("## Kop ##\n***\n> een citaat\n> over twee regels", [("kop", "Kop"), ("alinea", "een citaat\nover twee regels")]),
    ("1. een\n2) twee", [("lijst", "een"), ("lijst", "twee")]),
    ("![logo](x.png) tekst met [https://a.nl](https://a.nl)", [("alinea", "logo tekst met https://a.nl")]),
])
def test_de_bloklezer_van_markdown(md, verwacht):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    import documenten_extractie as e

    assert [(b["soort"], b["tekst"]) for b in e.blokken_md(md)] == verwacht
