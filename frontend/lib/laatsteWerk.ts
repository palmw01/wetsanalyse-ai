import { bronselectieVanKaart, werkgebiedArtefactVan, type WerkgebiedArtefact } from "./artefact";
import type { ThreadItem } from "./threadItem";
import type { Overzicht } from "./types";

type Annotatie = Extract<ThreadItem, { type: "annotatie" }>;

/** Het laatste werk in een gesprek, voor de balk boven de chat zodra het paneel dicht is: het moet altijd één klik weg
 *  zijn. Over de soorten heen: stelde Lex na een annotatie begrippen voor, dan is dát het laatste werk. Een bronselectie
 *  met een overzicht erna staan er allebei; een annotatie alleen als er daarna niets anders kwam. */
export interface LaatsteWerk {
  /** Een artefact van een werkgebied, of de bronselectie van een kaartje. */
  wgArtefact?: WerkgebiedArtefact;
  overzicht?: Overzicht;
  /** Een annotatie op een bronnode. */
  annotatie?: Annotatie;
}

/** De plek van het laatste item dat aan `past` voldoet, of `items.length` als er geen is (dan is `items[i]` leeg). */
function laatsteIndex(items: readonly ThreadItem[], past: (x: ThreadItem) => boolean): number {
  return items.length - 1 - [...items].reverse().findIndex(past);
}

/** Het laatste annotatie- of artefact-item. Een artefact dat de werkplek (nog) niet kan openen, telt niet mee. */
function laatsteArtefactItem(items: readonly ThreadItem[]) {
  return [...items].reverse().find((x): x is Extract<ThreadItem, { type: "annotatie" | "artefact" }> =>
    x.type === "annotatie" || (x.type === "artefact" && !!werkgebiedArtefactVan(x.artefact)));
}

export function laatsteWerk(items: readonly ThreadItem[]): LaatsteWerk {
  const item = laatsteArtefactItem(items);
  const itemIndex = item ? items.lastIndexOf(item) : -1;
  // De bronselectie (spoor J) is een antwoord met een kaartje, geen artefact-item: komt ze na het laatste artefact, dan is
  // zij het laatste werk.
  const bsIndex = laatsteIndex(items, (x) => x.type === "antwoord" && x.vraagkaart?.modus === "bronselectie");
  const bs = items[bsIndex];
  const bronselectie = bs?.type === "antwoord" && bsIndex > itemIndex ? bronselectieVanKaart(bs.vraagkaart) : undefined;
  // Een overzicht (het hoort bij een antwoord) is het laatste werk als er daarna geen artefact meer kwam.
  const ovIndex = laatsteIndex(items, (x) => x.type === "antwoord" && !!x.overzicht?.regelingen.length);
  const ov = items[ovIndex];
  const overzicht = ov?.type === "antwoord" && ovIndex > Math.max(itemIndex, bronselectie ? bsIndex : -1) ? ov.overzicht : undefined;
  if (bronselectie || overzicht) return { wgArtefact: bronselectie, overzicht };
  if (item?.type === "artefact") return { wgArtefact: werkgebiedArtefactVan(item.artefact) };
  return { annotatie: item?.annotatie_doel ? item : undefined };
}
