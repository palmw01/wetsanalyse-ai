"""Gedeelde lexicale verwijzingsherkenning; geen kandidaat- of splitsingsbeleid.

De detector-maskers kiezen welke treffers kandidaten onderdrukken. De grensanalyse
beschermt uitsluitend leestekens binnen dezelfde treffers. Slotinterpunctie hoort
nooit bij een artikelnummer: `artikel 9.1.` houdt dus zijn echte zinseinde.
"""
import re

from bronmodel.taal import RANGTELWOORDEN

# 2: ook samengestelde artikelnummers met punten
# 3: meer onderdelen ('onderdelen a en b', 'onderdelen d of e') en de regeling erachter ('van de Wet educatie en
#    beroepsonderwijs', 'van deze wet'): woorden daarbinnen waren eigen kandidaten (ronde 1 annotatie-iteraties)
VERSIE = "3"
RANGTELWOORD = "(?:" + "|".join(RANGTELWOORDEN[:12]) + r"|\d+e|vorige|volgende|voorgaande|laatste)"
_ONDERDEEL = r"(?:[a-z]{1,2}|\d+[a-z]?)°?\b"
_ONDERDELEN = rf"(?:,?\s*onderde(?:el|len)\s+{_ONDERDEEL}(?:(?:\s*,\s*|\s+(?:en|of|t/m|tot\s+en\s+met)\s+){_ONDERDEEL})*)?"
# De naam van een regeling na de verwijzing: een eerste woord met een hoofdletter ('Wet', 'Wetboek', 'Invorderingswet') en
# daarna hoogstens tien woorden, tot een leesteken of een woord dat een nieuw zinsdeel begint ('of aan een universiteit').
_EINDE_NAAM = (r"(?:of|die|dat|waarvan|waarin|waarop|als|indien|tenzij|aan|voor|wordt|worden|is|zijn|kan|kunnen|moet|"
               r"dient|heeft|hebben|met|door|bij|ten|zoals|wanneer|nadat|voordat|binnen|na|tot)\b")
_REGELING = (r"(?:,?\s+van\s+(?:(?:de|het)\s+(?-i:[A-Z])[\w-]*(?:\s+(?!" + _EINDE_NAAM + r")[\w-]+){0,10}"
             r"|(?:deze|die)\s+(?:wet|regeling|titel|afdeling|paragraaf|hoofdstuk|richtlijn|verordening)\b))?")
PATRONEN = {
    "artikel": re.compile(
        r"\b(?:artikel|artikelen|art\.)\s+\d+[a-z]*(?:[.:]\d+[a-z]*)*"
        rf"(?:,\s*(?:het\s+)?{RANGTELWOORD}\s+lid)?"
        + _ONDERDELEN + _REGELING, re.IGNORECASE),
    "lid": re.compile(rf"\b(?:het\s+|dit\s+)?{RANGTELWOORD}\s+(?:lid|leden)\b", re.IGNORECASE),
    "bedoeld": re.compile(r"\b(?:als\s+)?bedoeld\s+in\b", re.IGNORECASE),
}


def verwijzingen(tekst: str) -> tuple[tuple[int, int, str], ...]:
    return tuple(sorted((m.start(), m.end(), naam)
                        for naam, patroon in PATRONEN.items() for m in patroon.finditer(tekst)))
