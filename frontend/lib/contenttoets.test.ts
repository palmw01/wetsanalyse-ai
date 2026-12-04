import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { parseAntwoord } from "./antwoord";
import { CRITERIA, OORDEEL_LABEL, OORDEEL_TELLING, OORDELEN, TOETSOORDEEL_LABEL, TOETSOORDELEN, VOORSTELBESLUITEN,
  VOORSTELBESLUIT_LABEL, beoordeeld, contentDelen, isContenttoets, nieuweTekst, parseToetsbesluiten, tellingTekst,
  toetsMarkdown, toetsSleutel } from "./contenttoets";

// De bron van de spiegel: `bronmodel/contenttoets.py`.
const bron = readFileSync(new URL("../../packages/bronmodel/bronmodel/contenttoets.py", import.meta.url), "utf8");

function pyDict(naam: string): Record<string, string> {
  const blok = new RegExp(`^${naam}: dict\\[str, str\\] = \\{([\\s\\S]*?)^\\}`, "m").exec(bron)?.[1] ?? "";
  return Object.fromEntries([...blok.matchAll(/"([^"]+)": "([^"]+)"/g)].map((m) => [m[1], m[2]]));
}

const vp = { iri: "urn:bwb:BWBR0024096:x", label: "Artikel 25.3a.1", jci: "", regeling: "Leidraad Invordering 2008" };
const blok = {
  soort: "contenttoets", door: "lex", content: "U betaalt in maximaal 24 maanden.", peildatum: "2026-11-25",
  getoetst_tegen: ["Leidraad Invordering 2008"], voor_redacteur: ["[1] Zet 24 op 12."], niet_getoetst: [],
  bevindingen: [{ nr: 1, citaat: "maximaal 24 maanden", begin: 13, eind: 32, oordeel: "mogelijk_onjuist", criterium: "J1",
    bronnen: [{ tekst: "maximaal twaalf maanden", vindplaats: vp }], toelichting: "", twijfel: "", voorstel: "12 maanden." }],
  ontbreekt: [],
};

describe("de spiegel van bronmodel/contenttoets.py", () => {
  it("kent dezelfde oordelen, in dezelfde volgorde", () => {
    const py = /^OORDELEN: tuple\[str, \.\.\.\] = \(([^)]*)\)/m.exec(bron)?.[1] ?? "";
    expect([...py.matchAll(/"(\w+)"/g)].map((m) => m[1])).toEqual([...OORDELEN]);
    expect(pyDict("OORDEEL_LABEL")).toEqual(OORDEEL_LABEL);
    expect(pyDict("OORDEEL_TELLING")).toEqual(OORDEEL_TELLING);
  });

  it("kent dezelfde criteria", () => {
    expect(pyDict("CRITERIA")).toEqual(CRITERIA);
  });

  it("telt zoals telling_tekst", () => {
    expect(tellingTekst(blok as never)).toBe("1 bewering: 1 mogelijk onjuist.");
    const meer = { ...blok, bevindingen: [...blok.bevindingen, { ...blok.bevindingen[0], nr: 2, oordeel: "juist" }],
      ontbreekt: [{ tekst: "x", bronnen: [] }, { tekst: "y", bronnen: [] }] };
    expect(tellingTekst(meer as never)).toBe("2 beweringen: 1 mogelijk onjuist, 1 juist. 2 punten ontbreken.");
  });
});

describe("het blok contenttoets", () => {
  it("is een geldig blok van een antwoord", () => {
    const a = parseAntwoord({ sjabloon: "contenttoets", versie: 1, doelen: [vp], blokken: [blok] });
    expect(a?.blokken[0]).toEqual(blok);
  });

  it("weigert een bevinding met een gat", () => {
    const met = (x: object) => isContenttoets({ ...blok, bevindingen: [{ ...blok.bevindingen[0], ...x }] });
    expect(met({})).toBe(true);
    expect(met({ oordeel: "fout" })).toBe(false);
    expect(met({ eind: 99 })).toBe(false);                      // buiten de content
    expect(met({ begin: 20, eind: 10 })).toBe(false);
    expect(met({ bronnen: [{ tekst: "x" }] })).toBe(false);     // een bron zonder vindplaats
    expect(isContenttoets({ ...blok, content: undefined })).toBe(false);
  });
});

