// @vitest-environment happy-dom
//
// De tab Toets van het analysedossier (G5): de samenvatting, per aspect het oordeel en de items, opengeklapt bij een
// tekort, met een link naar het object.
import { cleanup, render, screen } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ werkgebiedToets: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { Toets } from "./Toets";

const aspect = (sleutel: string, naam: string, oordeel: string, extra = {}) => ({
  sleutel, aspect: naam, toetst: "", oordeel, zin: "In orde.", door_jurist: oordeel === "niet_beoordeelbaar",
  items: [], informatie: [], ...extra,
});

beforeEach(() => { api.werkgebiedToets.mockReset(); });
afterEach(() => cleanup());

describe("toets", () => {
  it("toont de samenvatting, en per aspect het oordeel; een tekort klapt open met een link", async () => {
    api.werkgebiedToets.mockResolvedValue({
      schema: "toets-v1", werkgebied_id: "wg1", werkgebied: "x", revisie: 3, op: "", zonder_bron: 0,
      samenvatting: { voldoende: 1, tekort: 1, niet_beoordeelbaar: 1, niet_van_toepassing: 0,
        tekst: "1 voldoende, 1 tekort, 1 door de jurist", toelichting: "De toets telt alleen wat de code kan zien." },
      aspecten: [
        aspect("bronintegriteit", "Bronintegriteit", "voldoende"),
        aspect("grammatica", "Grammatica", "niet_beoordeelbaar", { zin: "Beoordeelt de jurist." }),
        aspect("begrippen", "Begrippen", "tekort", { zin: "1 item vraagt aandacht.",
          items: [{ label: "termijn", punten: ["Nog geen definitie."], object: { soort: "begrip", id: "b1" } }],
          informatie: ["0 van 1 geaccordeerd."] }),
      ],
    });
    const { container } = render(h(Toets, { werkgebiedId: "wg1" }));
    expect(await screen.findByText("1 voldoende, 1 tekort, 1 door de jurist.")).toBeTruthy();
    expect(api.werkgebiedToets).toHaveBeenCalledWith("wg1");
    expect(screen.getByText("door de jurist")).toBeTruthy();
    const tekort = container.querySelector("[data-toets-aspect=begrippen]")!;
    expect(tekort.getAttribute("data-oordeel")).toBe("tekort");
    expect(tekort.querySelector("details")?.hasAttribute("open")).toBe(true);
    expect(screen.getByRole("link", { name: "termijn" }).getAttribute("href")).toContain("/begrippen/b1");
    expect(screen.getByText("Nog geen definitie.")).toBeTruthy();
    expect(screen.getByText("0 van 1 geaccordeerd.")).toBeTruthy();
    // Lex start hier niet.
    expect(screen.queryByText(/Vraag Lex|Bespreek met Lex/)).toBeNull();
  });

  it("zegt het als de toets niet laadt", async () => {
    api.werkgebiedToets.mockRejectedValue(new Error(""));
    render(h(Toets, { werkgebiedId: "wg1" }));
    expect(await screen.findByText("De toets kon niet worden geladen.")).toBeTruthy();
  });
});
