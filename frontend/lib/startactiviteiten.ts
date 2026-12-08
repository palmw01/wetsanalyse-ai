/** Startactiviteiten a–c (G8) op de werkgebiedpagina: het advies bij de aanleiding als voorstel, de set van de jurist
 *  en de redenen bij een afwijking. De lijsten en het advies komen uit de skill (`lib/jasStartactiviteiten.ts`); deze
 *  module rekent alleen wat het blok toont. De api toetst hetzelfde (422 `reden_ontbreekt`). */
import { ACTIVITEITEN, ACTIVITEIT_CODES, AANLEIDINGEN, DOELEN, HOOFDACTIVITEITEN, TYPOLOGIEEN, advies, afwijkingen } from "@/lib/jasStartactiviteiten";
import type { ActiviteitenKeuze } from "@/lib/types";

export type Stand = "geen_advies" | "voorstel" | "overgenomen" | "aangepast";

/** Wat het blok zegt: geen advies (geen aanleiding uit de lijst), een open voorstel, het advies overgenomen, of een
 *  eigen set. Lex beslist niet: zonder keuze van de jurist is het advies een voorstel. */
export function stand(aanleidingCode: string | undefined, keuze: ActiviteitenKeuze | null | undefined): Stand {
  if (keuze) return afwijkingen(keuze.gekozen, aanleidingCode).length ? "aangepast" : "overgenomen";
  return advies(aanleidingCode) ? "voorstel" : "geen_advies";
}

/** De set waarmee het formulier begint: wat de jurist koos, anders het advies, anders niets. */
export function beginset(aanleidingCode: string | undefined, keuze: ActiviteitenKeuze | null | undefined): string[] {
  return keuze?.gekozen ?? advies(aanleidingCode)?.activiteiten ?? [];
}

/** De afwijkingen van het advies die nog geen reden hebben; leeg = de set mag worden opgeslagen. */
export function zonderReden(gekozen: readonly string[], redenen: Record<string, string>, aanleidingCode: string | undefined): string[] {
  return afwijkingen(gekozen, aanleidingCode).filter((c) => !(redenen[c] ?? "").trim());
}

/** De set om op te slaan: in methodevolgorde, met alleen de redenen bij een afwijking. */
export function teBewaren(gekozen: readonly string[], redenen: Record<string, string>, aanleidingCode: string | undefined): ActiviteitenKeuze {
  const af = new Set(afwijkingen(gekozen, aanleidingCode));
  return {
    gekozen: ACTIVITEIT_CODES.filter((c) => gekozen.includes(c)),
    redenen: Object.fromEntries(Object.entries(redenen).filter(([c, r]) => af.has(c) && r.trim()).map(([c, r]) => [c, r.trim()])),
  };
}

/** De activiteiten per hoofdactiviteit, voor de lijst met vinkjes. */
export function perHoofdactiviteit(): { hoofd: string; naam: string; activiteiten: typeof ACTIVITEITEN }[] {
  return Object.entries(HOOFDACTIVITEITEN).map(([hoofd, naam]) => ({
    hoofd, naam, activiteiten: ACTIVITEITEN.filter((a) => a.hoofd === hoofd),
  }));
}

const label = (lijst: { code: string; label: string }[], code: string | undefined) =>
  lijst.find((x) => x.code === code)?.label ?? "";

export const aanleidingLabel = (code: string | undefined) => label(AANLEIDINGEN, code);
export const doelLabels = (codes: readonly string[] | undefined) => (codes ?? []).map((c) => label(DOELEN, c)).filter(Boolean);
export { AANLEIDINGEN, TYPOLOGIEEN, advies };
