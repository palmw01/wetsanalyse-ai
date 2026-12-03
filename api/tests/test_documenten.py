"""Eigen documenten (ADR-019, fase 1): uploaden, controleren, extraheren, zoeken, verwijderen en bewaren.

De tests die het ADR noemt: grootte, type op inhoud, versleuteld, dubbel; scope (andere gebruiker → 404); verwijderen
laat geen pagina's achter; de audit groeit alleen aan; de vlag uit → 404. De PDF's maakt de test zelf (reportlab): geen
echte gegevens in de repo.
"""
from __future__ import annotations

import io
import re
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select, update

from bronmodel import tekst_hash
from conftest import api_client

_ADMIN = {"Authorization": "Bearer admin-token"}
# gebruiker-a is de beheerder met 2FA; b en c zijn analisten.
A, B, C = ({"X-User-Id": f"gebruiker-{x}"} for x in "abc")
PDF = {"Content-Type": "application/pdf"}


def maak_pdf(paginas: list[str], *, encrypt=None, kop: str | None = None, voet: str | None = None,
             titel: str | None = None) -> bytes:
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, encrypt=encrypt)
    if titel is not None:
        c.setTitle(titel)
    for nr, tekst in enumerate(paginas, 1):
        y = 800
        regels = ([kop] if kop else []) + tekst.split("\n") + ([voet.format(nr=nr)] if voet else [])
        for regel in regels:
            c.drawString(72, y, regel)
            y -= 14
        c.showPage()
    c.save()
    return buf.getvalue()


def pdf_met_beelden() -> bytes:
    """Pagina 1: tekst met een tabel als afbeelding en een logo (te klein om te tellen). Pagina 2: alleen een gescande
    bijlage, met een kopregel die het masker bij twee pagina's niet vindt. Pagina 3: alleen tekst."""
    from PIL import Image
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)  # A4: 595 x 842
    c.drawString(72, 800, "Tabel 1 geeft de verzuimboetes per soort verzuim, bij een eerste en een herhaald verzuim.")
    c.drawImage(ImageReader(Image.new("RGB", (1400, 420), "white")), 72, 500, width=450, height=135)
    c.drawImage(ImageReader(Image.new("RGB", (16, 16), "black")), 500, 800, width=12, height=12)
    c.showPage()
    c.drawString(72, 815, "Handreiking verzuimboetes - TESTDOCUMENT, fictief")
    c.drawImage(ImageReader(Image.new("RGB", (1240, 1754), "white")), 57, 82, width=482, height=682)
    c.showPage()
    c.drawString(72, 800, "Bijlage B bevat geen afbeelding, alleen deze tekst over het mandaat van de teamleider.")
    c.showPage()
    c.save()
    return buf.getvalue()


def lege_pdf(aantal: int = 2) -> bytes:
    """Een 'scan': pagina's zonder tekstlaag, alleen een vlak."""
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for _ in range(aantal):
        c.rect(72, 72, 300, 300, fill=1)
        c.showPage()
    c.save()
    return buf.getvalue()


MEMO = maak_pdf(["Beleidsnotitie over de invordering\nDe ontvanger kan uitstel van betaling verlenen.",
                 "Tweede pagina\nEen kwijtschelding vraagt een verzoek van de belastingschuldige."])


@pytest.fixture
async def client(monkeypatch):
    async with api_client(monkeypatch, env={"WETSANALYSE_AUTH_REQUIRED": "0",
                                            "WETSANALYSE_ADMIN_TOKENS": "adm:admin-token", "DOCUMENTEN": "true"},
                          gebruikers=("gebruiker-a", "gebruiker-b", "gebruiker-c"), met_2fa=("gebruiker-a",)) as ac:
        yield ac


async def upload(client, inhoud: bytes = MEMO, wie=B, naam="memo.pdf", headers=PDF, **params):
    return await client.post("/v1/documenten", params={"bestandsnaam": naam, **params}, content=inhoud,
                             headers={**headers, **wie})


async def klaar(client, inhoud: bytes = MEMO, wie=B, **kw) -> dict:
    r = await upload(client, inhoud, wie, **kw)
    assert r.status_code == 202, r.text
    assert r.json()["status"] == "ontvangen"
    # De verwerking draait als achtergrondtaak ná het antwoord; de ASGI-testclient wacht die af.
    return (await client.get(f"/v1/documenten/{r.json()['id']}", headers=wie)).json()


async def tel(tabel, **waar) -> int:
    from app import db

    t = getattr(db, tabel)
    q = select(func.count()).select_from(t)
    for k, v in waar.items():
        q = q.where(t.c[k] == v)
    async with db.get_engine().connect() as conn:
        return (await conn.execute(q)).scalar()


async def audit_rijen() -> list[dict]:
    from app import db

    async with db.get_engine().connect() as conn:
        return [dict(r) for r in (await conn.execute(select(db.document_audit).order_by(db.document_audit.c.id)))
                .mappings().all()]


async def zet_beleid(client, **waarden):
    r = await client.put("/v1/admin/documenten/instellingen", json=waarden, headers={**_ADMIN, **A})
    assert r.status_code == 200, r.text
    return r.json()["beleid"]


# --- de proefvlag -------------------------------------------------------------------------------------------------

async def test_de_vlag_uit_geeft_404_op_elke_route(monkeypatch):
    async with api_client(monkeypatch, env={"WETSANALYSE_AUTH_REQUIRED": "0",
                                            "WETSANALYSE_ADMIN_TOKENS": "adm:admin-token"},
                          gebruikers=("gebruiker-a", "gebruiker-b"), met_2fa=("gebruiker-a",)) as ac:
        assert (await ac.get("/v1/documenten/stand", headers=B)).json() == {"aan": False}
        verzoeken = [
            ("GET", "/v1/documenten"), ("POST", "/v1/documenten?bestandsnaam=memo.pdf"), ("GET", "/v1/documenten/zoek?q=x"),
            ("GET", "/v1/documenten/x"), ("GET", "/v1/documenten/x/paginas"), ("GET", "/v1/documenten/x/bestand"),
            ("PUT", "/v1/documenten/x/gesprekken/g"), ("DELETE", "/v1/documenten/x/gesprekken/g"),
            ("DELETE", "/v1/documenten/x"), ("GET", "/v1/admin/documenten"), ("GET", "/v1/admin/documenten/audit"),
            ("GET", "/v1/admin/documenten/instellingen"), ("PUT", "/v1/admin/documenten/instellingen"),
            ("DELETE", "/v1/admin/documenten/x?reden=weg"), ("DELETE", "/v1/admin/documenten?eigenaar=b&reden=weg"),
        ]
        for methode, pad in verzoeken:
            r = await ac.request(methode, pad, headers={**_ADMIN, **A, **PDF}, content=MEMO if methode == "POST" else None)
            assert r.status_code == 404, (methode, pad, r.status_code)
        assert await tel("documenten") == 0


async def test_stand_noemt_de_limieten(client):
    stand = (await client.get("/v1/documenten/stand", headers=B)).json()
    assert stand["aan"] is True and stand["formaten"] == ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                                  "text/markdown", "text/plain"]
    assert stand["beleid"] == {"max_mb": 20, "max_paginas": 300, "max_per_gesprek": 10, "max_per_gebruiker": 50,
                               "max_mb_per_gebruiker": 500, "bewaardagen": 90, "max_kennisbank": 200,
                               "max_mb_kennisbank": 2000}


# --- uploaden en verwerken ----------------------------------------------------------------------------------------

