import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";

import { scrollVlak } from "./scrollVlak";

describe("scrollVlak", () => {
  it("geeft het vlak een plek in de tabvolgorde, een rol en een naam", () => {
    expect(scrollVlak("Gesprek")).toEqual({ tabIndex: 0, role: "region", "aria-label": "Gesprek" });
  });

  it("het gesprek en de inhoud van het contextpaneel zijn met het toetsenbord te scrollen", () => {
    expect(readFileSync("components/werkplek/WerkplekClient.tsx", "utf8")).toMatch(/data-tour="thread" \{\.\.\.scrollVlak\(/);
    expect(readFileSync("components/werkplek/ContextPaneel.tsx", "utf8")).toMatch(/\{\.\.\.scrollVlak\(/);
  });
});
