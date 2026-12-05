"use client";

/** Een venster dat aan een queryparameter hangt (`?instellingen=<tab>`, `?wetsanalyse=<stap>`): openen, van stand wisselen
 *  en sluiten met de History API. Eén mechaniek voor elk zulk venster, zodat ze zich hetzelfde gedragen.
 *
 *  Geen navigatie: Next houdt `useSearchParams` bij `pushState`/`replaceState` bij zonder iets bij de server te halen, dus
 *  de pagina eronder blijft precies staan. Openen zet een stap in de geschiedenis, zodat de terugknop het venster sluit;
 *  een wissel binnen het venster vervangt die stap, zodat terug niet langs elke stand loopt. Herladen of een link met de
 *  parameter opent het venster gewoon. */

const GEOPEND = "vensterGeopend";

/** Parameters die bij een wijziging meegaan (`waarde` zetten, `null` weghalen). */
export type ParamWijziging = Record<string, string | null>;

function urlMet(wijziging: ParamWijziging): string {
  const url = new URL(window.location.href);
  for (const [p, w] of Object.entries(wijziging)) {
    if (w) url.searchParams.set(p, w);
    else url.searchParams.delete(p);
  }
  return url.pathname + url.search + url.hash;
}

/** Alleen onze eigen markering in de state. Kopieer je de state van Next mee (`{...history.state}`), dan houdt Next de
 *  stap voor een eigen navigatie en volgt `useSearchParams` hem niet: het venster bleef dan dicht. */
function stand(geopend: boolean) {
  return geopend ? { [GEOPEND]: true } : {};
}

function isGeopend(): boolean {
  return Boolean(window.history.state?.[GEOPEND]);
}

/** Open het venster: een stap in de geschiedenis met deze parameters. */
export function openParamVenster(wijziging: ParamWijziging) {
  window.history.pushState(stand(true), "", urlMet(wijziging));
}

/** Wissel binnen een open venster (een tab, een stap, de stand van een lijst), zonder stap in de geschiedenis. */
export function wisselParamVenster(wijziging: ParamWijziging) {
  window.history.replaceState(stand(isGeopend()), "", urlMet(wijziging));
}

/** Sluiten: terug naar de stap van vóór het openen, als die er is. Kwam je binnen met de parameter al in de URL (een link
 *  of een doorverwijzing), dan vallen alleen de parameters weg en blijf je op de pagina. */
export function sluitParamVenster(params: readonly string[]) {
  if (isGeopend()) window.history.back();
  else window.history.replaceState(stand(false), "", urlMet(Object.fromEntries(params.map((p) => [p, null]))));
}
