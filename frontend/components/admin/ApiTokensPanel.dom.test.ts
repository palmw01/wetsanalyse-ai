// @vitest-environment happy-dom
//
// De beheertab *API-tokens*: een token genereren (admin-token of als account), het eenmalig tonen en kopiëren, en
// intrekken met een tweede klik.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiTokenOut, UserOut } from "@/lib/types";

const api = vi.hoisted(() => ({
  listApiTokens: vi.fn(),
  listUsers: vi.fn(),
  createApiToken: vi.fn(),
  revokeApiToken: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));
const klembord = vi.hoisted(() => vi.fn());
vi.mock("@/lib/kopieer", async (orig) => ({ ...(await orig<typeof import("@/lib/kopieer")>()), kopieerNaarKlembord: klembord }));

import { KOPIEER_MISLUKT } from "@/lib/kopieer";
import { ApiTokensPanel } from "./ApiTokensPanel";

const token = (over: Partial<ApiTokenOut> = {}): ApiTokenOut => ({
  id: "t1", label: "claude-admin-mcp", token_prefix: "wa_adm_ab", scope: "admin", active: true, created_by: "wpalm",
  created: "2026-11-01T10:00:00Z", last_used: null, userid: null, verloopt: null, ...over,
});
const gebruiker = (userid: string, active = true): UserOut => ({
  userid, email: `${userid}@x.nl`, role: "analist", totp_enabled: false, active, created: "", updated: "",
});

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset();
  klembord.mockReset();
  api.listUsers.mockResolvedValue([gebruiker("ada"), gebruiker("oud", false)]);
});
afterEach(() => cleanup());

describe("de lijst", () => {
  it("toont prefix, scope, account, verloop en of een token is ingetrokken", async () => {
    api.listApiTokens.mockResolvedValue([
      token(),
      token({ id: "t2", label: "", scope: "account", userid: "ada", verloopt: "2026-12-31T10:00:00Z", last_used: "2026-11-30T10:00:00Z" }),
      token({ id: "t3", active: false }),
    ]);
    render(h(ApiTokensPanel));
    expect(await screen.findByText("(geen label)")).toBeTruthy();
    expect(screen.getAllByText("wa_adm_ab…")).toHaveLength(3);
    expect(screen.getByText("ingetrokken")).toBeTruthy();
    expect(screen.getAllByText(/laatst gebruikt: nooit/)).toHaveLength(2);
    expect(screen.getByText(/verloopt: .*2026/)).toBeTruthy();
    // Alleen actieve tokens kun je intrekken.
    expect(screen.getAllByText("Intrekken")).toHaveLength(2);
  });

  it("een gedeactiveerd account staat niet in de keuze; zonder accounts blijft het admin-token", async () => {
    api.listApiTokens.mockResolvedValue([]);
    render(h(ApiTokensPanel));
    expect(await screen.findByText("Nog geen API-tokens.")).toBeTruthy();
    await waitFor(() => expect(screen.getByText("ada (analist)")).toBeTruthy());
    expect(screen.queryByText("oud (analist)")).toBeNull();
  });

  it("een fout bij het laden met status", async () => {
    api.listApiTokens.mockRejectedValue({ status: 403, detail: "2FA nodig" });
    api.listUsers.mockRejectedValue(new Error("weg"));
    render(h(ApiTokensPanel));
    expect(await screen.findByText("2FA nodig (403)")).toBeTruthy();
    expect(screen.getByText("Geen account (admin-token)")).toBeTruthy();
  });
});

describe("genereren", () => {
  it("als account, eenmalig getoond, en kopiëren zegt of het lukte", async () => {
    api.listApiTokens.mockResolvedValue([]);
    api.createApiToken.mockResolvedValue({ label: "acceptatie", token: "wa_pat_geheim" });
    klembord.mockResolvedValueOnce(false).mockResolvedValueOnce(true);
    render(h(ApiTokensPanel));
    await screen.findByText("ada (analist)");
    fireEvent.change(screen.getByPlaceholderText("claude-admin-mcp"), { target: { value: " acceptatie " } });
    fireEvent.change(screen.getByLabelText("Inloggen als"), { target: { value: "ada" } });
    fireEvent.click(screen.getByText("Token genereren"));
    expect(await screen.findByDisplayValue("wa_pat_geheim")).toBeTruthy();
    expect(api.createApiToken).toHaveBeenCalledWith("acceptatie", "ada");

    fireEvent.click(screen.getByText("Kopiëren"));
    expect(await screen.findByText(KOPIEER_MISLUKT)).toBeTruthy();
    fireEvent.click(screen.getByText("Kopiëren"));
    expect(await screen.findByText("Gekopieerd")).toBeTruthy();
    expect(screen.queryByText(KOPIEER_MISLUKT)).toBeNull();

    fireEvent.click(screen.getByText("Sluiten"));
    expect(screen.queryByDisplayValue("wa_pat_geheim")).toBeNull();
  });

  it("zonder account is het een admin-token; een fout komt in beeld", async () => {
    api.listApiTokens.mockResolvedValue([]);
    api.createApiToken.mockRejectedValue({ status: 422, detail: "label te lang" });
    render(h(ApiTokensPanel));
    fireEvent.change(await screen.findByPlaceholderText("claude-admin-mcp"), { target: { value: "x" } });
    fireEvent.click(screen.getByText("Token genereren"));
    expect(await screen.findByText("label te lang (422)")).toBeTruthy();
    expect(api.createApiToken).toHaveBeenCalledWith("x", undefined);
  });
});

it("intrekken vraagt een tweede klik en laadt de lijst opnieuw", async () => {
  api.listApiTokens.mockResolvedValue([token()]);
  api.revokeApiToken.mockResolvedValue(undefined);
  render(h(ApiTokensPanel));
  fireEvent.click(await screen.findByText("Intrekken"));
  fireEvent.click(screen.getByText("Intrekken?"));
  await waitFor(() => expect(api.revokeApiToken).toHaveBeenCalledWith("t1"));
  await waitFor(() => expect(api.listApiTokens).toHaveBeenCalledTimes(2));
});