async def test_een_pdf_met_tekst_wordt_verwerkt_tot_paginas_met_hash(client):
    doc = await klaar(client)
    assert doc["status"] == "klaar", doc
    assert (doc["paginas"], doc["titel"], doc["bestandsnaam"], doc["eigenaar"]) == (2, "memo", "memo.pdf", "gebruiker-b")
    assert doc["virusscan"] == "overgeslagen" and doc["extractor_versie"] == "pypdfium2-2"
    assert doc["beelden"] == {"met_beeld": [], "alleen_beeld": []}
    assert doc["tokens_geschat"] > 10 and doc["in_gebruik"] == 0
    from datetime import datetime
    dagen = (datetime.fromisoformat(doc["verloopt_op"]) - datetime.fromisoformat(doc["laatst_gebruikt_op"])).days
    assert dagen == 90
    r = await client.get(f"/v1/documenten/{doc['id']}/paginas", headers=B)
    assert r.status_code == 200
    paginas = r.json()["paginas"]
    assert [p["nummer"] for p in paginas] == [1, 2]
    assert "uitstel van betaling" in paginas[0]["tekst"]
    assert all(p["teksthash"] == tekst_hash(p["tekst"]) for p in paginas)
    alleen_twee = (await client.get(f"/v1/documenten/{doc['id']}/paginas?van=2&tot=2", headers=B)).json()["paginas"]
    assert [p["nummer"] for p in alleen_twee] == [2]
    assert (await client.get(f"/v1/documenten/{doc['id']}/paginas?van=2&tot=1", headers=B)).status_code == 422
    assert await tel("document_chunks", document_id=doc["id"]) >= 2
    assert [a["actie"] for a in await audit_rijen()] == ["geupload", "verwerkt"]


async def test_afbeeldingen_per_pagina_en_een_pagina_die_alleen_beeld_is(client):
    """Afbeeldingen in een PDF (verzoek gebruiker 2 dec 2026): de tekstlaag draagt hun inhoud niet, dus Lex en de werkplek
    moeten weten dat ze er zijn. Een logo telt niet; een gescande bijlage is een pagina met alleen beeld."""
    doc = await klaar(client, pdf_met_beelden(), naam="handreiking.pdf")
    assert doc["status"] == "klaar", doc
    assert doc["beelden"] == {"met_beeld": [1, 2], "alleen_beeld": [2]}
    paginas = (await client.get(f"/v1/documenten/{doc['id']}/paginas", headers=B)).json()["paginas"]
    assert [len(p["beelden"]) for p in paginas] == [1, 1, 0]
    assert [p["alleen_beeld"] for p in paginas] == [False, True, False]
    x0, y0, x1, y1 = paginas[0]["beelden"][0]["vak"]
    assert (round(x0, 2), round(x1, 2), paginas[0]["beelden"][0]["px"]) == (0.12, 0.88, [1400, 420]) and y0 < y1


def test_het_masker_overleeft_een_pagina_met_een_regel():
    """Een titelblad of bijna lege pagina in een document van drie of meer pagina's liet `masker` vallen op de tweede regel
    (IndexError), en de verwerking weigerde het hele document als mislukt (gevonden 2 dec 2026)."""
    from app.documenten_store import masker

    paginas = ["Titelblad"] + [f"Kop\ninhoud\nmeer\nnog meer\nVersie 2026 · pagina {i}" for i in (2, 3, 4)]
    uit = masker(paginas)
    assert uit[0] == [] and all(len(spans) == 2 for spans in uit[1:])


def test_de_extractie_telt_de_afbeeldingen_in_het_proces_zelf():
    """Dezelfde telling als in het subproces, hier in het proces zodat de dekking haar ziet; een fout bij het lezen van
    de afbeeldingen maakt de pagina niet onleesbaar maar onbekend (None)."""
    from app import documenten_extractie as e

    uit = e.extraheer(pdf_met_beelden())
    assert [len(b) for b in uit["beelden"]] == [1, 1, 0]
    assert uit["beelden"][1][0]["px"] == [1240, 1754]

    class Kapot:
        def get_size(self):
            raise RuntimeError("stuk")

    class Leeg:
        def get_size(self):
            return 0, 0

    assert e._beelden(Kapot()) is None and e._beelden(Leeg()) == []


async def test_het_beeld_van_een_pagina_als_png(client):
    """ADR-019 fase 6: Lex bekijkt een pagina met een afbeelding als beeld. Gerenderd in een eigen proces, de langste zijde
    hoogstens `MAX_BEELD_PX`, alleen voor de eigenaar, en een pagina die er niet is, is 404."""
    from PIL import Image

    from app import documenten_extractie, documenten_store

    doc = await klaar(client, pdf_met_beelden(), naam="handreiking.pdf")
    r = await client.get(f"/v1/documenten/{doc['id']}/paginas/2/beeld", headers=B)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert r.headers["cache-control"] == "private, no-store"
    assert max(Image.open(io.BytesIO(r.content)).size) == documenten_extractie.MAX_BEELD_PX
    assert (await client.get(f"/v1/documenten/{doc['id']}/paginas/4/beeld", headers=B)).status_code == 404
    assert (await client.get(f"/v1/documenten/{doc['id']}/paginas/2/beeld", headers=C)).status_code == 404
    # Een tweede keer komt uit de cache: geen proces.
    documenten_store._beeldcache.clear()
    await client.get(f"/v1/documenten/{doc['id']}/paginas/2/beeld", headers=B)
    aantal = len(documenten_store._beeldcache)
    assert aantal == 1
    # Een kapot bestand geeft geen beeld, en het script zegt dat met een exitcode.
    assert documenten_store._render_in_proces(b"%PDF-kapot", 1, 30) is None


def test_het_renderen_in_het_proces_zelf():
    """`beeld` draait in de api in een subproces; hier in het proces, voor de dekking en de grenzen."""
    from PIL import Image

    from app import documenten_extractie as e

    png = e.beeld(pdf_met_beelden(), 2, 400)
    assert png.startswith(b"\x89PNG") and max(Image.open(io.BytesIO(png)).size) == 400
    with pytest.raises(ValueError):
        e.beeld(pdf_met_beelden(), 9)


def test_het_script_rendert_een_beeld_op_stdout(monkeypatch, capsys):
    from app import documenten_extractie as e

    monkeypatch.setattr(e, "_begrens", lambda: None)
    monkeypatch.setattr("sys.argv", ["documenten_extractie.py", "beeld", "1", "200"])

    class Stdin:
        buffer = io.BytesIO(pdf_met_beelden())

    monkeypatch.setattr("sys.stdin", Stdin)
    uit = io.BytesIO()

    class Stdout:
        buffer = uit

    monkeypatch.setattr("sys.stdout", Stdout)
    assert e.main() == 0 and uit.getvalue().startswith(b"\x89PNG")
    monkeypatch.setattr("sys.argv", ["documenten_extractie.py", "beeld", "9"])
    Stdin.buffer = io.BytesIO(pdf_met_beelden())
    assert e.main() == 2


def test_alleen_beeld_en_de_beeldstand():
    from app.documenten_store import alleen_beeld, beeld_dekking, beeldstand

    groot, klein = {"vak": [0.1, 0.1, 0.9, 0.9], "px": [1000, 1000]}, {"vak": [0.1, 0.1, 0.3, 0.2], "px": [200, 100]}
    assert round(beeld_dekking([groot, groot]), 2) == 0.64  # overlap telt één keer
    assert alleen_beeld("Kop", [], [groot]) and not alleen_beeld("Kop", [], [klein])
    assert not alleen_beeld("woord " * 60, [], [groot])
    # Gemaskeerde kop- en voetregels tellen niet als tekst.
    tekst = "x" * 300
    assert alleen_beeld(tekst, [[0, 300]], [groot]) and not alleen_beeld(tekst, [], [groot])
    assert alleen_beeld("Kop", [], None) is None and alleen_beeld("Kop", [], []) is False
    assert beeldstand(["a", "b"], [[], []], [[groot], []]) == {"met_beeld": [1], "alleen_beeld": [1]}
    # Onbekend: een oude extractie, of een pagina waarvan het lezen van de afbeeldingen faalde.
    assert beeldstand(["a"], [[]], None) is None and beeldstand(["a", "b"], [[], []], [[], None]) is None


