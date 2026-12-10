// @vitest-environment happy-dom
//
// Beheer › Kennisbank (ADR-019 plan fase 5, 5f; spoor E D6, D8): een stuk toevoegen met versie, datum en soort; een nieuwe
// versie; wijzigen; intrekken met een reden. De api beslist; het formulier toetst vooraf wat verplicht is.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { EigenDocument, Kennisstuk } from "@/lib/documenten";

const api = vi.hoisted(() => ({
  lijstBeheerKennisbank: vi.fn(),
  uploadKennisstuk: vi.fn(),
  wijzigKennisstuk: vi.fn(),
  trekKennisstukIn: vi.fn(),
  haalDocument: vi.fn(),
  lijstBeheerKennisvoorstellen: vi.fn(),
  herbeoordeelKennisstuk: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));
vi.mock("next-auth/react", () => ({ useSession: () => ({ data: { user: { userid: "wpalm" } } }) }));

import { kennisFout } from "@/lib/documenten";
import { KennisbankBeheerPanel } from "./KennisbankBeheerPanel";

const kennis = (over: Partial<Kennisstuk> = {}): Kennisstuk => ({
  versie: "2026-1", datum: "2026-01-15", geldig_tot: null, soort: "handleiding", vervangt: null, vervangen_door: null,
  geupload_door: "wpalm", ingetrokken_op: null, ingetrokken_door: null, intrekreden: null, ...over,
});
const stuk = (over: Partial<EigenDocument> = {}, k: Partial<Kennisstuk> = {}): EigenDocument => ({
  id: "k1", eigenaar: "@kennisbank", scope: "platform", werkgebied_id: null, titel: "Werkinstructie uitstel",
  bestandsnaam: "werkinstructie.pdf", grootte: 2048, paginas: 4, eenheid: "pagina", tokens_geschat: 900, status: "klaar",
  weigerreden: null, geupload_op: null, laatst_gebruikt_op: null, verloopt_op: null, verwijderd_op: null, verwijderd_door: null,
  beelden: null, gesprekken: [], kennisbank: kennis(k), ...over,
});

const rij = (id: string) => screen.getByText((_, el) => el?.getAttribute("data-kennisbank-stuk") === id);
const veld = (attr: string) => document.querySelector(`[${attr}]`) as HTMLInputElement;

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset();
  api.lijstBeheerKennisbank.mockResolvedValue([
    stuk(),
    stuk({ id: "k0", titel: "Werkinstructie uitstel (oud)", status: "ingetrokken" },
      { versie: "2025-1", vervangen_door: "k1", ingetrokken_op: "2026-01-20T10:00:00Z", ingetrokken_door: "wpalm", intrekreden: "nieuwe versie" }),
  ]);
  api.haalDocument.mockResolvedValue(stuk({ status: "klaar" }));
  api.lijstBeheerKennisvoorstellen.mockResolvedValue([]);
});
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("de lijst", () => {
  it("noemt de eisen aan een stuk en de afspraken, ingeklapt", async () => {
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Werkinstructie uitstel");
    const eisen = document.querySelector("[data-kennis-eisen]") as HTMLDetailsElement;
    expect(eisen.open).toBe(false);
    expect(eisen.textContent).toContain("Geen persoonsgegevens");
    expect(eisen.textContent).toContain("vier ogen");
  });

  it("toont versie en datum, en een ingetrokken versie met haar opvolger", async () => {
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Werkinstructie uitstel");
    expect(within(rij("k1")).getByText(/Handleiding · versie 2026-1 · 15 januari 2026 · 4 pagina's · 2 kB · geüpload door wpalm/)).toBeTruthy();
    expect(within(rij("k1")).getByText("Klaar")).toBeTruthy();
    const oud = rij("k0");
    expect(within(oud).getByText("Ingetrokken")).toBeTruthy();
    expect(oud.textContent).toContain("door wpalm: nieuwe versie. Vervangen door Werkinstructie uitstel (versie 2026-1).");
    // Een ingetrokken versie heeft geen handelingen meer.
    expect(within(oud).queryByText("Intrekken…")).toBeNull();
  });

  it("een laadfout met opnieuw proberen; leeg een regel", async () => {
    api.lijstBeheerKennisbank.mockRejectedValueOnce({ status: 503, detail: "api weg" }).mockResolvedValue([]);
    render(h(KennisbankBeheerPanel));
    expect(await screen.findByText("api weg")).toBeTruthy();
    fireEvent.click(screen.getByText("Opnieuw proberen"));
    expect(await screen.findByText("De kennisbank is nog leeg.")).toBeTruthy();
  });
});

describe("toevoegen", () => {
  it("toetst vooraf en stuurt dan bestand, versie, datum en soort", async () => {
    api.uploadKennisstuk.mockResolvedValue(stuk({ id: "k2", titel: "Beleidsregel", status: "ontvangen" }));
    render(h(KennisbankBeheerPanel));
    fireEvent.click(await screen.findByText("Stuk toevoegen"));
    fireEvent.click(screen.getByText("Toevoegen"));
    expect(screen.getByText("Kies een bestand.")).toBeTruthy();
    const bestand = new File(["%PDF-1.4"], "beleid.pdf", { type: "application/pdf" });
    fireEvent.change(veld("data-kennisbank-bestand"), { target: { files: [bestand] } });
    fireEvent.click(screen.getByText("Toevoegen"));
    expect(screen.getByText("Vul de versie in.")).toBeTruthy();
    fireEvent.change(veld("data-kennisbank-versie-veld"), { target: { value: " 3 " } });
    fireEvent.change(veld("data-kennisbank-datum"), { target: { value: "2026-02-01" } });
    fireEvent.change(document.querySelector("[data-kennisbank-soort]") as HTMLSelectElement, { target: { value: "beleid" } });
    // Het begin van de gelding vult de beoordelaar in (ADR-020 R3); een einde ervoor weigert het formulier.
    fireEvent.change(veld("data-kennisbank-geldig-vanaf"), { target: { value: "2026-03-01" } });
    fireEvent.change(veld("data-kennisbank-geldig-tot"), { target: { value: "2026-02-15" } });
    fireEvent.click(screen.getByText("Toevoegen"));
    expect(screen.getByText("Geldig tot ligt voor geldig vanaf.")).toBeTruthy();
    fireEvent.change(veld("data-kennisbank-geldig-tot"), { target: { value: "" } });
    fireEvent.click(screen.getByText("Toevoegen"));
    await waitFor(() => expect(api.uploadKennisstuk).toHaveBeenCalledWith(bestand,
      { versie: "3", datum: "2026-02-01", soort: "beleid", titel: undefined, geldigVanaf: "2026-03-01", geldigTot: undefined,
        vervangt: undefined }));
    expect(await screen.findByText("Beleidsregel wordt verwerkt.")).toBeTruthy();
  });

  it("een fout van de api staat in het formulier", async () => {
    api.uploadKennisstuk.mockRejectedValue({ status: 409, detail: "De kennisbank heeft al 200 stukken." });
    render(h(KennisbankBeheerPanel));
    fireEvent.click(await screen.findByText("Stuk toevoegen"));
    fireEvent.change(veld("data-kennisbank-bestand"), { target: { files: [new File(["x"], "a.pdf")] } });
    fireEvent.change(veld("data-kennisbank-versie-veld"), { target: { value: "1" } });
    fireEvent.change(veld("data-kennisbank-datum"), { target: { value: "2026-02-01" } });
    fireEvent.click(screen.getByText("Toevoegen"));
    expect(await screen.findByText("De kennisbank heeft al 200 stukken.")).toBeTruthy();
    fireEvent.click(screen.getByText("Annuleren"));
    expect(document.querySelector("[data-kennisbank-formulier]")).toBeNull();
  });

  it("een dubbel zegt dat het stuk er al staat", async () => {
    api.uploadKennisstuk.mockResolvedValue({ ...stuk(), bestond: true });
    render(h(KennisbankBeheerPanel));
    fireEvent.click(await screen.findByText("Stuk toevoegen"));
    fireEvent.change(veld("data-kennisbank-bestand"), { target: { files: [new File(["x"], "a.pdf")] } });
    fireEvent.change(veld("data-kennisbank-versie-veld"), { target: { value: "1" } });
    fireEvent.change(veld("data-kennisbank-datum"), { target: { value: "2026-02-01" } });
    fireEvent.click(screen.getByText("Toevoegen"));
    expect(await screen.findByText("Werkinstructie uitstel staat al in de kennisbank.")).toBeTruthy();
    expect(api.haalDocument).not.toHaveBeenCalled();
  });

  it("volgt de verwerking en laadt de lijst als die klaar is", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    api.uploadKennisstuk.mockResolvedValue(stuk({ id: "k2", status: "ontvangen" }));
    api.haalDocument.mockResolvedValueOnce(stuk({ id: "k2", status: "verwerken" })).mockResolvedValue(stuk({ id: "k2" }));
    render(h(KennisbankBeheerPanel));
    fireEvent.click(await screen.findByText("Stuk toevoegen"));
    fireEvent.change(veld("data-kennisbank-bestand"), { target: { files: [new File(["x"], "a.pdf")] } });
    fireEvent.change(veld("data-kennisbank-versie-veld"), { target: { value: "1" } });
    fireEvent.change(veld("data-kennisbank-datum"), { target: { value: "2026-02-01" } });
    fireEvent.click(screen.getByText("Toevoegen"));
    await waitFor(() => expect(api.uploadKennisstuk).toHaveBeenCalled());
    await vi.advanceTimersByTimeAsync(3200);
    await waitFor(() => expect(api.haalDocument).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(api.lijstBeheerKennisbank.mock.calls.length).toBeGreaterThanOrEqual(3));
  });
});

describe("een geldend stuk", () => {
  it("een nieuwe versie vervangt het, met de soort voorgekozen", async () => {
    api.uploadKennisstuk.mockResolvedValue(stuk({ id: "k2", status: "ontvangen" }));
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Werkinstructie uitstel");
    fireEvent.click(within(rij("k1")).getByText("Nieuwe versie…"));
    expect(screen.getByText(/Vervangt versie 2026-1/)).toBeTruthy();
    expect((document.querySelector("[data-kennisbank-soort]") as HTMLSelectElement).value).toBe("handleiding");
    fireEvent.change(veld("data-kennisbank-bestand"), { target: { files: [new File(["x"], "v2.pdf")] } });
    fireEvent.change(veld("data-kennisbank-versie-veld"), { target: { value: "2026-2" } });
    fireEvent.change(veld("data-kennisbank-datum"), { target: { value: "2026-06-01" } });
    fireEvent.change(veld("data-kennisbank-geldig-tot"), { target: { value: "2027-01-01" } });
    fireEvent.click(screen.getByText("Nieuwe versie toevoegen"));
    await waitFor(() => expect(api.uploadKennisstuk).toHaveBeenCalledWith(expect.any(File), {
      versie: "2026-2", datum: "2026-06-01", soort: "handleiding", titel: "Werkinstructie uitstel", geldigTot: "2027-01-01",
      vervangt: "k1" }));
  });

  it("wijzigen stuurt alle velden, en een lege geldigheid wist hem", async () => {
    api.wijzigKennisstuk.mockResolvedValue(stuk({ titel: "Nieuwe titel" }));
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Werkinstructie uitstel");
    fireEvent.click(within(rij("k1")).getByText("Wijzigen…"));
    const formulier = document.querySelector("[data-kennisbank-wijzigformulier]") as HTMLElement;
    const [titel, versie] = within(formulier).getAllByRole("textbox") as HTMLInputElement[];
    fireEvent.change(titel, { target: { value: "" } });
    fireEvent.click(screen.getByText("Opslaan"));
    expect(screen.getByText("Vul de titel in.")).toBeTruthy();
    fireEvent.change(titel, { target: { value: "Nieuwe titel" } });
    fireEvent.change(versie, { target: { value: "2026-1a" } });
    fireEvent.click(screen.getByText("Opslaan"));
    await waitFor(() => expect(api.wijzigKennisstuk).toHaveBeenCalledWith("k1", {
      titel: "Nieuwe titel", versie: "2026-1a", datum: "2026-01-15", soort: "handleiding", eigenaar: "",
      wis_geldig_vanaf: true, wis_geldig_tot: true }));
    expect(await screen.findByText("Nieuwe titel is bijgewerkt.")).toBeTruthy();
  });

  it("intrekken met een optionele reden", async () => {
    api.trekKennisstukIn.mockResolvedValue(stuk({ status: "ingetrokken" }));
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Werkinstructie uitstel");
    fireEvent.click(within(rij("k1")).getByText("Intrekken…"));
    const knop = screen.getByText("Intrekken") as HTMLButtonElement;
    expect(knop.disabled).toBe(false);
    fireEvent.change(document.querySelector("[data-reden]") as HTMLInputElement, { target: { value: "beleid vervallen" } });
    fireEvent.click(knop);
    await waitFor(() => expect(api.trekKennisstukIn).toHaveBeenCalledWith("k1", "beleid vervallen"));
    expect(await screen.findByText("Werkinstructie uitstel is ingetrokken.")).toBeTruthy();
  });

  it("een stuk dat niet meer geldt, zegt dat", async () => {
    api.lijstBeheerKennisbank.mockResolvedValue([stuk({}, { geldig_tot: "2020-01-01" })]);
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Werkinstructie uitstel");
    expect(within(rij("k1")).getByText("Niet meer geldig")).toBeTruthy();
  });
});

describe("de wetsverwijzingen per stuk (plan kennis-retrieval X1c)", () => {
  it("noemt wat niet meer klopt, geel, en wat klopt, gewoon", async () => {
    api.lijstBeheerKennisbank.mockResolvedValue([
      stuk({}, { verwijzingen: { aantal: 5, kloppen_niet: 2, getoetst: true } }),
      stuk({ id: "k2", titel: "Handleiding boeten" }, { verwijzingen: { aantal: 3, kloppen_niet: 0, getoetst: true } }),
      stuk({ id: "k3", titel: "Nog niet getoetst" }, { verwijzingen: { aantal: 0, kloppen_niet: 0, getoetst: false } }),
      stuk({ id: "k4", titel: "Zonder verwijzing" }, { verwijzingen: { aantal: 0, kloppen_niet: 0, getoetst: true } }),
    ]);
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Werkinstructie uitstel");
    const mis = rij("k1").querySelector("[data-kennisbank-verwijzingen]")!;
    expect(mis.getAttribute("data-kennisbank-verwijzingen")).toBe("kloppen-niet");
    expect(mis.textContent).toBe("2 wetsverwijzingen kloppen niet meer (vervallen of vernummerd), van 5");
    expect(rij("k2").textContent).toContain("3 wetsverwijzingen, alle bekend");
    expect(rij("k3").textContent).toContain("nog niet getoetst");
    expect(rij("k4").querySelector("[data-kennisbank-verwijzingen]")).toBeNull();
  });
});

describe("de toets vooraf", () => {
  it("versie, datum en geldigheid", () => {
    expect(kennisFout({ versie: " ", datum: "2026-01-01" })).toBe("Vul de versie in.");
    expect(kennisFout({ versie: "1", datum: "" })).toBe("Vul de datum van het stuk in.");
    expect(kennisFout({ versie: "1", datum: "2026-01-01", geldigTot: "2025-12-31" })).toBe("Geldig tot ligt voor de datum van het stuk.");
    expect(kennisFout({ versie: "1", datum: "2026-01-01", geldigTot: "2026-01-01" })).toBeNull();
    expect(kennisFout({ versie: "1", datum: "2026-01-01", geldigVanaf: "2026-02-01", geldigTot: "2026-01-15" }))
      .toBe("Geldig tot ligt voor geldig vanaf.");
  });
});

describe("actueel houden (plan contenttoets-bronnen, T5, P7)", () => {
  it("toont wat opnieuw bekeken moet worden, filtert erop, en zet het op herbeoordeeld", async () => {
    api.lijstBeheerKennisbank.mockResolvedValue([
      stuk({}, { herbeoordelen_op: "2020-01-01", eigenaar: "Kennisgroep" }),
      stuk({ id: "k2", titel: "Nog lang goed" }, { herbeoordelen_op: "2099-01-01" }),
    ]);
    api.herbeoordeelKennisstuk.mockResolvedValue(stuk({}, { herbeoordelen_op: "2027-12-04" }));
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Nog lang goed");
    expect(rij("k1").textContent).toContain("Herbeoordelen");
    expect(rij("k1").textContent).toContain("eigenaar: Kennisgroep");
    expect(rij("k2").querySelector("[data-kennisbank-herbeoordeeld]")).toBeNull();
    fireEvent.click(document.querySelector('[data-kennisbank-filter="herbeoordelen"]')!);
    expect(document.querySelectorAll("[data-kennisbank-stuk]")).toHaveLength(1);
    fireEvent.click(rij("k1").querySelector("[data-kennisbank-herbeoordeeld]")!);
    await waitFor(() => expect(api.herbeoordeelKennisstuk).toHaveBeenCalledWith("k1"));
    expect(await screen.findByText("Werkinstructie uitstel is opnieuw bekeken.")).toBeTruthy();
    fireEvent.click(document.querySelector('[data-kennisbank-filter="alle"]')!);
  });

  it("zegt het als niets opnieuw bekeken hoeft; een fout staat bij de rij", async () => {
    api.lijstBeheerKennisbank.mockResolvedValue([stuk({}, { herbeoordelen_op: "2020-01-01" })]);
    api.herbeoordeelKennisstuk.mockRejectedValue({ status: 409, message: "Alleen een geldend stuk bekijk je opnieuw." });
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Werkinstructie uitstel");
    fireEvent.click(rij("k1").querySelector("[data-kennisbank-herbeoordeeld]")!);
    expect(await screen.findByText(/geldend stuk|niet bijgewerkt/)).toBeTruthy();
    cleanup();
    api.lijstBeheerKennisbank.mockResolvedValue([stuk()]);
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Werkinstructie uitstel");
    fireEvent.click(document.querySelector('[data-kennisbank-filter="herbeoordelen"]')!);
    expect(screen.getByText(/hoeft nu opnieuw bekeken/)).toBeTruthy();
  });

  it("een zelf gekozen herbeoordeling en de eigenaar gaan mee met wijzigen", async () => {
    api.lijstBeheerKennisbank.mockResolvedValue([stuk({}, { herbeoordelen_op: "2027-01-01", eigenaar: "MT" })]);
    api.wijzigKennisstuk.mockResolvedValue(stuk());
    render(h(KennisbankBeheerPanel));
    await screen.findByText("Werkinstructie uitstel");
    fireEvent.click(rij("k1").querySelector("[data-kennisbank-wijzig]")!);
    fireEvent.change(document.querySelector("[data-wijzig-herbeoordelen]")!, { target: { value: "2026-06-01" } });
    fireEvent.change(document.querySelector("[data-wijzig-eigenaar]")!, { target: { value: "DG" } });
    fireEvent.click(document.querySelector("[data-kennisbank-bewaar]")!);
    await waitFor(() => expect(api.wijzigKennisstuk).toHaveBeenCalledWith("k1", expect.objectContaining({
      eigenaar: "DG", herbeoordelen_op: "2026-06-01" })));
  });
});
