"""De tekstlaag van een geüploade PDF, per pagina (ADR-019 D6.4). Draait als **eigen proces**.

Een PDF-parser op onvertrouwde invoer is aanvalsoppervlak. Daarom leest de api een upload nooit in zijn eigen proces:
`documenten_store.verwerk` start dit bestand als script (`python -I <pad>`), geeft de bytes op stdin en leest één
JSON-object van stdout. Het proces zet zelf een geheugen- en CPU-grens (Linux), en de api een tijdgrens.

Bewust zonder imports uit `app`: alleen de standaardbibliotheek en `pypdfium2` (BSD-3/Apache-2.0). Het resultaat:

    {"paginas": ["tekst van p. 1", …], "versleuteld": false, "titel": "…" | null}    of    {"fout": "versleuteld" | "onleesbaar"}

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
VERSIE = "pypdfium2-1"

#: De grenzen van het proces zelf (alleen waar `resource` bestaat, dus niet op Windows).
GEHEUGEN_BYTES = 1024 * 1024 * 1024
CPU_SECONDEN = 120
#: De titel uit de metadata is hoogstens zo lang (zoals een titel bij de upload).
MAX_TITEL = 300


def normaliseer(tekst: str) -> str:
    """De enige bewerking op de tekstlaag: `\\r\\n` en `\\r` worden `\\n`, NUL valt weg (Postgres-tekst draagt hem
    niet), een losse surrogaat wordt U+FFFD, en daarna NFC."""
    tekst = tekst.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    # Als escape: het letterlijke teken U+FFFD in de broncode leest Sonar als een coderingsfout.
    tekst = "".join("\ufffd" if 0xD800 <= ord(c) <= 0xDFFF else c for c in tekst)
    return unicodedata.normalize("NFC", tekst)


def extraheer(data: bytes) -> dict:
    """De tekst per pagina, of de reden waarom niet. Leest alleen; schrijft niets."""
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
        paginas = []
        for i in range(len(pdf)):
            pagina = pdf[i]
            tekstpagina = pagina.get_textpage()
            try:
                paginas.append(normaliseer(tekstpagina.get_text_range()))
            finally:
                tekstpagina.close()
                pagina.close()
        return {"paginas": paginas, "versleuteld": False, "titel": _titel(pdf)}
    finally:
        pdf.close()


def _titel(pdf) -> str | None:
    """Het veld *Title* uit de metadata, of None. Een fout in de metadata maakt het document niet onleesbaar."""
    try:
        titel = normaliseer(str(pdf.get_metadata_value("Title") or "")).strip()
    except Exception:  # noqa: BLE001 – metadata is een hulpmiddel, geen voorwaarde
        return None
    return titel[:MAX_TITEL] or None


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
    try:
        uit = extraheer(data)
    except Exception:  # noqa: BLE001 – elke fout in de parser is "onleesbaar"; de api toont geen stacktrace
        uit = {"fout": "onleesbaar"}
    sys.stdout.write(json.dumps(uit, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
