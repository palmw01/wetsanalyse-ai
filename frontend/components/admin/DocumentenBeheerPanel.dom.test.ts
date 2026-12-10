// @vitest-environment happy-dom
//
// Beheer › Documenten (ADR-019 D9): de som per eigenaar, alle documenten met een filter, verwijderen met een optionele
// reden, de limieten binnen het maximum van de api, en de audit met zijn filters.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { DocumentBeleid, EigenDocument } from "@/lib/documenten";

const api = vi.hoisted(() => ({
  lijstBeheerDocumenten: vi.fn(),
  beheerVerwijderDocument: vi.fn(),
  beheerVerwijderDocumentenVan: vi.fn(),
  haalDocumentInstellingen: vi.fn(),
  zetDocumentInstellingen: vi.fn(),
  haalDocumentAudit: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { DocumentenBeheerPanel } from "./DocumentenBeheerPanel";

const doc = (over: Partial<EigenDocument> = {}): EigenDocument => ({
  id: "d1", eigenaar: "ada", scope: "gebruiker", werkgebied_id: null, titel: "notitie", bestandsnaam: "notitie.pdf", grootte: 2 * 1024 * 1024, paginas: 3,
  eenheid: "pagina", tokens_geschat: 900, status: "klaar", weigerreden: null, geupload_op: null, laatst_gebruikt_op: null,
  verloopt_op: "2026-12-31T10:00:00Z", verwijderd_op: null, verwijderd_door: null, beelden: null, gesprekken: ["g1"], ...over,
});
const beleid: DocumentBeleid = { max_mb: 20, max_paginas: 200, max_per_gesprek: 5, max_per_gebruiker: 50, max_mb_per_gebruiker: 200, bewaardagen: 30, max_kennisbank: 200, max_mb_kennisbank: 2000 };
const maximum: DocumentBeleid = { ...beleid, max_mb: 50, bewaardagen: 365 };

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset();
  api.lijstBeheerDocumenten.mockResolvedValue({
    documenten: [doc(), doc({ id: "d2", eigenaar: "bob", titel: "memo", grootte: 500, status: "geweigerd", paginas: null, verloopt_op: null, gesprekken: [] })],
    per_eigenaar: [{ eigenaar: "ada", aantal: 1, grootte: 2 * 1024 * 1024 }, { eigenaar: "bob", aantal: 1, grootte: 500 }],
  });
  api.haalDocumentInstellingen.mockResolvedValue({ beleid, standaard: null, maximum });
  api.haalDocumentAudit.mockResolvedValue([
    { id: 1, document_id: "d1", eigenaar: "ada", actie: "geupload", actor: "ada", rol: "analist", reden: null, tijdstip: "2026-11-30T10:00:00Z" },
    { id: 2, document_id: null, eigenaar: null, actie: "beleid", actor: "wpalm", rol: "", reden: "meer ruimte", tijdstip: null },
  ]);
});
afterEach(() => cleanup());

describe("de documenten", () => {
  it("toont de som per eigenaar en elk document met zijn metadata, nooit de inhoud", async () => {
    render(h(DocumentenBeheerPanel));
    const ada = await screen.findByText((_, el) => el?.getAttribute("data-document-eigenaar") === "ada");
    expect(within(ada).getByText(/1 document · 2 MB/)).toBeTruthy();
    const notitie = screen.getByText((_, el) => el?.getAttribute("data-beheer-document") === "d1");
    expect(within(notitie).getByText(/ada · 2 MB · 3 pagina's · in 1 gesprek · verloopt/)).toBeTruthy();
    expect(within(notitie).getByText("Klaar")).toBeTruthy();
    const memo = screen.getByText((_, el) => el?.getAttribute("data-beheer-document") === "d2");
    expect(within(memo).getByText("bob · 500 bytes · in 0 gesprekken")).toBeTruthy();
  });

  it("het filter op gebruiker toont alleen zijn documenten", async () => {
    render(h(DocumentenBeheerPanel));
    fireEvent.change(await screen.findByLabelText("Filter op gebruiker"), { target: { value: "bob" } });
    expect(screen.queryByText("notitie")).toBeNull();
    expect(screen.getByText("memo")).toBeTruthy();
  });

  it("zonder documenten een lege regel; een laadfout met opnieuw proberen", async () => {
    api.lijstBeheerDocumenten.mockRejectedValueOnce({ status: 503, detail: "api weg" }).mockResolvedValue({ documenten: [], per_eigenaar: [] });
    render(h(DocumentenBeheerPanel));
    expect(await screen.findByText("api weg")).toBeTruthy();
    fireEvent.click(screen.getAllByText("Opnieuw proberen")[0]);
    expect(await screen.findByText("Nog geen documenten.")).toBeTruthy();
    expect(screen.getByText("Geen documenten.")).toBeTruthy();
  });
});

describe("verwijderen, met of zonder reden", () => {
  it("één document: zonder reden kan het, met een reden gaat die mee; daarna een melding en de audit opnieuw", async () => {
    api.beheerVerwijderDocument.mockResolvedValue(undefined);
    render(h(DocumentenBeheerPanel));
    fireEvent.click(await screen.findByLabelText("notitie verwijderen"));
    const knop = screen.getByText("Verwijderen (niet terug te halen)") as HTMLButtonElement;
    expect(knop.disabled).toBe(false);
    fireEvent.change(screen.getByLabelText(/Reden/), { target: { value: " AVG " } });
    fireEvent.click(knop);
    expect(await screen.findByText("notitie is verwijderd.")).toBeTruthy();
    expect(api.beheerVerwijderDocument).toHaveBeenCalledWith("d1", "AVG");
    await waitFor(() => expect(api.haalDocumentAudit).toHaveBeenCalledTimes(2));
  });

  it("alles van een gebruiker, en een weigering laat het veld open met de fout", async () => {
    api.beheerVerwijderDocumentenVan.mockRejectedValueOnce({ status: 403, detail: "2FA nodig" }).mockResolvedValue(["d1", "d3"]);
    render(h(DocumentenBeheerPanel));
    fireEvent.click(await screen.findByLabelText("Alles van ada verwijderen"));
    fireEvent.change(screen.getByLabelText(/Reden/), { target: { value: "vertrek" } });
    fireEvent.click(screen.getByText("Alles verwijderen (niet terug te halen)"));
    expect(await screen.findByText("2FA nodig")).toBeTruthy();
    fireEvent.click(screen.getByText("Alles verwijderen (niet terug te halen)"));
    expect(await screen.findByText("2 documenten van ada verwijderd.")).toBeTruthy();
    expect(api.beheerVerwijderDocumentenVan).toHaveBeenLastCalledWith("ada", "vertrek");
  });

  it("zonder reden gaat een lege reden mee", async () => {
    api.beheerVerwijderDocument.mockResolvedValue(undefined);
    render(h(DocumentenBeheerPanel));
    fireEvent.click(await screen.findByLabelText("notitie verwijderen"));
    fireEvent.click(screen.getByText("Verwijderen (niet terug te halen)"));
    expect(await screen.findByText("notitie is verwijderd.")).toBeTruthy();
    expect(api.beheerVerwijderDocument).toHaveBeenCalledWith("d1", "");
  });

  it("annuleren klapt het veld weer dicht", async () => {
    render(h(DocumentenBeheerPanel));
    fireEvent.click(await screen.findByLabelText("notitie verwijderen"));
    fireEvent.click(screen.getByText("Annuleren"));
    expect(screen.queryByLabelText(/Reden/)).toBeNull();
  });
});

describe("de limieten", () => {
  const veld = (k: keyof DocumentBeleid) => document.querySelector<HTMLInputElement>(`[data-beleid="${k}"]`)!;

  it("slaat alleen op wat veranderde", async () => {
    api.zetDocumentInstellingen.mockResolvedValue({ ...beleid, bewaardagen: 60 });
    render(h(DocumentenBeheerPanel));
    await screen.findByText("Hoogstens 365");
    fireEvent.change(veld("bewaardagen"), { target: { value: "60" } });
    fireEvent.click(screen.getByText("Opslaan"));
    expect(await screen.findByText("De instellingen zijn opgeslagen.")).toBeTruthy();
    expect(api.zetDocumentInstellingen).toHaveBeenCalledWith({ bewaardagen: 60 });
  });

  it("niets gewijzigd, geen geheel getal of boven het maximum: geen verzoek, wel een reden", async () => {
    render(h(DocumentenBeheerPanel));
    await screen.findByText("Hoogstens 365");
    fireEvent.click(screen.getByText("Opslaan"));
    expect(await screen.findByText("Er is niets gewijzigd.")).toBeTruthy();
    fireEvent.change(veld("max_mb"), { target: { value: "2,5" } });
    fireEvent.click(screen.getByText("Opslaan"));
    expect(await screen.findByText("Grootte per document: vul een heel getal in.")).toBeTruthy();
    fireEvent.change(veld("max_mb"), { target: { value: "99" } });
    fireEvent.click(screen.getByText("Opslaan"));
    expect(await screen.findByText("Grootte per document: kies een waarde tussen 1 en 50.")).toBeTruthy();
    expect(api.zetDocumentInstellingen).not.toHaveBeenCalled();
  });

  it("een mislukte opslag en een laadfout zeggen het", async () => {
    api.zetDocumentInstellingen.mockRejectedValue({ status: 403, detail: "2FA nodig" });
    render(h(DocumentenBeheerPanel));
    await screen.findByText("Hoogstens 365");
    fireEvent.change(veld("max_paginas"), { target: { value: "100" } });
    fireEvent.click(screen.getByText("Opslaan"));
    expect(await screen.findByText("2FA nodig")).toBeTruthy();
  });
});

describe("de audit", () => {
  it("toont wie wat deed, en filtert op gebruiker en handeling", async () => {
    render(h(DocumentenBeheerPanel));
    expect(await screen.findByText(/door ada \(analist\)/)).toBeTruthy();
    expect(screen.getByText(/eigenaar ada/)).toBeTruthy();
    expect(screen.getByText("reden: meer ruimte")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Audit filteren op handeling"), { target: { value: "verwijderd" } });
    await waitFor(() => expect(api.haalDocumentAudit).toHaveBeenLastCalledWith({ eigenaar: "", actie: "verwijderd" }));
    api.haalDocumentAudit.mockResolvedValue([]);
    fireEvent.change(screen.getByLabelText("Audit filteren op gebruiker"), { target: { value: "bob" } });
    expect(await screen.findByText("Geen regels.")).toBeTruthy();
    expect(api.haalDocumentAudit).toHaveBeenLastCalledWith({ eigenaar: "bob", actie: "verwijderd" });
  });

  it("een fout in de audit met opnieuw proberen", async () => {
    api.haalDocumentAudit.mockRejectedValueOnce({ status: 500, detail: "audit stuk" });
    render(h(DocumentenBeheerPanel));
    expect(await screen.findByText("audit stuk")).toBeTruthy();
    fireEvent.click(screen.getByText("Opnieuw proberen"));
    expect(await screen.findByText("reden: meer ruimte")).toBeTruthy();
  });
});
