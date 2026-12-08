import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

/** Eén hook per patroon (generieke componenten, besluit gebruiker 9 nov 2026): een handeling met bezig, fout en opnieuw
 *  laden stond twee keer letterlijk in de scenario-componenten (review 8 dec 2026). Nu is het `useHandeling`
 *  (`lib/useHandeling.ts`), en de bewaker van onbewaarde wijzigingen per blok is `useOnbewaardPerBlok`. */

const ROOT = join(__dirname, "..");
const alle = (map: string): string[] => readdirSync(join(ROOT, map)).flatMap((n) => {
  const pad = `${map}/${n}`;
  return statSync(join(ROOT, pad)).isDirectory() ? alle(pad) : /\.tsx?$/.test(pad) && !pad.includes(".test.") ? [pad] : [];
});
const bestanden = [...alle("components"), ...alle("app"), ...alle("lib")];
const lees = (p: string) => readFileSync(join(ROOT, p), "utf8");

describe("één hook per patroon", () => {
  it("useHandeling staat alleen in lib/useHandeling.ts", () => {
    expect(bestanden.filter((p) => /function useHandeling\b/.test(lees(p)))).toEqual(["lib/useHandeling.ts"]);
  });

  it("useOnbewaardPerBlok staat alleen bij de bewaker", () => {
    expect(bestanden.filter((p) => /function useOnbewaardPerBlok\b/.test(lees(p)))).toEqual(["lib/useOnbewaardBewaker.ts"]);
  });
});
