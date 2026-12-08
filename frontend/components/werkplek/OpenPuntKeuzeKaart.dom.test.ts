// @vitest-environment happy-dom
//
// De keuzekaart in het gesprek (plan methode-gaten fase 4a): de open punten die Lex voorlegt, met dezelfde rij als op de
// regelkaart. Lex kiest niets: het besluit gaat met de sessie van de jurist naar `besluitOpenPunt`, en daarna laadt de
// kaart de stand van nu.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Keuzekaart } from "@/lib/keuzekaart";
import type { OpenPunt } from "@/lib/openPunten";

const api = vi.hoisted(() => ({
  lijstOpenPunten: vi.fn(), besluitOpenPunt: vi.fn(), maakOpenPunt: vi.fn(), omhangOpenPunt: vi.fn(), haalRegel: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { OpenPuntKeuzeKaart } from "./OpenPuntKeuzeKaart";

const punt = (id: string, over: Partial<OpenPunt> = {}): OpenPunt => ({
  id, werkgebied_id: "wg1", status: "open", revisie: 3, soort: "interpretatiekeuze", soort_naam: "interpretatiekeuze",
  keuze: null, herkomst: "lex", ...over,
  inhoud: { soort: "interpretatiekeuze", vraag: `Vraag ${id}`, toelichting: "", hangt_aan: [{ soort: "regel", id: "r1", geval: "" }],
    lezingen: [{ label: "A", omschrijving: "De dag telt mee", grondslag: [{ soort: "markering", id: "e1", label: "art. 9 lid 1" }] },
               { label: "B", omschrijving: "De dag telt niet mee", grondslag: [] }],
    te_toetsen: [] },
} as OpenPunt);

const kaart: Keuzekaart = { werkgebied_id: "wg1", werkgebied_naam: "Termijnen", regel: { id: "r1", naam: "R4 Vervaldag" },
  punten: [{ id: "p1", soort: "interpretatiekeuze", soort_naam: "interpretatiekeuze", vraag: "Vraag p1" }], open: 1 };

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset().mockResolvedValue({});
});
afterEach(() => cleanup());

describe("de keuzekaart", () => {
  it("toont per punt de lezingen met hun grondslag, live uit de api, alleen de punten van de kaart", async () => {
    api.lijstOpenPunten.mockResolvedValue([punt("p1"), punt("p9")]);
    render(h(OpenPuntKeuzeKaart, { kaart }));
    expect(await screen.findByText("Vraag p1")).toBeTruthy();
    expect(screen.queryByText("Vraag p9")).toBeNull();
    expect(api.lijstOpenPunten).toHaveBeenCalledWith("wg1", { soort: "regel", id: "r1" }, { labels: false });
    expect(screen.getByText("Open punten bij R4 Vervaldag")).toBeTruthy();
    expect(screen.getByText("1 open")).toBeTruthy();
    const rij = within(document.querySelector('[data-open-punt="p1"]') as HTMLElement);
    expect(rij.getAllByText("Lezing A").length).toBeGreaterThan(0);
    fireEvent.click(rij.getByText("Waarop lezing A rust (1)"));
    expect(rij.getByText("art. 9 lid 1").getAttribute("href")).toContain("e1");
  });

  it("het besluit van de jurist gaat naar besluitOpenPunt, daarna de stand van nu", async () => {
    api.lijstOpenPunten.mockResolvedValueOnce([punt("p1")])
      .mockResolvedValue([punt("p1", { status: "gekozen", keuze: { gekozen: "B", motivering: "Volgt uit lid 2.", methode: "grammaticaal", door: "ada", op: null } })]);
    render(h(OpenPuntKeuzeKaart, { kaart }));
    const besluit = within(await screen.findByText("Besluit vastleggen").then((b) => b.closest("fieldset") as HTMLElement));
    fireEvent.click(besluit.getAllByRole("radio")[1]);
    fireEvent.change(besluit.getByLabelText("Waarom deze lezing"), { target: { value: "Volgt uit lid 2." } });
    fireEvent.change(besluit.getByLabelText("Methode van de interpretatie"), { target: { value: "grammaticaal" } });
    fireEvent.click(besluit.getByText("Besluit vastleggen"));
    await waitFor(() => expect(api.besluitOpenPunt).toHaveBeenCalledWith("wg1", "p1", 3,
      { gekozen: "B", motivering: "Volgt uit lid 2.", methode: "grammaticaal", uitkomst: null }));
    expect(await screen.findByText("alles besloten")).toBeTruthy();
    expect(api.lijstOpenPunten).toHaveBeenCalledTimes(2);
  });

  it("zonder regel alle punten met waar ze aan hangen; een laadfout zegt het met opnieuw proberen", async () => {
    api.lijstOpenPunten.mockRejectedValueOnce(new Error("")).mockResolvedValue([punt("p1")]);
    render(h(OpenPuntKeuzeKaart, { kaart: { ...kaart, regel: null } }));
    expect(await screen.findByText("De open punten kon niet worden geladen.")).toBeTruthy();
    expect(api.lijstOpenPunten).toHaveBeenCalledWith("wg1", null, { labels: true });
    fireEvent.click(screen.getByText("Opnieuw proberen"));
    expect(await screen.findByText("Vraag p1")).toBeTruthy();
    expect(screen.getByText("Open punten")).toBeTruthy();
  });

  it("een punt dat er niet meer is: de kaart zegt het", async () => {
    api.lijstOpenPunten.mockResolvedValue([]);
    render(h(OpenPuntKeuzeKaart, { kaart }));
    expect(await screen.findByText("Deze punten staan er niet meer.")).toBeTruthy();
  });
});