async def test_een_eigen_titel_en_de_lijst(client):
    doc = await klaar(client, titel="  Mijn memo  ")
    assert doc["titel"] == "Mijn memo"
    lijst = (await client.get("/v1/documenten", headers=B)).json()
    assert [d["id"] for d in lijst] == [doc["id"]]
    assert (await client.get("/v1/documenten", headers=C)).json() == []


async def test_de_titel_komt_uit_de_metadata_als_die_iets_zegt(client):
    # B6 (proef op acceptatie 1 dec 2026): de titel was altijd de bestandsnaam.
    doc = await klaar(client, maak_pdf(["Een pagina met genoeg tekst."], titel="Werkinstructie uitstel WI-2026-17"))
    assert doc["titel"] == "Werkinstructie uitstel WI-2026-17"
    eigen = await klaar(client, maak_pdf(["Andere tekst op de pagina."], titel="Metadata"), titel="Mijn eigen titel")
    assert eigen["titel"] == "Mijn eigen titel"  # wat de gebruiker gaf, wint
    leeg = await klaar(client, maak_pdf(["Nog een andere pagina."], titel="Microsoft Word - concept.docx"))
    assert leeg["titel"] == "memo"


def test_metadata_titel():
    from app.documenten_store import metadata_titel

    assert metadata_titel("  Beleid   2026 ") == "Beleid 2026"
    for leeg in (None, "", "ab", "untitled", "Naamloos", "Document1", "Microsoft Word - x.docx", "notitie.pdf", 3):
        assert metadata_titel(leeg) is None, leeg
    assert len(metadata_titel("x" * 400)) == 300


async def test_kop_en_voetregels_worden_gemaskeerd_niet_weggeknipt(client):
    inhoud = maak_pdf([f"Inhoud van pagina {n} met eigen woorden nummer {n}." for n in range(1, 5)],
                      kop="Ministerie van Voorbeelden - intern", voet="Pagina {nr} van 4")
    doc = await klaar(client, inhoud)
    paginas = (await client.get(f"/v1/documenten/{doc['id']}/paginas", headers=B)).json()["paginas"]
    for p in paginas:
        gemaskeerd = [p["tekst"][s:e] for s, e in p["masker"]]
        assert gemaskeerd[0].startswith("Ministerie van Voorbeelden")
        assert gemaskeerd[-1].startswith("Pagina ")
        assert p["tekst"].startswith("Ministerie")  # niet weggeknipt: de offsets blijven kloppen
    treffers = (await client.get("/v1/documenten/zoek", params={"q": "Ministerie"}, headers=B)).json()["treffers"]
    assert treffers == []  # het masker telt niet mee in de zoekeenheden


# --- de controle (D6) ---------------------------------------------------------------------------------------------

async def test_te_groot_met_content_length_is_413_met_audit(client):
    await zet_beleid(client, max_mb=1)
    r = await upload(client, b"%PDF-" + b"0" * (1024 * 1024))
    assert r.status_code == 413 and r.json()["detail"]["code"] == "grootte"
    assert await tel("documenten") == 0
    rij = (await audit_rijen())[-1]
    assert (rij["actie"], rij["reden"], rij["document_id"], rij["eigenaar"]) == ("geweigerd", "grootte", "", "gebruiker-b")


async def test_te_groot_zonder_content_length_stopt_tijdens_het_lezen(client):
    await zet_beleid(client, max_mb=1)

    async def stroom():
        yield b"%PDF-"
        for _ in range(5):
            yield b"0" * (300 * 1024)

    r = await client.post("/v1/documenten", params={"bestandsnaam": "memo.pdf"}, content=stroom(), headers={**PDF, **B})
    assert r.status_code == 413
    assert await tel("documenten") == 0


@pytest.mark.parametrize("naam, headers, inhoud, melding", [
    ("memo.odt", PDF, MEMO, "PDF-, Word-, tekst- en Markdown-bestanden"),
    ("memo.docx", PDF, MEMO, "past niet bij een Word-document"),
    ("memo.txt", PDF, b"tekst", "past niet bij een tekstbestand"),
    ("memo.txt", {"Content-Type": "text/plain"}, MEMO, "geen tekst"),
    ("memo.md", {"Content-Type": "text/markdown"}, b"PK\x03\x04rest", "geen tekst"),
    ("memo.txt", {"Content-Type": "text/plain"}, "één".encode("latin-1"), "geen UTF-8"),
    ("memo.pdf", {"Content-Type": "text/plain"}, MEMO, "past niet bij een PDF"),
    ("memo.pdf", PDF, b"\x89PNG\r\n\x1a\n" + b"0" * 100, "geen PDF"),
    ("memo.pdf", PDF, b"", "leeg"),
])
async def test_het_type_gaat_op_inhoud_naam_en_mimetype(client, naam, headers, inhoud, melding):
    r = await upload(client, inhoud, naam=naam, headers=headers)
    assert r.status_code == 415, r.text
    assert melding in r.json()["detail"]["melding"] and r.json()["detail"]["code"] == "type"
    assert await tel("documenten") == 0
    assert (await audit_rijen())[-1]["reden"] == "type"


async def test_mimetype_met_parameter_mag(client):
    r = await upload(client, headers={"Content-Type": "Application/PDF; name=memo.pdf"})
    assert r.status_code == 202


def pdf_met_bijlage(*, als_annotatie: bool = False) -> bytes:
    """Een PDF van één pagina met tekst en een ingesloten bestand: in de `EmbeddedFiles` van de catalogus, of als
    `FileAttachment`-annotatie op de pagina. Met de hand opgebouwd, met een juiste xref."""
    bestand = b"Een ingesloten bestand."
    inhoud = b"BT /F1 12 Tf 72 720 Td (Een notitie met een bijlage.) Tj ET"
    spec = b"<< /Type /Filespec /F (bijlage.txt) /EF << /F 6 0 R >> >>"
    annot = b" /Annots [ << /Type /Annot /Subtype /FileAttachment /Rect [0 0 20 20] /FS 7 0 R >> ]" if als_annotatie else b""
    namen = b"" if als_annotatie else b" /Names << /EmbeddedFiles << /Names [ (bijlage.txt) 7 0 R ] >> >>"
    objecten = [
        b"<< /Type /Catalog /Pages 2 0 R" + namen + b" >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >>"
        + annot + b" >>",
        b"<< /Length %d >>\nstream\n" % len(inhoud) + inhoud + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Type /EmbeddedFile /Length %d >>\nstream\n" % len(bestand) + bestand + b"\nendstream",
        spec,
    ]
    uit, plekken = bytearray(b"%PDF-1.7\n"), []
    for i, obj in enumerate(objecten, 1):
        plekken.append(len(uit))
        uit += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(uit)
    uit += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objecten) + 1)
    uit += b"".join(b"%010d 00000 n \n" % p for p in plekken)
    uit += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objecten) + 1, xref)
    return bytes(uit)


async def test_een_pdf_met_een_ingesloten_bestand_wordt_geweigerd(client):
    """Eindtest fase 4 (3 dec 2026): ClamAV pakt niet elke bijlage uit, en Lex leest alleen de tekst. Een PDF met een
    ingesloten bestand, in de catalogus of als annotatie, wordt geweigerd zonder inhoud (besluit gebruiker)."""
    for als_annotatie in (False, True):
        doc = await klaar(client, pdf_met_bijlage(als_annotatie=als_annotatie))
        assert doc["status"] == "geweigerd" and "ingesloten bestanden" in doc["weigerreden"], (als_annotatie, doc)
        assert await tel("document_paginas", document_id=doc["id"]) == 0


