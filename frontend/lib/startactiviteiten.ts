/** Startactiviteiten a–c (G8) op de werkgebiedpagina: aanleiding, context en doel (a, met de codes uit de vaste lijsten
 *  en de tekst die ze toelicht), de projecttypologie (b), het advies bij de aanleiding als voorstel, de set van de jurist
 *  en de redenen bij een afwijking (c). De lijsten en het advies komen uit de skill (`lib/jasStartactiviteiten.ts`); deze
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
export const typologieLabel = (code: string | undefined) => label(TYPOLOGIEEN, code);
export const doelLabels = (codes: readonly string[] | undefined) => (codes ?? []).map((c) => label(DOELEN, c)).filter(Boolean);
/** De eigen toelichting naast gekozen codes. De intake schrijft het label vóór de eigen tekst ("Label. tekst.", bij doelen
 *  "A; B. tekst."), en naast de code is dat dubbel. Labels aan het begin vallen weg, met de leestekens erachter; wat
 *  overblijft is wat de analist er zelf bij schreef (leeg als dat niets was). Zonder labels blijft de tekst staan. */
export function eigenToelichting(tekst: string | null | undefined, labels: readonly string[]): string {
  let t = (tekst ?? "").trim();
  const kandidaten = labels.filter(Boolean).map((l) => l.toLocaleLowerCase("nl"));
  for (let gevonden = true; gevonden && t;) {
    const klein = t.toLocaleLowerCase("nl");
    const l = kandidaten.find((k) => klein.startsWith(k) && !/[\p{L}\p{N}]/u.test(t.charAt(k.length)));
    gevonden = l !== undefined;
    if (l !== undefined) t = t.slice(l.length).replace(/^[\s.;,:]+/, "");
  }
  return t;
}

export { AANLEIDINGEN, DOELEN, TYPOLOGIEEN, advies };

/** Het formulier van het blok: startactiviteit a (aanleiding met toelichting, context, doel met codes en toelichting),
 *  de typologie en (als de jurist hem opende of al koos) de set. */
export type StartConcept = {
  aanleiding: string; aanleidingTekst: string; context: string; doelen: string[]; doelTekst: string;
  typologie: string; set: ActiviteitenKeuze | null;
};

/** Het concept waarmee het formulier begint: wat er nu staat. */
export function startConceptVan(wg: {
  aanleiding_code?: string; aanleiding?: string; context?: string; doel_codes?: string[]; doel?: string; typologie?: string;
  activiteiten?: ActiviteitenKeuze | null;
}): StartConcept {
  return {
    aanleiding: wg.aanleiding_code ?? "", aanleidingTekst: eigenToelichting(wg.aanleiding, wg.aanleiding_code ? [aanleidingLabel(wg.aanleiding_code)] : []), context: wg.context ?? "",
    doelen: DOELEN.map((d) => d.code).filter((c) => (wg.doel_codes ?? []).includes(c)), doelTekst: eigenToelichting(wg.doel, doelLabels(wg.doel_codes)),
    typologie: wg.typologie ?? "", set: wg.activiteiten ?? null,
  };
}

const sleutel = (k: ActiviteitenKeuze) => JSON.stringify([ACTIVITEIT_CODES.filter((c) => k.gekozen.includes(c)),
  Object.keys(k.redenen).sort((a, b) => a.localeCompare(b)).map((c) => [c, k.redenen[c]])]);

/** Is de set in het formulier anders dan wat er staat? Volgorde telt niet mee. */
export function setGewijzigd(nu: ActiviteitenKeuze, was: ActiviteitenKeuze | null): boolean {
  return !was || sleutel(nu) !== sleutel(was);
}

/** Wat *Opslaan* stuurt: alleen wat veranderde. De teksten gaan zonder witruimte aan de randen mee, de doelen in de
 *  volgorde van de lijst. De set gaat alleen mee als de jurist hem wijzigde, gerekend tegen de aanleiding in het
 *  formulier. */
export function wijzigingVan(begin: StartConcept, nu: StartConcept, keuze: ActiviteitenKeuze | null): {
  aanleiding_code?: string; aanleiding?: string; context?: string; doel_codes?: string[]; doel?: string;
  typologie?: string; activiteiten?: ActiviteitenKeuze;
} {
  const tekst = (a: string, b: string) => a.trim() !== b.trim();
  const doelen = DOELEN.map((d) => d.code).filter((c) => nu.doelen.includes(c));
  return {
    ...(nu.aanleiding !== begin.aanleiding ? { aanleiding_code: nu.aanleiding } : {}),
    ...(tekst(nu.aanleidingTekst, begin.aanleidingTekst) ? { aanleiding: nu.aanleidingTekst.trim() } : {}),
    ...(tekst(nu.context, begin.context) ? { context: nu.context.trim() } : {}),
    ...(doelen.join() !== begin.doelen.join() ? { doel_codes: doelen } : {}),
    ...(tekst(nu.doelTekst, begin.doelTekst) ? { doel: nu.doelTekst.trim() } : {}),
    ...(nu.typologie !== begin.typologie ? { typologie: nu.typologie } : {}),
    ...(nu.set && setGewijzigd(nu.set, keuze)
      ? { activiteiten: teBewaren(nu.set.gekozen, nu.set.redenen, nu.aanleiding || undefined) } : {}),
  };
}

/** De afwijkingen zonder reden die *Opslaan* tegenhouden: alleen als de set in het formulier veranderde. */
export function openRedenen(nu: StartConcept, keuze: ActiviteitenKeuze | null): string[] {
  return nu.set && setGewijzigd(nu.set, keuze) ? zonderReden(nu.set.gekozen, nu.set.redenen, nu.aanleiding || undefined) : [];
}
