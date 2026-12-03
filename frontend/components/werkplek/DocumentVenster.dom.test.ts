// @vitest-environment happy-dom
//
// Het documentvenster bij een stuk uit de kennisbank (ADR-019 plan fase 5, 5f; meting kennisbank 3 dec 2026): het heet
// "Kennisbank", niet "Eigen document", met versie en datum; een ingetrokken versie blijft te lezen voor een oud citaat.
import { cleanup, render, screen } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { EigenDocument } from "@/lib/documenten";

const api = vi.hoisted(() => ({ haalDocument: vi.fn(), haalDocumentPaginas: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { DocumentVenster } from "./DocumentVenster";

const doc = (over: Partial<EigenDocument> = {}): EigenDocument => ({
  id: "k1", eigenaar: "@kennisbank", scope: "platform", werkgebied_id: null, titel: "Werkinstructie uitstel",
  bestandsnaam: "werkinstructie.md", grootte: 512, paginas: 2, eenheid: "blok", tokens_geschat: 100, status: "klaar",
  weigerreden: null, geupload_op: null, laatst_gebruikt_op: null, verloopt_op: null, verwijderd_op: null, verwijderd_door: null,
  beelden: null, gesprekken: [],
  kennisbank: { versie: "2026-2", datum: "2026-06-01", geldig_tot: null, soort: "handleiding", vervangt: null, vervangen_door: null,
    geupload_door: "wpalm", ingetrokken_op: null, ingetrokken_door: null, intrekreden: null },
  ...over,
});

beforeEach(() => {
  api.haalDocument.mockReset();
  api.haalDocumentPaginas.mockReset().mockResolvedValue([
    { nummer: 1, tekst: "Werkinstructie uitstel", soort: "kop" }, { nummer: 2, tekst: "Ten hoogste achttien maanden." }]);
});
afterEach(() => cleanup());

describe("het documentvenster", () => {
  it("noemt een stuk uit de kennisbank zo, met versie en datum", async () => {
    api.haalDocument.mockResolvedValue(doc());
    render(h(DocumentVenster, { doel: { id: "k1", titel: "Werkinstructie uitstel", pagina: 2, kennisbank: true } }));
    expect(await screen.findByText("Kennisbank · geen wettekst")).toBeTruthy();
    expect(screen.queryByText("Eigen document · geen wettekst")).toBeNull();
    expect(screen.getByText("Handleiding · versie 2026-2 · 1 juni 2026")).toBeTruthy();
    expect(await screen.findByText("Ten hoogste achttien maanden.")).toBeTruthy();
  });

  it("een ingetrokken versie blijft te lezen, met dat label", async () => {
    api.haalDocument.mockResolvedValue(doc({ status: "ingetrokken" }));
    render(h(DocumentVenster, { doel: { id: "k1", titel: "Werkinstructie uitstel" } }));
    expect(await screen.findByText("Ingetrokken")).toBeTruthy();
    expect(await screen.findByText("Ten hoogste achttien maanden.")).toBeTruthy();
  });

  it("een eigen document blijft een eigen document", async () => {
    api.haalDocument.mockResolvedValue(doc({ scope: "gebruiker", eigenaar: "ada", kennisbank: undefined }));
    render(h(DocumentVenster, { doel: { id: "k1", titel: "memo" } }));
    expect(await screen.findByText("Eigen document · geen wettekst")).toBeTruthy();
    expect(screen.queryByText("Ingetrokken")).toBeNull();
  });
});
