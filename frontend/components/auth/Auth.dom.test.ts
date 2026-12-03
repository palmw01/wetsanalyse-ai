// @vitest-environment happy-dom
//
// De schermen buiten de schil: inloggen (met de omweg via 2FA en een openstaande aanvraag), de tweede stap, toegang
// aanvragen en de eerste beheerder. Elk scherm zegt wat er misging, ook als de dienst niet bereikbaar is.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ push: vi.fn(), params: new URLSearchParams() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: nav.push }),
  useSearchParams: () => nav.params,
}));
const signIn = vi.hoisted(() => vi.fn());
vi.mock("next-auth/react", () => ({ signIn }));
const api = vi.hoisted(() => ({ loginVerify: vi.fn(), login2fa: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { LoginClient } from "./LoginClient";
import { RegistratieClient } from "./RegistratieClient";
import { SetupClient } from "./SetupClient";
import { TwoFactorClient } from "./TwoFactorClient";

const locatie = { href: "", origin: "http://localhost" };
const echteLocatie = window.location;

beforeEach(() => {
  nav.push.mockReset();
  nav.params = new URLSearchParams();
  signIn.mockReset().mockResolvedValue({});
  api.loginVerify.mockReset();
  api.login2fa.mockReset();
  sessionStorage.clear();
  locatie.href = "";
  Object.defineProperty(window, "location", { value: locatie, configurable: true });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  Object.defineProperty(window, "location", { value: echteLocatie, configurable: true });
});

const vul = (label: RegExp, waarde: string) => fireEvent.change(screen.getByLabelText(label), { target: { value: waarde } });
const verstuur = () => fireEvent.submit(document.querySelector("form")!);

describe("inloggen", () => {
  function login(onthouden = false) {
    render(h(LoginClient));
    vul(/^Gebruikersnaam/, "ada");
    vul(/^Wachtwoord/, "geheim123");
    if (onthouden) fireEvent.click(screen.getByLabelText(/Ingelogd blijven/));
    verstuur();
  }

  it("kloppen de gegevens, dan een sessie en een harde navigatie naar de veilige bestemming", async () => {
    api.loginVerify.mockResolvedValue({ ok: true, code: null });
    nav.params = new URLSearchParams({ callbackUrl: "/werkgebieden" });
    login(true);
    await waitFor(() => expect(locatie.href).toBe("/werkgebieden"));
    expect(signIn).toHaveBeenCalledWith("credentials", { redirect: false, userid: "ada", password: "geheim123", remember: "1" });
  });

  it("een bestemming buiten de site gaat niet mee", async () => {
    api.loginVerify.mockResolvedValue({ ok: true, code: null });
    nav.params = new URLSearchParams({ callbackUrl: "https://elders.example/x" });
    login();
    await waitFor(() => expect(locatie.href).not.toBe(""));
    expect(locatie.href).not.toContain("elders.example");
  });

  it("2FA nodig: userid en keuze naar de sessie, door naar de tweede stap met de bestemming", async () => {
    api.loginVerify.mockResolvedValue({ ok: false, code: "totp_required" });
    nav.params = new URLSearchParams({ callbackUrl: "/annotaties" });
    login(true);
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/login/2fa?callbackUrl=%2Fannotaties"));
    expect(sessionStorage.getItem("wa_login_userid")).toBe("ada");
    expect(sessionStorage.getItem("wa_login_remember")).toBe("1");
    expect(signIn).not.toHaveBeenCalled();
  });

  it("2FA nodig zonder bestemming; geblokkeerde opslag zegt het", async () => {
    api.loginVerify.mockResolvedValue({ ok: false, code: "totp_required" });
    login();
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/login/2fa"));
    cleanup();
    const spion = vi.spyOn(window.sessionStorage, "setItem").mockImplementation(() => { throw new Error("geblokkeerd"); });
    login();
    expect(await screen.findByText(/Je browser blokkeert de opslag/)).toBeTruthy();
    spion.mockRestore();
  });

  it.each([
    [{ ok: false, code: "rate" }, "Te veel inlogpogingen. Wacht even en probeer het opnieuw."],
    [{ ok: false, code: "aanvraag_open" }, "Je aanvraag wacht nog op goedkeuring door een beheerder. Probeer het later opnieuw."],
    [{ ok: false, code: null }, "Onjuiste gebruikersnaam of wachtwoord."],
  ])("antwoord %o geeft een eigen melding", async (antwoord, melding) => {
    api.loginVerify.mockResolvedValue(antwoord);
    login();
    expect(await screen.findByText(melding)).toBeTruthy();
  });

  it("een mislukte sessie en een onbereikbare dienst", async () => {
    api.loginVerify.mockResolvedValue({ ok: true, code: null });
    signIn.mockResolvedValue({ error: "CredentialsSignin" });
    login();
    expect(await screen.findByText("Inloggen mislukt. Probeer het opnieuw.")).toBeTruthy();
    cleanup();
    api.loginVerify.mockRejectedValue(new TypeError("fetch failed"));
    login();
    expect(await screen.findByText(/de dienst is niet bereikbaar/)).toBeTruthy();
    expect(screen.getByText("Inloggen")).toBeTruthy();
  });
});

describe("de tweede stap", () => {
  it("zonder userid uit stap 1: opnieuw beginnen", async () => {
    render(h(TwoFactorClient));
    expect(await screen.findByText(/Je sessie voor tweestapsverificatie is verlopen/)).toBeTruthy();
  });

  it("een goede code zet de sessie, ruimt de opslag op en navigeert", async () => {
    sessionStorage.setItem("wa_login_userid", "ada");
    sessionStorage.setItem("wa_login_remember", "1");
    api.login2fa.mockResolvedValue({ ok: true, code: null });
    render(h(TwoFactorClient));
    expect(await screen.findByText(/Dit apparaat wordt 30 dagen onthouden/)).toBeTruthy();
    vul(/^2FA-code/, "123456");
    verstuur();
    await waitFor(() => expect(locatie.href).toBe("/"));
    expect(api.login2fa).toHaveBeenCalledWith("ada", "123456", true);
    expect(signIn).toHaveBeenCalledWith("credentials", { redirect: false, userid: "ada", totp: "123456", remember: "1" });
    expect(sessionStorage.getItem("wa_login_userid")).toBeNull();
  });

  it("een herstelcode in hetzelfde veld; de knop wisselt terug en wist het veld", async () => {
    sessionStorage.setItem("wa_login_userid", "ada");
    render(h(TwoFactorClient));
    fireEvent.click(await screen.findByText("Geen toegang tot je app? Gebruik een herstelcode"));
    vul(/^Herstelcode/, "ABCD-EFGH");
    fireEvent.click(screen.getByText("Code uit de app gebruiken"));
    expect((screen.getByLabelText(/^2FA-code/) as HTMLInputElement).value).toBe("");
  });

  it.each([
    [{ ok: false, code: "rate" }, "Te veel pogingen. Wacht even en probeer het opnieuw."],
    [{ ok: false, code: null }, "Onjuiste of verlopen code. Probeer het opnieuw."],
  ])("antwoord %o geeft een eigen melding", async (antwoord, melding) => {
    sessionStorage.setItem("wa_login_userid", "ada");
    api.login2fa.mockResolvedValue(antwoord);
    render(h(TwoFactorClient));
    vul(/^2FA-code/, "000000");
    verstuur();
    expect(await screen.findByText(melding)).toBeTruthy();
  });

  it("een mislukte sessie en een onbereikbare dienst", async () => {
    sessionStorage.setItem("wa_login_userid", "ada");
    api.login2fa.mockResolvedValue({ ok: true, code: null });
    signIn.mockResolvedValue({ error: "x" });
    render(h(TwoFactorClient));
    vul(/^2FA-code/, "000000");
    verstuur();
    expect(await screen.findByText("Inloggen mislukt. Begin opnieuw.")).toBeTruthy();
    api.login2fa.mockRejectedValue(new TypeError("fetch failed"));
    verstuur();
    expect(await screen.findByText(/De code kon niet worden gecontroleerd/)).toBeTruthy();
  });
});

/** Een `fetch` die één keer antwoordt met deze status en body. */
function antwoord(status: number, body: unknown) {
  const f = vi.fn().mockResolvedValue({ ok: status < 400, status, json: async () => body });
  vi.stubGlobal("fetch", f);
  return f;
}

describe("toegang aanvragen", () => {
  function aanvragen(wachtwoord = "geheim123", herhaling = wachtwoord) {
    render(h(RegistratieClient));
    vul(/^Voornaam/, "Ada");
    vul(/^Achternaam/, "Jansen");
    vul(/^E-mailadres/, "ada@x.nl");
    vul(/^Wachtwoord(?! herhalen)/, wachtwoord);
    vul(/^Wachtwoord herhalen/, herhaling);
    verstuur();
  }

  it("toetst het wachtwoord vooraf", () => {
    const f = antwoord(200, {});
    aanvragen("kort");
    expect(screen.getByText("Kies een wachtwoord van minimaal 8 tekens.")).toBeTruthy();
    cleanup();
    aanvragen("geheim123", "anders123");
    expect(screen.getByText("De wachtwoorden komen niet overeen.")).toBeTruthy();
    expect(f).not.toHaveBeenCalled();
  });

  it("na een geslaagde aanvraag de toegekende gebruikersnaam", async () => {
    const f = antwoord(201, { userid: "ajansen" });
    aanvragen();
    expect(await screen.findByText("ajansen")).toBeTruthy();
    expect(JSON.parse(f.mock.calls[0][1].body)).toEqual({ voornaam: "Ada", achternaam: "Jansen", email: "ada@x.nl", password: "geheim123" });
  });

  it.each([
    [409, {}, "Er is al een account of aanvraag met dit e-mailadres."],
    [429, {}, "Te veel aanvragen. Wacht even en probeer het opnieuw."],
    [422, { detail: "e-mail ongeldig" }, "Aanvragen mislukt: e-mail ongeldig."],
    [500, null, "Aanvragen mislukt."],
  ])("status %i geeft een eigen melding", async (status, body, melding) => {
    antwoord(status, body);
    aanvragen();
    expect(await screen.findByText(melding)).toBeTruthy();
  });

  it("een onbereikbare dienst", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    aanvragen();
    expect(await screen.findByText(/Aanvragen lukt nu niet/)).toBeTruthy();
  });
});

describe("de eerste beheerder", () => {
  function maak(wachtwoord = "geheim123", herhaling = wachtwoord) {
    render(h(SetupClient));
    vul(/^Gebruikersnaam/, "wpalm");
    vul(/^E-mailadres/, "w@x.nl");
    vul(/^Wachtwoord(?! herhalen)/, wachtwoord);
    vul(/^Wachtwoord herhalen/, herhaling);
    verstuur();
  }

  it("toetst het wachtwoord vooraf", () => {
    maak("kort");
    expect(screen.getByText("Kies een wachtwoord van minimaal 8 tekens.")).toBeTruthy();
    cleanup();
    maak("geheim123", "x");
    expect(screen.getByText("De wachtwoorden komen niet overeen.")).toBeTruthy();
  });

  it("logt in en gaat door naar het koppelen van 2FA; lukt inloggen niet, dan naar het inlogscherm", async () => {
    antwoord(201, {});
    maak();
    await waitFor(() => expect(locatie.href).toBe("/workbench?instellingen=beveiliging"));
    cleanup();
    signIn.mockResolvedValue({ error: "x" });
    maak();
    await waitFor(() => expect(locatie.href).toBe("/login"));
  });

  it.each([
    [409, {}, "Registratie is al gesloten – er bestaat al een account."],
    [422, { detail: "userid ongeldig" }, "Aanmaken mislukt: userid ongeldig."],
  ])("status %i geeft een eigen melding", async (status, body, melding) => {
    antwoord(status, body);
    maak();
    expect(await screen.findByText(melding)).toBeTruthy();
  });

  it("een onbereikbare dienst", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    maak();
    expect(await screen.findByText(/Aanmaken lukt nu niet/)).toBeTruthy();
  });
});
