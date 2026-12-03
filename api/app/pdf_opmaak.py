"""De opmaak van de PDF's: lettertypen, stijlen en het omzetten van (stijl, tekst)-regels in een bestand.

De exports leveren hun inhoud als regels (`annotatie_export.pdf_regels`, `werkgebied_rapport.rapport_regels`), zodat die
zonder reportlab te testen zijn; alles over de vorm staat hier.

**De lettertypen zijn ingesloten.** De standaardletters van een PDF kennen alleen cp1252: een `ā` of een harde
afbreekstreep werd stil een `■`, en dat mag niet in een letterlijk citaat. Fira Sans is de letter van de werkplek;
wat Fira niet heeft, tekent DejaVu per teken (`opgemaakt`). Beide staan in `app/fonts/` met hun licentie, zodat tests
en image hetzelfde tonen.
"""
from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

from .jas_klassen import JAS_KLASSE_KLEUREN, JAS_TEKSTKLEUR
from .markeerbanen import Banen, markeerbanen

_FONTS = Path(__file__).parent / "fonts"
_LETTERS = {"Fira": "FiraSans-Regular.ttf", "Fira-Italic": "FiraSans-Italic.ttf", "Fira-SemiBold": "FiraSans-SemiBold.ttf",
            "DejaVu": "DejaVuSans.ttf", "DejaVu-Mono": "DejaVuSansMono.ttf"}
LINTBLAUW = "#154273"
TEKST = "#1A1A1A"
GRIJS = "#535353"
ROOD = "#A1132B"
LET_OP_VLAK = "#FBEAEC"
LET_OP_TEKST = "#6E0A1C"
HAARLIJN = "#B4C3D3"
KLEURPAREN = {"tekst": (TEKST, "#FFFFFF"), "meta": (GRIJS, "#FFFFFF"), "koppen": (LINTBLAUW, "#FFFFFF"),
              "let op": (LET_OP_TEKST, LET_OP_VLAK)}
"""Elke tekstkleur op haar achtergrond; een test eist WCAG AA (4,5:1). De JAS-kleuren toetst hij met `JAS_TEKSTKLEUR`."""

MARKERING = "Markering:"
"""Voorvoegsel van een stijl: `Markering:<JAS-klasse>` is de kop van een markering in de kleur van die klasse."""
PAGINA = "Pagina"
"""Een regel met deze stijl begint een nieuwe pagina. Staat de pagina nog leeg, dan gebeurt er niets: nooit een blanke pagina."""
INHOUD = "Inhoud"
"""Een regel met deze stijl is de plek van de inhoudsopgave."""
BLOK_BEGIN, BLOK_EIND = "BlokBegin", "BlokEind"
"""De regels ertussen blijven op één pagina, als dat past. Past het niet, dan lopen ze gewoon door."""
PLAATS = "Plaats"
"""De plaats in de opbouw ("Hoofdstuk 2 – … › § 3 – …") boven een artikel. Ook de kopregel toont hem, tot het volgende hoofdstuk."""
SPANS = "Spans"
DIAGRAM = "Diagram"
DIAGRAM_BEGRIPPEN = "Diagram:begrippen"
"""Hetzelfde diagram met de begrippen in de knopen in plaats van de formuleringen (Handleiding §3.4c)."""
"""Een 2c-diagram (`diagram.Diagram` als JSON): in de PDF een tekening, in Markdown een Mermaid-blok."""
"""De markeringen in het citaat dat erop volgt: JSON `[[start, eind, nr, klasse], …]`, offsets in codepoints. Geen eigen alinea."""
TOELICHTING = "Toelichting"
"""De toelichting bij een markering: kleiner en ingesprongen, onder haar kop."""
BEGRIP = "Begrip"
"""De kop van een begrip: die van `Heading3`, maar wel in de inhoudsopgave. Een begrip heeft een eigen pagina."""

TITELBLAD = "Titelblad:"
"""Voorvoegsel: `Titelblad:<veld>` is een veld van het titelblad (`soort`, `titel`, `vraag`, `rij`, `regelingen`, `voetnoot`).
Staan zulke regels vooraan, dan worden ze op pagina 1 getekend, zonder kop- en voetregel. Een `rij` is "Label: waarde"."""
TITELBLAD_VELDEN = ("soort", "titel", "vraag", "rij", "regelingen", "voetnoot")

MERK = (("vlak", 0, 0, 32, 32, LINTBLAUW), ("vorm", 6, 6, 20, 4, "#FFFFFF"), ("vorm", 6, 14, 6, 4, "#FFFFFF"),
        ("vorm", 6, 22, 14, 4, "#FFFFFF"), ("markering", 16, 14, 10, 4, "#FFD84D"))
"""Het Lex-beeldmerk op een raster van 32, zoals `frontend/merk/lex-merk.svg`; een test vergelijkt beide."""
STATUSVLAK = "#E8EEF5"

_NIVEAU = {"Heading1": 0, "Heading2": 1, "Heading3": 2, BEGRIP: 2}
_IN_INHOUD = 2                                 # koppen boven dit niveau staan in de inhoudsopgave, plus elk begrip


