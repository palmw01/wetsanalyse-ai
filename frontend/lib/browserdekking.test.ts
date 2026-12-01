// De preload die de dekking van de browserregressie meet (`scripts/browserdekking.mjs`, plan SonarQube G2). Met een
// nagebootste Playwright-browser en een nagebootste monocart: wat hier telt is dat elke pagina meet, dat de meting bij
// het sluiten wegschrijft, dat een fout de test nooit laat falen, en dat alleen eigen code in de LCOV komt.
import { mkdtempSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
// @ts-expect-error -- een los .mjs-script zonder typen
import * as bd from "../../scripts/browserdekking.mjs";

type Meting = { url: string };

class NepPagina {
  gestart = 0;
  gestopt = 0;
  gesloten = false;
  constructor(public ctx: NepContext, public metingen: Meting[] = [{ url: "http://localhost:3109/_next/static/a.js" },
    { url: "chrome-extension://x/y.js" }]) {}
  coverage = {
    startJSCoverage: async () => { this.gestart++; },
    stopJSCoverage: async () => { this.gestopt++; return this.metingen; },
  };
  context() { return this.ctx; }
  async close() { this.gesloten = true; }
}

class NepContext {
  paginas: NepPagina[] = [];
  luisteraars: ((p: NepPagina) => void)[] = [];
  gesloten = false;
  on(_: string, f: (p: NepPagina) => void) { this.luisteraars.push(f); }
  async newPage() {
    const p = new NepPagina(this);
    this.paginas.push(p);
    this.luisteraars.forEach((f) => f(p));
    return p;
  }
  async close() { this.gesloten = true; }
}

class NepBrowser {
  ctxs: NepContext[] = [];
  gesloten = false;
  contexts() { return this.ctxs; }
  async newContext() { const c = new NepContext(); this.ctxs.push(c); return c; }
  async newPage() { const c = await this.newContext(); return c.newPage(); }
  async close() { this.gesloten = true; }
}

function nepRapport() {
  const rapporten: { opties: Record<string, unknown>; toegevoegd: Meting[]; klaar: boolean }[] = [];
  const maak = async (opties: Record<string, unknown>) => {
    const r = { opties, toegevoegd: [] as Meting[], klaar: false };
    rapporten.push(r);
    return { add: async (m: Meting[]) => { r.toegevoegd.push(...m); }, generate: async () => { r.klaar = true; } };
  };
  return { rapporten, maak };
}

const tmp = () => mkdtempSync(path.join(tmpdir(), "browserdekking-"));

afterEach(() => vi.restoreAllMocks());

describe("eigenPad", () => {
  it.each([
    ["turbopack:///[project]/frontend/components/A.tsx", "components/A.tsx"],
    ["[project]/components/werkplek/B.tsx", "components/werkplek/B.tsx"],
    ["webpack://_N_E/./lib/c.ts", "lib/c.ts"],
    ["file:///home/runner/work/repo/frontend/app/page.tsx", "app/page.tsx"],
    ["components\\ui\\Knop.tsx", "components/ui/Knop.tsx"],
    ["[project]/lib/a%20b.ts?x=1", "lib/a b.ts"],
  ])("%s → %s", (bron, pad) => expect(bd.eigenPad(bron)).toBe(pad));

  it.each([
    "[project]/node_modules/react/index.js",
    "[project]/frontend/node_modules/next/dist/client.js",
    "localhost-3109/_next/static/chunks/x.js",
    "[turbopack]/browser/dev/hmr-client.ts",
    "[project]/components/stijl.css",
  ])("%s is niet van ons", (bron) => expect(bd.eigenPad(bron)).toBeNull());
});

describe("eigenScript en opties", () => {
  it("alleen wat next dev serveert", () => {
    expect(bd.eigenScript("http://localhost:3109/_next/static/chunks/a.js")).toBe(true);
    expect(bd.eigenScript("http://127.0.0.1:3109/workbench")).toBe(false);
    expect(bd.eigenScript("chrome-extension://x/_next/static/a.js")).toBe(false);
  });

  it("filtert op script en bron, en geeft de paden vanaf frontend/", () => {
    const o = bd.opties("/uit", { extra: 1 });
    expect(o.outputDir).toBe("/uit");
    expect(o.extra).toBe(1);
    expect(o.entryFilter({ url: "http://localhost:3109/_next/static/a.js" })).toBe(true);
    expect(o.sourceFilter("[project]/node_modules/x.js")).toBe(false);
    expect(o.sourcePath("[project]/components/A.tsx")).toBe("components/A.tsx");
    expect(o.sourcePath("iets/anders.js")).toBe("iets/anders.js");
  });
});

describe("meetBrowser", () => {
  it("meet elke pagina vanaf het begin en schrijft bij het sluiten weg", async () => {
    const map = tmp();
    const { rapporten, maak } = nepRapport();
    const browser = bd.meetBrowser(new NepBrowser(), map, maak);
    const los = await browser.newPage();
    const ctx = await browser.newContext();
    const p1 = await ctx.newPage();
    const p2 = await ctx.newPage();
    expect([los.gestart, p1.gestart, p2.gestart]).toEqual([1, 1, 1]);
    await p2.close();
    expect(p2.gestopt).toBe(1);
    expect(p2.gesloten).toBe(true);
    await ctx.close();
    expect(p1.gestopt).toBe(1);
    expect(los.gestopt).toBe(0);
    await browser.close();
    expect(los.gestopt).toBe(1);
    expect(browser.gesloten).toBe(true);
    expect(rapporten).toHaveLength(1);
    const [r] = rapporten;
    expect(r.klaar).toBe(true);
    // Drie pagina's, per pagina alleen het script van next dev.
    expect(r.toegevoegd.map((m) => m.url)).toEqual(Array(3).fill("http://localhost:3109/_next/static/a.js"));
    const raw = (r.opties.reports as [string, { outputDir: string }][])[0];
    expect(raw[0]).toBe("raw");
    expect(path.dirname(raw[1].outputDir)).toBe(path.join(map, "ruw"));
  });

  it("volgt een context die er al was en een popup, en meet een pagina één keer", async () => {
    const kaal = new NepBrowser();
    const ctx = await kaal.newContext();
    const { rapporten, maak } = nepRapport();
    const browser = bd.meetBrowser(kaal, tmp(), maak);
    bd.meetBrowser(browser, tmp(), maak); // tweede keer omhullen verandert niets aan de context
    const popup = new NepPagina(ctx);
    ctx.luisteraars.forEach((f) => f(popup));
    await ctx.newPage();
    expect(popup.gestart).toBe(1);
    await browser.close();
    expect(popup.gestopt).toBe(1);
    expect(rapporten.length).toBeGreaterThan(0);
  });

  it("schrijft niets zonder meting, en een fout laat de test niet falen", async () => {
    const fout = vi.spyOn(console, "error").mockImplementation(() => {});
    const { rapporten, maak } = nepRapport();
    const leeg = bd.meetBrowser(new NepBrowser(), tmp(), maak);
    (await leeg.newPage()).metingen = [];
    await leeg.close();
    expect(rapporten).toHaveLength(0);

    const kapot = bd.meetBrowser(new NepBrowser(), tmp(), async () => { throw new Error("kapot"); });
    const p = await kapot.newPage();
    p.coverage.stopJSCoverage = async () => { throw new Error("weg"); };
    const q = await kapot.newPage();
    await kapot.close();
    expect(kapot.gesloten).toBe(true);
    expect(fout.mock.calls.flat().join(" ")).toContain("stop mislukt: weg");
    expect(q.gestopt).toBe(1);
    expect(fout.mock.calls.flat().join(" ")).toContain("wegschrijven mislukt");

    const nietGestart = bd.meetBrowser(new NepBrowser(), tmp(), maak);
    const ctx = await nietGestart.newContext();
    ctx.luisteraars.unshift((pg: NepPagina) => { pg.coverage.startJSCoverage = async () => { throw new Error("nee"); }; });
    const r = await ctx.newPage();
    await nietGestart.close();
    expect(r.gestopt).toBe(0);
    expect(fout.mock.calls.flat().join(" ")).toContain("start mislukt: nee");
  });
});

describe("installeer en hoofd", () => {
  it("omhult chromium.launch één keer", async () => {
    const browser = new NepBrowser();
    const chromium = { launch: vi.fn<(opties?: unknown) => Promise<NepBrowser>>(async () => browser) };
    const meet = vi.fn((b: unknown) => b);
    bd.installeer(chromium, "/map", meet);
    const omhuld = chromium.launch;
    bd.installeer(chromium, "/map", meet);
    expect(chromium.launch).toBe(omhuld);
    expect(await chromium.launch({ headless: true })).toBe(browser);
    expect(meet).toHaveBeenCalledWith(browser, "/map");
  });

  it("zonder vlag doet de preload niets, met vlag omhult hij Playwright", async () => {
    const chromium: Record<string, unknown> = { launch: async () => new NepBrowser() };
    const laad = vi.fn(() => ({ chromium }));
    expect(await bd.hoofd([], {}, laad)).toBe(0);
    expect(laad).not.toHaveBeenCalled();
    expect(await bd.hoofd([], { BROWSERDEKKING: tmp() }, laad)).toBe(0);
    expect(chromium.__browserdekking).toBe(true);
  });

  it("zonder Playwright meldt de preload dat en gaat door", async () => {
    const fout = vi.spyOn(console, "error").mockImplementation(() => {});
    expect(await bd.hoofd([], { BROWSERDEKKING: "x" }, () => { throw new Error("geen playwright"); })).toBe(0);
    expect(fout).toHaveBeenCalledWith("browserdekking: niet actief: geen playwright");
  });

  it("de opdrachtregel kent alleen lcov met map en doel", async () => {
    const fout = vi.spyOn(console, "error").mockImplementation(() => {});
    expect(await bd.hoofd(["iets"], {})).toBe(2);
    expect(await bd.hoofd(["lcov", "map"], {})).toBe(2);
    expect(fout).toHaveBeenCalledTimes(2);
  });
});

const LCOV = [
  "TN:", "SF:components\\A.tsx", "DA:1,1", "end_of_record",
  "TN:", "SF:localhost-3109\\_next\\static\\chunks\\x.js", "DA:1,1", "end_of_record",
  "TN:", "SF:lib/b.ts", "FN:1,f", "FNDA:2,f", "DA:2,0", "end_of_record", "",
].join("\r\n");

describe("naar LCOV", () => {
  it("houdt alleen eigen code, met /", () => {
    const uit = bd.alleenEigen(LCOV);
    expect(uit.match(/^SF:.*$/gm)).toEqual(["SF:components/A.tsx", "SF:lib/b.ts"]);
    expect(uit.match(/^end_of_record$/gm)).toHaveLength(2);
    expect(uit).toContain("FNDA:2,f");
  });

  it("voegt de ruwe metingen samen tot één gefilterde LCOV", async () => {
    const map = tmp();
    mkdirSync(path.join(map, "ruw", "1-1"), { recursive: true });
    mkdirSync(path.join(map, "ruw", "2-1"), { recursive: true });
    const gezien: Record<string, unknown>[] = [];
    class Rapport {
      constructor(public o: Record<string, unknown>) { gezien.push(o); }
      async generate() {
        mkdirSync(this.o.outputDir as string, { recursive: true });
        writeFileSync(path.join(this.o.outputDir as string, "lcov.info"), LCOV);
      }
    }
    const log = vi.spyOn(console, "log").mockImplementation(() => {});
    const doel = path.join(map, "uit", "lcov-1.info");
    expect(await bd.hoofd(["lcov", map, doel], {}, undefined, Rapport)).toBe(0);
    expect(log).toHaveBeenCalledWith(`browserdekking: ${doel}`);
    expect((gezien[0].inputDir as string[]).map((d) => path.basename(d)).sort()).toEqual(["1-1", "2-1"]);
    expect(gezien[0].reports).toEqual([["lcovonly", { file: "lcov.info" }]]);
    expect(readFileSync(doel, "utf8").match(/^SF:.*$/gm)).toEqual(["SF:components/A.tsx", "SF:lib/b.ts"]);
  });

  it("zonder ruwe meting geen LCOV", async () => {
    const log = vi.spyOn(console, "log").mockImplementation(() => {});
    const map = tmp();
    expect(await bd.naarLcov(map, path.join(map, "x.info"))).toBeNull();
    expect(await bd.hoofd(["lcov", map, path.join(map, "x.info")], {})).toBe(0);
    expect(log).toHaveBeenCalledWith("browserdekking: geen meting");
  });
});
