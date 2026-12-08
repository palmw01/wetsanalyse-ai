import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { JAS_KLASSEN } from "./jas";
import { BRON, KLASSE_UITLEG, STAPPEN, WETSANALYSE_PARAM, buren, PLAAT_KOLOMMEN, plaatPijlen, stapMate, standUitParam, UITGANGSPUNTEN, type Stap } from "./wetsanalyseUitleg";

const WORTEL = join(__dirname, "..", "..");

describe("de stappen van de methode", () => {
  const stappen = STAPPEN as readonly Stap[];
  const codes = (key: string) => stappen.find((s) => s.key === key)!.delen.map((d) => d.code);

  it("alle stappen van de Leidraad: de startactiviteiten en zes hoofdactiviteiten, ook wat Lex niet doet", () => {
    expect(stappen.map((s) => s.soort)).toEqual(["Startactiviteiten", ...[1, 2, 3, 4, 5, 6].map((n) => `Hoofdactiviteit ${n}`)]);
    expect(stappen.map((s) => s.nummer)).toEqual(["a–d", "1", "2", "3", "4", "5", "6"]);
  });

  it("alle deelactiviteiten van de Leidraad: a–d, 1a–1g, 2a–2c, 3a–3d, 4a–4b", () => {
    expect(codes("start")).toEqual(["a", "b", "c", "d"]);
    expect(codes("werkgebied")).toEqual(["1a", "1b", "1c", "1d", "1e", "1f", "1g"]);
    expect(codes("structuur")).toEqual(["2a", "2b", "2c"]);
    expect(codes("betekenis")).toEqual(["3a", "3b", "3c", "3d"]);
    expect(codes("valideren")).toEqual(["4a", "4b"]);
  });

  it("de skill kent dezelfde zes stappen van het boek", () => {
    const bronnen = readFileSync(join(WORTEL, ".claude/skills/wetsanalyse/references/bronnen.md"), "utf8");
    for (const s of ["1. Bepalen van het werkgebied", "4. Valideren", "5. Signaleren van ontbrekend uitvoeringsbeleid", "6. Opstellen van het kennismodel"])
      expect(bronnen).toContain(s);
  });

  it("per deelactiviteit of Lex hem ondersteunt, met één zin; wat Lex niet doet, blijft staan", () => {
    for (const d of stappen.flatMap((s) => s.delen)) {
      expect(["ja", "deels", "nee"], d.titel).toContain(d.lex);
      expect(d.lexUitleg.length, d.titel).toBeGreaterThan(10);
    }
    // Het juridisch scenario hoort bij wetsanalyse (G10, besluit 7 dec 2026); het team (d) zit nog niet in Lex (V4).
    const mateVan = (code: string) => stappen.flatMap((s) => s.delen).find((d) => d.code === code)!.lex;
    expect(["1c", "1e", "3c"].map(mateVan)).toEqual(["ja", "ja", "ja"]);
    expect(mateVan("4a")).toBe("deels");
    expect(mateVan("d")).toBe("nee");
  });

  it("projecttypologie (b) en activiteiten kiezen (c) zitten in Lex (G8)", () => {
    const [b, c] = ["b", "c"].map((code) => stappen[0].delen.find((d) => d.code === code)!);
    expect([b.lex, c.lex]).toEqual(["ja", "ja"]);
    expect(b.lexUitleg).toMatch(/Startactiviteiten/);
    expect(c.lexUitleg).toMatch(/advies|adviseert/);
  });

  it("de stap: ja als alles in Lex zit, nee als niets, anders deels", () => {
    const mate = Object.fromEntries(stappen.map((s) => [s.key, stapMate(s)]));
    expect(mate).toEqual({ start: "deels", werkgebied: "ja", structuur: "ja", betekenis: "ja", valideren: "deels",
      beleid: "ja", kennismodel: "deels" });
    expect(stapMate({ ...stappen[0], delen: [{ ...stappen[0].delen[3] }] })).toBe("nee");
  });

  it("2b toont de JAS-klassen", () => {
    expect(stappen.flatMap((s) => s.delen).filter((d) => d.klassen).map((d) => d.code)).toEqual(["2b"]);
  });

  it("de sleutels zijn uniek, en elke stap zegt wat hij oplevert", () => {
    expect(new Set(stappen.map((s) => s.key)).size).toBe(stappen.length);
    for (const s of stappen) {
      expect(s.oplevert.length, s.key).toBeGreaterThan(10);
      expect(s.delen.length, s.key).toBeGreaterThan(0);
    }
  });

  it("één stijl aanhalingstekens", () => {
    expect(JSON.stringify(STAPPEN)).not.toMatch(/[‘’„]/);
  });
});