def _registreer() -> None:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    for naam, bestand in _LETTERS.items():
        if naam not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(naam, _FONTS / bestand))
    pdfmetrics.registerFontFamily("Fira", normal="Fira", bold="Fira-SemiBold", italic="Fira-Italic",
                                  boldItalic="Fira-SemiBold")


def opgemaakt(tekst: str, *, heeft=None) -> str:
    """De tekst als veilige Paragraph-opmaak: escaped, en wat Fira niet tekent per teken in DejaVu."""
    from reportlab.pdfbase import pdfmetrics
    _registreer()
    heeft = heeft or pdfmetrics.getFont("Fira").face.charToGlyph
    return re.sub(r"[^\x00-\x7f]+", lambda m: "".join(
        c if ord(c) in heeft else f'<font name="DejaVu">{c}</font>' for c in m[0]), escape(tekst))


def _stijlen() -> dict:
    from reportlab.lib.colors import HexColor
    from reportlab.lib.styles import ParagraphStyle

    basis = ParagraphStyle("BodyText", fontName="Fira", fontSize=10, leading=14, spaceAfter=5, textColor=HexColor(TEKST))
    meta = ParagraphStyle("Meta", parent=basis, fontSize=8.5, leading=11.5, textColor=HexColor(GRIJS), spaceAfter=4)
    kop = dict(parent=basis, fontName="Fira-SemiBold", textColor=HexColor(LINTBLAUW), keepWithNext=1)
    uit = {"BodyText": basis, "Meta": meta,
           "Title": ParagraphStyle("Title", **kop, fontSize=24, leading=29, spaceAfter=12),
           "Subtitle": ParagraphStyle("Subtitle", parent=basis, fontSize=13, leading=18, spaceAfter=14, textColor=HexColor(GRIJS)),
           "Heading1": ParagraphStyle("Heading1", **kop, fontSize=18, leading=23, spaceAfter=12),
           "Heading2": ParagraphStyle("Heading2", **kop, fontSize=13.5, leading=18, spaceBefore=14, spaceAfter=6),
           "Heading3": ParagraphStyle("Heading3", **kop, fontSize=11.5, leading=15, spaceBefore=12, spaceAfter=4),
           BEGRIP: ParagraphStyle(BEGRIP, **kop, fontSize=11.5, leading=15, spaceBefore=12, spaceAfter=4),
           "Heading4": ParagraphStyle("Heading4", **kop, fontSize=10, leading=14, spaceBefore=8, spaceAfter=3),
           # De lijn links tekent `_Lijn`; de inspringing maakt er ruimte voor.
           "Citaat": ParagraphStyle("Citaat", parent=basis, leftIndent=12, spaceBefore=2, spaceAfter=7),
           # Een kader in plaats van vette rode tekst: opvallend, maar het overheerst de pagina niet.
           "Waarschuwing": ParagraphStyle("Waarschuwing", parent=basis, fontSize=9.5, leading=13, textColor=HexColor(LET_OP_TEKST),
                                          backColor=HexColor(LET_OP_VLAK), borderColor=HexColor(ROOD), borderWidth=0.6,
                                          borderPadding=(5, 7, 5, 7), borderRadius=2, leftIndent=7, rightIndent=7,
                                          spaceBefore=9, spaceAfter=11),
           TOELICHTING: ParagraphStyle(TOELICHTING, parent=basis, fontSize=9, leading=12.5, leftIndent=8, spaceAfter=3),
           PLAATS: ParagraphStyle(PLAATS, parent=basis, fontName="Fira-SemiBold", fontSize=8.5, leading=11.5, textColor=HexColor(GRIJS),
                                  spaceBefore=12, spaceAfter=0, keepWithNext=1),
           "Voorstel": ParagraphStyle("Voorstel", parent=basis, fontName="Fira-Italic", textColor=HexColor(GRIJS)),
           "Code": ParagraphStyle("Code", parent=basis, fontName="DejaVu-Mono", fontSize=7.5, leading=10),
           "Markering": ParagraphStyle("Markering", parent=basis, fontName="Fira-SemiBold", fontSize=9.5, leading=13,
                                       borderPadding=(2, 4, 2, 4), spaceBefore=8, spaceAfter=6, keepWithNext=1,
                                       textColor=HexColor(JAS_TEKSTKLEUR))}
    for klasse, (kleur, _rand) in JAS_KLASSE_KLEUREN.items():
        uit[MARKERING + klasse] = ParagraphStyle(klasse, parent=uit["Markering"], backColor=HexColor(kleur))
    return uit


