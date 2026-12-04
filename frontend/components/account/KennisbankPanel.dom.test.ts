// @vitest-environment happy-dom
//
// De kennisbank voor iedereen (ADR-019 plan fase 5, 5f): de geldende stukken met versie en datum, om te lezen.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { EigenDocument } from "@/lib/documenten";

const api = vi.hoisted(() => ({ lijstKennisbank: vi.fn(), lijstMijnKennisvoorstellen: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { KENNISBANK_UITLEG, KennisbankPanel } from "./KennisbankPanel";

const stuk = (over: Partial<EigenDocument> = {}): EigenDocument => ({
  id: "k1", eigenaar: "@kennisbank", scope: "platform", werkgebied_id: null, titel: "Werkinstructie uitstel",
  bestandsnaam: "werkinstructie.pdf", grootte: 2048, paginas: 4, eenheid: "pagina", tokens_geschat: 900, status: "klaar",
  weigerreden: null, geupload_op: null, laatst_gebruikt_op: null, verloopt_op: null, verwijderd_op: null, verwijderd_door: null,
  beelden: null, gesprekken: [],
  kennisbank: { versie: "2026-1", datum: "2026-01-15", geldig_tot: null, soort: "beleid", vervangt: null, vervangen_door: null,
    geupload_door: "wpalm", ingetrokken_op: null, ingetrokken_door: null, intrekreden: null },
  ...over,
});

beforeEach(() => { api.lijstKennisbank.mockReset(); api.lijstMijnKennisvoorstellen.mockReset().mockResolvedValue([]); });
afterEach(() => cleanup());

describe("de kennisbank", () => {
  it("toont elk stuk met versie en datum, en het origineel", async () => {
    api.lijstKennisbank.mockResolvedValue([stuk(), stuk({ id: "k2", titel: "Oude regel", status: "verwerken",
      kennisbank: { ...stuk().kennisbank!, geldig_tot: "2020-01-01" } })]);
    render(h(KennisbankPanel));
    expect(screen.getByText(KENNISBANK_UITLEG)).toBeTruthy();
    const rij = await screen.findByText((_, el) => el?.getAttribute("data-kennisbank-rij") === "k1");
    expect(within(rij).getByText("Beleid · versie 2026-1 · 15 januari 2026 · 4 pagina's · 2 kB")).toBeTruthy();
    expect((within(rij).getByText("Origineel downloaden") as HTMLAnchorElement).getAttribute("href")).toBe("/api/documenten/k1/bestand");
    const oud = screen.getByText((_, el) => el?.getAttribute("data-kennisbank-rij") === "k2");
    expect(within(oud).getByText("Niet meer geldig")).toBeTruthy();
    expect(within(oud).queryByText("Origineel downloaden")).toBeNull();
  });

  it("leeg een regel; een laadfout met opnieuw proberen", async () => {
    api.lijstKennisbank.mockRejectedValueOnce({ status: 503, detail: "api weg" }).mockResolvedValue([]);
    render(h(KennisbankPanel));
    expect(await screen.findByText("api weg")).toBeTruthy();
    fireEvent.click(screen.getByText("Opnieuw proberen"));
    expect(await screen.findByText("De kennisbank is nog leeg.")).toBeTruthy();
  });
});
