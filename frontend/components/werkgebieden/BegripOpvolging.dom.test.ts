// @vitest-environment happy-dom
//
// Een begrip opvolgen (fase F2, ADR-006): een nieuwe betekenis (in een werkgebied of, generiek, met het werkgebied van de
// passages), combineren met een ander begrip (en kiezen welk blijft), of combineren met een generiek begrip. De reden
// is verplicht; een revisieconflict zegt wat er gebeurde.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Begrip, BegripSamenvatting } from "@/lib/types";

const api = vi.hoisted(() => ({
  geefNieuweBetekenis: vi.fn(),
  geefGeneriekNieuweBetekenis: vi.fn(),
  combineerBegrippen: vi.fn(),
  combineerMetGeneriek: vi.fn(),
  zoekBegrippen: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { BegripOpvolging } from "./BegripOpvolging";

const begrip = (over: Partial<Begrip> = {}) =>
  ({ id: "c1", revisie: 4, inhoud: { naam: "termijn", definitie: "Een tijdvak." }, ...over }) as unknown as Begrip;
const kandidaten = [{ id: "c2", revisie: 2, inhoud: { naam: "betalingstermijn", definitie: "" } }] as unknown as BegripSamenvatting[];

function toon(soort: "nieuw" | "combineren" | "generiek", props: Partial<Parameters<typeof BegripOpvolging>[0]> = {}) {
  const onSluit = vi.fn(), onKlaar = vi.fn();
  render(h(BegripOpvolging, { soort, id: "wg1", begrip: begrip(), kandidaten, onSluit, onKlaar, ...props }));
  return { onSluit, onKlaar };
}

beforeEach(() => {
  for (const f of Object.values(api)) f.mockReset().mockResolvedValue({ id: "c9" });
});
afterEach(() => cleanup());

describe("een nieuwe betekenis", () => {
  it("met een optionele reden; geldig vanaf gaat mee, en de opvolger opent", async () => {
    const { onKlaar } = toon("nieuw");
    const knop = screen.getByText("Maak opvolger") as HTMLButtonElement;
    expect(knop.disabled).toBe(false);
    fireEvent.change(screen.getByLabelText("Reden voor de nieuwe betekenis"), { target: { value: " wetswijziging " } });
    fireEvent.change(screen.getByLabelText("Geldig vanaf"), { target: { value: "2027-01-01" } });
    fireEvent.click(knop);
    await waitFor(() => expect(onKlaar).toHaveBeenCalledWith("c9"));
    expect(api.geefNieuweBetekenis).toHaveBeenCalledWith("wg1", "c1", { verwachte_revisie: 4, reden: "wetswijziging", geldig_vanaf: "2027-01-01" });
  });

  it("een revisieconflict zegt dat een begrip net veranderde", async () => {
    api.geefNieuweBetekenis.mockRejectedValue({ status: 412, detail: "conflict", data: { fout: "revisie_conflict" } });
    const { onKlaar } = toon("nieuw");
    fireEvent.change(screen.getByLabelText("Reden voor de nieuwe betekenis"), { target: { value: "x" } });
    fireEvent.click(screen.getByText("Maak opvolger"));
    expect(await screen.findByText(/Een van beide begrippen veranderde net/)).toBeTruthy();
    expect(onKlaar).not.toHaveBeenCalled();
  });

  it("generiek: het werkgebied met passages; met één staat het al gekozen", async () => {
    const gebruik = [{ werkgebied_id: "wg2", naam: "Box 3", passages: 2 }, { werkgebied_id: "wg3", naam: "Leeg", passages: 0 }];
    const { onKlaar } = toon("nieuw", { id: "", begrip: begrip({ gebruik } as Partial<Begrip>) });
    expect((screen.getByLabelText("Werkgebied van de nieuwe betekenis") as HTMLSelectElement).value).toBe("wg2");
    fireEvent.change(screen.getByLabelText("Reden voor de nieuwe betekenis"), { target: { value: "anders" } });
    fireEvent.click(screen.getByText("Maak opvolger"));
    await waitFor(() => expect(onKlaar).toHaveBeenCalled());
    expect(api.geefGeneriekNieuweBetekenis).toHaveBeenCalledWith("c1", { verwachte_revisie: 4, reden: "anders", geldig_vanaf: "", werkgebied_id: "wg2" });
  });

  it("generiek zonder passages kan het niet, en zegt waarom", () => {
    toon("nieuw", { id: "", begrip: begrip({ gebruik: [] } as Partial<Begrip>) });
    expect(screen.getByText(/Geen werkgebied heeft passages bij dit begrip/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Reden voor de nieuwe betekenis"), { target: { value: "x" } });
    expect((screen.getByText("Maak opvolger") as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("combineren", () => {
  it("vergelijkt beide definities; dit begrip blijft standaard", async () => {
    const { onKlaar } = toon("combineren");
    fireEvent.change(screen.getByLabelText("Combineren met"), { target: { value: "c2" } });
    expect(screen.getByText("Een tijdvak.")).toBeTruthy();
    expect(screen.getByText("Nog geen definitie.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Reden om te combineren"), { target: { value: " hetzelfde " } });
    fireEvent.click(screen.getByRole("button", { name: "Combineren" }));
    await waitFor(() => expect(onKlaar).toHaveBeenCalledWith("c9"));
    expect(api.combineerBegrippen).toHaveBeenCalledWith("wg1", "c1", { verwachte_revisie: 4, ander_begrip_id: "c2", ander_revisie: 2, reden: "hetzelfde" });
  });

  it("kies je het andere begrip, dan blijft dat; een fout komt in beeld", async () => {
    api.combineerBegrippen.mockRejectedValue({ status: 409, detail: "Al vervangen." });
    toon("combineren");
    fireEvent.change(screen.getByLabelText("Combineren met"), { target: { value: "c2" } });
    fireEvent.click(screen.getAllByRole("radio")[1]);
    fireEvent.change(screen.getByLabelText("Reden om te combineren"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: "Combineren" }));
    expect(await screen.findByText("Al vervangen.")).toBeTruthy();
    expect(api.combineerBegrippen).toHaveBeenCalledWith("wg1", "c2", { verwachte_revisie: 2, ander_begrip_id: "c1", ander_revisie: 4, reden: "x" });
  });
});

describe("combineren met een generiek begrip", () => {
  it("haalt de geaccordeerde generieke begrippen op; het generieke blijft", async () => {
    api.zoekBegrippen.mockResolvedValue({ resultaten: [{ id: "g1", naam: "termijn (generiek)", definitie: "" }] });
    const { onKlaar, onSluit } = toon("generiek");
    const lijst = await screen.findByLabelText("Generiek begrip");
    await screen.findByText("termijn (generiek)");
    expect(String(api.zoekBegrippen.mock.calls[0][0])).toBe("kader=generiek&status=geaccordeerd");
    fireEvent.change(lijst, { target: { value: "g1" } });
    expect(screen.getByText("Nog geen definitie.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Reden om te combineren"), { target: { value: "zelfde" } });
    fireEvent.click(screen.getByRole("button", { name: "Combineren" }));
    await waitFor(() => expect(onKlaar).toHaveBeenCalled());
    expect(api.combineerMetGeneriek).toHaveBeenCalledWith("wg1", "c1", { verwachte_revisie: 4, generiek_id: "g1", reden: "zelfde" });
    fireEvent.click(screen.getByText("Annuleren"));
    expect(onSluit).toHaveBeenCalled();
  });

  it("kunnen ze niet laden, dan zegt hij dat", async () => {
    api.zoekBegrippen.mockRejectedValue(new Error(""));
    toon("generiek");
    expect(await screen.findByText("De generieke begrippen konden niet worden geladen.")).toBeTruthy();
  });
});
