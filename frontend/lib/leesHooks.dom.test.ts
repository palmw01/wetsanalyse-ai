// @vitest-environment happy-dom
//
// De kleine leeshooks rond een bron: wat ze ophalen, wat ze bewaren tussen twee mounts, en dat een storing stil blijft
// (of, waar dat hoort, een fout geeft). Een hook die een sleutel krijgt, toont nooit de stand van een vorige sleutel.
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ haalToestanden: vi.fn(), haalPlugins: vi.fn(), haalBronselectie: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));
const stuk = vi.hoisted(() => ({ haalStuk: vi.fn() }));
vi.mock("@/lib/bronStuk", async (orig) => ({ ...(await orig<typeof import("@/lib/bronStuk")>()), ...stuk }));
const node = vi.hoisted(() => ({ haalNodeWeergave: vi.fn(), haalPlaatsen: vi.fn() }));
vi.mock("@/lib/annotatieNode", async (orig) => ({ ...(await orig<typeof import("@/lib/annotatieNode")>()), ...node }));
const diagram = vi.hoisted(() => ({ haalSluitendheid: vi.fn() }));
vi.mock("@/lib/diagram2c", async (orig) => ({ ...(await orig<typeof import("@/lib/diagram2c")>()), ...diagram }));
const detail = vi.hoisted(() => ({ haalBepalingDetail: vi.fn() }));
vi.mock("@/lib/bepalingDetail", async (orig) => ({ ...(await orig<typeof import("@/lib/bepalingDetail")>()), ...detail }));

import { useBepaling } from "./useBron";
import { useBronHerkomst } from "./useBronHerkomst";
import { useBronselectieStand } from "./useBronselectieStand";
import { usePlaatsen } from "./usePlaatsen";
import { usePlugins } from "./usePlugins";
import { useSluitendheid } from "./useSluitendheid";
import { useStuk } from "./useStuk";

beforeEach(() => {
  for (const f of [...Object.values(api), ...Object.values(stuk), ...Object.values(node), ...Object.values(diagram), ...Object.values(detail)]) f.mockReset();
});
afterEach(() => cleanup());

describe("useStuk", () => {
  const antwoord = (passages: string[], volgende?: number) => ({
    beschrijving: {}, deel: { status: "ok", volledig: volgende === undefined, resultaten: passages.map((tekst) => ({ tekst })),
      ...(volgende !== undefined ? { vervolg: { args: { offset: volgende } } } : {}) },
  });

  it("leest een stuk in delen; *meer* plakt het volgende deel eraan", async () => {
    stuk.haalStuk.mockResolvedValueOnce(antwoord(["p1"], 1)).mockResolvedValueOnce(antwoord(["p2"]));
    const { result } = renderHook(() => useStuk({ brontype: "kamerstuk", id: "kst-1" }));
    await waitFor(() => expect(result.current.stand?.passages).toHaveLength(1));
    expect(result.current.meer).toBeTypeOf("function");
    act(() => result.current.meer!());
    expect(result.current.laadt).toBe(true);
    await waitFor(() => expect(result.current.stand?.passages).toEqual([{ tekst: "p1" }, { tekst: "p2" }]));
    expect(stuk.haalStuk).toHaveBeenLastCalledWith("kamerstuk", "kst-1", 1);
    expect(result.current.meer).toBeUndefined();
  });

  it("een volgende mount toont meteen wat bewaard is; een fout bij *meer* houdt de tekst", async () => {
    stuk.haalStuk.mockResolvedValueOnce(antwoord(["p1"], 1));
    const een = renderHook(() => useStuk({ brontype: "kamerstuk", id: "kst-2" }));
    await waitFor(() => expect(een.result.current.stand).toBeTruthy());
    een.unmount();
    stuk.haalStuk.mockReturnValueOnce(new Promise(() => {})).mockRejectedValueOnce(new Error("Time-out"));
    const { result } = renderHook(() => useStuk({ brontype: "kamerstuk", id: "kst-2" }));
    expect(result.current.stand?.passages).toEqual([{ tekst: "p1" }]);
    act(() => result.current.meer!());
    await waitFor(() => expect(result.current.fout).toBe("Time-out"));
    expect(result.current.stand?.passages).toEqual([{ tekst: "p1" }]);
  });

  it("een onbereikbare bron geeft een fout; zonder doel niets", async () => {
    stuk.haalStuk.mockRejectedValue("kapot");
    const { result } = renderHook(() => useStuk({ brontype: "kamerstuk", id: "kst-3" }));
    await waitFor(() => expect(result.current.fout).toBe("De bron is nu niet bereikbaar."));
    const leeg = renderHook(() => useStuk(null));
    expect(leeg.result.current).toEqual({ stand: undefined, fout: undefined, laadt: false, meer: undefined });
  });
});

