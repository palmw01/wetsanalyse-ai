"use client";

import { useCallback, useEffect, useState } from "react";

import { foutTekst, haalScenario, lijstScenarios } from "@/lib/api";
import type { Scenario } from "@/lib/scenario";
import { isRevisieConflict } from "@/lib/werkgebied";

export type ScenarioMelding = { type: "bevestiging" | "waarschuwing"; tekst: string } | null;

/** Eén juridisch scenario, zoals de pagina en het paneel het delen (de vorm van `useRegel`). Alle mutaties lopen via
 *  `muteer`, met de revisie in beeld: een 412 laadt de nieuwste stand en zegt dat, de handeling wordt niet stil opnieuw
 *  uitgevoerd. Een opname (een oude versie) laadt niets en muteert niets. */
export function useScenario({ werkgebiedId, scenarioId, opname }: { werkgebiedId: string; scenarioId: string; opname?: Scenario }) {
  const [scenario, setScenario] = useState<Scenario | null>(opname ?? null);
  const [fout, setFout] = useState<string | null>(null);
  const [verwijderd, setVerwijderd] = useState(false);
  const [melding, setMelding] = useState<ScenarioMelding>(null);
  const [bezig, setBezig] = useState(false);
  const [lading, setLading] = useState(0);

  useEffect(() => {
    if (opname) return;
    let levend = true;
    haalScenario(werkgebiedId, scenarioId)
      .then((s) => { if (levend) { setScenario(s); setFout(null); } })
      .catch((e) => levend && setFout(foutTekst(e, "Het scenario kon niet worden geladen.")));
    return () => { levend = false; };
  }, [werkgebiedId, scenarioId, opname, lading]);

  const laad = useCallback(() => setLading((n) => n + 1), []);

  /** `actie` krijgt de revisie in beeld; geeft ze een scenario terug, dan is dat de nieuwe stand, anders is het weg. */
  const muteer = useCallback(async (actie: (revisie: number) => Promise<Scenario | void>, gelukt?: string): Promise<boolean> => {
    if (!scenario || opname) return false;
    setMelding(null);
    setBezig(true);
    try {
      const nu = await actie(scenario.revisie);
      if (nu) setScenario(nu);
      else { setScenario(null); setVerwijderd(true); }
      if (gelukt) setMelding({ type: "bevestiging", tekst: gelukt });
      return true;
    } catch (e) {
      if (isRevisieConflict(e)) {
        laad();
        setMelding({ type: "waarschuwing", tekst: "Iemand anders wijzigde dit scenario net. De nieuwste stand staat nu in beeld; kijk of je wijziging nog nodig is." });
      } else setMelding({ type: "waarschuwing", tekst: foutTekst(e) });
      return false;
    } finally {
      setBezig(false);
    }
  }, [scenario, opname, laad]);

  return { scenario, fout, verwijderd, melding, bezig, laad, muteer, alleenLezen: !!opname };
}

export type ScenarioStand = ReturnType<typeof useScenario>;

/** De scenario's van een werkgebied, het happy scenario eerst (de api sorteert). */
export function useScenarios(werkgebiedId: string, opname?: Scenario[]) {
  const [scenarios, setScenarios] = useState<Scenario[] | null>(opname ?? null);
  const [fout, setFout] = useState<string | null>(null);
  const [lading, setLading] = useState(0);
  useEffect(() => {
    if (opname) return;
    let levend = true;
    lijstScenarios(werkgebiedId).then((s) => { if (levend) { setScenarios(s); setFout(null); } })
      .catch((e) => levend && setFout(foutTekst(e, "De scenario's konden niet worden geladen.")));
    return () => { levend = false; };
  }, [werkgebiedId, opname, lading]);
  return { scenarios, setScenarios, fout, laad: useCallback(() => setLading((n) => n + 1), []) };
}
