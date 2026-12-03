// @vitest-environment happy-dom
//
// Twee tabs van het account: het wachtwoord wijzigen (vooraf getoetst, daarna opnieuw inloggen, want alle sessies
// vervallen) en de rondleiding (de knop op het startscherm, bewaard bij de gebruiker, en starten).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const signOut = vi.hoisted(() => vi.fn());
vi.mock("next-auth/react", () => ({ signOut }));
const api = vi.hoisted(() => ({ getAccount: vi.fn(), changePassword: vi.fn(), zetRondleiding: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { START_URL } from "@/lib/rondleiding";
import { PasswordPanel } from "./PasswordPanel";
import { RondleidingPanel } from "./RondleidingPanel";

beforeEach(() => {
  for (const f of [...Object.values(api), signOut]) f.mockReset();
  api.getAccount.mockResolvedValue({ userid: "ada", email: "ada@x.nl", role: "analist", rondleiding_knop: true });
});
afterEach(() => cleanup());

describe("het wachtwoord", () => {
  const vul = (huidig: string, nieuw: string, herhaling = nieuw) => {
    fireEvent.change(document.getElementById("pw-huidig")!, { target: { value: huidig } });
    fireEvent.change(document.getElementById("pw-nieuw")!, { target: { value: nieuw } });
    fireEvent.change(document.getElementById("pw-herhaal")!, { target: { value: herhaling } });
    fireEvent.submit(document.getElementById("pw-huidig")!.closest("form")!);
  };

  it("toont het account en toetst het nieuwe wachtwoord vooraf", async () => {
    render(h(PasswordPanel));
    expect(await screen.findByText("ada@x.nl")).toBeTruthy();
    vul("oud", "kort");
    expect(screen.getByText("Kies een nieuw wachtwoord van minimaal 8 tekens.")).toBeTruthy();
    vul("oud", "nieuw-geheim", "anders-geheim");
    expect(screen.getByText("De nieuwe wachtwoorden komen niet overeen.")).toBeTruthy();
    expect(api.changePassword).not.toHaveBeenCalled();
  });

  it("na het wijzigen uitloggen naar het inlogscherm; een fout zegt waarom", async () => {
    api.changePassword.mockRejectedValueOnce({ status: 400, detail: "Huidig wachtwoord klopt niet." }).mockResolvedValue(undefined);
    api.getAccount.mockRejectedValue(new Error("weg"));
    render(h(PasswordPanel));
    vul("fout", "nieuw-geheim");
    expect(await screen.findByText("Huidig wachtwoord klopt niet.")).toBeTruthy();
    vul("oud", "nieuw-geheim");
    await waitFor(() => expect(signOut).toHaveBeenCalledWith({ callbackUrl: "/login" }));
    expect(api.changePassword).toHaveBeenLastCalledWith("oud", "nieuw-geheim");
    expect(screen.getByText("Je wachtwoord is gewijzigd.")).toBeTruthy();
  });
});

describe("de rondleiding", () => {
  it("de knop op het startscherm zetten; een fout zet hem terug", async () => {
    api.zetRondleiding.mockResolvedValueOnce({ rondleiding_knop: false }).mockRejectedValueOnce({ status: 500, detail: "stuk" });
    render(h(RondleidingPanel));
    const vinkje = await screen.findByLabelText("Toon de knop op het startscherm") as HTMLInputElement;
    expect(vinkje.checked).toBe(true);
    fireEvent.click(vinkje);
    await waitFor(() => expect(api.zetRondleiding).toHaveBeenCalledWith({ knop: false }));
    expect(vinkje.checked).toBe(false);
    fireEvent.click(vinkje);
    expect(await screen.findByText("stuk")).toBeTruthy();
    expect(vinkje.checked).toBe(false);
  });

  it("starten opent de werkplek met de rondleiding; zonder account alleen de knop om te starten", async () => {
    const assign = vi.fn();
    const echt = window.location;
    Object.defineProperty(window, "location", { value: { ...echt, assign }, configurable: true });
    try {
      api.getAccount.mockRejectedValue({ status: 503, detail: "api weg" });
      render(h(RondleidingPanel));
      expect(await screen.findByText("api weg")).toBeTruthy();
      expect(screen.queryByLabelText("Toon de knop op het startscherm")).toBeNull();
      fireEvent.click(screen.getByText("Start de rondleiding"));
      expect(assign).toHaveBeenCalledWith(START_URL);
    } finally {
      Object.defineProperty(window, "location", { value: echt, configurable: true });
    }
  });
});
