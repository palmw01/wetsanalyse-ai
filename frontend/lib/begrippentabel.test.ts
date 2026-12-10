import { describe, expect, it } from "vitest";

import { BLOKKEN, blokVan, koppelbaar, landingTeller, perBlok, termenZonderBegrip } from "./begrippentabel";
import { JAS_KLASSEN } from "./jas";
import type { BegripSamenvatting, Dekking, DekkingElement, GroepenAntwoord } from "./types";

function el(id: string, tekst: string, klasse: string, extra: Partial<DekkingElement> = {}): DekkingElement {
  return { element_id: id, tekst, klasse, rol: "analyseren", stand: "te_verwerken", begrippen: [], buiten_behandeling: null,
    nieuw_sinds_run: false, ...extra };
}

function dekking(elementen: DekkingElement[], extra: Partial<Dekking> = {}): Dekking {
  const totalen = { te_verwerken: 0, voorstel: 0, gekoppeld: 0, bij_drager: 0, buiten_behandeling: 0 };
  for (const e of elementen) totalen[e.stand]++;
  return { werkgebied_id: "w", totalen, totaal: elementen.length, nieuw_sinds_run: 0, laatste_run: null, elementen, volledig: true, ...extra };
}

const begrip = (id: string, naam: string, status: string, extra: object = {}) =>
  ({ id, status, inhoud: { naam }, ...extra }) as unknown as BegripSamenvatting;

describe("de blokken", () => {
  it("dekken elke JAS-klasse precies één keer, in de volgorde van de methode", () => {
    const alle = BLOKKEN.flatMap((b) => b.klassen);
    expect([...alle].sort()).toEqual([...JAS_KLASSEN].sort());
    expect(new Set(alle).size).toBe(alle.length);
    expect(BLOKKEN.map((b) => b.id).slice(0, 4)).toEqual(["sokkel", "betrekkingen", "variabelen", "regels"]);
  });
  it("een onbekende klasse valt onder zonder klasse", () => {
    expect(blokVan("Verzonnen")).toBe("overig");
    expect(blokVan("Rechtssubject")).toBe("sokkel");
  });
});

describe("termenZonderBegrip", () => {
  const elementen = [
    el("a", "de ontvanger", "Rechtssubject", { stand: "gekoppeld" }),
    el("b", "Ontvanger", "Rechtssubject"),
    el("b2", "ontvanger", "Rechtssubject"),
    el("c", "de belastingaanslag", "Rechtsobject"),
    el("d", "zes weken", "Tijdsaanduiding", { kan_waarde: true }),
    el("f", "indien", "Voorwaarde", { stand: "bij_drager" }),
    el("g", "plus", "Operator"),
  ];
  const groepen = { groepen: [{ id: "G", besluit: "open", leden: [{ element_id: "c" }] }] } as unknown as GroepenAntwoord;
  const rijen = termenZonderBegrip(dekking(elementen), groepen);

  it("alleen wat nog te verwerken is en niet in een voorstel van Lex zit", () => {
    expect(rijen.flatMap((r) => r.elementen.map((e) => e.element_id)).sort()).toEqual(["b", "b2", "d", "g"]);
  });
  it("komt per term samen, zonder lidwoord en hoofdletters, met of een waarde mag", () => {
    expect(rijen.find((r) => r.blok === "sokkel")).toMatchObject({ naam: "Ontvanger", klasse: "Rechtssubject", kanWaarde: false });
    expect(rijen.find((r) => r.blok === "variabelen")?.kanWaarde).toBe(true);
  });
  it("per blok in de volgorde van de methode, de grootste term eerst", () => {
    const meer = termenZonderBegrip(dekking([...elementen, el("h", "de schuld", "Rechtsobject")]), null);
    const blokken = perBlok(meer);
    expect(blokken.map((b) => b.blok.id)).toEqual(["sokkel", "variabelen", "operatoren"]);
    expect(blokken[0].rijen.map((r) => r.naam)).toEqual(["Ontvanger", "de belastingaanslag", "de schuld"]);
  });
  it("zonder dekking is er niets", () => {
    expect(termenZonderBegrip(null, null)).toEqual([]);
  });
});

describe("de teller en de doelen", () => {
  it("de landing komt van de api, anders uit de totalen", () => {
    expect(landingTeller(dekking([el("a", "x", "Rechtssubject")], { geland: 0, begrippen: { totaal: 2, af: 1 } })))
      .toEqual({ geland: 0, totaal: 1, begrippenAf: 1, begrippen: 2 });
    expect(landingTeller(dekking([el("a", "x", "Voorwaarde", { stand: "bij_drager" })]))?.geland).toBe(1);
    expect(landingTeller(null)).toBeNull();
  });
  it("koppelen kan aan een begrip dat niet vervangen is en geen regel benoemt, op naam", () => {
    expect(koppelbaar([begrip("2", "termijn", "concept"), begrip("1", "aanslag", "geaccordeerd"), begrip("3", "oud", "vervangen"),
      begrip("4", "bepalen x", "concept", { regelbegrip: true })]).map((b) => b.id)).toEqual(["1", "2"]);
  });
});
