import { describe, expect, it } from "vitest";

import {
  BLOKKEN, blokVan, filterRijen, groeneVoorstellen, klassenIn, landingTeller, perBlok, tabelRijen, uitwerking,
} from "./begrippentabel";
import { JAS_KLASSEN } from "./jas";
import type { BegripSamenvatting, Betekenisgroep, Dekking, DekkingElement, GroepenAntwoord } from "./types";

function el(id: string, tekst: string, klasse: string, extra: Partial<DekkingElement> = {}): DekkingElement {
  return { element_id: id, tekst, klasse, rol: "analyseren", stand: "te_verwerken", begrippen: [], buiten_behandeling: null,
    nieuw_sinds_run: false, ...extra };
}

function dekking(elementen: DekkingElement[], extra: Partial<Dekking> = {}): Dekking {
  const totalen = { te_verwerken: 0, voorstel: 0, gekoppeld: 0, bij_drager: 0, buiten_behandeling: 0 };
  for (const e of elementen) totalen[e.stand]++;
  return { werkgebied_id: "w", totalen, totaal: elementen.length, nieuw_sinds_run: 0, laatste_run: null, elementen, volledig: true, ...extra };
}

function begrip(id: string, naam: string, status: "concept" | "geaccordeerd" | "vervangen", extra: Partial<BegripSamenvatting> = {}): BegripSamenvatting {
  return { id, iri: "", werkgebied_id: "w", kader_iri: "", status, revisie: 1,
    inhoud: { naam, alternatieve_termen: [], definitie: "", definitie_herkomst: null, uitleg: "", context: "", voorbeelden: [] },
    aangemaakt_door: "", aangemaakt: "", gewijzigd: "", geaccordeerd_door: null, geaccordeerd_op: null, geaccordeerd_revisie: null,
    accorderen: { mag: false, redenen: status === "geaccordeerd" ? [] : ["Geen definitie."] }, aandachtspunten: [],
    aantal_koppelingen: 1, element_ids: [], ...extra } as unknown as BegripSamenvatting;
}

function groep(id: string, naam: string, leden: string[], aandacht: "groen" | "geel" = "groen"): Betekenisgroep {
  return { id, aandacht, voorstel: { naam }, uitleg: [], conflicten: [], besluit: "open", reden: "", begrip_id: null, besloten_door: null,
    leden: leden.map((l, i) => ({ element_id: l, tekst: naam, vindplaats: `art ${i % 2}` })), lijkt_op: [] } as unknown as Betekenisgroep;
}

describe("de blokken", () => {
  it("dekken elke JAS-klasse precies één keer, in de volgorde van de methode", () => {
    const alle = BLOKKEN.flatMap((b) => b.klassen);
    expect([...alle].sort()).toEqual([...JAS_KLASSEN].sort());
    expect(new Set(alle).size).toBe(alle.length);
    expect(BLOKKEN.map((b) => b.id).slice(0, 4)).toEqual(["sokkel", "betrekkingen", "variabelen", "regels"]);
  });
  it("een onbekende klasse valt onder overig", () => {
    expect(blokVan("Verzonnen")).toBe("overig");
    expect(blokVan("Rechtssubject")).toBe("sokkel");
  });
});

