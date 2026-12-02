"""De tekstlaag van een geüploade PDF, per pagina (ADR-019 D6.4). Draait als **eigen proces**.

Een PDF-parser op onvertrouwde invoer is aanvalsoppervlak. Daarom leest de api een upload nooit in zijn eigen proces:
`documenten_store.verwerk` start dit bestand als script (`python -I <pad>`), geeft de bytes op stdin en leest één
JSON-object van stdout. Het proces zet zelf een geheugen- en CPU-grens (Linux), en de api een tijdgrens.

Bewust zonder imports uit `app`: alleen de standaardbibliotheek en `pypdfium2` (BSD-3/Apache-2.0). Het resultaat:

    {"paginas": ["tekst van p. 1", …], "beelden": [[{"vak": [x0, y0, x1, y1], "px": [b, h]}, …], …],
     "versleuteld": false, "titel": "…" | null}
    of {"fout": "versleuteld" | "onleesbaar" | "te_veel_tekst"} of {"fout": "te_veel_paginas", "paginas": <aantal>}

Het eerste argument is het maximum aantal pagina's: een document met meer wordt geweigerd vóór er tekst wordt gelezen.

**Tweede stand: het beeld van één pagina** (`beeld <pagina> <max_px>`, ADR-019 fase 6): het script rendert die pagina met
PDFium, de langste zijde hoogstens `max_px` pixels, en schrijft een PNG naar stdout (exitcode 0). Een fout is exitcode 2
zonder uitvoer. Zo blijft ook het renderen van een onvertrouwde PDF buiten het proces van de api, met dezelfde grenzen.

`beelden` zegt per pagina welke afbeeldingen erop staan (het vak als deel van de pagina, van linksboven, en de maat in
pixels), zodat Lex weet dat er iets op de pagina staat wat de tekstlaag niet draagt. Een kleine afbeelding (een logo, een
opsommingsteken) telt niet (`MIN_DEEL`, `MIN_PX`), en per pagina hoogstens `MAX_BEELDEN`. Een fout bij het lezen van de
afbeeldingen maakt de pagina niet onleesbaar: dan staat er `null` (onbekend).

`titel` is het veld *Title* uit de metadata van de PDF, genormaliseerd zoals de tekst; of hij bruikbaar is, beslist de
api (`documenten_store.metadata_titel`).

**De tekst is canoniek** (D5): daartegen toetst de grounding. Hij wordt alleen genormaliseerd op een gedocumenteerde
manier (`normaliseer`): regeleinden naar `\\n`, NFC, en tekens die Postgres of UTF-8 niet dragen (NUL, losse surrogaten)
vervangen. Kop- en voetregels worden niet weggeknipt maar later gemaskeerd (`documenten_store.masker`), zodat offsets
in de tekst blijven kloppen.
"""
from __future__ import annotations

import json
import sys
import unicodedata

#: Verandert de tekst die dit script oplevert, dan verandert deze versie; ze staat bij elk document.
VERSIE = "pypdfium2-2"

#: De grenzen van het proces zelf (alleen waar `resource` bestaat, dus niet op Windows).
#: Ruim onder het geheugen van de api-container (1 GiB): een kind dat zijn grens haalt, mag de api niet meenemen.
GEHEUGEN_BYTES = 512 * 1024 * 1024
CPU_SECONDEN = 120
#: Zoveel tekst levert één document hoogstens op (±1M tokens). Een kleine PDF met gecomprimeerde, herhaalde tekst kan
#: anders honderden MB tekst opleveren, die de api daarna helemaal inleest (review 1 dec 2026).
MAX_TEKENS_TOTAAL = 4_000_000
#: De titel uit de metadata is hoogstens zo lang (zoals een titel bij de upload).
MAX_TITEL = 300
#: Een afbeelding telt pas als ze zoveel van de pagina beslaat (een logo of opsommingsteken telt niet) …
MIN_DEEL = 0.01
#: … en minstens zo groot is in pixels (langste zijde).
MIN_PX = 32
#: Zoveel afbeeldingen per pagina hoogstens.
MAX_BEELDEN = 50


def normaliseer(tekst: str) -> str:
    """De enige bewerking op de tekstlaag: `\\r\\n` en `\\r` worden `\\n`, NUL valt weg (Postgres-tekst draagt hem
    niet), een losse surrogaat wordt U+FFFD, en daarna NFC."""
    tekst = tekst.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    # Als escape: het letterlijke teken U+FFFD in de broncode leest Sonar als een coderingsfout.
    tekst = "".join("\ufffd" if 0xD800 <= ord(c) <= 0xDFFF else c for c in tekst)
    return unicodedata.normalize("NFC", tekst)


