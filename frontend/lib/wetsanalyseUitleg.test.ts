import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { JAS_KLASSEN } from "./jas";
import { BRON, KLASSE_UITLEG, STAPPEN, WETSANALYSE_PARAM, buren, stapUitParam, type Stap } from "./wetsanalyseUitleg";

const WORTEL = join(__dirname, "..", "..");

describe("de stappen van de methode", () => {
  it("volgen de bron: startactiviteit a en dan activiteit 1 tot en met 4", () => {
    expect(STAPPEN.map((s) => s.soort)).toEqual(["Startactiviteit a", "Activiteit 1", "Activiteit 2", "Activiteit 3", "Activiteit 4"]);
    expect(STAPPEN.map((s) => s.nummer)).toEqual(["a", "1", "2", "3", "4"]);
  });

  it("activiteit 2 heeft 2a–2c en activiteit 3 heeft 3a en 3b, zoals de skill", () => {
    const codes = (key: string) => STAPPEN.find((s) => s.key === key)!.delen.map((d) => d.code);
    expect(codes("structuur")).toEqual(["2a", "2b", "2c"]);
    expect(codes("betekenis")).toEqual(["3a", "3b"]);
    // De skill noemt dezelfde indeling (werkstromen B/C en D/F).
    const skill = readFileSync(join(WORTEL, ".claude/skills/wetsanalyse/SKILL.md"), "utf8");
    for (const a of ["activiteit 1", "activiteit 2a–b", "activiteit 2c", "activiteit 3a", "activiteit 3b"]) expect(skill).toContain(a);
  });

  it("activiteit 1 noemt analysevraag, deelvragen en bronselectie; 2b toont de JAS-klassen", () => {
    const titels = STAPPEN.find((s) => s.key === "werkgebied")!.delen.map((d) => d.titel);
    expect(titels).toEqual(expect.arrayContaining(["Analysevraag", "Deelvragen", "Bronselectie"]));
    const delen = (STAPPEN as readonly Stap[]).flatMap((s) => s.delen);
    expect(delen.filter((d) => d.klassen).map((d) => d.code)).toEqual(["2b"]);
  });

  it("de sleutels zijn uniek, en elke stap zegt wat hij oplevert en wat Lex doet", () => {
    expect(new Set(STAPPEN.map((s) => s.key)).size).toBe(STAPPEN.length);
    for (const s of STAPPEN) {
      expect(s.oplevert.length, s.key).toBeGreaterThan(10);
      expect(s.inLex.length, s.key).toBeGreaterThan(10);
      expect(s.delen.length, s.key).toBeGreaterThan(0);
    }
  });

  it("één stijl aanhalingstekens, geen ASCII-aanhalingstekens in de lopende tekst", () => {
    const tekst = JSON.stringify(STAPPEN);
    expect(tekst).not.toMatch(/[‘’„]/);
  });
});

describe("de JAS-klassen", () => {
  it("elke klasse uit lib/jas.ts heeft een uitleg, en er staan er niet meer", () => {
    expect(Object.keys(KLASSE_UITLEG).sort()).toEqual([...JAS_KLASSEN].sort());
  });
});

describe("de parameter", () => {
  it("zonder parameter is het venster dicht; een onbekende stap opent de start", () => {
    expect(WETSANALYSE_PARAM).toBe("wetsanalyse");
    expect(stapUitParam(null)).toBeNull();
    expect(stapUitParam(undefined)).toBeNull();
    expect(stapUitParam("betekenis")).toBe("betekenis");
    expect(stapUitParam("bestaat-niet")).toBe("start");
  });

  it("buren: de start heeft geen vorige, activiteit 4 geen volgende", () => {
    expect(buren("start")).toMatchObject({ vorige: undefined, volgende: { key: "werkgebied" } });
    expect(buren("structuur")).toMatchObject({ vorige: { key: "werkgebied" }, volgende: { key: "betekenis" } });
    expect(buren("valideren").volgende).toBeUndefined();
  });
});

describe("de bron", () => {
  it("noemt de methode en BZK, met een link naar de openbare documentatie", () => {
    expect(BRON.tekst).toMatch(/Ausems, Bulles & Lokin/);
    expect(BRON.tekst).toMatch(/BZK/);
    expect(BRON.link.href).toBe("https://minbzk.github.io/wetsanalyse/");
  });
});
