// @vitest-environment happy-dom
//
// Berichtenbeheer (release notes en aankondigingen) met de editor, en de feedbacklijst: laden per pagina, publiceren,
// verwijderen met een tweede klik, en wat er na een fout in beeld blijft.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AdminBerichtOut } from "@/lib/types";

const api = vi.hoisted(() => ({
  listAlleBerichten: vi.fn(),
  zetPublicatie: vi.fn(),
  verwijderBericht: vi.fn(),
  maakBericht: vi.fn(),
  updateBericht: vi.fn(),
  getFeedback: vi.fn(),
  markeerFeedbackGezien: vi.fn(),
  verwijderFeedback: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { BerichtenBeheerPanel } from "./BerichtenBeheerPanel";
import { FeedbackLijstClient } from "./FeedbackLijstClient";

const bericht = (over: Partial<AdminBerichtOut> = {}): AdminBerichtOut => ({
  id: 1, titel: "Nieuw: documenten", inhoud: "Je kunt nu **PDF's** toevoegen.", type: "update", versie: "v1.30.0",
  gepubliceerd: false, gepubliceerd_op: null, created: "2026-12-01T10:00:00Z", updated: "2026-12-01T10:00:00Z",
  aangemaakt_door: "wpalm", ...over,
});

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset();
  api.markeerFeedbackGezien.mockResolvedValue(undefined);
});
afterEach(() => cleanup());

describe("berichtenbeheer", () => {
  it("klapt een bericht open met de inhoud en zet het gepubliceerd", async () => {
    api.listAlleBerichten.mockResolvedValue({ items: [bericht()], totaal: 1, pagina: 1, per_pagina: 20 });
    api.zetPublicatie.mockResolvedValue(bericht({ gepubliceerd: true }));
    render(h(BerichtenBeheerPanel));
    expect(await screen.findByText("Concept")).toBeTruthy();
    expect(screen.getByText("v1.30.0")).toBeTruthy();
    const kop = screen.getByRole("button", { expanded: false });
    fireEvent.click(kop);
    expect(screen.getByText("PDF's")).toBeTruthy();
    fireEvent.click(screen.getByText("Publiceren"));
    await waitFor(() => expect(api.zetPublicatie).toHaveBeenCalledWith(1, true));
    expect(api.listAlleBerichten).toHaveBeenLastCalledWith(1, 20);
    fireEvent.click(kop);
    expect(screen.queryByText("PDF's")).toBeNull();
  });

  it("een gepubliceerd bericht kun je depubliceren en verwijderen", async () => {
    api.listAlleBerichten.mockResolvedValue({ items: [bericht({ gepubliceerd: true, versie: null })], totaal: 1, pagina: 1, per_pagina: 20 });
    api.zetPublicatie.mockRejectedValue({ status: 500, detail: "stuk" });
    api.verwijderBericht.mockResolvedValue(undefined);
    render(h(BerichtenBeheerPanel));
    fireEvent.click(await screen.findByText("Nieuw: documenten"));
    expect(screen.getByText("Gepubliceerd")).toBeTruthy();
    fireEvent.click(screen.getByText("Depubliceren"));
    expect(await screen.findByText("stuk (500)")).toBeTruthy();
    fireEvent.click(screen.getByText("Verwijderen"));
    fireEvent.click(screen.getByText("Definitief verwijderen?"));
    await waitFor(() => expect(api.verwijderBericht).toHaveBeenCalledWith(1));
  });

  it("bladert per twintig en toont een lege lijst na een laadfout", async () => {
    api.listAlleBerichten.mockResolvedValueOnce({ items: [bericht()], totaal: 45, pagina: 1, per_pagina: 20 })
      .mockRejectedValueOnce({ status: 503, detail: "api weg" });
    render(h(BerichtenBeheerPanel));
    expect(await screen.findByText("1–20 van 45")).toBeTruthy();
    fireEvent.click(screen.getByText("Volgende"));
    expect(await screen.findByText("api weg (503)")).toBeTruthy();
    expect(api.listAlleBerichten).toHaveBeenLastCalledWith(2, 20);
    expect(screen.getByText("Nog geen berichten.")).toBeTruthy();
  });

  it("een nieuw bericht: trimt de velden, toont een preview en slaat op als concept", async () => {
    api.listAlleBerichten.mockResolvedValue({ items: [], totaal: 0, pagina: 1, per_pagina: 20 });
    api.maakBericht.mockResolvedValue(bericht());
    render(h(BerichtenBeheerPanel));
    fireEvent.click(await screen.findByText("Nieuw bericht"));
    fireEvent.change(screen.getByPlaceholderText(/Wat is er veranderd/), { target: { value: " Titel " } });
    fireEvent.change(screen.getByPlaceholderText(/bijv\. v1\.3\.0/), { target: { value: "  " } });
    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "kritiek" } });
    fireEvent.keyDown(screen.getByRole("tab", { name: "Bewerken" }), { key: "ArrowRight" });
    expect(screen.getByText("Schrijf inhoud om een preview te zien.")).toBeTruthy();
    fireEvent.keyDown(screen.getByRole("tab", { name: "Preview" }), { key: "ArrowLeft" });
    fireEvent.change(screen.getByPlaceholderText(/Max 2 zinnen/), { target: { value: " Let **op** " } });
    // Een klik op een tab wisselt alleen de weergave en stuurt het (geldige) formulier niet in (Tabs: type="button").
    fireEvent.click(screen.getByRole("tab", { name: "Preview" }));
    expect(api.maakBericht).not.toHaveBeenCalled();
    expect(screen.getByText("op").tagName).toBe("STRONG");
    fireEvent.click(screen.getByText("Concept aanmaken"));
    await waitFor(() => expect(api.maakBericht).toHaveBeenCalledWith({ titel: "Titel", inhoud: "Let **op**", type: "kritiek", versie: null }));
    expect(await screen.findByText("Berichten beheren")).toBeTruthy();
  });

  it("bewerken van een bestaand bericht; een fout houdt de editor open, annuleren gaat terug", async () => {
    api.listAlleBerichten.mockResolvedValue({ items: [bericht()], totaal: 1, pagina: 1, per_pagina: 20 });
    api.updateBericht.mockRejectedValue({ status: 422, detail: "te lang" });
    render(h(BerichtenBeheerPanel));
    fireEvent.click(await screen.findByText("Nieuw: documenten"));
    fireEvent.click(screen.getByText("Bewerken"));
    expect(screen.getByText("Bericht bewerken")).toBeTruthy();
    expect(screen.getByDisplayValue("v1.30.0")).toBeTruthy();
    fireEvent.click(screen.getByText("Wijzigingen opslaan"));
    expect(await screen.findByText("te lang (422)")).toBeTruthy();
    expect(api.updateBericht).toHaveBeenCalledWith(1, expect.objectContaining({ titel: "Nieuw: documenten", versie: "v1.30.0" }));
    fireEvent.click(screen.getByText("Annuleren"));
    expect(await screen.findByText("Berichten beheren")).toBeTruthy();
  });
});

