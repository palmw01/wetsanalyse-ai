// @vitest-environment happy-dom
//
// Aanpassingen › Agents: de agentprofielen met hun connectors, sjablonen en model, de stappen zonder profiel, en het
// tweede niveau met wat een profiel gebruikt (als subagent: rondes, budget en skills) en zijn opdracht.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Onderdeel } from "@/lib/catalogus";

const nav = vi.hoisted(() => ({ params: new URLSearchParams() }));
vi.mock("next/navigation", () => ({ useSearchParams: () => nav.params, useRouter: () => ({ push: vi.fn() }) }));
const sessie = vi.hoisted(() => ({ data: { user: { role: "analist", userid: "ada" } } }));
vi.mock("next-auth/react", () => ({ useSession: () => ({ data: sessie.data }) }));
const venster = vi.hoisted(() => ({ zetLijstStand: vi.fn(), kiesInstellingenTab: vi.fn() }));
vi.mock("@/lib/instellingenVenster", async (orig) => ({ ...(await orig<typeof import("@/lib/instellingenVenster")>()), ...venster }));
const api = vi.hoisted(() => ({
  haalCatalogus: vi.fn(), haalOnderdeel: vi.fn(), haalWerkplaatsStand: vi.fn(), haalConcepten: vi.fn(), haalModelkeuzes: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { AgentsPanel } from "./AgentsPanel";

const onderdeel = (id: string, over: Partial<Onderdeel> = {}): Onderdeel => ({
  id, soort: id.split("/")[0], label: id.split("/")[1], doel: "", model: "agent", herkomst: { bron: "repo", licentie: "repo", letterlijk: false },
  bestand: [], versie: "2", ingang: [], context: "", tools: [], uitvoer: "", twijfel: "", tests: [], hangt_af_van: [], straat: null,
  bewerkbaar: [], laag: null, stappen: [], concept: "agent", deel_van: null, aan: true, ...over,
} as unknown as Onderdeel);
const bronnenzoeker = onderdeel("agentprofiel/bronnenzoeker", {
  label: "Bronnenzoeker", doel: "Zoekt bronnen", uitvoer: "Een rapport", twijfel: "Vraagt het de jurist",
  hangt_af_van: ["connector/kamerstukken", "sjabloon/rapport", "sjabloon/lijst", "methode/wetsanalyse", "rol/duiding"],
});
const catalogus = { soorten: [], onderdelen: [
  bronnenzoeker,
  onderdeel("agentprofiel/antwoord", { label: "Antwoordagent", doel: "Beantwoordt", aan: false }),
  onderdeel("connector/kamerstukken", { label: "Kamerstukken" }),
  onderdeel("sjabloon/rapport", { label: "Rapport" }),
  onderdeel("methode/wetsanalyse", { label: "Wetsanalyse" }),
] };
const sleutels = [
  { sleutel: "agent:bronnenzoeker", soort: "agent", label: "Bronnenzoeker", groep: "", beschrijving: "" },
  { sleutel: "stap:router", soort: "stap", label: "Router", groep: "", beschrijving: "Kiest de route" },
];

beforeEach(() => {
  for (const f of [...Object.values(api), ...Object.values(venster)]) f.mockReset();
  nav.params = new URLSearchParams();
  api.haalCatalogus.mockResolvedValue(catalogus);
  api.haalWerkplaatsStand.mockResolvedValue({ aan: false });
  api.haalModelkeuzes.mockResolvedValue({ standaard: null, keuzes: { "agent:bronnenzoeker": { profiel: "basis", model: "sonnet", bron: "keuze" } }, sleutels });
});
afterEach(() => cleanup());

describe("de lijst", () => {
  it("per profiel het doel en wat het gebruikt, met het model; de stappen zonder profiel apart", async () => {
    render(h(AgentsPanel));
    const rij = within(await waitFor(() => {
      const el = document.querySelector('[data-onderdeel="agentprofiel/bronnenzoeker"]') as HTMLElement;
      expect(el).toBeTruthy();
      return el;
    }));
    expect(rij.getByText("Zoekt bronnen · 1 connector · 2 sjablonen")).toBeTruthy();
    expect(await rij.findByText("Model: basis (sonnet)")).toBeTruthy();
    expect(within(document.querySelector('[data-onderdeel="agentprofiel/antwoord"]') as HTMLElement).getByText("hier uit")).toBeTruthy();
    expect(screen.getByText("Stappen zonder agentprofiel")).toBeTruthy();
    expect(within(document.querySelector('[data-stap="stap:router"]') as HTMLElement).getByText("Model: het model van de omgeving")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Open Bronnenzoeker"));
    expect(venster.zetLijstStand).toHaveBeenCalledWith({ onderdeel: "agentprofiel/bronnenzoeker" });
  });
});

describe("het tweede niveau", () => {
  it("een subagent met grenzen, skills, methode en rol, connectors en sjablonen, en de opdracht", async () => {
    nav.params = new URLSearchParams({ onderdeel: "agentprofiel/bronnenzoeker" });
    api.haalOnderdeel.mockResolvedValue({ ...bronnenzoeker, gebruikt_door: [],
      inhoud: { kiesbaar: true, max_rondes: 6, budget: 40000, skills: ["wetsanalyse"], systeemtekst: "Zoek de bronnen bij een deelvraag." } });
    render(h(AgentsPanel));
    expect(await screen.findByText("als subagent: de centrale agent kiest het op zijn beschrijving")).toBeTruthy();
    expect(screen.getByText("hoogstens 6 rondes, ongeveer 40.000 tokens")).toBeTruthy();
    expect(screen.getByText("Kamerstukken")).toBeTruthy();
    expect(screen.getByText("Rapport, lijst")).toBeTruthy();
    expect(screen.getByText("Een rapport")).toBeTruthy();
    expect(screen.getByText("Vraagt het de jurist")).toBeTruthy();
    fireEvent.click(screen.getByText("Wetsanalyse"));
    expect(venster.kiesInstellingenTab).toHaveBeenCalledWith("methodes", { onderdeel: "methode/wetsanalyse" });
    fireEvent.click(screen.getByText("duiding"));
    expect(venster.kiesInstellingenTab).toHaveBeenLastCalledWith("methodes", { onderdeel: "rol/duiding" });
    fireEvent.click(screen.getByText("Lezen"));
    expect(screen.getByText("Zoek de bronnen bij een deelvraag.")).toBeTruthy();
  });

  it("een profiel dat geen subagent is, zonder methode, connectors of sjablonen", async () => {
    nav.params = new URLSearchParams({ onderdeel: "agentprofiel/antwoord" });
    api.haalOnderdeel.mockResolvedValue({ ...catalogus.onderdelen[1], gebruikt_door: [], inhoud: { kiesbaar: false, skills: [] } });
    render(h(AgentsPanel));
    expect(await screen.findByText("niet als subagent: de centrale agent of een route in code zet het in")).toBeTruthy();
    expect(screen.getByText("geen: antwoordt in vrije tekst")).toBeTruthy();
    expect(screen.getAllByText("geen").length).toBeGreaterThanOrEqual(2);
  });
});
