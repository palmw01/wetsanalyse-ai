import type { Deelvraag, DeelvraagSoort, NieuweDeelvraag } from "./types";

/** Deelvragen bij een werkgebied (optioneel; open keuze 4). De rekenkern van `Deelvragen.tsx`. Hun stand is de
 *  voortgang van de bronselectie (`deelvraagStand` in `lib/bronselectie.ts`, spoor K). */

/** Wie de tekst schreef, kort: "voorgesteld door Lex", "voorgesteld door Lex, aangepast" of "door <wie>"; met
 *  `zinBegin` met een hoofdletter. */
export function herkomstZin(d: Pick<Deelvraag, "herkomst" | "aangemaakt_door">, zinBegin = false): string {
  const zin = d.herkomst === "lex" ? "voorgesteld door Lex"
    : d.herkomst === "lex_aangepast" ? "voorgesteld door Lex, aangepast" : `door ${d.aangemaakt_door}`;
  return zinBegin ? zin.charAt(0).toUpperCase() + zin.slice(1) : zin;
}

/** Actieve deelvragen in hun volgorde, de voorstellen van Lex apart. */
export function splits(deelvragen: Deelvraag[] | undefined): { actief: Deelvraag[]; voorgesteld: Deelvraag[] } {
  const lijst = [...(deelvragen ?? [])].sort((a, b) => a.volgorde - b.volgorde || a.aangemaakt.localeCompare(b.aangemaakt));
  return { actief: lijst.filter((d) => d.status === "actief"), voorgesteld: lijst.filter((d) => d.status === "voorgesteld") };
}

/** "vervangt “…”" bij een voorstel; leeg als het niets vervangt of de oude er niet (meer) staat. */
export function vervangtZin(voorstel: Deelvraag, deelvragen: readonly Deelvraag[] | undefined): string {
  const oud = voorstel.vervangt && (deelvragen ?? []).find((d) => d.id === voorstel.vervangt);
  return oud ? `Vervangt “${oud.vraag}”` : "";
}

/** Na overnemen: wat de melding zegt. */
export function overgenomenZin(voorstel: Deelvraag, deelvragen: readonly Deelvraag[] | undefined): string {
  return vervangtZin(voorstel, deelvragen)
    ? "Deelvraag vervangen; haar bronnen en begrippen gingen mee." : "Deelvraag overgenomen.";
}

/** Een id aan of uit een set zetten, in de volgorde waarin hij stond. */
export function wissel(ids: readonly string[], id: string): string[] {
  return ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id];
}

/** Twee sets gelijk, ongeacht de volgorde: dan valt er niets op te slaan. */
export function zelfdeSet(a: readonly string[], b: readonly string[]): boolean {
  return a.length === b.length && a.every((x) => b.includes(x));
}

/** Eén regel in de bewerkstand van het blok Deelvragen: een bestaande deelvraag (`id`), of een nieuwe zonder id.
 *  `weg`: verwijderd in de bewerkstand, pas definitief bij *Opslaan* (besluit gebruiker 5 nov 2026). */
export interface DeelvraagConcept {
  id?: string; vraag: string; weg?: boolean;
  /** G17: draagt de deelvraag direct bij, of gaat ze over het begrippenkader (standaard `direct`). */
  soort?: DeelvraagSoort;
  /** G17: een vrij onderwerp om te groeperen; leeg = geen. */
  onderwerp?: string;
}

/** Wat een deelvraag naast haar tekst draagt (G17). */
type Kenmerken = { soort?: DeelvraagSoort; onderwerp?: string };

export type DeelvraagStap =
  | { soort: "verwijder"; id: string }
  | ({ soort: "wijzig"; id: string; vraag: string; kenmerken?: Kenmerken })
  | ({ soort: "nieuw"; vraag: string; kenmerken?: Kenmerken });

/** De namen van de soorten (G17), in de volgorde van de keuze. */
export const DEELVRAAG_SOORT_LABEL: Record<DeelvraagSoort, string> = {
  direct: "Draagt direct bij aan de analysevraag",
  begrippenkader: "Over het begrippenkader",
};

