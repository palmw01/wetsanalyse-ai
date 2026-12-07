/** Browserregressie voor `/wetsanalyse`: de uitleg van de methode (`components/methode/WetsanalyseVenster.tsx`, inhoud in
 * `lib/wetsanalyseUitleg.ts`). Op de echte Next-UI met een gemockte BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-wetsanalyse.mjs`.
 *
 * Bewaakt:
 *  - `/wetsanalyse` + Enter opent het venster zonder beurt: niets naar de agent, niets in de thread, `?wetsanalyse=overzicht`;
 *  - de overzichtsplaat toont de start en de zes hoofdactiviteiten met lijniconen; een klik zoomt in, *Overzicht* gaat terug;
 *  - de processtroom: vijf stappen, de gekozen met `aria-current="step"`; een klik wisselt de stap en vervangt de stap in de
 *    geschiedenis, dus één keer terug sluit het venster;
 *  - herladen houdt het venster op dezelfde stap open; Escape en het kruisje sluiten het;
 *  - alle zeven stappen (de startactiviteiten en de zes hoofdactiviteiten) staan er, met per stap hoe ver Lex hem ondersteunt;
 *  - hoofdactiviteit 2 toont de dertien JAS-klassen met hun klassekleur; de bron staat onderaan;
 *  - geen knop die Lex start (besluit gebruiker 5 dec 2026: alleen uitleg);
 *  - op een telefoon (375 px, touch) past de processtroom op één regel, zonder horizontale scroll, met stappen van 44 px;
 *  - axe (WCAG 2.2 AA) vindt niets in het venster.
 *
 * Met `WETSANALYSE_SCREENSHOT=<map>` schrijft hij het venster weg op 1440 en 390 px.
 */
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { toetsToegankelijkheid } from "./axe.mjs";
import { SCHIL, controleerOnbekend, onbekend } from "./nepApi.mjs";
import { sessieCookies } from "./sessie.mjs";
import { totDat, voerCommandoUit } from "./wacht.mjs";

const base = process.env.TEST_URL || "http://localhost:3109";
const beelden = process.env.WETSANALYSE_SCREENSHOT;
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
const errors = [], runs = [];

async function nieuwePagina(opties) {
  const context = await browser.newContext(opties);
  await context.addCookies(await sessieCookies(base));
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.addInitScript(() => localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true })));
  await page.route("**/api/**", async (route) => {
    const req = route.request(), p = new URL(req.url()).pathname;
    if (p.startsWith("/api/auth/")) return route.continue();
    if (p === "/api/annotatie/run" && req.method() === "POST") {
      runs.push(req.postDataJSON());
      return route.fulfill({ status: 500, json: {} });
    }
    if (p.endsWith("/capabilities")) return route.fulfill({ json: { samenhang: false } });
    return onbekend(route, { stil: SCHIL, leeg: [] });
  });
  return page;
}

const venster = (page) => page.getByRole("dialog", { name: "Methode Wetsanalyse" });
const stapVan = (page) => page.locator("[data-wetsanalyse-stap]").getAttribute("data-wetsanalyse-stap");
/** Het venster is gehydrateerd zodra het de focus heeft (`Dialog` zet hem bij het openen); eerder komt Escape niet aan. */
const klaar = (page) => totDat(() => page.evaluate(() => !!document.activeElement?.closest('[role="dialog"]')),
  { bericht: "de focus in het venster" });
const param = (page) => new URL(page.url()).searchParams.get("wetsanalyse");

