// De begrippentabel (plan begrippen-uit-markeringen, S2): de werkweergave van activiteit 3a, naar de tabel van de
// leidraad. Eén rij per begrip of kandidaatbegrip, niet per element, in de volgorde van de methode: eerst de sokkel
// (subjecten en objecten), dan betrekkingen en feiten, dan variabelen, tijd en parameters, dan de regels. Wat geen eigen
// begrip krijgt (operatoren, voorwaarden, brondefinities, overig) staat in eigen blokken eronder. Zuiver, zodat vitest
// het zonder DOM toetst.

import { aantal } from "./aantal";
import { jasVolgorde } from "./jas";
import { normTerm } from "./begripTermen";
import type { Betekenisgroep, BegripSamenvatting, Dekking, DekkingElement, GroepenAntwoord } from "./types";

export type BlokId = "sokkel" | "betrekkingen" | "variabelen" | "regels" | "voorwaarden" | "definities" | "operatoren" | "overig";

export interface Blok {
  id: BlokId;
  kop: string;
  uitleg: string;
  /** Blokken zonder eigen begrip staan ingeklapt. */
  ingeklapt: boolean;
  klassen: readonly string[];
}

/** De volgorde van de methode (M03 begrippentabel; M01 h.4: eerst de sokkel, dan wat erop rust). */
export const BLOKKEN: readonly Blok[] = [
  { id: "sokkel", kop: "Subjecten en objecten", uitleg: "De sokkel: wie en waarover. Begin hier.", ingeklapt: false,
    klassen: ["Rechtssubject", "Rechtsobject"] },
  { id: "betrekkingen", kop: "Rechtsbetrekkingen en rechtsfeiten", uitleg: "Wat tussen de subjecten geldt, en wat het doet ontstaan of eindigen.",
    ingeklapt: false, klassen: ["Rechtsbetrekking", "Rechtsfeit"] },
  { id: "variabelen", kop: "Variabelen, tijd en parameters", uitleg: "Een waarde of duur landt als waarde bij haar begrip, niet als eigen begrip.",
    ingeklapt: false, klassen: ["Variabele en variabelewaarde", "Tijdsaanduiding", "Parameter en parameterwaarde", "Plaatsaanduiding"] },
  { id: "regels", kop: "Regels", uitleg: "Een afleidingsregel benoemt wat hij bepaalt; de regel zelf werk je uit bij de afleidingsregels.",
    ingeklapt: false, klassen: ["Afleidingsregel", "Delegatiebevoegdheid en delegatie-invulling"] },
  { id: "definities", kop: "Brondefinities", uitleg: "Een brondefinitie is de definitie van een begrip, geen eigen begrip.", ingeklapt: true,
    klassen: ["Brondefinitie"] },
  { id: "voorwaarden", kop: "Voorwaarden", uitleg: "Een voorwaarde krijgt een omschrijving bij haar drager.", ingeklapt: true,
    klassen: ["Voorwaarde"] },
  { id: "operatoren", kop: "Operatoren", uitleg: "Een operator is een generiek begrip of krijgt geen begrip.", ingeklapt: true,
    klassen: ["Operator"] },
  { id: "overig", kop: "Overig", uitleg: "Elementen zonder bekende klasse.", ingeklapt: true, klassen: [] },
];

export function blokVan(klasse: string | undefined): BlokId {
  return BLOKKEN.find((b) => b.klassen.includes(klasse?.trim() ?? ""))?.id ?? "overig";
}

/** Waar een rij staat in het werk: een voorstel van Lex, een term zonder voorstel, een begrip dat er is (concept), een
 *  begrip dat af is (geaccordeerd), of iets wat geen begrip krijgt (bij de drager, buiten behandeling). */
export type RijStand = "voorstel" | "kandidaat" | "aangenomen" | "af" | "geen";

export const RIJSTAND_LABEL: Record<RijStand, string> = {
  voorstel: "voorstel van Lex",
  kandidaat: "nog geen voorstel",
  aangenomen: "aangenomen",
  af: "begrip af",
  geen: "landt elders",
};

export const RIJSTAND_VOLGORDE: readonly RijStand[] = ["voorstel", "kandidaat", "aangenomen", "af", "geen"];