def test_de_extractie_herkent_een_ingesloten_bestand_in_het_eigen_proces():
    """Dezelfde toets rechtstreeks: de extractie draait in de api als apart proces, en dan telt de dekking haar niet."""
    from app import documenten_extractie

    assert documenten_extractie.extraheer(pdf_met_bijlage()) == {"fout": "bijlagen"}
    assert documenten_extractie.extraheer(pdf_met_bijlage(als_annotatie=True)) == {"fout": "bijlagen"}
    assert "paginas" in documenten_extractie.extraheer(maak_pdf(["Een notitie zonder bijlage."]))


async def test_een_versleutelde_pdf_wordt_geweigerd_zonder_inhoud(client):
    from reportlab.lib import pdfencrypt

    for encrypt in ("wachtwoord", pdfencrypt.StandardEncryption("", ownerPassword="eigenaar")):
        doc = await klaar(client, maak_pdf(["Geheim stuk met tekst."], encrypt=encrypt))
        assert doc["status"] == "geweigerd" and "versleuteld" in doc["weigerreden"]
        assert await tel("document_bestanden", document_id=doc["id"]) == 0
        assert await tel("document_paginas", document_id=doc["id"]) == 0
        assert (await client.get(f"/v1/documenten/{doc['id']}/paginas", headers=B)).status_code == 409
        assert (await client.get(f"/v1/documenten/{doc['id']}/bestand", headers=B)).status_code == 409


async def test_een_scan_zonder_tekstlaag_wordt_geweigerd(client):
    doc = await klaar(client, lege_pdf())
    assert doc["status"] == "geweigerd"
    assert doc["weigerreden"] == "Dit lijkt een scan; Lex leest alleen PDF's met tekst."


async def test_een_kapotte_pdf_is_onleesbaar(client):
    doc = await klaar(client, b"%PDF-1.7\nrommel zonder structuur")
    assert doc["status"] == "geweigerd" and doc["weigerreden"] == "Dit bestand kon niet als PDF gelezen worden."


async def test_te_veel_paginas_wordt_geweigerd(client):
    await zet_beleid(client, max_paginas=2)
    doc = await klaar(client, maak_pdf(["Een tekst op elke pagina."] * 3))
    assert doc["status"] == "geweigerd" and "3 pagina's; het maximum is 2" in doc["weigerreden"]
    assert (await audit_rijen())[-1]["reden"] == "inhoud"


async def test_dubbel_geeft_het_bestaande_document(client):
    eerste = await klaar(client)
    r = await upload(client)
    assert r.status_code == 200 and r.json()["id"] == eerste["id"] and r.json()["bestond"] is True
    assert await tel("documenten") == 1
    # Een ander mag hetzelfde bestand gewoon hebben: privé per gebruiker.
    assert (await upload(client, wie=C)).status_code == 202
    # Na verwijderen is hetzelfde bestand weer nieuw.
    await client.delete(f"/v1/documenten/{eerste['id']}", headers=B)
    r = await upload(client)
    assert r.status_code == 202 and r.json()["id"] != eerste["id"]


async def test_een_geweigerd_document_telt_niet_als_dubbel(client):
    scan = lege_pdf()
    eerste = await klaar(client, scan)
    assert eerste["status"] == "geweigerd"
    assert (await upload(client, scan)).status_code == 202


async def test_de_limieten_per_gebruiker(client):
    await zet_beleid(client, max_per_gebruiker=1)
    await klaar(client)
    r = await upload(client, maak_pdf(["Een ander document met tekst."]))
    assert r.status_code == 409 and r.json()["detail"]["code"] == "limiet_aantal"
    await zet_beleid(client, max_per_gebruiker=10, max_mb_per_gebruiker=1)
    r = await upload(client, maak_pdf(["Groot."]) + b"%" * (1024 * 1024))
    assert r.status_code == 409 and r.json()["detail"]["code"] == "limiet_omvang"
    assert [a["reden"] for a in await audit_rijen() if a["actie"] == "geweigerd"] == ["limiet_aantal", "limiet_omvang"]


# --- scope: van een ander is 404 ----------------------------------------------------------------------------------

async def test_het_document_van_een_ander_is_404(client):
    doc = await klaar(client)
    pad = f"/v1/documenten/{doc['id']}"
    for methode, sub in (("GET", ""), ("GET", "/paginas"), ("GET", "/bestand"), ("DELETE", ""),
                         ("PUT", "/gesprekken/g1"), ("DELETE", "/gesprekken/g1")):
        r = await client.request(methode, pad + sub, headers=C)
        assert r.status_code == 404, (methode, sub, r.status_code)
    assert (await client.get("/v1/documenten/zoek", params={"q": "uitstel"}, headers=C)).json()["treffers"] == []
    assert (await client.get(pad, headers=B)).json()["status"] == "klaar"


# --- zoeken -------------------------------------------------------------------------------------------------------

async def test_zoeken_geeft_vindplaats_en_tekst_uit_de_pagina(client):
    memo = await klaar(client)
    ander = await klaar(client, maak_pdf(["Een uitvoeringsinstructie over kwijtschelding en uitstel."]))
    r = (await client.get("/v1/documenten/zoek", params={"q": "kwijtschelding"}, headers=B)).json()
    assert {t["document_id"] for t in r["treffers"]} == {memo["id"], ander["id"]}
    t = next(t for t in r["treffers"] if t["document_id"] == memo["id"])
    assert t["pagina"] == 2 and t["vindplaats"] == f"doc:{memo['id']}:p2" and t["titel"] == "memo"
    pagina = (await client.get(f"/v1/documenten/{memo['id']}/paginas?van=2", headers=B)).json()["paginas"][0]
    assert pagina["tekst"][t["start"]:t["eind"]] == t["tekst"]
    alleen = (await client.get("/v1/documenten/zoek", params={"q": "kwijtschelding", "document": ander["id"]},
                               headers=B)).json()["treffers"]
    assert {t["document_id"] for t in alleen} == {ander["id"]}
    assert (await client.get("/v1/documenten/zoek", params={"q": "x"}, headers=B)).json()["treffers"] == []



async def test_zoeken_vult_aan_met_een_deel_van_de_termen(client):
    """De OF-terugval (plan fase 5, 5b): eerst de chunks met alle termen, dan die met de meeste termen. Een uitgesloten
    woord blijft buiten, ook in de aanvulling."""
    memo = await klaar(client)
    vraag = {"q": "Wanneer verleent de ontvanger uitstel aan een ondernemer?"}
    r = (await client.get("/v1/documenten/zoek", params=vraag, headers=B)).json()
    assert [(t["document_id"], t["pagina"], t["alle_termen"]) for t in r["treffers"]] == [(memo["id"], 1, False)]
    r = (await client.get("/v1/documenten/zoek", params={"q": "uitstel ontvanger"}, headers=B)).json()
    assert [(t["pagina"], t["alle_termen"]) for t in r["treffers"]] == [(1, True)]
    r = (await client.get("/v1/documenten/zoek", params={"q": "kwijtschelding uitstel -ontvanger"}, headers=B)).json()
    assert [(t["pagina"], t["alle_termen"]) for t in r["treffers"]] == [(2, False)]
    r = (await client.get("/v1/documenten/zoek", params={"q": "-ontvanger"}, headers=B)).json()
    assert r["treffers"] == []