/** Het begin van de bewerkstand: de actieve deelvragen in hun volgorde, met hun soort en onderwerp. */
export function conceptVan(actief: readonly Pick<Deelvraag, "id" | "vraag" | "soort" | "onderwerp">[]): DeelvraagConcept[] {
  return actief.map((d) => ({ id: d.id, vraag: d.vraag, soort: d.soort ?? "direct", onderwerp: d.onderwerp ?? "" }));
}

const norm = (o: string | undefined) => (o ?? "").replace(/\s+/g, " ").trim();

/** Wat er aan soort en onderwerp anders is dan bewaard; leeg als niets. */
function kenmerkenVerschil(was: Kenmerken | undefined, c: DeelvraagConcept): Kenmerken | undefined {
  const uit: Kenmerken = {};
  if (c.soort && c.soort !== (was?.soort ?? "direct")) uit.soort = c.soort;
  if (c.onderwerp !== undefined && norm(c.onderwerp) !== norm(was?.onderwerp)) uit.onderwerp = norm(c.onderwerp);
  return Object.keys(uit).length ? uit : undefined;
}

/** Wat *Opslaan* doet, in deze volgorde: eerst verwijderen, dan wijzigen, dan toevoegen. Zo botst een nieuwe vraag
 *  niet met de tekst van een vraag die net weggaat (de api weigert dezelfde vraag twee keer). Een lege nieuwe regel
 *  telt niet; een ongewijzigde vraag ook niet. Een id dat intussen niet meer bestaat (een collega verwijderde haar),
 *  komt nooit als nieuwe deelvraag terug. */
export function deelvraagStappen(
  oud: readonly Pick<Deelvraag, "id" | "vraag" | "soort" | "onderwerp">[], concept: readonly DeelvraagConcept[],
): DeelvraagStap[] {
  const was = new Map(oud.map((d) => [d.id, d]));
  const verwijder: DeelvraagStap[] = [], wijzig: DeelvraagStap[] = [], nieuw: DeelvraagStap[] = [];
  for (const c of concept) {
    const vraag = c.vraag.trim();
    const d = c.id ? was.get(c.id) : undefined;
    if (c.id && d) {
      const kenmerken = kenmerkenVerschil(d, c);
      if (c.weg) verwijder.push({ soort: "verwijder", id: c.id });
      else if (vraag !== d.vraag.trim() || kenmerken) wijzig.push({ soort: "wijzig", id: c.id, vraag, ...(kenmerken ? { kenmerken } : {}) });
    } else if (!c.id && !c.weg && vraag) {
      const kenmerken = kenmerkenVerschil(undefined, c);
      nieuw.push({ soort: "nieuw", vraag, ...(kenmerken ? { kenmerken } : {}) });
    }
  }
  return [...verwijder, ...wijzig, ...nieuw];
}

/** De stappen als één aanroep: de api legt ze samen vast, alles-of-niets en in één revisie. */
export function deelvragenSamen(stappen: readonly DeelvraagStap[]) {
  return {
    verwijderen: stappen.flatMap((s) => s.soort === "verwijder" ? [s.id] : []),
    wijzigen: stappen.flatMap((s) => s.soort === "wijzig" ? [{ id: s.id, vraag: s.vraag, ...s.kenmerken }] : []),
    // Een kale tekst blijft een tekst; met soort of onderwerp een object (G17, de api neemt beide).
    nieuw: stappen.flatMap((s): NieuweDeelvraag[] => s.soort !== "nieuw" ? [] : s.kenmerken ? [{ vraag: s.vraag, ...s.kenmerken }] : [s.vraag]),
  };
}

/** Waarom *Opslaan* (nog) niet kan: een bestaande deelvraag leeggemaakt. Verwijderen doe je met de prullenbak, zodat
 *  een leeg veld nooit stil een deelvraag met haar bronselectie weghaalt. */
export function conceptFout(concept: readonly DeelvraagConcept[]): string | null {
  return concept.some((c) => c.id && !c.weg && !c.vraag.trim())
    ? "Een deelvraag is leeg. Vul haar in, of verwijder haar met de prullenbak." : null;
}