describe("tabelRijen", () => {
  const elementen = [
    el("a", "de ontvanger", "Rechtssubject", { stand: "gekoppeld", begrippen: [{ begrip_id: "B", naam: "ontvanger", rol: "duiding" }] }),
    el("b", "Ontvanger", "Rechtssubject"),
    el("c", "de belastingaanslag", "Rechtsobject"),
    el("d", "de belastingaanslag", "Rechtsobject"),
    el("e", "zes weken", "Tijdsaanduiding", { stand: "gekoppeld", begrippen: [{ begrip_id: "T", naam: "termijn", rol: "waarde" }] }),
    el("f", "indien", "Voorwaarde", { stand: "bij_drager" }),
    el("g", "plus", "Operator"),
  ];
  const groepen = { run: null, groepen: [groep("G1", "belastingaanslag", ["c", "d"])], passages: {} } as unknown as GroepenAntwoord;
  const rijen = tabelRijen(dekking(elementen), [begrip("B", "ontvanger", "geaccordeerd"), begrip("T", "termijn", "concept")], groepen);

  it("zet elk element in precies één rij", () => {
    const ids = rijen.flatMap((r) => r.elementen.map((e) => e.element_id)).sort();
    expect(ids).toEqual(elementen.map((e) => e.element_id).sort());
  });
  it("een begrip draagt zijn elementen, ook een waarde, en zijn stand", () => {
    const b = rijen.find((r) => r.sleutel === "begrip:B")!;
    expect(b.stand).toBe("af");
    expect(b.elementen.map((e) => e.element_id)).toEqual(["a"]);
    const t = rijen.find((r) => r.sleutel === "begrip:T")!;
    expect(t.stand).toBe("aangenomen");
    expect(t.elementen.map((e) => e.element_id)).toEqual(["e"]);
    expect(t.mist).toEqual(["Geen definitie."]);
  });
  it("een open groep wordt één voorstel met haar leden en bronnen", () => {
    const g = rijen.find((r) => r.soort === "groep")!;
    expect(g).toMatchObject({ naam: "belastingaanslag", stand: "voorstel", aandacht: "groen", blok: "sokkel", bronnen: 2 });
    expect(g.elementen).toHaveLength(2);
  });
  it("wat te verwerken is komt per term samen, zonder lidwoord en hoofdletters", () => {
    expect(rijen.filter((r) => r.soort === "term").map((r) => [r.blok, r.elementen.length])).toEqual(
      expect.arrayContaining([["sokkel", 1], ["operatoren", 1]]));
  });
  it("wat bij de drager landt, staat in de rij landt elders van zijn blok", () => {
    expect(rijen.find((r) => r.sleutel === "geen:voorwaarden")?.elementen.map((e) => e.element_id)).toEqual(["f"]);
  });
  it("een vervangen begrip of regelbegrip krijgt geen rij", () => {
    const r = tabelRijen(dekking([el("x", "bepalen", "Afleidingsregel", { stand: "gekoppeld", begrippen: [{ begrip_id: "R", naam: "bepalen", rol: "afgeleid" }] })]),
      [begrip("R", "bepalen", "concept", { regelbegrip: true }), begrip("V", "oud", "vervangen")], null);
    expect(r).toEqual([]);
  });
  it("zonder dekking is de tabel leeg", () => {
    expect(tabelRijen(null, [], null)).toEqual([]);
  });

  it("per blok in de volgorde van de methode, voorstellen eerst", () => {
    const blokken = perBlok(rijen);
    expect(blokken.map((b) => b.blok.id)).toEqual(["sokkel", "variabelen", "voorwaarden", "operatoren"]);
    expect(blokken[0].rijen.map((r) => r.stand)).toEqual(["voorstel", "kandidaat", "af"]);
  });
  it("filtert op stand en klasse", () => {
    expect(filterRijen(rijen, { stand: "af", klasse: "alle" }).map((r) => r.sleutel)).toEqual(["begrip:B"]);
    expect(filterRijen(rijen, { stand: "alle", klasse: "Operator" })).toHaveLength(1);
    expect(klassenIn(rijen)[0]).toBe("Rechtssubject");
  });
  it("de groene voorstellen van een blok tellen hun markeringen", () => {
    expect(groeneVoorstellen(rijen)).toMatchObject({ markeringen: 2 });
  });
});

describe("de teller en de uitwerking", () => {
  it("de landing komt van de api, anders uit de totalen", () => {
    expect(landingTeller(dekking([el("a", "x", "Rechtssubject")], { geland: 0, begrippen: { totaal: 2, af: 1 } })))
      .toEqual({ geland: 0, totaal: 1, begrippenAf: 1, begrippen: 2 });
    expect(landingTeller(dekking([el("a", "x", "Voorwaarde", { stand: "bij_drager" })]))?.geland).toBe(1);
    expect(landingTeller(null)).toBeNull();
  });
  it("noemt wat er van een begrip staat", () => {
    const b = begrip("B", "x", "concept");
    b.inhoud.definitie = "iets";
    b.inhoud.definitie_herkomst = "letterlijk";
    expect(uitwerking(b)).toEqual(["definitie (letterlijk)"]);
    expect(uitwerking(undefined)).toEqual([]);
  });
});
