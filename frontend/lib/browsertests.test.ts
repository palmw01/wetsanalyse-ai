// De herkansing van de browserregressie (`scripts/browsertests.mjs`) en de wachthelpers van de scripts
// (`scripts/wacht.mjs`): een vangnet dat zichtbaar blijft, en wachten op een toestand in plaats van op tijd.
import { describe, expect, it, vi } from "vitest";
// @ts-expect-error -- een los .mjs-script zonder typen
import { metHerkansing, verslag } from "../../scripts/browsertests.mjs";
// @ts-expect-error -- een los .mjs-script zonder typen
import { enkel, totDat } from "../scripts/wacht.mjs";

describe("metHerkansing", () => {
  it("een geslaagd script draait één keer en levert geen herkansing", () => {
    const draai = vi.fn(() => 0);
    expect(metHerkansing("scripts/test-x.mjs", draai, 1)).toEqual({ status: 0, herkansing: null });
    expect(draai).toHaveBeenCalledTimes(1);
  });

  it("een hapering slaagt bij de herkansing en blijft zichtbaar", () => {
    const log = vi.spyOn(console, "log").mockImplementation(() => {});
    const draai = vi.fn().mockReturnValueOnce(1).mockReturnValueOnce(0);
    const r = metHerkansing("scripts/test-x.mjs", draai, 1);
    expect(r).toEqual({ status: 0, herkansing: { test: "scripts/test-x.mjs", codes: [1, 0], geslaagd: true } });
    expect(log).toHaveBeenCalledWith(expect.stringContaining("::warning title=Browsertest herkansing::scripts/test-x.mjs"));
    log.mockRestore();
  });

  it("een echte fout faalt twee keer en houdt zijn exitcode; zonder herkansing één poging", () => {
    const log = vi.spyOn(console, "log").mockImplementation(() => {});
    expect(metHerkansing("t", () => 3, 1)).toEqual({ status: 3, herkansing: { test: "t", codes: [3, 3], geslaagd: false } });
    const draai = vi.fn(() => 1);
    expect(metHerkansing("t", draai, 0)).toEqual({ status: 1, herkansing: null });
    expect(draai).toHaveBeenCalledTimes(1);
    log.mockRestore();
  });

  it("het verslag noemt elke herkansing met haar uitkomst, en is leeg zonder", () => {
    expect(verslag("2/4", [])).toBe("");
    const tekst = verslag("2/4", [{ test: "scripts/test-x.mjs", codes: [1, 0], geslaagd: true },
      { test: "scripts/test-y.mjs", codes: [1, 1], geslaagd: false }]);
    expect(tekst).toContain("shard 2/4: 2 herkansing(en)");
    expect(tekst).toContain("| scripts/test-x.mjs | 1 → 0 | geslaagd bij herkansing |");
    expect(tekst).toContain("| scripts/test-y.mjs | 1 → 1 | faalde opnieuw |");
  });
});

describe("wacht.mjs", () => {
  it("totDat wacht tot de voorwaarde waar is en geeft haar waarde", async () => {
    let n = 0;
    await expect(totDat(() => (++n >= 3 ? "klaar" : 0), { stap: 1 })).resolves.toBe("klaar");
    expect(n).toBe(3);
  });

  it("totDat faalt na de time-out met wat hij verwachtte", async () => {
    await expect(totDat(() => false, { timeout: 20, stap: 5, bericht: "het paneel" })).rejects.toThrow(/Na 20 ms nog niet: het paneel/);
  });

  it("enkel wacht tot er precies één zichtbaar is, ook na even twee", async () => {
    const tellingen = [2, 2, 1];
    const zichtbaar = { count: vi.fn(async () => tellingen.shift() ?? 1) };
    const locator = { filter: vi.fn(() => zichtbaar) };
    await expect(enkel(locator, { timeout: 1000 })).resolves.toBe(zichtbaar);
    expect(locator.filter).toHaveBeenCalledWith({ visible: true });
    expect(zichtbaar.count).toHaveBeenCalledTimes(3);
  });
});
