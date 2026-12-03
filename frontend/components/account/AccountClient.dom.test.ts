// @vitest-environment happy-dom
//
// De tab *Beveiliging*: tweestapsverificatie koppelen (wachtwoord → QR en sleutel → code → herstelcodes), opnieuw koppelen
// met een code van de huidige app, nieuwe herstelcodes, en uitschakelen (niet voor een beheerder).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { MeAccount } from "@/lib/types";

const api = vi.hoisted(() => ({
  getAccount: vi.fn(),
  begin2fa: vi.fn(),
  activate2fa: vi.fn(),
  disable2fa: vi.fn(),
  vervangHerstelcodes: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));
vi.mock("qrcode", () => ({ default: { toDataURL: vi.fn(async (uri: string) => `data:image/png;qr=${encodeURIComponent(uri)}`) } }));

import { AccountClient } from "./AccountClient";

const account = (over: Partial<MeAccount> = {}): MeAccount => ({
  userid: "ada", email: "ada@x.nl", role: "analist", totp_enabled: false, tfa_nodig: false, herstelcodes_over: 0,
  rondleiding_aangeboden: 0, ...over,
} as MeAccount);
const URI = "otpauth://totp/Lex:ada?secret=JBSWY3DPEHPK3PXP&issuer=Lex";

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset();
});
afterEach(() => cleanup());

const vul = (label: RegExp, waarde: string) => fireEvent.change(screen.getByLabelText(label), { target: { value: waarde } });
const verstuurBij = (label: RegExp) => fireEvent.submit(screen.getByLabelText(label).closest("form")!);

describe("koppelen", () => {
  it("wachtwoord, QR met de handmatige sleutel, code, en daarna de herstelcodes één keer", async () => {
    api.getAccount.mockResolvedValueOnce(account()).mockResolvedValue(account({ totp_enabled: true, herstelcodes_over: 2 }));
    api.begin2fa.mockResolvedValue({ otpauth_uri: URI });
    api.activate2fa.mockResolvedValue(["AAAA-1111", "BBBB-2222"]);
    render(h(AccountClient));
    expect(await screen.findByText(/Tweestapsverificatie is optioneel/)).toBeTruthy();
    fireEvent.click(screen.getByText("2FA inschakelen"));
    vul(/^Huidig wachtwoord/, "geheim");
    verstuurBij(/^Huidig wachtwoord/);
    expect(await screen.findByAltText("QR-code voor 2FA")).toBeTruthy();
    expect(api.begin2fa).toHaveBeenCalledWith("geheim", undefined);
    expect(screen.getByText("JBSWY3DPEHPK3PXP")).toBeTruthy();
    vul(/^Code uit de app/, " 123456 ");
    verstuurBij(/^Code uit de app/);
    expect(await screen.findByText("Herstelcodes – bewaar ze nu")).toBeTruthy();
    expect(api.activate2fa).toHaveBeenCalledWith("123456");
    expect(screen.getByLabelText("Herstelcodes").textContent).toBe("AAAA-1111\nBBBB-2222");
    expect(screen.getByText("2 over")).toBeTruthy();
    fireEvent.click(screen.getByText("Ik heb ze bewaard"));
    expect(screen.queryByText("Herstelcodes – bewaar ze nu")).toBeNull();
  });

  it("een beheerder zonder 2FA ziet dat het beheer dicht is; een verkeerd wachtwoord zegt het", async () => {
    api.getAccount.mockResolvedValue(account({ role: "beheerder", tfa_nodig: true }));
    api.begin2fa.mockRejectedValue({ status: 403, detail: "Onjuist wachtwoord" });
    render(h(AccountClient));
    expect(await screen.findByText("Het beheer is dicht tot je koppelt")).toBeTruthy();
    expect(screen.getByText(/voor beheerders verplicht/)).toBeTruthy();
    fireEvent.click(screen.getByText("2FA inschakelen"));
    vul(/^Huidig wachtwoord/, "fout");
    verstuurBij(/^Huidig wachtwoord/);
    expect(await screen.findByText("Onjuist wachtwoord (403)")).toBeTruthy();
    fireEvent.click(screen.getByText("Annuleren"));
    expect(screen.getByText("2FA inschakelen")).toBeTruthy();
  });

  it("een verkeerde code houdt de koppeling open; annuleren sluit haar", async () => {
    api.getAccount.mockResolvedValue(account());
    api.begin2fa.mockResolvedValue({ otpauth_uri: "geen-uri" });
    api.activate2fa.mockRejectedValue({ status: 400, detail: "Code klopt niet" });
    render(h(AccountClient));
    fireEvent.click(await screen.findByText("2FA inschakelen"));
    vul(/^Huidig wachtwoord/, "geheim");
    verstuurBij(/^Huidig wachtwoord/);
    await screen.findByAltText("QR-code voor 2FA");
    vul(/^Code uit de app/, "000000");
    verstuurBij(/^Code uit de app/);
    expect(await screen.findByText("Code klopt niet (400)")).toBeTruthy();
    expect(screen.getByAltText("QR-code voor 2FA")).toBeTruthy();
    fireEvent.click(screen.getByText("Annuleren"));
    expect(screen.queryByAltText("QR-code voor 2FA")).toBeNull();
  });

  it("een laadfout komt in beeld", async () => {
    api.getAccount.mockRejectedValue(new Error("weg"));
    render(h(AccountClient));
    expect(await screen.findByText("weg")).toBeTruthy();
  });
});

