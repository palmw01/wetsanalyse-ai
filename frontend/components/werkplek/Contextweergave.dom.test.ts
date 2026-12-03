// @vitest-environment happy-dom
//
// De contextweergave (ADR-015): de meter bij het invoerveld en het paneel *Context van deze beurt*: de beurtkiezer, de
// context per agent, het verbruik, de deelgesprekken met hun eigen beurten, en het verloop. De werkplek telt zelf niets;
// het rekenwerk heeft zijn eigen test (`lib/contextweergave.test.ts`).
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { parseContextopbouw, type Beurt, type Contextopbouw } from "@/lib/contextweergave";

const api = vi.hoisted(() => ({ haalContextBoom: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { ContextMeter, ContextopbouwContext, ContextopbouwInhoud } from "./Contextweergave";

/** De vorm van een gemeten beurt (zie `lib/contextweergave.test.ts`), met een eigen run-id en omvang. */
function ruw(run_id: string, totaal = 30890, ouder = "") {
  return {
    versie: 1, run_id, ouder_run_id: ouder, profiel_id: "", profiel_versie: "",
    agenten: [{
      rol: "antwoord", model: "claude-sonnet-4-6", venster: 1_000_000, historiegrens: 13806,
      venster_beurten: { in_venster: 1, gekrompen: 0, weggevallen: 0 },
      begin: { totaal: 27867, cache: { lees: 0, schrijf: 27864, nieuw: 3 }, tools_hash: "t", system_hash: "s" },
      laatste: {
        totaal, voorvoegsel: { omvang: 25009, exact: true }, cache: { lees: 30148, schrijf: 741, nieuw: 1 },
        delen: [{ categorie: "systeem", omvang: 3300 }, { categorie: "graaftools", omvang: 8284 }, { categorie: "toolresultaten", omvang: 2851 }],
      },
    }],
    verbruik: [{ rol: "antwoord", model: "m", aanroepen: 3, invoer: 5, cache_lees: 58012, cache_schrijf: 30889, uitvoer: 1815, duur: 33908 }],
    som: { invoer: 5, cache_lees: 58012, cache_schrijf: 30889, uitvoer: 1815 },
    aanroepen: [{ rol: "antwoord", totaal: 2223, cache_lees: 2189, cache_schrijf: 0, invoer: 34, uitvoer: 68, ms: 2747, tools_hash: "", system_hash: "a" }],
  };
}
const opbouw = (run: string, totaal?: number): Contextopbouw => parseContextopbouw(ruw(run, totaal))!;
const beurt = (run: string, totaal?: number): Beurt => ({ run_id: run, contextopbouw: opbouw(run, totaal) });

beforeEach(() => {
  api.haalContextBoom.mockReset().mockResolvedValue({ gesprek_id: "g1", kinderen: [] });
});
afterEach(() => cleanup());

describe("de meter", () => {
  it("zonder beurten niets; met beurten zonder meting *nog niet gemeten*", () => {
    const { container } = render(h(ContextMeter, { beurten: [], heeftBeurten: false, onOpen: vi.fn() }));
    expect(container.innerHTML).toBe("");
    render(h(ContextMeter, { beurten: [], heeftBeurten: true, onOpen: vi.fn() }));
    expect(screen.getByText("nog niet gemeten")).toBeTruthy();
  });

  it("noemt de context van de laatste beurt en opent het paneel", () => {
    const onOpen = vi.fn();
    render(h(ContextMeter, { beurten: [beurt("r1"), beurt("r2")], heeftBeurten: true, onOpen }));
    const knop = screen.getByRole("button");
    expect(knop.getAttribute("aria-label")).toMatch(/^Context: Context van de laatste beurt: 31k, 3,1% van het venster\. Grootste delen: /);
    expect(knop.getAttribute("aria-label")).toMatch(/Verbruik van deze beurt: /);
    fireEvent.click(knop);
    expect(onOpen).toHaveBeenCalled();
  });
});

describe("het paneel", () => {
  const paneel = (beurten: Beurt[], gesprekId: string | null = "g1") =>
    render(h(ContextopbouwContext.Provider, { value: { gesprekId, beurten } }, h(ContextopbouwInhoud)));

  it("zonder gemeten beurt de uitleg, en de deelgesprekken als die er zijn", async () => {
    api.haalContextBoom.mockResolvedValue({ gesprek_id: "g1", kinderen: [
      { gesprek_id: "k1", titel: "Deelvraag 1", berichten: [{ run_id: "k1r", contextopbouw: ruw("k1r", 12000) }] },
    ] });
    paneel([]);
    expect(document.querySelector("[data-context-leeg]")).toBeTruthy();
    expect(await screen.findByText("Deelvraag 1")).toBeTruthy();
    expect(screen.getByText(/De deelgesprekken samen/)).toBeTruthy();
  });

  it("met beurten: de laatste staat gekozen, de kiezer wisselt, en het verloop staat eronder", async () => {
    paneel([beurt("r1", 20000), beurt("r2", 40000)]);
    const kiezer = screen.getByLabelText("Kies een beurt") as HTMLSelectElement;
    expect(kiezer.value).toBe("r2");
    expect(screen.getByText("Beurt 2 (de laatste)")).toBeTruthy();
    fireEvent.change(kiezer, { target: { value: "r1" } });
    expect(kiezer.value).toBe("r1");
    fireEvent.change(kiezer, { target: { value: "r2" } });
    expect(kiezer.value).toBe("r2");
    await waitFor(() => expect(api.haalContextBoom).toHaveBeenCalledWith("g1"));
  });

  it("de deelgesprekken van de beurt: een gemeten kind klapt open met zijn beurten, een ongemeten niet", async () => {
    api.haalContextBoom.mockResolvedValue({ gesprek_id: "g1", kinderen: [
      { gesprek_id: "k1", titel: "Bronnen zoeken", berichten: [
        { run_id: "k1a", contextopbouw: ruw("k1a", 9000, "r1") }, { run_id: "k1b", contextopbouw: ruw("k1b", 11000, "r1") }] },
      { gesprek_id: "k2", titel: "", berichten: [] },
    ] });
    paneel([beurt("r1")]);
    const k1 = within(await waitFor(() => {
      const el = document.querySelector('[data-context-kind="k1"]') as HTMLElement;
      expect(el).toBeTruthy();
      return el;
    }));
    expect(k1.getByText(/2 beurten · verbruik/)).toBeTruthy();
    fireEvent.click(k1.getByRole("button"));
    expect(screen.getByText("Beurt 1 van 2")).toBeTruthy();
    expect(document.querySelectorAll("[data-kind-beurt]")).toHaveLength(2);
    fireEvent.click(k1.getByRole("button"));
    expect(document.querySelectorAll("[data-kind-beurt]")).toHaveLength(0);
    const k2 = within(document.querySelector('[data-context-kind="k2"]') as HTMLElement);
    expect(k2.getByText("niet gemeten")).toBeTruthy();
    expect((k2.getByRole("button") as HTMLButtonElement).disabled).toBe(true);
    expect(document.querySelector("[data-boom-totaal]")!.textContent).toMatch(/minstens/);
  });

  it("kunnen de deelgesprekken niet laden, dan zegt het paneel dat; de eigen context blijft staan", async () => {
    api.haalContextBoom.mockRejectedValue(new Error("weg"));
    paneel([beurt("r1")]);
    expect(await screen.findByText("De deelgesprekken konden niet worden geladen.")).toBeTruthy();
    expect(screen.queryByLabelText("Kies een beurt")).toBeNull();
  });

  it("buiten de werkplek (zonder gesprek) vraagt het geen boom", () => {
    render(h(ContextopbouwInhoud));
    expect(document.querySelector("[data-context-leeg]")).toBeTruthy();
    expect(api.haalContextBoom).not.toHaveBeenCalled();
  });
});
