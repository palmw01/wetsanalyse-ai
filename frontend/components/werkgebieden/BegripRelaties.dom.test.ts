// @vitest-environment happy-dom
//
// De relaties van een begrip (fase F2): een voorstel van Lex vastleggen of afwijzen met een reden, een vastgelegde
// relatie bevestigen, afwijzen of verwijderen, de afgewezen relaties met hun reden, en zelf een relatie toevoegen
// (verwant vraagt een toelichting). Een vervangen begrip is alleen te lezen.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Begrip, BegripRelatie, BegripSamenvatting } from "@/lib/types";

const api = vi.hoisted(() => ({
  haalRelaties: vi.fn(),
  legRelatieVast: vi.fn(),
  wijsRelatieAf: vi.fn(),
  bevestigRelatie: vi.fn(),
  wijsVastgelegdeRelatieAf: vi.fn(),
  verwijderRelatie: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { BegripRelaties } from "./BegripRelaties";

const begrip = (over: Partial<Begrip> = {}) =>
  ({ id: "c1", revisie: 3, status: "concept", inhoud: { naam: "belastingaanslag" }, ...over }) as unknown as Begrip;
const ander = (id: string, naam: string, status = "concept") => ({ id, status, inhoud: { naam } }) as unknown as BegripSamenvatting;
const relatie = (id: string, over: Partial<BegripRelatie> = {}): BegripRelatie => ({
  id, van_begrip: "c1", naar_begrip: "c2", van_naam: "belastingaanslag", naar_naam: "navorderingsaanslag", type: "inclusie",
  herkomst: "analist", beoordeling: "akkoord", toelichting: "", bewijs: {}, door: "ada", ...over,
});

const andere = [ander("c1", "belastingaanslag"), ander("c2", "navorderingsaanslag"), ander("c3", "aanslag"), ander("c4", "oud", "vervangen")];

function toon(props: Partial<Parameters<typeof BegripRelaties>[0]> = {}) {
  const onGewijzigd = vi.fn(), onNaarBegrip = vi.fn();
  render(h(BegripRelaties, { id: "wg1", begrip: begrip(), andere, onGewijzigd, onNaarBegrip, weergave: "paneel", ...props }));
  return { onGewijzigd, onNaarBegrip };
}

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset().mockResolvedValue({ relaties: [], voorstellen: [] });
});
afterEach(() => cleanup());

describe("voorstellen van Lex", () => {
  const voorstel = relatie("v1", { herkomst: "lex", beoordeling: "voorgesteld", type: "kwalificatie",
    bewijs: { van: { element_id: "e1", tekst: "de aanslag", vindplaats: "art. 9" }, naar: { element_id: "e2", tekst: "de navordering", vindplaats: "art. 16" }, uitleg: ["zelfde zin"] } });

  it("toont de passages waarop het voorstel rust; *Akkoord* legt het vast", async () => {
    api.haalRelaties.mockResolvedValue({ relaties: [], voorstellen: [voorstel] });
    const { onGewijzigd } = toon();
    expect(await screen.findByText(/Uit de passages “de aanslag” \(art\. 9\) en “de navordering” \(art\. 16\) – zelfde zin/)).toBeTruthy();
    expect(screen.getByText("voorgesteld door Lex · kwalificatie")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Leg vast: belastingaanslag geldt als navorderingsaanslag"));
    expect(await screen.findByText("Relatie vastgelegd.")).toBeTruthy();
    expect(api.legRelatieVast).toHaveBeenCalledWith("wg1", { voorstel_id: "v1" });
    expect(onGewijzigd).toHaveBeenCalled();
  });

  it("afwijzen met een optionele reden", async () => {
    api.haalRelaties.mockResolvedValue({ relaties: [], voorstellen: [voorstel] });
    toon();
    fireEvent.click(await screen.findByLabelText("Wijs af: belastingaanslag geldt als navorderingsaanslag"));
    const veld = screen.getByLabelText("Reden om “belastingaanslag geldt als navorderingsaanslag” af te wijzen");
    expect((screen.getByText("Afwijzen") as HTMLButtonElement).disabled).toBe(false);
    fireEvent.change(veld, { target: { value: " te ruim " } });
    fireEvent.submit(veld.closest("form")!);
    expect(await screen.findByText("Voorstel afgewezen; Lex stelt het niet opnieuw voor.")).toBeTruthy();
    expect(api.wijsRelatieAf).toHaveBeenCalledWith("wg1", "v1", "te ruim");
  });
});

describe("vastgelegde relaties", () => {
  it("een veranderde relatie vraagt *Klopt nog*; verwijderen met een tweede klik; een fout zegt het", async () => {
    api.haalRelaties.mockResolvedValue({ relaties: [relatie("r1", { veranderd: true, toelichting: "zie MvT" })], voorstellen: [] });
    api.verwijderRelatie.mockRejectedValue({ status: 409, detail: "Al verwijderd." });
    toon();
    expect(await screen.findByText(/Een van beide begrippen veranderde/)).toBeTruthy();
    expect(screen.getByText(/inclusie · door de analist · ada – zie MvT/)).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Klopt nog: belastingaanslag omvat ook navorderingsaanslag"));
    expect(await screen.findByText("Relatie bevestigd.")).toBeTruthy();
    expect(api.bevestigRelatie).toHaveBeenCalledWith("wg1", "r1");
    fireEvent.click(screen.getByLabelText("Verwijder: belastingaanslag omvat ook navorderingsaanslag"));
    fireEvent.click(screen.getByText("Verwijderen?"));
    expect(await screen.findByText("Al verwijderd.")).toBeTruthy();
  });

  it("een vastgelegde relatie afwijzen kan zonder reden", async () => {
    api.haalRelaties.mockResolvedValue({ relaties: [relatie("r1", { type: "hierarchie" })], voorstellen: [] });
    toon();
    fireEvent.click(await screen.findByLabelText("Wijs af: navorderingsaanslag is een soort belastingaanslag"));
    fireEvent.click(screen.getByText("Afwijzen"));
    await waitFor(() => expect(api.wijsVastgelegdeRelatieAf).toHaveBeenCalledWith("wg1", "r1", ""));
  });

  it("afwijzen met een reden; de afgewezen staan ingeklapt met wie en waarom", async () => {
    api.haalRelaties.mockResolvedValue({ relaties: [
      relatie("r1", { type: "hierarchie" }),
      relatie("r2", { beoordeling: "afgewezen", type: "uitsluiting", bewijs: { afwijzing: { reden: "klopt niet", door: "bo", op: "", was_door: "ada" } } }),
      relatie("r3", { beoordeling: "afgewezen", type: "verwant", toelichting: "eigen reden" }),
      relatie("r4", { type: "opvolging" }),
    ], voorstellen: [] });
    toon();
    // Een soort-relatie leest van rechts naar links.
    const naam = "navorderingsaanslag is een soort belastingaanslag";
    fireEvent.click(await screen.findByLabelText(`Wijs af: ${naam}`));
    fireEvent.change(screen.getByLabelText(`Reden om “${naam}” af te wijzen`), { target: { value: "andersom" } });
    fireEvent.click(screen.getByText("Afwijzen"));
    expect(await screen.findByText("Relatie afgewezen; ze blijft in de historie staan.")).toBeTruthy();
    expect(api.wijsVastgelegdeRelatieAf).toHaveBeenCalledWith("wg1", "r1", "andersom");
    fireEvent.click(screen.getByText("Afgewezen (2)"));
    expect(screen.getByText(/klopt niet \(afgewezen door bo, eerder vastgelegd door ada\)/)).toBeTruthy();
    expect(screen.getByText(/– eigen reden/)).toBeTruthy();
  });

  it("zonder relaties een lege regel; een vervangen begrip is alleen te lezen en noemt wat het verving", async () => {
    toon();
    expect(await screen.findByText("Nog geen relaties met andere begrippen.")).toBeTruthy();
    expect(screen.getByText("Relatie toevoegen")).toBeTruthy();
    cleanup();
    api.haalRelaties.mockResolvedValue({ relaties: [relatie("r1")], voorstellen: [relatie("v1", { beoordeling: "voorgesteld" })] });
    const { onNaarBegrip } = toon({ begrip: begrip({ status: "vervangen", vervangt: [{ begrip_id: "c9", naam: "aanslag oud", reden: "splitsing" }] } as Partial<Begrip>) });
    await screen.findByText("navorderingsaanslag");
    expect(screen.queryByText("Relatie toevoegen")).toBeNull();
    expect(screen.queryByText("Akkoord")).toBeNull();
    expect(screen.queryByLabelText(/^Verwijder:/)).toBeNull();
    expect(screen.getByText(/\(splitsing\)/)).toBeTruthy();
    fireEvent.click(screen.getByText("aanslag oud"));
    expect(onNaarBegrip).toHaveBeenCalledWith("c9");
  });
});

describe("zelf een relatie toevoegen", () => {
  it("alleen naar een ander, niet vervangen begrip; verwant vraagt een toelichting", async () => {
    const { onGewijzigd } = toon({ weergave: "pagina" });
    fireEvent.click(await screen.findByText("Relatie toevoegen"));
    const opties = [...(screen.getByLabelText("Ander begrip") as HTMLSelectElement).options].map((o) => o.text);
    expect(opties).toEqual(["Kies een begrip…", "navorderingsaanslag", "aanslag"]);
    const vastleggen = screen.getByText("Vastleggen") as HTMLButtonElement;
    expect(vastleggen.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Soort relatie"), { target: { value: "verwant" } });
    fireEvent.change(screen.getByLabelText("Ander begrip"), { target: { value: "c3" } });
    expect(vastleggen.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Toelichting bij de relatie"), { target: { value: " zelfde kern " } });
    expect(vastleggen.disabled).toBe(false);
    fireEvent.click(vastleggen);
    await waitFor(() => expect(api.legRelatieVast).toHaveBeenCalledWith("wg1",
      { van_begrip: "c1", naar_begrip: "c3", type: "verwant", toelichting: "zelfde kern" }));
    await waitFor(() => expect(screen.queryByLabelText("Soort relatie")).toBeNull());
    expect(onGewijzigd).toHaveBeenCalled();
  });

  it("een soort-van draait de richting om; annuleren sluit het formulier", async () => {
    toon();
    fireEvent.click(await screen.findByText("Relatie toevoegen"));
    fireEvent.change(screen.getByLabelText("Soort relatie"), { target: { value: "soort-van" } });
    fireEvent.change(screen.getByLabelText("Ander begrip"), { target: { value: "c3" } });
    fireEvent.click(screen.getByText("Vastleggen"));
    await waitFor(() => expect(api.legRelatieVast).toHaveBeenCalledWith("wg1", { van_begrip: "c3", naar_begrip: "c1", type: "hierarchie" }));
    fireEvent.click(await screen.findByText("Relatie toevoegen"));
    fireEvent.click(screen.getByText("Annuleren"));
    expect(screen.queryByLabelText("Soort relatie")).toBeNull();
  });
});
