"""Het zetwerk achter `pdf_opmaak.render`: de reportlab-klassen, het titelblad, de kop- en voetregel en het verhaal.

Dit staat los van `pdf_opmaak` zodat reportlab pas geladen wordt als er echt een PDF gezet wordt: `render` importeert
deze module bij de aanroep. De regels en stijlnamen (het contract van de exports) staan in `pdf_opmaak`.
"""
from __future__ import annotations

import functools
import io
import json
from dataclasses import dataclass, field

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, KeepTogether, NextPageTemplate, PageBreak, PageBreakIfNotEmpty,
                                PageTemplate, Paragraph, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

from .pdf_opmaak import (_IN_INHOUD, _NIVEAU, BAAN_STAP, BEGRIP, BLOK_BEGIN, BLOK_EIND, DIAGRAM, DIAGRAM_BEGRIPPEN, GRIJS, HAARLIJN,
                         INHOUD, LINTBLAUW, MERK, PAGINA, PLAATS, SPANS, STATUSVLAK, TEKST, TITELBLAD, _hoogte, citaatbanen,
                         gemarkeerd, op_breedte, opgemaakt, opgemaakt_plat, passend)

LINKS, RECHTS, BOVEN, ONDER = 25 * mm, 20 * mm, 25 * mm, 20 * mm


@dataclass
class Zetting:
    """Wat één `render` deelt over zijn zetrondes: de invoer, het spoor en het totaal van de vorige ronde."""
    regels: list[tuple[str, str]]
    blad: list[tuple[str, str]]
    stijlen: dict
    titel: str
    voet: str
    spoor: list[dict] | None
    paginas: list[dict] | None
    metadata: dict
    # Het totaal van de vorige zetronde. Een pagina wordt meteen aan het document toegevoegd: een uitgestelde `showPage`
    # (de bekende "NumberedCanvas") koppelt elke bladwijzer en elke link in de inhoudsopgave aan pagina 1, want ReportLab
    # bindt een bestemming aan de pagina die op dat moment in het document staat (ADR-009, review 8 nov 2026).
    totaal: dict = field(default_factory=lambda: {"n": None, "juist": False})


def zet(regels: list[tuple[str, str]], stijlen: dict, *, titel: str, voet: str, spoor: list[dict] | None,
        paginas: list[dict] | None, metadata: dict) -> bytes:
    """De regels als PDF; een tweede ronde als het totaal aan pagina's in de eerste nog niet bekend was."""
    blad = [(stijl.removeprefix(TITELBLAD), tekst) for stijl, tekst in regels if stijl.startswith(TITELBLAD)]
    regels = [(stijl, tekst) for stijl, tekst in regels if not stijl.startswith(TITELBLAD)]
    z = Zetting(regels, blad, stijlen, titel, voet, spoor, paginas, metadata)
    pdf = _bouw(z)
    if not z.totaal["juist"]:
        pdf = _bouw(z)       # het totaal is nu bekend; de opmaak verandert er niet door
    return pdf


def _bouw(z: Zetting) -> bytes:
    """Eén zetronde: het verhaal en het document vers, zodat een tweede ronde niets van de eerste erft."""
    verhaal = _Verhaal(z.stijlen)
    for stijl, tekst in z.regels:
        verhaal.voeg_toe(stijl, tekst)
    output = io.BytesIO()
    doc = Document(output, pagesize=A4, title=z.titel, **z.metadata, creator="Lex – wetsanalyseplatform", lang="nl-NL",
                   displayDocTitle=True, initialFontName="Fira", leftMargin=LINKS, rightMargin=RECHTS, topMargin=BOVEN,
                   bottomMargin=ONDER)
    doc.zetting = z
    sjablonen = [PageTemplate(id="pagina", onPageEnd=kader, frames=[
        Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="tekst")])]
    if z.blad:
        # Het titelblad is een eigen sjabloon met een leeg kader: alles erop tekent `titelblad`.
        sjablonen.insert(0, PageTemplate(id="titelblad", onPage=titelblad, frames=[
            Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="blad")]))
        verhaal.verhaal[:0] = [NextPageTemplate("pagina"), _Bladwijzer("Titelblad"), PageBreak()]
    doc.addPageTemplates(sjablonen)
    teller = functools.partial(Teller, zetting=z)
    if verhaal.heeft_inhoud:
        doc.multiBuild(verhaal.verhaal, canvasmaker=teller)
    else:
        doc.build(verhaal.verhaal, canvasmaker=teller)
    return output.getvalue()


