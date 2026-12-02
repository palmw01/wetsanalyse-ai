// @vitest-environment happy-dom
//
// De foutpagina's (`app/error.tsx`, `app/global-error.tsx`) na een uitrol: een chunk van de vorige build is weg
// (`lib/nieuweBuild.ts`). Dan staat er "Lex is bijgewerkt" met *Herladen*, en anders de gewone foutpagina. Een gewone fout
// gaat niet langs de server.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { NIEUWE_BUILD_TEKST } from "@/lib/nieuweBuild";

import FoutPagina from "./error";
import GlobalError from "./global-error";

vi.mock("@/lib/uiSpoor", () => ({ meldBrowserfout: vi.fn() }));
vi.mock("./fonts", () => ({ sans: { style: { fontFamily: "Fira Sans" } }, mono: { style: { fontFamily: "Fira Mono" } } }));

const chunkFout = () => Object.assign(new Error("Loading chunk app/werkgebieden failed."), { name: "ChunkLoadError" });

beforeEach(() => { vi.spyOn(console, "error").mockImplementation(() => {}); });
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("app/error.tsx", () => {
  it("een chunk van de vorige build: Lex is bijgewerkt, met Herladen", async () => {
    vi.stubEnv("NEXT_PUBLIC_BUILD_ID", "oud");
    const haal = vi.fn(async () => Response.json({ build: "nieuw" }));
    vi.stubGlobal("fetch", haal);
    const reload = vi.fn();
    vi.stubGlobal("location", { ...window.location, reload });
    render(h(FoutPagina, { error: chunkFout(), reset: vi.fn() }));
    expect(screen.getByText("Lex is bijgewerkt")).toBeTruthy();
    await waitFor(() => expect(haal).toHaveBeenCalledWith("/api/build", { cache: "no-store" }));
    fireEvent.click(screen.getByRole("button", { name: "Herladen" }));
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("dezelfde build op de server: toch de gewone foutpagina", async () => {
    vi.stubEnv("NEXT_PUBLIC_BUILD_ID", "zelfde");
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ build: "zelfde" })));
    render(h(FoutPagina, { error: chunkFout(), reset: vi.fn() }));
    await waitFor(() => expect(screen.getByText("Er ging iets mis")).toBeTruthy());
  });

  it("een gewone fout: de gewone foutpagina, zonder de server te vragen", () => {
    const haal = vi.fn();
    vi.stubGlobal("fetch", haal);
    const reset = vi.fn();
    render(h(FoutPagina, { error: new Error("kapot"), reset }));
    expect(screen.getByText("Er ging iets mis")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Opnieuw proberen" }));
    expect(reset).toHaveBeenCalledTimes(1);
    expect(haal).not.toHaveBeenCalled();
  });
});

describe("app/global-error.tsx", () => {
  it("een chunk van de vorige build: Lex is bijgewerkt, met Herladen", () => {
    const html = renderToStaticMarkup(h(GlobalError, { error: chunkFout(), reset: vi.fn() }));
    expect(html).toContain(NIEUWE_BUILD_TEKST);
    expect(html).toContain("Herladen");
    expect(html).not.toContain("Opnieuw proberen");
  });

  it("een gewone fout: opnieuw proberen", () => {
    const html = renderToStaticMarkup(h(GlobalError, { error: new Error("kapot"), reset: vi.fn() }));
    expect(html).toContain("Er ging iets mis");
    expect(html).toContain("Opnieuw proberen");
  });
});