describe("useBepaling", () => {
  const weergave = { elementen: [{ id: "e1" }, { id: "e2", verouderd: true }, { id: "e3", lifecycle: "rejected" }] };

  it("geeft de weergave met alleen de actuele markeringen; daarna meteen uit de cache", async () => {
    node.haalNodeWeergave.mockResolvedValue(weergave);
    const { result, unmount } = renderHook(() => useBepaling("urn:bwb:a"));
    await waitFor(() => expect(result.current.view).toBe(weergave));
    expect(result.current.actueel.map((e) => e.id)).toEqual(["e1"]);
    unmount();
    node.haalNodeWeergave.mockReturnValue(new Promise(() => {}));
    const tweede = renderHook(() => useBepaling("urn:bwb:a"));
    expect(tweede.result.current.view).toBe(weergave);
  });

  it("een fout zonder bewaarde weergave zegt de foutzin; zonder iri niets", async () => {
    node.haalNodeWeergave.mockRejectedValue(new Error(""));
    const { result } = renderHook(() => useBepaling("urn:bwb:b", "Niet geladen."));
    await waitFor(() => expect(result.current.fout).toBe("Niet geladen."));
    expect(renderHook(() => useBepaling(null)).result.current).toEqual({ view: undefined, actueel: [], fout: undefined });
  });
});

describe("useBronHerkomst", () => {
  const d = {
    beschikbaar: true, bron_iri: "urn:bwb:BWBR0004770/artikel/9/lid/2", url: "https://wetten.overheid.nl/x", plaats: [],
    geldig_vanaf: "2027-01-01", vindplaats: { label: "Artikel 9, lid 2", regeling: "Invorderingswet 1990", jci: "jci1.3:c:BWBR0004770&artikel=9&lid=2&g=2027-01-01" },
  };

  it("de herkomst uit het detail, en een melding als de stand na de peildatum ligt", async () => {
    detail.haalBepalingDetail.mockResolvedValue(d);
    api.haalToestanden.mockResolvedValue({ peildatum: "2026-06-01" });
    const { result } = renderHook(() => useBronHerkomst({ bron_iri: d.bron_iri, werkgebied_id: "wg1" }));
    await waitFor(() => expect(result.current.detail).toBe(d));
    expect(result.current.herkomst?.regeling).toBe("Invorderingswet 1990");
    await waitFor(() => expect(result.current.meldingen.length).toBeGreaterThan(0));
    expect(api.haalToestanden).toHaveBeenCalledWith("wg1");
  });

  it("zonder detail een herkomst uit de iri, zonder meldingen; zonder doel niets", async () => {
    detail.haalBepalingDetail.mockRejectedValue(new Error("weg"));
    const { result } = renderHook(() => useBronHerkomst({ bron_iri: d.bron_iri }));
    await waitFor(() => expect(detail.haalBepalingDetail).toHaveBeenCalled());
    expect(result.current.detail).toBeUndefined();
    expect(result.current.herkomst).toBeTruthy();
    expect(result.current.meldingen).toEqual([]);
    expect(renderHook(() => useBronHerkomst(undefined)).result.current).toEqual({ herkomst: undefined, meldingen: [], detail: undefined });
  });
});

