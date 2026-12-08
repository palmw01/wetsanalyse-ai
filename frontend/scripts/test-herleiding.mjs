/** Browserregressie voor de herleiding (G4, plan methode-gaten fase 3 §4): de tabs van het analysedossier en de tab
 * *Herleiding*, op de echte Next-UI met een gemockte BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-herleiding.mjs`. Met `HERLEIDING_SCREENSHOT=<map>` maakt hij beelden.
 *
 * De mock gedraagt zich als de api (`api/app/werkgebied_herleiding.py`): per ingang de groepen, een rij zonder bron
 * bovenaan, de ketens tot de bronnode, en de csv met de ingang.
 *
 * Bewaakt:
 *  - het dossier heeft de tabs Overzicht en Herleiding (de toets nog niet), elk met een eigen URL;
 *  - per soort de rijen, *zonder bron* bovenaan, en uitgeklapt de keten met een link per schakel (axe);
 *  - per scenario de stappen onder hun scenario;
 *  - *Exporteren* › CSV vraagt de csv van de gekozen ingang;
 *  - een klik op de bronnode opent de bepaling, met het werkgebied in de URL;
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
  /^GET \/api\/werkgebieden\/wg1\/begrippen$/,
  /^GET \/api\/begrippen$/,
  // De bronpagina laadt haar eigen gegevens; dit script toetst alleen dat de link erheen gaat.
  /^GET \/api\/annotatie\/v2\/(weergave|knoop|bepaling)$/, /^GET \/api\/werkgebieden\/wg1\/toestanden$/,
];

const base = process.env.TEST_URL || "http://localhost:3109";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
// Een eigen context: axe opent voor zijn eindberekening een tweede pagina, en dat mag niet in die van `browser.newPage()`.
const page = await (await browser.newContext({ viewport: { width: 1440, height: 1000 } })).newPage();
const errors = [], herleidingen = [];
page.on("pageerror", (e) => errors.push(e.message));
await page.context().addCookies(await sessieCookies(base));
await page.addInitScript(() => localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true })));

const nu = "2026-12-08T10:00:00Z";
const BRON = "urn:bwb:BWBR0004770:artikel:9:lid:2";
const wg = {
  id: "wg1", naam: "Uitstel", status: "in_voorbereiding", revisie: 3, peildatum: null, aangemaakt_door: "t", aangemaakt: nu,
  gewijzigd: nu, analysevraag: "Wanneer krijgt iemand uitstel van betaling?", afbakening: "", aanleiding: "", context: "", doel: "",
  gebeurtenis: "uitstel", praktijkvoorbeeld: "", praktijkvoorbeelden: [], bronnen: [], deelvragen: [],
};
const bronnode = { soort: "bronnode", id: BRON, label: "Artikel 9, lid 2", jci: "jci1.3:c:BWBR0004770&artikel=9&lid=2",
  url: "", vindplaats: "Artikel 9, lid 2", artikel: "9", lid: "2", rol_bronselectie: "analyseren" };
const begrip = { soort: "begrip", id: "b1", label: "uitstel van betaling", stand: "geaccordeerd", zonder_bron: false,
  rust_op_contextbron: [], bronnen: [bronnode], ketens: [[
    { soort: "begrip", id: "b1", label: "uitstel van betaling", stand: "geaccordeerd" },
    { soort: "markering", id: "e1", label: "uitstel van betaling", rol: "duiding" }, bronnode]] };
const regel = { soort: "regel", id: "r1", label: "bepalen uitstel", stand: "concept", zonder_bron: true,
  rust_op_contextbron: [], bronnen: [], ketens: [] };
const stap = { soort: "stap", id: "st1", label: "S01.1 Uitstel gevraagd", stand: "concept", scenario_id: "s1", zonder_bron: false,
  rust_op_contextbron: [], bronnen: [bronnode], ketens: [[
    { soort: "stap", id: "st1", label: "S01.1 Uitstel gevraagd", scenario_id: "s1" },
    { soort: "markering", id: "e1", label: "uitstel van betaling", rol: "rechtsfeit" }, bronnode]] };

function herleiding(ingang) {
  const groepen = ingang === "scenario"
    ? [{ soort: "scenario", id: "s1", label: "S01 Uitstel aangevraagd", stand: "concept", rijen: [stap] }]
    : [{ soort: "regel", id: "regel", label: "Afleidingsregels", rijen: [regel] },
      { soort: "begrip", id: "begrip", label: "Begrippen", rijen: [begrip] },
      { soort: "open_punt", id: "open_punt", label: "Open punten", rijen: [] },
      { soort: "stap", id: "stap", label: "Scenariostappen", rijen: [stap] }];
  const rijen = groepen.flatMap((g) => g.rijen);
  return { schema: "herleiding-v1", werkgebied_id: "wg1", werkgebied: "Uitstel", ingang, op: nu,
    telling: { rijen: rijen.length, zonder_bron: rijen.filter((r) => r.zonder_bron).length, rust_op_contextbron: 0 }, groepen };
}

await page.route("**/api/**", async (route) => {
  const req = route.request(), url = new URL(req.url()), p = url.pathname, m = req.method();
  if (p.startsWith("/api/auth/")) return route.continue();
  if (p === "/api/werkgebieden" && m === "GET") return route.fulfill({ json: { werkgebieden: [wg] } });
  if (p === "/api/werkgebieden/wg1" && m === "GET") return route.fulfill({ json: wg });
  if (p === "/api/werkgebieden/wg1/herleiding" && m === "GET") {
    const ingang = url.searchParams.get("ingang") ?? "soort";
    const formaat = url.searchParams.get("formaat") ?? "json";
    herleidingen.push({ ingang, formaat });
    if (formaat === "csv") {
      return route.fulfill({ contentType: "text/csv; charset=utf-8", body: "﻿groep;resultaat_id\n",
        headers: { "Content-Disposition": `attachment; filename="herleiding-${ingang}-wg1.csv"` } });
    }
    return route.fulfill({ json: herleiding(ingang) });
  }
  if (p === "/api/gesprekken") return route.fulfill({ json: [] });
  if (p.includes("/verbruik")) return route.fulfill({ json: { actief: false, geblokkeerd: false } });
  return onbekend(route, { stil: [...SCHIL, ...NIET_NAGEBOOTST], leeg: {}, stilStatus: 404 });
});

try {
  // Het dossier heeft tabs; Overzicht is de standaard en heeft geen parameter.
  await page.goto(`${base}/werkgebieden/wg1/artefacten/dossier`);
  const tabs = page.getByRole("navigation", { name: "Analysedossier" });
  await tabs.getByRole("link", { name: "Herleiding" }).waitFor();
  assert.deepEqual(await tabs.getByRole("link").allInnerTexts(), ["Overzicht", "Herleiding"], "de toets komt pas met 3c");
  assert.equal(await tabs.getByRole("link", { name: "Overzicht" }).getAttribute("aria-current"), "page");
  assert.equal(herleidingen.length, 0, "de herleiding laadt pas op haar tab");

  // Per soort: zonder bron bovenaan, de keten met een link per schakel.
  await tabs.getByRole("link", { name: "Herleiding" }).click();
  await page.waitForURL(/\/artefacten\/dossier\?deel=herleiding$/);
  const kaart = page.locator("[data-herleiding=soort]");
  await kaart.locator("[data-herleiding-telling]").getByText("3 resultaten, waarvan 1 zonder bron.").waitFor();
  const rijen = kaart.locator("[data-herleiding-rij]");
  assert.equal(await rijen.first().getAttribute("data-herleiding-rij"), "r1", "zonder bron bovenaan");
  await rijen.first().locator("[data-label-zonder-bron]").waitFor();
  assert.equal(await kaart.locator('[data-herleiding-groep="open_punt"]').count(), 0, "een lege groep staat er niet");
  const rijB1 = kaart.locator('[data-herleiding-rij="b1"]');
  await rijB1.locator("[data-herleiding-ketens]").getByText("1 keten").click();
  const schakels = rijB1.locator("[data-schakel]");
  assert.deepEqual(await schakels.evaluateAll((s) => s.map((e) => e.getAttribute("data-schakel"))), ["begrip", "markering", "bronnode"]);
  assert.equal(await rijB1.locator('[data-schakel="markering"] a').getAttribute("href"), "/annotaties/element/e1?werkgebied=wg1");
  await rijB1.locator('[data-schakel="bronnode"]').getByText("(om te analyseren)").waitFor();
  await toetsToegankelijkheid(page, "analysedossier – herleiding", { binnen: "[data-herleiding]" });
  if (process.env.HERLEIDING_SCREENSHOT) await page.screenshot({ path: `${process.env.HERLEIDING_SCREENSHOT}/herleiding.png`, fullPage: true });

  // Per scenario, en de csv van die ingang.
  await kaart.locator('[data-herleiding-ingang="scenario"]').click();
  const perScenario = page.locator("[data-herleiding=scenario]");
  await perScenario.locator('[data-herleiding-groep="s1"]').getByText("S01 Uitstel aangevraagd").waitFor();
  await perScenario.locator('[data-herleiding-rij="st1"]').getByRole("link", { name: "S01.1 Uitstel gevraagd" }).waitFor();
  const download = page.waitForEvent("download");
  await perScenario.locator("[data-herleiding-csv]").getByRole("button", { name: /Exporteren/ }).click();
  await page.getByText("CSV", { exact: true }).click();
  assert.match((await download).suggestedFilename(), /^herleiding-scenario.*\.csv$/);
  assert.deepEqual(herleidingen.at(-1), { ingang: "scenario", formaat: "csv" });

  // Van de keten naar de bronnode.
  await perScenario.locator('[data-herleiding-rij="st1"] [data-herleiding-ketens]').getByText("1 keten").click();
  await perScenario.locator('[data-herleiding-rij="st1"] [data-schakel="bronnode"]').getByRole("link", { name: "Artikel 9, lid 2" }).click();
  await page.waitForURL((u) => u.pathname === "/bronnen" && u.searchParams.get("bron_iri") === BRON && u.searchParams.get("werkgebied") === "wg1");

  // Smal scherm.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${base}/werkgebieden/wg1/artefacten/dossier?deel=herleiding`);
  await page.locator("[data-herleiding=soort] [data-herleiding-rij]").first().waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true, "geen zijwaartse scroll");
  if (process.env.HERLEIDING_SCREENSHOT) await page.screenshot({ path: `${process.env.HERLEIDING_SCREENSHOT}/herleiding-390.png`, fullPage: true });

  assert.deepEqual(errors, []);
  controleerOnbekend();
  console.log("Browser OK: het dossier heeft de tabs Overzicht en Herleiding; per soort zonder bron bovenaan met de keten tot de bepaling (axe); per scenario; de csv van de ingang; van de keten naar de bronnode; smal scherm.");
} finally {
  await browser.close();
}