describe("de overzichtsplaat", () => {
  it("elke stap heeft een korte samenvatting en een eigen icoon; de startactiviteiten elk een icoon", () => {
    const stappen = STAPPEN as readonly Stap[];
    for (const s of stappen) expect(s.samenvatting.length, s.key).toBeLessThanOrEqual(70);
    expect(new Set(stappen.map((s) => s.icoon)).size).toBe(stappen.length);
    expect(stappen[0].delen.map((d) => d.icoon)).toEqual(["vlag", "lagen", "takenlijst", "team"]);
  });

  it("de kolommen van de plaat volgen de containerquery in globals.css; een pijl alleen binnen een rij", () => {
    const css = readFileSync(join(__dirname, "..", "app", "globals.css"), "utf8");
    for (const { vanaf, kolommen } of PLAAT_KOLOMMEN.slice(1)) {
      expect(css).toMatch(new RegExp(`@container methode-plaat \\(min-width: ${vanaf}rem\\) \\{\\s*\\.methode-plaat-raster \\{\\s*grid-template-columns: repeat\\(${kolommen},`));
    }
    expect(plaatPijlen(1)).toEqual([]);
    expect(plaatPijlen(2)).toEqual([0, 2, 4]);
    expect(plaatPijlen(3)).toEqual([0, 1, 3, 4]);
    // De selectors in de CSS zeggen hetzelfde: bij twee kolommen de oneven kaarten, bij drie alles behalve elke derde.
    expect(css).toContain(".methode-plaat-raster > li:nth-child(2n + 1):not(:last-child) [data-plaat-pijl]");
    expect(css).toContain(".methode-plaat-raster > li:not(:nth-child(3n)):not(:last-child) [data-plaat-pijl]");
  });

  it("de drie uitgangspunten van de skill staan eronder", () => {
    expect(UITGANGSPUNTEN.map((u) => u.titel)).toEqual(["Brongetrouw", "Twijfel is zichtbaar", "De mens stelt vast"]);
    const skill = readFileSync(join(WORTEL, ".claude/skills/wetsanalyse/SKILL.md"), "utf8");
    for (const t of ["Brongetrouw", "Twijfel is zichtbaar", "De mens stelt vast"]) expect(skill).toContain(t);
  });
});

describe("de JAS-klassen", () => {
  it("elke klasse uit lib/jas.ts heeft een uitleg, en er staan er niet meer", () => {
    expect(Object.keys(KLASSE_UITLEG).sort()).toEqual([...JAS_KLASSEN].sort());
  });
});

describe("de parameter", () => {
  it("zonder parameter is het venster dicht; een onbekende waarde of `overzicht` opent de plaat", () => {
    expect(WETSANALYSE_PARAM).toBe("wetsanalyse");
    expect(standUitParam(null)).toBeNull();
    expect(standUitParam(undefined)).toBeNull();
    expect(standUitParam("betekenis")).toBe("betekenis");
    expect(standUitParam("overzicht")).toBe("overzicht");
    expect(standUitParam("bestaat-niet")).toBe("overzicht");
  });

  it("buren: de start heeft geen vorige, activiteit 4 geen volgende", () => {
    expect(buren("start")).toMatchObject({ vorige: undefined, volgende: { key: "werkgebied" } });
    expect(buren("structuur")).toMatchObject({ vorige: { key: "werkgebied" }, volgende: { key: "betekenis" } });
    expect(buren("kennismodel").volgende).toBeUndefined();
  });
});

describe("de bron", () => {
  it("noemt de methode en BZK, met een link naar de openbare documentatie", () => {
    expect(BRON.tekst).toMatch(/Ausems, Bulles & Lokin/);
    expect(BRON.tekst).toMatch(/BZK/);
    expect(BRON.link.href).toBe("https://minbzk.github.io/wetsanalyse/");
    expect(BRON.tekst).toMatch(/vier startactiviteiten en zes hoofdactiviteiten/);
    expect(BRON.opmerking).toMatch(/zevende stap/);
  });
});
