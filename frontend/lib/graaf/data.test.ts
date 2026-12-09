import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { haalKennisgraaf, KENNISGRAAF_TRAAG, vergeetKennisgraaf } from "./data";

const knoop = (id: string) => ({ id, soort: "bron", label: id });
const wettekst = (versie: string) => ({ schema_versie: 1, versie, regelingen: [], knopen: [knoop("urn:bwb:A")], relaties: [] });
const annotaties = (versie: string, id = "element:e1") => ({ schema_versie: 1, versie, knopen: [knoop(id)], relaties: [] });

/** Een nep-BFF: per deel wat de api nu zou geven, en een logboek van wat er gevraagd werd. */
function bff(stand: { versie: string; element?: string; status?: number }) {
  const gevraagd: string[] = [];
  const signalen: (AbortSignal | undefined)[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const deel = new URL(url, "http://x").searchParams.get("deel") ?? "";
    gevraagd.push(deel);
    signalen.push(init?.signal ?? undefined);
    if (stand.status) return new Response(JSON.stringify({ detail: "De API antwoordde niet binnen 90 seconden." }), { status: stand.status });
    const body = deel === "wettekst" ? wettekst(stand.versie) : annotaties(stand.versie, stand.element);
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  }));
  return { gevraagd, signalen };
}

describe("de hele kennisgraaf in twee delen", () => {
  beforeEach(() => vergeetKennisgraaf());
  afterEach(() => vi.unstubAllGlobals());

  it("haalt de wettekst één keer per versie en daarna alleen de annotaties", async () => {
    const stand = { versie: "v1", element: "element:e1" };
    const { gevraagd } = bff(stand);
    const eerste = await haalKennisgraaf();
    expect(gevraagd.sort()).toEqual(["annotaties", "wettekst"]);
    expect(eerste.knopen.map((k) => k.id)).toEqual(["urn:bwb:A", "element:e1"]);

    gevraagd.length = 0;
    stand.element = "element:e2";
    const tweede = await haalKennisgraaf();
    expect(gevraagd).toEqual(["annotaties"]);
    expect(tweede.knopen.map((k) => k.id)).toEqual(["urn:bwb:A", "element:e2"]);
  });

  it("haalt de wettekst opnieuw als de annotaties bij een nieuwere versie horen (een import)", async () => {
    const stand = { versie: "v1" };
    const { gevraagd } = bff(stand);
    await haalKennisgraaf();
    gevraagd.length = 0;
    stand.versie = "v2";
    const na = await haalKennisgraaf();
    expect(gevraagd).toEqual(["annotaties", "wettekst"]);
    expect(na.versie).toBe("v2");
  });

  it("zegt bij een time-out wat er aan de hand is, niet wat de api deed", async () => {
    bff({ versie: "v1", status: 504 });
    await expect(haalKennisgraaf()).rejects.toThrow(KENNISGRAAF_TRAAG);
  });

  it("geeft het signaal door, zodat sluiten het ophalen afbreekt", async () => {
    const { signalen } = bff({ versie: "v1" });
    const afbreker = new AbortController();
    await haalKennisgraaf([], afbreker.signal);
    expect(signalen.every((s) => s === afbreker.signal)).toBe(true);
  });

  it("bewaart een keuze van regelingen apart van de hele graaf", async () => {
    const { gevraagd } = bff({ versie: "v1" });
    await haalKennisgraaf();
    gevraagd.length = 0;
    await haalKennisgraaf(["BWBR0004770"]);
    expect(gevraagd.sort()).toEqual(["annotaties", "wettekst"]);
  });
});
