// @vitest-environment happy-dom
//
// De bijlagen van een gesprek (ADR-019, fase 3): de toets vooraf, uploaden, koppelen (ook pas als het gesprek er is),
// de status peilen tot klaar of geweigerd, en een chip uit het gesprek halen.
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { EigenDocument } from "./documenten";

const api = vi.hoisted(() => ({
  haalDocumentStand: vi.fn(), lijstDocumenten: vi.fn(), uploadDocument: vi.fn(), koppelDocument: vi.fn(),
  ontkoppelDocument: vi.fn(), haalDocument: vi.fn(),
}));
vi.mock("./api", () => api);

import { PEIL_MS, bijlageVan, documentStand, useBijlagen, vergeetDocumentStand } from "./useBijlagen";

const BELEID = { max_mb: 1, max_paginas: 300, max_per_gesprek: 2, max_per_gebruiker: 50, max_mb_per_gebruiker: 500, bewaardagen: 90, max_kennisbank: 200, max_mb_kennisbank: 2000 };
const doc = (over: Partial<EigenDocument> = {}): EigenDocument => ({
  id: "d1", eigenaar: "wpalm", scope: "gebruiker", werkgebied_id: null, titel: "notitie.pdf", bestandsnaam: "notitie.pdf", grootte: 100, paginas: null, eenheid: "pagina", tokens_geschat: null,
  status: "ontvangen", weigerreden: null, geupload_op: null, laatst_gebruikt_op: null, verloopt_op: null, verwijderd_op: null,
  verwijderd_door: null, beelden: null, gesprekken: [], ...over,
});
const pdf = (naam = "notitie.pdf", grootte = 100) => new File([new Uint8Array(grootte)], naam, { type: "application/pdf" });

beforeEach(() => {
  vergeetDocumentStand();
  api.haalDocumentStand.mockResolvedValue({ aan: true, formaten: ["application/pdf"], beleid: BELEID });
  api.lijstDocumenten.mockResolvedValue([]);
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  vi.useRealTimers();
});

