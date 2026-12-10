// @vitest-environment happy-dom
//
// Stap ↔ deelvraag en het signaalblok van 1e (G10d, plan methode-gaten fase 2c): koppelen en losmaken bij de stap, de
// signalen met hun handeling, en een uitzondering met een optionele reden.
import { act, cleanup, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Scenario, ScenarioControle, Stap } from "@/lib/scenario";
import type { Deelvraag } from "@/lib/types";

const api = vi.hoisted(() => ({
  haalScenarioControle: vi.fn(), koppelStapDeelvragen: vi.fn(), wijzigDeelvraag: vi.fn(), wijzigScenario: vi.fn(),
  foutTekst: (_e: unknown, standaard: string) => standaard,
}));
vi.mock("@/lib/api", () => api);
vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: unknown }) =>
  h("a", { href, ...rest }, children as never) }));
vi.mock("@/components/werkplek/VraagLexKnop", () => ({ VraagLexKnop: ({ tekst }: { tekst: string }) =>
  h("button", { "data-vraag-lex": true }, tekst) }));

import {
  RedenKnop, ScenarioSignalen, StapDeelvragen, StapKoppelingContext, useScenarioControle,
} from "./ScenarioKoppeling";

const dv = (id: string, volgorde: number, vraag: string) => ({
  id, vraag, volgorde, status: "actief", herkomst: "analist", reden: "", aangemaakt_door: "t", aangemaakt: "2026-12-07",
  bronnen: [], begrippen: [],
}) as unknown as Deelvraag;
const wg = { id: "wg1", naam: "Uitstel", revisie: 4, deelvragen: [dv("d1", 0, "Wanneer is de aanslag opgelegd?"), dv("d2", 1, "Schorst bezwaar?")] };

const stap = (over: Partial<Stap> = {}) => ({
  id: "st1", nr: "S01.1", gebeurtenis: "Aanslag opgelegd", moment: "", soort: "gebeurtenis", rechtsfeit: null,
  toestand_voor: [], toestand_na: [], rechtsgevolgen: [], bronnen: [], buiten_werkgebied: null, toelichting: "",
  deelvragen: [], ...over,
}) as unknown as Stap;
const scenario = (stappen: Stap[]) => ({
  id: "s1", sid: "S01", nr: 1, naam: "Uitstel aangevraagd", happy: true, volgorde: 0, revisie: 2, status: "concept",
  inhoud: { naam: "Uitstel aangevraagd", happy: true, stappen },
}) as unknown as Scenario;
const controle = (over: Partial<ScenarioControle> = {}): ScenarioControle => ({
  deelvragen_zonder_stap: [], stappen_zonder_deelvraag: [], scenarios_zonder_happy: [], in_orde: false,
  telling: { deelvragen: 2, stappen: 1, scenarios: 1, deelvragen_buiten_scenario: 0, stappen_buiten_werkgebied: 0 },
  ...over,
});

afterEach(() => { cleanup(); vi.clearAllMocks(); });

function metKoppeling(st: Stap, kan = true) {
  const naWijziging = vi.fn();
  const r = render(h(StapKoppelingContext.Provider, { value: { wg, scenarioId: "s1", kan, naWijziging } },
    h(StapDeelvragen, { stap: st })));
  return { ...r, naWijziging };
}

