// @vitest-environment happy-dom
//
// Mijn voorstellen (plan contenttoets-bronnen, T2): de stand van elk voorstel, het besluit van de beheerder, en
// terugtrekken zolang het open is.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Kennisvoorstel } from "@/lib/kennisvoorstel";

const api = vi.hoisted(() => ({ lijstMijnKennisvoorstellen: vi.fn(), trekKennisvoorstelTerug: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { MijnVoorstellen } from "./MijnVoorstellen";

const voorstel = (over: Partial<Kennisvoorstel> = {}): Kennisvoorstel => ({
  id: "v1", bronsoort: "document", status: "ingediend", titel: "Werkinstructie uitstel",
  gegevens: { kennis: { soort: "beleid", versie: "3", datum: "2026-03-12", geldig_tot: "", vaststeller: "MT" } },
  besluit: null, ingediend_door: "ada", ingediend_op: "2026-12-04T10:00:00Z", bijgewerkt_op: "2026-12-04T10:00:00Z",
  indieners: ["ada"], aantal_toetsen: 2, herkomst: [], ...over,
});

beforeEach(() => { for (const f of Object.values(api)) f.mockReset(); });
afterEach(() => cleanup());

describe("mijn voorstellen", () => {
  it("toont de stand, het besluit, en trekt een open voorstel terug", async () => {
    api.lijstMijnKennisvoorstellen.mockResolvedValueOnce([voorstel(), voorstel({ id: "v2", bronsoort: "regeling",
      titel: "Leidraad", status: "afgewezen", besluit: { besluit: "afgewezen", reden: "geen beleid", door: "bob", op: "2026-12-05T09:00:00Z" } })])
      .mockResolvedValueOnce([]);
    api.trekKennisvoorstelTerug.mockResolvedValue(voorstel({ status: "teruggetrokken" }));
    render(h(MijnVoorstellen));
    await screen.findByText("Werkinstructie uitstel");
    const rij = document.querySelector('[data-mijn-voorstel="v1"]') as HTMLElement;
    expect(rij.textContent).toContain("Beleid · versie 3");
    expect(rij.textContent).toContain("2 toetsen");
    const af = document.querySelector('[data-mijn-voorstel="v2"]') as HTMLElement;
    expect(af.textContent).toContain("“geen beleid”");
    expect(af.querySelector("[data-mijn-voorstel-terug]")).toBeNull();
    fireEvent.click(rij.querySelector("[data-mijn-voorstel-terug]")!);
    await waitFor(() => expect(api.trekKennisvoorstelTerug).toHaveBeenCalledWith("v1"));
    expect(await screen.findByText(/nog geen bron voor/)).toBeTruthy();
  });

  it("een fout bij terugtrekken staat bij de rij; een laadfout met opnieuw proberen", async () => {
    api.lijstMijnKennisvoorstellen.mockResolvedValueOnce([voorstel()]);
    api.trekKennisvoorstelTerug.mockRejectedValue({ status: 409, message: "Over dit voorstel is al besloten." });
    render(h(MijnVoorstellen));
    await screen.findByText("Werkinstructie uitstel");
    fireEvent.click(document.querySelector("[data-mijn-voorstel-terug]")!);
    expect(await screen.findByText(/al besloten|niet teruggetrokken/)).toBeTruthy();
    cleanup();
    api.lijstMijnKennisvoorstellen.mockRejectedValueOnce(new Error("weg"));
    render(h(MijnVoorstellen));
    expect(await screen.findByText(/niet worden geladen/)).toBeTruthy();
  });
});