async def test_de_meeste_termen_gaan_voor(client):
    """Binnen de aanvulling telt eerst hoeveel van de termen een chunk draagt, en pas dan hoe vaak."""
    vaak = await klaar(client, maak_pdf(["Uitstel, uitstel, uitstel en nog eens uitstel."]))
    beide = await klaar(client, maak_pdf(["Uitstel van betaling bij een ondernemer."]))
    r = (await client.get("/v1/documenten/zoek", params={"q": "uitstel ondernemer kwijtschelding"},
                          headers=B)).json()
    assert [t["document_id"] for t in r["treffers"]] == [beide["id"], vaak["id"]]
    assert not any(t["alle_termen"] for t in r["treffers"])

AFGEBROKEN = "Dan geeft u de WOZ-\nwaarde aan, tenzij u een pachtover-\neenkomst hebt voor ten minste 12 jaar."


async def test_een_afgebroken_woord_uit_een_pdf_wordt_gevonden(client):
    """PDFium zet een afbreekstreepje aan het regeleinde om in U+FFFE en plakt het woord aan elkaar (meting 4d,
    3 dec 2026). De tekst blijft canoniek; zoeken vindt het woord aaneen."""
    doc = await klaar(client, maak_pdf([AFGEBROKEN]))
    pagina = (await client.get(f"/v1/documenten/{doc['id']}/paginas", headers=B)).json()["paginas"][0]
    assert "pachtover￾eenkomst" in pagina["tekst"]
    r = (await client.get("/v1/documenten/zoek", params={"q": "pachtovereenkomst"}, headers=B)).json()
    assert [t["document_id"] for t in r["treffers"]] == [doc["id"]]


# --- in gebruik ---------------------------------------------------------------------------------------------------

async def _gesprek(gesprek_id: str, user_id: str) -> None:
    from app import db

    nu = db.utcnow()
    async with db.get_engine().begin() as conn:
        await conn.execute(db.gesprekken.insert().values(id=gesprek_id, user_id=user_id, titel="", created=nu,
                                                         updated=nu))


async def test_koppelen_aan_een_eigen_gesprek_met_een_grens(client):
    await _gesprek("g1", "gebruiker-b")
    await _gesprek("g-c", "gebruiker-c")
    memo = await klaar(client)
    ander = await klaar(client, maak_pdf(["Nog een notitie met tekst."]))
    r = await client.put(f"/v1/documenten/{memo['id']}/gesprekken/g1", headers=B)
    assert r.status_code == 200 and r.json()["gesprekken"] == ["g1"] and r.json()["in_gebruik"] == 1
    assert (await client.put(f"/v1/documenten/{memo['id']}/gesprekken/g1", headers=B)).status_code == 200
    assert (await client.put(f"/v1/documenten/{memo['id']}/gesprekken/g-c", headers=B)).status_code == 404
    await zet_beleid(client, max_per_gesprek=1)
    r = await client.put(f"/v1/documenten/{ander['id']}/gesprekken/g1", headers=B)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "limiet_gesprek"
    bij = (await client.get("/v1/documenten", params={"gesprek_id": "g1"}, headers=B)).json()
    assert [d["id"] for d in bij] == [memo["id"]]
    r = await client.delete(f"/v1/documenten/{memo['id']}/gesprekken/g1", headers=B)
    assert r.status_code == 200 and r.json()["gesprekken"] == []
    assert [a["actie"] for a in await audit_rijen()].count("gekoppeld") == 1
    assert [a["actie"] for a in await audit_rijen()].count("ontkoppeld") == 1


async def _bericht(gesprek_id: str, rol: str, inhoud: dict) -> int:
    from app import db

    async with db.get_engine().begin() as conn:
        return (await conn.execute(db.gesprek_berichten.insert().values(
            gesprek_id=gesprek_id, rol=rol, inhoud=inhoud, created=db.utcnow()))).inserted_primary_key[0]


async def _inhoud(bericht_id: int) -> dict:
    from app import db

    async with db.get_engine().connect() as conn:
        return (await conn.execute(select(db.gesprek_berichten.c.inhoud).where(
            db.gesprek_berichten.c.id == bericht_id))).scalar()


async def test_verwijderen_schoont_de_gesprekken_op(client):
    """D8.2 (plan fase 4, 4a): na verwijderen staat de tekst van het document niet meer in de bewaarde berichten, ook niet
    in een gesprek waarvan het al was losgemaakt; per gesprek staat er een opdracht voor graph-qa."""
    from app import documenten_store

    await _gesprek("g1", "gebruiker-b")
    await _gesprek("g2", "gebruiker-b")
    await _gesprek("g3", "gebruiker-b")
    memo = await klaar(client)
    d = memo["id"]
    for g in ("g1", "g2"):
        await client.put(f"/v1/documenten/{d}/gesprekken/{g}", headers=B)
    await client.delete(f"/v1/documenten/{d}/gesprekken/g2", headers=B)  # losgemaakt, maar Lex las het daar al
    vraag = await _bericht("g1", "user", {"tekst": "Wat zegt mijn memo over uitstel?"})
    antwoord = await _bericht("g1", "assistant", {
        "tekst": f"Je memo zegt (doc:{d}:p1):\n\n\"Geheime regel over uitstel.\"\n\nArtikel 25 regelt het uitstel zelf.",
        "bronnen": [{"brontype": "document", "uri": f"doc:{d}:p1", "label": "memo, p. 1", "start": 0, "eind": 20},
                    {"brontype": "wettekst", "uri": "urn:bwb:BWBR0004770:artikel:25", "label": "Artikel 25"},
                    {"brontype": "document", "uri": f"doc:{d}:p2", "label": "memo, p. 2"}],
        "grounding": {"niveau": "onbepaald", "onbevestigd": ["afgelezen van het beeld van p. 1: 500 euro"],
                      "niet_letterlijk": []}})
    elders = await _bericht("g2", "assistant", {"tekst": f"Volgens doc:{d} geldt een termijn van zes weken."})
    ander = await _bericht("g3", "assistant", {"tekst": "Artikel 9 geeft de termijn.", "bronnen": []})
    voor_ander = await _inhoud(ander)

    assert (await client.delete(f"/v1/documenten/{d}", headers=B)).status_code == 200
    a = await _inhoud(antwoord)
    assert "Geheime regel" not in a["tekst"] and "Artikel 25 regelt het uitstel zelf." in a["tekst"]
    assert a["bronnen"][0] == {"brontype": "document", "uri": f"doc:{d}", "label": "Verwijderd document",
                               "verwijderd_op": a["bronnen"][0]["verwijderd_op"]}
    # Eén grafsteen per document, ook als het antwoord twee pagina's ervan noemde.
    assert [b["uri"] for b in a["bronnen"]] == [f"doc:{d}", "urn:bwb:BWBR0004770:artikel:25"]
    assert a["grounding"]["onbevestigd"] == [] and a["grounding"]["niveau"] == "onbepaald"
    assert "zes weken" not in (await _inhoud(elders))["tekst"]
    assert await _inhoud(vraag) == {"tekst": "Wat zegt mijn memo over uitstel?"}
    assert await _inhoud(ander) == voor_ander
    opdrachten = await documenten_store.open_opschoning()
    assert sorted(o["gesprek_id"] for o in opdrachten) == ["g1", "g2"]
    verwijderd = [r for r in await audit_rijen() if r["actie"] == "verwijderd"][-1]
    assert verwijderd["details"]["opgeschoond"] == {"gesprekken": 2, "berichten": 2}
    # Afmelden is eenmalig en zonder inhoud in de audit.
    klaar_ = await documenten_store.opschoning_klaar(opdrachten[0]["id"], {"checkpoints": 3, "events": 2})
    assert klaar_["telling"] == {"checkpoints": 3, "events": 2}
    assert (await documenten_store.opschoning_klaar(opdrachten[0]["id"], {"checkpoints": 9}))["telling"]["checkpoints"] == 3
    assert len(await documenten_store.open_opschoning()) == 1
    assert [r["actie"] for r in await audit_rijen()].count("opgeschoond") == 1
    # Een telling noemt plekken, geen auditvelden: ook een sleutel als `gesprek_id` of `reden` is een aantal, en
    # botst niet met de velden van de auditregel (was een TypeError, dus een 500).
    tweede = (await documenten_store.open_opschoning())[0]
    await documenten_store.opschoning_klaar(tweede["id"], {"gesprek_id": 1, "reden": 2})
    rij = [r for r in await audit_rijen() if r["actie"] == "opgeschoond"][-1]
    assert rij["details"]["gesprek_id"] == tweede["gesprek_id"] and rij["reden"] == ""
    assert rij["details"]["telling"] == {"gesprek_id": 1, "reden": 2}


