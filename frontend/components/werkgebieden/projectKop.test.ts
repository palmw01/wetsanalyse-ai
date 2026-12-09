import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const bron = (pad: string) => readFileSync(new URL(pad, import.meta.url), "utf8");

describe("het rapport van het werkgebied", () => {
  it("staat in de kop van het werkgebied", () => {
    expect(bron("./ProjectKop.tsx")).toMatch(/<ExportRegels [^\n]*formaten=\{WERKGEBIED_EXPORT_FORMATEN\}\s+onDownload=\{\(f\) => exporteerWerkgebied\(wg\.id, f\)\} \/>/);
  });

  it("staat niet in een paneel naast het gesprek: daar is geen export", () => {
    expect(bron("../werkplek/WerkgebiedArtefactPaneel.tsx")).not.toMatch(/ExportRegels|exporteerWerkgebied/);
  });

  it("vraagt alleen wat een jurist beoordeelde (WA TRM H1), zonder tweede PDF-keuze (9 dec 2026)", () => {
    expect(bron("../../lib/api.ts")).toMatch(/inhoud: "beoordeeld"/);
    const regels = bron("../werkplek/ExportKnop.tsx");
    expect(regels).not.toMatch(/menuitemcheckbox|Met de voorstellen van Lex/);
    // Eén regel *Exporteren* die openklapt naar de vormen eronder.
    expect(regels).toMatch(/aria-expanded=\{open\}[^>]*data-exporteren/);
  });
});