describe("feedback", () => {
  const item = (id: number, over = {}) => ({
    id, client_id: "webapp", userid: "ada", categorie: "verbeteridee", tekst: `Idee ${id}`, pagina: "/workbench",
    created: `2026-12-0${id}T10:00:00Z`, ...over,
  });

  it("toont de items, en markeert gezien tot het nieuwste item", async () => {
    api.getFeedback.mockResolvedValue({ items: [item(2), item(1, { categorie: "anders", pagina: null })], totaal: 2 });
    render(h(FeedbackLijstClient));
    expect(await screen.findByText("Idee 2")).toBeTruthy();
    expect(screen.getByText("Verbeteridee")).toBeTruthy();
    expect(screen.getByText("anders")).toBeTruthy();
    expect(screen.getAllByText("/workbench")).toHaveLength(1);
    expect(api.getFeedback).toHaveBeenCalledWith(0, 50);
    expect(api.markeerFeedbackGezien).toHaveBeenCalledWith("2026-12-02T10:00:00Z");
  });

  it("verwijderen haalt het item weg; een fout komt in beeld", async () => {
    api.getFeedback.mockResolvedValue({ items: [item(1), item(2)], totaal: 2 });
    api.verwijderFeedback.mockResolvedValueOnce(undefined).mockRejectedValueOnce({ status: 404, detail: "al weg" });
    render(h(FeedbackLijstClient));
    fireEvent.click(await screen.findByLabelText("Feedbackbericht #1 verwijderen"));
    fireEvent.click(screen.getByText("Verwijderen?"));
    await waitFor(() => expect(screen.queryByText("Idee 1")).toBeNull());
    fireEvent.click(screen.getByLabelText("Feedbackbericht #2 verwijderen"));
    fireEvent.click(screen.getByText("Verwijderen?"));
    expect(await screen.findByText("al weg (404)")).toBeTruthy();
  });

  it("leeg, bladeren zonder markeren, en een laadfout", async () => {
    api.getFeedback.mockResolvedValueOnce({ items: [item(1)], totaal: 120 })
      .mockResolvedValueOnce({ items: [], totaal: 120 })
      .mockRejectedValueOnce({ status: 500, detail: "stuk" });
    render(h(FeedbackLijstClient));
    fireEvent.click(await screen.findByText("Volgende"));
    expect(await screen.findByText("Nog geen feedback ingezonden.")).toBeTruthy();
    expect(api.getFeedback).toHaveBeenLastCalledWith(50, 50);
    expect(api.markeerFeedbackGezien).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByText("Volgende"));
    expect(await screen.findByText("stuk (500)")).toBeTruthy();
  });
});
