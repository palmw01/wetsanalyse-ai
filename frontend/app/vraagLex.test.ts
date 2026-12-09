import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

// Eén Vraag Lex (ontdubbelen PR 5, kernprincipe van de gebruiker: één component per patroon). De knop is overal
// `VraagLexKnop`, de suggesties staan in één register per soort (`lib/vraagLex.ts`), en elke plek geeft alleen haar
// onderwerp mee. Geen eigen knop met de tekst *Vraag Lex*, geen voorgevulde vraag naast het register, geen dode haak.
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
const KNOP = join("components", "werkplek", "VraagLexKnop.tsx");

describe("één Vraag Lex", () => {
  it("de tekst Vraag Lex of Bespreek met Lex op een knop staat alleen in VraagLexKnop", () => {
    // Als JSX-tekst of als string-literal in een knop; uitleg in een zin ("Vraag Lex om …") telt niet.
    const plekken = CODE.filter((p) => p.endsWith(".tsx") && p !== KNOP
      && (/>\s*(Vraag Lex|Bespreek met Lex)\s*</.test(bron(p)) || /["'`](Vraag Lex|Bespreek met Lex)["'`]/.test(bron(p))));
    expect(plekken).toEqual([]);
  });

  it("geen eigen ketens naast het register", () => {
    for (const p of CODE) {
      const s = bron(p);
      expect(s, p).not.toMatch(/onVraagOverBron|onVraagLex\b/);
      // De oude markeringsketen (`onVraag(el, view)`) is `vraagOnderwerp`.
      expect(s, p).not.toMatch(/\bonVraag=\{/);
    }
  });

  it("een vraag-URL komt alleen uit vraagUrl", () => {
    // In een string (niet in uitleg tussen backticks in commentaar): "/workbench?vraag=…".
    const bouwers = CODE.filter((p) => /["'][^"'\n]*[?&]vraag=/.test(bron(p)) && p !== join("lib", "vraagLex.ts"));
    expect(bouwers).toEqual([]);
  });

  it("de kop van venster, annotatie en werkgebiedpaneel draagt de knop", () => {
    for (const p of ["components/werkplek/ContextPaneel.tsx", "components/annotaties/NodeAnnotatiePaneel.tsx",
      "components/werkplek/WerkgebiedArtefactPaneel.tsx"]) {
      expect(bron(p), p).toMatch(/<VraagLexKnop (primair=\{primair\} [^>]*)?onderwerp=/);
    }
  });

  it("elke detailpagina onder een werkgebied heeft Bespreek met Lex in de kop", () => {
    // Elk artefact kent een *Bespreek met Lex* (verzoek gebruiker 9 dec 2026), en de kop van het werkgebied zelf ook:
    // daar stond *Nieuw gesprek*, dezelfde handeling met een andere naam.
    const zonder = bestanden(join("components", "werkgebieden"))
      .filter((p) => /<PaginaKop\b/.test(bron(p)))
      .filter((p) => (bron(p).match(/<PaginaKop\b/g) ?? []).length > (bron(p).match(/VraagLexKnop primair|bespreek\(/g) ?? []).length);
    expect(zonder).toEqual([]);
    expect(bron("components/werkgebieden/ProjectKop.tsx")).not.toMatch(/>\s*Nieuw gesprek\s*</);
  });

  it("een artefactpagina bespreekt het artefact, niet het hele werkgebied", () => {
    // Het onderwerp heeft de suggesties van dát artefact (`artefactOnderwerp`), niet de negentien van het werkgebied.
    for (const p of ["DetailPaginas.tsx", "BronnenRegister.tsx", "BegripTerm.tsx"]) {
      const s = bron(join("components", "werkgebieden", p));
      expect(s, p).toMatch(/artefactOnderwerp\(/);
      expect(s, p).not.toMatch(/soort: "werkgebied", werkgebied_id: wg\.id, id: ""/);
    }
  });

  it("het paneel naast het gesprek heeft voor elk soort artefact een onderwerp", () => {
    // `vraagOverVan` is een switch zonder default: een nieuw soort zonder onderwerp breekt de typecheck. Hier: hij
    // geeft altijd iets terug, dus de knop staat er altijd.
    expect(bron("components/werkplek/WerkgebiedArtefactPaneel.tsx")).toMatch(/vraagOverVan\(doel: WerkgebiedArtefact, titel: string\): Onderwerp \{/);
  });

  it("geen eigen knoptekst naast Bespreek met Lex", () => {
    // *Vul aan met Lex* en *Scenario toevoegen* waren een `VraagLexKnop` met eigen tekst en het werkgebied als onderwerp;
    // de suggestie staat nu bij het scenario of het artefact.
    for (const p of ["ScenarioVoorstel.tsx", "ScenarioKoppeling.tsx"]) {
      expect(bron(join("components", "werkgebieden", p)), p).not.toMatch(/<VraagLexKnop/);
    }
  });
});