async def test_de_opschoonroutes_zijn_alleen_voor_graph_qa(monkeypatch):
    agent = {"Authorization": "Bearer agent-token"}
    webapp = {"Authorization": "Bearer webapp-token", "X-User-Id": "gebruiker-b"}
    async with api_client(monkeypatch, env={"WETSANALYSE_API_TOKENS": "graph-qa:agent-token,frontend:webapp-token",
                                            "DOCUMENTEN": "true"}, gebruikers=("gebruiker-b",)) as ac:
        r = await ac.get("/v1/opschoning/documenten", headers=agent)
        assert r.status_code == 200 and r.json() == {"opdrachten": []}
        assert (await ac.get("/v1/opschoning/documenten", headers=webapp)).status_code == 403
        assert (await ac.post("/v1/opschoning/documenten/1/klaar", headers=webapp, json={})).status_code == 403
        assert (await ac.post("/v1/opschoning/documenten/1/klaar", headers=agent, json={})).status_code == 404
        assert (await ac.post("/v1/opschoning/documenten/1/klaar", headers=agent,
                              json={"tekst": "geheim"})).status_code == 422


async def test_een_geweigerd_document_koppel_je_niet(client):
    await _gesprek("g1", "gebruiker-b")
    scan = await klaar(client, lege_pdf())
    assert (await client.put(f"/v1/documenten/{scan['id']}/gesprekken/g1", headers=B)).status_code == 409


# --- verwijderen (D8) ---------------------------------------------------------------------------------------------

async def test_verwijderen_laat_een_grafsteen_en_geen_inhoud(client):
    await _gesprek("g1", "gebruiker-b")
    doc = await klaar(client)
    await client.put(f"/v1/documenten/{doc['id']}/gesprekken/g1", headers=B)
    r = await client.delete(f"/v1/documenten/{doc['id']}", headers=B)
    assert r.status_code == 200 and r.json()["status"] == "verwijderd" and r.json()["verwijderd_door"] == "gebruiker-b"
    for tabel in ("document_bestanden", "document_paginas", "document_chunks", "document_gebruik"):
        assert await tel(tabel, document_id=doc["id"]) == 0, tabel
    grafsteen = (await client.get(f"/v1/documenten/{doc['id']}", headers=B)).json()
    assert (grafsteen["status"], grafsteen["sha256"], grafsteen["paginas"]) == ("verwijderd", doc["sha256"], 2)
    assert (await client.get("/v1/documenten", headers=B)).json() == []
    assert [d["id"] for d in (await client.get("/v1/documenten?met_verwijderd=true", headers=B)).json()] == [doc["id"]]
    assert (await client.get(f"/v1/documenten/{doc['id']}/paginas", headers=B)).status_code == 409
    assert (await client.get("/v1/documenten/zoek", params={"q": "uitstel"}, headers=B)).json()["treffers"] == []
    # Nog eens verwijderen geeft de grafsteen, zonder tweede auditregel.
    assert (await client.delete(f"/v1/documenten/{doc['id']}", headers=B)).status_code == 200
    assert [a["actie"] for a in await audit_rijen()].count("verwijderd") == 1


async def test_de_audit_groeit_alleen_aan_en_draagt_geen_tekst(client):
    doc = await klaar(client)
    voor = await audit_rijen()
    await client.delete(f"/v1/documenten/{doc['id']}", headers=B)
    na = await audit_rijen()
    assert na[:len(voor)] == voor and len(na) == len(voor) + 1
    assert "uitstel" not in repr(na)
    # Geen schrijfpad wijzigt of wist een auditregel.
    bron = Path(__file__).resolve().parents[1].joinpath("app", "documenten_store.py").read_text("utf-8")
    assert not re.search(r"(update|delete)\(db\.document_audit", bron)


async def test_het_origineel_komt_als_bijlage(client):
    doc = await klaar(client, naam="Notitie ëén.pdf")
    r = await client.get(f"/v1/documenten/{doc['id']}/bestand", headers=B)
    assert r.status_code == 200 and r.content == MEMO
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"] == 'attachment; filename="Notitie __n.pdf"'
    assert r.headers["x-content-type-options"] == "nosniff"


# --- bewaren (K7) -------------------------------------------------------------------------------------------------

async def test_de_bewaartaak_verwijdert_wat_verlopen_is_en_weigert_wat_hangt(client):
    from app import db, documenten_store as store

    verlopen = await klaar(client)
    blijft = await klaar(client, maak_pdf(["Een recent document met tekst."]))
    nu = db.utcnow()
    async with db.get_engine().begin() as conn:
        await conn.execute(update(db.documenten).where(db.documenten.c.id == verlopen["id"])
                           .values(verloopt_op=nu - timedelta(days=1)))
        await conn.execute(db.documenten.insert().values(
            id="hangt", scope="gebruiker", eigenaar="gebruiker-b", titel="h", bestandsnaam="h.pdf",
            mimetype="application/pdf", grootte=1, sha256="0" * 64, paginas=0, tokens_geschat=0, status="verwerken",
            weigerreden="", extractor_versie="", virusscan="", geupload_op=nu - timedelta(hours=1),
            bijgewerkt_op=nu - timedelta(hours=1), laatst_gebruikt_op=nu, verloopt_op=nu + timedelta(days=90)))
    uit = await store.ruim_op()
    assert uit == {"verlopen": [verlopen["id"]], "vastgelopen": ["hangt"]}
    assert (await client.get(f"/v1/documenten/{verlopen['id']}", headers=B)).json()["status"] == "verwijderd"
    assert (await client.get(f"/v1/documenten/{blijft['id']}", headers=B)).json()["status"] == "klaar"
    hangt = (await client.get("/v1/documenten/hangt", headers=B)).json()
    assert hangt["status"] == "geweigerd" and "onderbroken" in hangt["weigerreden"]
    rij = next(a for a in await audit_rijen() if a["actie"] == "verlopen")
    assert (rij["actor"], rij["rol"], rij["reden"]) == ("systeem", "systeem", "bewaartermijn")
    assert await store.ruim_op() == {"verlopen": [], "vastgelopen": []}


async def test_lezen_schuift_de_vervaldatum_op(client):
    from app import db

    doc = await klaar(client)
    async with db.get_engine().begin() as conn:
        await conn.execute(update(db.documenten).where(db.documenten.c.id == doc["id"])
                           .values(verloopt_op=db.utcnow() + timedelta(days=1)))
    await client.get(f"/v1/documenten/{doc['id']}/paginas", headers=B)
    from datetime import datetime, timezone
    na = datetime.fromisoformat((await client.get(f"/v1/documenten/{doc['id']}", headers=B)).json()["verloopt_op"])
    assert na - datetime.now(timezone.utc) > timedelta(days=89)


