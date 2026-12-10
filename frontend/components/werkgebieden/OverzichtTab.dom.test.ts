// @vitest-environment happy-dom
//
// De analyseopdracht op het overzicht: de gedeelde Regels (één labelkolom, ook voor de startactiviteiten eronder), een
// gevuld veld met zijn waarde en een leeg veld als "Nog niet ingevuld.".
import { cleanup, render, screen } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

const project = vi.hoisted(() => ({ waarde: {} as Record<string, unknown> }));
vi.mock("@/components/werkgebieden/WerkgebiedProject", () => ({ useWerkgebied: () => project.waarde }));
vi.mock("@/components/werkgebieden/ProjectKop", () => ({ ProjectKop: () => null }));
vi.mock("@/components/werkgebieden/StartActiviteiten", () => ({ StartActiviteiten: () => null }));
vi.mock("@/lib/useBronselectieStand", () => ({ useBronselectieStand: () => null }));

import { OverzichtTab } from "./OverzichtTab";

afterEach(() => cleanup());

describe("analyseopdracht op het overzicht", () => {
  it("de velden staan als Regel; een leeg veld zegt dat", () => {
    project.waarde = {
      wg: { id: "wg1", revisie: 1, analysevraag: "Hoe werkt het?", praktijkvoorbeeld: "Een houder krijgt een aanslag.",
        afbakening: "", gebeurtenis: "", deelvragen: [], bronnen: [], regelingen: [] },
      stand: {},
    };
    render(h(OverzichtTab));
    const kaart = document.querySelector('[data-kaart="analyseopdracht"]') as HTMLElement;
    expect(kaart.querySelector("dl.regels")).toBeTruthy();
    const rij = kaart.querySelector('[data-dossier-veld="praktijkvoorbeeld"]') as HTMLElement;
    expect(rij.classList.contains("regel")).toBe(true);
    expect(rij.textContent).toContain("Een houder krijgt een aanslag.");
    expect(kaart.querySelector('[data-dossier-veld="afbakening"]')?.textContent).toContain("Nog niet ingevuld.");
    expect(screen.getByText("Hoe werkt het?")).toBeTruthy();
  });
});
