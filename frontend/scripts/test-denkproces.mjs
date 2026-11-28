/** Browserregressie: het denkproces van een beurt zoals Claude het toont (besluit gebruiker 28 nov 2026), op de echte
 * Next-UI met een gemockte BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-denkproces.mjs`.
 *
 * Bewaakt:
 *  - tijdens de beurt is het denkproces ingeklapt en toont de kop één regel: de drie puntjes van Lex en de laatste stap;
 *  - na afloop staat er "Denkproces · N stappen", nog steeds ingeklapt, en het antwoord verschuift niet door het einde
 *    van de beurt (geen sprong in de lay-out);
 *  - Enter en Spatie op de kop klappen de tijdlijn open en dicht; de stapregels staan er letterlijk, met "·";
 *  - na herladen: ingeklapt met dezelfde telling.
 */
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { createServer } from "node:http";
import { chromium } from "playwright";
import { sessieCookies } from "./sessie.mjs";
import { SCHIL, controleerOnbekend, onbekend, sse } from "./nepApi.mjs";

const base = process.env.TEST_URL || "http://localhost:3109";
const shots = process.env.MOCK_SCREENSHOTS || "/tmp/wetsanalyse-denkproces";
mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
const page = await context.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
await context.addCookies(await sessieCookies(base));
await context.addInitScript(() => localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true })));

const STAP1 = "Lex · leest artikel 9 (Invorderingswet 1990)";
const STAP2 = "Wetgeving · artikel 9 (Invorderingswet 1990) gelezen";
const STAP3 = "Lex · controleert het antwoord";
const DENK = `· ${STAP1}\n· ${STAP2}\n· ${STAP3}`;
const TEKST = "Artikel 9 regelt wanneer een aanslag invorderbaar is.";
// De stroom loopt echt: een eigen servertje stuurt de eerste drie events (twee stappen en het begin van het antwoord) en
// houdt de verbinding open tot de test de lopende stand heeft bekeken. Een afgebroken nep-stroom kan dat niet: de
// werkplek speelt hem bij het heraanhaken opnieuw af en toont tussendoor niets.
const EVENTS = [{ type: "status", message: STAP1 }, { type: "status", message: STAP2 }, { type: "token", content: TEKST },
  { type: "status", message: STAP3 }, { type: "opgeslagen", run_id: "r1" }, { type: "done" }];
