import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

import { type Geldigheid, type Rang, BLOK_SOORTEN, externGroepen, NIET_GETOETST, alleenNietGetoetst, bepalingenVan, controleSpreekt, groepeerWettekst, parseAntwoord, gezamenlijkTekst, tellingTekst } from "./antwoord";

const v = { iri: "urn:bwb:BWBR1:artikel:2", label: "Artikel 2", jci: "", regeling: "Wet" };

describe("parseAntwoord", () => {
  it("laat een geldig sjabloon door", () => {
    const a = parseAntwoord({ sjabloon: "begrip", versie: 1, doelen: [v], blokken: [
      { soort: "definities", door: "bron", items: [{ term: "x", tekst: "x: y", vindplaats: v, bereik: "" }] },
      { soort: "toelichting", door: "lex", kop: "Toelichting van Lex", tekst: "Uitleg." },
    ] });
    expect(a?.blokken).toHaveLength(2);
  });

  it("laat een duiding door: kort antwoord met eigen kop, citaten en twijfel", () => {
    const a = parseAntwoord({ sjabloon: "duiding", versie: 1, doelen: [v], blokken: [
      { soort: "toelichting", door: "lex", kop: "Kort antwoord", tekst: "Uitleg." },
      { soort: "citaten", door: "bron", items: [{ tekst: "x", vindplaats: v, waarom: "Omdat." }] },
      { soort: "twijfel", door: "lex", punten: ["Open punt."] },
    ] });
    expect(a?.blokken.map((b) => b.soort)).toEqual(["toelichting", "citaten", "twijfel"]);
  });

  it("weigert een blok met een gat, een onbekende soort en een leeg sjabloon", () => {
    expect(parseAntwoord({ sjabloon: "begrip", blokken: [{ soort: "definities", items: [{ tekst: "x" }] }] })).toBeUndefined();
    expect(parseAntwoord({ sjabloon: "begrip", blokken: [{ soort: "tabel" }] })).toBeUndefined();
    expect(parseAntwoord({ sjabloon: "begrip", blokken: [] })).toBeUndefined();
    expect(parseAntwoord(undefined)).toBeUndefined();
  });

  it("kent dezelfde blokken als het contract in bronmodel", () => {
    const bron = readFileSync(new URL("../../packages/bronmodel/bronmodel/antwoord.py", import.meta.url), "utf8");
    const soorten = [...bron.matchAll(/soort: Literal\["(\w+)"\]/g)].map((m) => m[1]);
    expect([...soorten].sort()).toEqual([...BLOK_SOORTEN].sort());
  });

  it("draagt rang en geldigheid zoals het bronmodel (ADR-020)", () => {
    const antwoord = readFileSync(new URL("../../packages/bronmodel/bronmodel/antwoord.py", import.meta.url), "utf8");
    const rang = readFileSync(new URL("../../packages/bronmodel/bronmodel/rang.py", import.meta.url), "utf8");
    const klasse = (naam: string) => antwoord.split(`\nclass ${naam}(BaseModel):`)[1]?.split("\nclass ")[0] ?? "";
    for (const naam of ["Bepaling", "Extern"]) {
      expect(klasse(naam)).toMatch(/\n {4}rang: int \| None = None\n/);
      expect(klasse(naam)).toMatch(/\n {4}geldigheid: Geldigheid \| None = None\n/);
    }
    expect(klasse("ToetsBron")).toMatch(/\n {4}rang: int \| None = None\n/);
    // De velden van `Geldigheid` en de toestanden van `aard`, tegen de interface hier.
    const geldigheid = rang.split("\nclass Geldigheid(BaseModel):")[1].split("\n    def ")[0];
    const velden = [...geldigheid.matchAll(/\n {4}(\w+): /g)].map((m) => m[1]);
    const voorbeeld: Required<Geldigheid> = { aard: "geldt", van: "", tot: "", stand: "", herkomst: "" };
    expect(velden.sort()).toEqual(Object.keys(voorbeeld).sort());
    const aarden = /Aard = Literal\[([^\]]+)\]/.exec(rang)?.[1].match(/"(\w+)"/g)?.map((x) => x.slice(1, -1));
    const ts: Geldigheid["aard"][] = ["geldt", "niet_van_toepassing", "onbekend"];
    expect(aarden).toEqual(ts);
    // De rangen 1–5, zoals `Rang` hier.
    const rangen = [...rang.split("\nclass Rang(IntEnum):")[1].split("\n\n")[0].matchAll(/= (\d)/g)].map((m) => Number(m[1]));
    const tsRangen: Rang[] = [1, 2, 3, 4, 5];
    expect(rangen).toEqual(tsRangen);
  });

  it("laat een bericht met en zonder rang door", () => {
    const g: Geldigheid = { aard: "geldt", van: "2026-01-01", tot: "", stand: "", herkomst: "geldigVanaf" };
    const blok = { soort: "wettekst", door: "bron", items: [{ tekst: "x", vindplaats: v, rang: 2, geldigheid: g }, { tekst: "y", vindplaats: v }] };
    expect(parseAntwoord({ sjabloon: "bepaling", blokken: [blok] })?.blokken[0]).toEqual(blok);
  });

  it("zet opeenvolgende leden van één artikel onder één kop, en laat een los lid staan", () => {
    const vp = (lid: string, art = "9") => ({ vindplaats: { iri: `urn:bwb:BWBR0004770:artikel:${art}:lid:${lid}`, label: `Artikel ${art}, lid ${lid}`,
      jci: `jci1.3:c:BWBR0004770&artikel=${art}&lid=${lid}&z=2026-10-01&g=2026-10-01`, regeling: "Invorderingswet 1990" } });
    const g = groepeerWettekst([vp("1"), vp("2"), vp("10"), vp("1", "10")]);
    expect(g).toHaveLength(2);
    expect(g[0].artikel).toEqual({ iri: "urn:bwb:BWBR0004770:artikel:9", label: "Artikel 9", regeling: "Invorderingswet 1990",
      jci: "jci1.3:c:BWBR0004770&artikel=9&z=2026-10-01&g=2026-10-01" });
    expect(g[0].items.map((i) => i.lid)).toEqual(["1", "2", "10"]);
    expect(g[1].artikel).toBeUndefined();
    expect(groepeerWettekst([{ vindplaats: { iri: "urn:bwb:BWBR0004770:artikel:9", label: "Artikel 9", jci: "", regeling: "" } }])[0].artikel).toBeUndefined();
  });

  it("opent bij annotaties de bronnodes van de markeringen, anders de doelen", () => {
    const blok = { soort: "annotaties" as const, door: "bron" as const, totaal: 3, volledig: true, items: [
      { id: "e1", klasse: "Rechtsfeit", tekst: "x", vindplaats: "Invorderingswet 1990 art. 9 lid 1", bron_iri: "urn:bwb:BWBR0004770:artikel:9:lid:1" },
      { id: "e2", klasse: "Rechtsobject", tekst: "y", vindplaats: "Invorderingswet 1990 art. 9 lid 1", bron_iri: "urn:bwb:BWBR0004770:artikel:9:lid:1" },
      { id: "e3", klasse: "Rechtsobject", tekst: "z", vindplaats: "2×: …" }] };
    const a = { sjabloon: "annotaties", versie: 1, blokken: [blok], doelen: [] };
    expect(bepalingenVan(a).map((v) => v.iri)).toEqual(["urn:bwb:BWBR0004770:artikel:9:lid:1"]);
    expect(alleenNietGetoetst(a)).toBe(true);
    expect(alleenNietGetoetst({ ...a, blokken: [blok, { soort: "toelichting", door: "lex", kop: "Toelichting van Lex", tekst: "t" }] })).toBe(false);
  });

  it("leest een blok extern (ADR-013) en weigert er een zonder passages", () => {
    const blok = { soort: "extern", door: "bron", brontype: "kamerstuk", id: "kst-33755-3", label: "Kamerstukken 33755, nr. 3",
      link: "https://zoek.officielebekendmakingen.nl/kst-33755-3", kop: "Uit de parlementaire geschiedenis",
      passages: [{ nr: 4, tekst: "Het doel is eenvoud.", kop: "1. Inleiding" }] };
    expect(parseAntwoord({ sjabloon: "extern", blokken: [blok] })?.blokken[0]).toEqual(blok);
    expect(parseAntwoord({ sjabloon: "extern", blokken: [{ ...blok, passages: undefined }] })).toBeUndefined();
    // De versie die Lex las (review ADR-013, punt 3) reist mee; een ouder bericht zonder versie blijft geldig.
    const metVersie = { ...blok, bron_hash: "abc", gewijzigd: "2026-01-02" };
    expect(parseAntwoord({ sjabloon: "extern", blokken: [metVersie] })?.blokken[0]).toEqual(metVersie);
    // De kern per stuk (plan centrale agent na A6, PR A) reist mee; een kern die geen tekst is, maakt het blok ongeldig.
    const metKern = { ...blok, kern: "Het stuk legt uit waarom het eenvoudiger moet." };
    expect(parseAntwoord({ sjabloon: "extern", blokken: [metKern] })?.blokken[0]).toEqual(metKern);
    expect(parseAntwoord({ sjabloon: "extern", blokken: [{ ...blok, kern: 3 }] })).toBeUndefined();
  });

  it("leest een lijst gevonden stukken en weigert er een zonder id of label", () => {
    const blok = { soort: "stukken", door: "bron", brontype: "kamerstuk", kop: "Gevonden Kamerstukken",
      zoekvraag: "Gezocht op dossier 32140, nieuwste eerst.", totaal: 405,
      items: [{ id: "kst-1278484", label: "Kamerstukken 32140, nr. 342", soort: "Brief regering", datum: "2026-10-16", leesbaar: false }] };
    expect(parseAntwoord({ sjabloon: "extern", blokken: [blok] })?.blokken[0]).toEqual(blok);
    expect(parseAntwoord({ sjabloon: "extern", blokken: [{ ...blok, items: [{ id: "kst-1" }] }] })).toBeUndefined();
    expect(alleenNietGetoetst({ sjabloon: "extern", versie: 1, blokken: [blok as never], doelen: [] })).toBe(true);
  });

  it("deelt de passages van een bron naast de wet in: alinea, voetnoot en tabel met haar rijen", () => {
    const p = (nr: number, soort: string, extra: object = {}) => ({ nr, tekst: `t${nr}`, kop: "", soort, ...extra }) as never;
    const g = externGroepen([p(1, "alinea"), p(2, "voetnoot"), p(3, "tabel", { cellen: ["", "2014"] }),
      p(4, "tabelrij", { cellen: ["Totaal", "12"] }), p(5, "tabelrij", { cellen: ["Vpb", "8"] }), p(6, "alinea"),
      p(7, "tabelrij", { cellen: ["x"] })]);
    expect(g.map((x) => x.soort)).toEqual(["tekst", "voetnoot", "tabel", "tekst", "tabel"]);
    const tabel = g[2] as Extract<typeof g[number], { soort: "tabel" }>;
    expect(tabel.kop?.nr).toBe(3);
    expect(tabel.rijen.map((r) => r.nr)).toEqual([4, 5]);
    expect((g[4] as typeof tabel).kop).toBeUndefined();
    // Een ouder bericht zonder soort is gewoon tekst.
    expect(externGroepen([{ nr: 1, tekst: "x", kop: "" }]).map((x) => x.soort)).toEqual(["tekst"]);
  });

  it("kent dezelfde niet-getoetste blokken als het contract", () => {
    const bron = readFileSync(join(__dirname, "../../packages/bronmodel/bronmodel/antwoord.py"), "utf8");
    const set = /NIET_GETOETST = frozenset\(\{([^}]*)\}\)/.exec(bron)![1];
    expect([...set.matchAll(/"(\w+)"/g)].map((m) => m[1]).sort()).toEqual([...NIET_GETOETST].sort());
  });
});