describe("met 2FA aan", () => {
  it("opnieuw koppelen vraagt wachtwoord en een code van de huidige app", async () => {
    api.getAccount.mockResolvedValue(account({ totp_enabled: true, herstelcodes_over: 5 }));
    api.begin2fa.mockResolvedValue({ otpauth_uri: URI });
    render(h(AccountClient));
    fireEvent.click(await screen.findByText("Opnieuw koppelen"));
    vul(/^Huidig wachtwoord/, "geheim");
    vul(/^Code/, " 654321 ");
    verstuurBij(/^Huidig wachtwoord/);
    expect(await screen.findByAltText("QR-code voor 2FA")).toBeTruthy();
    expect(api.begin2fa).toHaveBeenCalledWith("geheim", "654321");
  });

  it("opnieuw koppelen annuleren brengt de knoppen terug", async () => {
    api.getAccount.mockResolvedValue(account({ totp_enabled: true, herstelcodes_over: 5 }));
    render(h(AccountClient));
    fireEvent.click(await screen.findByText("Opnieuw koppelen"));
    fireEvent.click(screen.getByText("Annuleren"));
    expect(screen.getByText("Opnieuw koppelen")).toBeTruthy();
  });

  it("nieuwe herstelcodes met een code; zonder codes heet de knop *Codes aanmaken*", async () => {
    api.getAccount.mockResolvedValueOnce(account({ totp_enabled: true, herstelcodes_over: 0 }))
      .mockResolvedValue(account({ totp_enabled: true, herstelcodes_over: 10 }));
    api.vervangHerstelcodes.mockResolvedValue(["CCCC-3333"]);
    render(h(AccountClient));
    expect(await screen.findByText("0 over")).toBeTruthy();
    fireEvent.click(screen.getAllByText("Codes aanmaken")[0]);
    vul(/^Code/, "111111");
    fireEvent.submit(screen.getByLabelText(/^Code/).closest("form")!);
    expect(await screen.findByDisplayValue("CCCC-3333")).toBeTruthy();
    expect(api.vervangHerstelcodes).toHaveBeenCalledWith("111111");
    expect(await screen.findByText("10 over")).toBeTruthy();
    expect(screen.getByText("Nieuwe codes")).toBeTruthy();
  });

  it("uitschakelen met een code; een fout houdt het formulier open", async () => {
    api.getAccount.mockResolvedValueOnce(account({ totp_enabled: true, herstelcodes_over: 3 })).mockResolvedValue(account());
    api.disable2fa.mockRejectedValueOnce({ status: 400, detail: "Code klopt niet" }).mockResolvedValue(undefined);
    render(h(AccountClient));
    fireEvent.click(await screen.findByText("Uitschakelen"));
    vul(/^Code/, "222222");
    fireEvent.submit(screen.getByLabelText(/^Code/).closest("form")!);
    expect(await screen.findByText("Code klopt niet (400)")).toBeTruthy();
    fireEvent.submit(screen.getByLabelText(/^Code/).closest("form")!);
    expect(await screen.findByText("2FA inschakelen")).toBeTruthy();
    expect(api.disable2fa).toHaveBeenLastCalledWith("222222");
  });

  it("een beheerder kan niet uitschakelen; een codeformulier annuleer je", async () => {
    api.getAccount.mockResolvedValue(account({ role: "beheerder", totp_enabled: true, herstelcodes_over: 3 }));
    render(h(AccountClient));
    await screen.findByText("3 over");
    expect(screen.queryByText("Uitschakelen")).toBeNull();
    fireEvent.click(screen.getByText("Nieuwe codes"));
    expect(screen.getByText(/De oude codes vervallen/)).toBeTruthy();
    fireEvent.click(screen.getByText("Annuleren"));
    await waitFor(() => expect(screen.queryByText(/De oude codes vervallen/)).toBeNull());
  });
});