const BREEK = 3;
let laatLos;
const vastgehouden = new Promise((r) => { laatLos = r; });
let bewaard = [];
const server = createServer(async (req, res) => {
  const vanaf = Number(new URL(req.url, "http://x").searchParams.get("vanaf") ?? "0");
  res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-store", "access-control-allow-origin": "*" });
  res.write(sse(EVENTS.slice(0, BREEK), { vanaf }));
  await vastgehouden;
  bewaard = [{ id: 1, rol: "user", tekst: "Wat regelt artikel 9?" },
    { id: 2, rol: "assistant", tekst: TEKST, denk: DENK, bronnen: [], run_id: "r1" }];
  res.end(sse(EVENTS, { vanaf: Math.max(vanaf, BREEK) }));
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const stroomServer = `http://127.0.0.1:${server.address().port}/events`;

await context.route("**/api/**", async (route) => {
  const req = route.request(), url = new URL(req.url()), p = url.pathname, m = req.method();
  if (p.startsWith("/api/auth/")) return route.continue();
  const body = m === "GET" ? null : req.postDataJSON?.() ?? null;
  if (p === "/api/gesprekken" && m === "POST") return route.fulfill({ status: 201, json: { id: "g9", titel: body?.titel ?? "", berichten: [] } });
  if (p === "/api/gesprekken") return route.fulfill({ json: [] });
  if (/^\/api\/gesprekken\/g\d$/.test(p)) return route.fulfill({ json: { id: "g9", titel: "Test", berichten: bewaard } });
  if (p.endsWith("/berichten") && m === "POST") return route.fulfill({ status: 201, json: { id: 1 } });
  if (p === "/api/annotatie/run" && m === "POST") return route.fulfill({ status: 201, json: { run_id: "r1", conversation_id: body.conversation_id, status: "loopt" } });
  if (p === "/api/annotatie/run") return route.fulfill({ json: null });
  if (/\/run\/[^/]+\/events$/.test(p)) return route.continue({ url: `${stroomServer}${url.search}` });
  if (p.endsWith("/capabilities")) return route.fulfill({ json: { samenhang: false } });
  return onbekend(route, { stil: SCHIL });
});

const blok = page.locator("[data-tour=denkproces]").last();
const kop = blok.locator("button[aria-expanded]");

try {
  await page.goto(`${base}/workbench`);
  const vraag = page.getByPlaceholder("Vraag of opdracht voor Lex…");
  await vraag.fill("Wat regelt artikel 9?");
  await vraag.press("Enter");

  // --- Lopend: ingeklapt, de kop is de laatste stap ---
  await page.getByText(TEKST).waitFor();
  await blok.locator("[data-denkproces=lopend]").waitFor();
  assert.equal(await kop.getAttribute("aria-expanded"), "false", "tijdens de beurt ingeklapt");
  assert.equal((await kop.innerText()).trim(), STAP2);
  assert.equal(await page.getByText(STAP1, { exact: false }).count(), 0, "geen stapregels zolang het dicht is");
  // De drie puntjes van Lex blijven staan zolang de beurt loopt, ook na de eerste stap (besluit gebruiker 29 nov 2026).
  assert.equal(await blok.locator("[data-denkt]").count(), 1, "de puntjes staan vóór de lopende stap");
  assert.equal(await blok.locator("[data-denkt] > span").count(), 3);
  await page.screenshot({ path: `${shots}/lopend.png` });
  const yVoor = await page.getByText(TEKST).evaluate((el) => el.getBoundingClientRect().top);

  // --- Klaar: "Denkproces · 3 stappen", nog dicht, het antwoord staat op dezelfde plek ---
  laatLos();
  await blok.locator("[data-denkproces=klaar]").waitFor();
  assert.equal((await kop.innerText()).trim(), "Denkproces · 3 stappen");
  assert.equal(await kop.getAttribute("aria-expanded"), "false", "na afloop ingeklapt");
  assert.equal(await page.locator("[data-denkt]").count(), 0, "na afloop zijn de puntjes weg");
  const yNa = await page.getByText(TEKST).first().evaluate((el) => el.getBoundingClientRect().top);
  assert.ok(Math.abs(yNa - yVoor) < 2, `het antwoord sprong ${yNa - yVoor}px bij het einde van de beurt`);
  await page.screenshot({ path: `${shots}/klaar.png` });

  // --- Toetsenbord: Enter opent, Spatie sluit; de stapregels staan er letterlijk ---
  await kop.focus();
  await page.keyboard.press("Enter");
  assert.equal(await kop.getAttribute("aria-expanded"), "true");
  const tijdlijn = page.locator(`[id="${await kop.getAttribute("aria-controls")}"]`);
  assert.equal(await tijdlijn.innerText(), DENK);
  await page.screenshot({ path: `${shots}/open.png` });
  await page.keyboard.press("Space");
  assert.equal(await kop.getAttribute("aria-expanded"), "false");

  // --- Herladen: ingeklapt, dezelfde telling ---
  await page.waitForURL(/gesprek=g9/);
  await page.reload();
  await page.getByText(TEKST).waitFor();
  assert.equal((await kop.innerText()).trim(), "Denkproces · 3 stappen");
  assert.equal(await kop.getAttribute("aria-expanded"), "false");

  // --- Telefoon: de kop past, de pagina scrolt niet opzij ---
  await page.setViewportSize({ width: 375, height: 800 });
  assert.ok(!(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)), "past op een telefoon");
  await page.screenshot({ path: `${shots}/mobiel.png` });

  assert.deepEqual(errors, []);
  controleerOnbekend();
  console.log("denkproces: ok");
} finally {
  laatLos();
  await browser.close();
  server.close();
}

