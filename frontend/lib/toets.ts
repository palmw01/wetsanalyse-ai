// De werkgebiedtoets (G5, plan methode-gaten fase 3 §5; api `app/werkgebied_toets.py`): per aspect van de
// kwaliteitsrubriek (skill `references/kwaliteit.md`) een oordeel, met de items die aandacht vragen en een link naar het
// object. Afgeleid door de api, niet opgeslagen; de werkplek leest alleen. Zuiver, zodat vitest het zonder DOM toetst.

import type { StatusToon } from "@/components/ui/Lijst";
import { scenarioPad } from "./werkgebiedPaden";
import { schakelHref } from "./herleiding";

export const OORDELEN = ["voldoende", "tekort", "niet_beoordeelbaar", "niet_van_toepassing"] as const;
export type Oordeel = (typeof OORDELEN)[number];

export type ToetsObjectSoort =
  | "begrip" | "regel" | "open_punt" | "stap" | "scenario" | "deelvraag" | "bepaling" | "werkgebied";

export interface ToetsObject {
  soort: ToetsObjectSoort;
  id: string;
  /** Een stap: het scenario waarin hij staat. */
  scenario_id?: string;
}

export interface ToetsItem {
  label: string;
  punten: string[];
  object: ToetsObject;
}

export interface ToetsAspect {
  sleutel: string;
  aspect: string;
  toetst: string;
  oordeel: Oordeel;
  zin: string;
  door_jurist: boolean;
  items: ToetsItem[];
  informatie: string[];
}

export interface WerkgebiedToets {
  schema: string;
  werkgebied_id: string;
  werkgebied: string;
  revisie: number;
  op: string;
  samenvatting: Record<Oordeel, number> & { tekst: string; toelichting: string };
  zonder_bron: number;
  aspecten: ToetsAspect[];
}

/** De vorm die de werkplek nodig heeft; een antwoord zonder aspecten of met een onbekend oordeel is een fout. */
export function parseWerkgebiedToets(x: unknown): WerkgebiedToets {
  const t = x as WerkgebiedToets | null;
  if (!t || !Array.isArray(t.aspecten) || typeof t.samenvatting?.tekst !== "string"
      || t.aspecten.some((a) => !OORDELEN.includes(a?.oordeel) || !Array.isArray(a.items) || !Array.isArray(a.informatie))) {
    throw new Error("De toets heeft een onbekende vorm.");
  }
  return t;
}

/** Het label van een oordeel: wat de jurist beoordeelt heet zo, niet "niet beoordeelbaar". */
export const OORDEEL_LABEL: Record<Oordeel, string> = {
  voldoende: "voldoende", tekort: "tekort", niet_beoordeelbaar: "door de jurist", niet_van_toepassing: "niet van toepassing",
};

/** Groen alleen bij voldoende, geel bij tekort; wat de code niet beoordeelt draagt geen oordeel. */
export const OORDEEL_TOON: Record<Oordeel, StatusToon> = {
  voldoende: "groen", tekort: "geel", niet_beoordeelbaar: "neutraal", niet_van_toepassing: "neutraal",
};

export const OBJECT_LABEL: Record<ToetsObjectSoort, string> = {
  begrip: "Begrip", regel: "Regel", open_punt: "Open punt", stap: "Stap", scenario: "Scenario", deelvraag: "Deelvraag",
  bepaling: "Bepaling", werkgebied: "Werkgebied",
};

/** De pagina van het object van een item: dezelfde paden als de herleiding; een bepaling opent de wettekst. */
export function objectHref(werkgebiedId: string, o: ToetsObject): string | null {
  if (o.soort === "scenario") return scenarioPad(werkgebiedId, o.id);
  return schakelHref(werkgebiedId, {
    soort: o.soort === "bepaling" ? "bronnode" : o.soort, id: o.id, label: "", scenario_id: o.scenario_id,
  });
}

/** Een aspect met een tekort staat open; de rest ingeklapt. */
export function openBijStart(a: ToetsAspect): boolean {
  return a.oordeel === "tekort";
}