def extraheer(data: bytes, max_paginas: int | None = None) -> dict:
    """De tekst per pagina, of de reden waarom niet. Leest alleen; schrijft niets. Begrensd op `max_paginas` (vooraf)
    en op `MAX_TEKENS_TOTAAL` (tijdens het lezen)."""
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        # Een PDF met een gebruikerswachtwoord opent niet. PDFium zegt dat in de foutmelding.
        return {"fout": "versleuteld" if "password" in str(exc).lower() else "onleesbaar"}
    try:
        # Ook een PDF die zonder wachtwoord opent, kan versleuteld zijn (alleen een eigenaarswachtwoord). D6 weigert
        # elke versleutelde PDF: -1 betekent geen beveiliging.
        if pdfium.raw.FPDF_GetSecurityHandlerRevision(pdf.raw) != -1:
            return {"fout": "versleuteld"}
        if max_paginas is not None and len(pdf) > max_paginas:
            return {"fout": "te_veel_paginas", "paginas": len(pdf)}
        paginas, beelden, tekens = [], [], 0
        for i in range(len(pdf)):
            pagina = pdf[i]
            tekstpagina = pagina.get_textpage()
            try:
                tekst = normaliseer(tekstpagina.get_text_range())
                beelden.append(_beelden(pagina))
            finally:
                tekstpagina.close()
                pagina.close()
            tekens += len(tekst)
            if tekens > MAX_TEKENS_TOTAAL:
                return {"fout": "te_veel_tekst"}
            paginas.append(tekst)
        return {"paginas": paginas, "beelden": beelden, "versleuteld": False, "titel": _titel(pdf)}
    finally:
        pdf.close()


def _beelden(pagina) -> list[dict] | None:
    """De afbeeldingen op een pagina die iets dragen: het vak als deel van de pagina (x0, y0, x1, y1, van linksboven,
    afgerond op drie decimalen) en de maat in pixels. Ook binnen een formulier-XObject. None als het lezen faalt."""
    try:
        import pypdfium2.raw as pdfium_c

        breedte, hoogte = pagina.get_size()
        if breedte <= 0 or hoogte <= 0:
            return []
        uit = []
        for obj in pagina.get_objects(filter=(pdfium_c.FPDF_PAGEOBJ_IMAGE,), max_depth=5):
            links, onder, rechts, boven = obj.get_bounds()
            vak = [max(0.0, min(1.0, links / breedte)), max(0.0, min(1.0, 1 - boven / hoogte)),
                   max(0.0, min(1.0, rechts / breedte)), max(0.0, min(1.0, 1 - onder / hoogte))]
            px = [int(v) for v in obj.get_px_size()]
            if (vak[2] - vak[0]) * (vak[3] - vak[1]) < MIN_DEEL or max(px) < MIN_PX:
                continue
            uit.append({"vak": [round(v, 3) for v in vak], "px": px})
            if len(uit) >= MAX_BEELDEN:
                break
        return uit
    except Exception:  # noqa: BLE001 – de afbeeldingen zijn een signaal, geen voorwaarde
        return None


def _titel(pdf) -> str | None:
    """Het veld *Title* uit de metadata, of None. Een fout in de metadata maakt het document niet onleesbaar."""
    try:
        titel = normaliseer(str(pdf.get_metadata_value("Title") or "")).strip()
    except Exception:  # noqa: BLE001 – metadata is een hulpmiddel, geen voorwaarde
        return None
    return titel[:MAX_TITEL] or None


#: De langste zijde van een paginabeeld hoogstens (pixels): wat het model zonder verkleinen leest.
MAX_BEELD_PX = 1568


def beeld(data: bytes, pagina: int, max_px: int = MAX_BEELD_PX) -> bytes:
    """Pagina `pagina` (1-geïndexeerd) als PNG, de langste zijde hoogstens `max_px`. ValueError bij een pagina die er niet
    is of een versleutelde PDF."""
    import io

    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(data)
    try:
        if pdfium.raw.FPDF_GetSecurityHandlerRevision(pdf.raw) != -1:
            raise ValueError("versleuteld")
        if not 1 <= pagina <= len(pdf):
            raise ValueError("pagina")
        p = pdf[pagina - 1]
        try:
            breedte, hoogte = p.get_size()
            schaal = max(0.1, min(4.0, max_px / max(breedte, hoogte, 1)))
            bitmap = p.render(scale=schaal, draw_annots=False, may_draw_forms=False)
            buf = io.BytesIO()
            bitmap.to_pil().convert("RGB").save(buf, format="PNG", optimize=True)
            return buf.getvalue()
        finally:
            p.close()
    finally:
        pdf.close()


def _begrens() -> None:
    try:
        import resource
    except ImportError:  # Windows: de tijdgrens van de api blijft
        return
    resource.setrlimit(resource.RLIMIT_AS, (GEHEUGEN_BYTES, GEHEUGEN_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDEN, CPU_SECONDEN))


def main() -> int:
    _begrens()
    data = sys.stdin.buffer.read()
    if len(sys.argv) > 1 and sys.argv[1] == "beeld":
        try:
            png = beeld(data, int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else MAX_BEELD_PX)
        except Exception:  # noqa: BLE001 – elke fout bij het renderen is "geen beeld"; de api toont geen stacktrace
            return 2
        sys.stdout.buffer.write(png)
        return 0
    try:
        max_paginas = int(sys.argv[1]) if len(sys.argv) > 1 else None
    except ValueError:
        max_paginas = None
    try:
        uit = extraheer(data, max_paginas)
    except Exception:  # noqa: BLE001 – elke fout in de parser is "onleesbaar"; de api toont geen stacktrace
        uit = {"fout": "onleesbaar"}
    sys.stdout.write(json.dumps(uit, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
