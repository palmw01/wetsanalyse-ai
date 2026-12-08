// @vitest-environment happy-dom
//
// De begripskenmerken van fase 3a (G6): valideren na een naspeling of een review (een stempel, geen status; de
// naspeling staat voorgekozen als die er is), *kenmerk van* met het voorstel uit een markeringrelatie (alleen overnemen
// of afwijzen), en de interpretatiebronnen.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Begrip } from "@/lib/types";
import type { BegripStand } from "@/lib/useBegrip";

import { GevalideerdLabel, KenmerkenBlok, ValiderenBlok } from "./BegripKenmerken";

const NASPELING = { naspeling_id: "n1", werkgebied_id: "wg1", scenario_id: "s1", sid: "S01", scenario: "Ouder vraagt aan",
  afgerond: "2026-12-08T10:00:00+00:00" };

const begrip = (over: Partial<Begrip> = {}) =>
  ({ id: "c1", revisie: 4, status: "geaccordeerd", inhoud: { naam: "toeslagpartner" }, klasse: null, ...over }) as unknown as Begrip;

function stand(over: Partial<BegripStand> = {}) {
  const api = { valideer: vi.fn().mockResolvedValue({}), wijzig: vi.fn().mockResolvedValue({}) };
  const muteer = vi.fn(async (actie: (r: number) => Promise<unknown>) => { await actie(4); return true; });
  return { api, muteer, lijst: { begrippen: [] }, ...over } as unknown as BegripStand & { api: typeof api; muteer: typeof muteer };
}

afterEach(() => cleanup());

describe("valideren", () => {
  it("zegt dat het kan na een naspeling en kiest die voor", async () => {
    const s = stand();
    render(h(ValiderenBlok, { stand: s, begrip: begrip({ validatie_mogelijk: [NASPELING] }) }));
    expect(screen.getByText(/Kan gevalideerd worden: nagespeeld in scenario S01 \(Ouder vraagt aan\)/)).toBeTruthy();
    fireEvent.click(screen.getByText("Valideren"));
    expect((screen.getByLabelText("Een naspeling waarin elke stap klopte") as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getAllByText("Valideren").at(-1)!);
    await waitFor(() => expect(s.api.valideer).toHaveBeenCalledWith(4, { soort: "naspeling", naspeling_id: "n1" }));
  });

  it("zonder naspeling een review, met discipline en toelichting verplicht", async () => {
    const s = stand();
    render(h(ValiderenBlok, { stand: s, begrip: begrip() }));
    expect(screen.queryByText(/Kan gevalideerd worden/)).toBeNull();
    fireEvent.click(screen.getByText("Valideren"));
    expect((screen.getByLabelText("Een naspeling waarin elke stap klopte") as HTMLInputElement).disabled).toBe(true);
    const knop = () => screen.getAllByText("Valideren").at(-1) as HTMLButtonElement;
    expect(knop().disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/Discipline/), { target: { value: " uitvoering " } });
    fireEvent.change(screen.getByLabelText(/Toelichting/), { target: { value: "klopt in de praktijk" } });
    fireEvent.click(knop());
    await waitFor(() => expect(s.api.valideer).toHaveBeenCalledWith(4,
      { soort: "review", discipline: "uitvoering", toelichting: "klopt in de praktijk" }));
  });

  it("een gevalideerd begrip toont de stempel, een concept niets", () => {
    const validatie = { door: "jurist", wanneer: "2026-12-08T10:00:00+00:00", revisie: 5,
      waarmee: { soort: "naspeling" as const, naspeling_id: "n1", sid: "S01", scenario: "Ouder vraagt aan" } };
    const { unmount } = render(h(ValiderenBlok, { stand: stand(), begrip: begrip({ validatie }) }));
    expect(screen.getByText(/Gevalideerd door jurist op 8 dec 2026, met een naspeling van scenario S01/)).toBeTruthy();
    expect(screen.queryByText("Valideren")).toBeNull();
    unmount();
    render(h(ValiderenBlok, { stand: stand(), begrip: begrip({ status: "concept" }) }));
    expect(screen.queryByText("Valideren")).toBeNull();
  });

  it("het label heeft een eigen toon", () => {
    render(h(GevalideerdLabel));
    expect(screen.getByText("Gevalideerd").className).toContain("bg-aandacht-groen-tekst");
  });
});

