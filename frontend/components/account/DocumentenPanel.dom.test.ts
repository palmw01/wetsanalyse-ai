// @vitest-environment happy-dom
//
// *Mijn documenten* (ADR-019 D9) met het delen achteraf (plan fase 5, 5e): een klaar privé-document deel je in een
// werkgebied met de melding, een gedeeld document maak je weer privé.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { EigenDocument } from "@/lib/documenten";

const api = vi.hoisted(() => ({
  lijstDocumenten: vi.fn(), lijstGesprekken: vi.fn(), lijstWerkgebieden: vi.fn(), deelDocument: vi.fn(),
  maakDocumentPrive: vi.fn(), verwijderDocument: vi.fn(),
  foutTekst: (_e: unknown, standaard: string) => standaard,
}));
vi.mock("@/lib/api", () => api);
vi.mock("next/link", () => ({ default: ({ href, children }: { href: string; children: unknown }) => h("a", { href }, children as never) }));

import { DocumentenPanel } from "./DocumentenPanel";

const doc = (over: Partial<EigenDocument> = {}): EigenDocument => ({
  id: "d1", eigenaar: "ada", scope: "gebruiker", werkgebied_id: null, titel: "Werkinstructie", bestandsnaam: "wi.pdf",
  grootte: 2048, paginas: 3, eenheid: "pagina", tokens_geschat: 900, status: "klaar", weigerreden: null,
  geupload_op: "2026-12-03T10:00:00+00:00", laatst_gebruikt_op: null, verloopt_op: null, verwijderd_op: null,
  verwijderd_door: null, beelden: null, gesprekken: [], ...over,
});

afterEach(() => { cleanup(); vi.clearAllMocks(); });

function begin(docs: EigenDocument[]) {
  api.lijstDocumenten.mockResolvedValue(docs);
  api.lijstGesprekken.mockResolvedValue([]);
  api.lijstWerkgebieden.mockResolvedValue([{ id: "wg1", naam: "Invordering" }, { id: "wg2", naam: "Termijnen" }]);
  return render(h(DocumentenPanel));
}

describe("Mijn documenten: delen in een werkgebied", () => {
  it("deelt een privé-document in het gekozen werkgebied, met de melding", async () => {
    api.deelDocument.mockResolvedValue(doc({ scope: "werkgebied", werkgebied_id: "wg2" }));
    const { container } = begin([doc(), doc({ id: "d2", titel: "Bezig", status: "verwerken" })]);
    await screen.findByText("Werkinstructie");
    // Alleen een klaar document kun je delen.
    expect(container.querySelectorAll("[data-delen-start]").length).toBe(1);
    fireEvent.click(screen.getByText("Delen in werkgebied"));
    const keuze = await waitFor(() => container.querySelector("[data-delen-keuze] select") as HTMLSelectElement);
    expect(container.querySelector("[data-delen-melding]")!.textContent).toContain("Iedere gebruiker van Lex kan dit document lezen.");
    fireEvent.change(keuze, { target: { value: "wg2" } });
    fireEvent.click(screen.getByText("Delen"));
    await waitFor(() => expect(api.deelDocument).toHaveBeenCalledWith("d1", "wg2"));
    expect(await screen.findByText(/Werkinstructie is gedeeld in Termijnen/)).toBeTruthy();
    const rij = container.querySelector("[data-document-rij='d1']")!;
    expect(rij.querySelector("[data-document-gedeeld]")!.textContent).toContain("Gedeeld in Termijnen");
    expect(rij.textContent).toContain("Maak privé");
    expect(rij.querySelector("[data-delen-start]")).toBeNull();
  });

  it("een gedeeld document maak je weer privé met een tweede klik", async () => {
    api.maakDocumentPrive.mockResolvedValue(doc());
    const { container } = begin([doc({ scope: "werkgebied", werkgebied_id: "wg1" })]);
    await screen.findByText(/Gedeeld in Invordering/);
    fireEvent.click(screen.getByText("Maak privé"));
    fireEvent.click(await screen.findByText("Weer privé?"));
    await waitFor(() => expect(api.maakDocumentPrive).toHaveBeenCalledWith("d1"));
    expect(await screen.findByText("Werkinstructie is weer privé.")).toBeTruthy();
    expect(container.querySelector("[data-document-gedeeld]")).toBeNull();
  });

  it("een weigering (403) staat in de keuze; annuleren sluit hem", async () => {
    api.deelDocument.mockRejectedValue({ status: 403 });
    const { container } = begin([doc()]);
    fireEvent.click(await screen.findByText("Delen in werkgebied"));
    fireEvent.click(await screen.findByText("Delen"));
    expect(await screen.findByText("Het document is niet gedeeld.")).toBeTruthy();
    fireEvent.click(screen.getByText("Annuleren"));
    expect(container.querySelector("[data-delen-keuze]")).toBeNull();
  });

  it("privé maken dat mislukt, zegt dat", async () => {
    api.maakDocumentPrive.mockRejectedValue(new Error("nee"));
    begin([doc({ scope: "werkgebied", werkgebied_id: "wg9" })]);
    await screen.findByText(/Gedeeld in het werkgebied/);
    fireEvent.click(screen.getByText("Maak privé"));
    fireEvent.click(await screen.findByText("Weer privé?"));
    expect(await screen.findByText("Het document is niet privé gemaakt.")).toBeTruthy();
  });

  it("zonder werkgebieden zegt de keuze dat", async () => {
    api.lijstDocumenten.mockResolvedValue([doc()]);
    api.lijstGesprekken.mockResolvedValue([]);
    api.lijstWerkgebieden.mockRejectedValue(new Error("weg"));
    render(h(DocumentenPanel));
    fireEvent.click(await screen.findByText("Delen in werkgebied"));
    expect(await screen.findByText(/nog geen werkgebied om in te delen/)).toBeTruthy();
  });
});
