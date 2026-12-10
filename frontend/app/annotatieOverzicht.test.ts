import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

// Eén annotatieoverzicht (plan annotaties-en-begrippen-scheiden A2/A3, kernprincipe: één component per patroon).
// `/annotaties` en het artefact JAS-annotaties van een werkgebied tonen dezelfde lijst, `AnnotatieOverzicht`; het
// artefact bouwt geen eigen lijst van markeringen meer (de oude `ElementenTab`).
const ROOT = join(__dirname, "..");
const bron = (pad: string) => readFileSync(join(ROOT, pad), "utf8");
function bestanden(map: string): string[] {
  return readdirSync(join(ROOT, map)).flatMap((naam) => {
    const pad = join(map, naam);
    if (statSync(join(ROOT, pad)).isDirectory()) return bestanden(pad);
    return /\.tsx?$/.test(naam) && !/\.test\.tsx?$/.test(naam) ? [pad] : [];
  });
}
const CODE = ["app", "components", "lib"].flatMap(bestanden);
const OVERZICHT = join("components", "annotaties", "AnnotatieOverzicht.tsx");

describe("één annotatieoverzicht", () => {
  it("de kaarten en de lagen van een werkgebied staan alleen in AnnotatieOverzicht", () => {
    const kaarten = CODE.filter((p) => p !== OVERZICHT && /<AnnotatieKaart\b/.test(bron(p)));
    expect(kaarten).toEqual([]);
    const lagen = CODE.filter((p) => p !== OVERZICHT && p !== join("lib", "api.ts") && /lijstWerkgebiedLagen\(/.test(bron(p)));
    expect(lagen).toEqual([]);
  });

  it("de pagina /annotaties en het artefact gebruiken het allebei", () => {
    expect(bron(join("components", "annotaties", "AnnotatiesClient.tsx"))).toMatch(/<AnnotatieOverzicht\b/);
    expect(bron(join("components", "werkgebieden", "DetailPaginas.tsx"))).toMatch(/<AnnotatieOverzicht\b[^>]*werkgebiedId=/);
  });

  it("de oude tab Elementen komt niet terug", () => {
    expect(existsSync(join(ROOT, "components", "werkgebieden", "ElementenTab.tsx"))).toBe(false);
    expect(CODE.filter((p) => /\b(ElementenTab|SelectieBalk|DekkingBalk)\b/.test(bron(p)))).toEqual([]);
  });
});