try {
  // --- /wetsanalyse opent het venster, zonder beurt ---
  const page = await nieuwePagina({ viewport: { width: 1440, height: 900 } });
  await page.goto(`${base}/workbench`);
  const veld = page.locator('[data-tour="invoer"] textarea');
  await veld.waitFor();
  await voerCommandoUit(veld, "/wetsanalyse", { typ: "/wet" });
  await veld.press("Enter");
  await venster(page).waitFor();
  assert.equal(param(page), "overzicht", "het venster begint op de overzichtsplaat");
  assert.equal(await veld.inputValue(), "", "het veld is leeg");
  assert.equal(runs.length, 0, "geen beurt");
  assert.equal(await page.locator(".thread-rij").count(), 0, "niets in de thread");

  // --- De overzichtsplaat: de hele methode in één beeld, een klik zoomt in ---
  const plaat = venster(page).locator("[data-methode-plaat]");
  await plaat.waitFor();
  assert.deepEqual(await plaat.locator("[data-plaat-stap]").evaluateAll((bs) => bs.map((b) => b.dataset.plaatStap)),
    ["start", "werkgebied", "structuur", "betekenis", "valideren", "beleid", "kennismodel"]);
  assert.ok(await plaat.locator("[data-plaat-stap] svg").count() >= 10, "elke stap met een icoon");
  assert.equal(await plaat.locator("img").count(), 0, "lijniconen, geen afbeeldingen");
  await toetsToegankelijkheid(page, "wetsanalyse – overzichtsplaat", { binnen: '[role="dialog"]' });
  if (beelden) await page.screenshot({ path: `${beelden}/wetsanalyse-plaat-1440.png` });
  if (beelden) {
    // De hele plaat in één beeld: een hoog venster, zodat niets onder de vouw valt.
    const hoog = await nieuwePagina({ viewport: { width: 1440, height: 1500 } });
    await hoog.goto(`${base}/workbench?wetsanalyse=overzicht`);
    await venster(hoog).locator("[data-methode-plaat]").waitFor();
    await hoog.evaluate(() => { const d = document.querySelector('[role="dialog"] > div:last-child'); if (d) d.style.height = "min(88rem,96vh)"; });
    await hoog.waitForTimeout(400);
    await hoog.locator('[role="dialog"] > div:last-child').screenshot({ path: `${beelden}/wetsanalyse-plaat-volledig.png` });
    await hoog.context().close();
  }
  await plaat.locator('[data-plaat-stap="start"]').click();
  await totDat(async () => await stapVan(page) === "start", { bericht: "ingezoomd op de start" });
  assert.equal(param(page), "start");

  // --- De processtroom ---
  const stappen = venster(page).getByRole("navigation", { name: "Stappen van de methode" }).getByRole("button");
  assert.equal(await stappen.count(), 7, "alle stappen van de methode, ook wat Lex niet doet");
  assert.deepEqual(await stappen.evaluateAll((bs) => bs.map((b) => b.dataset.mate)), ["deels", "deels", "ja", "deels", "deels", "deels", "deels"]);
  assert.deepEqual(await venster(page).locator('[aria-current="step"]').evaluateAll((bs) => bs.map((b) => b.dataset.stap)), ["start"]);
  assert.equal(await stapVan(page), "start");
  await stappen.nth(2).click();
  await totDat(async () => param(page) === "structuur" && await stapVan(page) === "structuur", { bericht: "stap structuur" });
  assert.equal(await venster(page).getByRole("heading", { level: 3 }).innerText(), "Juridische structuur zichtbaar maken");

  // --- De dertien JAS-klassen met hun kleur, en de bron ---
  const klassen = venster(page).locator("[data-jas-klassen]");
  await klassen.locator("summary").click();
  assert.equal(await klassen.locator("li").count(), 13);
  const kleur = await klassen.locator("li span.rounded-full").first().evaluate((el) => getComputedStyle(el).backgroundColor);
  assert.equal(kleur, "rgb(216, 234, 247)", "Rechtssubject in zijn klassekleur uit lib/jas.ts");
  assert.match(await venster(page).locator("[data-wetsanalyse-bron]").innerText(), /BZK/);
  // Alleen uitleg: geen knop die Lex start (de stappen noemen alleen hoe ver Lex ze ondersteunt).
  assert.equal(await venster(page).locator("button:not([data-stap])").filter({ hasText: /Lex/ }).count(), 0, "geen knop die Lex start");
  await toetsToegankelijkheid(page, "wetsanalyse – hoofdactiviteit 2", { binnen: '[role="dialog"]' });
  if (beelden) await page.screenshot({ path: `${beelden}/wetsanalyse-1440.png` });
  if (beelden) {
    // Ook een stap met deelactiviteiten die Lex niet doet.
    await stappen.nth(1).click();
    await totDat(async () => await stapVan(page) === "werkgebied", { bericht: "stap werkgebied" });
    await page.screenshot({ path: `${beelden}/wetsanalyse-1440-werkgebied.png` });
    await stappen.nth(2).click();
    await totDat(async () => await stapVan(page) === "structuur", { bericht: "stap structuur" });
  }

  // --- ‹ › onder de uitleg, herladen, terug en Escape ---
  await venster(page).getByRole("button", { name: "Betekenis ›" }).click();
  await totDat(async () => param(page) === "betekenis", { bericht: "?wetsanalyse=betekenis" });
  await page.reload();
  await venster(page).waitFor();
  assert.equal(await stapVan(page), "betekenis", "herladen houdt de stap open");
  await klaar(page);
  await page.keyboard.press("Escape");
  await venster(page).waitFor({ state: "detached" });
  assert.equal(param(page), null, "Escape haalt de parameter weg");
  // Openen, inzoomen, terug naar de plaat, weer inzoomen, één keer terug: dicht (wisselen zet geen stap in de geschiedenis).
  await voerCommandoUit(veld, "/wetsanalyse");
  await veld.press("Enter");
  await venster(page).waitFor();
  await venster(page).locator('[data-plaat-stap="werkgebied"]').click();
  await totDat(async () => param(page) === "werkgebied", { bericht: "?wetsanalyse=werkgebied" });
  await venster(page).locator("[data-naar-overzicht]").click();
  await totDat(async () => param(page) === "overzicht", { bericht: "terug naar de plaat" });
  await venster(page).locator('[data-plaat-stap="werkgebied"]').click();
  await totDat(async () => param(page) === "werkgebied", { bericht: "weer ingezoomd" });
  await stappen.nth(6).click();
  await totDat(async () => param(page) === "kennismodel", { bericht: "?wetsanalyse=kennismodel" });
  await page.goBack();
  await venster(page).waitFor({ state: "detached" });
  assert.equal(param(page), null);
  // Het kruisje.
  await page.goto(`${base}/workbench?wetsanalyse=werkgebied`);
  await klaar(page);
  await venster(page).getByRole("button", { name: "Uitleg sluiten" }).click();
  await venster(page).waitFor({ state: "detached" });

  await page.context().close();

  // --- Op een tablet: de pijlen staan alleen tussen kaarten op dezelfde rij, helemaal in de tussenruimte ---
  for (const [w, h, kolommen] of [[768, 1024, 2], [1024, 768, 3]]) {
    const tab = await nieuwePagina({ viewport: { width: w, height: h }, hasTouch: true });
    await tab.goto(`${base}/workbench?wetsanalyse=overzicht`);
    await venster(tab).locator("[data-methode-plaat]").waitFor();
    const meting = await tab.evaluate(() => {
      const kaarten = [...document.querySelectorAll(".methode-plaat-raster > li > button")].map((b) => b.getBoundingClientRect());
      const pijlen = [...document.querySelectorAll(".methode-plaat-raster > li")].map((li, i) => {
        const p = li.querySelector("[data-plaat-pijl]");
        return getComputedStyle(p).display === "none" ? null : { i, r: p.getBoundingClientRect() };
      }).filter(Boolean);
      return { kolommen: new Set(kaarten.map((r) => Math.round(r.left))).size, kaarten, pijlen };
    });
    assert.equal(meting.kolommen, kolommen, `${w} px: ${kolommen} kolommen`);
    const verwacht = Array.from({ length: 5 }, (_, i) => i).filter((i) => i % kolommen !== kolommen - 1);
    assert.deepEqual(meting.pijlen.map((p) => p.i), verwacht, `${w} px: een pijl alleen binnen een rij`);
    for (const { i, r } of meting.pijlen) {
      const links = meting.kaarten[i], rechts = meting.kaarten[i + 1];
      assert.ok(r.left >= links.right && r.right <= rechts.left, `${w} px: pijl ${i} staat in de tussenruimte`);
      assert.ok(Math.abs((r.top + r.bottom) / 2 - (links.top + links.bottom) / 2) <= 1, `${w} px: pijl ${i} midden op de rij`);
    }
    if (beelden) await tab.screenshot({ path: `${beelden}/wetsanalyse-plaat-${w}.png` });
    await tab.context().close();
  }

  // --- Op een telefoon ---
  const tel = await nieuwePagina({ viewport: { width: 375, height: 812 }, hasTouch: true, isMobile: true });
  await tel.goto(`${base}/workbench?wetsanalyse=overzicht`);
  await venster(tel).locator("[data-methode-plaat]").waitFor();
  assert.ok(await tel.evaluate(() => document.documentElement.scrollWidth) <= 375, "de plaat past op een telefoon");
  await toetsToegankelijkheid(tel, "wetsanalyse – plaat op een telefoon", { binnen: '[role="dialog"]' });
  if (beelden) await tel.screenshot({ path: `${beelden}/wetsanalyse-plaat-390.png` });
  await tel.goto(`${base}/workbench?wetsanalyse=werkgebied`);
  await venster(tel).waitFor();
  const maten = await tel.evaluate(() => ({
    breedte: document.documentElement.scrollWidth,
    stappen: [...document.querySelectorAll("[data-stap]")].map((b) => b.getBoundingClientRect()),
  }));
  assert.ok(maten.breedte <= 375, `geen horizontale scroll (${maten.breedte})`);
  assert.equal(new Set(maten.stappen.map((r) => Math.round(r.top))).size, 1, "de processtroom staat op één regel");
  for (const r of maten.stappen) assert.ok(r.height >= 44 && r.right <= 375, `stap van ${r.width}×${r.height} binnen beeld`);
  await toetsToegankelijkheid(tel, "wetsanalyse – telefoon", { binnen: '[role="dialog"]' });
  if (beelden) await tel.screenshot({ path: `${beelden}/wetsanalyse-390.png` });

  assert.deepEqual(errors, []);
  controleerOnbekend();
  console.log("test-wetsanalyse: alles groen");
} finally {
  await browser.close();
}
