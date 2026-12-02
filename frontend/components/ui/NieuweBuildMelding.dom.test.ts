// @vitest-environment happy-dom
//
// Lex is bijgewerkt terwijl het tabblad openstond (`lib/nieuweBuild.ts`): de melding zelf, de laadstand die haar kiest in
// plaats van *Opnieuw proberen*, en de strook die een mislukte `import()` buiten een error boundary krijgt.
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BrowserFouten } from "@/components/BrowserFouten";
import { NIEUWE_BUILD_TEKST } from "@/lib/nieuweBuild";

import { LaadStand } from "./LaadStand";
import { NieuweBuildMelding } from "./NieuweBuildMelding";

// Het spoor van browserfouten gaat naar de BFF; dat is hier niet het onderwerp.
vi.mock("@/lib/uiSpoor", () => ({ meldBrowserfout: vi.fn() }));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("NieuweBuildMelding", () => {
  it("zegt dat Lex is bijgewerkt en herlaadt de pagina met *Herladen*", () => {
    const reload = vi.fn();
    vi.stubGlobal("location", { ...window.location, reload });
    render(h(NieuweBuildMelding));
    expect(screen.getByRole("status").textContent).toContain(NIEUWE_BUILD_TEKST);
    fireEvent.click(screen.getByRole("button", { name: "Herladen" }));
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("de laadstand toont haar in plaats van een fout met *Opnieuw proberen*", () => {
    const opnieuw = vi.fn();
    render(h(LaadStand, { wat: "Het document", fout: NIEUWE_BUILD_TEKST, onOpnieuw: opnieuw }));
    expect(screen.getByRole("button", { name: "Herladen" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Opnieuw proberen" })).toBeNull();
    expect(screen.queryByText("Het document kon niet worden geladen.")).toBeNull();
  });
});

describe("BrowserFouten", () => {
  const verwerp = (reden: unknown) => {
    const e = new Event("unhandledrejection") as Event & { reason: unknown };
    e.reason = reden;
    act(() => { window.dispatchEvent(e); });
  };

  it("een dynamische import van een vorige build zet de strook bovenaan", async () => {
    vi.stubEnv("NEXT_PUBLIC_BUILD_ID", "oud");
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ build: "nieuw" })));
    const { container } = render(h(BrowserFouten));
    verwerp(new TypeError("Failed to fetch dynamically imported module: https://lex.example/_next/static/chunks/a.js"));
    await waitFor(() => expect(container.querySelector("[data-nieuwe-build-strook]")).not.toBeNull());
    expect(container.textContent).toContain(NIEUWE_BUILD_TEKST);
  });

  it("een gewone fout of dezelfde build laat de pagina met rust", async () => {
    vi.stubEnv("NEXT_PUBLIC_BUILD_ID", "zelfde");
    const haal = vi.fn(async () => Response.json({ build: "zelfde" }));
    vi.stubGlobal("fetch", haal);
    const { container } = render(h(BrowserFouten));
    verwerp(new Error("iets anders"));
    verwerp(new TypeError("Failed to fetch dynamically imported module: https://lex.example/_next/static/chunks/a.js"));
    await waitFor(() => expect(haal).toHaveBeenCalledTimes(1));
    await act(async () => { await Promise.resolve(); });
    expect(container.querySelector("[data-nieuwe-build-strook]")).toBeNull();
  });
});
