import { describe, expect, it } from "vitest";

import { parseAntwoord } from "./antwoord";
import { revisieZin } from "./begrippen";
import { parseLijst } from "./lijst";

// Karakterisering van drie parsers en zinnen die per soort uiteenlopen: elke soort, geldig en net niet.

const VP = { iri: "urn:bwb:BWBR0004770:artikel:9", label: "Art. 9" };

describe("parseAntwoord – elk blok", () => {
  const blokken: Record<string, unknown>[] = [
    { soort: "definities", items: [{ tekst: "t", vindplaats: VP }] }, { soort: "definities", items: [{ tekst: "t" }] },
    { soort: "wettekst", items: [] }, { soort: "citaten", items: "x" },
    { soort: "begrippen", items: [{ id: "b", naam: "N" }] }, { soort: "begrippen", items: [{ id: "b" }] },
    { soort: "regels", items: [{ id: "r", naam: "N", status: "s", dragers: [], gevallen: [] }] },
    { soort: "regels", items: [{ id: "r", naam: "N", status: "s", dragers: [] }] },
    { soort: "verwijzingen", items: [VP] }, { soort: "verwijzingen", items: [{ iri: 1 }] },
    { soort: "annotaties", items: [{ klasse: "k", tekst: "t" }] }, { soort: "annotaties", items: [{ klasse: "k" }] },
    { soort: "toelichting", tekst: "t" }, { soort: "leemte", tekst: 1 },
    { soort: "twijfel", punten: ["a"] }, { soort: "twijfel", punten: [1] },
    { soort: "extern", id: "i", label: "l", kop: "k", passages: [{ tekst: "p" }] },
    { soort: "extern", id: "i", label: "l", kop: "k", kern: 3, passages: [] },
    { soort: "extern", id: "i", label: "l", kop: "k", passages: [{}] },
    { soort: "stukken", kop: "k", items: [{ id: "i", label: "l" }], telling: { aantal: 2 } },
    { soort: "stukken", kop: "k", items: [{ id: "i", label: "l" }], telling: { aantal: "2" } },
    { soort: "stukken", kop: "k", items: [{ id: "i" }] },
    { soort: "contenttoets", content: "x", bevindingen: [] }, { soort: "contenttoets", content: 1, bevindingen: [] },
    { soort: "onbekend" }, { items: [] },
  ];
  it("per blok of het sjabloon geldig is", () => {
    expect(blokken.map((b) => !!parseAntwoord({ sjabloon: "s", blokken: [b] }))).toMatchSnapshot();
  });
});

describe("parseLijst – rijen", () => {
  it("waarden, label en doel in elke vorm", () => {
    const rijen = [
      { id: "a", titel: "A", sub: "s", waarden: { n: 1, t: "x", weg: null, o: {} } },
      { id: "b", titel: "B", label: { klasse: "Rechtsfeit", toon: "groen", tekst: "t" }, doel: { soort: "bron", id: "urn:x", jci: "jci" } },
      { id: "c", titel: "C", label: { klasse: "", tekst: "" }, doel: { soort: "werkgebied", id: "w", jci: "" } },
      { id: "d", titel: "D", label: { tekst: "alleen tekst", toon: "paars" }, doel: { soort: "anders", id: "x" } },
      { id: "e", titel: "E", label: { toon: "groen" }, doel: { soort: "bron", id: "" }, waarden: "geen" },
      { id: "f", titel: "F", label: "geen object", doel: [] },
      { id: 1, titel: "G" }, { id: "h" }, null,
    ];
    expect(parseLijst({ soort: "s", titel: "T", eenheid: ["rij", "rijen"], rijen })).toMatchSnapshot();
  });
});

describe("revisieZin – elke actie", () => {
  const gevallen: [string, Record<string, unknown> | undefined][] = [
    ["begrip-gewijzigd", { velden: ["naam", "definitie", "eigen"] }], ["begrip-gewijzigd", {}], ["begrip-gewijzigd", undefined],
    ["begrip-gekoppeld", { element_ids: ["a", "b"] }], ["begrip-gekoppeld", {}], ["begrip-aangemaakt", { element_ids: ["a"] }],
    ["voorstel-overgenomen", { veld: "definitie", aangepast: true }], ["voorstel-overgenomen", { veld: "eigen" }], ["voorstel-overgenomen", {}],
    ["koppeling-gewijzigd", { beoordeling: "akkoord", koppelingen: ["a"] }], ["koppeling-gewijzigd", { beoordeling: "afgewezen", koppelingen: ["a", "b"] }],
    ["koppeling-gewijzigd", { beoordeling: "raar" }], ["koppeling-gewijzigd", {}],
    ["koppeling-bevestigd", { koppelingen: ["a", "b"] }], ["koppeling-bevestigd", { koppelingen: ["a"] }],
    ["begrip-geaccordeerd", { reden: "klopt" }], ["begrip-geaccordeerd", { reden: "" }],
    ["koppeling-verwijderd", {}], ["iets-anders", {}],
  ];
  it.each(gevallen)("%s %j", (actie, detail) => {
    expect(revisieZin({ actie, detail } as Parameters<typeof revisieZin>[0])).toMatchSnapshot();
  });
});
