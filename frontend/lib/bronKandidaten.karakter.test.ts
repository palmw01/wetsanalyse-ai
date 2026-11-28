import { describe, expect, it } from "vitest";

import { bewijsZin } from "./bronKandidaten";
import type { KandidaatBewijs } from "./types";

// Karakterisering van `bewijsZin`: per methode de zin, met en zonder detail en vindplaats.
describe("bewijsZin – elke methode", () => {
  const labels = new Map([["urn:k", "Artikel 9"]]);
  const vol = { onderwerp: "invordering", vraag: "Wie?", anker: "artikel 3", functie: "definitie", begrip: "aanslag",
    opschrift: "Uitstel", richting: "de kern noemt het", grond: "noemt de kern", tekst: "art. 4", gebeurtenis: "betaling",
    kop: "Hoofdstuk II", signaal: "sterk" };
  const methoden = ["overzicht", "deelvraag", "verwijzing_uit", "verwijzing_in", "definitie", "opschrift", "lid_verwijzing",
    "beleidsregel", "artikelleden", "opbouw", "gelijkenis", "genoemd", "grondslag", "onbekend"];
  it.each(methoden)("%s", (methode) => {
    const b = (detail: Record<string, unknown> | undefined, vanuit: string) =>
      bewijsZin({ methode, vanuit, detail } as unknown as KandidaatBewijs, labels);
    expect([b(vol, "urn:k"), b(undefined, ""), b({ richting: "x", grond: "x", functie: "raar" }, "urn:k")]).toMatchSnapshot();
  });
});
