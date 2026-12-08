// Het traceerbaarheidsoverzicht van een werkgebied (G4, plan methode-gaten fase 3 §4; api `app/werkgebied_herleiding.py`):
// elk begrip, elke regel, elk open punt en elke scenariostap met de ketens tot zijn bronnode. Afgeleid door de api, niet
// opgeslagen; de werkplek leest alleen. Zuiver, zodat vitest het zonder DOM toetst.

import {
  artefactPad, begripPad, bronPad, deelvraagPad, elementPad, projectPad, regelPad, scenarioPad,
} from "./werkgebiedPaden";

export const INGANGEN = [
  { key: "soort", label: "Per soort" },
  { key: "scenario", label: "Per scenario" },
] as const;
export type Ingang = (typeof INGANGEN)[number]["key"];

export type SchakelSoort =
  | "begrip" | "regel" | "open_punt" | "stap" | "markering" | "bronselectie" | "bronnode" | "deelvraag" | "werkgebied"
  | "lezing" | "stuk";

export interface Schakel {
  soort: SchakelSoort;
  id: string;
  label: string;
  /** De rol van de schakel in de keten: de rol van een koppeling of drager, "rechtsfeit", "bron", "grondslag" … */
  rol?: string;
  stand?: string;
  /** Een geval van een regel. */
  geval?: string;
  /** Een stap: het scenario waarin hij staat. */
  scenario_id?: string;
  // Alleen bij een bronnode:
  jci?: string;
  url?: string;
  vindplaats?: string;
  artikel?: string;
  lid?: string;
  /** De rol in de bronselectie van het werkgebied: `analyseren`, `context`, of leeg (buiten de bronselectie). */
  rol_bronselectie?: string;
}

export interface HerleidingRij {
  soort: "begrip" | "regel" | "open_punt" | "stap";
  id: string;
  label: string;
  stand: string;
  scenario_id?: string;
  zonder_bron: boolean;
  /** De labels van de contextbronnen waarop het resultaat rust (het gat `rust_op_contextbron`). */
  rust_op_contextbron: string[];
  bronnen: Schakel[];
  ketens: Schakel[][];
}

export interface HerleidingGroep {
  soort: string;
  id: string;
  label: string;
  stand?: string;
  rijen: HerleidingRij[];
}

export interface Herleiding {
  schema: string;
  werkgebied_id: string;
  werkgebied: string;
  ingang: Ingang;
  op: string;
  telling: { rijen: number; zonder_bron: number; rust_op_contextbron: number };
  groepen: HerleidingGroep[];
}

export function isIngang(s: string | null | undefined): s is Ingang {
  return INGANGEN.some((i) => i.key === s);
}

/** De vorm die de werkplek nodig heeft; een antwoord zonder groepen of telling is een fout, geen leeg overzicht. */
export function parseHerleiding(x: unknown): Herleiding {
  const h = x as Herleiding | null;
  if (!h || !Array.isArray(h.groepen) || typeof h.telling?.rijen !== "number"
      || h.groepen.some((g) => !Array.isArray(g?.rijen) || g.rijen.some((r) => !Array.isArray(r?.ketens)))) {
    throw new Error("Het overzicht van de herleiding heeft een onbekende vorm.");
  }
  return h;
}

export const SCHAKEL_LABEL: Record<SchakelSoort, string> = {
  begrip: "Begrip", regel: "Regel", open_punt: "Open punt", stap: "Stap", markering: "Markering",
  bronselectie: "Bronselectie", bronnode: "Bron", deelvraag: "Deelvraag", werkgebied: "Werkgebied", lezing: "Lezing",
  stuk: "Stuk",
};

export const ROL_BRONSELECTIE_LABEL: Record<string, string> = {
  analyseren: "om te analyseren", context: "context", "": "buiten de bronselectie",
};

/** De pagina van een schakel: elke schakel linkt naar zijn eigen object, een bronnode naar de wettekst. Een stuk naast
 *  de wet heeft hier geen pagina. */
export function schakelHref(werkgebiedId: string, s: Schakel): string | null {
  switch (s.soort) {
    case "begrip": return begripPad(werkgebiedId, s.id);
    case "regel": return regelPad(werkgebiedId, s.id);
    case "open_punt": return artefactPad(werkgebiedId, "open-punten");
    case "lezing": return artefactPad(werkgebiedId, "open-punten");
    case "stap": return s.scenario_id ? `${scenarioPad(werkgebiedId, s.scenario_id)}#stap-${encodeURIComponent(s.id)}` : null;
    case "markering": return elementPad(s.id, werkgebiedId);
    case "bronnode": return bronPad(s.id, werkgebiedId);
    case "bronselectie": return artefactPad(werkgebiedId, "bronselectie");
    case "deelvraag": return deelvraagPad(werkgebiedId, s.id);
    case "werkgebied": return projectPad(werkgebiedId);
    default: return null;
  }
}

/** De pagina van het resultaat van een rij zelf. */
export function rijHref(werkgebiedId: string, r: HerleidingRij): string | null {
  return schakelHref(werkgebiedId, { soort: r.soort, id: r.id, label: r.label, scenario_id: r.scenario_id });
}

/** Wat een schakel naast zijn naam draagt: de rol, het geval, en bij een bronnode de rol in de bronselectie. */
export function schakelMeta(s: Schakel): string {
  const delen = [s.rol, s.geval ? `geval ${s.geval}` : ""];
  if (s.soort === "bronnode") delen.push(ROL_BRONSELECTIE_LABEL[s.rol_bronselectie ?? ""] ?? s.rol_bronselectie ?? "");
  return delen.filter(Boolean).join(" · ");
}
