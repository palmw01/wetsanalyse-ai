// @vitest-environment happy-dom
//
// De kop van een werkgebied (naam, status, tabs met tellers, *Bespreek met Lex*, verwijderen in het menu ⋯) en het
// formulier waarmee je de gegevens ter plekke bewerkt: het dossier met naam en thema (met het voorstel van Lex), of de
// versie (peildatum en status). Escape annuleert, Ctrl+Enter slaat op.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { themaGroepen } from "@/lib/tooiThemas";
import type { Werkgebied } from "@/lib/types";

const api = vi.hoisted(() => ({ haalThemaVoorstel: vi.fn(), exporteerWerkgebied: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));
const project = vi.hoisted(() => ({ waarde: {} as Record<string, unknown> }));
vi.mock("@/components/werkgebieden/WerkgebiedProject", () => ({ useWerkgebied: () => project.waarde }));

import { GegevensFormulier, ProjectKop, datum } from "./ProjectKop";

const wg = (over: Partial<Werkgebied> = {}) => ({
  id: "wg1", naam: "Box 3", status: "actief", gewijzigd: "2026-11-30T10:00:00Z", peildatum: "2026-01-01",
  aangemaakt_door: "ada", bronnen: [{ id: "b1" }, { id: "b2" }], aanleiding: "Wetswijziging", context: "", doel: "",
  analysevraag: "Wie betaalt?", praktijkvoorbeeld: "", afbakening: "", gebeurtenis: "heffing", thema: "", ...over,
}) as unknown as Werkgebied;
const [eerste] = themaGroepen();

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset();
  api.haalThemaVoorstel.mockResolvedValue({ rechtsgebieden: ["belastingrecht"], voorstel: [{ thema: eerste.hoofd.uri, label: eerste.hoofd.label }] });
});
afterEach(() => cleanup());

