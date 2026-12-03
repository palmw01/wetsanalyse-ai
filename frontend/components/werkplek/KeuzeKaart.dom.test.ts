// @vitest-environment happy-dom
//
// De keuze uit de onderdelen van één bepaling in de thread: een klik of spatie selecteert, *Annoteer geselecteerde* of
// Enter verstuurt; een klik start nooit zelf een run. Bij een dubbelzinnig nummer kiest een klik precies één bepaling.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { AgentKandidaat } from "@/lib/types";
import { KeuzeKaart } from "./KeuzeKaart";

const lid = (n: number, over: Partial<AgentKandidaat> = {}): AgentKandidaat => ({
  bwbId: "BWBR0004770", artikel: "9", lid: String(n), soort: "Lid", label: `Lid ${n}`,
  bron_iri: `urn:bwb:BWBR0004770/artikel/9/lid/${n}`, fragment: `Tekst van lid ${n}`, ...over,
});
const leden = [
  lid(1, { stand: { status: "afgerond", voorstellen: 3, te_beoordelen: 0 } }),
  lid(2, { stand: { status: "te_beoordelen", voorstellen: 4, te_beoordelen: 2 }, gekozen: true }),
  lid(3),
];
const onderdelen = { soort: "onderdeel" as const, ouder: "Artikel 9 Invorderingswet 1990", alles: true };

afterEach(() => cleanup());

const lijst = () => screen.getByRole("listbox");
const opties = () => within(lijst()).getAllByRole("option");

describe("onderdelen van één bepaling", () => {
  it("toont de ouder, de stand per onderdeel en zet een al genoemd onderdeel vooraf aan", () => {
    render(h(KeuzeKaart, { kandidaten: leden, keuze: onderdelen, uitgeschakeld: false, onKies: vi.fn() }));
    expect(screen.getByText("3 leden")).toBeTruthy();
    expect(screen.getByText("afgerond")).toBeTruthy();
    expect(screen.getByText("2 te beoordelen")).toBeTruthy();
    expect(opties()[1].getAttribute("aria-selected")).toBe("true");
    expect(screen.getByText("Annoteer geselecteerde (1)")).toBeTruthy();
    expect(screen.getByText("1 gekozen · al geannoteerd")).toBeTruthy();
    expect(document.activeElement).toBe(lijst());
    expect(lijst().getAttribute("aria-label")).toBe("Kies leden om te annoteren");
  });

  it("een klik selecteert en start niets; *Annoteer geselecteerde* verstuurt de selectie", () => {
    const onKies = vi.fn();
    render(h(KeuzeKaart, { kandidaten: leden, keuze: onderdelen, uitgeschakeld: false, onKies }));
    fireEvent.click(opties()[2]);
    expect(onKies).not.toHaveBeenCalled();
    expect(screen.getByText("2 gekozen · 1 nieuw · 1 al geannoteerd")).toBeTruthy();
    // Het vinkje zelf wisselt ook, zonder dat de klik ook nog de regel raakt.
    fireEvent.click(screen.getAllByRole("checkbox")[0]);
    expect(screen.getByText("Annoteer geselecteerde (3)")).toBeTruthy();
    fireEvent.click(screen.getByText("Annoteer geselecteerde (3)"));
    expect(onKies).toHaveBeenCalledWith([leden[0], leden[1], leden[2]]);
  });

  it("*Alle leden* selecteert alles", () => {
    const onKies = vi.fn();
    render(h(KeuzeKaart, { kandidaten: leden, keuze: onderdelen, uitgeschakeld: false, onKies }));
    fireEvent.click(screen.getByText("Alle leden"));
    expect(screen.getByText("Annoteer geselecteerde (3)")).toBeTruthy();
  });

  it("met het toetsenbord: pijlen, Home/End, spatie selecteert, Enter verstuurt", () => {
    const onKies = vi.fn();
    render(h(KeuzeKaart, { kandidaten: leden.map((k) => ({ ...k, gekozen: false })), keuze: onderdelen, uitgeschakeld: false, onKies }));
    const actief = () => lijst().getAttribute("aria-activedescendant");
    const ids = opties().map((o) => o.id);
    fireEvent.keyDown(lijst(), { key: "End" });
    expect(actief()).toBe(ids[2]);
    fireEvent.keyDown(lijst(), { key: "ArrowDown" });
    expect(actief()).toBe(ids[2]);
    fireEvent.keyDown(lijst(), { key: "Home" });
    fireEvent.keyDown(lijst(), { key: "ArrowUp" });
    expect(actief()).toBe(ids[0]);
    // Zonder selectie annoteert Enter het onderdeel onder de cursor.
    fireEvent.keyDown(lijst(), { key: "ArrowDown" });
    expect(screen.getByText(/Enter annoteert dit onderdeel/)).toBeTruthy();
    fireEvent.keyDown(lijst(), { key: "Enter" });
    expect(onKies).toHaveBeenLastCalledWith([expect.objectContaining({ lid: "2" })]);
    fireEvent.keyDown(lijst(), { key: " " });
    fireEvent.keyDown(lijst(), { key: "ArrowDown" });
    fireEvent.keyDown(lijst(), { key: " " });
    expect(screen.getByText(/Enter annoteert selectie/)).toBeTruthy();
    fireEvent.keyDown(lijst(), { key: "Enter" });
    expect(onKies).toHaveBeenLastCalledWith([expect.objectContaining({ lid: "2" }), expect.objectContaining({ lid: "3" })]);
    fireEvent.keyDown(lijst(), { key: "x" });
  });

  it("uitgeschakeld (een beurt loopt): leesbaar, maar niets te bedienen", () => {
    const onKies = vi.fn();
    render(h(KeuzeKaart, { kandidaten: leden, keuze: onderdelen, uitgeschakeld: true, onKies }));
    expect(lijst().getAttribute("aria-disabled")).toBe("true");
    fireEvent.click(opties()[0]);
    fireEvent.keyDown(lijst(), { key: "Enter" });
    expect(onKies).not.toHaveBeenCalled();
    expect(document.activeElement).not.toBe(lijst());
  });

  it("onderdelen die geen leden zijn heten onderdelen", () => {
    render(h(KeuzeKaart, { kandidaten: [lid(1, { soort: "Onderdeel" }), lid(2)], keuze: { ...onderdelen, alles: false },
      uitgeschakeld: false, onKies: vi.fn() }));
    expect(screen.getByText("2 onderdelen")).toBeTruthy();
    expect(screen.queryByText(/^Alle /)).toBeNull();
  });
});

describe("een dubbelzinnig nummer", () => {
  it("geen vinkjes; een klik kiest precies één bepaling", () => {
    const onKies = vi.fn();
    const keuzes = [
      { bwbId: "BWBR0004770", artikel: "9", citeertitel: "Invorderingswet 1990" },
      { bwbId: "BWBR0002320", artikel: "9", citeertitel: "Algemene wet inzake rijksbelastingen" },
    ];
    render(h(KeuzeKaart, { kandidaten: keuzes, keuze: { soort: "bepaling", ouder: "", alles: false }, uitgeschakeld: false, onKies }));
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(lijst().getAttribute("aria-label")).toBe("Kies de bepaling");
    expect(opties()[0].getAttribute("aria-selected")).toBe("true");
    fireEvent.mouseEnter(opties()[1]);
    expect(opties()[1].getAttribute("aria-selected")).toBe("true");
    fireEvent.click(opties()[1]);
    expect(onKies).toHaveBeenCalledWith([keuzes[1]]);
    expect(screen.queryByText(/Annoteer geselecteerde/)).toBeNull();
  });
});
