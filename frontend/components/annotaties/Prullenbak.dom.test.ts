// @vitest-environment happy-dom
//
// De prullenbak van een annotatie: de bevestiging vóór het verwijderen (wat er verloren gaat, wie ernaar verwijst, hoe
// lang je terug kunt), en in het paneel wat er van een verwijderde annotatie over is (terugzetten, of vergelijken met
// de nieuwe).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { NodeElement } from "@/lib/annotatieNode";
import type { PrullenbakInhoud, PrullenbakItem, VerwijderImpact } from "@/lib/annotatiePrullenbak";
import { PrullenbakBlok, VerwijderBevestiging } from "./Prullenbak";

afterEach(() => cleanup());

const impact: VerwijderImpact = {
  lagen: 1, markeringen: 9, beoordeeld: 7, historie: 0, relaties: 0, bewaartermijn_dagen: 30,
  begrippen: [{ id: "c1", naam: "termijn" } as VerwijderImpact["begrippen"][number]], regels: [],
};

describe("de bevestiging", () => {
  it("noemt wat er naar de prullenbak gaat en wie ernaar verwijst; verwijderen sluit", async () => {
    const onVerwijder = vi.fn().mockResolvedValue(undefined), onSluit = vi.fn();
    render(h(VerwijderBevestiging, { bepaling: "Artikel 9, lid 1", haalImpact: () => Promise.resolve(impact), onVerwijder, onSluit }));
    expect(screen.getByText("Tellen wat er verloren gaat…")).toBeTruthy();
    expect(await screen.findByText(/9 markeringen, waarvan 7 beoordeeld, gaan naar de prullenbak\./)).toBeTruthy();
    expect(screen.getByText(/1 begrip \(.*termijn.*\) verwijst ernaar/)).toBeTruthy();
    expect(screen.getByText(/30 dagen terugzetten/)).toBeTruthy();
    expect(screen.getByText("Artikel 9, lid 1")).toBeTruthy();
    fireEvent.click(screen.getByText("Verwijderen"));
    await waitFor(() => expect(onSluit).toHaveBeenCalled());
    expect(onVerwijder).toHaveBeenCalled();
  });

  it("kan de telling niet laden, dan zegt hij dat en kun je toch verwijderen; een fout houdt het venster open", async () => {
    const onVerwijder = vi.fn().mockRejectedValue({ status: 412, detail: "Iemand anders wijzigde de annotatie." });
    const onSluit = vi.fn();
    render(h(VerwijderBevestiging, { haalImpact: () => Promise.reject({ status: 503, detail: "api weg" }), onVerwijder, onSluit }));
    expect(await screen.findByText(/Wat er verloren gaat, is niet te tellen \(api weg\)\./)).toBeTruthy();
    fireEvent.click(screen.getByText("Verwijderen"));
    expect(await screen.findByText("Iemand anders wijzigde de annotatie.")).toBeTruthy();
    expect(onSluit).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("Annuleren"));
    expect(onSluit).toHaveBeenCalled();
  });

  it("zonder telling de algemene uitleg", () => {
    render(h(VerwijderBevestiging, { onVerwijder: vi.fn(), onSluit: vi.fn() }));
    expect(screen.getByText(/gaat met al haar markeringen en beoordelingen naar de prullenbak/)).toBeTruthy();
  });
});

describe("het blok in het paneel", () => {
  const item = (over: Partial<PrullenbakItem> = {}): PrullenbakItem => ({
    id: "p1", weergave_iri: "w", bron_iris: [], door: "ada", op: "2026-11-24T10:00:00Z", bewaard_tot: "2026-12-24T10:00:00Z",
    markeringen: 9, beoordeeld: 7, lagen: 1, terugzetbaar: true, ...over,
  } as PrullenbakItem);
  const el = (id: string, klasse: string, tekst: string, over: Partial<NodeElement> = {}) =>
    ({ id, klasse, tekst, lifecycle: "accepted", ...over }) as unknown as NodeElement;

  it("terugzetbaar: wie, tot wanneer, wat, en *Terugzetten*; een fout zegt het", async () => {
    const onTerugzetten = vi.fn().mockRejectedValueOnce({ status: 409, detail: "Er staat al een annotatie." }).mockResolvedValue(undefined);
    render(h(PrullenbakBlok, { prullenbak: item(), elementenNu: [], onTerugzetten }));
    expect(screen.getByText(/verwijderd op 24 nov 2026 door ada\. Ze ligt in de prullenbak tot 24 dec 2026: 9 markeringen, waarvan 7 beoordeeld\./)).toBeTruthy();
    fireEvent.click(screen.getByText("Terugzetten"));
    expect(await screen.findByText("Er staat al een annotatie.")).toBeTruthy();
    fireEvent.click(screen.getByText("Terugzetten"));
    await waitFor(() => expect(onTerugzetten).toHaveBeenCalledTimes(2));
    expect(onTerugzetten).toHaveBeenCalledWith("p1");
  });

  it("bezet: de nieuwe annotatie telt, en *Vergelijken* zet toen naast nu", async () => {
    const toen: PrullenbakInhoud = { ...item(), elementen: [
      { id: "t1", klasse: "rechtssubject", tekst: "de ontvanger", lifecycle: "accepted", eigenaar_iri: "x" },
      { id: "t2", klasse: "rechtsfeit", tekst: "de betaling", lifecycle: "proposed", eigenaar_iri: "x" },
      { id: "t3", klasse: "rechtsfeit", tekst: "oud", lifecycle: "accepted", eigenaar_iri: "x", verouderd: true },
    ] } as PrullenbakInhoud;
    const haalItem = vi.fn().mockResolvedValue(toen);
    render(h(PrullenbakBlok, { prullenbak: item({ terugzetbaar: false }), haalItem,
      elementenNu: [el("n1", "rechtssubject", "de ontvanger"), el("n2", "voorwaarde", "indien")] }));
    expect(screen.getByText(/Nu staat hier een nieuwe annotatie met 2 markeringen/)).toBeTruthy();
    fireEvent.click(screen.getByText("Vergelijken"));
    expect(await screen.findByText("1 in beide, 1 alleen in de prullenbak, 1 alleen nu.")).toBeTruthy();
    expect(screen.getByText("In de prullenbak (2)")).toBeTruthy();
    expect(screen.getByText("Nu (2)")).toBeTruthy();
    expect(document.querySelectorAll('[data-in-beide="ja"]')).toHaveLength(2);
    expect(screen.getAllByText(/alleen hier/)).toHaveLength(2);
    expect(haalItem).toHaveBeenCalledWith("p1");
    fireEvent.click(screen.getByLabelText("Vergelijking sluiten"));
    expect(screen.queryByText(/in beide/)).toBeNull();
  });

  it("een vergelijking die niet laadt, zegt het", async () => {
    render(h(PrullenbakBlok, { prullenbak: item({ terugzetbaar: false }), elementenNu: [],
      haalItem: () => Promise.reject(new Error("")) }));
    fireEvent.click(screen.getByText("Vergelijken"));
    expect(await screen.findByText("De annotatie in de prullenbak is niet geladen.")).toBeTruthy();
  });

  it("definitief verwijderd, of niets", () => {
    const { container } = render(h(PrullenbakBlok, { elementenNu: [] }));
    expect(container.innerHTML).toBe("");
    render(h(PrullenbakBlok, { verwijderd: { op: "2026-11-24T10:00:00Z" }, elementenNu: [] }));
    expect(screen.getByText(/verwijderd op 24 nov 2026 en staat niet meer in de prullenbak/)).toBeTruthy();
  });
});
