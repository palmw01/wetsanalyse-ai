/** Browserregressie voor de startactiviteiten a–c (G8, plan methode-gaten fase 4 §8): het blok *Startactiviteiten* op
 * het overzicht (alleen-lezen, met *Dossier*) en op het artefact Dossier (waar je het bewerkt), op de echte Next-UI met
 * een gemockte BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-startactiviteiten.mjs`. Met `STARTACTIVITEITEN_SCREENSHOT=<map>` maakt hij beelden.
 *
 * De mock gedraagt zich als de api (`werkgebied_store.startactiviteiten_van`): het advies komt uit de skill, en een
 * PATCH met `activiteiten` geeft de afwijkingen terug.
 *
 * Bewaakt:
 *  - het advies bij de aanleiding staat er als voorstel van Lex, met de notities en het open punt; de set is nog niet
 *    gekozen (Lex beslist niet);
 *  - *Overnemen* stuurt precies het advies, zonder redenen;
 *  - aanpassen: een afwijking zonder reden houdt *Opslaan* tegen; met redenen gaat de set in methodevolgorde mee;
 *  - de afwijkingen staan daarna met hun reden in het blok (axe);
 *  - op het overzicht is het blok alleen-lezen, met *Dossier* als verwijzing, zoals de analyseopdracht (8 dec 2026);
 *  - aanleiding, context en doel (startactiviteit a) staan alleen in dit blok, niet in de analyseopdracht;
 *  - bewerken gaat op het dossier zoals overal: zonder *Bewerken* is er geen invoerveld, en één *Bewerken* in de kop opent aanleiding,
 *    context, doel, typologie en set samen; pas *Opslaan* stuurt een PATCH, met alleen wat veranderde (de typologie als code);
 *  - op 390 px schuift de pagina niet zijwaarts.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { chromium } from "playwright";
import { sessieCookies } from "./sessie.mjs";
import { SCHIL, controleerOnbekend, onbekend } from "./nepApi.mjs";
import { toetsToegankelijkheid } from "./axe.mjs";

const DATA = JSON.parse(readFileSync(new URL("../../.claude/skills/wetsanalyse/references/startactiviteiten.json", import.meta.url), "utf8"));
const CODES = DATA.activiteiten.map((a) => a.code);
const ADVIES = DATA.advies.it_volgens_wet;

const NIET_NAGEBOOTST = [
  /^GET \/api\/werkgebieden\/wg1\/(kandidaten|bronselectie|werkvoorraad|annotatie-werkvoorraad|begrippen|herbeoordelingen)$/,
  /^GET \/api\/werkgebieden\/wg1\/bronnen-runs\/laatste$/,
  /^GET \/api\/werkgebieden\/wg1\/begrippen-runs\/laatste$/,
  // Het dossier laadt de deelvragen, relaties en bronselectie; die doen hier niet ter zake.
  /^GET \/api\/werkgebieden\/wg1\//,
];

const base = process.env.TEST_URL || "http://localhost:3109";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
const page = await (await browser.newContext({ viewport: { width: 1440, height: 1000 } })).newPage();
const errors = [];
const patches = [];
page.on("pageerror", (e) => errors.push(e.message));
await page.context().addCookies(await sessieCookies(base));
await page.addInitScript(() => localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true })));

const nu = "2026-12-08T10:00:00Z";
let wg = {
  id: "wg1", naam: "Box 3", status: "in_voorbereiding", revisie: 1, peildatum: null, aangemaakt_door: "t", aangemaakt: nu,
  gewijzigd: nu, analysevraag: "Hoe wordt het werkelijk rendement belast?", afbakening: "", aanleiding: "Een wetswijziging",
  context: "", doel: "", gebeurtenis: "", praktijkvoorbeeld: "", praktijkvoorbeelden: [], deelvragen: [],
  // Een bron zonder zoekbereik: het dossier noemt de regeling uit de bronselectie (melding gebruiker 9 dec 2026).
  regelingen: [], bronnen: [{ id: "s1", bron_iri: "urn:bwb:BWBR0002629:artikel:5.2", bereik: "onderliggend", rol: "analyseren",
    reden: "", label: "Wet inkomstenbelasting 2001 – Artikel 5.2", bwb_id: "BWBR0002629", snapshot_id: "x", bron_hash: "x",
    toegevoegd_door: "t", toegevoegd: nu }],
  aanleiding_code: "it_volgens_wet", doel_codes: ["webservices"], typologie: "", activiteiten: null,
  activiteiten_advies: ADVIES, activiteiten_afwijkingen: [], activiteiten_zonder_reden: [],
};
const afwijkingen = (gekozen) => CODES.filter((c) => gekozen.includes(c) !== ADVIES.activiteiten.includes(c));

await page.route("**/api/**", async (route) => {
  const req = route.request(), url = new URL(req.url()), p = url.pathname, m = req.method();
  if (p.startsWith("/api/auth/")) return route.continue();
  if (p === "/api/werkgebieden" && m === "GET") return route.fulfill({ json: { werkgebieden: [wg] } });
  if (p === "/api/werkgebieden/wg1" && m === "GET") return route.fulfill({ json: wg });
  if (p === "/api/werkgebieden/wg1" && m === "PATCH") {
    const body = req.postDataJSON();
    patches.push(body);
    const { verwachte_revisie, ...velden } = body;
    assert.equal(verwachte_revisie, wg.revisie);
    wg = { ...wg, ...velden, revisie: wg.revisie + 1 };
    const af = wg.activiteiten ? afwijkingen(wg.activiteiten.gekozen) : [];
    wg.activiteiten_afwijkingen = af;
    wg.activiteiten_zonder_reden = af.filter((c) => !wg.activiteiten?.redenen?.[c]);
    return route.fulfill({ json: wg });
  }
  if (p === "/api/gesprekken") return route.fulfill({ json: [] });
  if (p.includes("/verbruik")) return route.fulfill({ json: { actief: false, geblokkeerd: false } });
  return onbekend(route, { stil: [...SCHIL, ...NIET_NAGEBOOTST], leeg: {}, stilStatus: 404 });
});

try {
  await page.goto(`${base}/werkgebieden/wg1`);
  const kaart = page.locator('[data-kaart="startactiviteiten"]');
  const advies = kaart.locator("[data-startactiviteiten-advies]");
  await advies.getByText("Voorstel van Lex").waitFor();
  // Op het overzicht alleen lezen: geen knop, wel *Dossier*.
  assert.equal(await kaart.getByRole("button").count(), 0, "het overzicht bewerkt niets");
  assert.match(await kaart.getByRole("link", { name: "Dossier" }).getAttribute("href"), /\/werkgebieden\/wg1\/artefacten\/dossier$/);
  await advies.getByText("alleen gegevensmodel en regelmodel").waitFor();
  await kaart.getByText(ADVIES.open_punt).waitFor();
  assert.equal(await kaart.locator("[data-startactiviteiten-set]").count(), 0, "zonder keuze is er nog geen set");
  assert.equal(await kaart.locator("select, input").count(), 0, "zonder Bewerken is er niets te wijzigen");
  // Startactiviteit a staat één keer op de pagina: aanleiding, context en doel bij de startactiviteiten, niet in de
  // analyseopdracht (die draagt activiteit 1; besluit gebruiker 9 dec 2026).
  const doel = kaart.locator('[data-dossier-veld="doel"]');
  await doel.locator("[data-doel-codes]").getByText("Bruikbaar voor de bouw van webservices").waitFor();
  await kaart.locator('[data-dossier-veld="aanleiding"]').getByText("Een wetswijziging").waitFor();
  for (const veld of ["aanleiding", "context", "doel"]) {
    assert.equal(await page.locator(`[data-dossier-veld="${veld}"]`).count(), 1, `${veld} staat één keer op de pagina`);
  }
  assert.equal(await page.locator('[data-kaart="analyseopdracht"] [data-dossier-veld="aanleiding"]').count(), 0);
  await toetsToegankelijkheid(page, "werkgebied – startactiviteiten (voorstel)", { binnen: '[data-kaart="startactiviteiten"]' });

  // Bewerken gebeurt op het artefact Dossier.
  await kaart.getByRole("link", { name: "Dossier" }).click();
  await page.waitForURL("**/werkgebieden/wg1/artefacten/dossier");
  await advies.getByText("Voorstel van Lex").waitFor();
  // De regelingen: zonder zoekbereik die van de bronselectie, met de zin waar ze vandaan komen.
  const regelingen = page.locator('[data-dossier-veld="regelingen"]');
  assert.match(await regelingen.innerText(), /Wet inkomstenbelasting 2001[\s\S]*nog geen zoekbereik/);
  assert.equal(await regelingen.getByText("Nog geen regelingen").count(), 0);
  // Het blok Versie: status, peildatum en gewijzigd (de kop van deze pagina toont ze niet), de revisie niet nog eens.
  const versie = page.locator("[data-versie]");
  assert.match(await versie.innerText(), /Status[\s\S]*In voorbereiding[\s\S]*Peildatum[\s\S]*aanmaakdatum[\s\S]*Gewijzigd/);
  assert.doesNotMatch(await versie.innerText(), /Revisie/);
  assert.equal(await kaart.locator("select, input").count(), 0, "ook op het dossier pas na Bewerken iets te wijzigen");

  // Overnemen stuurt precies het advies.
  await kaart.locator("[data-startactiviteiten-overnemen]").click();
  await kaart.locator("[data-startactiviteiten-set]").waitFor();
  assert.deepEqual(patches.at(-1).activiteiten, { gekozen: ADVIES.activiteiten, redenen: {} });
  await kaart.locator("[data-startactiviteiten-set]").waitFor();
  assert.equal(await kaart.getByText("Advies overgenomen").count(), 0, "geen label bij het overgenomen advies");
  // Na de keuze: het open punt is weg (het hielp bij het kiezen), de notities staan bij de gekozen activiteiten.
  assert.equal(await kaart.getByText(ADVIES.open_punt).count(), 0, "na de keuze geen open punt meer");
  await kaart.locator("[data-startactiviteiten-set]").getByText("alleen gegevensmodel en regelmodel").waitFor();

  // Aanpassen: 6 eruit, 3c erbij. Zonder redenen kan opslaan niet.
  await kaart.getByRole("button", { name: "Startactiviteiten bewerken" }).click();
  const form = kaart.locator("[data-startactiviteiten-formulier]");
  await form.locator('[data-activiteit="6"]').uncheck();
  await form.locator('[data-activiteit="3c"]').check();
  const opslaan = form.getByRole("button", { name: "Opslaan" });
  assert.equal(await opslaan.isDisabled(), true, "een afwijking zonder reden houdt opslaan tegen");
  await form.locator('[data-reden="6"]').fill("Geen gegevensmodel nodig");
  assert.equal(await opslaan.isDisabled(), true, "nog één afwijking zonder reden");
  await form.locator('[data-reden="3c"]').fill("Scenario's lopen mee");
  await toetsToegankelijkheid(page, "werkgebied – startactiviteiten (aanpassen)", { binnen: '[data-kaart="startactiviteiten"]' });
  await opslaan.click();
  await kaart.locator('[data-startactiviteiten-afwijking="3c"]').getByText("Scenario's lopen mee").waitFor();
  const set = patches.at(-1).activiteiten;
  assert.deepEqual(set.gekozen, CODES.filter((c) => (ADVIES.activiteiten.includes(c) && c !== "6") || c === "3c"));
  assert.deepEqual(set.redenen, { "3c": "Scenario's lopen mee", "6": "Geen gegevensmodel nodig" });
  await kaart.getByText("Eigen set").waitFor();
  await toetsToegankelijkheid(page, "werkgebied – startactiviteiten (eigen set)", { binnen: '[data-kaart="startactiviteiten"]' });
  if (process.env.STARTACTIVITEITEN_SCREENSHOT) {
    await kaart.screenshot({ path: `${process.env.STARTACTIVITEITEN_SCREENSHOT}/startactiviteiten.png` });
  }

  // De typologie is een code, en gaat pas mee na Opslaan.
  const voor = patches.length;
  await kaart.getByRole("button", { name: "Startactiviteiten bewerken" }).click();
  await kaart.locator("select[data-startactiviteiten-typologie]").selectOption("it_herbouw");
  await page.waitForTimeout(300);
  assert.equal(patches.length, voor, "een keuze in het formulier slaat niet meteen op");
  await form.getByRole("button", { name: "Opslaan" }).click();
  for (let i = 0; i < 50 && patches.length === voor; i++) await page.waitForTimeout(100);
  await kaart.locator("[data-startactiviteiten-typologie]").getByText("IT vernieuwen of herbouwen").waitFor();
  assert.deepEqual(Object.keys(patches.at(-1)).sort(), ["typologie", "verwachte_revisie"]);
  assert.equal(patches.at(-1).typologie, "it_herbouw");

  // Smal scherm.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${base}/werkgebieden/wg1/artefacten/dossier`);
  await kaart.locator("[data-startactiviteiten-set]").waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true, "geen zijwaartse scroll");

  assert.deepEqual(errors, []);
  controleerOnbekend();
  console.log("Browser OK: alleen-lezen op het overzicht, bewerken op het dossier; het advies als voorstel met notities en open punt (axe); overnemen; aanpassen vraagt een reden per afwijking en bewaart in methodevolgorde; pas na Bewerken en Opslaan, de typologie als code; smal scherm.");
} finally {
  await browser.close();
}
