// @vitest-environment happy-dom
//
// De validatiegevallen bij de afleidingsregels (G16, stap 1): per regel of begrip de beoordeelde voorbeelden.
import { cleanup, render, screen } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ haalValidatiegevallen: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { Validatiegevallen } from "./Validatiegevallen";

const geval = { soort: "regel", id: "r1", naam: "bepalen termijn", status: "geaccordeerd", goedgekeurd: true, nr: 1, geval: "1",
  invoer: "drie termijnen", waarden: [], uitkomst: "300 euro", oordeel: "juist", beoordeeld_door: "ada", reden: "" };

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset().mockResolvedValue(undefined);
});
afterEach(() => cleanup());

describe("validatiegevallen", () => {
  it("toont de gevallen per regel met het oordeel, zonder export", async () => {
    api.haalValidatiegevallen.mockResolvedValue({ schema: "validatiegevallen-v1", werkgebied_id: "wg1", werkgebied: "x", op: "",
      telling: { totaal: 1, goedgekeurd: 1 }, gevallen: [geval] });
    render(h(Validatiegevallen, { werkgebiedId: "wg1" }));
    expect(await screen.findByText("Voorbeeld 1 (geval 1): drie termijnen → 300 euro")).toBeTruthy();
    expect(screen.getByText("Regel bepalen termijn")).toBeTruthy();
    expect(screen.getByText("Juist")).toBeTruthy();
    expect(screen.getByText(/1 geval hoort bij iets dat geaccordeerd is/)).toBeTruthy();
    expect(screen.queryByLabelText("Exporteren")).toBeNull();
  });

  it("zonder gevallen een lege stand; een laadfout zegt het", async () => {
    api.haalValidatiegevallen.mockResolvedValue({ schema: "", werkgebied_id: "wg1", werkgebied: "", op: "",
      telling: { totaal: 0, goedgekeurd: 0 }, gevallen: [] });
    render(h(Validatiegevallen, { werkgebiedId: "wg1" }));
    expect(await screen.findByText(/Nog geen beoordeelde voorbeelden/)).toBeTruthy();
    expect(screen.queryByLabelText("Exporteren")).toBeNull();
    cleanup();
    api.haalValidatiegevallen.mockRejectedValue(new Error(""));
    render(h(Validatiegevallen, { werkgebiedId: "wg1" }));
    expect(await screen.findByText("Het overzicht van de validatiegevallen kon niet worden geladen.")).toBeTruthy();
  });
});
