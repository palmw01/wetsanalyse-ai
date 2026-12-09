# Gegenereerd uit .claude/skills/wetsanalyse/begripverwachting.json; niet handmatig bewerken.
# Draai tools/graph-qa/scripts/genereer_begripverwachting.py.
"""Wat de methode per JAS-klasse verwacht in activiteit 3a: een begrip, een omschrijving of een definitie."""
from __future__ import annotations

#: De eerste twaalf tekens van de sha256 van de bron.
VERWACHTING_VERSIE = 'adf3bbac36a8'

#: De drie verwachtingen.
VERWACHTINGEN = ('begrip', 'omschrijving', 'definitie')

#: klasse → verwachting.
VERWACHTING = {'Rechtssubject': 'begrip',
 'Rechtsobject': 'begrip',
 'Rechtsbetrekking': 'begrip',
 'Rechtsfeit': 'begrip',
 'Voorwaarde': 'omschrijving',
 'Afleidingsregel': 'begrip',
 'Variabele en variabelewaarde': 'begrip',
 'Parameter en parameterwaarde': 'begrip',
 'Operator': 'begrip',
 'Tijdsaanduiding': 'begrip',
 'Plaatsaanduiding': 'begrip',
 'Delegatiebevoegdheid en delegatie-invulling': 'begrip',
 'Brondefinitie': 'definitie'}

#: verwachting → wat ze betekent.
UITLEG = {'begrip': 'De formulering krijgt een begrip: een nieuw, of een bestaand met dezelfde betekenis.',
 'omschrijving': 'De formulering krijgt geen eigen begrip, maar een omschrijving bij de rechtsbetrekking, '
                 'het rechtsfeit of de afleidingsregel waar ze bij hoort.',
 'definitie': 'De formulering is de wettelijke definitie van een begrip en hangt daar als definitie aan.'}

#: Klassen waarvan een formulering ook als waarde kan landen (V1).
OOK_WAARDE = ('Variabele en variabelewaarde', 'Parameter en parameterwaarde', 'Tijdsaanduiding')

#: Wat een landing als waarde betekent.
UITLEG_WAARDE = ('Een formulering van deze klasse die alleen een waarde of duur is (een variabelewaarde, een parameterwaarde '
 'als getal of bedrag, een kale duur als zes weken), krijgt geen eigen begrip maar landt als waarde bij het '
 'begrip waar ze bij hoort. Projectkeuze V1 (plan-begrippen-uit-markeringen, 10 dec 2026): de bron werkt '
 'zulke begrippen niet uit en noemt de waarden bij de variabele (M01 h.4, h.6).')


def verwacht(klasse: str) -> str:
    """Wat de methode van een formulering van deze klasse verwacht; een onbekende klasse verwacht een begrip."""
    return VERWACHTING.get(klasse, "begrip")


def kan_waarde(klasse: str) -> bool:
    """Of een formulering van deze klasse ook als waarde bij een begrip kan landen (V1), in plaats van een eigen begrip."""
    return klasse in OOK_WAARDE
