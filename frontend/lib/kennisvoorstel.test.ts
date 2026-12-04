import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { KENNIS_AFSPRAKEN, KENNIS_EISEN } from "./kennisvoorstel";

// De eisen in Lex en in de skill contenttoets zijn dezelfde afspraken (plan contenttoets-bronnen, T0).
const skill = readFileSync(join(__dirname, "../../.claude/skills/contenttoets/references/bronkeuze.md"), "utf8").toLowerCase();

describe("de eisen aan een stuk in de kennisbank", () => {
  it("staan ook in de skill", () => {
    const woorden: Record<string, string> = {
      "Vastgesteld": "vastgesteld", "Gepubliceerd of publiceerbaar": "gepubliceerd of publiceerbaar",
      "Geen persoonsgegevens": "geen persoonsgegevens", "Versie en datum": "versie en datum", "Leesbaar": "leesbaar",
      "Het hele stuk": "het hele stuk", "De wet gaat voor": "normhiërarchie",
    };
    expect(KENNIS_EISEN.map((e) => e.kop)).toEqual(Object.keys(woorden));
    for (const w of Object.values(woorden)) expect(skill).toContain(w);
  });

  it("noemen de vier ogen en de vrijgave", () => {
    expect(skill).toContain("vier ogen");
    expect(skill).toContain("vrij voor beoordeling");
    expect(KENNIS_AFSPRAKEN.join(" ")).toMatch(/vier ogen/);
    expect(KENNIS_AFSPRAKEN.join(" ")).toMatch(/vrij voor beoordeling/);
  });
});
