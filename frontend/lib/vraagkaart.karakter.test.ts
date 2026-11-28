import { describe, expect, it } from "vitest";

import { antwoordTekst, groepeerVragen, parseVraagkaart, type IntakeActie, type Vraagkaart } from "./vraagkaart";

// Karakterisering van de vraagkaart-parser, de antwoordtekst en de groepering: vangnet bij het opsplitsen.

const VOL = {
  intake_id: "wg-1", stap: "bepalingen", vraag: "Welke bepalingen?", modus: "aanvullen", deelvraag_id: "dv-1",
  soort: "samenvatting", nr: 3, totaal: 9, toelichting: "uitleg",
  opties: [{ label: "A", waarde: "a", omschrijving: "eerste", bron: { iri: "x" } }, { label: "", waarde: "b" }, null,
    { label: "C", waarde: "c", bron: "geen object" }],
  meerkeuze: true, vrije_tekst: false, meer_tekst: true, regel: { enkel: "x".repeat(50), voorbeeld: "y".repeat(250) },
  overslaanbaar: true, vooringevuld: ["a", 3, "eigen"], terug: true, beantwoord: true, weergave: "paneel",
  deel: { index: 1, totaal: 4, deelvraag: "Wie?" },
  samenvatting: { naam: "N", aanleiding: "A", context: 1, doel: "D", analysevraag: "V", praktijkvoorbeeld: "P",
    deelvragen: ["d1", 2], afbakening: "B", regelingen: ["r"], gebeurtenis: "G", bronnen: ["b"], kandidaten: 5,
    opgenomen: 2, wijzigingen: [{ veld: "naam", label: "Naam", toen: "x", nu: "y" }, { veld: "", label: "L" }, null] },
};

describe("parseVraagkaart – karakterisering", () => {
  it.each([
    ["vol", VOL],
    ["minimaal", { intake_id: "i", stap: "naam", vraag: "Naam?" }],
    ["deel zonder totaal", { intake_id: "i", stap: "bepalingen", vraag: "?", deel: { index: 0 }, nr: 0, totaal: 2.5 }],
    ["deel buiten bepalingen", { intake_id: "i", stap: "naam", vraag: "?", deel: { index: 1 } }],
    ["deel negatief", { intake_id: "i", stap: "bepalingen", vraag: "?", deel: { index: -1 } }],
    ["paneel zonder samenvatting", { intake_id: "i", stap: "bs_bepalingen", vraag: "?", weergave: "paneel" }],
    ["samenvatting als vraag", { intake_id: "i", stap: "samenvatting", vraag: "?", samenvatting: { naam: "x" } }],
    ["regel zonder enkel", { intake_id: "i", stap: "naam", vraag: "?", regel: { voorbeeld: "v" }, deelvraag_id: "met spatie" }],
    ...["bronselectie", "begrip", "subagent", "raar"].map((m) => [`modus ${m}`, { intake_id: "i", stap: "naam", vraag: "?", modus: m }]),
    ["geen intake", { stap: "naam", vraag: "?" }],
    ["onbekende stap", { intake_id: "i", stap: "x", vraag: "?" }],
    ["geen vraag", { intake_id: "i", stap: "naam" }],
    ["geen object", "tekst"],
  ] as [string, unknown][])("%s", (_, ruw) => {
    expect(parseVraagkaart(ruw)).toMatchSnapshot();
  });
});

describe("antwoordTekst – karakterisering", () => {
  const kaart = (over: Record<string, unknown>) => parseVraagkaart({ ...VOL, ...over }) as Vraagkaart;
  const modi = ["samenstellen", "aanvullen", "bronselectie", "begrip", "subagent"];
  const acties: Omit<IntakeActie, "intake_id" | "stap">[] = [
    { actie: "aanmaken" }, { actie: "opslaan" }, { actie: "afbreken" }, { actie: "overslaan" },
    { actie: "klaar" }, { actie: "klaar", tekst: "  eigen  " },
    { actie: "wijzig", naar: "bepalingen", naar_deel: 2 }, { actie: "wijzig", naar: "naam" }, { actie: "wijzig", naar: "x" },
    { actie: "antwoord", keuzes: ["a", "zz"], teksten: ["t1"], tekst: " t2 " }, { actie: "antwoord" },
  ];
  it("per modus, stap en actie", () => {
    const uit: string[] = [];
    for (const modus of modi) for (const stap of ["bepalingen", "bs_gebeurtenis", "bs_afhankelijkheden"]) {
      for (const deel of [VOL.deel, undefined]) {
        const k = kaart({ modus, stap, deel, soort: deel ? "samenvatting" : "vraag" });
        for (const a of acties) uit.push(`${modus}/${stap}/${deel ? "deel" : "-"}/${JSON.stringify(a)} → ${antwoordTekst(k, { intake_id: "wg-1", stap: k.stap, ...a } as IntakeActie)}`);
      }
    }
    expect(uit).toMatchSnapshot();
  });
});

describe("groepeerVragen – karakterisering", () => {
  const kaart = (stap: string, extra: Record<string, unknown> = {}, intake = "wg-1") =>
    parseVraagkaart({ intake_id: intake, stap, vraag: `vraag ${stap}`, ...extra }) as Vraagkaart;
  const op = (stap: string, actie = "antwoord", intake = "wg-1", deel?: number) => ({ intake_id: intake, stap, actie, ...(deel !== undefined ? { deel } : {}) });
  it("een reeks met terugbladeren, herbeantwoorden, een tussenvraag, een tweede intake en een lopende beurt", () => {
    const items = [
      { id: "1", type: "antwoord", tekst: " uitleg ", vraagkaart: kaart("naam") },
      { id: "2", type: "user", tekst: "N", antwoordOp: op("naam") },
      { id: "3", type: "antwoord", vraagkaart: kaart("aanleiding") },
      { id: "4", type: "user", tekst: "terug", antwoordOp: op("aanleiding", "wijzig") },
      { id: "5", type: "antwoord", vraagkaart: kaart("naam") },
      { id: "6", type: "user", tekst: "N2", antwoordOp: op("naam") },
      { id: "7", type: "antwoord", vraagkaart: kaart("bepalingen", { deel: { index: 0, totaal: 2 } }) },
      { id: "8", type: "user", tekst: "-", antwoordOp: op("bepalingen", "overslaan", "wg-1", 0) },
      { id: "9", type: "user", tekst: "tussenvraag" },
      { id: "10", type: "antwoord", tekst: "antwoord" },
      { id: "11", type: "antwoord", vraagkaart: kaart("bs_bepalingen", { modus: "bronselectie" }, "bs-1") },
      { id: "12", type: "user", tekst: "a", antwoordOp: op("bs_bepalingen", "antwoord", "bs-1") },
      { id: "13", type: "user", tekst: "andere intake", antwoordOp: op("naam", "antwoord", "zz") },
      { id: "14", type: "antwoord", vraagkaart: kaart("bs_bepalingen", { modus: "bronselectie" }, "bs-1") },
      { id: "15", type: "user", tekst: "b", antwoordOp: op("bs_bepalingen", "antwoord", "bs-1") },
      { id: "16", type: "antwoord", tekst: "" },
    ];
    for (const bezig of [true, false]) {
      const { groepen, verborgen } = groepeerVragen(items as Parameters<typeof groepeerVragen>[0], bezig);
      expect({ groepen: [...groepen.entries()], verborgen: [...verborgen] }).toMatchSnapshot();
    }
  });
});
