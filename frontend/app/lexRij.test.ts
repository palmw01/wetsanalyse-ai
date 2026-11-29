import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

/** Eén vorm voor een beurt van Lex (15 nov 2026, melding van de gebruiker: bij een annotatie stond het denkproces
 *  onderaan, bij een antwoord bovenaan). Elke soort rij van Lex gaat door `LexRij`, die het denkproces bovenaan zet,
 *  met één label. Een rij die zelf avatar, naam en denkproces opbouwt, komt niet terug. */

const RIJ = readFileSync(join(__dirname, "..", "components/werkplek/ThreadRij.tsx"), "utf8");

describe("een beurt van Lex heeft één vorm", () => {
  it("de naam Lex boven een beurt staat alleen in LexRij", () => {
    // De naam is een prop met Lex als default: het overzicht van `/help` is een bericht van de werkplek zelf.
    expect(RIJ.match(/font-medium text-muted">\{naam\}<\/p>/g)?.length).toBe(1);
    expect(RIJ).toContain('function LexRij({ denk, denkt = false, naam = "Lex", children }');
    expect(RIJ).not.toMatch(/font-medium text-muted">Lex<\/p>/);
  });

  it("het denkproces staat alleen in LexRij en in het spoor per lid van een reeks", () => {
    const plekken = RIJ.match(/<DenkProces /g) ?? [];
    expect(plekken.length).toBe(2);
    expect(RIJ).toContain("spoor={(o, actief) => o.denk && <DenkProces tekst={o.denk} actief={actief} />}");
  });

  it("het denkproces heeft één label", () => {
    expect(RIJ).not.toContain("Zo is dit tot stand gekomen");
    expect(RIJ).not.toMatch(/<DenkProces[^>]*label=/);
  });

  it("het denkproces klapt nooit vanzelf open of dicht (zoals Claude, besluit gebruiker 28 nov 2026)", () => {
    const blok = RIJ.slice(RIJ.indexOf("function DenkProces("), RIJ.indexOf("function Brongetrouwheid("));
    expect(blok).toContain("const [open, setOpen] = useState(false);");
    expect(blok).not.toMatch(/\?\? actief|useState\(actief/);
    // De kop wijst naar de tijdlijn die hij opent, voor wie met een schermlezer of het toetsenbord werkt.
    expect(blok).toContain("aria-controls={blokId}");
    expect(blok).toContain("id={blokId}");
  });

  it("de drie puntjes van Lex staan vóór de kop zolang de beurt loopt (besluit gebruiker 29 nov 2026)", () => {
    const blok = RIJ.slice(RIJ.indexOf("function DenkProces("), RIJ.indexOf("function Brongetrouwheid("));
    expect(blok).toContain("{actief && <Denkt />}");
  });
});