describe("usePlugins", () => {
  it("vraagt de lijst één keer tegelijk, en een volgende mount begint met de laatst bekende", async () => {
    let klaar!: (l: unknown[]) => void;
    api.haalPlugins.mockReturnValue(new Promise((r) => { klaar = r; }));
    const a = renderHook(() => usePlugins(true));
    const b = renderHook(() => usePlugins(true));
    expect(api.haalPlugins).toHaveBeenCalledTimes(1);
    await act(async () => { klaar([{ naam: "contenttoets" }]); });
    expect(a.result.current).toEqual([{ naam: "contenttoets" }]);
    expect(b.result.current).toEqual([{ naam: "contenttoets" }]);
    const uit = renderHook(() => usePlugins(false));
    expect(uit.result.current).toEqual([{ naam: "contenttoets" }]);
    expect(api.haalPlugins).toHaveBeenCalledTimes(1);
  });
});

describe("useSluitendheid", () => {
  it("geeft de maat per bepaling alleen als hij aan staat en de vorm klopt", async () => {
    diagram.haalSluitendheid.mockResolvedValue({ markeringen: 4, gaten: [] });
    const { result, rerender } = renderHook(({ aan }) => useSluitendheid("urn:bwb:a", "1", aan), { initialProps: { aan: true } });
    await waitFor(() => expect(result.current).toEqual({ markeringen: 4, gaten: [] }));
    rerender({ aan: false });
    expect(result.current).toBeUndefined();
    diagram.haalSluitendheid.mockResolvedValue({ kapot: true });
    const raar = renderHook(() => useSluitendheid("urn:bwb:b", "1", true));
    await waitFor(() => expect(diagram.haalSluitendheid).toHaveBeenCalledWith("urn:bwb:b"));
    expect(raar.result.current).toBeUndefined();
    diagram.haalSluitendheid.mockRejectedValue(new Error("weg"));
    renderHook(() => useSluitendheid("urn:bwb:c", "1", true));
  });
});

describe("usePlaatsen", () => {
  it("vraagt elke bepaling één keer, gesorteerd, en geeft ze per iri", async () => {
    node.haalPlaatsen.mockResolvedValue([{ bron_iri: "b", pad: [] }, { bron_iri: "a", pad: [] }]);
    const { result } = renderHook(() => usePlaatsen(["b", "a", "b"]));
    await waitFor(() => expect(result.current?.size).toBe(2));
    expect(node.haalPlaatsen).toHaveBeenCalledWith(["a", "b"]);
    expect(renderHook(() => usePlaatsen([])).result.current).toBeNull();
    node.haalPlaatsen.mockRejectedValue(new Error("weg"));
    const fout = renderHook(() => usePlaatsen(["c"]));
    await waitFor(() => expect(node.haalPlaatsen).toHaveBeenCalledWith(["c"]));
    expect(fout.result.current).toBeNull();
  });
});

describe("useBronselectieStand", () => {
  it("leest de stand per revisie, alleen als hij nodig is, en faalt stil", async () => {
    api.haalBronselectie.mockResolvedValue({ deelvragen: [] });
    const { result, rerender } = renderHook(({ actief }) => useBronselectieStand("wg1", 1, actief), { initialProps: { actief: 0 } });
    expect(result.current).toBeNull();
    expect(api.haalBronselectie).not.toHaveBeenCalled();
    rerender({ actief: 1 });
    await waitFor(() => expect(result.current).toEqual({ deelvragen: [] }));
    api.haalBronselectie.mockRejectedValue(new Error("weg"));
    rerender({ actief: 2 });
    await waitFor(() => expect(result.current).toBeNull());
  });
});
