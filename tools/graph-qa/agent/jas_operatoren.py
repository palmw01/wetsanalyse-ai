# Gegenereerd uit .claude/skills/wetsanalyse/operatoren.json; niet handmatig bewerken.
# Draai tools/graph-qa/scripts/genereer_operatoren.py.
"""De operatoren van de evaluator (G16 stap 2): per operator de bewerking en de taalpatronen."""
from __future__ import annotations

#: De eerste twaalf tekens van de sha256 van de bron.
OPERATOREN_VERSIE = 'bbd48988ceeb'

#: bewerking → wat ze uitrekent, in woorden.
BEWERKINGEN = {'som': 'a plus b; beide een bedrag, aantal of percentage van dezelfde soort',
 'verschil': 'a min b; beide een bedrag, aantal of percentage van dezelfde soort',
 'groter_dan': 'ja als a groter is dan b; twee getallen van dezelfde soort of twee datums',
 'ten_minste': 'ja als a groter is dan of gelijk aan b; twee getallen van dezelfde soort of twee datums',
 'kleiner_dan': 'ja als a kleiner is dan b; twee getallen van dezelfde soort of twee datums',
 'ten_hoogste': 'ja als a kleiner is dan of gelijk aan b; twee getallen van dezelfde soort of twee datums',
 'termijn_na': 'het tijdstip een duur na een datum; een dag die in de doelmaand niet bestaat, rekent het '
               'platform niet'}

#: code → bewerking en taalpatronen.
OPERATOREN = {'som': {'bewerking': 'som',
         'patronen': ['vermeerderd met',
                      'verhoogd met',
                      'het gezamenlijke bedrag van',
                      'opgeteld bij',
                      'plus']},
 'verschil': {'bewerking': 'verschil', 'patronen': ['verminderd met', 'na aftrek van', 'min']},
 'meer_dan': {'bewerking': 'groter_dan',
              'patronen': ['meer bedraagt dan',
                           'groter is dan',
                           'hoger is dan',
                           'meer dan',
                           'groter dan',
                           'hoger dan']},
 'ten_minste': {'bewerking': 'ten_minste',
                'patronen': ['ten minste bedraagt',
                             'ten minste',
                             'tenminste',
                             'minimaal',
                             'niet minder dan']},
 'minder_dan': {'bewerking': 'kleiner_dan',
                'patronen': ['minder bedraagt dan',
                             'kleiner is dan',
                             'lager is dan',
                             'minder dan',
                             'kleiner dan',
                             'lager dan']},
 'ten_hoogste': {'bewerking': 'ten_hoogste',
                 'patronen': ['ten hoogste bedraagt', 'ten hoogste', 'maximaal', 'niet meer dan']},
 'termijn_na': {'bewerking': 'termijn_na', 'patronen': ['na', 'later']}}


def normaal(tekst: str) -> str:
    """Een naam of term zoals de tabel hem vergelijkt: zonder hoofdletters en dubbele spaties."""
    return " ".join((tekst or "").casefold().split())


#: patroon → code van de operator (elk patroon hoort bij precies één operator).
PATROON = {p: code for code, o in OPERATOREN.items() for p in o["patronen"]}

#: de naam van een operatorbegrip (de code met spaties: "termijn na") → code. Een groep operatoren krijgt die naam
#: (`landing.operatornaam`), dus een geaccordeerd operatorbegrip rekent ook zonder alternatieve termen.
NAAM = {code.replace("_", " "): code for code in OPERATOREN}


def herken(*termen: str) -> str | None:
    """De code van de operator waarvan een taalpatroon of de naam precies een van deze termen is (naam, alternatieve
    termen), of None. Geen gedeeltelijke treffer: een operator die niet in de tabel staat, rekent de evaluator niet."""
    for t in termen:
        if (code := PATROON.get(normaal(t)) or NAAM.get(normaal(t))) is not None:
            return code
    return None
