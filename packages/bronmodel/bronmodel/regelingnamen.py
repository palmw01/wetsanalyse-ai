"""De vormen waarin een tekst een regeling bij naam noemt, voor de api én graph-qa (plan kennis-retrieval, §6a.4).

Ze stonden in graph-qa (`agent/buiten_graaf.py`), waar ze een vraag lezen. De api herkent met dezelfde vormen de
wetsverwijzingen in een document (`bronmodel.wetsverwijzingen`, X1a): één herkenning, geen tweede ernaast. Wat de
vormen opleveren is een kandidaat, geen regeling: de graaf of de zoekdienst beslist welke regeling het is.
"""
from __future__ import annotations

import re

#: Witruimte binnen een titel: een titel loopt nooit over een regelovergang (acceptatie 30 nov 2026, contenttoets: "Wet
#: inkomstenbelasting 2001" las als "Wet inkomstenbelasting 2001\n\nToelichting", een naam die de graaf niet kent, en dat
#: kostte een correctieronde).
SP = r"[^\S\n]"
SAMENSTELLING_RE = re.compile(rf"(?<![\w-])(?P<naam>[A-Z][a-zà-ÿ]+(?:wet|wetboek)(?:{SP}+(?:19|20)\d{{2}})?)(?![\w-])")
#: Waar de titel van een wet ophoudt: een voegwoord, een werkwoord of een vindplaats. "op", "tot", "de" en "van" horen er
#: juist in ("Wet op de loonbelasting 1964", "Wet tot ...").
STOP = (r"(?:en|of|in|over|bij|voor|met|is|zijn|wordt|worden|was|staat|staan|stond|zegt|zei|regelt|bepaalt|geldt|gold|"
        r"wat|die|dat|lid|artikel|art|opgebouwd|gewijzigd|geregeld|bedoeld|genoemd|ingevoerd)")
WET_RE = re.compile(rf"(?<![\w-])(?P<naam>Wet{SP}+(?:(?!{STOP}\b)[A-Za-zà-ÿ0-9][\w.-]*{SP}+){{0,7}}?"
                    rf"(?!{STOP}\b)[A-Za-zà-ÿ0-9][\w.-]*)(?={SP}*(?:[?!,;:()\n]|\.(?:\s|$)|$)|{SP}+{STOP}\b)")
#: Titels die niet op -wet eindigen of met "Wet" beginnen (meting 11 nov 2026, I03/I10/I11/I12: Lex zocht ze zelf op):
#: een besluit of regeling met een jaartal ("Uitvoeringsbesluit inkomstenbelasting 2001"), een algemene wet ("Algemene
#: douanewet") en een besluit of regeling met woorden met een hoofdletter ("Besluit Bestuurlijke Boeten Belastingdienst").
#: De zoekdienst beslist daarna: alleen een exact gelijke titel telt.
TITEL_RES = (
    re.compile(rf"(?<![\w-])(?P<naam>[A-Z][a-zà-ÿ]*(?:besluit|regeling){SP}+(?:[a-zà-ÿ][\w-]*{SP}+){{0,5}}?"
               rf"(?:19|20)\d{{2}})(?![\w-])"),
    re.compile(rf"(?<![\w-])(?P<naam>Algemene{SP}+[a-zà-ÿ]+(?:wet|wetboek)(?:{SP}+(?:19|20)\d{{2}})?)(?![\w-])"),
    re.compile(rf"(?<![\w-])(?P<naam>(?:Besluit|Regeling)(?:{SP}+(?:[A-Z][a-zà-ÿ]+|en|op|van|de|het|inzake)){{0,6}}"
               rf"{SP}+[A-Z][a-zà-ÿ]+)(?![\w-])"),
)
#: De vormen van een titel, in de volgorde waarin ze gelezen worden.
TITELVORMEN = (SAMENSTELLING_RE, WET_RE, *TITEL_RES)
BW_BOEK = re.compile(r"Burgerlijk Wetboek Boek (\d+)", re.IGNORECASE)
BW_RE = re.compile(r"(?<![\w:])(?P<boek>[1-8]|10):(?P<artikel>\d+[a-z]*)(?:\s*,?\s*lid\s+\d+[a-z]*)?\s*"
                   r"(?:van\s+het\s+)?(?:BW|Burgerlijk\s+Wetboek)\b", re.IGNORECASE)