export interface TabelRij {
  /** `begrip:<id>`, `groep:<id>`, `term:<blok>:<term>` of `geen:<blok>`. */
  sleutel: string;
  soort: "begrip" | "groep" | "term" | "geen";
  naam: string;
  klasse: string;
  blok: BlokId;
  stand: RijStand;
  aandacht?: "groen" | "geel";
  elementen: DekkingElement[];
  /** Het aantal verschillende bronnodes (vindplaatsen) onder de rij, uit de groep; voor een begrip of term onbekend. */
  bronnen?: number;
  begrip?: BegripSamenvatting;
  groep?: Betekenisgroep;
  /** Wat de poort nog mist (maat 2, begrip af). Leeg bij een begrip dat af is. */
  mist: string[];
}

function meestVoorkomend(klassen: string[]): string {
  const tel = new Map<string, number>();
  for (const k of klassen) if (k) tel.set(k, (tel.get(k) ?? 0) + 1);
  return [...tel.entries()].sort((a, b) => b[1] - a[1] || jasVolgorde(a[0]) - jasVolgorde(b[0]))[0]?.[0] ?? "";
}

const OPEN = (g: Betekenisgroep) => g.besluit === "open" || g.besluit === "geparkeerd";

/** Alle rijen van de tabel. Elk element van de dekking staat in precies één rij: bij zijn begrip (de eerste dragende
 *  koppeling, anders de eerste), anders in de open groep van Lex, anders onder zijn term, anders (bij de drager of buiten
 *  behandeling) in de rij *landt elders* van zijn blok. */
export function tabelRijen(dekking: Dekking | null, begrippen: readonly BegripSamenvatting[], groepen: GroepenAntwoord | null): TabelRij[] {
  if (!dekking) return [];
  const perElement = new Map(dekking.elementen.map((e) => [e.element_id, e]));
  const geplaatst = new Set<string>();
  const rijen: TabelRij[] = [];

  // 1. Begrippen: elk niet-vervangen begrip, met de elementen die eraan landen.
  const begripVan = new Map<string, string>();
  for (const e of dekking.elementen) {
    const k = e.begrippen.find((b) => b.rol !== "context" && b.rol !== "waarde") ?? e.begrippen[0];
    if (k) begripVan.set(e.element_id, k.begrip_id);
  }
  for (const b of begrippen) {
    if (b.status === "vervangen" || b.regelbegrip) continue;
    const elementen = dekking.elementen.filter((e) => begripVan.get(e.element_id) === b.id);
    elementen.forEach((e) => geplaatst.add(e.element_id));
    const klasse = b.klasse?.klasse || meestVoorkomend(elementen.map((e) => e.klasse));
    rijen.push({
      sleutel: `begrip:${b.id}`, soort: "begrip", naam: b.inhoud.naam, klasse, blok: blokVan(klasse),
      stand: b.status === "geaccordeerd" ? "af" : "aangenomen", elementen, begrip: b,
      mist: b.status === "geaccordeerd" ? [] : b.accorderen?.redenen ?? [],
    });
  }
  // Een regelbegrip ("bepalen …") staat bij de regels: zijn elementen landen, maar geen rij in deze tabel.
  for (const b of begrippen) if (b.regelbegrip) for (const e of dekking.elementen) if (begripVan.get(e.element_id) === b.id) geplaatst.add(e.element_id);

  // 2. Open groepen van Lex.
  for (const g of (groepen?.groepen ?? []).filter(OPEN)) {
    const elementen = g.leden.map((l) => perElement.get(l.element_id)).filter((e): e is DekkingElement => !!e && !geplaatst.has(e.element_id));
    if (!elementen.length) continue;
    elementen.forEach((e) => geplaatst.add(e.element_id));
    const klasse = meestVoorkomend(elementen.map((e) => e.klasse));
    rijen.push({
      sleutel: `groep:${g.id}`, soort: "groep", naam: g.kaart?.naam || g.voorstel.naam, klasse, blok: blokVan(klasse),
      stand: "voorstel", aandacht: g.aandacht, elementen, groep: g,
      bronnen: new Set(g.leden.map((l) => l.vindplaats)).size, mist: g.poort_vooraf?.redenen ?? [],
    });
  }

  // 3. Wat nog te verwerken is zonder voorstel: per blok één rij per term.
  const perTerm = new Map<string, DekkingElement[]>();
  const elders = new Map<BlokId, DekkingElement[]>();
  for (const e of dekking.elementen) {
    if (geplaatst.has(e.element_id)) continue;
    const blok = blokVan(e.klasse);
    if (e.stand === "bij_drager" || e.stand === "buiten_behandeling" || e.stand === "gekoppeld") {
      elders.set(blok, [...(elders.get(blok) ?? []), e]);
      continue;
    }
    const k = `${blok}\u0000${normTerm(e.tekst)}`;
    perTerm.set(k, [...(perTerm.get(k) ?? []), e]);
  }
  for (const [k, elementen] of perTerm) {
    const [blok, term] = k.split("\u0000") as [BlokId, string];
    rijen.push({
      sleutel: `term:${blok}:${term}`, soort: "term", naam: elementen[0].tekst.trim(), klasse: meestVoorkomend(elementen.map((e) => e.klasse)),
      blok, stand: "kandidaat", elementen, mist: [],
    });
  }
  for (const [blok, elementen] of elders) {
    rijen.push({ sleutel: `geen:${blok}`, soort: "geen", naam: "Landt elders", klasse: "", blok, stand: "geen", elementen, mist: [] });
  }
  return rijen;
}

