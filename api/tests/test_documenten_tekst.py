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
    assert doc["titel"] == "Memo uitstel van betaling" and doc["extractor_versie"] == "blokken-2"
    assert doc["beelden"] is None and doc["paginas"] == 5
    b = await blokken(client, doc["id"])
    assert [(x["nummer"], x["soort"]) for x in b] == [(1, "kop"), (2, "alinea"), (3, "lijst"), (4, "lijst"), (5, "tabel")]
    assert b[1]["tekst"] == "Het project heeft de codenaam IJsvogel-5823.\nDe termijn is zes weken."
    assert b[2]["tekst"] == "eerste punt over kwijtschelding"
    assert b[3]["tekst"] == "tweede punt, zie de wet (https://wetten.overheid.nl)"
    assert b[4]["tekst"] == "termijn | weken\nuitstel | 6"
    assert all(x["teksthash"] == tekst_hash(x["tekst"]) and x["masker"] == [] for x in b)
    # De audit noemt de versie van de bloklezer, niet die van de PDF-lezer (review 3 dec 2026).
    from test_documenten import audit_rijen

    verwerkt = [a for a in await audit_rijen() if a["actie"] == "verwerkt" and a["document_id"] == doc["id"]]
    assert [a["details"].get("extractor_versie") for a in verwerkt] == ["blokken-2"], verwerkt


async def test_een_tekstbestand_heeft_alineas_en_de_bestandsnaam_als_titel(client):  # noqa: F811
    doc = await klaar_tekst(client, "﻿Eerste alinea\nmet twee regels.\r\n\r\nTweede alinea.\n".encode(), "notitie.txt")
    assert (doc["status"], doc["eenheid"], doc["titel"], doc["mimetype"]) == ("klaar", "blok", "notitie", "text/plain")
    assert [x["tekst"] for x in await blokken(client, doc["id"])] == ["Eerste alinea\nmet twee regels.", "Tweede alinea."]


async def test_zoeken_geeft_de_vindplaats_van_het_blok(client):  # noqa: F811
    doc = await klaar_tekst(client, MD, "memo.md", headers={"Content-Type": "text/markdown"})
    r = (await client.get("/v1/documenten/zoek", params={"q": "IJsvogel"}, headers=B)).json()["treffers"]
    assert [(t["pagina"], t["eenheid"], t["vindplaats"]) for t in r] == [(2, "blok", f"doc:{doc['id']}:b2")]
    assert "IJsvogel-5823" in r[0]["tekst"]


KOPPEN = """# Beleidsregel uitstel

Inleiding zonder kop erboven.

## Termijn voor het verzoek

Binnen vier weken na de aanmaning.

## Zekerheid

Een bankgarantie volstaat.
""".encode()


def test_de_kop_van_een_blok_is_de_dichtstbijzijnde_kop_ervoor():
    from app.documenten_store import koppen

    assert koppen(["T", "a", "K 1", "b", "  ", "c"], ["kop", "alinea", "kop", "alinea", "kop", "alinea"]) == [
        None, "T", "T", "K 1", "K 1", "K 1"]
    assert koppen(["een", "twee"], None) == [None, None]


async def test_een_treffer_noemt_zijn_kop_en_titel_en_kop_zoeken_mee(client):  # noqa: F811
    """Plan fase 5, 5g: de kop en de titel staan bij het zoeken naast de tekst, maar nooit in de tekst van een treffer."""
    doc = await klaar_tekst(client, KOPPEN, "uitstel.md", headers={"Content-Type": "text/markdown"})
    r = (await client.get("/v1/documenten/zoek", params={"q": "aanmaning"}, headers=B)).json()["treffers"]
    assert [(t["pagina"], t["kop"], t["tekst"]) for t in r] == [(4, "Termijn voor het verzoek",
                                                                  "Binnen vier weken na de aanmaning.")]
    # "termijn" en "uitstel" staan in de kop en de titel, niet in de passage: toch zijn het alle termen.
    r = (await client.get("/v1/documenten/zoek", params={"q": "termijn uitstel aanmaning"}, headers=B)).json()["treffers"]
    assert r[0]["pagina"] == 4 and r[0]["alle_termen"] is True and "termijn" not in r[0]["tekst"].lower()
    # Een uitgesloten woord in de kop houdt de chunk buiten, zoals in de index van Postgres.
    r = (await client.get("/v1/documenten/zoek", params={"q": "bankgarantie -zekerheid"}, headers=B)).json()["treffers"]
    assert r == []
    assert doc["id"]


