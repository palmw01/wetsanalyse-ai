"""De route van de contenttoets (plan docs/architectuur/plan-contenttoets.md, C2): herkennen en de invoer lezen, in code.

`/contenttoets <tekst>` (of de actie `contenttoets` van de werkplek) gaat zonder model naar het profiel `contenttoets`,
dat met de skill van die naam toetst en afrondt met het sjabloon `antwoord_contenttoets`. De content staat dan in het
bronspoor (`sjablonen.contenttoets.CONTENT_TOOL`): daar leest het sjabloon hem, en de controle toetst de citaten uit de
content ertegen.

Een proefvlag (`Settings.contenttoets`, env `CONTENTTOETS`) zet de route aan; alleen acceptatie, tot de meting (C5).
Staat hij uit, dan zegt Lex dat in een vaste zin, zonder model.
"""
from __future__ import annotations

import re
from datetime import date

COMMANDO = "/contenttoets"
#: Zoveel tekens content toetst Lex in één beurt; een langere tekst toets je in delen.
MAX_TEKENS = 15_000
#: Korter is geen content om te toetsen.
MIN_TEKENS = 20

_PEILDATUM = re.compile(r"^\s*+peildatum\s*+[=:]?\s*+(\d{4}-\d{2}-\d{2}|\d{1,2}-\d{1,2}-\d{4})\s*+", re.I)

UIT = ("De contenttoets staat in deze omgeving nog niet aan. Hij is in proef op acceptatie; zodra hij hier beschikbaar "
       "is, toets je een tekst met /contenttoets en de tekst erachter.")
UIT_IN_GESPREK = ("De contenttoets staat in dit gesprek uit. Zet hem aan in Bronnen en tools, boven het invoerveld, en "
                  "stuur de tekst opnieuw met /contenttoets ervoor.")
LEEG = ("Plak de tekst die ik moet toetsen achter /contenttoets. Wil je toetsen tegen een andere datum dan vandaag, zet "
        "dan vooraan peildatum=2026-03-01.")
TE_LANG = ("Deze tekst is langer dan {max} tekens. Toets hem in delen, bijvoorbeeld per kop, zodat elk rapport "
           "overzichtelijk blijft.")


def is_contenttoets(vraag: str) -> bool:
    """Begint de vraag met het commando? Hoofdletters tellen niet; "/contenttoetsen" is iets anders."""
    v = (vraag or "").lstrip().lower()
    return v.startswith(COMMANDO) and (len(v) == len(COMMANDO) or not v[len(COMMANDO)].isalnum())


def _iso(datum: str) -> str:
    if "-" in datum and len(datum.split("-")[0]) == 4:
        jaar, maand, dag = (int(x) for x in datum.split("-"))
    else:
        dag, maand, jaar = (int(x) for x in datum.split("-"))
    return date(jaar, maand, dag).isoformat()


def ontleed(vraag: str, *, vandaag: date | None = None) -> tuple[str, str]:
    """(de content, de peildatum als ISO-datum). Het commando gaat eraf; een peildatum vooraan ook. Zonder peildatum, of
    met een datum die niet bestaat, geldt vandaag."""
    tekst = (vraag or "").lstrip()
    if is_contenttoets(tekst):
        tekst = tekst[len(COMMANDO):]
    peildatum = (vandaag or date.today()).isoformat()
    if m := _PEILDATUM.match(tekst):
        try:
            peildatum = _iso(m.group(1))
            tekst = tekst[m.end():]
        except ValueError:
            pass
    return tekst.strip(), peildatum


def melding(content: str) -> str:
    """De vaste zin als de content niet te toetsen is, of leeg als hij dat wel is."""
    if len(content) < MIN_TEKENS:
        return LEEG
    if len(content) > MAX_TEKENS:
        return TE_LANG.format(max=f"{MAX_TEKENS:,}".replace(",", "."))
    return ""


# --- De kennisbank als tweede bron (plan docs/architectuur/plan-contenttoets-bronnen.md, T4, besluit P1) ------------------

#: De documenttools die de contenttoets alleen krijgt als de kennisbank geldende stukken heeft. Ze lezen dan alleen de
#: kennisbank (`tool_execution.document_port` zet `alleen_kennisbank`): geen eigen of gedeeld document.
KENNISBANK_TOOLS = frozenset({"zoek_in_document", "lees_document"})

#: De aanwijzing in de context van de beurt, alleen met stukken in de kennisbank: het profiel en het sjabloon blijven dan
#: byte-gelijk zonder.
KENNISBANK_TOETS = (
    "\n\nKENNISBANK ALS TWEEDE BRON: de kennisbank heeft {aantal} geldende stukken (vastgesteld beleid van de organisatie, "
    "door een beheerder opgenomen; geen wettekst). Ze tellen als bron van de toets, naast de kennisgraaf; de regel dat "
    "alleen de kennisgraaf telt, gaat over andere bronnen. Draagt de graaf een bewering over de uitvoering niet (een grens "
    "van een formulier, een werkwijze), zoek dan met zoek_in_document met scope kennisbank, en lees de pagina met "
    "lees_document voor je haar aanwijst: dan is de bepaling de vindplaats doc:… van die pagina, met de eerste en laatste "
    "woorden zoals bij een bepaling. Een oordeel dat alleen op de kennisbank rust, is volgens beleid; dat zet de code "
    "erbij. Een bewering over een bevoegdheid of een recht toets je aan de wet (J4). Spreekt een stuk uit de kennisbank de "
    "wet tegen, dan gaat de wet voor: oordeel op de wet en noem het stuk in de twijfel.")


def heeft_kennisbank(kennisbank: dict | None) -> bool:
    return bool(kennisbank and kennisbank.get("aantal"))


def kennisbank_toets(kennisbank: dict | None) -> str:
    """De aanwijzing over de kennisbank voor de contenttoets; leeg zonder stukken."""
    return KENNISBANK_TOETS.format(aantal=kennisbank["aantal"]) if heeft_kennisbank(kennisbank) else ""


def contenttoets_zonder(state: dict) -> frozenset[str]:
    """De tools die deze beurt niet meedoen: bij de contenttoets zonder stukken in de kennisbank de documenttools."""
    if state.get("specialist") == "contenttoets" and not heeft_kennisbank(state.get("kennisbank")):
        return KENNISBANK_TOOLS
    return frozenset()