class Kop(Paragraph):
    """Een kop die bij het zetten zijn plek doorgeeft aan bladwijzers, inhoudsopgave en kopregel."""

    def __init__(self, tekst, stijl, platte_tekst, niveau, in_inhoud, sleutel):
        super().__init__(tekst, stijl)
        self.platte_tekst, self.niveau, self.in_inhoud, self.sleutel = platte_tekst, niveau, in_inhoud, sleutel


class Lijn(Flowable):
    """Een citaat met een lintblauwe lijn links, ook als het over een pagina breekt."""

    def __init__(self, alinea):
        super().__init__()
        self.alinea = alinea
        self.style = alinea.style                    # voor het spoor en voor de ruimte ervoor en erna

    def wrap(self, breedte, hoogte):
        self.breedte, self.hoogte = self.alinea.wrap(breedte, hoogte)
        return self.breedte, self.hoogte

    def split(self, breedte, hoogte):
        return [Lijn(d) for d in self.alinea.split(breedte, hoogte)]

    def getSpaceBefore(self):
        return self.alinea.getSpaceBefore()

    def getSpaceAfter(self):
        return self.alinea.getSpaceAfter()

    def draw(self):
        self.canv.saveState()
        self.canv.setStrokeColor(HexColor(LINTBLAUW))
        self.canv.setLineWidth(2)
        self.canv.line(1, 0, 1, self.hoogte)
        self.canv.restoreState()
        self.alinea.drawOn(self.canv, 0, 0)


class _Bladwijzer(Flowable):
    """Een bladwijzer zonder tekst op de pagina: het titelblad staat zo ook in het overzicht."""

    def __init__(self, naam):
        super().__init__()
        self.naam = naam

    def wrap(self, *_):
        return 0, 0

    def draw(self):
        self.canv.bookmarkPage("titelblad")
        self.canv.addOutlineEntry(self.naam, "titelblad", 0, closed=False)


class Teller(Canvas):
    """Schrijft "Pagina n van N" met het totaal van de vorige ronde; `zet` zet zo nodig een ronde extra."""

    def __init__(self, *args, zetting: Zetting, **kwargs):
        super().__init__(*args, **kwargs)
        self._zetting = zetting
        self._gebruikt = zetting.totaal["n"]

    def showPage(self):
        if not getattr(self, "_zonder_voet", False):
            self.saveState()
            self.setFont("Fira", 8)
            self.setFillColor(HexColor(GRIJS))
            n = self._gebruikt if self._gebruikt is not None else "…"
            nummer = f"Pagina {self._pageNumber} van {n}"
            self.drawRightString(A4[0] - RECHTS, 10 * mm, nummer)
            self.restoreState()
            paginas = self._zetting.paginas
            if paginas and paginas[-1]["pagina"] == self._pageNumber:
                paginas[-1]["nummer"] = nummer
        self._zonder_voet = False
        super().showPage()

    def save(self):
        aantal = self._pageNumber - 1
        totaal = self._zetting.totaal
        totaal["juist"] = self._gebruikt == aantal
        totaal["n"] = aantal
        for p in self._zetting.paginas or []:
            p["totaal"] = aantal
        super().save()


class Document(BaseDocTemplate):
    zetting: Zetting

    def beforeDocument(self):                  # `multiBuild` zet meer dan eens: het spoor is van de laatste ronde
        self.hoofdstuk, self.plaats = "", ""
        if self.zetting.spoor is not None:
            self.zetting.spoor.clear()
        if self.zetting.paginas is not None:
            self.zetting.paginas.clear()

    def beforePage(self):
        self.leeg = True

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name == PLAATS:
            self.plaats = flowable.platte_plaats
        spoor = self.zetting.spoor
        if spoor is not None and isinstance(flowable, (Paragraph, Lijn)):
            kop = isinstance(flowable, Kop)
            spoor.append({"pagina": self.page, "stijl": flowable.style.name, "bovenaan": self.leeg,
                          "tekst": flowable.platte_tekst if kop else "", "inhoud": kop and flowable.in_inhoud})
            self.leeg = False
        if isinstance(flowable, Kop):
            self._kop_geplaatst(flowable)

    def _kop_geplaatst(self, kop: Kop) -> None:
        if kop.niveau == 0:
            self.hoofdstuk, self.plaats = kop.platte_tekst, ""
        elif kop.niveau == 1:
            self.plaats = ""
        self.canv.bookmarkPage(kop.sleutel)
        self.canv.addOutlineEntry(kop.platte_tekst, kop.sleutel, kop.niveau, closed=kop.niveau > 0)
        if kop.in_inhoud:
            self.notify("TOCEntry", (kop.niveau, kop.platte_tekst, self.page, kop.sleutel))


