// @vitest-environment happy-dom
//
// De rang bij een blok (ADR-020 F5, R7): de rangnaam als label en de zin bij een stuk naast de wet uit de rang. Een
// bepaling die geen norm is (een beleidsregel in het wettekstblok, R2) krijgt een label; een wetsartikel niet. Een ouder
// bericht zonder rang houdt de vaste zin.
import { cleanup, render, screen } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it } from "vitest";

import type { Antwoord as AntwoordData } from "@/lib/antwoord";
import { Antwoord } from "./Antwoord";

afterEach(cleanup);

const vp = (iri: string, label: string) => ({ iri, label, jci: "", regeling: "" });

function extern(rang?: 3 | null) {
  return {
    soort: "extern", door: "bron", brontype: "uitspraak", id: "ECLI:NL:HR:2020:1234", label: "HR 1 mei 2020",
    link: "", kop: "Uit de rechtspraak", passages: [{ nr: 1, tekst: "De Hoge Raad oordeelt." }],
    ...(rang ? { rang } : {}),
  };
}

function antwoord(blokken: unknown[]): AntwoordData {
  return { sjabloon: "duiding", blokken, doelen: [] } as unknown as AntwoordData;
}

describe("de rang bij een blok", () => {
  it("toont de rangnaam en leidt de zin af van de rang", () => {
    const { container } = render(h(Antwoord, { antwoord: antwoord([extern(3)]) }));
    expect(container.querySelector("[data-rang='3']")?.textContent).toBe("Uitleg");
    expect(screen.getByText(/het draagt hoe de norm wordt uitgelegd of tot stand kwam, niet wat de wet zegt/)).toBeTruthy();
  });

  it("houdt bij een ouder bericht de vaste zin, zonder label", () => {
    const { container } = render(h(Antwoord, { antwoord: antwoord([extern(null)]) }));
    expect(container.querySelector("[data-rang]")).toBeNull();
    expect(screen.getByText(/het onderbouwt een uitleg, niet wat de wet zegt/)).toBeTruthy();
  });

  it("zet gepubliceerd beleid in het wettekstblok zichtbaar als beleid, een wetsartikel niet", () => {
    const leidraad = vp("urn:bwb:BWBR0024096:id:divisie25.1", "Leidraad 25.1");
    const iw = vp("urn:bwb:BWBR0004770:artikel:9", "Artikel 9");
    const { container } = render(h(Antwoord, { antwoord: antwoord([
      { soort: "wettekst", door: "bron", items: [{ tekst: "De ontvanger kan uitstel verlenen.", vindplaats: leidraad, rang: 2 }] },
      { soort: "wettekst", door: "bron", items: [{ tekst: "Een belastingaanslag is invorderbaar.", vindplaats: iw, rang: 1 }] },
    ]) }));
    const labels = [...container.querySelectorAll("[data-rang]")].map((e) => e.textContent);
    expect(labels).toEqual(["Gepubliceerd beleid"]);
  });

  it("geeft een label per artikel met leden als een lid geen norm is", () => {
    const lid = (n: number, rang: 1 | 2) => ({ tekst: `Lid ${n}.`, vindplaats: vp(`urn:bwb:BWBR0024096:artikel:9:lid:${n}`, `Artikel 9, lid ${n}`), rang });
    const { container } = render(h(Antwoord, { antwoord: antwoord([
      { soort: "wettekst", door: "bron", items: [lid(1, 2), lid(2, 2)] },
    ]) }));
    expect([...container.querySelectorAll("[data-rang]")].map((e) => e.textContent)).toEqual(["Gepubliceerd beleid"]);
  });
});

describe("vastgelegde begrippen", () => {
  const begrip = (status: string, gevalideerd?: boolean) => ({
    id: `b-${status}`, naam: "belastingschuldige", status, definitie: "", werkgebied: "Termijnen", werkgebied_id: "wg1",
    herbeoordelen: false, ...(gevalideerd ? { gevalideerd } : {}),
  });

  it("toont de status als label, en gevalideerd als eigen label ernaast", () => {
    render(h(Antwoord, { antwoord: antwoord([{ soort: "begrippen", door: "bron",
      items: [begrip("concept"), begrip("geaccordeerd", true)] }]) }));
    expect(screen.getByText("concept")).toBeTruthy();
    expect(screen.getByText("geaccordeerd")).toBeTruthy();
    expect(screen.getAllByText("gevalideerd")).toHaveLength(1);
  });
});
