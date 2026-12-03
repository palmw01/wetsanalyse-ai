// @vitest-environment happy-dom
//
// De beheertab *Gebruikers*: aanmaken met een eenmalig tijdelijk wachtwoord, de rijacties in het menu ⋯ (rol, actief,
// wachtwoord, verbruik en 2FA resetten, verwijderen) en de verbruiksmeter per gebruiker.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { UserOut, VerbruikRegel } from "@/lib/types";

const api = vi.hoisted(() => ({
  listUsers: vi.fn(),
  listVerbruik: vi.fn(),
  createUser: vi.fn(),
  patchUser: vi.fn(),
  deleteUser: vi.fn(),
  resetUserPassword: vi.fn(),
  resetUser2fa: vi.fn(),
  resetVerbruik: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));
// Het budgetblok heeft een eigen test; hier staat het in de weg.
vi.mock("@/components/admin/BudgetBeleidBlok", () => ({ BudgetBeleidBlok: () => null }));

import { UsersPanel } from "./UsersPanel";

const gebruiker = (over: Partial<UserOut> = {}): UserOut => ({
  userid: "ada", email: "ada@example.org", role: "analist", totp_enabled: false, active: true,
  created: "2026-11-01T10:00:00Z", updated: "2026-11-01T10:00:00Z", ...over,
});
const regel = (over: Partial<VerbruikRegel> = {}): VerbruikRegel => ({
  userid: "ada", gebruikt: 150_000, budget: 300_000, percentage: 50, rol: "analist", geblokkeerd: false,
  gereset_op: null, gereset_door: "", ...over,
});

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset();
  api.listVerbruik.mockResolvedValue([]);
});
afterEach(() => cleanup());

/** Opent het menu ⋯ van een gebruiker en geeft het menu terug. */
function menuVan(userid: string) {
  // Een bevestiging in het menu laat het open staan.
  if (!screen.queryByRole("menu")) fireEvent.click(screen.getByRole("button", { name: `Acties voor ${userid}` }));
  return within(screen.getByRole("menu"));
}

describe("de lijst", () => {
  it("toont rol, 2FA, deactivering en verbruik met de herkomst van het budget", async () => {
    api.listUsers.mockResolvedValue([
      gebruiker(),
      gebruiker({ userid: "bob", role: "beheerder", totp_enabled: false, active: false }),
      gebruiker({ userid: "cor", role: "beheerder", totp_enabled: true }),
    ]);
    api.listVerbruik.mockResolvedValue([regel({ geblokkeerd: true, gereset_op: "2026-11-30T09:00:00Z", gereset_door: "wpalm" })]);
    render(h(UsersPanel));
    expect(await screen.findByText("150k van 300k tokens")).toBeTruthy();
    expect(screen.getByText("budget op")).toBeTruthy();
    expect(screen.getByText("Budget van de rol analist: 300.000 tokens")).toBeTruthy();
    expect(screen.getByText(/Gereset op .* door wpalm/)).toBeTruthy();
    expect(screen.getByText("2FA ontbreekt")).toBeTruthy();
    expect(screen.getByText("2FA aan")).toBeTruthy();
    expect(screen.getByText("gedeactiveerd")).toBeTruthy();
  });

  it("zonder gebruikers een lege regel; een fout met status; een mislukt verbruik faalt stil", async () => {
    api.listUsers.mockRejectedValue({ status: 500, detail: "stuk" });
    api.listVerbruik.mockRejectedValue(new Error("weg"));
    render(h(UsersPanel));
    expect(await screen.findByText("stuk (500)")).toBeTruthy();
    expect(screen.getByText("Nog geen gebruikers.")).toBeTruthy();
    expect(screen.queryByText("weg")).toBeNull();
  });
});

describe("aanmaken", () => {
  it("stuurt de getrimde velden en toont het tijdelijke wachtwoord eenmalig", async () => {
    api.listUsers.mockResolvedValue([]);
    api.createUser.mockResolvedValue({ ...gebruiker({ userid: "jdoe" }), temp_password: "Geheim-123" });
    render(h(UsersPanel));
    fireEvent.click(await screen.findByText("Nieuwe gebruiker"));
    fireEvent.change(screen.getByPlaceholderText("jdoe"), { target: { value: " jdoe " } });
    fireEvent.change(screen.getByPlaceholderText("naam@belastingdienst.nl"), { target: { value: "j@x.nl " } });
    fireEvent.change(screen.getByDisplayValue("analist"), { target: { value: "beheerder" } });
    fireEvent.submit(screen.getByPlaceholderText("jdoe").closest("form")!);
    expect(await screen.findByText("Tijdelijk wachtwoord – noteer dit nu")).toBeTruthy();
    expect(api.createUser).toHaveBeenCalledWith("jdoe", "j@x.nl", "beheerder");
    expect(screen.getByDisplayValue("Geheim-123")).toBeTruthy();
    // Het formulier is dicht; sluiten haalt het wachtwoord uit beeld.
    expect(screen.queryByPlaceholderText("jdoe")).toBeNull();
    fireEvent.click(screen.getByText("Sluiten"));
    expect(screen.queryByDisplayValue("Geheim-123")).toBeNull();
  });

  it("een dubbele gebruiker meldt de fout en houdt het formulier open", async () => {
    api.listUsers.mockResolvedValue([]);
    api.createUser.mockRejectedValue({ status: 409, detail: "bestaat al" });
    render(h(UsersPanel));
    fireEvent.click(await screen.findByText("Nieuwe gebruiker"));
    fireEvent.change(screen.getByPlaceholderText("jdoe"), { target: { value: "ada" } });
    fireEvent.submit(screen.getByPlaceholderText("jdoe").closest("form")!);
    expect(await screen.findByText("bestaat al (409)")).toBeTruthy();
    expect(screen.getByPlaceholderText("jdoe")).toBeTruthy();
  });
});

