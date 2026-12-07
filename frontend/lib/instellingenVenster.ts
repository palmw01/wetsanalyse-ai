"use client";

import { LIJST_PARAMS } from "./aanpassingen";
import { INSTELLINGEN_PARAM, type TabKey } from "./instellingen";
import { openParamVenster, sluitParamVenster, wisselParamVenster, type ParamWijziging } from "./paramVenster";

/** Openen, van tab wisselen en sluiten van het instellingenvenster: een venster aan `?instellingen=` (`lib/paramVenster.ts`,
 *  de mechaniek van elk venster aan een parameter). Openen zet een stap in de geschiedenis, zodat de terugknop het venster
 *  sluit; een tabwissel vervangt die stap, zodat terug niet langs elke tab loopt. */

type LijstStand = Partial<Record<(typeof LIJST_PARAMS)[number], string | null>>;

/** De parameters met het venster op deze tab, of dicht. De stand van een lijst in Aanpassingen (`LIJST_PARAMS`) hoort bij
 *  één tab en valt bij een wissel weg; `lijst` zet hem voor de nieuwe tab. */
function paramsMet(key: TabKey | null, lijst: LijstStand = {}): ParamWijziging {
  const uit: ParamWijziging = Object.fromEntries(LIJST_PARAMS.map((p) => [p, null]));
  uit[INSTELLINGEN_PARAM] = key;
  if (key) for (const [p, w] of Object.entries(lijst)) if (w) uit[p] = w;
  return uit;
}

export function openInstellingen(key: TabKey) {
  openParamVenster(paramsMet(key));
}

export function kiesInstellingenTab(key: TabKey, lijst: LijstStand = {}) {
  wisselParamVenster(paramsMet(key, lijst));
}

/** De stand van de lijst op de huidige tab bijwerken (een zoekterm, een segment, een geopend onderdeel), zonder stap in
 *  de geschiedenis. `null` haalt een parameter weg. */
export function zetLijstStand(wijziging: LijstStand) {
  wisselParamVenster(wijziging);
}

/** Sluiten: terug naar de stap van vóór het openen, als die er is. Kwam je binnen met de parameter al in de URL (een link
 *  of een doorverwijzing), dan valt alleen de parameter weg en blijf je op de pagina. */
export function sluitInstellingen() {
  sluitParamVenster([INSTELLINGEN_PARAM, ...LIJST_PARAMS]);
}
