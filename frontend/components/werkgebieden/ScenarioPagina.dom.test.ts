// @vitest-environment happy-dom
//
// De pagina van een scenario: een mislukte export wordt niet stil ingeslikt, maar staat als melding boven de pagina
// (`meld` van het werkgebied), zoals bij de open punten en de herleiding.
import { cleanup, fireEvent, render } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

const meld = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/components/werkgebieden/WerkgebiedProject", () => ({
  useWerkgebied: () => ({ wg: { id: "wg1", naam: "Uitstel" }, zetBreed: vi.fn(), laad: vi.fn(), meld }),
}));
vi.mock("@/lib/useScenario", () => ({
  useScenario: () => ({ scenario: { id: "s1", sid: "S01", naam: "Uitstel", inhoud: { stappen: [], praktijkvoorbeeld_id: "" } } }),
  useScenarios: () => ({ scenarios: [], laad: vi.fn() }),
}));
vi.mock("@/components/werkgebieden/ScenarioInhoud", () => ({
  ScenarioInhoud: () => null, ScenarioStatus: () => null, praktijkvoorbeeldTekst: () => "",
}));
vi.mock("@/components/ui/Pagina", () => ({
  PaginaKop: ({ acties }: { acties: unknown }) => h("div", null, acties as never),
  KleineActies: ({ links }: { links: unknown }) => h("div", null, links as never), Stip: () => null,
}));
vi.mock("@/components/werkplek/ExportKnop", () => ({
  ExportKnop: ({ onFout }: { onFout: (t: string) => void }) =>
    h("button", { "data-export": true, onClick: () => onFout("Exporteren is niet gelukt.") }, "Exporteren"),
}));

import { ScenarioPagina } from "./ScenarioPagina";

afterEach(() => { cleanup(); meld.mockClear(); });

describe("ScenarioPagina", () => {
  it("een mislukte export staat als waarschuwing boven de pagina", () => {
    render(h(ScenarioPagina, { scenarioId: "s1" }));
    fireEvent.click(document.querySelector("[data-export]")!);
    expect(meld).toHaveBeenCalledWith("waarschuwing", "Exporteren is niet gelukt.");
  });
});
