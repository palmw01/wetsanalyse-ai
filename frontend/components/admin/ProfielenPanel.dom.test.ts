// @vitest-environment happy-dom
//
// De tab *Modellen*: de modelprofielen in de lijst van Aanpassingen, met in het menu ⋯ de verbindingstest, *Als
// standaard* en verwijderen (met de agents bij naam als het profiel nog gekozen is), en de editor voor een nieuw of
// bestaand profiel.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Overzicht } from "@/lib/modelkeuzes";
import type { LlmProfileOut } from "@/lib/types";

const api = vi.hoisted(() => ({
  listProfiles: vi.fn(),
  haalModelkeuzesBeheer: vi.fn(),
  testProfile: vi.fn(),
  setDefaultProfile: vi.fn(),
  deleteProfile: vi.fn(),
  saveProfile: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { ProfielenPanel } from "./ProfielenPanel";

const profiel = (over: Partial<LlmProfileOut> = {}): LlmProfileOut => ({
  name: "azure-sonnet", provider: "azure_ai", model: "claude-sonnet", api_base: "https://x", api_version: null,
  output_strategy: "prompt_and_parse", temperature: 0, is_default: false, api_key_set: true, updated_by: "wpalm",
  updated: "", ...over,
});
const keuzes: Overzicht = {
  standaard: "basis", standaard_model: "m", standaard_niet_bruikbaar: "",
  keuzes: [{ sleutel: "agent.annotatie", label: "Annotatie-agent" } as Overzicht["keuzes"][number]],
  profielen: { "azure-sonnet": { niet_bruikbaar: "", gebruikt_door: ["agent.annotatie"] } },
};

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset();
  api.listProfiles.mockResolvedValue([profiel({ name: "basis", is_default: true, api_key_set: false, model: "" }), profiel()]);
  api.haalModelkeuzesBeheer.mockResolvedValue(keuzes);
});
afterEach(() => cleanup());

function menuVan(naam: string) {
  if (!screen.queryByRole("menu")) fireEvent.click(screen.getByRole("button", { name: `Acties voor ${naam}` }));
  return within(screen.getByRole("menu"));
}

describe("de lijst", () => {
  it("toont aanbieder, model, waar het gekozen is en de stand van de API-key", async () => {
    render(h(ProfielenPanel));
    expect(await screen.findByText("azure_ai · claude-sonnet · gekozen voor Annotatie-agent")).toBeTruthy();
    expect(screen.getByText("azure_ai · geen model")).toBeTruthy();
    expect(screen.getByText("standaard")).toBeTruthy();
    expect(screen.getByText("Geen API-key")).toBeTruthy();
    expect(screen.getByText("API-key ingesteld")).toBeTruthy();
  });

  it("het standaardprofiel heeft geen *Als standaard* en geen verwijderen", async () => {
    render(h(ProfielenPanel));
    await screen.findByText("standaard");
    const menu = menuVan("basis");
    expect(menu.getByText("Test verbinding")).toBeTruthy();
    expect(menu.queryByText("Als standaard")).toBeNull();
    expect(menu.queryByText("Verwijderen")).toBeNull();
  });

  it("zonder modelkeuzes is de lijst er gewoon; een laadfout zegt het", async () => {
    api.haalModelkeuzesBeheer.mockRejectedValue(new Error("weg"));
    render(h(ProfielenPanel));
    expect(await screen.findByText("azure_ai · claude-sonnet")).toBeTruthy();
    cleanup();
    api.listProfiles.mockRejectedValue({ status: 403, detail: "geen beheerder" });
    render(h(ProfielenPanel));
    expect(await screen.findByText("geen beheerder (403)")).toBeTruthy();
  });
});

describe("het menu ⋯", () => {
  it("de verbindingstest meldt het model en de tokens, of waarom het mislukte", async () => {
    api.testProfile.mockResolvedValueOnce({ ok: true, model: "claude-sonnet", tokens_in: 10, tokens_out: 5, detail: "" })
      .mockRejectedValueOnce({ status: 502, detail: "time-out" });
    render(h(ProfielenPanel));
    await screen.findByText("API-key ingesteld");
    fireEvent.click(menuVan("azure-sonnet").getByText("Test verbinding"));
    expect(await screen.findByText("Verbinding OK – model claude-sonnet (15 tokens).")).toBeTruthy();
    fireEvent.click(menuVan("basis").getByText("Test verbinding"));
    expect(await screen.findByText("Test mislukt: time-out")).toBeTruthy();
  });

  it("*Als standaard* zet het profiel en laadt opnieuw", async () => {
    api.setDefaultProfile.mockResolvedValue(undefined);
    render(h(ProfielenPanel));
    await screen.findByText("API-key ingesteld");
    fireEvent.click(menuVan("azure-sonnet").getByText("Als standaard"));
    await waitFor(() => expect(api.setDefaultProfile).toHaveBeenCalledWith("azure-sonnet"));
    await waitFor(() => expect(api.listProfiles).toHaveBeenCalledTimes(2));
  });

  it("verwijderen van een gekozen profiel noemt de agents bij naam", async () => {
    api.deleteProfile.mockRejectedValue({ status: 409, detail: "in_gebruik", data: { gebruikt_door: ["agent.annotatie", "stap.x"] } });
    render(h(ProfielenPanel));
    await screen.findByText("API-key ingesteld");
    const menu = menuVan("azure-sonnet");
    fireEvent.click(menu.getByText("Verwijderen"));
    fireEvent.click(menu.getByText('"azure-sonnet" verwijderen?'));
    expect(await screen.findByText(/"azure-sonnet" is gekozen voor Annotatie-agent, stap\.x\./)).toBeTruthy();
  });

  it("een andere fout bij verwijderen komt met de status", async () => {
    api.deleteProfile.mockRejectedValue({ status: 500, detail: "stuk" });
    render(h(ProfielenPanel));
    await screen.findByText("API-key ingesteld");
    const menu = menuVan("azure-sonnet");
    fireEvent.click(menu.getByText("Verwijderen"));
    fireEvent.click(menu.getByText('"azure-sonnet" verwijderen?'));
    expect(await screen.findByText("stuk (500)")).toBeTruthy();
  });
});

describe("de editor", () => {
  it("een nieuw profiel: naam en model verplicht, en alleen een ingevulde API-key gaat mee", async () => {
    api.saveProfile.mockResolvedValue(undefined);
    render(h(ProfielenPanel));
    fireEvent.click(await screen.findByText("Voeg toe"));
    expect(screen.getByText("Nieuw profiel")).toBeTruthy();
    const form = screen.getByPlaceholderText("azure-sonnet").closest("form")!;
    fireEvent.submit(form);
    expect(screen.getByText("Naam is verplicht.")).toBeTruthy();
    fireEvent.change(screen.getByPlaceholderText("azure-sonnet"), { target: { value: " nieuw " } });
    fireEvent.submit(form);
    expect(screen.getByText("Model is verplicht.")).toBeTruthy();
    fireEvent.change(screen.getByPlaceholderText("claude-sonnet-4-6"), { target: { value: "gpt" } });
    fireEvent.change(screen.getByLabelText(/Provider/), { target: { value: "openai" } });
    fireEvent.change(screen.getByLabelText(/Temperatuur/), { target: { value: "0.5" } });
    fireEvent.change(screen.getByLabelText(/Output-strategie/), { target: { value: "json_object" } });
    fireEvent.change(screen.getByPlaceholderText("2024-10-21"), { target: { value: " 2024-10-21 " } });
    fireEvent.change(screen.getByPlaceholderText("sk-…"), { target: { value: " sk-1 " } });
    fireEvent.submit(form);
    await waitFor(() => expect(api.saveProfile).toHaveBeenCalledWith("nieuw", {
      provider: "openai", model: "gpt", api_base: "", api_version: "2024-10-21", output_strategy: "json_object",
      temperature: 0.5, api_key: "sk-1",
    }));
    // Terug in de lijst, opnieuw geladen.
    expect(await screen.findByText("Modelprofielen")).toBeTruthy();
  });

  it("een bestaand profiel: de naam ligt vast, een lege key blijft ongewijzigd; een fout houdt de editor open", async () => {
    api.saveProfile.mockRejectedValue({ status: 422, detail: "onbekende provider" });
    render(h(ProfielenPanel));
    fireEvent.click(await screen.findByLabelText("Open azure-sonnet"));
    expect(screen.getByText("Profiel bewerken – azure-sonnet")).toBeTruthy();
    expect((screen.getByDisplayValue("azure-sonnet") as HTMLInputElement).disabled).toBe(true);
    expect(screen.getByPlaceholderText("••••••••")).toBeTruthy();
    fireEvent.submit(screen.getByDisplayValue("azure-sonnet").closest("form")!);
    expect(await screen.findByText("onbekende provider (422)")).toBeTruthy();
    expect(api.saveProfile.mock.calls[0][1]).not.toHaveProperty("api_key");
    fireEvent.click(screen.getByText("Annuleren"));
    expect(await screen.findByText("Modelprofielen")).toBeTruthy();
  });
});
