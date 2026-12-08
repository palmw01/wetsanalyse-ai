// De werkgebiedtoets (G5): de vorm, de labels en de links naar het object.
import { describe, expect, it } from "vitest";

import { OORDEEL_LABEL, OORDEEL_TOON, objectHref, openBijStart, parseWerkgebiedToets, type ToetsAspect } from "./toets";

const aspect = (oordeel: ToetsAspect["oordeel"]): ToetsAspect => ({
  sleutel: "jas", aspect: "JAS", toetst: "", oordeel, zin: "", door_jurist: false, items: [], informatie: [],
});
const toets = (aspecten: unknown[]) => ({
  schema: "toets-v1", werkgebied_id: "wg1", werkgebied: "x", revisie: 1, op: "", zonder_bron: 0, aspecten,
  samenvatting: { voldoende: 0, tekort: 0, niet_beoordeelbaar: 0, niet_van_toepassing: 0, tekst: "", toelichting: "" },
});

describe("toets", () => {
  it("leest de vorm van de api, en weigert een onbekend oordeel", () => {
    expect(parseWerkgebiedToets(toets([aspect("tekort")])).aspecten).toHaveLength(1);
    expect(() => parseWerkgebiedToets(toets([{ ...aspect("tekort"), oordeel: "goed" }]))).toThrow();
    expect(() => parseWerkgebiedToets({})).toThrow();
  });

  it("noemt wat de code niet beoordeelt naar de jurist, en kleurt alleen een oordeel", () => {
    expect(OORDEEL_LABEL.niet_beoordeelbaar).toBe("door de jurist");
    expect(OORDEEL_TOON.voldoende).toBe("groen");
    expect(OORDEEL_TOON.tekort).toBe("geel");
    expect(OORDEEL_TOON.niet_beoordeelbaar).toBe("neutraal");
  });

  it("klapt alleen een tekort open", () => {
    expect(openBijStart(aspect("tekort"))).toBe(true);
    expect(openBijStart(aspect("voldoende"))).toBe(false);
    expect(openBijStart(aspect("niet_beoordeelbaar"))).toBe(false);
  });

  it("linkt elk object naar zijn pagina", () => {
    expect(objectHref("wg1", { soort: "begrip", id: "b1" })).toContain("/begrippen/b1");
    expect(objectHref("wg1", { soort: "regel", id: "r1" })).toContain("r1");
    expect(objectHref("wg1", { soort: "open_punt", id: "o1" })).toContain("open-punten");
    expect(objectHref("wg1", { soort: "scenario", id: "s1" })).toContain("s1");
    expect(objectHref("wg1", { soort: "stap", id: "st-1", scenario_id: "s1" })).toMatch(/s1#stap-st-1$/);
    expect(objectHref("wg1", { soort: "deelvraag", id: "d1" })).toContain("/deelvragen/d1");
    expect(objectHref("wg1", { soort: "bepaling", id: "urn:bwb:BWBR0004770:artikel:9" })).toContain("bron_iri=");
    expect(objectHref("wg1", { soort: "werkgebied", id: "wg1" })).toBe("/werkgebieden/wg1");
  });
});
