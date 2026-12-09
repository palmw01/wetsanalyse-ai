/** De hele kennisgraaf ophalen (`GET /v1/annotatie/graaf` via de v2-proxy), in twee delen.
 *
 *  De wettekst (`deel=wettekst`: structuur en verwijzingen, ~35 MB JSON, ~1 MB gecomprimeerd) verandert alleen bij een
 *  import; de annotaties (`deel=annotaties`) bij elke beoordeling, en zijn een fractie daarvan. Eerst haalde elke
 *  annotatiewijziging de hele graaf opnieuw op. Nu bewaart de werkplek de wettekst per keuze van regelingen zolang de
 *  `versie` dezelfde is (één per sessie, gedeeld door elk paneel), en haalt hij daarna alleen de annotaties. */
import { nodeError } from "@/lib/annotatieNode";
import type { KennisgraafAntwoord, GraafBron } from "./model";

/** Het deel `annotaties`: de markeringen, hun klassen en de relaties ertussen, bij de wettekst van `versie`. */
interface Annotaties extends GraafBron {
  schema_versie: 1;
  versie: string;
}

/** De laatst geladen wettekst per keuze van regelingen ("" = alle). */
const wettekst = new Map<string, KennisgraafAntwoord>();

/** Wat de werkplek zegt als de kennisgraaf niet op tijd kwam (een 502 of 504 van de BFF): geen technische tekst over de
 *  api, maar wat er aan de hand is en wat je doet. Na een uitrol of herstart zet de api hem eerst klaar. */
export const KENNISGRAAF_TRAAG = "De kennisgraaf is nog niet klaar: de server zet hem net klaar, en dat duurt na een "
  + "nieuwe versie of een herstart even. Probeer het over een halve minuut opnieuw.";

async function haal<T>(pad: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/annotatie/v2/${pad}`, { cache: "no-store", signal });
  if (response.status === 502 || response.status === 504) throw new Error(KENNISGRAAF_TRAAG);
  if (!response.ok) throw await nodeError(response);
  return response.json();
}

function samen(basis: KennisgraafAntwoord, annotaties: Annotaties): KennisgraafAntwoord {
  return { ...basis, knopen: [...basis.knopen, ...annotaties.knopen], relaties: [...basis.relaties, ...annotaties.relaties] };
}

/** Alle regelingen, of een keuze (BWB-id's). `signal` breekt het ophalen af (het paneel sluit). */
export async function haalKennisgraaf(bwbIds: readonly string[] = [], signal?: AbortSignal): Promise<KennisgraafAntwoord> {
  const keuze = [...new Set(bwbIds)].sort((a, b) => a.localeCompare(b));
  const sleutel = keuze.join(",");
  const params = (deel: string) => new URLSearchParams([...keuze.map((b) => ["bwb_id", b]), ["deel", deel]]);
  const haalWettekst = () => haal<KennisgraafAntwoord>(`graaf?${params("wettekst")}`, signal);
  const haalAnnotaties = () => haal<Annotaties>(`graaf?${params("annotaties")}`, signal);
  const bewaard = wettekst.get(sleutel);
  // Zonder bewaarde wettekst allebei tegelijk; met, eerst de annotaties: hun versie zegt of de wettekst nog geldt.
  let [basis, annotaties] = bewaard
    ? [bewaard, await haalAnnotaties()]
    : await Promise.all([haalWettekst(), haalAnnotaties()]);
  if (basis.versie !== annotaties.versie) {
    // Een import tussendoor: de wettekst van nu, en de annotaties daarbij.
    basis = await haalWettekst();
    if (basis.versie !== annotaties.versie) annotaties = await haalAnnotaties();
  }
  wettekst.set(sleutel, basis);
  return samen(basis, annotaties);
}

/** Voor de tests. */
export function vergeetKennisgraaf(): void {
  wettekst.clear();
}
