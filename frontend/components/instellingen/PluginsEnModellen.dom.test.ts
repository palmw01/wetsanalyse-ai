// @vitest-environment happy-dom
//
// Aanpassingen › Plugins (een beheerder biedt een plugin aan, een analist ziet wat aangeboden is) en de modelkeuzes van
// de tab Agents (een beheerder met 2FA kiest een profiel per sleutel, anders staat het model er als tekst).
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Overzicht, Stand } from "@/lib/modelkeuzes";

vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams() }));
const sessie = vi.hoisted(() => ({ data: { user: { role: "analist" } } }));
vi.mock("next-auth/react", () => ({ useSession: () => ({ data: sessie.data }) }));
const venster = vi.hoisted(() => ({ kiesInstellingenTab: vi.fn(), zetLijstStand: vi.fn() }));
vi.mock("@/lib/instellingenVenster", async (orig) => ({ ...(await orig<typeof import("@/lib/instellingenVenster")>()), ...venster }));
const api = vi.hoisted(() => ({
  getAccount: vi.fn(),
  listPlugins: vi.fn(),
  haalPlugins: vi.fn(),
  zetPlugin: vi.fn(),
  haalModelkeuzes: vi.fn(),
  haalModelkeuzesBeheer: vi.fn(),
  zetModelkeuze: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { ModelKeuzeMelding, ModelKeuzeVeld, ModelkeuzesMelding, WaarschuwingLabel, useModelkeuzes } from "./ModelKeuze";
import { PluginsPanel } from "./PluginsPanel";

const plugin = { naam: "contenttoets", label: "Contenttoets", beschrijving: "Toetst content", commando: "contenttoets" };

beforeEach(() => {
  for (const f of [...Object.values(api), ...Object.values(venster)]) f.mockReset();
  sessie.data = { user: { role: "analist" } };
  api.getAccount.mockResolvedValue({ tfa_nodig: false });
});
afterEach(() => cleanup());

const rij = () => within(document.querySelector('[data-plugin-rij="contenttoets"]') as HTMLElement);

describe("plugins", () => {
  it("een analist ziet wat aangeboden is; een rij opent de skill onder Methodes", async () => {
    api.haalPlugins.mockResolvedValue([plugin]);
    render(h(PluginsPanel));
    await waitFor(() => expect(rij().getByText("Aangeboden")).toBeTruthy());
    expect(rij().getByText("Toetst content · Commando /contenttoets")).toBeTruthy();
    expect(screen.queryByText("Uitzetten")).toBeNull();
    fireEvent.click(screen.getByLabelText("Open Contenttoets"));
    expect(venster.kiesInstellingenTab).toHaveBeenCalledWith("methodes", { onderdeel: "methode/contenttoets" });
  });

  it("zonder aanbod een eigen lege regel; een storing zegt het", async () => {
    api.haalPlugins.mockResolvedValue([]);
    render(h(PluginsPanel));
    expect(await screen.findByText("Er is nog geen plugin aangeboden.")).toBeTruthy();
    cleanup();
    api.haalPlugins.mockRejectedValue({ status: 503, detail: "api weg" });
    render(h(PluginsPanel));
    expect(await screen.findByText("api weg")).toBeTruthy();
  });

  describe("als beheerder", () => {
    beforeEach(() => { sessie.data = { user: { role: "beheerder" } }; });

    it("biedt een plugin aan en zet hem weer uit", async () => {
      api.listPlugins.mockResolvedValue([{ ...plugin, aan: false, door: "wpalm", bijgewerkt: "2026-11-30T10:00:00Z" }]);
      api.zetPlugin.mockImplementation(async (naam: string, aan: boolean) => ({ ...plugin, naam, aan, door: "wpalm", bijgewerkt: "" }));
      render(h(PluginsPanel));
      await waitFor(() => expect(rij().getByText(/Niet aangeboden door wpalm, /)).toBeTruthy());
      fireEvent.click(rij().getByText("Aanbieden"));
      await waitFor(() => expect(rij().getByText("Uitzetten")).toBeTruthy());
      expect(api.zetPlugin).toHaveBeenCalledWith("contenttoets", true);
      expect(rij().getByText(/Aangeboden door wpalm$/)).toBeTruthy();
    });

    it("een mislukte wissel zegt het; zonder 2FA geen knop maar de weg naar Beveiliging", async () => {
      api.listPlugins.mockResolvedValue([{ ...plugin, aan: true, door: "", bijgewerkt: "" }]);
      api.zetPlugin.mockRejectedValue({ status: 403, detail: "2FA nodig" });
      render(h(PluginsPanel));
      await waitFor(() => expect(rij().getByText("Uitzetten")).toBeTruthy());
      fireEvent.click(rij().getByText("Uitzetten"));
      expect(await screen.findByText("2FA nodig")).toBeTruthy();
      cleanup();
      api.getAccount.mockResolvedValue({ tfa_nodig: true });
      render(h(PluginsPanel));
      fireEvent.click(await screen.findByText("Naar Beveiliging"));
      expect(venster.kiesInstellingenTab).toHaveBeenCalledWith("beveiliging");
      expect(screen.queryByText("Uitzetten")).toBeNull();
    });

    it("zonder plugins een eigen lege regel", async () => {
      api.listPlugins.mockResolvedValue([]);
      render(h(PluginsPanel));
      expect(await screen.findByText("Er zijn nog geen plugins.")).toBeTruthy();
    });
  });
});

describe("modelkeuzes", () => {
  const sleutel = { sleutel: "agent:antwoord", soort: "agent" as const, label: "Antwoordagent", groep: "Agents", beschrijving: "" };
  /** De onderdelen zoals de tab Agents ze gebruikt, voor één sleutel. */
  function Tab() {
    const m = useModelkeuzes();
    return h("div", null,
      h(ModelkeuzesMelding, { m, onNaarBeveiliging: () => venster.kiesInstellingenTab("beveiliging") }),
      h(ModelKeuzeVeld, { m, sleutel: "agent:antwoord", label: "Antwoordagent" }),
      h(ModelKeuzeMelding, { m, sleutel: "agent:antwoord" }),
      h(WaarschuwingLabel, { m, sleutel: "agent:antwoord" }));
  }
  const overzicht = (over: Partial<Overzicht> = {}, keuze: Partial<Overzicht["keuzes"][number]> = {}): Overzicht => ({
    standaard: "basis", standaard_model: "sonnet", standaard_niet_bruikbaar: "",
    keuzes: [{ ...sleutel, waarschuwing: "", profiel: null, model: "", niet_bruikbaar: "", door: "", bijgewerkt: "", ...keuze }],
    profielen: { basis: { niet_bruikbaar: "", gebruikt_door: [] }, kapot: { niet_bruikbaar: "Geen API-key.", gebruikt_door: [] } },
    ...over,
  });

  it("wie niet kiest, leest het model als tekst", async () => {
    const stand: Stand = { standaard: null, keuzes: { "agent:antwoord": { profiel: "basis", model: "sonnet", bron: "standaard" } }, sleutels: [sleutel] };
    api.haalModelkeuzes.mockResolvedValue(stand);
    render(h(Tab));
    expect(await screen.findByText("Model: standaard (sonnet)")).toBeTruthy();
  });

  it("een beheerder kiest een profiel; een onbruikbaar profiel staat uit", async () => {
    sessie.data = { user: { role: "beheerder" } };
    api.haalModelkeuzesBeheer.mockResolvedValueOnce(overzicht()).mockResolvedValue(overzicht({}, { profiel: "basis", model: "sonnet" }));
    api.zetModelkeuze.mockResolvedValue(undefined);
    render(h(Tab));
    const lijst = await screen.findByLabelText("Model voor Antwoordagent") as HTMLSelectElement;
    expect(lijst.value).toBe("");
    expect((screen.getByText("kapot – niet bruikbaar") as HTMLOptionElement).disabled).toBe(true);
    expect(screen.getByText("Standaard (sonnet)")).toBeTruthy();
    fireEvent.change(lijst, { target: { value: "basis" } });
    await waitFor(() => expect(api.zetModelkeuze).toHaveBeenCalledWith("agent:antwoord", "basis"));
    await waitFor(() => expect((screen.getByLabelText("Model voor Antwoordagent") as HTMLSelectElement).value).toBe("basis"));
    fireEvent.change(screen.getByLabelText("Model voor Antwoordagent"), { target: { value: "" } });
    await waitFor(() => expect(api.zetModelkeuze).toHaveBeenLastCalledWith("agent:antwoord", null));
  });

  it("een gekozen profiel dat niet bruikbaar is, of met een waarschuwing, meldt dat", async () => {
    sessie.data = { user: { role: "beheerder" } };
    api.haalModelkeuzesBeheer.mockResolvedValue(overzicht({}, { profiel: "kapot", niet_bruikbaar: "Geen API-key." }));
    render(h(Tab));
    expect(await screen.findByText(/Het gekozen profiel kapot is niet bruikbaar: Geen API-key\./)).toBeTruthy();
    cleanup();
    api.haalModelkeuzesBeheer.mockResolvedValue(overzicht({}, { profiel: "basis", waarschuwing: "Niet gemeten voor deze rol." }));
    render(h(Tab));
    expect(await screen.findByText("Niet gemeten voor deze rol.")).toBeTruthy();
    expect(screen.getByText("meet eerst")).toBeTruthy();
  });

  it("zonder 2FA de weg naar Beveiliging en het model als tekst; een onbruikbare standaard zegt het", async () => {
    sessie.data = { user: { role: "beheerder" } };
    api.getAccount.mockResolvedValue({ tfa_nodig: true });
    api.haalModelkeuzesBeheer.mockResolvedValue(overzicht({}, { profiel: "basis", model: "sonnet" }));
    render(h(Tab));
    fireEvent.click(await screen.findByText("Naar Beveiliging"));
    expect(venster.kiesInstellingenTab).toHaveBeenCalledWith("beveiliging");
    expect(screen.getByText("Model: basis (sonnet)")).toBeTruthy();
    cleanup();
    api.getAccount.mockResolvedValue({ tfa_nodig: false });
    api.haalModelkeuzesBeheer.mockResolvedValue(overzicht({ standaard_niet_bruikbaar: "Het profiel is weg." }));
    render(h(Tab));
    expect(await screen.findByText(/Lex kan het standaardprofiel niet gebruiken: Het profiel is weg\./)).toBeTruthy();
  });

  it("een laadfout en een mislukte keuze komen in beeld", async () => {
    api.haalModelkeuzes.mockRejectedValue({ status: 503, detail: "api weg" });
    render(h(Tab));
    expect(await screen.findByText("api weg")).toBeTruthy();
    cleanup();
    sessie.data = { user: { role: "beheerder" } };
    api.haalModelkeuzesBeheer.mockResolvedValue(overzicht());
    api.zetModelkeuze.mockRejectedValue({ status: 403, detail: "2FA nodig" });
    render(h(Tab));
    fireEvent.change(await screen.findByLabelText("Model voor Antwoordagent"), { target: { value: "basis" } });
    expect(await screen.findByText("2FA nodig")).toBeTruthy();
  });
});
