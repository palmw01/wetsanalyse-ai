/** Browserregressie voor *Vraag Lex* op een object (spoor F, F3b). Op de echte Next-UI met een gemockte
 * BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-vraaglex.mjs`.
 *
 * Bewaakt:
 *  - buiten de werkplek is *Vraag Lex* een link naar een vers gesprek met het onderwerp klaar
 *    (`?werkgebied=…&vraag=werkgebied:…`);
 *  - de werkplek leest dat één keer: de chip staat er, de parameters gaan uit de URL, het werkgebied blijft;
 *  - een suggestie met een actie stuurt `actie` + `onderwerp` + `werkgebied_id`, zonder modus, context of doel;
 *  - in het werkgebiedpaneel naast het gesprek staat geen *Vraag Lex* (spoor K); een klik op een deelvraag zet de
 *    chip, een getypte vraag gaat als `onderwerp`, en de chip verdwijnt na het versturen.
 */
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { sessieCookies } from "./sessie.mjs";
import { enkel, totDat } from "./wacht.mjs";
import { SCHIL, controleerOnbekend, onbekend, sse } from "./nepApi.mjs";

/** Paden die de werkplek hier aanroept en deze test bewust niet nabootst (`nepApi.mjs`); al het andere is een fout. */
const NIET_NAGEBOOTST = [
  /^GET \/api\/werkgebieden\/wg1\/bronselectie$/,
  /^GET \/api\/werkgebieden\/wg1\/begrippen$/,
];

const base = process.env.TEST_URL || "http://localhost:3109";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const errors = [], runs = [], berichten = [];
page.on("pageerror", (e) => errors.push(e.message));
await page.context().addCookies(await sessieCookies(base));
await page.addInitScript(() => localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true })));

const nu = "2026-10-20T10:00:00+00:00";
const wg = { id: "wg1", naam: "Invordering", status: "in_voorbereiding", revisie: 1, peildatum: null, aangemaakt_door: "t",
  aangemaakt: nu, gewijzigd: nu, analysevraag: "Wanneer is een aanslag invorderbaar?", afbakening: "", aanleiding: "",
  context: "", doel: "", praktijkvoorbeeld: "", bronnen: [],
  deelvragen: [{ id: "d1", vraag: "Wanneer vervalt de termijn?", volgorde: 0, status: "actief", herkomst: "analist", reden: "",
    aangemaakt_door: "t", aangemaakt: nu, bronnen: [], begrippen: [] }] };
const leeg = { denk: "", bronnen: [], annotatie_slug: "", annotatie_titel: "" };
const gesprekken = {
  g5: [
    { rol: "user", tekst: "Kunnen we een werkgebied samenstellen?", ...leeg },
    { rol: "assistant", tekst: "Het werkgebied staat er.", ...leeg, run_id: "w1",
      artefact: { soort: "werkgebied", ref: { werkgebied_id: "wg1" }, titel: "Invordering" } },
  ],
};

await page.route("**/api/**", async (route) => {
  const req = route.request(), url = new URL(req.url()), p = url.pathname, m = req.method();
  if (p.startsWith("/api/auth/")) return route.continue();
  if (p === "/api/annotatie/run") {
    if (m === "GET") return route.fulfill({ json: null });
    runs.push(req.postDataJSON());
    return route.fulfill({ json: { run_id: "live", conversation_id: req.postDataJSON().conversation_id, status: "loopt" } });
  }
  if (p === "/api/annotatie/run/live/events")
    return route.fulfill({ contentType: "text/event-stream", body: sse([{ type: "token", content: "Goed." }, { type: "done" }]) });
  if (p === "/api/werkgebieden/wg1") return route.fulfill({ json: wg });
  if (p === "/api/werkgebieden/wg1/kandidaten") return route.fulfill({ json: { kandidaten: [], run: null } });
  const gesprek = p.match(/^\/api\/gesprekken\/(g\d)$/);
  if (gesprek) return route.fulfill({ json: { id: gesprek[1], titel: "Test", berichten: gesprekken[gesprek[1]] ?? [] } });
  if (p === "/api/gesprekken" && m === "POST") return route.fulfill({ status: 201, json: { id: "g2", titel: "", berichten: [] } });
  if (p === "/api/gesprekken") return route.fulfill({ json: [] });
  if (p.endsWith("/berichten") && m === "POST") {
    berichten.push(req.postDataJSON());
    return route.fulfill({ json: { id: berichten.length } });
  }
  if (p.includes("/verbruik")) return route.fulfill({ json: { actief: false, geblokkeerd: false } });
  if (p.endsWith("/capabilities")) return route.fulfill({ json: { samenhang: false } });
  return onbekend(route, { stil: [...SCHIL, ...NIET_NAGEBOOTST], leeg: [] });
});