describe("de kop", () => {
  it("naam, status, peildatum, tabs met tellers en de knoppen", () => {
    const verwijder = vi.fn();
    project.waarde = { wg: wg(), verwijder, stand: { gesprekken: [{ id: "g1" }, { id: "g2" }, { id: "g3" }] } };
    render(h(ProjectKop, { tab: "bronnen" }));
    expect(screen.getAllByText("Box 3").length).toBeGreaterThan(0);
    expect(screen.getByText("Actief")).toBeTruthy();
    expect(screen.getByText(/Peildatum /)).toBeTruthy();
    expect(screen.getByText("Aangemaakt door ada")).toBeTruthy();
    // *Bespreek met Lex* over het werkgebied, geen *Nieuw gesprek* (9 dec 2026).
    expect(screen.queryByText("Nieuw gesprek")).toBeNull();
    const bespreek = document.querySelector("[data-vraag-lex]");
    expect(bespreek?.textContent).toBe("Bespreek met Lex");
    expect(new URL(bespreek!.getAttribute("href")!, "http://x").searchParams.get("vraag")).toBe("werkgebied:wg1");
    expect(document.querySelector("[data-kop-dossier]")).toBeNull();
    expect(screen.queryByText("Dossier")).toBeNull();
    expect(screen.queryByText("Gegevens bewerken")).toBeNull();
    const tabs = within(screen.getByRole("navigation", { name: "Werkgebied" }));
    expect(tabs.getByText(/Gesprekken/).textContent).toContain("3");
    expect(tabs.getByText(/Bronnen/).textContent).toContain("2");
    fireEvent.click(screen.getByLabelText("Meer voor dit werkgebied"));
    // Eén regel *Exporteren* die openklapt naar PDF en JSON (9 dec 2026), in hetzelfde menu ⋯; verwijderen onderaan.
    const menu = within(screen.getByRole("menu"));
    expect(menu.queryByText("Download als Markdown")).toBeNull();
    expect(menu.queryByText("PDF")).toBeNull();
    const exporteren = menu.getByRole("menuitem", { name: /Exporteren/ });
    expect(exporteren.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(exporteren);
    expect(exporteren.getAttribute("aria-expanded")).toBe("true");
    expect(menu.getAllByRole("menuitem").map((m) => m.textContent?.trim()).slice(0, 3)).toEqual(["Exporteren", "PDF", "JSON"]);
    expect(screen.queryByRole("button", { name: "Exporteren" })).toBeNull();
    fireEvent.click(menu.getByText("Verwijderen"));
    fireEvent.click(menu.getByText("Verwijderen?"));
    expect(verwijder).toHaveBeenCalled();
  });

  it("op het overzicht staat de tab niet in het kruimelpad; zonder peildatum geen peildatum", () => {
    project.waarde = { wg: wg({ peildatum: null } as Partial<Werkgebied>), verwijder: vi.fn(), stand: {} };
    render(h(ProjectKop, { tab: "overzicht" }));
    expect(screen.queryByText(/Peildatum /)).toBeNull();
    expect(datum(undefined)).toBe("");
  });
});

describe("het formulier", () => {
  it("het dossier: naam, velden en het thema dat Lex voorstelt; Opslaan stuurt het hele blok", async () => {
    const onBewaar = vi.fn().mockResolvedValue(undefined), onOnbewaard = vi.fn();
    render(h(GegevensFormulier, { wg: wg(), onBewaar, onSluit: vi.fn(), onOnbewaard }));
    expect((screen.getByText("Opslaan") as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByDisplayValue("Box 3"), { target: { value: "  Box 3 sparen " } });
    expect(onOnbewaard).toHaveBeenLastCalledWith(true);
    fireEvent.change(screen.getByDisplayValue("heffing"), { target: { value: "aanslag" } });
    // Aanleiding, context en doel horen bij de startactiviteiten, niet bij de analyseopdracht (9 dec 2026).
    expect(screen.queryByDisplayValue("Wetswijziging")).toBeNull();
    fireEvent.change(screen.getByDisplayValue("Wie betaalt?"), { target: { value: "Wie betaalt de aanslag?" } });
    expect(await screen.findByText(/uit belastingrecht/)).toBeTruthy();
    fireEvent.click(screen.getByText("Overnemen"));
    expect(document.querySelector("[data-thema-voorstel]")).toBeNull();
    fireEvent.click(screen.getByText("Opslaan"));
    await waitFor(() => expect(onBewaar).toHaveBeenCalled());
    expect(onBewaar.mock.calls[0][0]).not.toHaveProperty("aanleiding");
    expect(onBewaar.mock.calls[0][0]).toMatchObject({ naam: "Box 3 sparen", gebeurtenis: "aanslag", analysevraag: "Wie betaalt de aanslag?", thema: eerste.hoofd.uri });
  });

  it("de versie: peildatum en status; leeg zet de peildatum terug; Ctrl+Enter slaat op", async () => {
    const onBewaar = vi.fn().mockResolvedValue(undefined);
    render(h(GegevensFormulier, { wg: wg(), deel: "versie", onBewaar, onSluit: vi.fn() }));
    expect(screen.queryByDisplayValue("Box 3")).toBeNull();
    fireEvent.change(screen.getByLabelText(/^Peildatum/), { target: { value: "" } });
    fireEvent.change(screen.getByLabelText(/^Status/), { target: { value: "afgerond" } });
    const form = document.querySelector("[data-gegevens-formulier]") as HTMLFormElement;
    form.requestSubmit = () => fireEvent.submit(form);
    fireEvent.keyDown(form, { key: "Enter", ctrlKey: true });
    await waitFor(() => expect(onBewaar).toHaveBeenCalledWith({ peildatum: null, status: "afgerond" }));
  });

  it("de praktijkvoorbeelden als lijst (G7): ids blijven, op volgorde, nieuw en verwijderd; geen los veld erbij", async () => {
    const onBewaar = vi.fn().mockResolvedValue(undefined);
    render(h(GegevensFormulier, { wg: wg({ praktijkvoorbeeld: "Sanne vraagt uitstel",
      praktijkvoorbeelden: [{ id: "p1", tekst: "Sanne vraagt uitstel" }, { id: "p2", tekst: "Ahmed betaalt te laat" }] }),
    onBewaar, onSluit: vi.fn() }));
    expect(screen.getByLabelText("Praktijkvoorbeeld 1")).toHaveProperty("value", "Sanne vraagt uitstel");
    fireEvent.click(screen.getByLabelText("Praktijkvoorbeeld 2 eerder"));
    fireEvent.click(screen.getByText(/Nog een voorbeeld/));
    fireEvent.change(screen.getByLabelText("Praktijkvoorbeeld 3"), { target: { value: " Een bedrijf in surseance " } });
    fireEvent.click(screen.getByLabelText("Praktijkvoorbeeld 2 verwijderen"));
    fireEvent.click(screen.getByText("Opslaan"));
    await waitFor(() => expect(onBewaar).toHaveBeenCalled());
    const w = onBewaar.mock.calls[0][0];
    expect(w.praktijkvoorbeelden).toEqual([{ id: "p2", tekst: "Ahmed betaalt te laat" }, { tekst: "Een bedrijf in surseance" }]);
    expect(w).not.toHaveProperty("praktijkvoorbeeld");
  });

  it("Escape annuleert; zonder naam slaat het niets op", () => {
    const onBewaar = vi.fn(), onSluit = vi.fn();
    render(h(GegevensFormulier, { wg: wg(), onBewaar, onSluit }));
    fireEvent.change(screen.getByDisplayValue("Box 3"), { target: { value: " " } });
    fireEvent.submit(document.querySelector("[data-gegevens-formulier]")!);
    expect(onBewaar).not.toHaveBeenCalled();
    fireEvent.keyDown(document.querySelector("[data-gegevens-formulier]")!, { key: "Escape" });
    expect(onSluit).toHaveBeenCalled();
  });
});