ZELDZAAM = ("# Werkinstructie\n\n" + "\n\n".join(f"Wat er staat, staat er; het staat vast ({n})." for n in range(8))
            + "\n\nDe deurwaarder laat een afschrift van het exploot achter.\n").encode()


def test_idf_weegt_een_zeldzame_term_zwaarder():
    from app.documenten_store import idf

    assert idf(100, 1) > idf(100, 10) > idf(100, 100) > 0
    assert idf(0, 0) > 0


async def test_bij_een_gelijk_aantal_termen_gaat_de_zeldzaamste_voor(client):  # noqa: F811
    """Plan fase 5, 5g (K26): in de OF-terugval heeft elke chunk hier één van de twee termen. Het zeldzame woord gaat voor,
    ook al staat het gewone woord vaker in de andere chunks."""
    await klaar_tekst(client, ZELDZAAM, "werkinstructie.md", headers={"Content-Type": "text/markdown"})
    r = (await client.get("/v1/documenten/zoek", params={"q": "staat exploot"}, headers=B)).json()["treffers"]
    assert "exploot" in r[0]["tekst"] and not r[0]["alle_termen"] and len(r) == 9


async def test_herindexeren_zet_de_kop_terug_en_de_versie_op(client):  # noqa: F811
    from sqlalchemy import select, update

    from app import db
    from app import documenten_store as store

    doc = await klaar_tekst(client, KOPPEN, "uitstel.md", headers={"Content-Type": "text/markdown"})
    pdf = await klaar_tekst(client, "Een tekst zonder koppen.".encode(), "los.txt")
    async with db.get_engine().begin() as conn:
        assert (await conn.execute(select(db.documenten.c.index_versie).where(
            db.documenten.c.id == doc["id"]))).scalar() == store.INDEX_VERSIE
        await conn.execute(update(db.documenten).values(index_versie=0))
        await conn.execute(update(db.document_chunks).values(kop=None))
    assert await store.herindexeer(limiet=1) == 1
    assert await store.herindexeer() == 1
    assert await store.herindexeer() == 0
    async with db.get_engine().connect() as conn:
        c = db.document_chunks.c
        rijen = (await conn.execute(select(c.document_id, c.pagina, c.kop).order_by(c.document_id, c.pagina))).all()
        versies = set((await conn.execute(select(db.documenten.c.index_versie))).scalars())
    assert [(p, k) for d, p, k in rijen if d == doc["id"]] == [
        (1, None), (2, "Beleidsregel uitstel"), (3, "Beleidsregel uitstel"), (4, "Termijn voor het verzoek"),
        (5, "Termijn voor het verzoek"), (6, "Zekerheid")]
    assert [k for d, _, k in rijen if d == pdf["id"]] == [None] and versies == {store.INDEX_VERSIE}


async def test_de_lus_indexeert_opnieuw_tot_er_niets_meer_is(monkeypatch):
    import asyncio

    from app import documenten_store as store

    rondes = []

    async def herindexeer():
        rondes.append(1)
        return 3 - len(rondes) if len(rondes) < 3 else 0

    async def slaap(_):
        raise asyncio.CancelledError

    async def ruim_op():
        return {}

    monkeypatch.setattr(store, "ruim_op", ruim_op)
    monkeypatch.setattr(store, "herindexeer", herindexeer)
    monkeypatch.setattr(store.asyncio, "sleep", slaap)
    with pytest.raises(asyncio.CancelledError):
        await store.lus(0)
    assert len(rondes) == 3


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


