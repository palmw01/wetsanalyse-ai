"""De tekstlaag van een geüpload document: een PDF per pagina (ADR-019 D6.4), een tekstbestand in blokken (fase 4, 4c).
Draait als **eigen proces**.

Een PDF-parser op onvertrouwde invoer is aanvalsoppervlak. Daarom leest de api een upload nooit in zijn eigen proces:
`documenten_store.verwerk` start dit bestand als script (`python -I <pad>`), geeft de bytes op stdin en leest één
JSON-object van stdout. Het proces zet zelf een geheugen- en CPU-grens (Linux), en de api een tijdgrens.

Bewust zonder imports uit `app`: alleen de standaardbibliotheek en `pypdfium2` (BSD-3/Apache-2.0). Het resultaat:

    {"paginas": ["tekst van p. 1", …], "beelden": [[{"vak": [x0, y0, x1, y1], "px": [b, h]}, …], …],
     "versleuteld": false, "titel": "…" | null}
    of {"fout": "versleuteld" | "onleesbaar" | "te_veel_tekst" | "bijlagen"} of {"fout": "te_veel_paginas", "paginas": <aantal>}

Het eerste argument is het maximum aantal pagina's: een document met meer wordt geweigerd vóór er tekst wordt gelezen.

**Tweede stand: het beeld van één pagina** (`beeld <pagina> <max_px>`, ADR-019 fase 6): het script rendert die pagina met
PDFium, de langste zijde hoogstens `max_px` pixels, en schrijft een PNG naar stdout (exitcode 0). Een fout is exitcode 2
zonder uitvoer. Zo blijft ook het renderen van een onvertrouwde PDF buiten het proces van de api, met dezelfde grenzen.

`beelden` zegt per pagina welke afbeeldingen erop staan (het vak als deel van de pagina, van linksboven, en de maat in
pixels), zodat Lex weet dat er iets op de pagina staat wat de tekstlaag niet draagt. Een kleine afbeelding (een logo, een
opsommingsteken) telt niet (`MIN_DEEL`, `MIN_PX`), en per pagina hoogstens `MAX_BEELDEN`. Een fout bij het lezen van de
afbeeldingen maakt de pagina niet onleesbaar: dan staat er `null` (onbekend).

**Derde stand: een document zonder pagina's** (`tekst <soort>`, ADR-019 fase 4, 4c): TXT of Markdown, in **blokken**.
Het resultaat is `{"blokken": [{"tekst": "…", "soort": "kop" | "alinea" | "lijst" | "tabel" | "code"}, …], "titel": …}`
of `{"fout": "geen_utf8" | "leeg" | "te_veel_tekst"}`. Een blok is wat de vindplaats `doc:<id>:b<n>` aanwijst:

- TXT: een alinea tussen lege regels;
- Markdown: een kop (zonder de `#`), een alinea, een lijstitem (zonder het opsommingsteken), een citaatblok (zonder
  `>`), een codeblok (zonder de hekken) of een tabel (de cellen met ` | `, zonder de scheidingsregel). Binnen een blok
  vallen de nadruk (`**`, `__`) en de backticks weg, en een link wordt "tekst (url)": wat in het venster staat, is wat Lex
  leest en citeert (besluit gebruiker 2 dec 2026: Markdown als platte tekst).

- DOCX (4c-2, python-docx): een alinea (een kop als de stijl een kop of titel is, een lijstitem bij een nummering of
  lijststijl), en een tabel als één blok met per rij de cellen met ` | ` (een samengevoegde cel één keer). Vóór het lezen
  toetst `zip_fout` de zip: het aantal delen, de uitgepakte grootte en de verhouding per deel (zipbom), het hoofddeel, en
  geen `DOCTYPE` of `ENTITY` in een XML-deel (XXE; python-docx parseert bovendien met `resolve_entities=False`). Een
  fout is `{"fout": "zipbom" | "geen_docx" | "onleesbaar"}`.

De tekst van TXT en Markdown is UTF-8 (een BOM valt weg); alle tekst wordt genormaliseerd zoals een pagina.

`titel` is het veld *Title* uit de metadata van de PDF, genormaliseerd zoals de tekst; of hij bruikbaar is, beslist de
api (`documenten_store.metadata_titel`).

**De tekst is canoniek** (D5): daartegen toetst de grounding. Hij wordt alleen genormaliseerd op een gedocumenteerde
manier (`normaliseer`): regeleinden naar `\\n`, NFC, en tekens die Postgres of UTF-8 niet dragen (NUL, losse surrogaten)
vervangen. Kop- en voetregels worden niet weggeknipt maar later gemaskeerd (`documenten_store.masker`), zodat offsets
in de tekst blijven kloppen.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata

#: Verandert de tekst die dit script oplevert, dan verandert deze versie; ze staat bij elk document.
VERSIE = "pypdfium2-2"
#: De versie van de bloklezer voor documenten zonder pagina's (4c); ze staat bij elk document.
TEKSTVERSIE = "blokken-2"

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
#: Zoveel blokken heeft een document zonder pagina's hoogstens.
MAX_BLOKKEN = 20_000
#: De soorten documenten zonder pagina's die dit script leest.
TEKSTSOORTEN = ("txt", "md", "docx")
#: De grenzen van een DOCX vóór het lezen (een zipbom: weinig bytes, veel uitgepakt): zoveel delen, zoveel uitgepakt
#: samen, en een deel boven `ZIP_GROOT` mag niet meer dan `ZIP_VERHOUDING` keer zo groot uitpakken als het ingepakt is.
ZIP_MAX_DELEN = 2_000
ZIP_MAX_UITGEPAKT = 200 * 1024 * 1024
ZIP_GROOT = 1024 * 1024
ZIP_VERHOUDING = 100
#: Het contenttype van het hoofddeel van een Word-document in `[Content_Types].xml`.
DOCX_HOOFDDEEL = b"wordprocessingml.document.main+xml"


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
        # Een ingesloten bestand weigeren we: Lex leest alleen de tekst, en clamd pakt niet elke bijlage uit (ClamAV 1.4
        # vindt `/FlateDecode` na een geneste `/Params` niet; eindtest fase 4, 3 dec 2026, besluit gebruiker).
        if pdf.count_attachments():
            return {"fout": "bijlagen"}
        paginas, beelden, tekens = [], [], 0
        for i in range(len(pdf)):
            pagina = pdf[i]
            if _met_bijlage(pagina):
                pagina.close()
                return {"fout": "bijlagen"}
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


def _met_bijlage(pagina) -> bool:
    """Of de pagina een bestand als annotatie draagt (`FileAttachment`): ook dat is een ingesloten bestand."""
    import pypdfium2.raw as raw

    for i in range(raw.FPDFPage_GetAnnotCount(pagina.raw)):
        annot = raw.FPDFPage_GetAnnot(pagina.raw, i)
        try:
            if raw.FPDFAnnot_GetSubtype(annot) == raw.FPDF_ANNOT_FILEATTACHMENT:
                return True
        finally:
            raw.FPDFPage_CloseAnnot(annot)
    return False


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


# --- documenten zonder pagina's (fase 4, 4c) ----------------------------------------------------------------------

# Elke regex hieronder is lineair: geen twee kwantoren naast elkaar die dezelfde tekens kunnen nemen (Sonar python:S8786,
# ReDoS op een geüpload bestand). Wat een regex zo niet kan, zoals de witruimte rond een kop, doet de code eromheen.
_KOP = re.compile(r"^ {0,3}(#{1,6})[ \t](.*)$")
_LEGE_KOP = re.compile(r"^ {0,3}#{1,6}[ \t]*$")
_LIJST = re.compile(r"^ {0,3}(?:[-*+]|\d{1,9}[.)])[ \t](.*)$")
_HEK = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_LIJN = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_TABELCEL = re.compile(r"[ \t]*:?-{3,}:?[ \t]*")
_CITAAT = re.compile(r"^ {0,3}>[ \t]?(.*)$")
_AFBEELDING = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)(?:[ \t]+\"[^\"]*\")?\)")


def _inline(regel: str) -> str:
    """Een regel Markdown als platte tekst: nadruk en backticks weg, een link als "tekst (url)", een afbeelding als haar
    alt-tekst. Verder ongewijzigd: een los sterretje kan een vermenigvuldiging zijn."""
    regel = _AFBEELDING.sub(lambda m: m.group(1), regel)
    regel = _LINK.sub(lambda m: m.group(1) if m.group(1) == m.group(2) else f"{m.group(1)} ({m.group(2)})", regel)
    return regel.replace("**", "").replace("__", "").replace("`", "")


def _koptekst(rest: str) -> str:
    """De tekst van een kop zonder de witruimte eromheen en zonder de afsluitende hekjes (die alleen na witruimte
    afsluiten: "C#" blijft staan, net als een kop die alleen uit hekjes bestaat)."""
    tekst = rest.strip(" \t")
    zonder = tekst.rstrip("#")
    if zonder != tekst and zonder[-1:] in (" ", "\t"):
        tekst = zonder.rstrip(" \t")
    return tekst


def _is_tabelscheiding(regel: str) -> bool:
    """De scheidingsregel onder de kop van een tabel: cellen van ten minste drie streepjes, eventueel met een dubbele punt
    voor de uitlijning, tussen pipes (die aan begin en eind mogen ontbreken)."""
    regel = regel.strip(" \t")
    regel = regel[1:] if regel.startswith("|") else regel
    regel = regel[:-1] if regel.endswith("|") else regel
    return all(_TABELCEL.fullmatch(cel) for cel in regel.split("|"))


def _blok(soort: str, regels: list[str]) -> dict | None:
    tekst = "\n".join(r.rstrip() for r in regels).strip("\n")
    return {"tekst": tekst, "soort": soort} if tekst.strip() else None


def blokken_txt(tekst: str) -> list[dict]:
    """De alinea's van een tekstbestand: tekst tussen lege regels."""
    uit = [_blok("alinea", deel.split("\n")) for deel in re.split(r"\n[ \t]*\n", tekst)]
    return [b for b in uit if b]


