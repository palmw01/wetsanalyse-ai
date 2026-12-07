"use client";

import { openParamVenster, sluitParamVenster, wisselParamVenster } from "./paramVenster";
import { WETSANALYSE_PARAM, type VensterStand } from "./wetsanalyseUitleg";

/** Openen, inzoomen op een stap (of terug naar de plaat) en sluiten van de uitleg van de methode: een venster aan
 *  `?wetsanalyse=` (`lib/paramVenster.ts`). Openen begint op de overzichtsplaat. De enige ingang is nu `/wetsanalyse` in de
 *  werkplek (besluit gebruiker 5 dec 2026). */
export function openWetsanalyse(stand: VensterStand = "overzicht") {
  openParamVenster({ [WETSANALYSE_PARAM]: stand });
}

export function kiesWetsanalyseStand(stand: VensterStand) {
  wisselParamVenster({ [WETSANALYSE_PARAM]: stand });
}

export function sluitWetsanalyse() {
  sluitParamVenster([WETSANALYSE_PARAM]);
}
