// @vitest-environment happy-dom
//
// De grens om de tekenaar van de graaf: geen WebGL is iets anders dan een chunk die na een uitrol weg is
// (`lib/nieuweBuild.ts`). Dat laatste krijgt de generieke melding met *Herladen*.
import { cleanup, render, screen } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { NIEUWE_BUILD_TEKST } from "@/lib/nieuweBuild";

import { CanvasMelding, CanvasNieuweBuild, GEEN_WEBGL, TekenGrens } from "./CanvasMelding";

const Gooit = ({ fout }: { fout: unknown }) => { throw fout; };

beforeEach(() => { vi.spyOn(console, "error").mockImplementation(() => {}); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("TekenGrens", () => {
  it("toont de tekenaar als die werkt", () => {
    render(h(TekenGrens, null, h("p", null, "de graaf")));
    expect(screen.getByText("de graaf")).toBeTruthy();
  });

  it("een tekenaar die niet tekent: geen WebGL", () => {
    render(h(TekenGrens, null, h(Gooit, { fout: new Error("WebGL niet beschikbaar") })));
    expect(screen.getByText(GEEN_WEBGL)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Herladen" })).toBeNull();
  });

  it("een chunk van de vorige build: Lex is bijgewerkt", () => {
    const fout = Object.assign(new Error("Loading chunk 812 failed."), { name: "ChunkLoadError" });
    render(h(TekenGrens, null, h(Gooit, { fout })));
    expect(document.body.textContent).toContain(NIEUWE_BUILD_TEKST);
    expect(screen.getByRole("button", { name: "Herladen" })).toBeTruthy();
    expect(screen.queryByText(GEEN_WEBGL)).toBeNull();
  });
});

describe("de meldingen op het canvas", () => {
  it("een melding met haar rol, en de nieuwe build in de generieke melding", () => {
    render(h("div", null, h(CanvasMelding, { rol: "alert", children: "kapot" }), h(CanvasNieuweBuild)));
    expect(screen.getByRole("alert").textContent).toBe("kapot");
    expect(screen.getByRole("status").textContent).toContain(NIEUWE_BUILD_TEKST);
  });
});
