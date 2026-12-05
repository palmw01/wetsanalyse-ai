"use client";

import { openParamVenster, sluitParamVenster, wisselParamVenster } from "./paramVenster";
import { WETSANALYSE_PARAM, type StapKey } from "./wetsanalyseUitleg";

/** Openen, van stap wisselen en sluiten van de uitleg van de methode: een venster aan `?wetsanalyse=` (`lib/paramVenster.ts`).
 *  De enige ingang is nu `/wetsanalyse` in de werkplek (besluit gebruiker 5 dec 2026). */
export function openWetsanalyse(stap: StapKey = "start") {
  openParamVenster({ [WETSANALYSE_PARAM]: stap });
}

export function kiesWetsanalyseStap(stap: StapKey) {
  wisselParamVenster({ [WETSANALYSE_PARAM]: stap });
}

export function sluitWetsanalyse() {
  sluitParamVenster([WETSANALYSE_PARAM]);
}
