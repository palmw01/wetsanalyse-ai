// @vitest-environment happy-dom
//
// *Voorstel uit de analyse* (G10e, fase 5b): per stap toen naast nu met gaten en verschillen, en *Overnemen* per stap of
// voor alles via de gewone PATCH (de `bewaar` van de scenariopagina) met de inhoud uit `metVoorstel`.
import { cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Scenario, ScenarioVoorstel, StapDeel } from "@/lib/scenario";

const api = vi.hoisted(() => ({
  haalScenarioVoorstel: vi.fn(),
  foutTekst: (_e: unknown, standaard: string) => standaard,
}));
vi.mock("@/lib/api", () => api);

import { VoorstelUitAnalyse } from "./ScenarioVoorstel";

const nu = "2026-12-08T10:00:00Z";
const stap = (id: string, nr: string, gebeurtenis: string) => ({
  id, nr, gebeurtenis, moment: "", soort: "gebeurtenis" as const, rechtsfeit: null, toestand_voor: [], toestand_na: [],
  rechtsgevolgen: [], bronnen: [], buiten_werkgebied: null, toelichting: "",
});
const scenario = (revisie = 2): Scenario => ({
  id: "s1", werkgebied_id: "wg1", sid: "S01", nr: 1, volgorde: 0, status: "concept", revisie, naam: "Uitstel",
  happy: true, variant_van_sid: "", besluit: null, herkomst: "jurist", aangemaakt_door: "t", aangemaakt: nu, gewijzigd: nu,
  inhoud: { naam: "Uitstel", praktijkvoorbeeld_id: "", happy: true, variant_van: "", afwijking: "",
    rechtssubject: { rol: "", naam: "" }, toelichting: "",
    stappen: [stap("st1", "S01.1", "Aanslag"), stap("st2", "S01.2", "Verzoek"), stap("st3", "S01.3", "Betaling")] },
});
const leeg: StapDeel = { toestand_voor: [], toestand_na: [], rechtsgevolgen: [] };
const rb = { tekst: "betalen van de aanslag", verwijzing: { soort: "markering" as const, id: "rb-betalen" }, bronnen: [] };
const ontstaat: StapDeel = {
  toestand_voor: [], toestand_na: [{ ...rb, relatie_stand: "vastgesteld" }],
  rechtsgevolgen: [{ effect: "ontstaat", rechtsbetrekking: rb, grondslag: { relatie_id: "R0123456789abcdef" },
    relatie: { type: "creeert", leesvorm: "creëert", stand: "vastgesteld", herkomst: "mens" } }],
};
const voorstel = (revisie = 2): ScenarioVoorstel => ({
  scenario_id: "s1", sid: "S01", revisie, status: "concept",
  telling: { stappen: 3, met_voorstel: 2, met_gat: 1, over_te_nemen: 2 },
  stappen: [
    { stap_id: "st1", nr: "S01.1", gebeurtenis: "Aanslag", toen: leeg, voorstel: ontstaat, overnemen: ontstaat,
      verschillen: [], gaten: [], over_te_nemen: true },
    { stap_id: "st2", nr: "S01.2", gebeurtenis: "Verzoek", toen: leeg, voorstel: { ...leeg, toestand_voor: ontstaat.toestand_na, toestand_na: ontstaat.toestand_na },
      overnemen: { ...leeg, toestand_voor: ontstaat.toestand_na, toestand_na: ontstaat.toestand_na },
      verschillen: [], gaten: [{ code: "geen_rechtsfeit", reden: "De stap heeft geen rechtsfeit." }], over_te_nemen: true },
    { stap_id: "st3", nr: "S01.3", gebeurtenis: "Betaling", toen: ontstaat, voorstel: leeg, overnemen: ontstaat,
      verschillen: [{ veld: "rechtsgevolgen", soort: "alleen_scenario", label: "ontstaat: betalen van de aanslag" }],
      gaten: [], over_te_nemen: false },
  ],
});

