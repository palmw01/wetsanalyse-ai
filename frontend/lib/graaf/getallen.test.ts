import { describe, expect, it } from "vitest";
import { grootste, kleinste } from "./getallen";

describe("grootste en kleinste", () => {
  it("geven hetzelfde als Math.max en Math.min", () => {
    const reeks = [3, -1, 7.5, 0];
    expect(grootste(reeks)).toBe(Math.max(...reeks));
    expect(kleinste(reeks)).toBe(Math.min(...reeks));
    expect(grootste(reeks, 10)).toBe(10);
    expect(kleinste(reeks, -5)).toBe(-5);
  });

  it("geven bij een lege reeks het begin, zoals Math.max zonder argumenten", () => {
    expect(grootste([])).toBe(Math.max());
    expect(kleinste([])).toBe(Math.min());
    expect(grootste([], 2)).toBe(2);
  });

  it("lopen niet over bij een reeks waarop de spreiding stukloopt", () => {
    const veel = Array.from({ length: 500_000 }, (_, i) => i);
    expect(() => Math.max(...veel)).toThrow(RangeError);
    expect(grootste(veel)).toBe(499_999);
    expect(kleinste(veel.values())).toBe(0);
  });
});
