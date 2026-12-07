import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import {
  EFFECT_LABEL, SCENARIO_STATUS_LABEL, STAP_SOORT_LABEL, betrekkingTekst, isGeanalyseerd, nieuweStap, opVolgorde,
  rechtsfeitTekst, scenarioAlsMarkdown, scenarioSoort, scenariosAlsMarkdown, teBewaren, verschuif, type Scenario,
} from "./scenario";

const CONTRACT = readFileSync(path.join(__dirname, "../../api/app/scenario_contracts.py"), "utf8");

/** De waarden van een `str, Enum` in het contract van de api. */
function enumWaarden(klasse: string): string[] {
  const blok = CONTRACT.split(`class ${klasse}(str, Enum):`)[1]?.split(/\n\n/)[0] ?? "";
  return [...blok.matchAll(/^\s+\w+ = "([a-z_]+)"/gm)].map((m) => m[1]).sort();
}

/** Een scenario zoals de api het leest (`scenario_store._scenario`): met nr, stand, bestaat en label. */
function scenario(over: Partial<Scenario> = {}): Scenario {
  return {
    id: "s1", werkgebied_id: "w", sid: "S01", nr: 1, volgorde: 0, status: "concept", revisie: 2, naam: "Uitstel aangevraagd",
    happy: true, variant_van_sid: "", besluit: null, herkomst: "jurist", aangemaakt_door: "a", aangemaakt: "", gewijzigd: "",
    inhoud: {
      naam: "Uitstel aangevraagd", praktijkvoorbeeld_id: "p1", happy: true, variant_van: "", afwijking: "",
      rechtssubject: { rol: "belastingschuldige", naam: "Sanne" }, toelichting: "",
      stappen: [{
        id: "st1", nr: "S01.1", gebeurtenis: "Aanslag opgelegd", moment: "1 maart", soort: "gebeurtenis",
        rechtsfeit: { markering_id: "m1", begrip_id: "b1", markering_bestaat: true, markering_label: "aanslag", begrip_bestaat: true, begrip_label: "aanslag" },
        toestand_voor: [],
        toestand_na: [{ tekst: "betalingsverplichting", verwijzing: null, bronnen: [], stand: "nog_niet_geanalyseerd" }],
        rechtsgevolgen: [{
          effect: "ontstaat",
          rechtsbetrekking: { tekst: "", verwijzing: { soort: "begrip", id: "b2", bestaat: true, label: "betalingsverplichting" }, bronnen: [{ soort: "bronselectie", id: "bs1", bestaat: true, label: "art. 9" }], stand: "geanalyseerd" },
          grondslag: { relatie_id: "R0123456789abcdef", bestaat: true, label: "creëert" },
        }],
        bronnen: [{ soort: "bronselectie", id: "bs1", bestaat: true, label: "art. 9" }],
        buiten_werkgebied: null, toelichting: "",
      }],
    },
    ...over,
  };
}

describe("scenario", () => {
  it("kent dezelfde statussen, soorten en effecten als de api (drift)", () => {
    expect(Object.keys(SCENARIO_STATUS_LABEL).sort()).toEqual(enumWaarden("Status"));
    expect(Object.keys(STAP_SOORT_LABEL).sort()).toEqual(enumWaarden("Soort"));
    expect(Object.keys(EFFECT_LABEL).sort()).toEqual(enumWaarden("Effect"));
  });

  it("bewaart zonder wat de api bij het lezen afleidt, en houdt het id van een stap", () => {
    const uit = teBewaren(scenario().inhoud);
    const st = uit.stappen[0];
    expect(st.id).toBe("st1");
    expect(st).not.toHaveProperty("nr");
    expect(st.rechtsfeit).toEqual({ markering_id: "m1", begrip_id: "b1" });
    expect(st.toestand_na[0]).toEqual({ tekst: "betalingsverplichting", verwijzing: null, bronnen: [] });
    expect(st.rechtsgevolgen[0].rechtsbetrekking.verwijzing).toEqual({ soort: "begrip", id: "b2" });
    expect(st.rechtsgevolgen[0].grondslag).toEqual({ relatie_id: "R0123456789abcdef" });
    expect(st.bronnen).toEqual([{ soort: "bronselectie", id: "bs1" }]);
    expect(JSON.stringify(uit)).not.toMatch(/"(label|bestaat|stand)"/);
  });

  it("maakt een leeg rechtsfeit en een buiten-reden zonder tekst leeg, en een nieuwe stap heeft geen id", () => {
    const i = scenario().inhoud;
    const uit = teBewaren({ ...i, stappen: [{ ...nieuweStap("Beslissing"), rechtsfeit: { markering_id: "", begrip_id: "" },
      buiten_werkgebied: { reden: "  " } }] });
    expect(uit.stappen[0]).not.toHaveProperty("id");
    expect(uit.stappen[0].rechtsfeit).toBeNull();
    expect(uit.stappen[0].buiten_werkgebied).toBeNull();
  });

  it("verschuift binnen de grenzen", () => {
    expect(verschuif([1, 2, 3], 0, 1)).toEqual([2, 1, 3]);
    expect(verschuif([1, 2, 3], 0, -1)).toEqual([1, 2, 3]);
    expect(verschuif([1, 2, 3], 2, 1)).toEqual([1, 2, 3]);
  });

  it("noemt een rechtsbetrekking met haar begrip, of zegt dat het begrip weg is", () => {
    const g = scenario().inhoud.stappen[0].rechtsgevolgen[0].rechtsbetrekking;
    expect(betrekkingTekst(g)).toBe("betalingsverplichting");
    expect(isGeanalyseerd(g)).toBe(true);
    expect(betrekkingTekst({ ...g, tekst: "schuld", verwijzing: { soort: "begrip", id: "b9", bestaat: false } }))
      .toBe("schuld (de begrip bestaat niet meer)".replace("de begrip", "de begrip"));
    expect(isGeanalyseerd({ tekst: "x", verwijzing: null, bronnen: [] })).toBe(false);
    expect(rechtsfeitTekst(scenario().inhoud.stappen[0].rechtsfeit)).toBe("aanslag · “aanslag”");
  });

  it("zet het happy scenario eerst en noemt een variant", () => {
    const v = scenario({ id: "s2", sid: "S02", nr: 2, happy: false, variant_van_sid: "S01", volgorde: 0 });
    expect(opVolgorde([v, scenario()]).map((s) => s.sid)).toEqual(["S01", "S02"]);
    expect(scenarioSoort(v)).toBe("Variant van S01");
    expect(scenarioSoort(scenario())).toBe("Happy scenario");
  });

  it("exporteert als Markdown met lijsten, zonder tabel", () => {
    const md = scenarioAlsMarkdown(scenario(), "Sanne vraagt uitstel");
    expect(md).toContain("# S01 Uitstel aangevraagd");
    expect(md).toContain("## S01.1 Aanslag opgelegd");
    expect(md).toContain("- Rechtsgevolg: betalingsverplichting ontstaat (grondslag: relatie creëert)");
    expect(md).toContain("- Toestand erna: betalingsverplichting (nog niet geanalyseerd)");
    expect(md).toContain("Praktijkvoorbeeld: Sanne vraagt uitstel");
    expect(md).not.toContain("|");
    const alle = scenariosAlsMarkdown([scenario()], "Uitstel");
    expect(alle.startsWith("# Juridische scenario's – Uitstel")).toBe(true);
    expect(alle).toContain("## S01 Uitstel aangevraagd");
  });
});