async def test_de_lus_overleeft_een_fout(monkeypatch):
    import asyncio

    from app import documenten_store as store

    rondes = []

    async def ruim_op():
        rondes.append(1)
        if len(rondes) == 1:
            raise RuntimeError("database weg")
        raise asyncio.CancelledError

    monkeypatch.setattr(store, "ruim_op", ruim_op)
    with pytest.raises(asyncio.CancelledError):
        await store.lus(0)
    assert len(rondes) == 2


# --- de beheerder: alleen metadata (K9) ---------------------------------------------------------------------------

async def test_de_beheerder_ziet_metadata_en_verwijdert_met_reden(client):
    doc = await klaar(client)
    await klaar(client, maak_pdf(["Nog een document."]))
    await klaar(client, wie=C)
    lijst = (await client.get("/v1/admin/documenten", headers=_ADMIN)).json()
    assert len(lijst["documenten"]) == 3
    assert {e["eigenaar"]: e["aantal"] for e in lijst["per_eigenaar"]} == {"gebruiker-b": 2, "gebruiker-c": 1}
    assert "tekst" not in repr(lijst) and "uitstel" not in repr(lijst)
    alleen_c = (await client.get("/v1/admin/documenten?eigenaar=gebruiker-c", headers=_ADMIN)).json()
    assert [d["eigenaar"] for d in alleen_c["documenten"]] == ["gebruiker-c"]
    # Verwijderen vraagt een beheerder met 2FA en een reden.
    assert (await client.delete(f"/v1/admin/documenten/{doc['id']}?reden=test", headers={**_ADMIN, **B})).status_code == 403
    assert (await client.delete(f"/v1/admin/documenten/{doc['id']}", headers={**_ADMIN, **A})).status_code == 422
    r = await client.delete(f"/v1/admin/documenten/{doc['id']}?reden=op verzoek", headers={**_ADMIN, **A})
    assert r.status_code == 200 and r.json()["status"] == "verwijderd"
    assert (await client.delete("/v1/admin/documenten/onbekend?reden=weg", headers={**_ADMIN, **A})).status_code == 404
    r = await client.delete("/v1/admin/documenten?eigenaar=gebruiker-b&reden=vertrek", headers={**_ADMIN, **A})
    assert r.status_code == 200 and len(r.json()["verwijderd"]) == 1
    assert await tel("document_paginas") == await tel("document_paginas", document_id=alleen_c["documenten"][0]["id"])
    audit = (await client.get("/v1/admin/documenten/audit?actie=verwijderd", headers=_ADMIN)).json()
    assert [(a["actor"], a["rol"], a["reden"]) for a in audit] == [("gebruiker-a", "beheerder", "vertrek"),
                                                                   ("gebruiker-a", "beheerder", "op verzoek")]
    per_doc = (await client.get(f"/v1/admin/documenten/audit?document_id={doc['id']}&eigenaar=gebruiker-b",
                                headers=_ADMIN)).json()
    assert [a["actie"] for a in per_doc] == ["verwijderd", "verwerkt", "geupload"]
    status = (await client.get("/v1/admin/documenten?status=verwijderd", headers=_ADMIN)).json()["documenten"]
    assert len(status) == 2


async def test_de_instellingen(client):
    r = (await client.get("/v1/admin/documenten/instellingen", headers=_ADMIN)).json()
    assert r["beleid"] == r["standaard"] and r["maximum"]["max_mb"] == 50
    assert (await client.put("/v1/admin/documenten/instellingen", json={"max_mb": 0},
                             headers={**_ADMIN, **A})).status_code == 422
    assert (await client.put("/v1/admin/documenten/instellingen", json={"onbekend": 1},
                             headers={**_ADMIN, **A})).status_code == 422
    assert (await client.put("/v1/admin/documenten/instellingen", json={"bewaardagen": 30},
                             headers={**_ADMIN, **B})).status_code == 403
    assert (await zet_beleid(client, bewaardagen=30))["bewaardagen"] == 30
    assert (await zet_beleid(client, max_mb=5)) == {**r["standaard"], "bewaardagen": 30, "max_mb": 5}
    rij = (await audit_rijen())[-1]
    assert rij["actie"] == "beleid" and rij["details"]["oud"]["max_mb"] == 20 and rij["details"]["nieuw"]["max_mb"] == 5


async def test_zet_beleid_buiten_de_grenzen():
    from fastapi import HTTPException

    from app import documenten_store as store

    with pytest.raises(HTTPException) as fout:
        await store.zet_beleid({"onbekend": 3}, "x")
    assert fout.value.status_code == 422


# --- de verwerking zelf -------------------------------------------------------------------------------------------

async def test_een_fout_in_de_verwerking_wordt_een_weigering(client, monkeypatch):
    from app import documenten_store as store

    def kapot(*_a, **_k):
        raise RuntimeError("stuk")

    monkeypatch.setattr(store, "_extraheer_in_proces", kapot)
    doc = await klaar(client)
    assert doc["status"] == "geweigerd" and "mislukt" in doc["weigerreden"]


async def test_een_verwijderd_document_wordt_niet_meer_verwerkt(client, monkeypatch):
    from app import documenten_store as store

    echt = store._extraheer_in_proces

    async def verwijder_tussendoor(doc_id):
        await store.verwijder(doc_id, "gebruiker-b", eigenaar="gebruiker-b")

    def extraheer(inhoud, timeout, max_paginas=None):
        return echt(inhoud, timeout, max_paginas)

    monkeypatch.setattr(store, "_extraheer_in_proces", extraheer)
    r = await upload(client)
    doc_id = r.json()["id"]
    await verwijder_tussendoor(doc_id)
    await store.verwerk(doc_id)  # status is verwijderd: er gebeurt niets
    assert (await client.get(f"/v1/documenten/{doc_id}", headers=B)).json()["status"] == "verwijderd"
    assert await tel("document_paginas", document_id=doc_id) == 0


def test_de_extractie_in_een_eigen_proces_met_een_tijdgrens(monkeypatch):
    from app import documenten_store as store

    uit = store._extraheer_in_proces(MEMO, 60)
    assert len(uit["paginas"]) == 2 and uit["versleuteld"] is False
    assert store._extraheer_in_proces(b"%PDF-rommel", 60) == {"fout": "onleesbaar"}
    assert store._extraheer_in_proces(MEMO, 0.0001) == {"fout": "tijd"}

    class Uit:
        def __init__(self, returncode, stdout):
            self.returncode, self.stdout = returncode, stdout

    for antwoord, verwacht in ((Uit(1, b""), "onleesbaar"), (Uit(0, b"geen json"), "onleesbaar"),
                               (Uit(0, b"[1]"), "onleesbaar")):
        monkeypatch.setattr(store.subprocess, "run", lambda *a, _u=antwoord, **k: _u)
        assert store._extraheer_in_proces(MEMO, 60) == {"fout": verwacht}


def test_het_script_zelf(monkeypatch, capsys):
    import sys

    from app import documenten_extractie as ex

    assert ex.normaliseer("a\r\nb\rc\x00d\ud800e") == "a\nb\ncd�e"
    assert ex.normaliseer("é") == "é"
    monkeypatch.setattr(sys, "stdin", type("S", (), {"buffer": io.BytesIO(MEMO)})())
    monkeypatch.setattr(ex, "_begrens", lambda: None)
    assert ex.main() == 0
    assert '"paginas"' in capsys.readouterr().out
    monkeypatch.setattr(ex, "extraheer", lambda _d: 1 / 0)
    monkeypatch.setattr(sys, "stdin", type("S", (), {"buffer": io.BytesIO(b"x")})())
    ex.main()
    assert capsys.readouterr().out == '{"fout": "onleesbaar"}'