describe("de content in het zijpaneel", () => {
  const b = (content: string, ...m: [number, number, number][]) => ({ content,
    bevindingen: m.map(([nr, begin, eind]) => ({ nr, begin, eind, oordeel: "juist" as const })) }) as never;

  it("markeert elke bevinding op haar codepoints", () => {
    expect(contentDelen(b("ab 😀 cd ef", [1, 3, 4], [2, 8, 10]))).toEqual([
      { tekst: "ab " }, { tekst: "😀", nr: 1, oordeel: "juist" }, { tekst: " cd " }, { tekst: "ef", nr: 2, oordeel: "juist" }]);
  });

  it("geeft bij overlap de eerste de tekst, en laat een lege bevinding uit de content", () => {
    expect(contentDelen(b("abcdef", [2, 2, 5], [1, 0, 3], [3, 4, 4])).map((d) => [d.tekst, d.nr])).toEqual([
      ["abc", 1], ["de", 2], ["f", undefined]]);
  });

  it("houdt de tekst heel", () => {
    expect(contentDelen(blok as never).map((d) => d.tekst).join("")).toBe(blok.content);
  });

  it("geeft dezelfde toets dezelfde sleutel", () => {
    expect(toetsSleutel(blok)).toBe(toetsSleutel({ ...blok }));
    expect(toetsSleutel(blok)).not.toBe(toetsSleutel({ ...blok, peildatum: "2026-01-01" }));
  });
});

