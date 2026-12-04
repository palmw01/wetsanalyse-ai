// De kennisbank in de werkplek (ADR-019 plan fase 5, 5f): een stuk is een document met scope `platform`, met versie, datum
// en geldigheid; een bron uit de kennisbank staat in een eigen groep, en de stroom houdt het kenmerk vast.
import { describe, expect, it } from "vitest";

import { parseBronnen } from "./agentEvents";
import { EIGEN_DOCUMENTEN, KENNISBANK, normaliseerBronnen } from "./bronnen";
import { vandaagIso } from "./datum";
import {
  FASE_LABEL, faseToon, isKennisbank, kennisMeta, nietMeerGeldig, parseDocument, verwijzingenRegel, type Kennisstuk,
} from "./documenten";

const ID = "0b9e2c1a-3f4d-4e5f-8a9b-0c1d2e3f4a5b";
const STUK = "1c2d3e4f-5a6b-4c7d-8e9f-0a1b2c3d4e5f";
const KENNIS: Kennisstuk = {
  versie: "2026-1", datum: "2026-01-15", geldig_tot: "2026-12-31", soort: "handleiding", vervangt: null, vervangen_door: null,
  geupload_door: "wpalm", ingetrokken_op: null, ingetrokken_door: null, intrekreden: null,
};

