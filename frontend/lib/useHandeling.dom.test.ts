// @vitest-environment happy-dom
//
// `useHandeling`: de ene hook voor een knop met bezig, fout en opnieuw laden (de koppeling en het naspelen van een
// scenario delen hem).
import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useHandeling } from "./useHandeling";

afterEach(() => cleanup());

describe("useHandeling", () => {
  it("geslaagd: true, geen fout, en daarna opnieuw laden", async () => {
    const naWijziging = vi.fn();
    const { result } = renderHook(() => useHandeling(naWijziging));
    let uit = false;
    await act(async () => { uit = await result.current.doe(async () => "ok"); });
    expect(uit).toBe(true);
    expect(result.current.fout).toBeNull();
    expect(result.current.bezig).toBe(false);
    expect(naWijziging).toHaveBeenCalledTimes(1);
  });

  it("mislukt: false, de fout van de api, en toch opnieuw laden; de volgende poging wist de fout", async () => {
    const naWijziging = vi.fn();
    const { result } = renderHook(() => useHandeling(naWijziging));
    let uit = true;
    await act(async () => { uit = await result.current.doe(async () => { throw { status: 409, detail: "Al gekoppeld." }; }); });
    expect(uit).toBe(false);
    expect(result.current.fout).toBe("Al gekoppeld.");
    expect(naWijziging).toHaveBeenCalledTimes(1);
    await act(async () => { await result.current.doe(async () => undefined); });
    expect(result.current.fout).toBeNull();
  });

  it("bezig zolang de handeling loopt", async () => {
    const { result } = renderHook(() => useHandeling(() => undefined));
    let klaar!: () => void;
    let loopt!: Promise<boolean>;
    act(() => { loopt = result.current.doe(() => new Promise<void>((r) => { klaar = r; })); });
    expect(result.current.bezig).toBe(true);
    await act(async () => { klaar(); await loopt; });
    expect(result.current.bezig).toBe(false);
  });
});