export interface TabelFilter {
  stand: RijStand | "alle";
  klasse: string | "alle";
}

export function filterRijen(rijen: readonly TabelRij[], f: TabelFilter): TabelRij[] {
  return rijen.filter((r) => (f.stand === "alle" || r.stand === f.stand)
    && (f.klasse === "alle" || r.klasse === f.klasse || r.elementen.some((e) => e.klasse === f.klasse)));
}

const STAND_GEWICHT: Record<RijStand, number> = { voorstel: 0, kandidaat: 1, aangenomen: 2, af: 3, geen: 4 };

/** "Klaar om uit te werken" eerst (plan, *Aansluiting op het uitwerken*): binnen een stand een begrip met minder open
 *  redenen eerst, zodat definities op elkaar voortbouwen; daarna de grootste rij, dan op naam. */
function rijVolgorde(a: TabelRij, b: TabelRij): number {
  return STAND_GEWICHT[a.stand] - STAND_GEWICHT[b.stand]
    || (a.stand === "aangenomen" ? a.mist.length - b.mist.length : 0)
    || b.elementen.length - a.elementen.length
    || a.naam.localeCompare(b.naam, "nl");
}

/** De rijen per blok, in de volgorde van de methode; een blok zonder rijen valt weg. */
export function perBlok(rijen: readonly TabelRij[]): { blok: Blok; rijen: TabelRij[] }[] {
  return BLOKKEN.map((blok) => ({ blok, rijen: rijen.filter((r) => r.blok === blok.id).sort(rijVolgorde) }))
    .filter((b) => b.rijen.length > 0);
}

/** De groene voorstellen van een blok die in één keer aan te nemen zijn, met het aantal markeringen. */
export function groeneVoorstellen(rijen: readonly TabelRij[]): { rijen: TabelRij[]; markeringen: number } {
  const groen = rijen.filter((r) => r.soort === "groep" && r.aandacht === "groen" && r.groep?.besluit === "open");
  return { rijen: groen, markeringen: groen.reduce((n, r) => n + r.elementen.length, 0) };
}

/** De teller bovenaan: de landing (maat 1) en hoeveel begrippen af zijn (maat 2). */
export function landingTeller(d: Dekking | null): { geland: number; totaal: number; begrippenAf: number; begrippen: number } | null {
  if (!d) return null;
  const geland = d.geland ?? (d.totalen.gekoppeld + d.totalen.bij_drager + d.totalen.buiten_behandeling);
  return { geland, totaal: d.totaal, begrippenAf: d.begrippen?.af ?? 0, begrippen: d.begrippen?.totaal ?? 0 };
}

/** De klassen die in de tabel voorkomen, in JAS-volgorde, voor het filter. */
export function klassenIn(rijen: readonly TabelRij[]): string[] {
  return [...new Set(rijen.flatMap((r) => r.elementen.map((e) => e.klasse)).filter(Boolean))].sort((a, b) => jasVolgorde(a) - jasVolgorde(b));
}

/** De uitwerking van een begrip in één regel (de kolom *uitwerking*): wat er staat. */
export function uitwerking(b: BegripSamenvatting | undefined): string[] {
  if (!b) return [];
  const i = b.inhoud;
  return [
    i.definitie ? `definitie${i.definitie_herkomst ? ` (${i.definitie_herkomst})` : ""}` : "",
    i.uitleg ? "uitleg" : "",
    i.voorbeelden?.length ? aantal(i.voorbeelden.length, "voorbeeld", "voorbeelden") : "",
    i.kenmerk_van ? "kenmerk van" : "",
    i.waardebereik ? "waardebereik" : "",
  ].filter(Boolean);
}
