import { describe, expect, it } from "vitest";

import { ADVIES } from "@/lib/jasStartactiviteiten";
import {
  aanleidingLabel, beginset, doelLabels, openRedenen, perHoofdactiviteit, setGewijzigd, eigenToelichting, stand, teBewaren, startConceptVan, typologieLabel, wijzigingVan, zonderReden,
} from "@/lib/startactiviteiten";

const ADV = ADVIES["it_volgens_wet"].activiteiten;

describe("startactiviteiten op de werkgebiedpagina", () => {
  it("zonder keuze is het advies een voorstel, zonder aanleiding is er geen advies", () => {
    expect(stand("it_volgens_wet", null)).toBe("voorstel");
    expect(stand(undefined, null)).toBe("geen_advies");
    expect(stand("verzonnen", undefined)).toBe("geen_advies");
  });

  it("het advies overnemen of afwijken", () => {
    expect(stand("it_volgens_wet", { gekozen: ADV, redenen: {} })).toBe("overgenomen");
    expect(stand("it_volgens_wet", { gekozen: [...ADV, "3c"], redenen: { "3c": "x" } })).toBe("aangepast");
  });

  it("het formulier begint bij de keuze, anders bij het advies", () => {
    expect(beginset("it_volgens_wet", null)).toEqual(ADV);
    expect(beginset("it_volgens_wet", { gekozen: ["1a"], redenen: {} })).toEqual(["1a"]);
    expect(beginset(undefined, null)).toEqual([]);
  });

  it("een afwijking zonder reden houdt het opslaan tegen", () => {
    const gekozen = [...ADV.filter((c) => c !== "6"), "3c"];
    expect(zonderReden(gekozen, { "6": "geen model" }, "it_volgens_wet")).toEqual(["3c"]);
    expect(zonderReden(gekozen, { "6": "a", "3c": "  " }, "it_volgens_wet")).toEqual(["3c"]);
    expect(zonderReden(gekozen, { "6": "a", "3c": "b" }, "it_volgens_wet")).toEqual([]);
    // Zonder aanleiding is er geen advies en dus geen afwijking.
    expect(zonderReden(["1a"], {}, undefined)).toEqual([]);
  });

  it("bewaren zet de methodevolgorde en houdt alleen de redenen bij een afwijking", () => {
    const uit = teBewaren(["3c", ...ADV].reverse(), { "3c": " lopen mee ", "1a": "oud" }, "it_volgens_wet");
    expect(uit.gekozen[0]).toBe("1a");
    expect(uit.redenen).toEqual({ "3c": "lopen mee" });
  });

  it("de activiteiten per hoofdactiviteit en de labels van de doelen", () => {
    const h = perHoofdactiviteit();
    expect(h.map((x) => x.hoofd)).toEqual(["1", "2", "3", "4", "5", "6"]);
    expect(h.flatMap((x) => x.activiteiten).length).toBe(18);
    expect(doelLabels(["webservices", "onbekend"])).toEqual(["Bruikbaar voor de bouw van webservices"]);
  });
});

describe("opslaan uit het formulier", () => {
  const begin = startConceptVan({ aanleiding_code: "it_volgens_wet", aanleiding: "Een wetswijziging", doel_codes: ["webservices"] });

  it("alleen wat veranderde gaat mee", () => {
    expect(wijzigingVan(begin, begin, null)).toEqual({});
    expect(wijzigingVan(begin, { ...begin, typologie: "it_herbouw" }, null)).toEqual({ typologie: "it_herbouw" });
    expect(wijzigingVan(begin, { ...begin, aanleiding: "" }, null)).toEqual({ aanleiding_code: "" });
    expect(typologieLabel("it_herbouw")).toBe("IT vernieuwen of herbouwen");
  });

  it("startactiviteit a: de teksten zonder randwitruimte, de doelen in de volgorde van de lijst", () => {
    expect(begin).toMatchObject({ aanleiding: "it_volgens_wet", aanleidingTekst: "Een wetswijziging", context: "",
      doelen: ["webservices"], doelTekst: "", typologie: "", set: null });
    expect(wijzigingVan(begin, { ...begin, aanleidingTekst: "Een wetswijziging " }, null)).toEqual({});
    expect(wijzigingVan(begin, { ...begin, context: "  Invordering. " }, null)).toEqual({ context: "Invordering." });
    expect(wijzigingVan(begin, { ...begin, doelen: ["traceerbaar", "webservices"] }, null))
      .toEqual({ doel_codes: ["webservices", "traceerbaar"] });
    expect(wijzigingVan(begin, { ...begin, doelen: [] }, null)).toEqual({ doel_codes: [] });
    expect(wijzigingVan(begin, { ...begin, doelTekst: "Herleidbaar vastleggen" }, null)).toEqual({ doel: "Herleidbaar vastleggen" });
  });

  it("de set gaat alleen mee als hij veranderde, in methodevolgorde", () => {
    const keuze = { gekozen: ADV, redenen: {} };
    const nu = { ...begin, set: { gekozen: [...ADV].reverse(), redenen: {} } };
    expect(setGewijzigd(nu.set, keuze)).toBe(false);
    expect(wijzigingVan({ ...begin, set: keuze }, nu, keuze)).toEqual({});
    expect(setGewijzigd(nu.set, null)).toBe(true);
    expect(wijzigingVan(begin, nu, null).activiteiten?.gekozen).toEqual(ADV);
  });

  it("een afwijking zonder reden houdt opslaan tegen, maar alleen bij een gewijzigde set", () => {
    const keuze = { gekozen: [...ADV, "3c"], redenen: {} };
    expect(openRedenen({ ...begin, set: keuze }, keuze)).toEqual([]);
    expect(openRedenen({ ...begin, set: { gekozen: [...ADV, "3c"], redenen: { "3c": "" } } }, null)).toEqual(["3c"]);
    expect(openRedenen(begin, null)).toEqual([]);
  });

  it("de eigen toelichting laat het label van de gekozen code weg", () => {
    const lab = aanleidingLabel("it_volgens_wet");
    expect(eigenToelichting(`${lab}.`, [lab])).toBe("");
    expect(eigenToelichting(`${lab}. Nieuwe uitbetaalstraat.`, [lab])).toBe("Nieuwe uitbetaalstraat.");
    expect(eigenToelichting(`${lab}. Nieuwe uitbetaalstraat.`, [])).toBe(`${lab}. Nieuwe uitbetaalstraat.`);
    expect(eigenToelichting("Een wetswijziging", [lab])).toBe("Een wetswijziging");
    const doelen = doelLabels(["webservices", "herleiden"]);
    expect(eigenToelichting(`${doelen.join("; ")}. Ook voor de site.`, doelen)).toBe("Ook voor de site.");
    // Alleen een heel woord: een label dat toevallig het begin van een langer woord is, blijft staan.
    expect(eigenToelichting("Bruikbaarheid telt", ["Bruikbaar"])).toBe("Bruikbaarheid telt");
    expect(startConceptVan({ aanleiding_code: "it_volgens_wet", aanleiding: `${lab}.` }).aanleidingTekst).toBe("");
  });
});

