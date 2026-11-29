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
# 4: een jaartal sluit de naam van de regeling;
#    het lid met een cijfer, zoals het BW nummert ('artikel 193d, lid 4', 'lid 2 en 3'; ronde 2 annotatie-iteraties)
# 5: een structuurdeel ('Hoofdstuk IV') en de aanhef ('eerste lid, aanhef en onderdeel a')
# 6: een reeks artikelen met het lidwoord ('de artikelen 45m, 45n, 45o en 45p')
VERSIE = "6"
RANGTELWOORD = "(?:" + "|".join(RANGTELWOORDEN[:12]) + r"|\d+e|vorige|volgende|voorgaande|laatste)"
_ARTNR = r"\d+[a-z]*(?:[.:]\d+[a-z]*)*\b"
_ONDERDEEL = r"(?:[a-z]{1,2}|\d+[a-z]?)°?\b"
_LIDNUMMERS = r"(?:lid|leden)\s+\d+[a-z]?\b(?:(?:\s*,\s*|\s+(?:en|of|t/m|tot\s+en\s+met)\s+)\d+[a-z]?\b)*"
_ONDERDEELLIJST = rf"onderde(?:el|len)\s+{_ONDERDEEL}(?:(?:\s*,\s*|\s+(?:en|of|t/m|tot\s+en\s+met)\s+){_ONDERDEEL})*"
_ONDERDELEN = rf"(?:,?\s*(?:aanhef\b(?:(?:\s+en\s+|\s*,\s*){_ONDERDEELLIJST})?|{_ONDERDEELLIJST}))?"
# De naam van een regeling na de verwijzing: een eerste woord met een hoofdletter ('Wet', 'Wetboek', 'Invorderingswet') en
# daarna hoogstens tien woorden, tot een leesteken of een woord dat een nieuw zinsdeel begint ('of aan een universiteit').
_EINDE_NAAM = (r"(?:of|die|dat|waarvan|waarin|waarop|als|indien|tenzij|aan|voor|wordt|worden|is|zijn|kan|kunnen|moet|"
               r"dient|heeft|hebben|met|door|bij|ten|zoals|wanneer|nadat|voordat|binnen|na|tot)\b")
# Een jaartal sluit de naam ('van de Wet inkomstenbelasting 2001 uitstel van betaling verleend': de naam eindigt bij 2001;
# versie 3 liep door en maskeerde 'uitstel van betaling', ronde 2 annotatie-iteraties).
_NAAMWOORD = r"(?:\d{4}\b(?![\w-])|(?!\d{4}\b)[\w-]+)"
_REGELING = (r"(?:,?\s+van\s+(?:(?:de|het)\s+(?-i:[A-Z])[\w-]*(?:(?<!\d{4})\s+(?!" + _EINDE_NAAM + r")" + _NAAMWOORD + r"){0,10}"
             r"|(?:deze|die)\s+(?:wet|regeling|titel|afdeling|paragraaf|hoofdstuk|richtlijn|verordening)\b))?")
PATRONEN = {
    "artikel": re.compile(
        # 6: een reeks artikelen ('de artikelen 45m, 45n, 45o en 45p', 'de artikelen 19 tot en met 22'), met het lidwoord
        r"(?:\b(?:de|het)\s+)?\b(?:artikel|artikelen|art\.)\s+" + _ARTNR + rf"(?:(?:\s*,\s*|\s+(?:en|of|t/m|tot\s+en\s+met)\s+){_ARTNR})*"
        rf"(?:,\s*(?:(?:het\s+)?{RANGTELWOORD}\s+lid|{_LIDNUMMERS}))?"
        + _ONDERDELEN + _REGELING, re.IGNORECASE),
    "lid": re.compile(rf"\b(?:(?:het\s+|dit\s+)?{RANGTELWOORD}\s+(?:lid|leden)\b|{_LIDNUMMERS})" + _ONDERDELEN,
                      re.IGNORECASE),
    "bedoeld": re.compile(r"\b(?:als\s+)?bedoeld\s+in\b", re.IGNORECASE),
    # 5: een structuurdeel ('Hoofdstuk IV', 'afdeling 3.2', 'titel 4'): woorden daarin waren eigen kandidaten (ronde 3)
    "structuur": re.compile(r"\b(?:hoofdstuk|afdeling|paragraaf|titeldeel|titel)\s+(?:[IVXLC]+|\d+)(?:[.:]\d+[a-z]*)*[a-z]?\b"
                            + _REGELING, re.IGNORECASE),
}


def verwijzingen(tekst: str) -> tuple[tuple[int, int, str], ...]:
    return tuple(sorted((m.start(), m.end(), naam)
                        for naam, patroon in PATRONEN.items() for m in patroon.finditer(tekst)))
