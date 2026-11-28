import { useState } from "react";

/** Reageer tijdens het renderen op een wissel van `waarden` (React: "state aanpassen als een prop verandert", zonder
 *  effect). `bij` draait in dezelfde render als de wissel, één keer per wissel, met de vorige waarden; de eerste render
 *  telt niet als wissel. Vergelijkt per plek met `!==`, dus geef stabiele waarden mee, geen vers object per render.
 *
 *  `bij` mag state van het component zetten: React rendert dan meteen opnieuw, vóór er iets in beeld komt. */
export function useBijWissel<T extends readonly unknown[]>(waarden: T, bij: (vorige: T) => void): void {
  const [vorige, setVorige] = useState(waarden);
  if (waarden.length !== vorige.length || waarden.some((w, i) => w !== vorige[i])) {
    setVorige(waarden);
    bij(vorige);
  }
}
