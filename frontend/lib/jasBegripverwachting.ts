// Gegenereerd uit .claude/skills/wetsanalyse/begripverwachting.json; niet handmatig bewerken.
// Draai tools/graph-qa/scripts/genereer_begripverwachting.py.

export type Verwachting = "begrip" | "omschrijving" | "definitie";

export const VERWACHTING_VERSIE = "adf3bbac36a8";

export const VERWACHTING: Record<string, Verwachting> = {
  "Rechtssubject": "begrip",
  "Rechtsobject": "begrip",
  "Rechtsbetrekking": "begrip",
  "Rechtsfeit": "begrip",
  "Voorwaarde": "omschrijving",
  "Afleidingsregel": "begrip",
  "Variabele en variabelewaarde": "begrip",
  "Parameter en parameterwaarde": "begrip",
  "Operator": "begrip",
  "Tijdsaanduiding": "begrip",
  "Plaatsaanduiding": "begrip",
  "Delegatiebevoegdheid en delegatie-invulling": "begrip",
  "Brondefinitie": "definitie"
};

export const UITLEG: Record<Verwachting, string> = {
  "begrip": "De formulering krijgt een begrip: een nieuw, of een bestaand met dezelfde betekenis.",
  "omschrijving": "De formulering krijgt geen eigen begrip, maar een omschrijving bij de rechtsbetrekking, het rechtsfeit of de afleidingsregel waar ze bij hoort.",
  "definitie": "De formulering is de wettelijke definitie van een begrip en hangt daar als definitie aan."
};

export const OOK_WAARDE: readonly string[] = [
  "Variabele en variabelewaarde",
  "Parameter en parameterwaarde",
  "Tijdsaanduiding"
];

export const UITLEG_WAARDE = "Een formulering van deze klasse die alleen een waarde of duur is (een variabelewaarde, een parameterwaarde als getal of bedrag, een kale duur als zes weken), krijgt geen eigen begrip maar landt als waarde bij het begrip waar ze bij hoort. Projectkeuze V1 (plan-begrippen-uit-markeringen, 10 dec 2026): de bron werkt zulke begrippen niet uit en noemt de waarden bij de variabele (M01 h.4, h.6).";

/** Wat de methode van een formulering van deze klasse verwacht; een onbekende klasse verwacht een begrip. */
export function verwacht(klasse: string): Verwachting {
  return VERWACHTING[klasse] ?? "begrip";
}

/** Of een formulering van deze klasse ook als waarde bij een begrip kan landen (V1), in plaats van een eigen begrip. */
export function kanWaarde(klasse: string): boolean {
  return OOK_WAARDE.includes(klasse);
}
