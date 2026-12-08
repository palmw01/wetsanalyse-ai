import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { OORDEEL_LABEL, gevalZin, perObject, type Validatiegeval } from "./validatiegevallen";

const geval = (over: Partial<Validatiegeval>): Validatiegeval => ({
  soort: "regel", id: "r1", naam: "bepalen termijn", status: "concept", goedgekeurd: false, nr: 1, geval: "", invoer: "",
  waarden: [], uitkomst: "", oordeel: "juist", beoordeeld_door: "", reden: "", berekend: null, ...over,
});

describe("validatiegevallen (G16)", () => {
  it("de kolommen en oordelen zijn die van de api", () => {
    const bron = readFileSync(path.resolve(__dirname, "../../api/app/validatiegevallen.py"), "utf8");
    const kolommen = bron.match(/KOLOMMEN = \(([^)]*)\)/s)![1].match(/"(\w+)"/g)!.map((k) => k.slice(1, -1));
    expect(kolommen.sort()).toEqual(Object.keys(geval({})).sort());
    const oordelen = [...bron.matchAll(/(?:REGEL|BEGRIP)_OORDELEN = \(([^)]*)\)/g)].flatMap((m) => m[1].match(/"(\w+)"/g)!)
      .map((k) => k.slice(1, -1));
    expect(oordelen.sort()).toEqual(Object.keys(OORDEEL_LABEL).sort());
  });

  it("groepeert per regel of begrip in de volgorde van de api", () => {
    const g = perObject([geval({ nr: 1 }), geval({ soort: "begrip", id: "b1", naam: "termijn", goedgekeurd: true }), geval({ nr: 2 })]);
    expect(g.map((x) => [x.soort, x.id, x.gevallen.length, x.goedgekeurd])).toEqual([["regel", "r1", 2, false], ["begrip", "b1", 1, true]]);
  });

  it("één geval in één zin: de invoer, of anders de waarden, en de uitkomst", () => {
    expect(gevalZin(geval({ nr: 2, geval: "1", invoer: "drie termijnen", uitkomst: "300 euro" })))
      .toBe("Voorbeeld 2 (geval 1): drie termijnen → 300 euro");
    expect(gevalZin(geval({ waarden: [{ begrip: "termijn", waarde: "3" }, { begrip: "bedrag", waarde: "100" }] })))
      .toBe("Voorbeeld 1: termijn = 3, bedrag = 100");
    expect(gevalZin(geval({ soort: "begrip", invoer: "een schenking", uitkomst: "valt eronder" })))
      .toBe("Voorbeeld 1: een schenking → valt eronder");
  });
});