def test_beoordelen():
    from app.documenten_store import beoordeel

    assert beoordeel({"fout": "versleuteld"}, 300) == "versleuteld"
    assert beoordeel({"fout": "iets anders"}, 300) == "onleesbaar"
    assert beoordeel({"paginas": []}, 300) == "onleesbaar"
    assert beoordeel({"paginas": [1]}, 300) == "onleesbaar"
    assert beoordeel({"paginas": ["Een pagina met genoeg tekst."]}, 300) is None
    # Een schutblad mag; de helft leeg is een scan.
    assert beoordeel({"paginas": ["", "Een pagina met tekst.", "Nog een met tekst."]}, 300) is None
    assert beoordeel({"paginas": ["", "", "Een pagina met tekst."]}, 300) == "scan"


def test_masker_en_chunks():
    from app.documenten_store import CHUNK_TEKENS, chunks, masker

    assert masker(["a\nb", "a\nc"]) == [[], []]  # minder dan drie pagina's: geen masker
    paginas = [f"Kop\nInhoud {n}\nPagina {n}" for n in range(1, 5)]
    m = masker(paginas)
    assert all([p[s:e] for s, e in spans] == ["Kop", f"Pagina {n}"] for n, (p, spans) in enumerate(zip(paginas, m, strict=True), 1))
    assert chunks(paginas[0], m[0]) == [(3, 13)]
    # B5 (proef op acceptatie 1 dec 2026): PDFium zet de voetregel soms direct onder de kop. Een korte tweede regel
    # met een paginateller is dan ook een voetregel; een tweede regel zonder teller niet.
    onder_kop = [f"Kop\nVersie 2026-11 · pagina {n}\nOver artikel {n * 3 + 7}\nNog een regel" for n in range(1, 5)]
    assert all([p[s:e] for s, e in spans] == ["Kop", f"Versie 2026-11 · pagina {n}", "Nog een regel"]
               for n, (p, spans) in enumerate(zip(onder_kop, masker(onder_kop), strict=True), 1))
    zonder_teller = [f"Kop\nVaste tweede regel\nArtikel {n * 3 + 7} hier\nSlot {'abcd'[n - 1]}" for n in range(1, 5)]
    assert all([p[s:e] for s, e in spans] == ["Kop"] for p, spans in zip(zonder_teller, masker(zonder_teller), strict=True))
    lang = ("Een zin met woorden. " * 200).strip()
    stukken = chunks(lang, [])
    assert all(e - s <= CHUNK_TEKENS for s, e in stukken)
    assert "".join(lang[s:e] for s, e in stukken) == lang
    zonder_grens = "x" * (CHUNK_TEKENS * 2 + 5)
    assert chunks(zonder_grens, []) == [(0, CHUNK_TEKENS), (CHUNK_TEKENS, 2 * CHUNK_TEKENS),
                                        (2 * CHUNK_TEKENS, 2 * CHUNK_TEKENS + 5)]
    assert chunks("   \n  ", []) == []


def test_de_extractie_is_begrensd_op_paginas_en_tekst(monkeypatch):
    """Review 1 dec 2026: de uitvoer van de extractie was niet begrensd; een kleine PDF met veel gecomprimeerde tekst
    kon de api laten omvallen. Het maximum aantal pagina's geldt nu vóór het lezen, de tekst tijdens het lezen."""
    from app import documenten_extractie as ex
    from app import documenten_store as store

    drie = maak_pdf(["Een pagina met genoeg tekst."] * 3)
    assert ex.extraheer(drie, 2) == {"fout": "te_veel_paginas", "paginas": 3}
    assert len(ex.extraheer(drie, 3)["paginas"]) == 3
    assert store._extraheer_in_proces(drie, 60, 2) == {"fout": "te_veel_paginas", "paginas": 3}
    assert store.beoordeel({"fout": "te_veel_paginas", "paginas": 3}, 2) == "Dit document heeft 3 pagina's; het maximum is 2."
    monkeypatch.setattr(ex, "MAX_TEKENS_TOTAAL", 40)
    assert ex.extraheer(drie) == {"fout": "te_veel_tekst"}
    assert store.beoordeel({"fout": "te_veel_tekst"}, 300) == "te_veel_tekst"
    assert ex.GEHEUGEN_BYTES <= 512 * 1024 * 1024


def test_de_extractie_herkent_versleuteling_in_het_proces_zelf():
    from reportlab.lib import pdfencrypt

    from app.documenten_extractie import extraheer

    assert extraheer(maak_pdf(["Geheim."], encrypt="wachtwoord")) == {"fout": "versleuteld"}
    eigenaar = pdfencrypt.StandardEncryption("", ownerPassword="eigenaar")
    assert extraheer(maak_pdf(["Geheim."], encrypt=eigenaar)) == {"fout": "versleuteld"}
    assert extraheer(b"%PDF-rommel") == {"fout": "onleesbaar"}


def test_het_proces_begrenst_zichzelf(monkeypatch):
    import sys
    import types

    from app import documenten_extractie as ex

    gezet = []
    nep = types.SimpleNamespace(RLIMIT_AS=1, RLIMIT_CPU=2, setrlimit=lambda soort, grens: gezet.append((soort, grens)))
    monkeypatch.setitem(sys.modules, "resource", nep)
    ex._begrens()
    assert gezet == [(1, (ex.GEHEUGEN_BYTES, ex.GEHEUGEN_BYTES)), (2, (ex.CPU_SECONDEN, ex.CPU_SECONDEN))]
    monkeypatch.setitem(sys.modules, "resource", None)  # zoals op Windows: geen `resource`
    ex._begrens()
    assert len(gezet) == 2


# --- review 1 dec 2026 ----------------------------------------------------------------------------------------------

async def test_koppelen_neemt_eerst_het_slot_van_de_eigenaar(client, monkeypatch):
    """Het maximum per gesprek telt onder het slot van de eigenaar: met alleen het slot op de documentrij kwamen twee
    gelijktijdige koppelingen van verschillende documenten er allebei door."""
    from app import documenten_store as store

    await _gesprek("g1", "gebruiker-b")
    memo = await klaar(client)
    volgorde: list[str] = []
    echt_slot, echt_leesbaar = store._slot_eigenaar, store._leesbaar

    async def slot(conn, eigenaar):
        volgorde.append(f"slot:{eigenaar}")
        await echt_slot(conn, eigenaar)

    async def leesbaar(conn, document_id, gebruiker, *, slot=False):
        volgorde.append("document")
        return await echt_leesbaar(conn, document_id, gebruiker, slot=slot)

    monkeypatch.setattr(store, "_slot_eigenaar", slot)
    monkeypatch.setattr(store, "_leesbaar", leesbaar)
    r = await client.put(f"/v1/documenten/{memo['id']}/gesprekken/g1", headers=B)
    assert r.status_code == 200
    assert volgorde[0] == "slot:gebruiker-b" and "document" in volgorde[1:]


async def test_een_gelijktijdige_upload_zonder_actief_document_is_een_melding(client, monkeypatch):
    """Botst een upload op de unieke index terwijl er geen actief document meer is, dan 409 met een melding, geen 500."""
    from sqlalchemy.exc import IntegrityError

    from app import documenten_store as store

    async def botsing(conn, eigenaar):
        # De eerste stap in de transactie van `ontvang`: zo valt de botsing binnen de afhandeling, en de route ervoor
        # (die het beleid al las) blijft gewoon werken.
        raise IntegrityError("INSERT", {}, Exception("unieke index"))

    monkeypatch.setattr(store, "_slot_eigenaar", botsing)
    r = await upload(client)
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "gelijktijdig" and r.json()["detail"]["melding"]


def test_de_grens_voor_vastgelopen_ligt_ruim_boven_de_extractietijd():
    from app import documenten_store as store

    assert store.vastgelopen_grens(120) == 900
    assert store.vastgelopen_grens(900) == 2760
    assert all(store.vastgelopen_grens(t) > t for t in (1, 120, 300, 900, 3600))
