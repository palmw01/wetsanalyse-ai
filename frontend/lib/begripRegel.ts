// De verwijzing van een markering naar haar begrip (plan annotaties-en-begrippen-scheiden A5): één regel op de
// reviewkaart, alleen in de context van een werkgebied. De stand komt uit de dekking van dat werkgebied (api
// `GET …/dekking`), zodat de regel hetzelfde zegt als *Nog zonder begrip* in het kader. Zuiver, zodat vitest het zonder
// DOM toetst.

import { artefactPad, begripPad } from "./werkgebiedPaden";
import type { Dekking, DekkingElement } from "./types";

export type BegripRegel =
  | { soort: "begrip"; begrippen: { naam: string; href: string; waarde: boolean }[] }
  | { soort: "geen"; reden: string; href: string }
  | { soort: "drager"; href: string }
  | { soort: "voorstel"; href: string }
  | { soort: "nog"; href: string };

/** De dekking per element-id; zonder dekking een lege map. */
export function dekkingPerElement(d: Dekking | null): Map<string, DekkingElement> {
  return new Map((d?.elementen ?? []).map((e) => [e.element_id, e]));
}

/** De regel voor één markering, of `null` als ze niet in de dekking van het werkgebied staat (buiten de selecties). */
export function begripRegel(werkgebiedId: string, e: DekkingElement | undefined): BegripRegel | null {
  if (!e) return null;
  const kader = artefactPad(werkgebiedId, "begrippen");
  if (e.stand === "gekoppeld" && e.begrippen.length) {
    const gezien = new Set<string>();
    const begrippen = e.begrippen
      .filter((b) => !gezien.has(b.begrip_id) && gezien.add(b.begrip_id))
      .map((b) => ({ naam: b.naam, href: begripPad(werkgebiedId, b.begrip_id), waarde: b.rol === "waarde" }));
    return { soort: "begrip", begrippen };
  }
  if (e.stand === "buiten_behandeling" && e.buiten_behandeling) return { soort: "geen", reden: e.buiten_behandeling.reden, href: kader };
  if (e.stand === "bij_drager") return { soort: "drager", href: kader };
  if (e.stand === "voorstel") return { soort: "voorstel", href: kader };
  return { soort: "nog", href: kader };
}