describe("de regel Deelvragen bij een stap", () => {
  it("koppelt een deelvraag uit de keuze en laadt daarna opnieuw", async () => {
    api.koppelStapDeelvragen.mockResolvedValue({});
    const { container, naWijziging } = metKoppeling(stap());
    expect(screen.getByText("Nog aan geen deelvraag gekoppeld.")).toBeTruthy();
    fireEvent.change(container.querySelector("select[data-stap-koppel=st1]")!, { target: { value: "d2" } });
    await waitFor(() => expect(naWijziging).toHaveBeenCalled());
    expect(api.koppelStapDeelvragen).toHaveBeenCalledWith("wg1", "s1", "st1", ["d2"]);
  });

  it("maakt een gekoppelde deelvraag los en toont een fout als dat mislukt", async () => {
    api.koppelStapDeelvragen.mockRejectedValue(new Error("x"));
    const { container } = metKoppeling(stap({ deelvragen: ["d1", "d2"] }));
    expect(container.querySelector("select[data-stap-koppel]")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Deelvraag 1 losmaken van stap S01.1" }));
    await screen.findByText("Dat lukte niet. Probeer het opnieuw.");
    expect(api.koppelStapDeelvragen).toHaveBeenCalledWith("wg1", "s1", "st1", ["d2"]);
  });

  it("toont zonder rechten alleen de lijst, en zonder koppeling niets", () => {
    const { container } = metKoppeling(stap({ deelvragen: ["d1"] }), false);
    expect(container.querySelector("[data-stap-losmaken]")).toBeNull();
    expect(container.querySelector("select")).toBeNull();
    cleanup();
    const leeg = render(h(StapDeelvragen, { stap: stap() }));
    expect(leeg.container.innerHTML).toBe("");
  });
});

describe("het signaalblok van 1e", () => {
  const signalen = (c: ScenarioControle | null, extra: Record<string, unknown> = {}) => {
    const naWijziging = vi.fn();
    const r = render(h(ScenarioSignalen, { wg, controle: c, scenarios: [scenario([stap()])], naWijziging, ...extra }));
    return { ...r, naWijziging };
  };

  it("staat er niet zonder controle of zonder signalen", () => {
    expect(signalen(null).container.innerHTML).toBe("");
    cleanup();
    expect(signalen(controle({ in_orde: true })).container.innerHTML).toBe("");
  });

  it("noemt elk signaal met zijn handeling", () => {
    const { container } = signalen(controle({
      deelvragen_zonder_stap: [{ id: "d1", vraag: "Wanneer is de aanslag opgelegd?", soort: "direct", stap_verdwenen: true }],
      stappen_zonder_deelvraag: [{ id: "st1", scenario_id: "s1", sid: "S01", nr: "S01.1", gebeurtenis: "Aanslag opgelegd" }],
      scenarios_zonder_happy: [{ id: "s1", sid: "S01", naam: "Uitstel aangevraagd" }],
    }));
    expect(container.querySelector("[data-signaal=zonder-happy]")).toBeTruthy();
    expect(container.querySelector("[data-signaal=zonder-happy] a, [data-signaal=zonder-happy] button")).toBeNull();
    expect(screen.getByText("Haar stap staat niet meer in een scenario.")).toBeTruthy();
    expect(container.querySelector("[data-signaal=stap] a")!.getAttribute("href")).toBe("/werkgebieden/wg1/scenarios/s1#stap-st1");
    expect(screen.getByText("S01 Uitstel aangevraagd")).toBeTruthy();
  });

  it("koppelt een deelvraag aan een stap en een stap aan een deelvraag", async () => {
    api.koppelStapDeelvragen.mockResolvedValue({});
    const { container, naWijziging } = signalen(controle({
      deelvragen_zonder_stap: [{ id: "d1", vraag: "Wanneer?", soort: "direct", stap_verdwenen: false }],
      stappen_zonder_deelvraag: [{ id: "st1", scenario_id: "s1", sid: "S01", nr: "S01.1", gebeurtenis: "Aanslag opgelegd" }],
    }));
    fireEvent.change(container.querySelector("select[data-signaal-koppel=d1]")!, { target: { value: "st1" } });
    await waitFor(() => expect(api.koppelStapDeelvragen).toHaveBeenCalledWith("wg1", "s1", "st1", ["d1"]));
    fireEvent.change(container.querySelector("select[data-signaal-koppel=st1]")!, { target: { value: "d2" } });
    await waitFor(() => expect(api.koppelStapDeelvragen).toHaveBeenLastCalledWith("wg1", "s1", "st1", ["d2"]));
    expect(naWijziging).toHaveBeenCalledTimes(2);
  });

  it("zet een stap buiten het werkgebied en een deelvraag buiten het scenario, met een reden", async () => {
    api.wijzigScenario.mockResolvedValue({});
    api.wijzigDeelvraag.mockResolvedValue({});
    const { container } = signalen(controle({
      deelvragen_zonder_stap: [{ id: "d1", vraag: "Wanneer?", soort: "direct", stap_verdwenen: false }],
      stappen_zonder_deelvraag: [{ id: "st1", scenario_id: "s1", sid: "S01", nr: "S01.1", gebeurtenis: "Aanslag opgelegd" }],
    }), { scenarioId: "s1" });
    expect(container.querySelector("[data-signaal=stap] a")!.getAttribute("href")).toBe("#stap-st1");
    fireEvent.click(container.querySelector("[data-signaal-buiten=st1]")!);
    fireEvent.change(screen.getByLabelText("Reden voor stap S01.1"), { target: { value: "Valt onder de AWR" } });
    fireEvent.click(container.querySelector("[data-reden-bewaar]")!);
    await waitFor(() => expect(api.wijzigScenario).toHaveBeenCalled());
    const [, sid, rev, inhoud] = api.wijzigScenario.mock.calls[0];
    expect([sid, rev, inhoud.stappen[0].buiten_werkgebied]).toEqual(["s1", 2, { reden: "Valt onder de AWR" }]);
    fireEvent.click(container.querySelector("[data-signaal-buiten=d1]")!);
    fireEvent.change(screen.getByLabelText("Reden voor deelvraag 1"), { target: { value: "Gaat over begrippen" } });
    fireEvent.submit(screen.getByLabelText("Reden voor deelvraag 1").closest("form")!);
    await waitFor(() => expect(api.wijzigDeelvraag).toHaveBeenCalledWith("wg1", "d1", { buiten_scenario: "Gaat over begrippen" }, 4));
  });

  it("biedt zonder rechten geen handelingen", () => {
    const { container } = signalen(controle({
      stappen_zonder_deelvraag: [{ id: "st1", scenario_id: "s1", sid: "S01", nr: "S01.1", gebeurtenis: "Aanslag opgelegd" }],
    }), { kan: false });
    expect(container.querySelector("select")).toBeNull();
    expect(container.querySelector("[data-signaal-buiten]")).toBeNull();
  });
});

describe("de reden van een uitzondering", () => {
  it("bewaart ook zonder reden, en Annuleren of Escape sluit het veld", async () => {
    const onReden = vi.fn().mockResolvedValue(true);
    const { container } = render(h(RedenKnop, { tekst: "Buiten het scenario…", wat: "deelvraag 1", bezig: false, onReden }));
    fireEvent.click(screen.getByText("Buiten het scenario…"));
    expect((container.querySelector("[data-reden-bewaar]") as HTMLButtonElement).disabled).toBe(false);
    fireEvent.click(screen.getByText("Annuleren"));
    fireEvent.click(screen.getByText("Buiten het scenario…"));
    fireEvent.keyDown(screen.getByLabelText("Reden voor deelvraag 1"), { key: "Escape" });
    expect(screen.getByText("Buiten het scenario…")).toBeTruthy();
    expect(onReden).not.toHaveBeenCalled();
  });
});

describe("useScenarioControle", () => {
  it("haalt de controle, opnieuw na laad, en niets zonder werkgebied", async () => {
    api.haalScenarioControle.mockResolvedValue(controle());
    const { result } = renderHook(() => useScenarioControle("wg1"));
    await waitFor(() => expect(result.current.controle).toBeTruthy());
    act(() => result.current.laad());
    await waitFor(() => expect(api.haalScenarioControle).toHaveBeenCalledTimes(2));
    renderHook(() => useScenarioControle(undefined));
    expect(api.haalScenarioControle).toHaveBeenCalledTimes(2);
  });
});