def _bloklezer():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    import documenten_extractie as e

    return e


@pytest.mark.parametrize("regel", [
    "# a" + " " * 50_000 + "x",  # de kop: witruimte die de tekst en de afsluitende hekjes allebei kunnen nemen
    "|---" + " " * 50_000 + "x",  # de scheidingsregel van een tabel: witruimte tussen cel en pipe
    "|" + ":---: \t" * 20_000 + "x",
    "- " + " \t" * 50_000 + "\x00",  # een lijstitem: de witruimte na het teken
])
def test_een_kwaadaardige_regel_kost_geen_kwadratische_tijd(regel):
    """Sonar python:S8786: de regexen van de Markdown-lezer backtrackten super-lineair. Een geüpload bestand met één lange
    regel hield het extractieproces zo minuten bezig (de kop met 50.000 spaties: ruim een minuut). Nu is het lineair."""
    import time

    e = _bloklezer()
    begin = time.perf_counter()
    e.blokken_md(regel)
    assert time.perf_counter() - begin < 1.0


@pytest.mark.parametrize("md, verwacht", [
    ("```\ncode **blijft**\n```", [("code", "code **blijft**")]),
    # Een hek van vier sluit niet op drie (review 3 dec 2026).
    ("````md\n```\nbinnen\n```\n````\nna", [("code", "```\nbinnen\n```"), ("alinea", "na")]),
    ("## Kop ##\n***\n> een citaat\n> over twee regels", [("kop", "Kop"), ("alinea", "een citaat\nover twee regels")]),
    ("1. een\n2) twee", [("lijst", "een"), ("lijst", "twee")]),
    ("![logo](x.png) tekst met [https://a.nl](https://a.nl)", [("alinea", "logo tekst met https://a.nl")]),
    # De randen van een kop: afsluitende hekjes alleen na witruimte, een kop van alleen hekjes blijft staan.
    ("#   Kop met C#  \n# Titel ##   ##\n#  ##\n#\t Kop\t#\t", [("kop", "Kop met C#"), ("kop", "Titel ##"), ("kop", "##"),
                                                        ("kop", "Kop")]),
    ("-  \t ruim ingesprongen", [("lijst", "ruim ingesprongen")]),
    ("| a | b |\n| :--- |---:|\n|x|y", [("tabel", "a | b\nx | y")]),
    ("| a |\n|---||\n|--|", [("tabel", "a\n--- |\n--")]),
])
def test_de_bloklezer_van_markdown(md, verwacht):
    e = _bloklezer()
    assert [(b["soort"], b["tekst"]) for b in e.blokken_md(md)] == verwacht


# --- DOCX (4c-2) --------------------------------------------------------------------------------------------------

