// @vitest-environment happy-dom
//
// De tab Herleiding van het analysedossier (G4): per soort of per scenario, een rij zonder bron bovenaan, de ketens tot de
// bepaling, en de csv.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ herleiding: vi.fn(), exportHerleiding: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { Herleiding } from "./Herleiding";

const bron = { soort: "bronnode", id: "urn:bwb:BWBR0004770:artikel:9:lid:2", label: "Artikel 9, lid 2", rol_bronselectie: "analyseren" };
const metBron = { soort: "begrip", id: "b1", label: "termijn", stand: "geaccordeerd", zonder_bron: false, rust_op_contextbron: [],
  bronnen: [bron], ketens: [[{ soort: "begrip", id: "b1", label: "termijn" }, { soort: "markering", id: "e1", label: "termijn", rol: "duiding" }, bron]] };
const zonder = { soort: "regel", id: "r1", label: "bepalen uitstel", stand: "concept", zonder_bron: true, rust_op_contextbron: [],
  bronnen: [], ketens: [] };

function antwoord(ingang: string, groepen: unknown[]) {
  return { schema: "herleiding-v1", werkgebied_id: "wg1", werkgebied: "x", ingang, op: "",
    telling: { rijen: 2, zonder_bron: 1, rust_op_contextbron: 0 }, groepen };
}

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset().mockResolvedValue(undefined);
});
afterEach(() => cleanup());

describe("herleiding", () => {
  it("toont per soort de rijen, zonder bron bovenaan, met de keten tot de bepaling", async () => {
    api.herleiding.mockResolvedValue(antwoord("soort", [
      { soort: "regel", id: "regel", label: "Afleidingsregels", rijen: [zonder] },
      { soort: "begrip", id: "begrip", label: "Begrippen", rijen: [metBron] },
    ]));
    const { container } = render(h(Herleiding, { werkgebiedId: "wg1" }));
    expect(await screen.findByText("bepalen uitstel")).toBeTruthy();
    expect(api.herleiding).toHaveBeenCalledWith("wg1", "soort");
    expect(screen.getByText(/2 resultaten, waarvan 1 zonder bron/)).toBeTruthy();
    const rijen = [...container.querySelectorAll("[data-herleiding-rij]")];
    expect(rijen.map((r) => r.getAttribute("data-herleiding-rij"))).toEqual(["r1", "b1"]);
    expect(rijen[0].querySelector("[data-label-zonder-bron]")).toBeTruthy();
    const bronLink = container.querySelector('[data-schakel="bronnode"] a') as HTMLAnchorElement;
    expect(bronLink.getAttribute("href")).toContain("/bronnen?bron_iri=");
    expect(container.querySelector('[data-schakel="bronnode"]')?.textContent).toContain("om te analyseren");
  });

  it("wisselt naar per scenario en exporteert de csv van die ingang", async () => {
    api.herleiding.mockImplementation(async (_wg: string, ingang: string) => antwoord(ingang, ingang === "scenario"
      ? [{ soort: "scenario", id: "s1", label: "S01 Uitstel verleend", rijen: [{ ...zonder, soort: "stap", id: "st-1", label: "S01.1", scenario_id: "s1" }] }]
      : []));
    render(h(Herleiding, { werkgebiedId: "wg1" }));
    expect(await screen.findByText(/Nog geen begrippen, regels/)).toBeTruthy();
    fireEvent.click(screen.getByText("Per scenario"));
    expect(await screen.findByText("S01 Uitstel verleend")).toBeTruthy();
    fireEvent.click(screen.getByText("Exporteren"));
    fireEvent.click(await screen.findByText("CSV"));
    await waitFor(() => expect(api.exportHerleiding).toHaveBeenCalledWith("wg1", "scenario"));
  });

  it("een laadfout zegt het", async () => {
    api.herleiding.mockRejectedValue(new Error(""));
    render(h(Herleiding, { werkgebiedId: "wg1" }));
    expect(await screen.findByText("De herleiding kon niet worden geladen.")).toBeTruthy();
  });
});
