/** Browserregressie voor de werkgebiedtoets (G5, plan methode-gaten fase 3 §5): de tab *Toets* van het analysedossier,
 * op de echte Next-UI met een gemockte BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-toets.mjs`. Met `TOETS_SCREENSHOT=<map>` maakt hij beelden.
 *
 * De mock gedraagt zich als de api (`api/app/werkgebied_toets.py`): de samenvatting en per aspect van de rubriek een
 * oordeel met de items.
 *
 * Bewaakt:
 *  - de toets laadt pas op zijn tab, met een eigen URL;
 *  - de samenvatting staat bovenaan, en elk aspect heeft een label met zijn oordeel;
 *  - een aspect met een tekort staat open, met een link naar het object; de rest is dicht (axe);
 *  - de tab start Lex niet;
 *  - een klik op een item opent het object;
 *  - op 390 px schuift de pagina niet zijwaarts.
 */
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { sessieCookies } from "./sessie.mjs";
import { SCHIL, controleerOnbekend, onbekend } from "./nepApi.mjs";
import { toetsToegankelijkheid } from "./axe.mjs";

const NIET_NAGEBOOTST = [
  /^GET \/api\/werkgebieden\/wg1\/kandidaten$/,
  /^GET \/api\/werkgebieden\/wg1\/bronselectie$/,
  /^GET \/api\/werkgebieden\/wg1\/thema-voorstel$/,
  /^GET \/api\/werkgebieden\/wg1\/werkvoorraad$/,
  // De begrippagina laadt haar eigen gegevens; dit script toetst alleen dat de link erheen gaat.
  /^GET \/api\/werkgebieden\/wg1\/begrippen(\/b1(\/voorstellen)?)?$/, /^GET \/api\/werkgebieden\/wg1\/herbeoordelingen$/,
  /^GET \/api\/begrippen$/,
];

const base = process.env.TEST_URL || "http://localhost:3109";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
const page = await (await browser.newContext({ viewport: { width: 1440, height: 1000 } })).newPage();
const errors = [];
let toetsen = 0;
page.on("pageerror", (e) => errors.push(e.message));
await page.context().addCookies(await sessieCookies(base));
await page.addInitScript(() => localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true })));

const nu = "2026-12-08T10:00:00Z";
const wg = {
  id: "wg1", naam: "Uitstel", status: "in_voorbereiding", revisie: 3, peildatum: null, aangemaakt_door: "t", aangemaakt: nu,
  gewijzigd: nu, analysevraag: "Wanneer krijgt iemand uitstel van betaling?", afbakening: "", aanleiding: "", context: "", doel: "",
  gebeurtenis: "uitstel", praktijkvoorbeeld: "", praktijkvoorbeelden: [], bronnen: [], deelvragen: [],
};
const aspect = (sleutel, naam, oordeel, extra = {}) => ({
  sleutel, aspect: naam, toetst: `Wat ${naam.toLowerCase()} toetst.`, oordeel, zin: "In orde.",
  door_jurist: oordeel === "niet_beoordeelbaar", items: [], informatie: [], ...extra,
});
const toets = {
  schema: "toets-v1", werkgebied_id: "wg1", werkgebied: "Uitstel", revisie: 3, op: nu, zonder_bron: 0,
  samenvatting: { voldoende: 6, tekort: 2, niet_beoordeelbaar: 2, niet_van_toepassing: 0,
    tekst: "6 voldoende, 2 tekort, 2 door de jurist",
    toelichting: "De toets telt alleen wat de code kan zien. Een voldoende zegt niet dat het dossier goed is: Grammatica en Interpretatie beoordeelt de jurist." },
  aspecten: [
    aspect("bronintegriteit", "Bronintegriteit", "voldoende"),
    aspect("grammatica", "Grammatica", "niet_beoordeelbaar", { zin: "Beoordeelt de jurist." }),
    aspect("jas", "JAS", "voldoende"),
    aspect("samenhang", "Samenhang", "voldoende"),
    aspect("interpretatie", "Interpretatie", "niet_beoordeelbaar", { zin: "Beoordeelt de jurist. De code ziet 1 punt.",
      items: [{ label: "Welke termijn geldt?", punten: ["Nog open."], object: { soort: "open_punt", id: "o1" } }] }),
    aspect("dekking", "Dekking", "voldoende"),
    aspect("begrippen", "Begrippen", "tekort", { zin: "1 item vraagt aandacht.",
      items: [{ label: "uitstel van betaling", punten: ["Nog geen voorbeeld."], object: { soort: "begrip", id: "b1" } }],
      informatie: ["0 van 1 geaccordeerd, waarvan 0 gevalideerd."] }),
    aspect("afleidingsregels", "Afleidingsregels", "voldoende"),
    aspect("praktijkvoorbeelden", "Praktijkvoorbeelden", "tekort", { zin: "1 item vraagt aandacht.",
      items: [{ label: "S01 Uitstel aangevraagd", punten: ["Nog niet nagespeeld."], object: { soort: "scenario", id: "s1" } }] }),
    aspect("reviewbaarheid", "Reviewbaarheid", "voldoende"),
  ],
};