describe("tellingTekst", () => {
  it("zegt het aantal van de bron, zoals bronmodel.antwoord.telling_tekst", () => {
    expect(tellingTekst({ aantal: 72, bron: "Kamerstukken" })).toBe("Kamerstukken telt 72 stukken bij deze zoekvraag.");
    expect(tellingTekst({ aantal: 1312, dekking: "ten minste", bron: "Rechtspraak" }))
      .toBe("Rechtspraak telt ten minste 1.312 stukken bij deze zoekvraag.");
    expect(tellingTekst({ aantal: 1 })).toBe("De bron telt 1 stuk bij deze zoekvraag.");
  });

  it("neemt een stukkenblok met een telling aan, en weigert een telling zonder aantal", () => {
    const blok = { soort: "stukken", door: "bron", brontype: "kamerstuk", kop: "Kamerstukken", items: [{ id: "kst-1", label: "x" }] };
    expect(parseAntwoord({ sjabloon: "extern", versie: 1, doelen: [], blokken: [{ ...blok, telling: { aantal: 3 } }] })).toBeDefined();
    expect(parseAntwoord({ sjabloon: "extern", versie: 1, doelen: [], blokken: [{ ...blok, telling: { per: [] } }] })).toBeUndefined();
  });
});

describe("gezamenlijkTekst", () => {
  it("noemt de gezamenlijke behandeling, zoals bronmodel.antwoord.gezamenlijk_tekst", () => {
    expect(gezamenlijkTekst(["33752", "33753", "33754", "33755"])).toBe("gezamenlijk behandeld: 33752–33755");
    expect(gezamenlijkTekst(["33752", "33753"])).toBe("gezamenlijk behandeld: 33752 en 33753");
    expect(gezamenlijkTekst(["33755"])).toBe("");
    expect(gezamenlijkTekst(undefined)).toBe("");
  });
});

