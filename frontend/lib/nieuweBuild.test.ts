import { describe, expect, it, vi } from "vitest";

import { foutTekst } from "./api";
import { herkenNieuweBuild, isNieuweBuild, isNieuweBuildNa, NIEUWE_BUILD_TEKST, NieuweBuildFout, serverHeeftNieuweBuild } from "./nieuweBuild";

/** De meldingen zoals de browsers en bundlers ze geven als een chunk van de vorige build weg is. */
const LAADFOUTEN = [
  // Het geval op acceptatie (2 dec 2026): de layoutworker van de graaf, in Firefox.
  "Uncaught NetworkError: Failed to execute 'importScripts' on 'WorkerGlobalScope': The script at 'https://lex.example/_next/static/chunks/turbopack-1a2b.js' failed to load.",
  "Failed to fetch dynamically imported module: https://lex.example/_next/static/chunks/abc.js",
  "error loading dynamically imported module: https://lex.example/_next/static/chunks/abc.js",
  "Importing a module script failed.",
  "Loading chunk 812 failed.\n(error: https://lex.example/_next/static/chunks/812.js)",
  "Failed to load chunk /_next/static/chunks/abc.js from module 123",
];

const antwoord = (build: unknown, ok = true) => vi.fn(async () => (ok ? Response.json({ build }) : new Response("", { status: 404 })));

describe("isNieuweBuild", () => {
  it.each(LAADFOUTEN)("herkent %s", (tekst) => {
    expect(isNieuweBuild(new Error(tekst))).toBe(true);
    expect(isNieuweBuild(tekst)).toBe(true);
  });

  it("herkent een ChunkLoadError aan zijn naam, een ErrorEvent van een worker en een afgewezen belofte", () => {
    const chunk = Object.assign(new Error("Loading chunk app/page failed."), { name: "ChunkLoadError" });
    expect(isNieuweBuild(chunk)).toBe(true);
    expect(isNieuweBuild({ message: LAADFOUTEN[0] })).toBe(true);
    expect(isNieuweBuild({ reason: new TypeError(LAADFOUTEN[1]) })).toBe(true);
    expect(isNieuweBuild(new NieuweBuildFout())).toBe(true);
  });

  it("een gewone fout is geen nieuwe build", () => {
    for (const f of [new TypeError("Failed to fetch"), new Error("De graaf is tijdelijk niet beschikbaar."), null, undefined, 42, {}, ""]) {
      expect(isNieuweBuild(f)).toBe(false);
    }
  });

  it("foutTekst geeft de zin voor de jurist, niet de tekst van de browser", () => {
    expect(foutTekst(new NieuweBuildFout(new Error(LAADFOUTEN[0])))).toBe(NIEUWE_BUILD_TEKST);
  });
});

describe("serverHeeftNieuweBuild", () => {
  it("vergelijkt de build van de server met die van de bundel", async () => {
    expect(await serverHeeftNieuweBuild("oud", antwoord("nieuw"))).toBe(true);
    expect(await serverHeeftNieuweBuild("oud", antwoord("oud"))).toBe(false);
  });

  it("weet het niet zonder eigen build, zonder antwoord of met een vreemd antwoord", async () => {
    const haal = antwoord("nieuw");
    expect(await serverHeeftNieuweBuild("", haal)).toBeNull();
    expect(haal).not.toHaveBeenCalled();
    expect(await serverHeeftNieuweBuild("oud", antwoord("", true))).toBeNull();
    expect(await serverHeeftNieuweBuild("oud", antwoord(null))).toBeNull();
    expect(await serverHeeftNieuweBuild("oud", antwoord("x", false))).toBeNull();
    expect(await serverHeeftNieuweBuild("oud", vi.fn(async () => { throw new TypeError("Failed to fetch"); }))).toBeNull();
  });

  it("vraagt zonder cache", async () => {
    const haal = antwoord("oud");
    await serverHeeftNieuweBuild("oud", haal);
    expect(haal).toHaveBeenCalledWith("/api/build", { cache: "no-store" });
  });
});

describe("herkenNieuweBuild", () => {
  it("een andere build op de server beslist, ook als de fout niets zegt (een worker in Firefox)", async () => {
    const kaal = { type: "error" };
    const f = await herkenNieuweBuild(kaal, { eigen: "oud", haal: antwoord("nieuw") });
    expect(f).toBeInstanceOf(NieuweBuildFout);
    expect((f as NieuweBuildFout).oorzaak).toBe(kaal);
  });

  it("dezelfde build: de fout blijft wat hij was, ook als hij op een laadfout lijkt", async () => {
    const fout = new Error(LAADFOUTEN[1]);
    expect(await herkenNieuweBuild(fout, { eigen: "oud", haal: antwoord("oud") })).toBe(fout);
  });

  it("weet de server het niet, dan telt de tekst", async () => {
    expect(await herkenNieuweBuild(new Error(LAADFOUTEN[0]), { eigen: "", haal: antwoord("x") })).toBeInstanceOf(NieuweBuildFout);
    const gewoon = new Error("iets anders");
    expect(await herkenNieuweBuild(gewoon, { eigen: "", haal: antwoord("x") })).toBe(gewoon);
  });

  it("een al herkende fout gaat niet opnieuw naar de server", async () => {
    const haal = antwoord("nieuw");
    const f = new NieuweBuildFout();
    expect(await herkenNieuweBuild(f, { eigen: "oud", haal })).toBe(f);
    expect(haal).not.toHaveBeenCalled();
  });
});

describe("isNieuweBuildNa", () => {
  it("zegt alleen of het een nieuwe build is", async () => {
    expect(await isNieuweBuildNa({ type: "error" }, { eigen: "oud", haal: antwoord("nieuw") })).toBe(true);
    expect(await isNieuweBuildNa(new Error(LAADFOUTEN[0]), { eigen: "oud", haal: antwoord("oud") })).toBe(false);
  });
});
