import { afterEach, describe, expect, it, vi } from "vitest";

import { volgRun, type AgentHandlers } from "./api";

// Karakterisering van de SSE-dispatch: elk eventtype gaat naar precies één handler, met de waarden die de
// parser ervan maakt. Bedoeld als vangnet bij het opsplitsen van `verwerkSseStroom` in losse stappen.

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function stroom(tekst: string) {
  return new Response(new ReadableStream<Uint8Array>({
    start(c) {
      c.enqueue(new TextEncoder().encode(tekst));
      c.close();
    },
  }), { status: 200, headers: { "Content-Type": "text/event-stream" } });
}
const frame = (e: unknown) => `data: ${JSON.stringify(e)}\r\n\r\n`;

/** Handlers die elke aanroep vastleggen als [naam, ...argumenten]. */
function opnemer(zonder: string[] = []) {
  const log: unknown[][] = [];
  const handlers = new Proxy({} as AgentHandlers, {
    get: (_, naam: string) => (zonder.includes(naam) ? undefined : (...args: unknown[]) => { log.push([naam, ...args]); }),
    has: (_, naam: string) => !zonder.includes(naam),
  });
  return { log, handlers };
}

const ALLE = [
  { type: "gat", weggevallen: 3, seq: 1 },
  { type: "gat" },
  { type: "status", message: "Zoeken" },
  { type: "status" },
  { type: "reason", content: "denk" },
  { type: "token", content: "tekst" },
  { type: "token" },
  { type: "sources" },
  { type: "sources", sources: [] },
  { type: "sources", sources: "kapot" },
  { type: "grounding" },
  { type: "doel" },
  { type: "doel", doel: { kapot: true } },
  { type: "element" },
  { type: "element", element: 1 },
  { type: "run" },
  { type: "run", run: 1 },
  { type: "kandidaten" },
  { type: "kandidaten", kandidaten: 1 },
  { type: "overzicht" },
  { type: "overzicht", overzicht: 1 },
  { type: "lijst" },
  { type: "lijst", lijst: 1 },
  { type: "antwoord" },
  { type: "vraagkaart" },
  { type: "hergebruik" },
  { type: "hergebruik", hergebruik: 1 },
  { type: "meting" },
  { type: "meting", contextopbouw: 1 },
  { type: "opgeslagen", run_id: "r1", annotatie_doel: { kind: "x" } },
  { type: "opgeslagen" },
  { type: "waarschuwing", message: "let op" },
  { type: "waarschuwing" },
  { type: "bron_uit", bronnen: [{ naam: "a", label: "A", reden: "uit" }, { naam: "b" }] },
  { type: "bron_uit", bronnen: "geen lijst" },
  { type: "bronstand", bronnen: [{ naam: "a", reden: "aan" }, { reden: "x" }] },
  { type: "regie", stap: 1 },
  { type: "regie_taak", fase: "eind" },
  { type: "regie_taak" },
  { type: "onbekend" },
  { type: 7 },
  { type: "constructor" },
  { type: "toString" },
  { geen: "type", seq: 9 },
];

describe("verwerkSseStroom – dispatch per eventtype", () => {
  it("elk eventtype gaat naar zijn eigen handler", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    vi.stubGlobal("fetch", vi.fn(async () => stroom(ALLE.map(frame).join("") + frame({ type: "done", uitkomst: "gestopt" }))));
    const { log, handlers } = opnemer(["onReeksEvent"]);
    await volgRun("r", handlers);
    expect(log).toMatchSnapshot();
    expect(warn.mock.calls).toMatchSnapshot();
  });

  it("reeks-events met een reeks-handler gaan daarheen, ook een done met onderdeel", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => stroom([
      { type: "reeks", a: 1 }, { type: "onderdeel" }, { type: "token", content: "x", onderdeel: "u" },
      { type: "token", content: "y", onderdeel: "" }, { type: "done", onderdeel: "u" }, { type: "done" },
    ].map(frame).join(""))));
    const { log, handlers } = opnemer();
    await volgRun("r", handlers);
    expect(log).toMatchSnapshot();
  });

  it("een error-event gooit een agentfout, na het levensteken", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => stroom(frame({ type: "error" }))));
    const { log, handlers } = opnemer();
    await expect(volgRun("r", handlers)).rejects.toEqual({ status: 502, detail: "Agent mislukt.", agentFout: true });
    expect(log).toEqual([["onLeeft"]]);
  });

  it("een done zonder geldige uitkomst is klaar", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => stroom(frame({ type: "done", uitkomst: "raar" }) + frame({ type: "token", content: "na" }))));
    const { log, handlers } = opnemer();
    await volgRun("r", handlers);
    expect(log).toEqual([["onLeeft"], ["onDone", "klaar"]]);
  });

  it("een stroom zonder done is een weggevallen verbinding", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => stroom(frame({ type: "token", content: "a" }))));
    const { handlers } = opnemer();
    await expect(volgRun("r", handlers)).rejects.toEqual({ status: 0, detail: "De verbinding viel weg." });
  });
});
