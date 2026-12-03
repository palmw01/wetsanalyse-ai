// @vitest-environment happy-dom
//
// Aanpassingen › Methodes: de methode-skills uit de catalogus met hun rollen, het tweede niveau met de methodetekst per
// rol, en met de werkplaats aan *Bewerken* (een concept van de versie die draait) en *Voeg toe*.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Onderdeel } from "@/lib/catalogus";

const nav = vi.hoisted(() => ({ params: new URLSearchParams(), push: vi.fn() }));
vi.mock("next/navigation", () => ({ useSearchParams: () => nav.params, useRouter: () => ({ push: nav.push }) }));
const sessie = vi.hoisted(() => ({ data: { user: { role: "analist", userid: "ada" } } }));
vi.mock("next-auth/react", () => ({ useSession: () => ({ data: sessie.data }) }));
const venster = vi.hoisted(() => ({ zetLijstStand: vi.fn() }));
vi.mock("@/lib/instellingenVenster", async (orig) => ({ ...(await orig<typeof import("@/lib/instellingenVenster")>()), ...venster }));
const api = vi.hoisted(() => ({
  haalCatalogus: vi.fn(), haalOnderdeel: vi.fn(), haalWerkplaatsStand: vi.fn(), haalConcepten: vi.fn(), maakConcept: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { MethodesPanel } from "./MethodesPanel";

const onderdeel = (id: string, over: Partial<Onderdeel> = {}): Onderdeel => ({
  id, soort: id.split("/")[0], label: id.split("/")[1], doel: "", model: "geen", herkomst: { bron: "BZK", licentie: "W3C", letterlijk: true },
  bestand: [], versie: "4.0", ingang: [], context: "", tools: [], uitvoer: "", twijfel: "", tests: [], hangt_af_van: [], straat: null,
  bewerkbaar: [], laag: null, stappen: [], concept: "methode", deel_van: null, aan: true, ...over,
} as unknown as Onderdeel);
const catalogus = { soorten: [], onderdelen: [
  onderdeel("methode/wetsanalyse", { label: "Wetsanalyse", doel: "De methode met het JAS" }),
  onderdeel("methode/wetsuitvoering", { label: "Wetsuitvoering", doel: "JRM 2", aan: false }),
  onderdeel("rol/annotatie", { deel_van: "methode/wetsanalyse", ingang: ["annoteren"] }),
  onderdeel("rol/duiding", { deel_van: "methode/wetsanalyse" }),
] };
const uit = { aan: false, mag_maken: false, beheerder: false, image: { bekend: false, revisie: "", gemeld_op: "" },
  grenzen: { bestanden: 0, tekens_per_bestand: 0, tekens: 0, versies: 0, onderdelen: 0 } };

beforeEach(() => {
  for (const f of [...Object.values(api), ...Object.values(venster), nav.push]) f.mockReset();
  nav.params = new URLSearchParams();
  api.haalCatalogus.mockResolvedValue(catalogus);
  api.haalWerkplaatsStand.mockResolvedValue(uit);
  api.haalConcepten.mockResolvedValue([]);
});
afterEach(() => cleanup());

const rij = (id: string) => within(document.querySelector(`[data-onderdeel="${id}"]`) as HTMLElement);

describe("de lijst", () => {
  it("noemt per methode haar doel en rollen; een methode die hier uit staat zegt het", async () => {
    render(h(MethodesPanel));
    await waitFor(() => expect(rij("methode/wetsanalyse").getByText("De methode met het JAS · 2 rollen")).toBeTruthy());
    expect(rij("methode/wetsuitvoering").getByText("JRM 2 · nog aan geen rol gekoppeld")).toBeTruthy();
    expect(rij("methode/wetsuitvoering").getByText("hier uit")).toBeTruthy();
    expect(screen.queryByText("Voeg toe")).toBeNull();
    fireEvent.click(screen.getByLabelText("Open Wetsanalyse"));
    expect(venster.zetLijstStand).toHaveBeenCalledWith({ onderdeel: "methode/wetsanalyse" });
  });

  it("een storing in de catalogus zegt het", async () => {
    api.haalCatalogus.mockRejectedValue(new Error(""));
    render(h(MethodesPanel));
    expect(await screen.findByText("Wat Lex gebruikt kon niet worden geladen.")).toBeTruthy();
  });
});

describe("het tweede niveau", () => {
  it("de rollen met hun methodetekst, en de herkomst", async () => {
    nav.params = new URLSearchParams({ onderdeel: "methode/wetsanalyse" });
    api.haalOnderdeel.mockImplementation(async (soort: string, naam: string) => soort === "rol"
      ? { ...onderdeel(`rol/${naam}`), inhoud: { secties: [{ id: "markeren", tekst: "Markeer elk fragment.", bronnen: ["H2-JAS.md"] }] }, gebruikt_door: [] }
      : { ...catalogus.onderdelen[0], inhoud: {}, gebruikt_door: [] });
    render(h(MethodesPanel));
    expect(await screen.findByText("voor annoteren")).toBeTruthy();
    expect(screen.getByText("letterlijk uit de bron, met de licentietekst erbij")).toBeTruthy();
    const annotatie = within(document.querySelector('[data-rol="annotatie"]') as HTMLElement);
    fireEvent.click(annotatie.getByText("Methodetekst"));
    expect(await annotatie.findByText("Markeer elk fragment.")).toBeTruthy();
    expect(annotatie.getByText(/bronnen H2-JAS\.md/)).toBeTruthy();
    fireEvent.click(annotatie.getByText("Inklappen"));
    expect(annotatie.queryByText("Markeer elk fragment.")).toBeNull();
  });

  it("een oude link naar een rol opent haar methode met die rol open; zonder rollen een uitleg", async () => {
    nav.params = new URLSearchParams({ onderdeel: "rol/duiding" });
    api.haalOnderdeel.mockImplementation(async (soort: string) => soort === "rol"
      ? Promise.reject({ status: 404, detail: "Rol onbekend." })
      : { ...catalogus.onderdelen[0], inhoud: {}, gebruikt_door: [] });
    render(h(MethodesPanel));
    expect(await screen.findByText("Rol onbekend.")).toBeTruthy();
    cleanup();
    nav.params = new URLSearchParams({ onderdeel: "methode/wetsuitvoering" });
    api.haalOnderdeel.mockResolvedValue({ ...catalogus.onderdelen[1], inhoud: {}, gebruikt_door: [] });
    render(h(MethodesPanel));
    expect(await screen.findByText("Deze methode is nog aan geen rol van Lex gekoppeld.")).toBeTruthy();
  });
});

describe("met de werkplaats aan", () => {
  beforeEach(() => api.haalWerkplaatsStand.mockResolvedValue({ ...uit, aan: true, mag_maken: true }));

  it("*Bewerken* maakt een concept van de versie die draait en opent het", async () => {
    nav.params = new URLSearchParams({ onderdeel: "methode/wetsanalyse" });
    api.haalOnderdeel.mockResolvedValue({ ...catalogus.onderdelen[0], inhoud: {}, gebruikt_door: [] });
    api.maakConcept.mockRejectedValueOnce({ status: 403, detail: "Geen recht." }).mockResolvedValue({ id: "k1" });
    render(h(MethodesPanel));
    fireEvent.click(await screen.findByText("Bewerken"));
    expect(await screen.findByText("Geen recht.")).toBeTruthy();
    fireEvent.click(screen.getByText("Bewerken"));
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/aanpassingen/concepten/k1"));
    expect(api.maakConcept).toHaveBeenCalledWith({ soort: "skill", naam: "wetsanalyse", uit_image: true });
  });

  it("met een eigen concept opent de knop dat; de concepten staan in een eigen segment", async () => {
    nav.params = new URLSearchParams({ onderdeel: "methode/wetsanalyse" });
    api.haalOnderdeel.mockResolvedValue({ ...catalogus.onderdelen[0], inhoud: {}, gebruikt_door: [] });
    api.haalConcepten.mockResolvedValue([{ id: "k2", soort: "skill", naam: "wetsanalyse", eigenaar: "ada", stand: "concept", laatste: { nummer: 2 } }]);
    render(h(MethodesPanel));
    expect((await screen.findByText("Open mijn concept")).getAttribute("href")).toBe("/aanpassingen/concepten/k2");
  });
});