describe("de rijacties", () => {
  it("maakt een analist beheerder en deactiveert hem", async () => {
    api.listUsers.mockResolvedValue([gebruiker()]);
    api.patchUser.mockResolvedValue(undefined);
    render(h(UsersPanel));
    await screen.findByText("ada@example.org");
    fireEvent.click(menuVan("ada").getByText("Maak beheerder"));
    await waitFor(() => expect(api.patchUser).toHaveBeenCalledWith("ada", { role: "beheerder" }));
    fireEvent.click(menuVan("ada").getByText("Deactiveren"));
    await waitFor(() => expect(api.patchUser).toHaveBeenCalledWith("ada", { active: false }));
  });

  it("een gedeactiveerde beheerder kun je analist maken en weer activeren", async () => {
    api.listUsers.mockResolvedValue([gebruiker({ role: "beheerder", active: false })]);
    api.patchUser.mockResolvedValue(undefined);
    render(h(UsersPanel));
    await screen.findByText("ada@example.org");
    fireEvent.click(menuVan("ada").getByText("Maak analist"));
    await waitFor(() => expect(api.patchUser).toHaveBeenCalledWith("ada", { role: "analist" }));
    fireEvent.click(menuVan("ada").getByText("Activeren"));
    await waitFor(() => expect(api.patchUser).toHaveBeenCalledWith("ada", { active: true }));
  });

  it("wachtwoord resetten toont het nieuwe tijdelijke wachtwoord", async () => {
    api.listUsers.mockResolvedValue([gebruiker()]);
    api.resetUserPassword.mockResolvedValue({ ...gebruiker(), temp_password: "Nieuw-456" });
    render(h(UsersPanel));
    await screen.findByText("ada@example.org");
    fireEvent.click(menuVan("ada").getByText("Wachtwoord resetten"));
    expect(await screen.findByDisplayValue("Nieuw-456")).toBeTruthy();
  });

  it("verbruik en 2FA resetten en verwijderen vragen een tweede klik", async () => {
    api.listUsers.mockResolvedValue([gebruiker({ totp_enabled: true })]);
    api.listVerbruik.mockResolvedValue([regel()]);
    api.resetVerbruik.mockResolvedValue(undefined);
    api.resetUser2fa.mockResolvedValue(undefined);
    api.deleteUser.mockResolvedValue(undefined);
    render(h(UsersPanel));
    await screen.findByText("150k van 300k tokens");

    let menu = menuVan("ada");
    fireEvent.click(menu.getByText("Verbruik resetten"));
    fireEvent.click(menu.getByText('Verbruik van "ada" resetten?'));
    await waitFor(() => expect(api.resetVerbruik).toHaveBeenCalledWith("ada"));

    menu = menuVan("ada");
    fireEvent.click(menu.getByText("2FA resetten"));
    fireEvent.click(menu.getByText('2FA van "ada" resetten?'));
    await waitFor(() => expect(api.resetUser2fa).toHaveBeenCalledWith("ada"));

    menu = menuVan("ada");
    fireEvent.click(menu.getByText("Verwijderen"));
    fireEvent.click(menu.getByText('"ada" verwijderen?'));
    await waitFor(() => expect(api.deleteUser).toHaveBeenCalledWith("ada"));
  });

  it("zonder verbruik en zonder 2FA staan die resets niet in het menu; een fout komt in beeld", async () => {
    api.listUsers.mockResolvedValue([gebruiker()]);
    api.patchUser.mockRejectedValue({ status: 403, detail: "2FA nodig" });
    render(h(UsersPanel));
    await screen.findByText("ada@example.org");
    const menu = menuVan("ada");
    expect(menu.queryByText("Verbruik resetten")).toBeNull();
    expect(menu.queryByText("2FA resetten")).toBeNull();
    fireEvent.click(menu.getByText("Deactiveren"));
    expect(await screen.findByText("2FA nodig (403)")).toBeTruthy();
  });
});