def _cellen(regel: str) -> str:
    regel = regel.strip()
    regel = regel[1:] if regel.startswith("|") else regel
    regel = regel[:-1] if regel.endswith("|") and not regel.endswith("\\|") else regel
    return " | ".join(_inline(c.strip()) for c in regel.split("|"))


class _MdLezer:
    """Een eenvoudige lezer op regels, geen volledige CommonMark: wat hij niet herkent, is een alinea, en de tekst blijft
    dan zoals ze in het bestand staat. Elke regel gaat naar de eerste vorm die past (`regel`)."""

    def __init__(self) -> None:
        self.uit: list[dict] = []
        self.soort, self.hek = "", ""
        self.regels: list[str] = []

    def sluit(self) -> None:
        if self.regels and (b := _blok(self.soort, self.regels)):
            # Een citaatblok is een alinea: de soort is voor de weergave, en een citaat in Markdown is gewoon tekst.
            self.uit.append({**b, "soort": "alinea" if b["soort"] == "citaat" else b["soort"]})
        self.soort, self.regels = "", []

    def begin(self, soort: str, regels: list[str] | None = None) -> None:
        """Een nieuw blok van `soort`, tenzij het lopende blok al die soort heeft en mag doorlopen."""
        if self.soort != soort or soort in ("lijst", "kop"):
            self.sluit()
            self.soort = soort
        self.regels.extend(regels or [])

    def in_hek(self, regel: str) -> None:
        # Een sluitend hek: hetzelfde teken, minstens zo lang als het openende, en niets erachter (CommonMark).
        dicht = regel.strip()
        if len(dicht) >= len(self.hek) and set(dicht) == {self.hek[0]}:
            self.hek = ""
            self.sluit()
        else:
            self.regels.append(regel)

    def regel(self, regel: str) -> None:
        if self.hek:
            return self.in_hek(regel)
        if m := _HEK.match(regel):
            self.sluit()
            self.hek, self.soort = m.group(1), "code"
        elif not regel.strip() or _LIJN.match(regel) or _LEGE_KOP.match(regel):
            self.sluit()
        elif m := _KOP.match(regel):
            self.begin("kop", [_inline(_koptekst(m.group(2)))])
            self.sluit()
        elif regel.lstrip().startswith("|"):
            self.begin("tabel", [] if _is_tabelscheiding(regel) else [_cellen(regel)])
        elif m := _LIJST.match(regel):
            self.begin("lijst", [_inline(m.group(1).lstrip(" \t"))])
        elif m := _CITAAT.match(regel):
            self.begin("citaat", [_inline(m.group(1))])
        elif self.soort == "lijst":  # een vervolgregel van het lijstitem, ingesprongen of niet
            self.regels.append(_inline(regel.strip()))
        else:
            self.begin("alinea", [_inline(regel)])
        return None


