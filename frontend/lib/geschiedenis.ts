// De bewaarde berichten van een gesprek als items van de thread.
//
// Dit stond in `WerkplekClient.hydrateer`. Het staat hier omdat vitest node-env draait zonder DOM: alleen een pure
// functie is te toetsen, en dit is precies de plek waar een herladen gesprek er anders uit kan gaan zien dan live.
// Het laden zelf, de pogingteller en het weer aanhaken blijven in het component.

import { weergaveUitBericht } from "./delegatie";
import { parseGrounding, parseHergebruik, parseOverzicht, parseUitkomst, metingUitDekking } from "./agentEvents";
import { parsePad } from "./pad";
import { parseAntwoord } from "./antwoord";
import { parseKeuzekaart } from "./keuzekaart";
import { parseLijst } from "./lijst";
import { annotatieDoelVan, artefactVanBericht } from "./artefact";
import { reeksUitBerichten } from "./reeks";
import type { ThreadItem } from "./threadItem";
import type { Bericht } from "./types";
import { parseAntwoordOp, parseVraagkaart } from "./vraagkaart";
import { parseBevestiging, parseBevestigingKeuze } from "./werkgebiedAnnoteren";

export interface Geschiedenis {
  items: ThreadItem[];
  /** De run-ids in de geschiedenis. Een reeks bewaart per onderdeel een bericht met run_id `<run>.<n>`; het run-id
   *  van de reeks zelf staat in `reeks.run_id`. Zonder dat telde een afgeronde reeks als verdwenen
   *  (`standVanVorigeRun`). */
  runIds: string[];
}

export function itemsUitGesprek(berichten: Bericht[], uid: () => string): Geschiedenis {
  // De berichten van één reeks (zelfde `reeks.run_id`) worden weer één reeksblok.
  const reeksen = new Map<string, Bericht[]>();
  for (const b of berichten) if (b.reeks) reeksen.set(b.reeks.run_id, [...(reeksen.get(b.reeks.run_id) ?? []), b]);
  const items = berichten.flatMap((b): ThreadItem[] => itemsVan(b, reeksen, uid));
  return {
    items,
    runIds: berichten.flatMap((b) => [b.run_id, b.reeks?.run_id ?? ""]).filter(Boolean),
  };
}

/** De items van één bewaard bericht: meestal één, geen voor een volgend bericht van een reeks. */
function itemsVan(b: Bericht, reeksen: Map<string, Bericht[]>, uid: () => string): ThreadItem[] {
  // Wat de code in een deelgesprek doorgaf (de opdracht, of de antwoorden van de jurist): een blok van Lex, welke rol het
  // bericht ook draagt (graph-qa schrijft `assistant`; een ouder bericht kan `user` zijn). Nooit een bubbel van de jurist.
  if (b.doorgegeven === "opdracht" || b.doorgegeven === "antwoorden") {
    return [{ id: uid(), type: "user" as const, tekst: b.tekst, doorgegeven: b.doorgegeven }];
  }
  if (b.reeks) {
    const groep = reeksen.get(b.reeks.run_id) ?? [];
    const reeks = groep[0] === b ? reeksUitBerichten(groep) : null;
    return reeks ? [{ id: uid(), type: "reeks", reeks }] : [];
  }
  if (b.rol === "user") return [userItem(b, uid())];
  // Het artefact van de beurt; een ouder bericht met alleen een bronnode wordt er een.
  const art = artefactVanBericht(b);
  const annotatieDoel = annotatieDoelVan(art);
  if (annotatieDoel) return [annotatieItem(b, art, annotatieDoel, uid())];
  // De bronselectie (spoor J) draagt naast haar artefact een kaartje: dat blijft een antwoord, anders
  // is de open vraag na herladen weg. Het paneel opent de werkplek zelf (`toonVastgelegdeBeurt`). Zonder
  // kaartje (een oud bericht *Gevonden bepalingen*, nu een bronselectie) blijft het gewoon een chip.
  // Zo ook het scenario dat Lex aanvult (fase 5c): met een vraag erbij blijft het een antwoord.
  if (art && ((art.soort !== "bronselectie" && art.soort !== "scenario") || !b.vraagkaart)) return [artefactItem(b, art, uid())];
  return [antwoordItem(b, uid())];
}

function userItem(b: Bericht, id: string): ThreadItem {
  return { id, type: "user" as const, tekst: b.tekst, antwoordOp: parseAntwoordOp(b.intake_antwoord),
    bevestigingKeuze: parseBevestigingKeuze(b.bevestiging_antwoord) };
}

function artefactItem(b: Bericht, art: NonNullable<ReturnType<typeof artefactVanBericht>>, id: string): ThreadItem {
  const delegatie = weergaveUitBericht(b.delegaties);
  const bevestiging = parseBevestiging(b.bevestiging);
  return { id, type: "artefact" as const, artefact: art, tekst: b.tekst?.trim() || undefined, denk: b.denk,
    ...(delegatie ? { delegatie } : {}), ...(bevestiging ? { bevestiging } : {}) };
}

function annotatieItem(b: Bericht, art: ReturnType<typeof artefactVanBericht>,
  annotatieDoel: NonNullable<ReturnType<typeof annotatieDoelVan>>, id: string): ThreadItem {
  return { id, type: "annotatie" as const, slug: annotatieDoel.bron_iri,
    titel: art?.titel || b.annotatie_titel || undefined, annotatie_doel: annotatieDoel,
    denk: b.denk,
    // De samenvatting van Lex (hoogstens vier zinnen), zoals graph-qa hem bewaarde.
    tekst: b.tekst?.trim() || undefined,
    // Na herladen moet nog te zien zijn dat er niets opnieuw is bekeken.
    hergebruik: b.hergebruik ? parseHergebruik(b.hergebruik) : undefined,
    meting: metingUitDekking(b.dekking) };
}

function antwoordItem(b: Bericht, id: string): ThreadItem {
  const delegatie = weergaveUitBericht(b.delegaties);
  return { id, type: "antwoord" as const, tekst: b.tekst, denk: b.denk, bronnen: b.bronnen,
    ...(b.run_id ? { runId: b.run_id } : {}),
    // Het overzicht zoals graph-qa het opbouwde: na herladen hetzelfde blok en dezelfde graafdoelen.
    overzicht: b.overzicht ? parseOverzicht(b.overzicht) : undefined,
    // De lijst van een lijstcommando: na herladen hetzelfde kaartje en paneel.
    lijst: b.lijst ? parseLijst(b.lijst) : undefined,
    // De open punten van een keuzekaart: na herladen kies je verder, met de stand van nu.
    keuzekaart: b.keuzekaart ? parseKeuzekaart(b.keuzekaart) : undefined,
    antwoord: parseAntwoord(b.antwoord),
    bevestiging: parseBevestiging(b.bevestiging),
    // Het kaartje van het samenstellen: na herladen nog te beantwoorden als het het laatste is.
    vraagkaart: parseVraagkaart(b.vraagkaart),
    uitkomst: parseUitkomst(b.uitkomst),
    // De subagents of de regie van deze beurt: hun stand van nu haalt het blok bij de api.
    ...(delegatie ? { delegatie } : {}),
    // Het oordeel en de aanwijzing in de tekst blijven zo na herladen staan.
    grounding: parseGrounding(b.grounding),
    // Het afgelegde pad (X3a): na herladen dezelfde gemarkeerde knopen in de graaf.
    ...(parsePad(b.pad) ? { pad: parsePad(b.pad) } : {}) };
}
