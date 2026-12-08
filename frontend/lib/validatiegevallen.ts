import type { RegelBerekend } from "./regels";

// Validatiegevallen (G16, stap 1; api `app/validatiegevallen.py`): de beoordeelde voorbeelden van de afleidingsregels en
// de begrippen van een werkgebied, als lijst om een uitvoeringssysteem of een eigen toets mee te voeden. Alleen lezen; het
// oordeel valt op de regel of het begrip zelf.

export interface Validatiegeval {
  soort: "regel" | "begrip";
  id: string;
  naam: string;
  status: string;
  /** De regel of het begrip is geaccordeerd. */
  goedgekeurd: boolean;
  nr: number;
  geval: string;
  invoer: string;
  waarden: { begrip: string; waarde: string }[];
  uitkomst: string;
  oordeel: "juist" | "onjuist" | "kan_niet" | "wel" | "niet";
  beoordeeld_door: string;
  reden: string;
  /** Wat de evaluator uitrekent (G16 stap 2, `regel_rekenen`), alleen bij een regel; een voorspelling, geen oordeel. */
  berekend: RegelBerekend | null;
  /** Een zin als de berekening afwijkt van de uitkomst van het voorbeeld (een signaal). Een oudere api stuurt het niet. */
  berekend_wijkt_af?: string | null;
}

export interface Validatiegevallen {
  schema: string;
  werkgebied_id: string;
  werkgebied: string;
  op: string;
  telling: { totaal: number; goedgekeurd: number };
  gevallen: Validatiegeval[];
}

export const OORDEEL_LABEL: Record<Validatiegeval["oordeel"], string> = {
  juist: "Juist", onjuist: "Onjuist", kan_niet: "Doet zich niet voor", wel: "Valt eronder", niet: "Valt er niet onder",
};

/** Een oordeel draagt een toon: wat klopt groen, wat niet klopt geel, het andere neutraal. */
export const OORDEEL_TOON: Record<Validatiegeval["oordeel"], "groen" | "geel" | "neutraal"> = {
  juist: "groen", wel: "groen", onjuist: "geel", niet: "neutraal", kan_niet: "neutraal",
};

/** De gevallen per regel of begrip, in de volgorde van de api; per groep het aantal en of hij goedgekeurd is. */
export function perObject(gevallen: Validatiegeval[]): { soort: Validatiegeval["soort"]; id: string; naam: string;
  goedgekeurd: boolean; gevallen: Validatiegeval[] }[] {
  const uit = new Map<string, { soort: Validatiegeval["soort"]; id: string; naam: string; goedgekeurd: boolean;
    gevallen: Validatiegeval[] }>();
  for (const g of gevallen) {
    const k = `${g.soort}:${g.id}`;
    if (!uit.has(k)) uit.set(k, { soort: g.soort, id: g.id, naam: g.naam, goedgekeurd: g.goedgekeurd, gevallen: [] });
    uit.get(k)!.gevallen.push(g);
  }
  return [...uit.values()];
}

/** Eén geval in één zin: "Geval 1: termijn = 3 → 300 euro". */
export function gevalZin(g: Validatiegeval): string {
  const invoer = g.invoer || g.waarden.map((w) => `${w.begrip} = ${w.waarde}`).join(", ");
  const kop = g.soort === "regel" ? `Voorbeeld ${g.nr}${g.geval ? ` (geval ${g.geval})` : ""}` : `Voorbeeld ${g.nr}`;
  return `${kop}: ${invoer}${g.uitkomst ? ` → ${g.uitkomst}` : ""}`;
}