def blokken_md(tekst: str) -> list[dict]:
    """De blokken van een Markdown-bestand (zie de moduletekst)."""
    lezer = _MdLezer()
    for regel in tekst.split("\n"):
        lezer.regel(regel)
    lezer.sluit()
    return lezer.uit


def zip_fout(data: bytes) -> str | None:
    """De reden om een DOCX niet te openen, of None: een zipbom, geen Word-document, of XML met een DTD."""
    import io
    import zipfile

    try:
        archief = zipfile.ZipFile(io.BytesIO(data))
        delen = archief.infolist()
    except (zipfile.BadZipFile, ValueError, OSError):
        return "geen_docx"
    if len(delen) > ZIP_MAX_DELEN or sum(d.file_size for d in delen) > ZIP_MAX_UITGEPAKT:
        return "zipbom"
    if any(d.file_size > ZIP_GROOT and d.file_size > ZIP_VERHOUDING * max(d.compress_size, 1) for d in delen):
        return "zipbom"
    namen = {d.filename for d in delen}
    if "word/document.xml" not in namen or "[Content_Types].xml" not in namen:
        return "geen_docx"
    try:
        if DOCX_HOOFDDEEL not in archief.read("[Content_Types].xml"):
            return "geen_docx"
        for d in delen:
            if d.filename.endswith((".xml", ".rels")) and re.search(rb"<!(DOCTYPE|ENTITY)", archief.read(d), re.I):
                return "onleesbaar"
    except (zipfile.BadZipFile, ValueError, OSError, RuntimeError):
        return "onleesbaar"
    return None


