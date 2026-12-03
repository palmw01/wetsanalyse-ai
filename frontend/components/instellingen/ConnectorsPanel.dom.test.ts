// @vitest-environment happy-dom
//
// Aanpassingen › Connectors (ADR-013): één lijst voor iedereen. Een analist ziet de stand; een beheerder met 2FA zet een
// connector aan of uit; zonder 2FA wijst de tab naar Beveiliging. Het tweede niveau toont wat een bron dekt, welke
// agents haar gebruiken en de audit.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Onderdeel } from "@/lib/catalogus";
import type { Connector } from "@/lib/types";

const nav = vi.hoisted(() => ({ params: new URLSearchParams() }));
vi.mock("next/navigation", () => ({ useSearchParams: () => nav.params }));
// Net als de echte `useSession`: hetzelfde object zolang de sessie niet verandert.
const sessie = vi.hoisted(() => ({ data: { user: { role: "analist" } } }));
vi.mock("next-auth/react", () => ({ useSession: () => ({ data: sessie.data }) }));
const venster = vi.hoisted(() => ({ kiesInstellingenTab: vi.fn(), zetLijstStand: vi.fn() }));
vi.mock("@/lib/instellingenVenster", async (orig) => ({ ...(await orig<typeof import("@/lib/instellingenVenster")>()), ...venster }));
const api = vi.hoisted(() => ({
  haalCatalogus: vi.fn(),
  haalOnderdeel: vi.fn(),
  getAccount: vi.fn(),
  listConnectors: vi.fn(),
  haalConnectors: vi.fn(),
  zetConnector: vi.fn(),
  connectorAudit: vi.fn(),
}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { ConnectorsPanel } from "./ConnectorsPanel";

const onderdeel = (id: string, over: Partial<Onderdeel> = {}): Onderdeel => ({
  id, soort: id.split("/")[0], label: id.split("/")[1], doel: "", model: "geen", herkomst: { bron: "repo", licentie: "repo", letterlijk: false },
  bestand: [], versie: "1", ingang: [], context: "", tools: [], uitvoer: "", twijfel: "", tests: [], hangt_af_van: [], straat: null,
  bewerkbaar: [], laag: null, stappen: [], concept: "agent", deel_van: null, aan: true, ...over,
} as unknown as Onderdeel);
const catalogus = {
  soorten: [],
  onderdelen: [
    onderdeel("connector/kamerstukken", { label: "Kamerstukken", doel: "Parlementaire stukken" }),
    onderdeel("connector/rechtspraak", { label: "Rechtspraak", doel: "Uitspraken", aan: false }),
    onderdeel("agentprofiel/antwoord", { label: "Antwoordagent", hangt_af_van: ["connector/kamerstukken"] }),
  ],
};
const connector = (naam: string, over: Partial<Connector> = {}): Connector => ({
  naam, label: naam, brontype: "kamerstuk", beschrijving: "", aan: false, door: "", bijgewerkt: "", ...over,
});

beforeEach(() => {
  for (const f of [...Object.values(api), ...Object.values(venster)]) f.mockReset();
  nav.params = new URLSearchParams();
  sessie.data = { user: { role: "analist" } };
  api.haalCatalogus.mockResolvedValue(catalogus);
  api.haalConnectors.mockResolvedValue({ aan: ["kamerstukken"] });
  api.getAccount.mockResolvedValue({ tfa_nodig: false });
  api.connectorAudit.mockResolvedValue([]);
});
afterEach(() => cleanup());

const rij = (naam: string) => within(document.querySelector(`[data-connector="${naam}"]`) as HTMLElement);

describe("als analist", () => {
  it("ziet de stand per bron uit de catalogus, zonder knop", async () => {
    render(h(ConnectorsPanel));
    await waitFor(() => expect(rij("kamerstukken").getByText("Aan")).toBeTruthy());
    expect(rij("kamerstukken").getByText("Parlementaire stukken")).toBeTruthy();
    expect(rij("rechtspraak").getByText("Uit")).toBeTruthy();
    expect(rij("rechtspraak").getByText("hier niet aangeboden")).toBeTruthy();
    expect(screen.queryByText("Aanzetten")).toBeNull();
  });

  it("een storing in de stand en de catalogus zegt het", async () => {
    api.haalConnectors.mockRejectedValue({ status: 503, detail: "api weg" });
    api.haalCatalogus.mockRejectedValue({ status: 503, detail: "agent weg" });
    render(h(ConnectorsPanel));
    expect(await screen.findByText("api weg")).toBeTruthy();
  });
});

describe("als beheerder", () => {
  beforeEach(() => {
    sessie.data = { user: { role: "beheerder" } };
    api.listConnectors.mockResolvedValue([
      connector("kamerstukken", { label: "Kamerstukken", aan: true, door: "wpalm", bijgewerkt: "2026-11-30T10:00:00Z" }),
      connector("nieuw", { label: "Nieuwe bron", beschrijving: "Nog niet in de catalogus" }),
    ]);
  });

  it("zet een connector aan of uit; ook een die de catalogus niet kent", async () => {
    api.zetConnector.mockImplementation(async (naam: string, aan: boolean) => connector(naam, { label: "Nieuwe bron", aan }));
    render(h(ConnectorsPanel));
    await waitFor(() => expect(rij("kamerstukken").getByText(/Aangezet door wpalm, /)).toBeTruthy());
    expect(rij("kamerstukken").getByText("kamerstuk")).toBeTruthy();
    fireEvent.click(rij("nieuw").getByText("Aanzetten"));
    await waitFor(() => expect(rij("nieuw").getByText("Uitzetten")).toBeTruthy());
    expect(api.zetConnector).toHaveBeenCalledWith("nieuw", true);
  });

  it("een mislukte wissel zegt het", async () => {
    api.zetConnector.mockRejectedValue({ status: 403, detail: "2FA nodig" });
    render(h(ConnectorsPanel));
    await waitFor(() => expect(rij("kamerstukken").getByText("Uitzetten")).toBeTruthy());
    fireEvent.click(rij("kamerstukken").getByText("Uitzetten"));
    expect(await screen.findByText("2FA nodig")).toBeTruthy();
  });

  it("zonder 2FA geen knoppen, wel de weg naar Beveiliging", async () => {
    api.getAccount.mockResolvedValue({ tfa_nodig: true });
    render(h(ConnectorsPanel));
    fireEvent.click(await screen.findByText("Naar Beveiliging"));
    expect(venster.kiesInstellingenTab).toHaveBeenCalledWith("beveiliging");
    expect(screen.queryByText("Uitzetten")).toBeNull();
  });

  it("een rij openen zet het onderdeel in de URL", async () => {
    render(h(ConnectorsPanel));
    fireEvent.click(await screen.findByLabelText("Open Kamerstukken"));
    expect(venster.zetLijstStand).toHaveBeenCalledWith({ onderdeel: "connector/kamerstukken" });
  });

  it("het tweede niveau: wat de bron dekt, wie haar gebruikt, de audit, en aan/uit", async () => {
    nav.params = new URLSearchParams({ onderdeel: "connector/kamerstukken" });
    api.haalOnderdeel.mockResolvedValue({
      ...onderdeel("connector/kamerstukken", { label: "Kamerstukken", doel: "Parlementaire stukken" }),
      inhoud: { dekt: "Memories van toelichting", levert: ["tekst", "metadata"] }, gebruikt_door: [],
    });
    api.connectorAudit.mockResolvedValue([
      { actie: "aan", door: "wpalm", details: {}, tijdstip: "2026-11-30T10:00:00Z" },
      { actie: "uit", door: "ada", details: {}, tijdstip: "2026-11-29T10:00:00Z" },
    ]);
    api.zetConnector.mockResolvedValue(connector("kamerstukken", { label: "Kamerstukken", aan: false }));
    render(h(ConnectorsPanel));
    expect(await screen.findByText("Memories van toelichting")).toBeTruthy();
    expect(screen.getByText("tekst, metadata")).toBeTruthy();
    expect(api.haalOnderdeel).toHaveBeenCalledWith("connector", "kamerstukken");
    expect(await screen.findByText(/aangezet door wpalm/)).toBeTruthy();
    expect(screen.getByText(/uitgezet door ada/)).toBeTruthy();
    expect(screen.getByText("eigen werk, de licentie van deze repo")).toBeTruthy();
    fireEvent.click(screen.getByText("Antwoordagent"));
    expect(venster.kiesInstellingenTab).toHaveBeenCalledWith("agents", { onderdeel: "agentprofiel/antwoord" });
    fireEvent.click(screen.getByText("Uitzetten"));
    await waitFor(() => expect(api.zetConnector).toHaveBeenCalledWith("kamerstukken", false));
  });

  it("het tweede niveau zonder agents en zonder audit", async () => {
    nav.params = new URLSearchParams({ onderdeel: "connector/nieuw" });
    api.haalOnderdeel.mockRejectedValue({ status: 404, detail: "onbekend" });
    render(h(ConnectorsPanel));
    expect(await screen.findByText("Geen agent gebruikt deze bron.")).toBeTruthy();
    expect(await screen.findByText("Nog geen wijzigingen.")).toBeTruthy();
  });
});
