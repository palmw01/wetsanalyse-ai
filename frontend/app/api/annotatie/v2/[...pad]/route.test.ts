import { afterEach, describe, expect, it, vi } from "vitest";

// De wachttijd: de hele kennisgraaf krijgt 90 s, de rest de standaard van `proxy()` (30 s).
const verzoeken: { pad: string; init?: { method?: string; timeoutMs?: number } }[] = [];

vi.mock("@/app/api/_lib/session", () => ({ sessionUserId: async () => "u1", geenSessie: () => new Response(null, { status: 401 }) }));
vi.mock("@/app/api/_lib/proxy", () => ({
  proxy: async (pad: string, init?: { method?: string; timeoutMs?: number }) => {
    verzoeken.push({ pad, init });
    return Response.json({});
  },
}));

const { GET } = await import("./route");
const params = (...pad: string[]) => ({ params: Promise.resolve({ pad }) });

afterEach(() => { verzoeken.length = 0; });

describe("/api/annotatie/v2/[...pad] – wachttijd", () => {
  it("de hele kennisgraaf krijgt 90 s", async () => {
    await GET(new Request("http://x/api/annotatie/v2/graaf"), params("graaf"));
    expect(verzoeken[0].pad).toBe("/v1/annotatie/graaf");
    expect(verzoeken[0].init?.timeoutMs).toBe(90_000);
  });

  it("een keuze van regelingen ook, met de query ongewijzigd", async () => {
    await GET(new Request("http://x/api/annotatie/v2/graaf?bwb_id=BWBR0004770"), params("graaf"));
    expect(verzoeken[0].pad).toBe("/v1/annotatie/graaf?bwb_id=BWBR0004770");
    expect(verzoeken[0].init?.timeoutMs).toBe(90_000);
  });

  it.each([["samenhang"], ["weergave"], ["knoop"]])("%s houdt de standaard", async (route) => {
    await GET(new Request(`http://x/api/annotatie/v2/${route}`), params(route));
    expect(verzoeken[0].init?.timeoutMs).toBeUndefined();
  });
});