_KOPSTIJL = re.compile(r"^(heading|kop|title|titel)\b", re.I)
_LIJSTSTIJL = re.compile(r"^(list|lijst)", re.I)


def _docx_alinea(alinea) -> dict | None:
    tekst = normaliseer(alinea.text)
    if not tekst.strip():
        return None
    stijl = (alinea.style.name if alinea.style is not None else "") or ""
    eigen = alinea._p.pPr  # noqa: SLF001 – python-docx biedt de nummering niet als eigenschap
    genummerd = eigen is not None and eigen.numPr is not None
    soort = "kop" if _KOPSTIJL.match(stijl) else "lijst" if genummerd or _LIJSTSTIJL.match(stijl) else "alinea"
    return {"tekst": tekst.strip("\n"), "soort": soort}


def _docx_tabel(tabel) -> dict | None:
    rijen = []
    for rij in tabel.rows:
        cellen: list[str] = []
        vorige = None
        for cel in rij.cells:
            if cel._tc is vorige:  # noqa: SLF001 – een samengevoegde cel staat één keer in de rij
                continue
            vorige = cel._tc  # noqa: SLF001
            cellen.append(" ".join(normaliseer(cel.text).split()))
        if any(cellen):
            rijen.append(" | ".join(cellen))
    return {"tekst": "\n".join(rijen), "soort": "tabel"} if rijen else None


def blokken_docx(data: bytes) -> tuple[list[dict], str | None]:
    """De blokken van een DOCX in documentvolgorde (alinea's en tabellen), en de titel uit de eigenschappen."""
    import io

    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = docx.Document(io.BytesIO(data))
    uit: list[dict] = []
    for kind in document.element.body.iterchildren():
        naam = kind.tag.rsplit("}", 1)[-1]
        blok = (_docx_alinea(Paragraph(kind, document)) if naam == "p" else
                _docx_tabel(Table(kind, document)) if naam == "tbl" else None)
        if blok:
            uit.append(blok)
    titel = normaliseer(document.core_properties.title or "").strip() or None
    return uit, titel


def extraheer_tekst(data: bytes, soort: str) -> dict:
    """De blokken van een tekstbestand of DOCX, of de reden waarom niet."""
    if soort not in TEKSTSOORTEN:
        return {"fout": "onleesbaar"}
    if soort == "docx":
        if fout := zip_fout(data):
            return {"fout": fout}
        blokken, titel = blokken_docx(data)
        if not blokken:
            return {"fout": "leeg"}
        if len(blokken) > MAX_BLOKKEN or sum(len(b["tekst"]) for b in blokken) > MAX_TEKENS_TOTAAL:
            return {"fout": "te_veel_tekst"}
        return {"blokken": blokken, "titel": titel[:MAX_TITEL] if titel else None}
    try:
        tekst = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return {"fout": "geen_utf8"}
    tekst = normaliseer(tekst)
    if len(tekst) > MAX_TEKENS_TOTAAL:
        return {"fout": "te_veel_tekst"}
    blokken = blokken_md(tekst) if soort == "md" else blokken_txt(tekst)
    if not blokken:
        return {"fout": "leeg"}
    if len(blokken) > MAX_BLOKKEN:
        return {"fout": "te_veel_tekst"}
    titel = next((b["tekst"] for b in blokken if b["soort"] == "kop"), None) if soort == "md" else None
    return {"blokken": blokken, "titel": titel[:MAX_TITEL] if titel else None}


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
    if len(sys.argv) > 2 and sys.argv[1] == "tekst":
        try:
            uit = extraheer_tekst(data, sys.argv[2])
        except Exception:  # noqa: BLE001 – elke fout bij het lezen is "onleesbaar"; de api toont geen stacktrace
            uit = {"fout": "onleesbaar"}
        sys.stdout.write(json.dumps(uit, ensure_ascii=True))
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