DOCX_TYPE = {"Content-Type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def maak_docx(titel: str = "Beleidsnotitie") -> bytes:
    """Een DOCX met een kop, een alinea, een lijstitem en een tabel met een samengevoegde cel (python-docx)."""
    import io

    import docx

    d = docx.Document()
    d.core_properties.title = titel
    d.add_heading("Uitstel van betaling", level=1)
    d.add_paragraph("Het project heeft de codenaam Kwikstaart-77.")
    d.add_paragraph("eerste voorwaarde", style="List Bullet")
    tabel = d.add_table(rows=2, cols=3)
    tabel.cell(0, 0).merge(tabel.cell(0, 1)).text = "termijn"
    tabel.cell(0, 2).text = "weken"
    tabel.cell(1, 0).text, tabel.cell(1, 1).text, tabel.cell(1, 2).text = "uitstel", "bij bezwaar", "6"
    d.add_paragraph("   ")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _zip(delen: dict[str, bytes]) -> bytes:
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for naam, inhoud in delen.items():
            z.writestr(naam, inhoud)
    return buf.getvalue()


def _extractie():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    import documenten_extractie

    return documenten_extractie


async def test_een_docx_wordt_blokken_in_documentvolgorde(client):  # noqa: F811
    doc = await klaar_tekst(client, maak_docx(), "notitie.docx", headers=DOCX_TYPE)
    assert (doc["status"], doc["eenheid"], doc["titel"]) == ("klaar", "blok", "Beleidsnotitie"), doc
    assert doc["mimetype"] == DOCX_TYPE["Content-Type"] and doc["extractor_versie"] == "blokken-2"
    b = await blokken(client, doc["id"])
    assert [(x["soort"], x["tekst"]) for x in b] == [
        ("kop", "Uitstel van betaling"), ("alinea", "Het project heeft de codenaam Kwikstaart-77."),
        ("lijst", "eerste voorwaarde"), ("tabel", "termijn | weken\nuitstel | bij bezwaar | 6")]
    r = (await client.get("/v1/documenten/zoek", params={"q": "Kwikstaart"}, headers=B)).json()["treffers"]
    assert [t["vindplaats"] for t in r] == [f"doc:{doc['id']}:b2"]


async def test_een_docx_zonder_type_mag_maar_een_ander_bestand_als_docx_niet(client):  # noqa: F811
    doc = await klaar_tekst(client, maak_docx("Andere notitie"), "notitie.docx", headers={"Content-Type": "application/octet-stream"})
    assert doc["status"] == "klaar"
    r = await upload(client, b"%PDF-1.4 geen word", naam="notitie.docx", headers=DOCX_TYPE)
    assert r.status_code == 415 and "geen Word-document" in r.json()["detail"]["melding"]


async def test_een_zipbom_wordt_geweigerd_zonder_hem_uit_te_pakken(client):  # noqa: F811
    bom = _zip({"[Content_Types].xml": b"wordprocessingml.document.main+xml", "word/document.xml": b"0" * (30 * 1024 * 1024)})
    assert len(bom) < 100_000  # ingepakt klein, uitgepakt 30 MB
    doc = await klaar_tekst(client, bom, "bom.docx", headers=DOCX_TYPE)
    assert doc["status"] == "geweigerd" and "veilig leest" in doc["weigerreden"]
    assert await tel("document_paginas", document_id=doc["id"]) == 0


async def test_een_zip_zonder_word_document_is_geen_docx(client):  # noqa: F811
    doc = await klaar_tekst(client, _zip({"iets.txt": b"hallo"}), "nep.docx", headers=DOCX_TYPE)
    assert doc["status"] == "geweigerd" and "geen Word-document" in doc["weigerreden"]


def test_xxe_een_externe_entiteit_wordt_nooit_gelezen(tmp_path):
    """Een DOCX met een DTD die een lokaal bestand als entiteit binnenhaalt: de toets weigert hem, en ook zonder die toets
    leest python-docx de entiteit niet (`resolve_entities=False`)."""
    import io
    import zipfile

    geheim = tmp_path / "geheim.txt"
    geheim.write_text("GEHEIM-XXE-INHOUD", encoding="utf-8")
    echt = zipfile.ZipFile(io.BytesIO(maak_docx()))
    delen = {n: echt.read(n) for n in echt.namelist()}
    xml = delen["word/document.xml"].decode()
    dtd = f'<!DOCTYPE d [<!ENTITY x SYSTEM "file://{geheim}">]>'
    xml = xml.replace("?>", "?>" + dtd, 1).replace("Het project heeft", "&x; Het project heeft", 1)
    delen["word/document.xml"] = xml.encode()
    data = _zip(delen)
    e = _extractie()
    assert e.extraheer_tekst(data, "docx") == {"fout": "onleesbaar"}
    try:
        blokken, _ = e.blokken_docx(data)
    except Exception:  # noqa: BLE001 – weigeren is ook goed; zolang de inhoud er niet in komt
        blokken = []
    assert "GEHEIM-XXE-INHOUD" not in str(blokken)


# --- de lezer zelf, buiten het subproces (de dekking komt anders alleen uit het proces) -----------------------------

@pytest.mark.parametrize("soort, data, verwacht", [
    ("txt", b"een\n\ntwee", {"blokken": [{"tekst": "een", "soort": "alinea"}, {"tekst": "twee", "soort": "alinea"}],
                             "titel": None}),
    ("md", b"# Titel\n\ntekst", {"blokken": [{"tekst": "Titel", "soort": "kop"}, {"tekst": "tekst", "soort": "alinea"}],
                                 "titel": "Titel"}),
    ("txt", "één".encode("latin-1"), {"fout": "geen_utf8"}),
    ("md", b"\n \n", {"fout": "leeg"}),
    ("pdf", b"x", {"fout": "onleesbaar"}),
])
def test_extraheer_tekst(soort, data, verwacht):
    assert _extractie().extraheer_tekst(data, soort) == verwacht


def test_extraheer_docx_rechtstreeks():
    e = _extractie()
    uit = e.extraheer_tekst(maak_docx(), "docx")
    assert uit["titel"] == "Beleidsnotitie" and [b["soort"] for b in uit["blokken"]] == ["kop", "alinea", "lijst", "tabel"]
    assert e.extraheer_tekst(_zip({"x.txt": b"y"}), "docx") == {"fout": "geen_docx"}
    assert e.extraheer_tekst(b"geen zip", "docx") == {"fout": "geen_docx"}
    leeg = _zip({"[Content_Types].xml": b"iets anders", "word/document.xml": b"<x/>"})
    assert e.extraheer_tekst(leeg, "docx") == {"fout": "geen_docx"}


def test_te_veel_tekst_en_te_veel_blokken(monkeypatch):
    e = _extractie()
    monkeypatch.setattr(e, "MAX_TEKENS_TOTAAL", 5)
    assert e.extraheer_tekst(b"zes tekens of meer", "txt") == {"fout": "te_veel_tekst"}
    monkeypatch.setattr(e, "MAX_TEKENS_TOTAAL", 10_000)
    monkeypatch.setattr(e, "MAX_BLOKKEN", 1)
    assert e.extraheer_tekst(b"een\n\ntwee", "txt") == {"fout": "te_veel_tekst"}
    assert e.extraheer_tekst(maak_docx(), "docx") == {"fout": "te_veel_tekst"}


def test_het_proces_leest_in_de_stand_tekst(monkeypatch, capsys):
    import io
    import sys

    e = _extractie()
    monkeypatch.setattr(e, "_begrens", lambda: None)
    monkeypatch.setattr(sys, "argv", ["documenten_extractie.py", "tekst", "md"])
    monkeypatch.setattr(sys, "stdin", type("S", (), {"buffer": io.BytesIO(b"# Kop\n\ntekst")})())
    assert e.main() == 0
    assert '"soort": "kop"' in capsys.readouterr().out


def test_een_tekstbestand_houdt_zich_aan_de_paginagrens_van_het_beleid():
    """Review 3 dec 2026: een TXT, MD of DOCX ontliep `max_paginas`; nu telt de tekst, `TEKENS_PER_PAGINA` per pagina."""
    from app.documenten_store import TEKENS_PER_PAGINA, beoordeel_blokken

    blok = {"tekst": "x" * TEKENS_PER_PAGINA, "soort": "alinea"}
    assert beoordeel_blokken({"blokken": [blok] * 3}, 3) is None
    assert beoordeel_blokken({"blokken": [blok] * 3 + [{"tekst": "y", "soort": "alinea"}]}, 3) == (
        "Dit document is ongeveer 4 pagina's tekst; het maximum is 3.")
    assert beoordeel_blokken({"fout": "leeg"}, 3) == "leeg"
    assert beoordeel_blokken({"blokken": []}, 3) == "onleesbaar"
