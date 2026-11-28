// @vitest-environment happy-dom
import { cleanup, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useBijWissel } from "./useBijWissel";

afterEach(cleanup);

describe("useBijWissel", () => {
  it("draait niet bij de eerste render, wel één keer per wissel, met de vorige waarden", () => {
    const bij = vi.fn();
    const { rerender } = renderHook(({ a, b }) => useBijWissel([a, b] as const, bij), { initialProps: { a: 1, b: "x" } });
    expect(bij).not.toHaveBeenCalled();
    rerender({ a: 1, b: "x" });
    expect(bij).not.toHaveBeenCalled();
    rerender({ a: 2, b: "x" });
    expect(bij).toHaveBeenCalledTimes(1);
    expect(bij).toHaveBeenLastCalledWith([1, "x"]);
    rerender({ a: 2, b: "y" });
    expect(bij).toHaveBeenLastCalledWith([2, "x"]);
    rerender({ a: 2, b: "y" });
    expect(bij).toHaveBeenCalledTimes(2);
  });

  it("vergelijkt op identiteit: hetzelfde object is geen wissel, een nieuw wel", () => {
    const bij = vi.fn();
    const o = { n: 1 };
    const { rerender } = renderHook(({ x }) => useBijWissel([x], bij), { initialProps: { x: o as object | undefined } });
    rerender({ x: o });
    expect(bij).not.toHaveBeenCalled();
    rerender({ x: { n: 1 } });
    rerender({ x: undefined });
    expect(bij).toHaveBeenCalledTimes(2);
  });
});
