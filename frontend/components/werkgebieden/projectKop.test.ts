import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const bron = (pad: string) => readFileSync(new URL(pad, import.meta.url), "utf8");

describe("de PDF van het werkgebied", () => {
  it("staat in de kop van het werkgebied", () => {
    expect(bron("./ProjectKop.tsx")).toMatch(/<ExportRegels [^\n]*formaten=\{WERKGEBIED_EXPORT_FORMATEN\}\s+onDownload=\{\(f, o\) => exporteerWerkgebied\(wg\.id, f, o\)\} voorstellenKeuze/);
  });

  it("staat niet in een paneel naast het gesprek: daar is geen export", () => {
    expect(bron("../werkplek/WerkgebiedArtefactPaneel.tsx")).not.toMatch(/ExportRegels|exporteerWerkgebied/);
  });

  it("vraagt standaard alleen wat een jurist beoordeelde (WA TRM H1, 8 nov 2026)", () => {
    const api = bron("../../lib/api.ts");
    expect(api).toMatch(/inhoud: opties\?\.metVoorstellen \? "alles" : "beoordeeld"/);
    expect(bron("../werkplek/ExportKnop.tsx")).toContain("Met de voorstellen van Lex");
  });
});
