// @vitest-environment happy-dom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { createElement } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { kiesWetsanalyseStand, openWetsanalyse, sluitWetsanalyse } from "@/lib/wetsanalyseVenster";
import { JAS_KLASSEN } from "@/lib/jas";
import { WetsanalyseUitleg } from "./WetsanalyseUitleg";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("WetsanalyseUitleg", () => {
  it("toont de processtroom met de gekozen stap als aria-current, en de uitleg van die stap", () => {
    const onKies = vi.fn();
    render(createElement(WetsanalyseUitleg, { actief: "structuur", onKies }));
    const stappen = screen.getByRole("navigation", { name: "Stappen van de methode" }).querySelectorAll("button");
    expect(stappen).toHaveLength(7);
    expect([...stappen].filter((b) => b.getAttribute("aria-current") === "step").map((b) => b.dataset.stap)).toEqual(["structuur"]);
    expect(screen.getByRole("heading", { level: 3 }).textContent).toBe("Juridische structuur zichtbaar maken");
    expect(screen.getByRole("region", { name: "Juridische structuur zichtbaar maken" })).toBeTruthy();
    // De dertien klassen, met hun kleur, onder 2b.
    const klassen = document.querySelector("[data-jas-klassen]")!;
    expect(klassen.querySelectorAll("li")).toHaveLength(JAS_KLASSEN.length);
    // Een stap kiezen, en ‹ › onder de uitleg.
    fireEvent.click(stappen[3]);
    expect(onKies).toHaveBeenLastCalledWith("betekenis");
    fireEvent.click(screen.getByRole("button", { name: "‹ Werkgebied" }));
    expect(onKies).toHaveBeenLastCalledWith("werkgebied");
  });

  it("noemt de bron, en start niets: geen knop naar Lex", () => {
    render(createElement(WetsanalyseUitleg, { actief: "werkgebied", onKies: () => {} }));
    expect(document.querySelector("[data-wetsanalyse-bron]")?.textContent).toMatch(/BZK/);
    expect(screen.queryByText(/Vraag Lex|Bespreek met Lex/)).toBeNull();
  });

  it("elke stap zegt hoe ver Lex hem ondersteunt, ook in de voorleesnaam", () => {
    render(createElement(WetsanalyseUitleg, { actief: "kennismodel", onKies: () => {} }));
    const knop = document.querySelector('[data-stap="structuur"]')!;
    expect(knop.getAttribute("data-mate")).toBe("ja");
    expect(knop.textContent).toMatch(/Lex ondersteunt deze stap\./);
    expect(document.querySelector('[data-stap="start"]')!.textContent).toMatch(/Lex ondersteunt deze stap deels/);
    // Per deelactiviteit het label, ook als Lex hem niet doet.
    expect([...document.querySelectorAll("[data-lex]")].map((e) => e.getAttribute("data-lex"))).toEqual(["ja", "nee", "nee"]);
    expect([...document.querySelectorAll("[data-lex]")].filter((e) => e.textContent?.includes("Niet in Lex"))).toHaveLength(2);
  });

  it("de start heeft geen ‹ en de laatste stap geen ›", () => {
    const { unmount } = render(createElement(WetsanalyseUitleg, { actief: "start", onKies: () => {} }));
    expect(screen.queryByRole("button", { name: /^‹/ })).toBeNull();
    unmount();
    render(createElement(WetsanalyseUitleg, { actief: "kennismodel", onKies: () => {} }));
    expect(screen.queryByRole("button", { name: /›$/ })).toBeNull();
  });
});

describe("de overzichtsplaat", () => {
  it("toont de start en de zes hoofdactiviteiten; een klik zoomt in, *Overzicht* gaat terug", () => {
    const onKies = vi.fn();
    const { unmount } = render(createElement(WetsanalyseUitleg, { actief: "overzicht", onKies }));
    expect(screen.queryByRole("navigation", { name: "Stappen van de methode" })).toBeNull();
    const stappen = [...document.querySelectorAll<HTMLElement>("[data-plaat-stap]")].map((b) => b.dataset.plaatStap);
    expect(stappen).toEqual(["start", "werkgebied", "structuur", "betekenis", "valideren", "beleid", "kennismodel"]);
    expect(document.querySelectorAll("[data-plaat-stap] svg").length).toBeGreaterThanOrEqual(10);
    expect(document.querySelector("[data-plaat-iteratie]")?.textContent).toMatch(/2 tot en met 6/);
    expect(screen.getByRole("heading", { name: "Bij elke stap" })).toBeTruthy();
    fireEvent.click(document.querySelector('[data-plaat-stap="valideren"]')!);
    expect(onKies).toHaveBeenLastCalledWith("valideren");
    unmount();
    render(createElement(WetsanalyseUitleg, { actief: "valideren", onKies }));
    fireEvent.click(document.querySelector("[data-naar-overzicht]")!);
    expect(onKies).toHaveBeenLastCalledWith("overzicht");
  });
});

describe("wetsanalyseVenster", () => {
  beforeEach(() => window.history.replaceState({}, "", "/workbench?gesprek=g1"));

  it("openen zet een stap in de geschiedenis en houdt de rest van de URL", () => {
    const push = vi.spyOn(window.history, "pushState");
    openWetsanalyse();
    expect(push).toHaveBeenCalledWith({ vensterGeopend: true }, "", "/workbench?gesprek=g1&wetsanalyse=overzicht");
  });

  it("een stap kiezen vervangt de stap in de geschiedenis", () => {
    window.history.replaceState({ vensterGeopend: true }, "", "/workbench?wetsanalyse=start");
    const vervang = vi.spyOn(window.history, "replaceState");
    kiesWetsanalyseStand("valideren");
    expect(vervang).toHaveBeenLastCalledWith({ vensterGeopend: true }, "", "/workbench?wetsanalyse=valideren");
  });

  it("sluiten na binnenkomen via een link: alleen de parameter weg", () => {
    window.history.replaceState({}, "", "/workbench?gesprek=g1&wetsanalyse=betekenis");
    sluitWetsanalyse();
    expect(window.location.pathname + window.location.search).toBe("/workbench?gesprek=g1");
  });
});
