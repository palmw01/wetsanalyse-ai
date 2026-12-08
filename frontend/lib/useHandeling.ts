"use client";

import { useCallback, useState } from "react";

import { foutTekst } from "@/lib/api";

/** Een handeling met een knop: bezig zolang ze loopt, de fout als ze mislukt, en daarna altijd `naWijziging` (alles
 *  opnieuw laden, ook na een fout: de stand kan intussen veranderd zijn). `doe` geeft terug of het lukte. Gedeeld door
 *  de koppeling van een scenario (G10d) en het aanvullen en naspelen (G10e). */
export function useHandeling(naWijziging: () => void) {
  const [bezig, setBezig] = useState(false);
  const [fout, setFout] = useState<string | null>(null);
  const doe = useCallback(async (actie: () => Promise<unknown>): Promise<boolean> => {
    setBezig(true);
    setFout(null);
    try {
      await actie();
      return true;
    } catch (e) {
      setFout(foutTekst(e, "Dat lukte niet. Probeer het opnieuw."));
      return false;
    } finally {
      setBezig(false);
      naWijziging();
    }
  }, [naWijziging]);
  return { bezig, fout, doe };
}
