// De herleiding in de werkplek (G4): de vorm, de links per schakel en wat een schakel naast zijn naam draagt.
import { describe, expect, it } from "vitest";

import { isIngang, parseHerleiding, rijHref, schakelHref, schakelMeta, type HerleidingRij, type Schakel } from "./herleiding";

const bron: Schakel = { soort: "bronnode", id: "urn:bwb:BWBR0004770:artikel:9:lid:2", label: "Artikel 9, lid 2",
  rol_bronselectie: "context", jci: "jci1.3:c:BWBR0004770&artikel=9&lid=2" };

describe("herleiding", () => {
  it("kent twee ingangen", () => {
    expect(isIngang("soort")).toBe(true);
    expect(isIngang("scenario")).toBe(true);
    expect(isIngang("toets")).toBe(false);
    expect(isIngang(null)).toBe(false);
  });

  it("een antwoord zonder groepen, telling of ketens is een fout, geen leeg overzicht", () => {
    const goed = { schema: "herleiding-v1", werkgebied_id: "wg1", werkgebied: "x", ingang: "soort", op: "",
      telling: { rijen: 0, zonder_bron: 0, rust_op_contextbron: 0 }, groepen: [] };
    expect(parseHerleiding(goed)).toBe(goed);
    expect(() => parseHerleiding(null)).toThrow();
    expect(() => parseHerleiding({ ...goed, telling: {} })).toThrow();
    expect(() => parseHerleiding({ ...goed, groepen: [{ rijen: [{}] }] })).toThrow();
  });

  it("elke schakel linkt naar zijn eigen object; een stuk naast de wet niet", () => {
    expect(schakelHref("wg1", { soort: "begrip", id: "b1", label: "termijn" })).toBe("/werkgebieden/wg1/begrippen/b1");
    expect(schakelHref("wg1", { soort: "regel", id: "r1", label: "r" })).toContain("r1");
    expect(schakelHref("wg1", { soort: "open_punt", id: "o1", label: "o" })).toBe("/werkgebieden/wg1/artefacten/open-punten");
    expect(schakelHref("wg1", { soort: "stap", id: "st-1", label: "S01.1", scenario_id: "s1" })).toMatch(/s1.*#stap-st-1$/);
    expect(schakelHref("wg1", { soort: "stap", id: "st-1", label: "S01.1" })).toBeNull();
    expect(schakelHref("wg1", { soort: "markering", id: "e1", label: "m" })).toContain("/annotaties/element/e1");
    expect(schakelHref("wg1", bron)).toBe("/bronnen?bron_iri=urn%3Abwb%3ABWBR0004770%3Aartikel%3A9%3Alid%3A2&werkgebied=wg1");
    expect(schakelHref("wg1", { soort: "deelvraag", id: "d1", label: "d" })).toBe("/werkgebieden/wg1/deelvragen/d1");
    expect(schakelHref("wg1", { soort: "werkgebied", id: "wg1", label: "w" })).toBe("/werkgebieden/wg1");
    expect(schakelHref("wg1", { soort: "stuk", id: "kst-1", label: "Kamerstuk" })).toBeNull();
  });

  it("de rij zelf linkt naar haar resultaat", () => {
    const rij: HerleidingRij = { soort: "stap", id: "st-2", label: "S01.2", stand: "", scenario_id: "s1", zonder_bron: true,
      rust_op_contextbron: [], bronnen: [], ketens: [] };
    expect(rijHref("wg1", rij)).toMatch(/#stap-st-2$/);
  });

  it("een schakel draagt zijn rol, zijn geval en bij een bron de rol in de bronselectie", () => {
    expect(schakelMeta({ soort: "markering", id: "e1", label: "m", rol: "grondslag", geval: "A" })).toBe("grondslag · geval A");
    expect(schakelMeta(bron)).toBe("context");
    expect(schakelMeta({ ...bron, rol_bronselectie: "" })).toBe("buiten de bronselectie");
    expect(schakelMeta({ soort: "begrip", id: "b1", label: "b" })).toBe("");
  });
});