describe("controleSpreekt", () => {
  const onbepaald = { niveau: "onbepaald" as const, grounded: true, cited: 0, unsupported: [], niet_letterlijk: [] };
  const vrij = { sjabloon: "begrip", versie: 1, doelen: [], blokken: [
    { soort: "toelichting" as const, door: "lex" as const, kop: "Toelichting van Lex", tekst: "Uitleg." }] };

  it("zwijgt bij een antwoord uit code, ook zonder sjabloon (een lijstcommando; acceptatie 3 dec 2026)", () => {
    expect(controleSpreekt({ ...onbepaald, door: "code" }, undefined)).toBe(false);
  });

  it("spreekt bij onbepaald van het model: onbepaald is geen goedkeuring", () => {
    expect(controleSpreekt(onbepaald, undefined)).toBe(true);
    expect(controleSpreekt(onbepaald, vrij as never)).toBe(true);
  });

  it("valt bij een ouder bericht zonder `door` terug op de blokken", () => {
    const leemte = { sjabloon: "extern", versie: 1, doelen: [], blokken: [{ soort: "leemte", door: "bron", tekst: "Niets." }] };
    expect(controleSpreekt(onbepaald, leemte as never)).toBe(false);
  });

  it("ongegrond en afgekapt spreken altijd, ook uit code", () => {
    expect(controleSpreekt({ ...onbepaald, niveau: "ongegrond", grounded: false, door: "code" }, undefined)).toBe(true);
    expect(controleSpreekt({ ...onbepaald, afgekapt: true, door: "code" }, undefined)).toBe(true);
  });

  it("zonder oordeel en bij gegrond is er niets te zeggen", () => {
    expect(controleSpreekt(undefined, undefined)).toBe(false);
    expect(controleSpreekt({ ...onbepaald, niveau: "gegrond" }, undefined)).toBe(false);
  });
});