afterEach(() => { cleanup(); vi.clearAllMocks(); });

describe("Voorstel uit de analyse", () => {
  it("toont per stap toen en nu, de gaten en de verschillen", async () => {
    api.haalScenarioVoorstel.mockResolvedValue(voorstel());
    const { container } = render(h(VoorstelUitAnalyse, { scenario: scenario(), kan: true, bewaar: vi.fn() }));
    await waitFor(() => expect(container.querySelector("[data-scenario-voorstel]")).not.toBeNull());
    expect(api.haalScenarioVoorstel).toHaveBeenCalledWith("wg1", "s1");
    expect(container.querySelector("[data-voorstel-zin]")?.textContent).toContain("2 van 3 stappen");
    expect(container.querySelectorAll("[data-voorstel-stap]")).toHaveLength(3);
    expect(container.querySelector('[data-gat="geen_rechtsfeit"]')?.textContent).toContain("geen rechtsfeit");
    expect(container.querySelector('[data-verschil="alleen_scenario"]')?.textContent).toContain("betalen van de aanslag");
    expect(container.querySelector('[data-voorstel-gevolg="ontstaat"]')?.textContent).toContain("R0123456789abcdef");
    // Stap 3 heeft niets over te nemen: geen knop.
    expect(container.querySelector('[data-voorstel-overnemen="st3"]')).toBeNull();
  });

  it("neemt één stap over en alles in één keer, via bewaar met de inhoud uit het voorstel", async () => {
    api.haalScenarioVoorstel.mockResolvedValue(voorstel());
    const bewaar = vi.fn().mockResolvedValue(true);
    const { container } = render(h(VoorstelUitAnalyse, { scenario: scenario(), kan: true, bewaar }));
    await waitFor(() => expect(container.querySelector('[data-voorstel-overnemen="st1"]')).not.toBeNull());

    fireEvent.click(container.querySelector('[data-voorstel-overnemen="st1"]')!);
    await waitFor(() => expect(bewaar).toHaveBeenCalledTimes(1));
    const [een] = bewaar.mock.calls[0];
    expect(een.stappen[0].rechtsgevolgen).toHaveLength(1);
    expect(een.stappen[1].toestand_na).toHaveLength(0);

    fireEvent.click(container.querySelector("[data-voorstel-alles]")!);
    await waitFor(() => expect(bewaar).toHaveBeenCalledTimes(2));
    const [alles] = bewaar.mock.calls[1];
    expect(alles.stappen[0].rechtsgevolgen).toHaveLength(1);
    expect(alles.stappen[1].toestand_na).toHaveLength(1);
  });

  it("neemt niets over van een voorstel op een oudere revisie, en niets als alleen lezen", async () => {
    api.haalScenarioVoorstel.mockResolvedValue(voorstel(1));
    const { container } = render(h(VoorstelUitAnalyse, { scenario: scenario(2), kan: true, bewaar: vi.fn() }));
    await waitFor(() => expect(container.querySelector("[data-scenario-voorstel]")).not.toBeNull());
    expect(container.querySelector("[data-voorstel-overnemen]")).toBeNull();
    expect(container.querySelector("[data-voorstel-alles]")).toBeNull();

    cleanup();
    api.haalScenarioVoorstel.mockResolvedValue(voorstel());
    const lezen = render(h(VoorstelUitAnalyse, { scenario: scenario(), kan: false, bewaar: vi.fn() }));
    await waitFor(() => expect(lezen.container.querySelector("[data-scenario-voorstel]")).not.toBeNull());
    expect(lezen.container.querySelector("[data-voorstel-overnemen]")).toBeNull();
  });

  it("meldt een fout bij het laden", async () => {
    api.haalScenarioVoorstel.mockRejectedValue(new Error("weg"));
    const { container } = render(h(VoorstelUitAnalyse, { scenario: scenario(), kan: true, bewaar: vi.fn() }));
    await waitFor(() => expect(container.querySelector("[data-voorstel-fout]")).not.toBeNull());
  });
});
