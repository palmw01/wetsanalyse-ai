import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import {
  LIJST_COMMANDOS, filterRijen, lijstAantal, lijstAlsMarkdown, metaRegel, parseLijst, sorteerbaar, sorteerRijen, waardeTekst,
  type Lijst,
} from "./lijst";

// De bron van de spiegel: `bronmodel/lijsten.py`.
const bron = readFileSync(new URL("../../packages/bronmodel/bronmodel/lijsten.py", import.meta.url), "utf8");

describe("de spiegel van bronmodel/lijsten.py", () => {
  it("kent dezelfde lijsten met dezelfde naam, titel, hulp en eenheid, in dezelfde volgorde", () => {
    const blok = bron.slice(bron.indexOf("LIJSTEN: tuple[LijstSoort, ...] = ("), bron.indexOf("\nNAMEN"));
    const soorten = [...blok.matchAll(/LijstSoort\(([\s\S]*?)\),\n/g)].map((m) => {
      // De velden op naam (zoals `graaf=`) staan niet in het menu; de positionele wel.
      const teksten = [...m[1].replace(/\w+="[^"]*"/g, "").matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((x) => x[1]);
      // naam, titel, hulp (eventueel in delen), enkelvoud, meervoud, bron
      const [naam, titel, ...rest] = teksten;
      return { naam, titel, hulp: rest.slice(0, -3).join(""), eenheid: rest.slice(-3, -1) };
    });
    expect(soorten).toEqual(LIJST_COMMANDOS.map((c) => ({ naam: c.naam, titel: c.titel, hulp: c.hulp, eenheid: [...c.eenheid] })));
  });
});

const REGELINGEN = {
  soort: "regelingen", titel: "Regelingen in de kennisgraaf", eenheid: ["regeling", "regelingen"], bron: "de kennisgraaf",
  peildatum: "2026-11-28", toelichting: "De geldende versie is de toestand die de importer heeft opgehaald.",
  kenmerken: [{ sleutel: "bwb_id", label: "BWB-id" }, { sleutel: "soort", label: "Soort" },
    { sleutel: "artikelen", label: "Artikelen" }, { sleutel: "geldig", label: "Geldende versie vanaf" }],
  rijen: [
    { id: "BWBR0004770", titel: "Invorderingswet 1990", sub: "IW 1990", waarden: { bwb_id: "BWBR0004770", soort: "wet", artikelen: 120, geldig: "2025-01-01" },
      doel: { soort: "bron", id: "urn:bwb:BWBR0004770" } },
    { id: "BWBR0005537", titel: "Algemene wet bestuursrecht", sub: "Awb", waarden: { bwb_id: "BWBR0005537", soort: "wet", artikelen: 1800 } },
    { id: "BWBV0004123", titel: "Leidraad Invordering 2008", sub: "", waarden: { bwb_id: "BWBV0004123", soort: "beleidsregel", artikelen: 0 } },
    { titel: "zonder id" },
  ],
};

describe("parseLijst", () => {
  it("leest de lijst en laat een rij die niet past weg", () => {
    const l = parseLijst(REGELINGEN)!;
    expect(l.rijen.map((r) => r.id)).toEqual(["BWBR0004770", "BWBR0005537", "BWBV0004123"]);
    expect(l.rijen[0].doel).toEqual({ soort: "bron", id: "urn:bwb:BWBR0004770" });
    expect(lijstAantal(l)).toBe("3 regelingen");
  });

  it("zonder soort, titel of eenheid is er geen lijst", () => {
    expect(parseLijst({ ...REGELINGEN, soort: 1 })).toBeUndefined();
    expect(parseLijst({ ...REGELINGEN, eenheid: ["regeling"] })).toBeUndefined();
    expect(parseLijst(null)).toBeUndefined();
  });

  it("de hele kennisgraaf als tweede weergave alleen als de lijst het zegt", () => {
    expect(parseLijst(REGELINGEN)!.graaf).toBeUndefined();
    expect(parseLijst({ ...REGELINGEN, graaf: "kennisgraaf" })!.graaf).toBe("kennisgraaf");
    expect(parseLijst({ ...REGELINGEN, graaf: "iets anders" })!.graaf).toBeUndefined();
  });

  it("een onbekende toon wordt neutraal, een label zonder tekst of klasse valt weg", () => {
    const l = parseLijst({ ...REGELINGEN, rijen: [
      { id: "a", titel: "A", label: { toon: "paars", tekst: "aan" } }, { id: "b", titel: "B", label: { toon: "groen" } }] })!;
    expect(l.rijen[0].label).toEqual({ toon: "neutraal", tekst: "aan" });
    expect(l.rijen[1].label).toBeUndefined();
  });
});

describe("tonen, zoeken en sorteren", () => {
  const l = parseLijst(REGELINGEN) as Lijst;

  it("de meta-regel noemt de kenmerken met hun label, een datum voluit en een getal met punten", () => {
    expect(metaRegel(l, l.rijen[1])).toBe("BWB-id: BWBR0005537 · Soort: wet · Artikelen: 1.800");
    expect(waardeTekst("2025-01-01")).toBe("1 januari 2025");
    expect(waardeTekst("2025-01-01 t/m 2026-01-01")).toBe("1 januari 2025 t/m 1 januari 2026");
  });

  it("zoekt op titel, afkorting en elke waarde", () => {
    expect(filterRijen(l, "awb").map((r) => r.id)).toEqual(["BWBR0005537"]);
    expect(filterRijen(l, "beleidsregel").map((r) => r.id)).toEqual(["BWBV0004123"]);
    expect(filterRijen(l, "  ")).toHaveLength(3);
  });

  it("sorteert getallen aflopend en tekst oplopend, stabiel; zonder sleutel de volgorde van de lijst", () => {
    expect(sorteerRijen(l.rijen, "artikelen").map((r) => r.id)).toEqual(["BWBR0005537", "BWBR0004770", "BWBV0004123"]);
    expect(sorteerRijen(l.rijen, "soort").map((r) => r.id)).toEqual(["BWBV0004123", "BWBR0004770", "BWBR0005537"]);
    // Een rij zonder waarde komt achteraan.
    expect(sorteerRijen(l.rijen, "geldig").map((r) => r.id)).toEqual(["BWBR0004770", "BWBR0005537", "BWBV0004123"]);
    expect(sorteerRijen(l.rijen, "")).toBe(l.rijen);
  });

  it("alleen een kenmerk dat verschilt is om op te sorteren", () => {
    expect(sorteerbaar(l).map((k) => k.sleutel)).toEqual(["bwb_id", "soort", "artikelen"]);
  });

  it("de kopie is een lijst met kopjes, geen tabel", () => {
    const md = lijstAlsMarkdown(l);
    expect(md).toContain("## Regelingen in de kennisgraaf");
    expect(md).toContain("- **Invorderingswet 1990** – IW 1990");
    expect(md).not.toContain("|");
  });
});