class _Verhaal:
    """Zet de regels (stijl, tekst) een voor een om in flowables; elke stijl met een eigen vorm heeft een eigen stap."""

    def __init__(self, stijlen: dict):
        self.stijlen = stijlen
        self.verhaal: list = []
        self.heeft_inhoud = False
        self.laatste = -1                      # het niveau van de vorige kop
        self.koppen = 0
        self.blok: list | None = None          # tussen BLOK_BEGIN en BLOK_EIND
        self.spans: list | None = None         # de markeringen voor het eerstvolgende citaat
        self._stappen = {SPANS: self._spans, DIAGRAM: self._diagram, DIAGRAM_BEGRIPPEN: self._diagram,
                         BLOK_BEGIN: self._blok_begin, BLOK_EIND: self._blok_eind, PAGINA: self._pagina,
                         INHOUD: self._inhoud, PLAATS: self._plaats, "Citaat": self._citaat,
                         "Waarschuwing": self._waarschuwing}

    @property
    def doel(self) -> list:
        return self.verhaal if self.blok is None else self.blok

    def voeg_toe(self, stijl: str, tekst: str) -> None:
        stap = self._stappen.get(stijl)
        if stap is not None:
            stap(stijl, tekst)
        elif stijl in _NIVEAU:
            self._kop(stijl, tekst)
        else:
            self.doel.append(Paragraph(opgemaakt(tekst), self.stijlen.get(stijl, self.stijlen["Markering"])))

    def _spans(self, _stijl, tekst):
        self.spans = [tuple(x) for x in json.loads(tekst)]

    def _diagram(self, stijl, tekst):
        from .diagram import Diagram
        from .diagram_teken import als_drawing
        self.doel.append(als_drawing(Diagram.model_validate_json(tekst), breedte=A4[0] - LINKS - RECHTS,
                                     vorm="begrippen" if stijl == DIAGRAM_BEGRIPPEN else "formuleringen",
                                     max_hoogte=0.6 * (A4[1] - BOVEN - ONDER)))

    def _blok_begin(self, _stijl, _tekst):
        self.blok = []

    def _blok_eind(self, _stijl, _tekst):
        self.verhaal.append(KeepTogether(self.blok))
        self.blok = None

    def _pagina(self, _stijl, _tekst):
        self.doel.append(PageBreakIfNotEmpty())

    def _inhoud(self, _stijl, _tekst):
        self.heeft_inhoud = True
        # De standaardtabelstijl zet Helvetica op elke cel: een niet-ingesloten letter in een verder ingesloten document.
        inhoud = TableOfContents(dotsMinLevel=0, tableStyle=TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("FONTNAME", (0, 0), (-1, -1), "Fira")]))
        basis = self.stijlen["BodyText"]
        inhoud.levelStyles = [
            ParagraphStyle("Inhoud0", parent=basis, fontName="Fira-SemiBold", spaceBefore=7, spaceAfter=2,
                           textColor=HexColor(LINTBLAUW)),
            ParagraphStyle("Inhoud1", parent=basis, leftIndent=14, spaceAfter=1),
            ParagraphStyle("Inhoud2", parent=basis, leftIndent=28, spaceAfter=0, textColor=HexColor(GRIJS))]
        self.doel.append(inhoud)

    def _kop(self, stijl, tekst):
        # Een bladwijzer mag maar één niveau dieper dan de vorige: een kop zonder bovenliggende kop schuift op.
        self.laatste = min(_NIVEAU[stijl], self.laatste + 1)
        self.koppen += 1
        self.doel.append(Kop(opgemaakt(tekst), self.stijlen[stijl], tekst, self.laatste,
                             self.laatste < _IN_INHOUD or stijl == BEGRIP, f"kop-{self.koppen}"))

    def _plaats(self, _stijl, tekst):
        alinea = Paragraph(opgemaakt(tekst), self.stijlen[PLAATS])
        alinea.platte_plaats = tekst
        self.doel.append(alinea)

    def _citaat(self, _stijl, tekst):
        citaat = self.stijlen["Citaat"]
        if self.spans:
            n = citaatbanen(tekst, self.spans).aantal
            stijl_c = citaat if not n else ParagraphStyle("CitaatBanen", parent=citaat, leading=citaat.leading + 1 + n * BAAN_STAP)
            self.doel.append(Lijn(Paragraph(gemarkeerd(tekst, self.spans), stijl_c)))
        else:
            self.doel.append(Lijn(Paragraph(opgemaakt(tekst), citaat)))
        self.spans = None

    def _waarschuwing(self, _stijl, tekst):
        self.doel.append(Paragraph('<font name="Fira-SemiBold">Let op: </font>' + opgemaakt(tekst), self.stijlen["Waarschuwing"]))


