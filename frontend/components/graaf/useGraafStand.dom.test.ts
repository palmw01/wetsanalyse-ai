// @vitest-environment happy-dom
//
// `useGraafStand` bij de hele kennisgraaf zonder antwoord (`/graaf`): een annotatiewijziging ververst hem (eerst bleef hij
// staan zoals hij was, want er was geen samenhang om te verversen), en een paneel dat sluit breekt het ophalen af.
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GraafDataBron } from "@/lib/graaf/databron";
import type { KennisgraafAntwoord } from "@/lib/graaf/model";

vi.mock("@/lib/graaf/rekenaar", () => ({ layoutVoor: async () => ({ posities: {} }) }));

const { useGraafStand } = await import("./useGraafStand");

const graaf: KennisgraafAntwoord = { schema_versie: 1, versie: "v1", regelingen: [], knopen: [], relaties: [] };
const ZONDER_DOEL = { bron_iri: "" } as never;
const OPTIES = { bereik: "kennisgraaf" as const };

function bronMet(kennisgraaf: GraafDataBron["kennisgraaf"]): GraafDataBron {
  const nooit = () => new Promise<never>(() => {});
  return { samenhang: nooit, samenhangen: nooit, keten: nooit, knoopInfo: nooit, bepaling: nooit, element: nooit, kennisgraaf };
}

afterEach(() => cleanup());

describe("de hele kennisgraaf zonder antwoord", () => {
  it("ververst na een annotatiewijziging", async () => {
    const kennisgraaf = vi.fn(async () => graaf);
    const bron = bronMet(kennisgraaf);
    const { result } = renderHook(() => useGraafStand(ZONDER_DOEL, true, true, [], OPTIES, undefined, bron));
    await waitFor(() => expect(kennisgraaf).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(result.current.kennisgraafActueel).toBe(graaf));
    act(() => result.current.ververs());
    await waitFor(() => expect(kennisgraaf).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(result.current.kennisgraafActueel).toBeDefined());
    expect(result.current.melding).toBe("");
  });

  it("breekt het ophalen af als het paneel sluit", async () => {
    let signaal: AbortSignal | undefined;
    const bron = bronMet((s) => { signaal = s; return new Promise<never>(() => {}); });
    const { unmount } = renderHook(() => useGraafStand(ZONDER_DOEL, true, true, [], OPTIES, undefined, bron));
    await waitFor(() => expect(signaal).toBeDefined());
    expect(signaal?.aborted).toBe(false);
    unmount();
    expect(signaal?.aborted).toBe(true);
  });

  it("toont de reden als het laden mislukt", async () => {
    const bron = bronMet(async () => { throw new Error("De kennisgraaf is nog niet klaar."); });
    const { result } = renderHook(() => useGraafStand(ZONDER_DOEL, true, true, [], OPTIES, undefined, bron));
    await waitFor(() => expect(result.current.fout?.tekst).toBe("De kennisgraaf is nog niet klaar."));
  });
});