describe("kenmerk van", () => {
  const props = (s: BegripStand, b: Begrip) => ({ stand: s, begrip: b, weergave: "paneel" as const, bewerkbaar: true, onOnbewaard: () => {} });

  it("het voorstel uit de markeringrelatie neem je over of wijs je af; niets wordt stil gevuld", async () => {
    const s = stand();
    const b = begrip({ kenmerk_van_voorstellen: [{ begrip_id: "c2", naam: "kind", element_id: "e2", via_element_id: "e1" }] });
    render(h(KenmerkenBlok, props(s, b)));
    expect(screen.getByText("Voorstel van Lex")).toBeTruthy();
    expect(s.api.wijzig).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("Afwijzen"));
    await waitFor(() => expect(s.api.wijzig).toHaveBeenCalledWith(4, expect.objectContaining({ kenmerk_van_afgewezen: ["c2"] })));
    fireEvent.click(screen.getByText("Overnemen"));
    await waitFor(() => expect(s.api.wijzig).toHaveBeenCalledWith(4, expect.objectContaining({ kenmerk_van: "c2" })));
  });

  it("toont de naam van het begrip waarvan het een kenmerk is", () => {
    render(h(KenmerkenBlok, props(stand(), begrip({ inhoud: { naam: "leeftijd", kenmerk_van: "c2" }, kenmerk_van: { begrip_id: "c2", naam: "kind" } } as Partial<Begrip>))));
    expect(screen.getByText("kind")).toBeTruthy();
  });
});

describe("interpretatiebronnen", () => {
  it("leest ze als regel en voegt er een toe; instantie alleen bij jurisprudentie", async () => {
    const s = stand();
    const b = begrip({ inhoud: { naam: "toeslagpartner", interpretatiebronnen: [
      { soort: "jurisprudentie", vindplaats: "ECLI:NL:HR:2020:123", instantie: "Hoge Raad", onherroepelijk: "ja", duiding: "ruim uitgelegd" },
    ] } } as Partial<Begrip>);
    render(h(KenmerkenBlok, { stand: s, begrip: b, weergave: "paneel", bewerkbaar: true, onOnbewaard: () => {} }));
    expect(screen.getByText("Jurisprudentie: ECLI:NL:HR:2020:123 (Hoge Raad, onherroepelijk: ja)")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Interpretatiebronnen bewerken"));
    fireEvent.click(screen.getByText("Interpretatiebron toevoegen"));
    const soorten = screen.getAllByLabelText("Soort") as HTMLSelectElement[];
    fireEvent.change(soorten[1], { target: { value: "wetsgeschiedenis" } });
    expect(screen.getAllByLabelText(/^Instantie/)).toHaveLength(1);
    fireEvent.change(screen.getAllByLabelText(/Vindplaats/)[1], { target: { value: " Kamerstukken II 2004/05, 29764, nr. 3 " } });
    fireEvent.click(screen.getByText("Opslaan"));
    await waitFor(() => expect(s.api.wijzig).toHaveBeenCalled());
    expect(s.api.wijzig.mock.calls[0][1].interpretatiebronnen).toEqual([
      { soort: "jurisprudentie", vindplaats: "ECLI:NL:HR:2020:123", instantie: "Hoge Raad", onherroepelijk: "ja", duiding: "ruim uitgelegd" },
      { soort: "wetsgeschiedenis", vindplaats: "Kamerstukken II 2004/05, 29764, nr. 3" },
    ]);
  });
});