const chip = () => page.locator("[data-onderwerp]");
const invoer = () => page.getByRole("textbox").last();
const wachtOp = async (n, lijst = runs) => {
  for (let i = 0; i < 100 && lijst.length < n; i++) await page.waitForTimeout(50);
  assert.ok(lijst.length >= n, `verwacht ${n}, kreeg ${lijst.length}`);
};

try {
  // --- Buiten de werkplek: een link met het onderwerp ---
  // Op een detailpagina is het één knop in de kop: *Bespreek met Lex* (spoor G2).
  await page.goto(`${base}/werkgebieden/wg1/artefacten/dossier`);
  const link = page.getByRole("link", { name: "Bespreek Invordering met Lex" });
  const href = await link.getAttribute("href");
  assert.equal(href, "/workbench?werkgebied=wg1&vraag=werkgebied%3Awg1&vraag_label=Invordering");

  // --- Binnenkomst: chip klaar, parameters weg, werkgebied blijft ---
  await link.click();
  await chip().getByText("Invordering").waitFor();
  assert.equal(await chip().getAttribute("data-onderwerp"), "werkgebied");
  for (let i = 0; i < 40 && new URL(page.url()).searchParams.get("vraag"); i++) await page.waitForTimeout(50);
  const zoek = new URL(page.url()).searchParams;
  assert.equal(zoek.get("vraag"), null, "herladen zet de chip niet opnieuw");
  assert.equal(zoek.get("vraag_label"), null);
  assert.equal(zoek.get("werkgebied"), "wg1");

  // --- Een suggestie met een actie: vaste route, geen modus, context of doel ---
  const suggesties = page.getByTestId("vraag-suggesties").getByRole("button");
  // Spoor I7: ook *Kies een thema*; spoor J: *Bepaal de bronnen per deelvraag* in plaats van de losse zoekknop;
  // fase 4a: *Kies een lezing*; fase 4b (R5): vier handelingen voor de afleidingsregels; fase 4d: *Werk dit werkgebied uit*;
  // fase 5c: *Vul het scenario aan uit de analyse*.
  assert.equal(await suggesties.count(), 18);
  assert.equal(await page.getByRole("button", { name: "Zoek bepalingen bij alle deelvragen" }).count(), 0);
  await page.getByRole("button", { name: "Bepaal de bronnen per deelvraag" }).click();
  await wachtOp(1);
  assert.deepEqual(runs[0], {
    question: "Bepaal de bronnen per deelvraag", conversation_id: "g2", werkgebied_id: "wg1",
    onderwerp: { soort: "werkgebied", werkgebied_id: "wg1", label: "Invordering" }, actie: "bronselectie",
  });
  await chip().waitFor({ state: "detached" });
  await wachtOp(1, berichten);
  assert.equal(berichten[0].tekst, "Bij werkgebied Invordering: Bepaal de bronnen per deelvraag");

  // --- In de werkplek: geen Vraag Lex in het paneel (spoor K); een klik op een deelvraag zet de chip ---
  await page.goto(`${base}/workbench?gesprek=g5`);
  await page.locator('button[data-artefact-soort="werkgebied"]').click();
  const paneel = page.locator('[data-artefact-soort="werkgebied"][data-artefact]');
  await paneel.locator("[data-werkgebied-samenvatting]").waitFor();
  // Ook naast het gesprek de ene knop in de kop (besluit gebruiker 10 nov 2026, vervangt spoor K).
  assert.equal(await paneel.locator('[data-paneel-kop] [data-vraag-lex="werkgebied"]').count(), 1, "Vraag Lex in de kop van het paneel");
  assert.equal(await paneel.getByText("Vraag Lex").count(), 1, "één knop, geen tweede");
  await paneel.locator('[data-deelvraag-onderwerp="d1"]').click();
  await chip().getByText("Wanneer vervalt de termijn?").waitFor();
  await invoer().fill("Wat ontbreekt er nog?");
  await invoer().press("Enter");
  await wachtOp(2);
  assert.equal(runs[1].question, "Wat ontbreekt er nog?");
  assert.deepEqual([runs[1].onderwerp.soort, runs[1].onderwerp.id, runs[1].onderwerp.werkgebied_id], ["deelvraag", "d1", "wg1"]);
  await chip().waitFor({ state: "detached" });

  // *Samenstellen met Lex* vanuit het overzicht Werkgebieden: de vraag staat klaar, met de focus erin;
  // er start niets vanzelf en de parameter gaat uit de URL.
  const voor = runs.length;
  await page.goto(`${base}/workbench?start=werkgebied`);
  for (let i = 0; i < 50 && (await invoer().inputValue()) === ""; i++) await page.waitForTimeout(100);
  assert.equal(await invoer().inputValue(), "Kunnen we een werkgebied samenstellen?");
  assert.equal(await invoer().evaluate((el) => el === document.activeElement), true, "de vraag heeft de focus");
  for (let i = 0; i < 30 && new URL(page.url()).searchParams.has("start"); i++) await page.waitForTimeout(100);
  assert.ok(!new URL(page.url()).searchParams.has("start"), "de parameter gaat uit de URL");
  await page.waitForTimeout(300);
  assert.equal(runs.length, voor, "de werkplek start niets vanuit de URL");

  // Een bepaling buiten een werkgebied (ontdubbelen PR 5): de link van de bron- of annotatiepagina zet de bepaling als
  // onderwerp; *Annoteer dit onderdeel* stuurt het doel (de annotatieweg), een gewone vraag het onderwerp.
  const K = "urn:bwb:BWBR0004770:artikel:2:lid:1:o:k";
  await page.goto(`${base}/workbench?vraag=bepaling&vraag_bron=${encodeURIComponent(K)}&vraag_label=${encodeURIComponent("Artikel 2, lid 1, onderdeel k")}`);
  // Tijdens de overgang staat het onderwerp kort dubbel (allebei verborgen); wacht tot er één in beeld is.
  await enkel(page.locator('[data-onderwerp="bepaling"]'));
  await totDat(() => !new URL(page.url()).searchParams.has("vraag_bron"), { timeout: 3000, bericht: "de parameters gaan uit de URL" });
  const bepSuggesties = page.getByTestId("vraag-suggesties").getByRole("button");
  assert.deepEqual(await bepSuggesties.allTextContents(), ["Annoteer dit onderdeel", "Wat betekent dit onderdeel?",
    "Naar welke bepalingen verwijst dit onderdeel?"]);
  const vanaf = runs.length;
  await bepSuggesties.first().click();
  await wachtOp(vanaf + 1);
  assert.deepEqual(runs[vanaf].doel, { bron_iri: K, bwbId: "BWBR0004770" }, "annoteren gaat met het doel");
  assert.equal(runs[vanaf].onderwerp, undefined, "zonder onderwerp: de annotatieweg");
  assert.equal(runs[vanaf].actie, undefined);

  assert.deepEqual(errors, []);
  controleerOnbekend();
  console.log("Browser OK: Vraag Lex als link buiten de werkplek, chip uit de URL (één keer), suggestie met actie, Vraag Lex in de kop van het paneel, een deelvraag als onderwerp, de startvraag voor een werkgebied, een bepaling buiten een werkgebied met Annoteer dit onderdeel als doel.");
} finally {
  await browser.close();
}
