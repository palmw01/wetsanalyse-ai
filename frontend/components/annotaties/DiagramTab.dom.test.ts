// @vitest-environment happy-dom
// *Niet in deze tekst…* bij een gat in de samenhang: een open punt, meteen besloten, met een optionele reden
// (besluit gebruiker 10 dec 2026).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ maakOpenPunt: vi.fn(), besluitOpenPunt: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { DiagramTab, GAT_ZONDER_REDEN } from "./DiagramTab";
import type { NodeWeergave } from "@/lib/annotatieNode";
import type { DiagramSet } from "@/lib/diagram2c";

const view = { doel: { bron_iri: "urn:bwb:BWBR0004770:art:9", label: "Artikel 9" }, lagen: [] } as unknown as NodeWeergave;
const set = (): DiagramSet => ({
  diagrammen: [], los: [],
  sluitendheid: {
    sluitend: false, los: [], besloten: [], na_te_gaan: 0, markeringen: 2, verbonden: 1,
    gaten: [{ knoop: "e1", rol: "uitvoer", label: "Uitvoer", codes: ["uitvoer"], richting: "uit" }],
  },
} as unknown as DiagramSet);

function toon() {
  const haal = vi.fn().mockResolvedValue(set());
  render(h(DiagramTab, { view, haal, onToonInTekst: vi.fn(), werkgebiedId: "wg1" }));
  return { haal };
}

beforeEach(() => {
  api.maakOpenPunt.mockReset().mockResolvedValue({ id: "p1", revisie: 1 });
  api.besluitOpenPunt.mockReset().mockResolvedValue({});
});
afterEach(() => cleanup());

describe("een gat in de samenhang", () => {
  it("legt het vast zonder reden: open punt en besluit, daarna opnieuw laden", async () => {
    const { haal } = toon();
    fireEvent.click(await screen.findByText("Niet in deze tekst…"));
    const knop = screen.getByText("Vastleggen") as HTMLButtonElement;
    expect(knop.disabled).toBe(false);
    fireEvent.click(knop);
    await waitFor(() => expect(api.besluitOpenPunt).toHaveBeenCalledWith("wg1", "p1", 1, { gekozen: "", motivering: GAT_ZONDER_REDEN, methode: null }));
    expect(api.maakOpenPunt).toHaveBeenCalledWith("wg1", expect.objectContaining({ soort: "gat_in_de_annotatie" }));
    await waitFor(() => expect(haal).toHaveBeenCalledTimes(2));
  });

  it("een fout zegt het", async () => {
    api.maakOpenPunt.mockRejectedValue({ status: 500, detail: "stuk" });
    toon();
    fireEvent.click(await screen.findByText("Niet in deze tekst…"));
    fireEvent.change(screen.getByLabelText("Waarom draagt de tekst dit niet: Uitvoer"), { target: { value: "staat elders" } });
    fireEvent.keyDown(screen.getByLabelText("Waarom draagt de tekst dit niet: Uitvoer"), { key: "Enter" });
    expect(await screen.findByText("stuk")).toBeTruthy();
  });
});
