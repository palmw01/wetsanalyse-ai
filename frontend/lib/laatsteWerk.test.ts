import { describe, expect, it } from "vitest";

import { bronselectieVanKaart, werkgebiedArtefactVan } from "./artefact";
import { laatsteWerk } from "./laatsteWerk";
import type { ThreadItem } from "./threadItem";

type Item = ThreadItem;

// Letterlijk de afleiding die in `WerkplekClient` stond, als orakel.
function oud(items: Item[]) {
  const laatsteItem = [...items]
    .reverse()
    .find((x): x is Extract<Item, { type: "annotatie" | "artefact" }> =>
      x.type === "annotatie" || (x.type === "artefact" && !!werkgebiedArtefactVan(x.artefact)));
  const bsIndex = items.length - 1 - [...items].reverse().findIndex((x) => x.type === "antwoord" && x.vraagkaart?.modus === "bronselectie");
  const bsItem = items[bsIndex];
  const laatsteBronselectie = bsItem?.type === "antwoord" && bsIndex > (laatsteItem ? items.lastIndexOf(laatsteItem) : -1)
    ? bronselectieVanKaart(bsItem.vraagkaart) : undefined;
  const ovIndex = items.length - 1 - [...items].reverse().findIndex((x) => x.type === "antwoord" && !!x.overzicht?.regelingen.length);
  const ovItem = items[ovIndex];
  const laatsteOverzicht = ovItem?.type === "antwoord" && ovIndex > Math.max(laatsteItem ? items.lastIndexOf(laatsteItem) : -1, laatsteBronselectie ? bsIndex : -1)
    ? ovItem.overzicht : undefined;
  const laatsteAnnotatieItem = !laatsteBronselectie && !laatsteOverzicht && laatsteItem?.type === "annotatie" ? laatsteItem : undefined;
  const laatsteNodeAnnotatie = laatsteAnnotatieItem?.annotatie_doel ? laatsteAnnotatieItem : undefined;
  const laatsteWgArtefact = laatsteBronselectie
    ?? (!laatsteOverzicht && laatsteItem?.type === "artefact" ? werkgebiedArtefactVan(laatsteItem.artefact) : undefined);
  return { wgArtefact: laatsteWgArtefact, overzicht: laatsteOverzicht, annotatie: laatsteNodeAnnotatie };
}

const ART = "urn:bwb:BWBR0004770:artikel:9";
const SOORTEN: ((i: number) => Item)[] = [
  (i) => ({ id: `u${i}`, type: "user", tekst: "vraag" }),
  (i) => ({ id: `a${i}`, type: "antwoord", tekst: "antwoord" }),
  (i) => ({ id: `b${i}`, type: "antwoord", tekst: "", vraagkaart: { intake_id: "bs-w1", modus: "bronselectie" } as never }),
  (i) => ({ id: `o${i}`, type: "antwoord", tekst: "", overzicht: { gevraagd: "x", regelingen: [{}] } as never }),
  (i) => ({ id: `l${i}`, type: "antwoord", tekst: "", overzicht: { gevraagd: "x", regelingen: [] } as never }),
  (i) => ({ id: `n${i}`, type: "annotatie", slug: ART, annotatie_doel: { bron_iri: ART, label: "Art. 9" } } as Item),
  (i) => ({ id: `m${i}`, type: "annotatie", slug: ART } as Item),
  (i) => ({ id: `w${i}`, type: "artefact", artefact: { soort: "werkgebied", ref: { werkgebied_id: "w1" }, titel: "W" } } as Item),
  (i) => ({ id: `x${i}`, type: "artefact", artefact: { soort: "onbekend", ref: {}, titel: "X" } } as never),
];

describe("laatsteWerk", () => {
  it("geeft voor elke reeks van hoogstens vier items hetzelfde als de oude afleiding", () => {
    let n = 0;
    const reeksen = (lengte: number): Item[][] => (lengte === 0 ? [[]]
      : reeksen(lengte - 1).flatMap((r) => SOORTEN.map((s) => [...r, s(r.length)])));
    for (let lengte = 0; lengte <= 4; lengte++) {
      for (const items of reeksen(lengte)) {
        const o = oud(items), nu = laatsteWerk(items);
        expect({ wgArtefact: nu.wgArtefact, overzicht: nu.overzicht, annotatie: nu.annotatie }, JSON.stringify(items.map((x) => x.id))).toEqual(o);
        n++;
      }
    }
    expect(n).toBe(1 + 9 + 81 + 729 + 6561);
  });

  it("noemt het laatste werk: een annotatie, en daarna een artefact", () => {
    expect(laatsteWerk([SOORTEN[5](0)]).annotatie?.id).toBe("n0");
    expect(laatsteWerk([SOORTEN[5](0), SOORTEN[7](1)]).wgArtefact?.soort).toBe("werkgebied");
  });
});