def render(regels: list[tuple[str, str]], titel: str = "", voet: str = "", spoor: list[dict] | None = None, *,
           onderwerp: str = "", auteur: str = "Lex", trefwoorden: str = "", paginas: list[dict] | None = None) -> bytes:
    """De regels als PDF. Met een `INHOUD`-regel een inhoudsopgave; koppen worden altijd bladwijzers.

    Elke pagina behalve de eerste krijgt een kopregel (`titel` links, het lopende hoofdstuk rechts) en elke pagina een
    voetregel (`voet` links, "Pagina n van N" rechts). Het document draagt taal en titel (`/Lang`, `DisplayDocTitle`).

    `spoor` krijgt per alinea `{pagina, stijl, tekst, bovenaan, inhoud}`, van de laatste zetronde: zo is de opbouw van de
    pagina's te toetsen zonder de PDF terug te lezen (`tekst` en `inhoud` alleen bij een kop). `paginas` krijgt per
    pagina `{pagina, kopregel, voetregel}`."""
    from . import pdf_zetwerk

    _registreer()
    return pdf_zetwerk.zet(regels, _stijlen(), titel=titel, voet=voet, spoor=spoor, paginas=paginas,
                           metadata={"author": auteur, "subject": onderwerp, "keywords": trefwoorden})


# De banen onder een citaat (optie B, `markeerbanen`): de eerste vlak onder de letters, elke volgende een stap lager. De
# regelafstand groeit met hetzelfde, zodat een baan nooit op de regel eronder valt.
BAAN_BEGIN = 2.6
BAAN_STAP = 3.6
BAAN_DIKTE = 2.4


def citaatbanen(tekst: str, spans: list[tuple[int, int, int, str]]) -> Banen[int]:
    """De banen van een citaat; de volgorde van de spans doet er niet toe."""
    return markeerbanen(len(tekst), [(n, s, e) for s, e, n, _k in sorted(spans, key=lambda x: (x[0], x[1], x[2]))])


def gemarkeerd(tekst: str, spans: list[tuple[int, int, int, str]]) -> str:
    """Het citaat met de markeringen erin (optie B): een markering die niets omvat in het vlak van haar klasse, een die
    andere omvat als baan eronder in haar randkleur, en het nummer in superscript waar een markering eindigt. De woorden
    zelf blijven letterlijk."""
    klasse = {n: k for _s, _e, n, k in spans}
    uit = []
    for stuk in citaatbanen(tekst, spans).stukken:
        deel = opgemaakt(tekst[stuk.start:stuk.eind])
        if stuk.vlak is not None:
            deel = f'<span backColor="{JAS_KLASSE_KLEUREN.get(klasse[stuk.vlak], ("#E6E6E6", ""))[0]}">{deel}</span>'
        for n, baan in reversed(stuk.banen):     # de buitenste baan buitenom: elke <u> tekent zijn eigen streep
            rand = JAS_KLASSE_KLEUREN.get(klasse[n], ("", "#9A9A9A"))[1]
            deel = f'<u color="{rand}" width="{BAAN_DIKTE}" offset="{-(BAAN_BEGIN + baan * BAAN_STAP):.1f}">{deel}</u>'
        uit.append(deel)
        if stuk.eindigt:                         # meer nummers op één plek: met komma's, anders leest "2" en "4" als 24
            uit.append(f'<super><font size="6.5">{",".join(map(str, sorted(stuk.eindigt)))}</font></super>')
    return "".join(uit)


def _hoogte(tekst: str, stijl, breedte: float) -> float:
    from reportlab.platypus import Paragraph
    return Paragraph(opgemaakt(tekst), stijl).wrap(breedte, 10 ** 6)[1]


def passend(tekst: str, stijl, breedte: float, max_regels: int | None) -> tuple[str, bool]:
    """De tekst zo dat hij, echt gezet, in `max_regels` regels van `breedte` past: anders ingekort op een woordgrens met een ellips.
    Geeft (tekst, afgekapt). Gemeten met dezelfde zetter als de PDF, dus ook met de DejaVu-terugval."""
    if max_regels is None or _hoogte(tekst, stijl, breedte) <= max_regels * stijl.leading + 0.5:
        return tekst, False
    woorden = tekst.split()
    laag, hoog = 0, len(woorden)
    while laag < hoog:                                   # het grootste aantal woorden dat met "…" nog past
        midden = (laag + hoog + 1) // 2
        if _hoogte(" ".join(woorden[:midden]) + " …", stijl, breedte) <= max_regels * stijl.leading + 0.5:
            laag = midden
        else:
            hoog = midden - 1
    return (" ".join(woorden[:laag]) + " …").strip(), True


def op_breedte(tekst: str, letter: str, grootte: float, breedte: float) -> str:
    """Eén regel die in `breedte` past: anders afgekapt op breedte, met een ellips."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    if stringWidth(tekst, letter, grootte) <= breedte:
        return tekst
    while tekst and stringWidth(tekst.rstrip() + "…", letter, grootte) > breedte:
        tekst = tekst[:-1]
    return tekst.rstrip() + "…"


def opgemaakt_plat(tekst: str) -> str:
    """Tekst voor het canvas (kop- en voetregel): geen opmaak, en wat Fira niet heeft wordt een spatie in plaats van een ■."""
    from reportlab.pdfbase import pdfmetrics
    _registreer()
    heeft = pdfmetrics.getFont("Fira").face.charToGlyph
    return "".join(c if ord(c) < 128 or ord(c) in heeft else " " for c in tekst)


def aantal_paginas(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page\b", pdf))
