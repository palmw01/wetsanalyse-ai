// @vitest-environment happy-dom
//
// Behouden op beleid (plan contenttoets-bronnen, T1): bij "niet in de bron" houdt de redacteur de bewering aan en noemt
// hij de gepubliceerde regeling; dat maakt een kennisvoorstel. Alleen met de proefvlag documenten, alleen bij die
// bevinding, en zolang het voorstel open is ligt het besluit vast.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ContenttoetsBlok, Toetsbesluit } from "@/lib/contenttoets";
import type { Kennisvoorstel } from "@/lib/kennisvoorstel";

const api = vi.hoisted(() => ({
  haalToetsbesluiten: vi.fn(), zetToetsbesluit: vi.fn(), lijstMijnKennisvoorstellen: vi.fn(), dienKennisvoorstelIn: vi.fn(),
  trekKennisvoorstelTerug: vi.fn(),
}));
const stand = vi.hoisted(() => ({ documentStand: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));
vi.mock("@/lib/useBijlagen", async (orig) => ({ ...(await orig<typeof import("@/lib/useBijlagen")>()), ...stand }));

import { ContenttoetsPaneel } from "./ContenttoetsPaneel";

const toets = {
  soort: "contenttoets", door: "lex", content: "Uw schuld is niet hoger dan € 90.000. U betaalt in 12 maanden.",
  peildatum: "2026-12-01", getoetst_tegen: [], voor_redacteur: [], niet_getoetst: [], ontbreekt: [],
  bevindingen: [
    { nr: 1, citaat: "niet hoger dan € 90.000", begin: 12, eind: 36, oordeel: "niet_in_de_bron", criterium: "", bronnen: [],
      toelichting: "", twijfel: "", voorstel: "Waar komt € 90.000 vandaan?" },
    { nr: 2, citaat: "in 12 maanden", begin: 47, eind: 60, oordeel: "juist", criterium: "", bronnen: [], toelichting: "",
      twijfel: "", voorstel: "" },
  ],
} as unknown as ContenttoetsBlok;

const voorstel = (over: Partial<Kennisvoorstel> = {}): Kennisvoorstel => ({
  id: "v1", bronsoort: "regeling", status: "ingediend", titel: "Leidraad Invordering 2008 (BWBR0024096)",
  gegevens: { bwb_id: "BWBR0024096" }, besluit: null, ingediend_door: "ada", ingediend_op: "2026-12-04T10:00:00Z",
  bijgewerkt_op: "2026-12-04T10:00:00Z", indieners: ["ada"], aantal_toetsen: 1,
  herkomst: [{ gesprek_id: "g1", run_id: "r1", nr: 1, citaat: "niet hoger dan € 90.000", oordeel: "niet_in_de_bron",
    peildatum: "2026-12-01", toelichting: "", door: "ada", op: "2026-12-04T10:00:00Z" }],
  ...over,
});

let besluiten: Toetsbesluit[];
let voorstellen: Kennisvoorstel[];
beforeEach(() => {
  for (const f of [...Object.values(api), ...Object.values(stand)]) f.mockReset();
  besluiten = [];
  voorstellen = [];
  stand.documentStand.mockResolvedValue({ aan: true, beleid: null });
  api.haalToetsbesluiten.mockImplementation(async () => besluiten);
  api.lijstMijnKennisvoorstellen.mockImplementation(async () => voorstellen);
  api.dienKennisvoorstelIn.mockImplementation(async () => {
    voorstellen = [voorstel()];
    besluiten = [{ nr: 1, oordeel: "behouden", voorstel: null, tekst: "", reden: "", door: "ada", op: "", voorstel_id: "v1" }];
    return voorstellen[0];
  });
  api.trekKennisvoorstelTerug.mockImplementation(async () => { voorstellen = []; besluiten = []; return voorstel({ status: "teruggetrokken" }); });
});
afterEach(() => cleanup());

const bericht = { gesprek_id: "g1", run_id: "r1" };
const beoordeling = (nr: number) => within(document.querySelector(`[data-toets-beoordeling="${nr}"]`) as HTMLElement);
async function vind(sel: string): Promise<HTMLElement> {
  return waitFor(() => {
    const el = document.querySelector(sel) as HTMLElement | null;
    expect(el).not.toBeNull();
    return el!;
  });
}
const behoudKnop = (nr: number) => document.querySelector(`[data-toets-beoordeling="${nr}"] [data-toets-oordeel="behouden"]`);

describe("behouden op beleid", () => {
  it("staat alleen bij niet in de bron, en alleen met de proefvlag", async () => {
    render(h(ContenttoetsPaneel, { toets, bericht }));
    await waitFor(() => expect(behoudKnop(1)).not.toBeNull());
    expect(behoudKnop(2)).toBeNull();
    cleanup();
    stand.documentStand.mockResolvedValue({ aan: false, beleid: null });
    render(h(ContenttoetsPaneel, { toets, bericht }));
    await waitFor(() => expect(api.haalToetsbesluiten).toHaveBeenCalled());
    expect(behoudKnop(1)).toBeNull();
  });

  it("toetst vooraf, vraagt de vrijgave, en dient dan in met de herkomst", async () => {
    render(h(ContenttoetsPaneel, { toets, bericht }));
    await waitFor(() => expect(behoudKnop(1)).not.toBeNull());
    fireEvent.click(behoudKnop(1)!);
    const indienen = document.querySelector("[data-behouden-indienen]") as HTMLButtonElement;
    expect(indienen.disabled).toBe(true);
    fireEvent.click(document.querySelector("[data-behouden-vrijgave]")!);
    fireEvent.click(indienen);
    expect(await screen.findByText(/Noem de regeling/)).toBeTruthy();
    fireEvent.change(document.querySelector("[data-behouden-link]")!, { target: { value: "1234" } });
    fireEvent.change(document.querySelector("[data-behouden-titel]")!, { target: { value: "" } });
    fireEvent.click(indienen);
    expect(await screen.findByText(/Een link begint met https/)).toBeTruthy();
    fireEvent.change(document.querySelector("[data-behouden-link]")!, { target: { value: "bwbr0024096" } });
    fireEvent.change(document.querySelector("[data-behouden-toelichting]")!, { target: { value: "Art. 25.5" } });
    fireEvent.click(indienen);
    await waitFor(() => expect(api.dienKennisvoorstelIn).toHaveBeenCalledWith({
      herkomst: { gesprek_id: "g1", run_id: "r1", nr: 1 },
      bron: { soort: "regeling", bwb_id: "bwbr0024096", url: "", citeertitel: "" }, toelichting: "Art. 25.5", vrijgave: true,
    }));
    const stand1 = await vind('[data-voorstel-stand="ingediend"]');
    expect(stand1.textContent).toContain("voorgesteld voor de graaf");
    // Eens of oneens kan pas na terugtrekken.
    expect((beoordeling(1).getByText("Eens") as HTMLButtonElement).disabled).toBe(true);
    expect(beoordeling(1).getByText(/Behouden op beleid ·/)).toBeTruthy();
    fireEvent.click(document.querySelector("[data-voorstel-terugtrekken]")!);
    await waitFor(() => expect(document.querySelector("[data-voorstel-stand]")).toBeNull());
    expect(api.trekKennisvoorstelTerug).toHaveBeenCalledWith("v1");
    expect((beoordeling(1).getByText("Eens") as HTMLButtonElement).disabled).toBe(false);
  });

  it("een fout van de api staat in het formulier", async () => {
    api.dienKennisvoorstelIn.mockRejectedValue({ status: 409, message: "Bij deze bewering staat al een voorstel." });
    render(h(ContenttoetsPaneel, { toets, bericht }));
    await waitFor(() => expect(behoudKnop(1)).not.toBeNull());
    fireEvent.click(behoudKnop(1)!);
    fireEvent.change(document.querySelector("[data-behouden-titel]")!, { target: { value: "Leidraad Invordering 2008" } });
    fireEvent.click(document.querySelector("[data-behouden-vrijgave]")!);
    fireEvent.click(document.querySelector("[data-behouden-indienen]")!);
    expect(await screen.findByText(/niet ingediend|al een voorstel/)).toBeTruthy();
    fireEvent.click(beoordeling(1).getByText("Annuleren"));
    expect(document.querySelector("[data-behouden-formulier]")).toBeNull();
  });

  it("toont een besluit van de beheerder, en dan mag het oordeel weer anders", async () => {
    voorstellen = [voorstel({ status: "afgewezen", besluit: { besluit: "afgewezen", reden: "Geen vastgesteld beleid.", door: "bob", op: "2026-12-05T09:00:00Z" } })];
    besluiten = [{ nr: 1, oordeel: "behouden", voorstel: null, tekst: "", reden: "", door: "ada", op: "", voorstel_id: "v1" }];
    render(h(ContenttoetsPaneel, { toets, bericht }));
    const blok = await vind('[data-voorstel-stand="afgewezen"]');
    expect(blok.textContent).toContain("Geen vastgesteld beleid.");
    expect(document.querySelector("[data-voorstel-terugtrekken]")).toBeNull();
    expect((beoordeling(1).getByText("Eens") as HTMLButtonElement).disabled).toBe(false);
  });

  it("noemt een opgenomen regeling, en het oordeel van Lex blijft staan", async () => {
    voorstellen = [voorstel({ status: "opgenomen", besluit: { besluit: "opgenomen", waar: "graaf", link: "https://x/pull/1", reden: "", door: "bob", op: "2026-12-05T09:00:00Z" } })];
    besluiten = [{ nr: 1, oordeel: "behouden", voorstel: null, tekst: "", reden: "", door: "ada", op: "", voorstel_id: "v1" }];
    render(h(ContenttoetsPaneel, { toets, bericht }));
    const blok = await vind('[data-voorstel-stand="opgenomen"]');
    expect(blok.textContent).toContain("opgenomen in de graaf");
    expect(blok.textContent).toContain("Het oordeel van Lex blijft staan");
  });
});
