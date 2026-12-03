// @vitest-environment happy-dom
//
// De gesprekken in de sidebar (spoor G1): per werkgebied een uitklapbare groep, de losse gesprekken, het archief, de
// zoekresultaten, en per gesprek het menu (hernoemen ter plekke, verplaatsen, archiveren, verwijderen na een eigen
// bevestiging).
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { GesprekSamenvatting } from "@/lib/types";

const api = vi.hoisted(() => ({ lijstWerkgebieden: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { GesprekLijst, type GesprekLijstStand } from "./GesprekLijst";

const gesprek = (id: string, over: Partial<GesprekSamenvatting> = {}): GesprekSamenvatting => ({
  id, titel: `Gesprek ${id}`, aantal_berichten: 4, updated: "2026-11-30T10:00:00Z", ...over,
});
const gesprekken = [
  gesprek("a", { werkgebied_id: "wg1", werkgebied_naam: "Box 3" }),
  gesprek("b"),
  gesprek("c", { ouder_id: "b", profiel: "bronnen", titel: "" }),
  gesprek("d", { gearchiveerd: "2026-11-01T10:00:00Z" }),
];

function lijst(props: Partial<Parameters<typeof GesprekLijst>[0]> = {}) {
  const acties = { onOpen: vi.fn(), onHernoem: vi.fn(), onVerwijder: vi.fn(), onArchiveer: vi.fn(), onVerplaats: vi.fn(), onNieuwInWerkgebied: vi.fn() };
  render(h(GesprekLijst, { gesprekken, activeId: "b", ...acties, ...props }));
  return acties;
}
const rij = (id: string) => within(document.querySelector(`[data-gesprek-rij="${id}"]`) as HTMLElement);

beforeEach(() => {
  localStorage.clear();
  api.lijstWerkgebieden.mockReset();
});
afterEach(() => cleanup());

describe("de indeling", () => {
  it("werkgebieden, losse gesprekken met hun deelgesprekken, en het archief dicht", () => {
    const acties = lijst();
    expect(screen.getByText("Box 3")).toBeTruthy();
    expect(rij("a").getByText("Gesprek a")).toBeTruthy();
    expect(rij("b").getByText("Gesprek b").closest("button")!.getAttribute("aria-current")).toBe("page");
    expect(document.querySelector('[data-deelgesprek="b"]')).toBeTruthy();
    expect(rij("c").getByText("Nieuw gesprek")).toBeTruthy();
    expect(screen.getByText(/Archief \(1\)/)).toBeTruthy();
    expect(document.querySelector('[data-gesprek-rij="d"]')).toBeNull();
    fireEvent.click(rij("a").getByText("Gesprek a"));
    expect(acties.onOpen).toHaveBeenCalledWith("a");
    fireEvent.click(screen.getByLabelText("Nieuw gesprek in Box 3"));
    expect(acties.onNieuwInWerkgebied).toHaveBeenCalledWith("wg1");
  });

  it("een werkgebiedgroep klapt dicht, en blijft dicht na opnieuw openen", () => {
    lijst();
    fireEvent.click(screen.getByText("Box 3"));
    expect(document.querySelector('[data-gesprek-rij="a"]')).toBeNull();
    cleanup();
    lijst();
    expect(document.querySelector('[data-gesprek-rij="a"]')).toBeNull();
    fireEvent.click(screen.getByText("Box 3"));
    expect(document.querySelector('[data-gesprek-rij="a"]')).toBeTruthy();
  });

  it("het archief opent zonder stand zelf", () => {
    lijst();
    fireEvent.click(screen.getByText(/Archief \(1\)/));
    expect(rij("d").getByText("Gesprek d")).toBeTruthy();
  });

  it("leeg, laden en een laadfout met opnieuw proberen", () => {
    const onOpnieuw = vi.fn();
    lijst({ gesprekken: [] });
    expect(screen.getByText("Nog geen gesprekken.")).toBeTruthy();
    cleanup();
    lijst({ gesprekken: [], laadFout: "api weg", onOpnieuw });
    fireEvent.click(screen.getByText("Opnieuw proberen"));
    expect(onOpnieuw).toHaveBeenCalled();
    cleanup();
    lijst({ gesprekken: [gesprek("x", { werkgebied_id: "wg1", werkgebied_naam: "Box 3" })] });
    expect(screen.getByText("Geen losse gesprekken.")).toBeTruthy();
  });
});

describe("met een stand van de sidebar", () => {
  const gepagineerd = { lijst: null, meer: false, laden: false, fout: null, onMeer: vi.fn() };
  const stand = (over: Partial<GesprekLijstStand> = {}): GesprekLijstStand => ({
    meer: false, onMeer: vi.fn(),
    archief: { ...gepagineerd, open: false, onWissel: vi.fn() },
    zoek: { ...gepagineerd, term: "", onTerm: vi.fn() },
    ...over,
  });

  it("*Meer laden* onder de actieve gesprekken en in het archief; het aantal pas als het bekend is", () => {
    const s = stand({ meer: true, archief: { ...gepagineerd, lijst: [gesprek("d", { gearchiveerd: "x" })], meer: true, open: true, onWissel: vi.fn(), onMeer: vi.fn() } });
    lijst({ gesprekken: gesprekken.slice(0, 2), stand: s });
    expect(screen.getByText(/Archief \(1\+\)/)).toBeTruthy();
    const knoppen = screen.getAllByText("Meer laden");
    fireEvent.click(knoppen[0]);
    expect(s.onMeer).toHaveBeenCalled();
    fireEvent.click(knoppen[1]);
    expect(s.archief.onMeer).toHaveBeenCalled();
    fireEvent.click(screen.getByText(/Archief/));
    expect(s.archief.onWissel).toHaveBeenCalled();
  });

  it("het archief: laden, een fout, of leeg", () => {
    lijst({ gesprekken: gesprekken.slice(0, 2), stand: stand({ archief: { ...gepagineerd, open: true, onWissel: vi.fn() } }) });
    expect(screen.getByText("Laden…")).toBeTruthy();
    expect(screen.getByText("Archief")).toBeTruthy();
    cleanup();
    lijst({ gesprekken: gesprekken.slice(0, 2), stand: stand({ archief: { ...gepagineerd, fout: "Archief niet geladen.", open: true, onWissel: vi.fn() } }) });
    expect(screen.getByText("Archief niet geladen.")).toBeTruthy();
    cleanup();
    lijst({ gesprekken: gesprekken.slice(0, 2), stand: stand({ archief: { ...gepagineerd, lijst: [], open: true, onWissel: vi.fn() } }) });
    expect(screen.getByText("Geen gearchiveerde gesprekken.")).toBeTruthy();
  });

  it("de zoekresultaten noemen waar een gesprek staat", () => {
    const zoek = (over: Partial<GesprekLijstStand["zoek"]>) => stand({ zoek: { ...gepagineerd, term: "box", onTerm: vi.fn(), ...over } });
    lijst({ stand: zoek({ lijst: [gesprekken[0], gesprekken[3]], meer: true }) });
    expect(rij("a").getByText(/ · Box 3/)).toBeTruthy();
    expect(rij("d").getByText(/ · archief/)).toBeTruthy();
    expect(screen.getByText("Meer laden")).toBeTruthy();
    cleanup();
    lijst({ stand: zoek({}) });
    expect(screen.getByText("Zoeken…")).toBeTruthy();
    cleanup();
    lijst({ stand: zoek({ lijst: [] }) });
    expect(screen.getByText("Geen gesprekken gevonden.")).toBeTruthy();
    cleanup();
    lijst({ stand: zoek({ fout: "Zoeken lukt niet." }) });
    expect(screen.getByText("Zoeken lukt niet.")).toBeTruthy();
  });

  it("de stand van een lopende beurt en van een deelgesprek", () => {
    lijst({ stand: stand({ runStanden: { b: "bezig" } as GesprekLijstStand["runStanden"], delegatieStanden: { c: "vraag" } as GesprekLijstStand["delegatieStanden"] }) });
    expect(document.querySelector('[data-deelgesprek-stand="vraag"]')).toBeTruthy();
  });
});

describe("het menu per gesprek", () => {
  const menu = (id: string, naam: string) => fireEvent.click(rij(id).getByLabelText(`Acties voor ${naam}`));

  it("hernoemen gaat ter plekke; Enter slaat de nieuwe naam op", async () => {
    const acties = lijst();
    menu("b", "Gesprek b");
    fireEvent.click(screen.getByText("Hernoemen"));
    const veld = screen.getByLabelText("Naam van het gesprek");
    fireEvent.change(veld, { target: { value: "  Nieuwe naam " } });
    fireEvent.keyDown(veld, { key: "Enter" });
    await waitFor(() => expect(acties.onHernoem).toHaveBeenCalledWith("b", "Nieuwe naam"));
  });

  it("verplaatsen naar een ander werkgebied, of terug naar de recente gesprekken", async () => {
    api.lijstWerkgebieden.mockResolvedValue([{ id: "wg1", naam: "Box 3" }, { id: "wg2", naam: "Toeslagen" }]);
    const acties = lijst();
    menu("a", "Gesprek a");
    fireEvent.click(screen.getByText("Naar ander werkgebied…"));
    fireEvent.click(await screen.findByText("Toeslagen"));
    expect(acties.onVerplaats).toHaveBeenCalledWith("a", "wg2");
    menu("a", "Gesprek a");
    fireEvent.click(screen.getByText("Naar recente gesprekken"));
    expect(acties.onVerplaats).toHaveBeenLastCalledWith("a", "");
  });

  it("verplaatsen: geen ander werkgebied, een laadfout, en terug", async () => {
    api.lijstWerkgebieden.mockResolvedValueOnce([{ id: "wg1", naam: "Box 3" }]).mockRejectedValueOnce(new Error("weg"));
    lijst();
    menu("a", "Gesprek a");
    fireEvent.click(screen.getByText("Naar ander werkgebied…"));
    expect(await screen.findByText("Geen ander werkgebied.")).toBeTruthy();
    fireEvent.click(screen.getByText("Terug"));
    fireEvent.click(screen.getByText("Naar ander werkgebied…"));
    expect(await screen.findByText("De werkgebieden zijn niet geladen.")).toBeTruthy();
  });

  it("verwijderen biedt eerst archiveren aan", () => {
    const acties = lijst();
    menu("b", "Gesprek b");
    fireEvent.click(screen.getByText("Verwijderen…"));
    expect(screen.getByText("Gesprek definitief verwijderen?")).toBeTruthy();
    fireEvent.click(screen.getByText("Annuleren"));
    fireEvent.click(screen.getByText("Verwijderen…"));
    fireEvent.click(screen.getByText("Archiveren"));
    expect(acties.onArchiveer).toHaveBeenCalledWith("b", true);
    menu("b", "Gesprek b");
    fireEvent.click(screen.getByText("Verwijderen…"));
    fireEvent.click(screen.getByText("Definitief verwijderen"));
    expect(acties.onVerwijder).toHaveBeenCalledWith("b");
  });
});