AFK_RE = re.compile(r"\bart(?:ikel|\.)\s*(?P<artikel>\d+[a-z]*(?:\.\d+[a-z]*)*)(?:\s*,?\s*(?:lid|eerste|tweede)\s*\w*)?"
                    r"\s+(?:van\s+de\s+|van\s+het\s+)?(?P<naam>[A-Z][A-Za-z]{1,6}(?:\s(?:19|20)\d{2})?)(?![\w-])")
#: Een afkorting als lidwoord + korte naam ("de Wlz", "de Awb"), ook zonder artikel.
LOS_AFK_RE = re.compile(r"\b(?:de|het)\s+(?P<naam>[A-Z][a-z]{0,2}[A-Za-z]{1,3}(?:\s(?:19|20)\d{2})?)(?![\w-])")
#: Korte woorden met een hoofdletter die geen afkorting van een regeling zijn.
GEEN_AFK = frozenset({"hoge", "raad", "staat", "kamer", "rijk", "wet", "eu", "bv", "nv", "vof",
                      # Stukken en gerechten, geen regelingen ("de MvT bij Kamerstuk 33755").
                      "mvt", "nvt", "ecli", "stb", "stcrt", "kst", "crvb", "hr", "rvs", "abrvs", "cbb"})
ARTIKEL_RE = re.compile(r"\bart(?:ikel|\.)\s*(?P<artikel>\d+[a-z]*(?:[.:]\d+[a-z]*)*)", re.IGNORECASE)
LID_RE = re.compile(r"\blid\s+(?P<lid>\d+[a-z]*)\b", re.IGNORECASE)
#: Woorden die als kandidaat voorkomen maar geen regeling zijn.
GEEN = frozenset({"wet", "de wet", "deze wet", "die wet", "wetboek"})
_JAARTAL_EIND = re.compile(r"^(.*?\b(?:18|19|20)\d{2})\b.*$")


def titel(naam: str) -> str:
    """De titel zoals een vorm hem vond: een jaartal sluit hem af ("Wet op de loonbelasting 1964 ook" → tot en met 1964),
    en een leesteken achter de naam hoort bij de zin ("de Wet tegenbewijsregeling box 3."), niet bij de titel."""
    return _JAARTAL_EIND.sub(r"\1", naam).rstrip(".,;:")


def kandidaten(tekst: str) -> list[tuple[str, str, str]]:
    """(naam, titel om op te zoeken, artikel) in de volgorde van de tekst, ontdubbeld. Een plek die een eerdere (of
    langere) vorm al dekt, telt niet opnieuw."""
    uit: list[tuple[int, str, str, str]] = []
    for m in BW_RE.finditer(tekst):
        uit.append((m.start(), f"{m.group('boek')}:{m.group('artikel')} BW", f"Burgerlijk Wetboek Boek {m.group('boek')}",
                    m.group("artikel")))
    for m in AFK_RE.finditer(tekst):
        uit.append((m.start("naam"), m.group("naam"), m.group("naam"), m.group("artikel")))
    for m in LOS_AFK_RE.finditer(tekst):
        if m.group("naam").casefold() not in GEEN_AFK:
            uit.append((m.start("naam"), m.group("naam"), m.group("naam"), ""))
    for patroon in TITELVORMEN:
        for m in patroon.finditer(tekst):
            naam = titel(m.group("naam"))
            uit.append((m.start("naam"), naam, naam, ""))
    gezien: dict[str, tuple[str, str, str]] = {}
    bezet: list[tuple[int, int]] = []
    for start, naam, titel_, artikel in sorted(uit, key=lambda x: (x[0], -len(x[1]))):
        sleutel = titel_.casefold()
        if sleutel in GEEN or sleutel in gezien or any(s <= start < e for s, e in bezet):
            continue
        bezet.append((start, start + len(naam)))
        gezien[sleutel] = (naam, titel_, artikel)
    return list(gezien.values())