# --- Het titelblad --------------------------------------------------------------------------------------------------

def _stijl(naam, letter, grootte, regel, kleur):
    return ParagraphStyle(naam, fontName=letter, fontSize=grootte, leading=regel, textColor=HexColor(kleur))


_NOOT = ("Noot", "Fira-Italic", 8, 11, GRIJS)
TEKSTBREEDTE = A4[0] - LINKS - RECHTS


class _Blad:
    """Pagina 1 tekenen: wat er getekend wordt, komt in `getekend` (voor de tests op marges en overlap)."""

    def __init__(self, canvas, velden: dict[str, list[str]]):
        self.canvas, self.velden = canvas, velden
        self.getekend: list[dict] = []

    def teken(self, tekst, st, x, y, w, max_regels=None, waar=""):
        """Een alinea met echte afbreking binnen `w`, de bovenkant op `y`. Past ze niet in `max_regels`, dan wordt ze op
        een woordgrens ingekort met een ellips, en zegt een noot waar de volledige tekst staat: niets verdwijnt stil."""
        hoogte = A4[1]
        tekst, afgekapt = passend(tekst, st, w, max_regels)
        p = Paragraph(opgemaakt(tekst), st)
        _w, h = p.wrap(w, hoogte)
        p.drawOn(self.canvas, x, y - h)
        self.getekend.append({"tekst": tekst, "x": x, "y": y - h, "breedte": w, "hoogte": h, "afgekapt": afgekapt})
        if afgekapt and waar:
            n = Paragraph(opgemaakt(waar), _stijl(*_NOOT))
            _w, nh = n.wrap(w, hoogte)
            n.drawOn(self.canvas, x, y - h - nh)
            self.getekend.append({"tekst": waar, "x": x, "y": y - h - nh, "breedte": w, "hoogte": nh, "afgekapt": False})
            h += nh
        return y - h

    def merk(self):
        breedte, hoogte = A4
        canvas = self.canvas
        canvas.setFillColor(HexColor(LINTBLAUW))
        canvas.rect(0, hoogte - 6 * mm, breedte, 6 * mm, stroke=0, fill=1)
        maat, x0, y0 = 13 * mm / 32, LINKS, hoogte - 22 * mm
        for _rol, x, y, w, h, kleur in MERK:
            canvas.setFillColor(HexColor(kleur))
            if _rol == "vlak":
                canvas.roundRect(x0, y0 - 32 * maat, w * maat, h * maat, 7 * maat, stroke=0, fill=1)
            else:
                canvas.rect(x0 + x * maat, y0 - (y + h) * maat, w * maat, h * maat, stroke=0, fill=1)
        canvas.setFont("Fira-SemiBold", 11)
        canvas.setFillColor(HexColor(LINTBLAUW))
        canvas.drawString(x0 + 17 * mm, y0 - 8.5 * mm, "Lex · Wetsanalyse")

    def voetnoten(self) -> float:
        """Onderaan staat de voetnoot; alles erboven moet daarboven blijven. Geeft die ondergrens."""
        ondergrens = 18 * mm
        voetstijl = _stijl("Titelbladvoet", "Fira", 8, 11, GRIJS)
        for t in self.velden.get("voetnoot", []):
            h = _hoogte(passend(t, voetstijl, TEKSTBREEDTE, 4)[0], voetstijl, TEKSTBREEDTE)
            self.teken(t, voetstijl, LINKS, ondergrens + h, TEKSTBREEDTE, max_regels=4)
            ondergrens += h + 6 * mm
        return ondergrens

    def kop(self, y: float) -> float:
        """Soort en titel, met de korte lijn eronder."""
        for t in self.velden.get("soort", []):
            y = self.teken(t.upper(), _stijl("Soort", "Fira-SemiBold", 9, 12, GRIJS), LINKS, y, TEKSTBREEDTE, max_regels=2) - 4 * mm
        for t in self.velden.get("titel", []):
            y = self.teken(t, _stijl("Titelbladtitel", "Fira-SemiBold", 26, 31, LINTBLAUW), LINKS, y, TEKSTBREEDTE, max_regels=4,
                           waar="De volledige titel staat in het colofon.") - 4 * mm
        self.canvas.setStrokeColor(HexColor(LINTBLAUW))
        self.canvas.setLineWidth(2)
        self.canvas.line(LINKS, y, LINKS + 20 * mm, y)
        return y - 8 * mm

    def rest(self, y: float, ondergrens: float) -> None:
        """De vraag, het statusblok en de regelingen. Het statusblok en de regelingen hebben een vaste plek nodig; de vraag
        krijgt wat er daarboven over is."""
        blok = _Statusblok(self.velden.get("rij", []))
        regstijl = _stijl("Titelbladregelingen", "Fira", 9, 13, GRIJS)
        reghoogte = sum(_hoogte(passend(t, regstijl, TEKSTBREEDTE, 3)[0], regstijl, TEKSTBREEDTE) + 4 * mm + 11
                        for t in self.velden.get("regelingen", []))
        vraagstijl = _stijl("Titelbladvraag", "Fira", 11.5, 16, GRIJS)
        ruimte = y - ondergrens - blok.hoogte - reghoogte - 18 * mm
        for t in self.velden.get("vraag", []):
            y = self.teken(t, vraagstijl, LINKS, y, TEKSTBREEDTE, max_regels=max(2, int(ruimte // 16) - 1),
                           waar="De volledige analysevraag staat in de samenvatting.") - 10 * mm
        if blok.rijen:
            y = min(y, max(120 * mm, ondergrens + blok.hoogte + reghoogte + 8 * mm))
            blok.teken(self, y)
            y -= blok.hoogte + 8 * mm
        for t in self.velden.get("regelingen", []):
            y = self.teken(t, regstijl, LINKS, y, TEKSTBREEDTE, max_regels=3, waar="Alle regelingen staan in het colofon.") - 4 * mm


class _Statusblok:
    """De rijen "Label: waarde" in een vlak; elke rij is zo hoog als haar gezette waarde."""
    LABELBREEDTE, BINNEN = 36 * mm, 6 * mm

    def __init__(self, rijen: list[str]):
        self.waardestijl = _stijl("Statuswaarde", "Fira", 9.5, 12.5, TEKST)
        self.rijen = [r.split(": ", 1) if ": " in r else (r, "") for r in rijen]
        self.waardebreedte = TEKSTBREEDTE - self.LABELBREEDTE - 2 * self.BINNEN
        self.notenhoogte = _hoogte("Volledig in het colofon.", _stijl(*_NOOT), self.waardebreedte)
        self.rijhoogtes = [self._rijhoogte(w) for _l, w in self.rijen]
        self.hoogte = sum(self.rijhoogtes) + 8 * mm if self.rijen else 0

    def _rijhoogte(self, w):
        """Een rij is zo hoog als haar gezette waarde, plus de noot als ze is ingekort: de volgende rij begint eronder."""
        tekst, af = passend(w, self.waardestijl, self.waardebreedte, 3)
        return max(_hoogte(tekst, self.waardestijl, self.waardebreedte), 12.5) + (self.notenhoogte if af else 0) + 5

    def teken(self, blad: _Blad, y: float) -> None:
        blad.canvas.setFillColor(HexColor(STATUSVLAK))
        blad.canvas.rect(LINKS, y - self.hoogte, TEKSTBREEDTE, self.hoogte, stroke=0, fill=1)
        blad.getekend.append({"tekst": "statusblok", "x": LINKS, "y": y - self.hoogte, "breedte": TEKSTBREEDTE,
                              "hoogte": self.hoogte, "afgekapt": False, "vlak": True})
        ry = y - 4 * mm
        labelstijl = _stijl("Statuslabel", "Fira-SemiBold", 9, 12.5, GRIJS)
        for (label, waarde), rh in zip(self.rijen, self.rijhoogtes, strict=True):
            blad.teken(label, labelstijl, LINKS + self.BINNEN, ry, self.LABELBREEDTE - 2 * mm, max_regels=2)
            blad.teken(waarde, self.waardestijl, LINKS + self.BINNEN + self.LABELBREEDTE, ry, self.waardebreedte, max_regels=3,
                       waar="Volledig in het colofon.")
            ry -= rh


def titelblad(canvas, doc):
    """Pagina 1: merk, titel, vraag en een statusblok, op vaste plekken. Geen kop- of voetregel."""
    z: Zetting = doc.zetting
    canvas.saveState()
    canvas._zonder_voet = True
    velden: dict[str, list[str]] = {}
    for veld, tekst in z.blad:
        velden.setdefault(veld, []).append(tekst)
    blad = _Blad(canvas, velden)
    blad.merk()
    ondergrens = blad.voetnoten()
    y = blad.kop(A4[1] - 90 * mm)
    blad.rest(y, ondergrens)
    canvas.restoreState()
    if z.paginas is not None:
        z.paginas.append({"pagina": doc.page, "kopregel": "", "voetregel": "", "titelblad": True, "getekend": blad.getekend})


# --- Kop- en voetregel ----------------------------------------------------------------------------------------------

def kader(canvas, doc):
    """Kop- en voetregel; de voetregel krijgt zijn totaal pas bij het opslaan (`Teller`)."""
    z: Zetting = doc.zetting
    canvas._zonder_voet = False
    canvas.saveState()
    getekend: list[dict] = []

    def schrijf(tekst, x, y, max_breedte, rechts_uitgelijnd=False):
        tekst = op_breedte(opgemaakt_plat(tekst), "Fira", 8, max_breedte)
        w = stringWidth(tekst, "Fira", 8)
        (canvas.drawRightString if rechts_uitgelijnd else canvas.drawString)(x, y, tekst)
        getekend.append({"tekst": tekst, "x": x - w if rechts_uitgelijnd else x, "breedte": w})
        return tekst

    kopregel = _kopregel(canvas, doc, z.titel, schrijf) if doc.page > 1 else ""
    canvas.setStrokeColor(HexColor(HAARLIJN))
    canvas.setLineWidth(0.5)
    canvas.line(LINKS, 14 * mm, A4[0] - RECHTS, 14 * mm)
    canvas.setFont("Fira", 8)
    canvas.setFillColor(HexColor(GRIJS))
    # Rechts staat "Pagina n van N" (`Teller`): daar blijft ruimte voor.
    voetregel = schrijf(z.voet, LINKS, 10 * mm, TEKSTBREEDTE - stringWidth("Pagina 999 van 999", "Fira", 8) - 6 * mm)
    canvas.restoreState()
    if z.paginas is not None:
        z.paginas.append({"pagina": doc.page, "kopregel": kopregel, "voetregel": voetregel, "titelblad": False, "getekend": getekend})


def _kopregel(canvas, doc, titel, schrijf) -> str:
    """De kopregel vanaf pagina 2: titel links, het lopende hoofdstuk rechts en de plaats in de opbouw eronder."""
    canvas.setFont("Fira", 8)
    canvas.setFillColor(HexColor(GRIJS))
    # Met een plaats in de opbouw schuiven titel en hoofdstuk een regel omhoog; de plaats staat vlak boven de lijn.
    # Titel links en hoofdstuk rechts delen de breedte; wat niet past, krijgt een ellips op breedte.
    hoogte = A4[1] - (10.5 if doc.plaats else 14) * mm
    rechts_deel = min(stringWidth(opgemaakt_plat(doc.hoofdstuk), "Fira", 8), TEKSTBREEDTE * 0.45)
    links_tekst = schrijf(titel, LINKS, hoogte, TEKSTBREEDTE - rechts_deel - 6 * mm)
    rechts_tekst = schrijf(doc.hoofdstuk, A4[0] - RECHTS, hoogte, rechts_deel, rechts_uitgelijnd=True) if doc.hoofdstuk else ""
    plaats_tekst = schrijf(doc.plaats, A4[0] - RECHTS, A4[1] - 14 * mm, TEKSTBREEDTE, rechts_uitgelijnd=True) if doc.plaats else ""
    canvas.setStrokeColor(HexColor(HAARLIJN))
    canvas.setLineWidth(0.5)
    canvas.line(LINKS, A4[1] - 16 * mm, A4[0] - RECHTS, A4[1] - 16 * mm)
    return " · ".join(filter(None, [links_tekst, rechts_tekst, plaats_tekst]))
