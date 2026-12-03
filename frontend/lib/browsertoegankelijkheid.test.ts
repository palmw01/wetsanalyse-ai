// De preload die axe op elk scherm van de browserregressie draait (`scripts/browsertoegankelijkheid.mjs`), met een
// nagebootste Playwright-browser: elke open pagina wordt één keer gemeten vlak voor ze sluit, de rijen gaan als JSON naar
// de map, en een fout in de meting laat de test nooit falen.
import { mkdtempSync, readFileSync, readdirSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
// @ts-expect-error -- een los .mjs-script zonder typen
import * as bt from "../../scripts/browsertoegankelijkheid.mjs";

class NepPagina {
  gesloten = false;
  constructor(public ctx: NepContext, public adres = "http://127.0.0.1:3109/workbench?g=1") {}
  url() { return this.adres; }
  isClosed() { return this.gesloten; }
  context() { return this.ctx; }
  async close() { this.gesloten = true; }
}

class NepContext {
  paginas: NepPagina[] = [];
  luisteraars: ((p: NepPagina) => void)[] = [];
  on(_: string, f: (p: NepPagina) => void) { this.luisteraars.push(f); }
  pages() { return this.paginas.filter((p) => !p.gesloten); }
  async newPage(adres?: string) {
    const p = new NepPagina(this, adres);
    this.paginas.push(p);
    this.luisteraars.forEach((f) => f(p));
    return p;
  }
  async close() { this.paginas.forEach((p) => { p.gesloten = true; }); }
}

class NepBrowser {
  ctxs: NepContext[] = [];
  contexts() { return this.ctxs; }
  async newContext() { const c = new NepContext(); this.ctxs.push(c); return c; }
  async newPage() { const c = await this.newContext(); return c.newPage(); }
  async close() {}
}

const overtreding = { id: "color-contrast", impact: "serious", nodes: [{ target: "#a", samenvatting: "te licht" }, {}], help: "Contrast" };

describe("browsertoegankelijkheid", () => {
  it("meet elke open pagina één keer bij het sluiten en schrijft de rijen weg", async () => {
    const map = mkdtempSync(path.join(tmpdir(), "axe-"));
    const analyse = vi.fn(async () => [overtreding]);
    const b = bt.meetBrowser(new NepBrowser(), map, { script: "test-x.mjs", analyse });
    const ctx = await b.newContext();
    const p1 = await ctx.newPage();
    await ctx.newPage("about:blank");
    await p1.close();
    await ctx.close();
    await b.close();
    expect(analyse).toHaveBeenCalledTimes(2);
    const [bestand] = readdirSync(map);
    expect(bestand).toMatch(/^test-x-\d+\.json$/);
    const data = JSON.parse(readFileSync(path.join(map, bestand), "utf-8"));
    expect(data).toEqual({ script: "test-x.mjs", paginas: [
      { pad: "/workbench", overtredingen: [{ regel: "color-contrast", impact: "serious", plekken: 2, uitleg: "Contrast",
        voorbeelden: [{ target: "#a", samenvatting: "te licht" }, { target: "", samenvatting: "" }] }] }] });
  });

  it("een fout of een time-out in de meting laat de test niet falen", async () => {
    const map = mkdtempSync(path.join(tmpdir(), "axe-"));
    const fout = vi.spyOn(console, "error").mockImplementation(() => {});
    const b = bt.meetBrowser(new NepBrowser(), map, { analyse: async () => { throw new Error("kapot"); } });
    const p = await b.newPage();
    await expect(p.close()).resolves.toBeUndefined();
    await b.close();
    expect(readdirSync(map)).toEqual([]);
    expect(fout).toHaveBeenCalledWith(expect.stringContaining("kapot"));
    fout.mockRestore();
  });

  it("zonder AXE_RAPPORT doet de preload niets; met omhult hij chromium.launch één keer", async () => {
    const launch = vi.fn(async () => new NepBrowser());
    const chromium = { launch };
    bt.hoofd({}, () => ({ chromium }));
    expect(chromium.launch).toBe(launch);
    bt.hoofd({ AXE_RAPPORT: "/tmp/x" }, () => ({ chromium }));
    bt.hoofd({ AXE_RAPPORT: "/tmp/x" }, () => ({ chromium }));
    expect(chromium.launch).not.toBe(launch);
    await chromium.launch();
    expect(launch).toHaveBeenCalledTimes(1);
  });

  it("een rij zonder bruikbaar adres telt niet", () => {
    expect(bt.rij("niet-een-url", [])).toBeNull();
    expect(bt.rij("http://h/a", [])).toEqual({ pad: "/a", overtredingen: [] });
  });
});

describe("laatAnimatiesUitlopen", () => {
  it("wacht op eindige animaties en niet op een spinner", async () => {
    let klaar = () => {};
    const rise = { effect: { getTiming: () => ({ iterations: 1 }) }, finished: new Promise<void>((r) => { klaar = r; }) };
    const spinner = { effect: { getTiming: () => ({ iterations: Infinity }) }, finished: new Promise(() => {}) };
    vi.stubGlobal("document", { getAnimations: () => [rise, spinner] });
    try {
      const pagina = { evaluate: (f: () => Promise<unknown>) => f() };
      let af = false;
      const wacht = bt.laatAnimatiesUitlopen(pagina).then(() => { af = true; });
      await Promise.resolve();
      expect(af).toBe(false);
      klaar();
      await wacht;
      expect(af).toBe(true);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});

describe("analyseer", () => {
  it("draait axe met de regels van de harde toets en geeft per plek selector en samenvatting", async () => {
    const run = vi.fn(async () => ({ violations: [{ id: "color-contrast", impact: "serious", help: "Contrast",
      nodes: [{ target: ["main", "#a"], failureSummary: "Fix any of the following:\n  te licht" }, { target: ["#b"] }] }] }));
    vi.stubGlobal("document", { getAnimations: () => [] });
    vi.stubGlobal("axe", { run });
    try {
      const geladen: string[] = [];
      const pagina = { evaluate: (f: unknown, arg?: unknown) => (typeof f === "string" ? (geladen.push(f), undefined)
        : (f as (a: unknown) => unknown)(arg)) };
      const uit = await bt.analyseer(pagina);
      expect(geladen).toHaveLength(1);
      expect(run).toHaveBeenCalledWith({ exclude: [["nextjs-portal"]] }, expect.objectContaining({
        runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] }, resultTypes: ["violations"] }));
      expect(uit).toEqual([{ id: "color-contrast", impact: "serious", help: "Contrast",
        nodes: [{ target: "main #a", samenvatting: "te licht" }, { target: "#b", samenvatting: "" }] }]);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
