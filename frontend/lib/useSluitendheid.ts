"use client";

import { useEffect, useState } from "react";

import { haalSluitendheid, type Sluitendheid } from "@/lib/diagram2c";

/** De maat per bepaling voor de kop van de annotatie (skill relaties.md §De maat per bepaling). Opnieuw bij elke nieuwe
 *  revisie (`versie`); faalt stil: zonder maat staat er geen label, nooit een fout in de kop. Zonder `aan` (een oude
 *  versie, de rondleiding) haalt hij niets. */
export function useSluitendheid(bronIri: string, versie: string, aan: boolean): Sluitendheid | undefined {
  const [stand, setStand] = useState<{ sleutel: string; s: Sluitendheid }>();
  const sleutel = `${bronIri}|${versie}`;
  useEffect(() => {
    if (!aan || !bronIri) return;
    let actueel = true;
    // Een antwoord in een andere vorm (een oudere api, een nep-api) geeft geen label, geen fout.
    haalSluitendheid(bronIri).then((s) => {
      if (actueel && s && typeof s.markeringen === "number" && Array.isArray(s.gaten)) setStand({ sleutel, s });
    }).catch(() => undefined);
    return () => { actueel = false; };
  }, [aan, bronIri, sleutel]);
  return aan && stand ? stand.s : undefined;
}