await page.route("**/api/**", async (route) => {
  const req = route.request(), url = new URL(req.url()), p = url.pathname, m = req.method();
  if (p.startsWith("/api/auth/")) return route.continue();
  if (p === "/api/werkgebieden" && m === "GET") return route.fulfill({ json: { werkgebieden: [wg] } });
  if (p === "/api/werkgebieden/wg1" && m === "GET") return route.fulfill({ json: wg });
  if (p === "/api/werkgebieden/wg1/toets" && m === "GET") { toetsen++; return route.fulfill({ json: toets }); }
  if (p === "/api/gesprekken") return route.fulfill({ json: [] });
  if (p.includes("/verbruik")) return route.fulfill({ json: { actief: false, geblokkeerd: false } });
  return onbekend(route, { stil: [...SCHIL, ...NIET_NAGEBOOTST], leeg: {}, stilStatus: 404 });
});

try {
  await page.goto(`${base}/werkgebieden/wg1/artefacten/dossier`);
  const tabs = page.getByRole("navigation", { name: "Analysedossier" });
  await tabs.getByRole("link", { name: "Toets" }).waitFor();
  assert.equal(toetsen, 0, "de toets laadt pas op zijn tab");

  await tabs.getByRole("link", { name: "Toets" }).click();
  await page.waitForURL(/\/artefacten\/dossier\?deel=toets$/);
  const kaart = page.locator("[data-toets]");
  await kaart.locator("[data-toets-samenvatting]").getByText("6 voldoende, 2 tekort, 2 door de jurist.").waitFor();
  const aspecten = kaart.locator("[data-toets-aspect]");
  assert.equal(await aspecten.count(), 10, "tien aspecten, zoals de rubriek");
  assert.deepEqual(await aspecten.evaluateAll((a) => a.map((e) => e.getAttribute("data-oordeel"))),
    toets.aspecten.map((a) => a.oordeel));
  await kaart.locator('[data-toets-aspect="grammatica"]').getByText("door de jurist", { exact: true }).waitFor();

  // Een tekort staat open met een link; een aspect van de jurist is dicht.
  const begrippen = kaart.locator('[data-toets-aspect="begrippen"]');
  assert.equal(await begrippen.locator("details").getAttribute("open"), "", "een tekort staat open");
  assert.equal(await kaart.locator('[data-toets-aspect="interpretatie"] details').getAttribute("open"), null);
  await begrippen.getByText("0 van 1 geaccordeerd, waarvan 0 gevalideerd.").waitFor();
  const link = begrippen.getByRole("link", { name: "uitstel van betaling" });
  assert.equal(await link.getAttribute("href"), "/werkgebieden/wg1/begrippen/b1");
  assert.equal(await kaart.getByText(/Vraag Lex|Bespreek met Lex/).count(), 0, "de tab start Lex niet");
  await toetsToegankelijkheid(page, "analysedossier – toets", { binnen: "[data-toets]" });
  if (process.env.TOETS_SCREENSHOT) await page.screenshot({ path: `${process.env.TOETS_SCREENSHOT}/toets.png`, fullPage: true });

  // Een item opent het object.
  await link.click();
  await page.waitForURL((u) => u.pathname === "/werkgebieden/wg1/begrippen/b1");

  // Smal scherm.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${base}/werkgebieden/wg1/artefacten/dossier?deel=toets`);
  await page.locator("[data-toets-aspect]").first().waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true, "geen zijwaartse scroll");
  if (process.env.TOETS_SCREENSHOT) await page.screenshot({ path: `${process.env.TOETS_SCREENSHOT}/toets-390.png`, fullPage: true });

  assert.deepEqual(errors, []);
  controleerOnbekend();
  console.log("Browser OK: de toets laadt op zijn tab; samenvatting, tien aspecten met hun oordeel, een tekort open met een link naar het object (axe); geen Lex; het item opent het object; smal scherm.");
} finally {
  await browser.close();
}
