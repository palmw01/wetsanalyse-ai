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

describe("het kennisvoorstel", async () => {
  const k = await import("./kennisvoorstel");
  const bron = readFileSync(join(__dirname, "../../packages/bronmodel/bronmodel/contenttoets.py"), "utf8");
  const tup = (n: string) => [...(new RegExp(`^${n}: tuple\\[str, \\.\\.\\.\\] = \\(([^)]*)\\)`, "m").exec(bron)?.[1] ?? "")
    .matchAll(/"(\w+)"/g)].map((m) => m[1]);

  it("kent dezelfde waarden als bronmodel", () => {
    expect(tup("BRONSOORTEN")).toEqual([...k.BRONSOORTEN]);
    expect(tup("VOORSTELSTATUSSEN")).toEqual([...k.VOORSTELSTATUSSEN]);
    expect(tup("OPEN_STATUSSEN")).toEqual([...k.OPEN_STATUSSEN]);
    for (const [s, label] of Object.entries(k.VOORSTELSTATUS_LABEL)) expect(bron).toContain(`"${s}": "${label}"`);
  });

  it("leest tolerant", () => {
    const goed = { id: "v", titel: "T", status: "ingediend", bronsoort: "regeling" };
    const [v] = k.parseKennisvoorstellen([goed, { ...goed, status: "raar" }, null, { titel: "x" }]);
    expect(v).toMatchObject({ id: "v", gegevens: {}, besluit: null, indieners: [], aantal_toetsen: 0, herkomst: [] });
    expect(k.parseKennisvoorstellen("x")).toEqual([]);
    expect(k.isOpen(v)).toBe(true);
  });

  it("toetst de regeling vooraf", () => {
    const leeg = { bwb_id: "", url: "", citeertitel: "" };
    expect(k.regelingFout(leeg)).toMatch(/Noem de regeling/);
    expect(k.regelingFout({ ...leeg, bwb_id: "BWB1" })).toMatch(/BWBR0024096/);
    expect(k.regelingFout({ ...leeg, url: "wetten.nl" })).toMatch(/https/);
    expect(k.regelingFout({ ...leeg, citeertitel: "Leidraad" })).toBeNull();
  });

  it("zegt per stand wat er gebeurde", () => {
    const v = (status: string, besluit: object | null = null, bronsoort = "regeling") =>
      ({ titel: "Leidraad", status, besluit, bronsoort }) as never;
    expect(k.statusZin(v("ingediend"))).toMatch(/voorgesteld voor de graaf/);
    expect(k.statusZin(v("ingediend", null, "document"))).toMatch(/voor de kennisbank/);
    expect(k.statusZin(v("opgenomen", { waar: "graaf", op: "2026-12-05T09:00:00Z" }))).toMatch(/opgenomen in de graaf op 5 dec 2026/);
    expect(k.statusZin(v("opgenomen", { waar: "kennisbank" }))).toMatch(/kennisbank/);
    expect(k.statusZin(v("afgewezen", { reden: "geen beleid" }))).toMatch(/“geen beleid”/);
    expect(k.statusZin(v("afgewezen"))).toBe("Je voorstel is afgewezen.");
    expect(k.statusZin(v("teruggetrokken"))).toMatch(/teruggetrokken/);
    expect(k.statusZin(v("aanvulling_gevraagd", { reden: "datum" }))).toMatch(/aanvulling: “datum”/);
  });
});

describe("een document als bron (T2)", async () => {
  const k = await import("./kennisvoorstel");
  it("toetst de gegevens vooraf", () => {
    const goed = { pagina: "4", versie: "3", datum: "2026-03-12", geldigTot: "", vaststeller: "MT" };
    expect(k.documentFout(goed)).toBeNull();
    expect(k.documentFout({ ...goed, pagina: "0" })).toMatch(/pagina/);
    expect(k.documentFout({ ...goed, pagina: "x" })).toMatch(/pagina/);
    expect(k.documentFout({ ...goed, vaststeller: " " })).toMatch(/vaststelde/);
    expect(k.documentFout({ ...goed, versie: "" })).toMatch(/versie/);
    expect(k.documentFout({ ...goed, datum: "" })).toMatch(/datum/);
    expect(k.documentFout({ ...goed, geldigTot: "2020-01-01" })).toMatch(/Geldig tot/);
  });
  it("noemt de gegevens voor de kennisbank in één regel", () => {
    expect(k.kennisRegel(undefined)).toBe("");
    expect(k.kennisRegel({ soort: "beleid", versie: "3", datum: "2026-03-12", geldig_tot: "2027-01-01", vaststeller: "MT" }))
      .toBe("Beleid · versie 3 · 12 mrt 2026 · geldig tot 1 jan 2027 · vastgesteld door MT");
  });
});