describe("een stuk uit de kennisbank", () => {
  it("wordt gelezen met scope platform en zijn gegevens", () => {
    const d = parseDocument({ id: STUK, scope: "platform", eigenaar: "@kennisbank", titel: "Werkinstructie", status: "ingetrokken",
      kennisbank: { ...KENNIS, soort: "onzin", intrekreden: "nieuwe versie", extra: 1 } })!;
    expect(isKennisbank(d) && d.status === "ingetrokken").toBe(true);
    expect(d.kennisbank).toMatchObject({ versie: "2026-1", soort: null, intrekreden: "nieuwe versie" });
    expect(d.kennisbank!.verwijzingen).toBeNull();
    const met = parseDocument({ id: STUK, scope: "platform", status: "klaar",
      kennisbank: { ...KENNIS, verwijzingen: { aantal: 4, kloppen_niet: 1 } } })!;
    expect(met.kennisbank!.verwijzingen).toEqual({ aantal: 4, kloppen_niet: 1, getoetst: true });
    expect(parseDocument({ id: STUK, scope: "platform", status: "klaar",
      kennisbank: { ...KENNIS, verwijzingen: { aantal: "4" } } })!.kennisbank!.verwijzingen).toBeNull();
    expect(verwijzingenRegel({ aantal: 1, kloppen_niet: 1, getoetst: true })).toEqual(
      { tekst: "1 wetsverwijzing klopt niet meer (vervallen of vernummerd), van 1", klopt: false });
    expect(verwijzingenRegel(undefined)).toBeNull();
    // Een eigen document draagt geen kennisbank, ook niet als de api het veld meestuurt.
    expect(parseDocument({ id: ID, scope: "gebruiker", status: "klaar", kennisbank: KENNIS })!.kennisbank).toBeUndefined();
    expect(parseDocument({ id: ID, scope: "onbekend", status: "klaar" })!.scope).toBe("gebruiker");
    expect(FASE_LABEL.ingetrokken).toBe("Ingetrokken");
    expect(faseToon("ingetrokken")).toBe("neutraal");
  });

  it("noemt soort, versie, datum en geldigheid", () => {
    expect(kennisMeta(KENNIS, "2026-06-01")).toBe("Handleiding · versie 2026-1 · 15 januari 2026 · geldig tot 31 december 2026");
    expect(kennisMeta(KENNIS, "2027-01-01")).toBe(
      "Handleiding · versie 2026-1 · 15 januari 2026 · niet meer geldig sinds 31 december 2026");
    expect(kennisMeta({ ...KENNIS, soort: null, versie: null, datum: null, geldig_tot: null })).toBe("");
    expect(kennisMeta({ ...KENNIS, geldig_vanaf: "2026-02-01" }, "2026-06-01"))
      .toBe("Handleiding · versie 2026-1 · 15 januari 2026 · geldig vanaf 1 februari 2026 · geldig tot 31 december 2026");
    expect(kennisMeta(undefined)).toBe("");
    expect(nietMeerGeldig(KENNIS, "2026-12-31")).toBe(false);
    expect(nietMeerGeldig(KENNIS, "2027-01-01")).toBe(true);
    expect(nietMeerGeldig({ geldig_tot: null })).toBe(false);
    expect(nietMeerGeldig(undefined)).toBe(false);
  });

  it("vandaag is de dag in Nederland", () => {
    expect(vandaagIso(new Date("2026-12-31T23:30:00Z"))).toBe("2027-01-01");
    expect(vandaagIso()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });
});

describe("in de bronnenlijst", () => {
  it("een eigen groep boven de eigen documenten, en de stroom houdt het kenmerk vast", () => {
    const bronnen = parseBronnen([
      { label: "Artikel 9", uri: "urn:bwb:BWBR0004770:artikel:9", bron_iri: "urn:bwb:BWBR0004770:artikel:9", regeling: "Invorderingswet 1990" },
      { label: "Werkinstructie (versie 2026-1), p. 2", uri: `doc:${STUK}:p2`, brontype: "document", kennisbank: true },
      { label: "notitie, p. 1", uri: `doc:${ID}:p1`, brontype: "document", kennisbank: "ja" },
      { label: "", uri: "doc:verzonnen:p1", brontype: "document", kennisbank: true },
    ]) ?? [];
    expect(bronnen[1].kennisbank).toBe(true);
    expect(bronnen[2].kennisbank).toBeUndefined();
    const lijst = normaliseerBronnen(bronnen);
    expect(lijst.groepen.map((g) => g.bwb_id)).toEqual(["BWBR0004770", KENNISBANK, EIGEN_DOCUMENTEN]);
    const kennis = lijst.groepen[1];
    expect(kennis.naam).toBe("Beleid en handleidingen");
    expect(kennis.items.map((i) => i.label)).toEqual(["Werkinstructie (versie 2026-1), p. 2", "Stuk uit de kennisbank"]);
    expect(lijst.groepen[2].items.map((i) => i.label)).toEqual(["notitie, p. 1"]);
  });
});

describe("na de meting (3 dec 2026)", () => {
  it("de omvang volgt de eenheid: blokken of pagina's", async () => {
    const { omvangTekst } = await import("./documenten");
    expect(omvangTekst({ paginas: 8, eenheid: "blok" })).toBe("8 blokken");
    expect(omvangTekst({ paginas: 1, eenheid: "blok" })).toBe("1 blok");
    expect(omvangTekst({ paginas: 3, eenheid: "pagina" })).toBe("3 pagina's");
    expect(omvangTekst({ paginas: null, eenheid: "pagina" })).toBeNull();
  });

  it("de plek van een bron uit de kennisbank draagt dat kenmerk, die van een eigen document niet", () => {
    const lijst = normaliseerBronnen(parseBronnen([
      { label: "Werkinstructie (versie 2026-1), blok 4", uri: `doc:${STUK}:b4`, brontype: "document", kennisbank: true },
      { label: "notitie, p. 1", uri: `doc:${ID}:p1`, brontype: "document" },
    ]) ?? []);
    expect(lijst.groepen[0].items[0].document).toMatchObject({ id: STUK, pagina: 4, eenheid: "blok", kennisbank: true });
    expect(lijst.groepen[1].items[0].document?.kennisbank).toBeUndefined();
  });
});

describe("herbeoordelen (plan contenttoets-bronnen, P7)", async () => {
  const d = await import("./documenten");
  it("een geldend stuk met een datum van vandaag of eerder", () => {
    const stuk = (status: string, herbeoordelen_op: string | null) => ({ status, kennisbank: { herbeoordelen_op } }) as never;
    expect(d.teHerbeoordelen(stuk("klaar", "2026-12-04"), "2026-12-04")).toBe(true);
    expect(d.teHerbeoordelen(stuk("klaar", "2026-12-05"), "2026-12-04")).toBe(false);
    expect(d.teHerbeoordelen(stuk("ingetrokken", "2020-01-01"), "2026-12-04")).toBe(false);
    expect(d.teHerbeoordelen(stuk("klaar", null), "2026-12-04")).toBe(false);
  });
});
