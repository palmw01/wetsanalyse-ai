import { describe, expect, it } from "vitest";
import { parsePad } from "./pad";

const IW = "urn:bwb:BWBR0004770:artikel:25";
const LEIDRAAD = "urn:bwb:BWBR0024096:artikel:25";

describe("parsePad", () => {
  it("neemt het pad van graph-qa over", () => {
    const pad = parsePad({
      stappen: [{ van: IW, van_label: "Iw 25", verbinding: "beleidsregels", naar: LEIDRAAD, rang: "Gepubliceerd beleid", ronde: 1 }],
      leemtes: [{ van: IW, verbinding: "standpunten" }], knopen: [IW, LEIDRAAD], route: "Iw 25 → Leidraad 25", meer: 2,
    });
    expect(pad?.stappen[0]).toEqual({ van: IW, van_label: "Iw 25", verbinding: "beleidsregels", naar: LEIDRAAD,
      rang: "Gepubliceerd beleid", ronde: 1 });
    expect(pad?.leemtes).toEqual([{ van: IW, verbinding: "standpunten" }]);
    expect(pad?.knopen).toEqual([IW, LEIDRAAD]);
    expect(pad?.meer).toBe(2);
  });

  it("laat een rij die niet past weg en leidt de knopen af als ze ontbreken", () => {
    const pad = parsePad({ stappen: [{ van: IW, verbinding: "x", naar: LEIDRAAD }, { van: IW }, "kapot"] });
    expect(pad?.stappen).toHaveLength(1);
    expect(pad?.knopen).toEqual([IW, LEIDRAAD]);
    expect(pad?.route).toBe("");
  });

  it("geeft geen pad zonder stappen en leemtes", () => {
    expect(parsePad({})).toBeUndefined();
    expect(parsePad({ stappen: [], leemtes: [] })).toBeUndefined();
    expect(parsePad(null)).toBeUndefined();
    expect(parsePad("pad")).toBeUndefined();
  });
});

describe("het pad na herladen", () => {
  it("staat op het antwoorditem als het bericht het draagt, en anders niet", async () => {
    const { itemsUitGesprek } = await import("./geschiedenis");
    const bericht = (pad?: unknown) => ({ id: 1, rol: "assistant", tekst: "t", denk: "", bronnen: [], created: "2026-12-04T10:00:00Z",
      ...(pad ? { pad } : {}) });
    const pad = { stappen: [{ van: IW, verbinding: "beleidsregels", naar: LEIDRAAD }], knopen: [IW, LEIDRAAD], route: "r" };
    const uid = () => "x";
    const [met] = itemsUitGesprek([bericht(pad)] as never, uid).items;
    expect((met as { pad?: unknown }).pad).toEqual({ stappen: pad.stappen, leemtes: [], knopen: pad.knopen, route: "r" });
    const [zonder] = itemsUitGesprek([bericht()] as never, uid).items;
    expect("pad" in (zonder as object)).toBe(false);
  });
});
