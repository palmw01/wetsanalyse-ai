// @vitest-environment happy-dom
//
// De beoordeling van een afleidingsregel: accorderen en afwijzen kunnen zonder reden (besluit gebruiker 10 dec 2026);
// een afgewezen regel vervangen vraagt wel een opvolger.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Regel, RegelKeten } from "@/lib/regels";
import type { RegelStand } from "@/lib/useRegel";

const api = vi.hoisted(() => ({ accordeerRegel: vi.fn(), wijsRegelAf: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { Beoordeling } from "./RegelInhoud";

const regel = (over: Partial<Regel> = {}) => ({
  id: "r4", werkgebied_id: "w", status: "concept", revisie: 3, herkomst: "import", opvolger_van: null, vervangen_door: null,
  accorderen: { mag: true, redenen: [] }, signalen: [], geaccordeerd_door: null, geaccordeerd_op: null,
  inhoud: { soort: "rekenregel" }, ...over,
}) as unknown as Regel;

function stand() {
  const muteer = vi.fn(async (actie: (r: number) => Promise<unknown>) => { await actie(3); return true; });
  return { muteer, bezig: false, alleenLezen: false } as unknown as RegelStand & { muteer: typeof muteer };
}

beforeEach(() => { api.accordeerRegel.mockReset().mockResolvedValue({}); api.wijsRegelAf.mockReset().mockResolvedValue({}); });
afterEach(() => cleanup());

describe("beoordeling van een regel", () => {
  it("accorderen kan zonder reden", async () => {
    render(h(Beoordeling, { stand: stand(), regel: regel() }));
    expect(screen.getByLabelText("Waarom accordeer je de regel? (optioneel)")).toBeTruthy();
    fireEvent.click(screen.getByText("Accorderen"));
    await waitFor(() => expect(api.accordeerRegel).toHaveBeenCalledWith("w", "r4", 3, ""));
  });

  it("afwijzen kan zonder reden; met een opvolger heet de knop Vervangen", async () => {
    const keten = { regels: [{ id: "r4", naam: "deze" }, { id: "r5", naam: "andere" }] } as unknown as RegelKeten;
    render(h(Beoordeling, { stand: stand(), regel: regel(), keten }));
    fireEvent.click(screen.getByText("Afwijzen…"));
    expect(screen.getByLabelText("Waarom wijs je de regel af? (optioneel)")).toBeTruthy();
    fireEvent.click(screen.getByText("Afwijzen"));
    await waitFor(() => expect(api.wijsRegelAf).toHaveBeenCalledWith("w", "r4", 3, "", ""));
  });

  it("een afgewezen regel vervangen vraagt een opvolger, geen reden", async () => {
    const keten = { regels: [{ id: "r4", naam: "deze" }, { id: "r5", naam: "andere" }] } as unknown as RegelKeten;
    render(h(Beoordeling, { stand: stand(), regel: regel({ status: "afgewezen" }), keten }));
    expect(screen.getByLabelText("Vervangt een andere regel deze afgewezen regel? Zeg waarom (optioneel).")).toBeTruthy();
    const knop = screen.getByText("Afwijzen") as HTMLButtonElement;
    expect(knop.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Vervangen door"), { target: { value: "r5" } });
    fireEvent.click(screen.getByText("Vervangen"));
    await waitFor(() => expect(api.wijsRegelAf).toHaveBeenCalledWith("w", "r4", 3, "", "r5"));
  });
});
