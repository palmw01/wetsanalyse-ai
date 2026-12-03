// De herkansing van de browserregressie (`scripts/browsertests.mjs`) en de wachthelpers van de scripts
// (`scripts/wacht.mjs`): een vangnet dat zichtbaar blijft, en wachten op een toestand in plaats van op tijd.
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
// @ts-expect-error -- een los .mjs-script zonder typen
import { hoofd, metHerkansing, verslag } from "../../scripts/browsertests.mjs";
// @ts-expect-error -- een los .mjs-script zonder typen
import { enkel, totDat, voerCommandoUit } from "../scripts/wacht.mjs";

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

describe("hoofd: een shard draaien", () => {
  const tests = ["scripts/test-a.mjs", "scripts/test-b.mjs", "scripts/test-c.mjs"];
  const stil = () => {};

  it("--lijst toont de indeling, zonder iets te draaien", () => {
    const regels: string[] = [];
    const draaiScript = vi.fn();
    expect(hoofd(["--lijst", "2"], { tests, draaiScript, log: (r: string) => regels.push(r) })).toBe(0);
    expect(regels).toHaveLength(2);
    expect(draaiScript).not.toHaveBeenCalled();
  });

  it("een verkeerd argument is exitcode 2", () => {
    const fout = vi.spyOn(console, "error").mockImplementation(() => {});
    expect(hoofd(["5/4"], { tests, log: stil })).toBe(2);
    expect(hoofd([], { tests, log: stil })).toBe(2);
    fout.mockRestore();
  });

  it("draait de scripts van de shard; een hapering slaagt bij de herkansing en komt in het verslag", () => {
    const map = mkdtempSync(path.join(tmpdir(), "herkansing-"));
    const env = { GITHUB_STEP_SUMMARY: path.join(map, "samenvatting.md"), BROWSER_HERKANSINGEN: path.join(map, "h", "1.json") };
    const pogingen: Record<string, number> = {};
    const draaiScript = vi.fn((t: string) => ((pogingen[t] = (pogingen[t] ?? 0) + 1) === 1 && t.endsWith("b.mjs") ? 1 : 0));
    expect(hoofd(["1/1"], { env, tests, draaiScript, log: stil })).toBe(0);
    expect(draaiScript.mock.calls.map(([t]) => t)).toEqual([tests[0], tests[1], tests[1], tests[2]]);
    expect(readFileSync(env.GITHUB_STEP_SUMMARY, "utf-8")).toContain("| scripts/test-b.mjs | 1 → 0 | geslaagd bij herkansing |");
    expect(JSON.parse(readFileSync(env.BROWSER_HERKANSINGEN, "utf-8"))).toEqual({ shard: "1/1",
      herkansingen: [{ test: "scripts/test-b.mjs", codes: [1, 0], geslaagd: true }] });
  });

  it("een echte fout stopt de shard met zijn exitcode; zonder herkansing geen verslag", () => {
    const map = mkdtempSync(path.join(tmpdir(), "herkansing-"));
    const env = { BROWSER_HERKANSING: "0", BROWSER_HERKANSINGEN: path.join(map, "1.json") };
    const draaiScript = vi.fn((t: string) => (t.endsWith("a.mjs") ? 4 : 0));
    expect(hoofd(["1/1"], { env, tests, draaiScript, log: stil })).toBe(4);
    expect(draaiScript).toHaveBeenCalledTimes(1);
    expect(() => readFileSync(env.BROWSER_HERKANSINGEN)).toThrow();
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

  it("voerCommandoUit typt, wacht tot de regel gekozen is en het veld hem aanwijst, en geeft dan Enter", async () => {
    const stappen: string[] = [];
    const aangewezen = ["", "r-3"];
    const gekozen = { waitFor: vi.fn(async () => { stappen.push("gekozen"); }), getAttribute: vi.fn(async () => "r-3") };
    const pagina = { locator: vi.fn(() => gekozen) };
    const veld = {
      page: () => pagina,
      fill: vi.fn(async (t: string) => { stappen.push(`typ ${t}`); }),
      getAttribute: vi.fn(async () => aangewezen.shift() ?? "r-3"),
      press: vi.fn(async (k: string) => { stappen.push(k); }),
    };
    await voerCommandoUit(veld, "/context", { typ: "/con" });
    expect(pagina.locator).toHaveBeenCalledWith('[data-commandomenu] [role="option"][aria-selected="true"][data-commando="/context"]');
    expect(stappen).toEqual(["typ /con", "gekozen", "Enter"]);
    expect(veld.getAttribute).toHaveBeenCalledTimes(2);
  });
});
