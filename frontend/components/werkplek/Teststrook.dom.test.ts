// @vitest-environment happy-dom
//
// De strook van de testomgeving: de tekst is de link naar de voorwaarden, in de tekstkleur van de strook. Met de globale
// linkkleur haalde hij op de oranje tint geen 4,5:1 (axe in de poort, 3 dec 2026).
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Teststrook } from "./Teststrook";

vi.mock("next-auth/react", () => ({ useSession: () => ({ data: { user: { loginSleutel: "u|1" } } }) }));

afterEach(() => {
  cleanup();
  localStorage.clear();
});

describe("Teststrook", () => {
  it("de link naar de voorwaarden draagt zelf de tekstkleur van de strook", () => {
    render(h(Teststrook));
    const link = screen.getByRole("link");
    expect(link.getAttribute("href")).toBe("/disclaimer");
    expect(link.className).toContain("text-ink");
  });

  it("is weg na het kruisje", () => {
    render(h(Teststrook));
    fireEvent.click(screen.getByRole("button", { name: "Melding testomgeving verbergen" }));
    expect(screen.queryByRole("link")).toBeNull();
  });
});