describe("het oordeel van de mens (C7)", () => {
  it("kent dezelfde waarden als bronmodel", () => {
    const tup = (n: string) => [...(new RegExp(`^${n}: tuple\\[str, \\.\\.\\.\\] = \\(([^)]*)\\)`, "m").exec(bron)?.[1] ?? "")
      .matchAll(/"(\w+)"/g)].map((m) => m[1]);
    expect(tup("TOETSOORDELEN")).toEqual([...TOETSOORDELEN]);
    expect(tup("VOORSTELBESLUITEN")).toEqual([...VOORSTELBESLUITEN]);
    expect(pyDict("TOETSOORDEEL_LABEL")).toEqual(TOETSOORDEEL_LABEL);
    expect(pyDict("VOORSTELBESLUIT_LABEL")).toEqual(VOORSTELBESLUIT_LABEL);
  });

  const besluit = (rest = {}) => ({ nr: 1, oordeel: "eens", voorstel: null, tekst: "", reden: "", door: "a", op: "2026-11-26", ...rest }) as never;

  it("telt behouden op beleid als beoordeeld, en de markdown noemt de voorgestelde bron", () => {
    const b = besluit({ oordeel: "behouden", voorstel_id: "v1" });
    expect(beoordeeld(blok as never, [b])).toBe(1);
    const md = toetsMarkdown(blok as never, [b], new Map([[1, { titel: "Leidraad Invordering 2008", stand: "ingediend" }]]));
    expect(md).toContain("Besluit: behouden op beleid (bron voorgesteld)");
    expect(md).toContain("Voorgestelde bron: Leidraad Invordering 2008 (ingediend)");
  });

  it("telt een bevinding met voorstel pas als beoordeeld met een besluit over het voorstel", () => {
    expect(beoordeeld(blok as never, [besluit()])).toBe(0);
    expect(beoordeeld(blok as never, [besluit({ voorstel: "overgenomen" })])).toBe(1);
  });

  it("neemt de nieuwe tekst uit het voorstel of de aanpassing", () => {
    const b = blok.bevindingen[0] as never;
    expect(nieuweTekst(b, besluit({ voorstel: "overgenomen" }))).toBe("12 maanden.");
    expect(nieuweTekst(b, besluit({ voorstel: "aangepast", tekst: "hoogstens 12 maanden" }))).toBe("hoogstens 12 maanden");
    expect(nieuweTekst(b, besluit({ voorstel: "afgewezen" }))).toBe("");
  });

  it("maakt Markdown met lijsten en de besluiten, zonder tabel", () => {
    const zonder = toetsMarkdown(blok as never);
    expect(zonder).toMatch(/Besluit: nog niet beoordeeld/);
    const md = toetsMarkdown(blok as never, [besluit({ voorstel: "aangepast", tekst: "hoogstens 12 maanden", reden: "Korter." })]);
    expect(md).toMatch(/### \[1\] Mogelijk onjuist – J1 Waarde/);
    expect(md).toMatch(/Besluit: eens met Lex, voorstel aangepast \(a\)\n- Nieuwe tekst: hoogstens 12 maanden\n- Reden: Korter\./);
    expect(md).toMatch(/Beoordeeld: 1 van 1\./);
    expect(md).not.toMatch(/\|/);
  });

  it("de hele Markdown, met en zonder besluiten, ontbrekende punten en wat niet getoetst is (karakterisering)", () => {
    const vol = { ...blok, voor_redacteur: ["Let op"], niet_getoetst: ["Een kop"], getoetst_tegen: [],
      ontbreekt: [{ tekst: "Mist iets", bronnen: blok.bevindingen[0].bronnen }],
      bevindingen: [...blok.bevindingen, { ...blok.bevindingen[0], nr: 2, oordeel: "niet_in_de_bron", criterium: "", toelichting: "",
        twijfel: "Twijfel", voorstel: "Vraag?" }, { ...blok.bevindingen[0], nr: 3, voorstel: "" }] };
    expect([toetsMarkdown(vol as never), toetsMarkdown(vol as never, [
      besluit({ voorstel: "overgenomen" }), besluit({ nr: 2, oordeel: null, voorstel: null, reden: "Geen." }),
      besluit({ nr: 3, oordeel: "oneens", voorstel: "afgewezen" })])]).toMatchSnapshot();
  });

  it("leest alleen besluiten die kloppen", () => {
    expect(parseToetsbesluiten([besluit(), { nr: 2, oordeel: "misschien" }, null])).toHaveLength(1);
  });
});

describe("de kennisbank als tweede bron (T4)", async () => {
  const c = await import("./contenttoets");
  it("kent dezelfde gronden en woorden als bronmodel", () => {
    const m = /^GRONDEN: tuple\[str, \.\.\.\] = \(([^)]*)\)/m.exec(bron)?.[1] ?? "";
    expect([...m.matchAll(/"(\w+)"/g)].map((x) => x[1])).toEqual([...c.GRONDEN]);
    expect(bron).toContain(`VOLGENS_BELEID = "${c.VOLGENS_BELEID}"`);
  });

  it("noemt een oordeel op beleid zo, en alleen bij een oordeel met een bron", () => {
    expect(c.oordeelTekst("juist", "beleid")).toBe("Juist volgens beleid");
    expect(c.oordeelTekst("mogelijk_onjuist", "beleid")).toBe("Mogelijk onjuist volgens beleid");
    expect(c.oordeelTekst("niet_in_de_bron", "beleid")).toBe("Niet in de bron");
    expect(c.oordeelTekst("juist")).toBe("Juist");
  });

  it("een onbekende grond maakt het blok ongeldig; de markdown noemt het beleid", () => {
    const met = (grond: unknown) => ({ ...blok, bevindingen: [{ ...blok.bevindingen[0], grond }] });
    expect(c.isContenttoets(met("beleid") as never)).toBe(true);
    expect(c.isContenttoets(met("gevoel") as never)).toBe(false);
    expect(c.toetsMarkdown(met("beleid") as never)).toMatch(/### \[1\] \w[\w ]* volgens beleid/);
  });
});