describe("useBijlagen", () => {
  it("zonder de proefvlag doet hij niets", async () => {
    api.haalDocumentStand.mockResolvedValue({ aan: false, formaten: [], beleid: null });
    const { result } = renderHook(() => useBijlagen("g1"));
    await waitFor(() => expect(api.haalDocumentStand).toHaveBeenCalled());
    act(() => result.current.voegToe([pdf()]));
    expect(result.current.aan).toBe(false);
    expect(result.current.bijlagen).toEqual([]);
    expect(api.lijstDocumenten).not.toHaveBeenCalled();
  });

  it("toont wat er al aan het gesprek hangt, zonder grafstenen", async () => {
    api.lijstDocumenten.mockResolvedValue([doc({ status: "klaar", gesprekken: ["g1"] }), doc({ id: "d2", status: "verwijderd" })]);
    const { result } = renderHook(() => useBijlagen("g1"));
    await waitFor(() => expect(result.current.bijlagen).toHaveLength(1));
    expect(api.lijstDocumenten).toHaveBeenCalledWith("g1");
    expect(result.current.bijlagen[0]).toMatchObject({ sleutel: "d1", fase: "klaar", gekoppeld: true });
  });

  it("toetst vooraf: type, grootte en het aantal per gesprek, met de reden op de chip", async () => {
    const { result } = renderHook(() => useBijlagen("g1"));
    await waitFor(() => expect(result.current.aan).toBe(true));
    api.uploadDocument.mockResolvedValue(doc());
    api.koppelDocument.mockResolvedValue(doc({ gesprekken: ["g1"] }));
    act(() => result.current.voegToe([
      new File(["x"], "brief.docx", { type: "application/msword" }), pdf("groot.pdf", 2 * 1024 * 1024), pdf("a.pdf"), pdf("b.pdf"), pdf("c.pdf"),
    ]));
    const [docx, groot, , , derde] = result.current.bijlagen;
    expect(docx).toMatchObject({ fase: "fout", reden: "Alleen PDF-, Word-, tekst- en Markdown-bestanden kunnen erbij." });
    expect(groot).toMatchObject({ fase: "fout", reden: "Het bestand is groter dan 1 MB." });
    expect(derde).toMatchObject({ fase: "fout", reden: "Hoogstens 2 documenten per gesprek." });
    await waitFor(() => expect(api.uploadDocument).toHaveBeenCalledTimes(2));
  });

  it("met een werkgebied deelt de upload het document meteen (ADR-019, 5e)", async () => {
    api.uploadDocument.mockResolvedValue(doc({ scope: "werkgebied", werkgebied_id: "wg1" }));
    api.koppelDocument.mockResolvedValue(doc({ scope: "werkgebied", werkgebied_id: "wg1", gesprekken: ["g1"] }));
    const { result } = renderHook(() => useBijlagen("g1"));
    await waitFor(() => expect(result.current.aan).toBe(true));
    act(() => result.current.voegToe([pdf()], "wg1"));
    await waitFor(() => expect(api.uploadDocument).toHaveBeenCalledWith(expect.any(File), "wg1"));
    await waitFor(() => expect(result.current.bijlagen[0].document?.scope).toBe("werkgebied"));
  });

  it("uploadt, koppelt aan het gesprek en peilt tot klaar", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    api.uploadDocument.mockResolvedValue(doc());
    api.koppelDocument.mockResolvedValue(doc({ gesprekken: ["g1"], status: "controle" }));
    api.haalDocument.mockResolvedValueOnce(doc({ status: "verwerken" })).mockResolvedValue(doc({ status: "klaar", paginas: 3 }));
    const { result } = renderHook(() => useBijlagen("g1"));
    await waitFor(() => expect(result.current.aan).toBe(true));
    act(() => result.current.voegToe([pdf()]));
    expect(result.current.bijlagen[0].fase).toBe("uploaden");
    await waitFor(() => expect(api.koppelDocument).toHaveBeenCalledWith("d1", "g1"));
    await act(async () => { await vi.advanceTimersByTimeAsync(PEIL_MS + 10); });
    await act(async () => { await vi.advanceTimersByTimeAsync(PEIL_MS + 10); });
    await waitFor(() => expect(result.current.bijlagen[0].fase).toBe("klaar"));
    expect(result.current.bijlagen[0]).toMatchObject({ gekoppeld: true, document: { paginas: 3 } });
    expect(api.koppelDocument).toHaveBeenCalledTimes(1);
  });

  it("een weigering van de api staat met haar reden op de chip", async () => {
    api.uploadDocument.mockRejectedValue({ status: 415, detail: "Dit is geen PDF." });
    const { result } = renderHook(() => useBijlagen("g1"));
    await waitFor(() => expect(result.current.aan).toBe(true));
    act(() => result.current.voegToe([pdf()]));
    await waitFor(() => expect(result.current.bijlagen[0]).toMatchObject({ fase: "fout", reden: "Dit is geen PDF." }));
  });

  it("geweigerd na de controle: de reden uit het document", () => {
    expect(bijlageVan(doc({ status: "geweigerd", weigerreden: "Versleuteld." }), false)).toMatchObject({ fase: "geweigerd", reden: "Versleuteld." });
    expect(bijlageVan(doc({ status: "geweigerd" }), false).reden).toMatch(/controle/);
  });

  it("zonder gesprek wacht de koppeling tot het gesprek er is", async () => {
    api.uploadDocument.mockResolvedValue(doc({ status: "klaar" }));
    api.koppelDocument.mockResolvedValue(doc({ status: "klaar", gesprekken: ["g9"] }));
    const { result, rerender } = renderHook(({ g }) => useBijlagen(g), { initialProps: { g: undefined as string | undefined } });
    await waitFor(() => expect(result.current.aan).toBe(true));
    act(() => result.current.voegToe([pdf()]));
    await waitFor(() => expect(result.current.bijlagen[0].fase).toBe("klaar"));
    expect(api.koppelDocument).not.toHaveBeenCalled();
    rerender({ g: "g9" });
    await waitFor(() => expect(api.koppelDocument).toHaveBeenCalledWith("d1", "g9"));
    expect(api.koppelDocument).toHaveBeenCalledTimes(1);
  });

  it("een koppeling boven de grens zegt waarom", async () => {
    api.uploadDocument.mockResolvedValue(doc({ status: "klaar" }));
    api.koppelDocument.mockRejectedValue({ status: 409, detail: "Hoogstens 10 documenten per gesprek." });
    const { result } = renderHook(() => useBijlagen("g1"));
    await waitFor(() => expect(result.current.aan).toBe(true));
    act(() => result.current.voegToe([pdf()]));
    await waitFor(() => expect(result.current.bijlagen[0]).toMatchObject({ fase: "fout", reden: "Hoogstens 10 documenten per gesprek." }));
  });

  it("hetzelfde bestand twee keer is één chip", async () => {
    api.uploadDocument.mockResolvedValue(doc({ status: "klaar", gesprekken: ["g1"] }));
    const { result } = renderHook(() => useBijlagen("g1"));
    await waitFor(() => expect(result.current.aan).toBe(true));
    act(() => result.current.voegToe([pdf(), pdf()]));
    await waitFor(() => expect(result.current.bijlagen).toHaveLength(1));
    expect(api.koppelDocument).not.toHaveBeenCalled();
  });

  it("uit het gesprek: de chip weg en losgemaakt; mislukt dat, dan komt hij terug met de reden", async () => {
    api.lijstDocumenten.mockResolvedValue([doc({ status: "klaar", gesprekken: ["g1"] })]);
    api.ontkoppelDocument.mockResolvedValueOnce(doc()).mockRejectedValueOnce({ status: 502, detail: "API onbereikbaar" });
    const { result } = renderHook(() => useBijlagen("g1"));
    await waitFor(() => expect(result.current.bijlagen).toHaveLength(1));
    await act(async () => { await result.current.verwijder("d1"); });
    expect(api.ontkoppelDocument).toHaveBeenCalledWith("d1", "g1");
    expect(result.current.bijlagen).toEqual([]);
    api.lijstDocumenten.mockResolvedValue([doc({ status: "klaar", gesprekken: ["g1"] })]);
    const tweede = renderHook(() => useBijlagen("g1"));
    await waitFor(() => expect(tweede.result.current.bijlagen).toHaveLength(1));
    await act(async () => { await tweede.result.current.verwijder("d1"); });
    expect(tweede.result.current.bijlagen[0]).toMatchObject({ reden: "API onbereikbaar" });
  });

  it("de stand wordt één keer per venster gevraagd, uit blijft opnieuw vragen", async () => {
    await documentStand();
    await documentStand();
    expect(api.haalDocumentStand).toHaveBeenCalledTimes(1);
    vergeetDocumentStand();
    api.haalDocumentStand.mockResolvedValue({ aan: false, formaten: [], beleid: null });
    await documentStand();
    await documentStand();
    expect(api.haalDocumentStand).toHaveBeenCalledTimes(3);
  });
});
