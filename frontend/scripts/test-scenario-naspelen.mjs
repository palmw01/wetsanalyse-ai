/** Browserregressie voor aanvullen (3c) en naspelen (4a) van een juridisch scenario (G10e, plan methode-gaten fase 2e),
 * op de echte Next-UI met een gemockte BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-scenario-naspelen.mjs`. Met `NASPELEN_SCREENSHOT=<map>` maakt hij beelden.
 *
 * De mock gedraagt zich als de api (`api/app/scenario_naspelen.py`, `scenario_controle.signalen_in`): signalen op het
 * gelezen scenario, een besluit met een verplichte reden (geen revisie van het scenario), een naspeling op de revisie van
 * nu met per stap een oordeel (`onduidelijk` zonder reden 422, `stap_id` in de body), afgerond als elke stap een oordeel
 * heeft, en *opnieuw naspelen* zodra de inhoud verandert.
 *
 * Bewaakt:
 *  - het blok *Aanvullen* met de signalen van 3c (axe), *Hoort er niet in…* met een reden, en terugnemen;
 *  - de modus *Naspelen*: per stap de toestand ervoor, het rechtsfeit, de rechtsgevolgen en de toestand erna, met de
 *    begrippen en regels en hun status (axe);
 *  - een naspeling beginnen, *onduidelijk* zonder reden kan niet, *klopt niet* met een reden en *klopt*; daarna afgerond;
 *  - een wijziging van het scenario geeft het signaal *opnieuw naspelen*;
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
  /^GET \/api\/werkgebieden\/wg1\/scenarios\/controle$/,
  /^GET \/api\/begrippen$/,
];

const base = process.env.TEST_URL || "http://localhost:3109";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
const page = await (await browser.newContext({ viewport: { width: 1440, height: 1000 } })).newPage();
const errors = [], verzoeken = [];
page.on("pageerror", (e) => errors.push(e.message));
await page.context().addCookies(await sessieCookies(base));
await page.addInitScript(() => localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true })));

const nu = "2026-12-07T10:00:00Z";
const wg = {
  id: "wg1", naam: "Uitstel", status: "in_voorbereiding", revisie: 3, peildatum: null, aangemaakt_door: "t", aangemaakt: nu,
  gewijzigd: nu, analysevraag: "Wanneer krijgt iemand uitstel van betaling?", afbakening: "", aanleiding: "", context: "", doel: "",
  gebeurtenis: "uitstel", praktijkvoorbeeld: "", praktijkvoorbeelden: [], bronnen: [], deelvragen: [],
};
const begrippen = { b1: "aanslag", b2: "uitstel van betaling", b3: "betalingstermijn" };

const sc = { id: "s1", nr: 1, volgorde: 0, status: "concept", revisie: 2, herkomst: "jurist", besluit: null, inhoud: {
  naam: "Uitstel aangevraagd", praktijkvoorbeeld_id: "", happy: true, variant_van: "", afwijking: "",
  rechtssubject: { rol: "belastingschuldige", naam: "Sanne" }, toelichting: "",
  stappen: [
    { id: "st1", gebeurtenis: "Aanslag opgelegd", moment: "", soort: "gebeurtenis",
      rechtsfeit: { markering_id: "", begrip_id: "b1" }, toestand_voor: [],
      toestand_na: [{ tekst: "betalingsverplichting", verwijzing: null, bronnen: [] }],
      rechtsgevolgen: [{ effect: "ontstaat", rechtsbetrekking: { tekst: "", verwijzing: { soort: "begrip", id: "b2" }, bronnen: [] },
        grondslag: null }],
      bronnen: [], buiten_werkgebied: null, toelichting: "" },
    { id: "st2", gebeurtenis: "Uitstel gevraagd", moment: "", soort: "handeling", rechtsfeit: null, toestand_voor: [],
      toestand_na: [], rechtsgevolgen: [], bronnen: [], buiten_werkgebied: null, toelichting: "" },
  ] } };

/** De signalen van de mock: b3 rust op een rechtsfeit en staat in geen stap; st1 heeft een rechtsfeit zonder bron. */
const besluiten = {};
let naspeling = null;
let inhoudVanNaspeling = null;
const OPEN = [
  { soort: "begrip_zonder_stap", sleutel: "begrip_zonder_stap:b3", begrip: { id: "b3", naam: "betalingstermijn" }, stappen: [],
    melding: "Het begrip “betalingstermijn” rust op een rechtsfeit, maar komt in geen stap van een scenario voor. Hoort hier een stap bij, of een variant?" },
  { soort: "rechtsfeit_zonder_bron", sleutel: "rechtsfeit_zonder_bron:st1",
    stappen: [{ id: "st1", nr: "S01.1", gebeurtenis: "Aanslag opgelegd" }], melding: "S01.1 heeft een rechtsfeit, maar geen bron." },
];
function signalen() {
  const alle = OPEN.map((s) => ({ ...s, beslisbaar: true }));
  if (naspeling && JSON.stringify(inhoudVanNaspeling) !== JSON.stringify(sc.inhoud)) {
    alle.push({ soort: "opnieuw_naspelen", sleutel: `opnieuw_naspelen:${naspeling.id}`, stappen: [], naspeling_id: naspeling.id,
      beslisbaar: false, melding: `Het scenario veranderde na de naspeling op revisie ${naspeling.scenario_revisie}. Speel het opnieuw na.` });
  }
  return { open: alle.filter((s) => !besluiten[s.sleutel]), besloten: alle.filter((s) => besluiten[s.sleutel])
    .map((s) => ({ ...s, besluit: besluiten[s.sleutel] })) };
}
const telling = () => {
  const t = { klopt: 0, klopt_niet: 0, onduidelijk: 0 };
  for (const o of Object.values(naspeling.oordelen)) t[o.oordeel] += 1;
  return { ...t, open: inhoudVanNaspeling.stappen.length - Object.keys(naspeling.oordelen).length };
};
const naspelingLees = () => naspeling && ({
  id: naspeling.id, scenario_id: "s1", scenario_revisie: naspeling.scenario_revisie, door: "t", begonnen: nu,
  afgerond: naspeling.afgerond, actueel: JSON.stringify(inhoudVanNaspeling) === JSON.stringify(sc.inhoud), telling: telling(),
  begrippen: naspeling.begrippen,
  stappen: inhoudVanNaspeling.stappen.map((st, n) => ({ id: st.id, nr: `S01.${n + 1}`, gebeurtenis: st.gebeurtenis, ...naspeling.oordelen[st.id] })),
});
const betrekking = (b) => ({ ...b, stand: b.verwijzing ? "geanalyseerd" : "nog_niet_geanalyseerd",
  verwijzing: b.verwijzing && { ...b.verwijzing, bestaat: true, label: begrippen[b.verwijzing.id] } });
function lees() {
  return {
    id: "s1", werkgebied_id: "wg1", sid: "S01", nr: 1, volgorde: 0, status: sc.status, revisie: sc.revisie, naam: sc.inhoud.naam,
    happy: true, variant_van_sid: "", besluit: null, herkomst: "jurist", aangemaakt_door: "t", aangemaakt: nu, gewijzigd: nu,
    signalen: signalen(),
    naspeling: naspeling && { id: naspeling.id, scenario_revisie: naspeling.scenario_revisie, door: "t", begonnen: nu,
      afgerond: naspeling.afgerond, telling: telling(),
      opnieuw_naspelen: JSON.stringify(inhoudVanNaspeling) !== JSON.stringify(sc.inhoud) },
    inhoud: { ...sc.inhoud, stappen: sc.inhoud.stappen.map((st, n) => ({
      ...st, nr: `S01.${n + 1}`, deelvragen: [],
      rechtsfeit: st.rechtsfeit && { ...st.rechtsfeit, begrip_bestaat: true, begrip_label: begrippen[st.rechtsfeit.begrip_id],
        markering_bestaat: false, markering_label: "" },
      toestand_voor: st.toestand_voor.map(betrekking), toestand_na: st.toestand_na.map(betrekking),
      rechtsgevolgen: st.rechtsgevolgen.map((g) => ({ ...g, rechtsbetrekking: betrekking(g.rechtsbetrekking) })),
    })) },
  };
}
const context = () => ({ scenario_id: "s1", revisie: sc.revisie, stappen: sc.inhoud.stappen.map((st, n) => ({
  stap_id: st.id, nr: `S01.${n + 1}`,
  begrippen: st.id === "st1" ? [{ id: "b1", naam: "aanslag", status: "geaccordeerd", revisie: 4 },
    { id: "b2", naam: "uitstel van betaling", status: "concept", revisie: 1 }] : [],
  regels: st.id === "st1" ? [{ id: "r1", naam: "uitstel van betaling", status: "concept", revisie: 2 }] : [],
})) });

await page.route("**/api/**", async (route) => {
  const req = route.request(), url = new URL(req.url()), p = url.pathname, m = req.method();
  if (p.startsWith("/api/auth/")) return route.continue();
  if (p === "/api/werkgebieden" && m === "GET") return route.fulfill({ json: { werkgebieden: [wg] } });
  if (p === "/api/werkgebieden/wg1" && m === "GET") return route.fulfill({ json: wg });
  if (p === "/api/werkgebieden/wg1/begrippen") {
    return route.fulfill({ json: { kader_iri: "k", primair: {}, begrippen: Object.entries(begrippen).map(([id, naam]) => ({
      id, status: "concept", inhoud: { naam } })) } });
  }
  if (p === "/api/werkgebieden/wg1/scenarios" && m === "GET") return route.fulfill({ json: { scenarios: [lees()] } });
  const r = p.match(/^\/api\/werkgebieden\/wg1\/scenarios\/s1(?:\/(.+))?$/);
  if (r) {
    const rest = r[1] ?? "";
    const body = m === "GET" || m === "DELETE" ? null : req.postDataJSON();
    if (m !== "GET") verzoeken.push({ m, rest, body, query: url.search });
    if (m === "GET" && !rest) return route.fulfill({ json: lees() });
    if (m === "GET" && rest === "revisies") return route.fulfill({ json: { revisies: [] } });
    if (m === "GET" && rest === "naspelen") return route.fulfill({ json: context() });
    if (m === "GET" && rest === "voorstel") {
      const l = lees();
      return route.fulfill({ json: { scenario_id: "s1", sid: l.sid, revisie: l.revisie, status: l.status, stappen: [],
        telling: { stappen: 0, met_voorstel: 0, met_gat: 0, over_te_nemen: 0 } } });
    }
    if (rest === "signalen/besluiten" && m === "POST") {
      assert.ok(body.reden.trim(), "een besluit heeft een reden (422)");
      besluiten[body.sleutel] = { reden: body.reden, door: "browser-test", op: nu };
      return route.fulfill({ json: signalen() });
    }
    if (rest === "signalen/besluiten" && m === "DELETE") {
      delete besluiten[url.searchParams.get("sleutel")];
      return route.fulfill({ json: signalen() });
    }
    if (rest === "naspelingen" && m === "POST") {
      naspeling = { id: `n${Date.now()}`, scenario_revisie: sc.revisie, afgerond: null, oordelen: {}, begrippen: null };
      inhoudVanNaspeling = structuredClone(sc.inhoud);
      return route.fulfill({ status: 201, json: naspelingLees() });
    }
    const nm = rest.match(/^naspelingen\/([^/]+)(?:\/(oordelen))?$/);
    if (nm && naspeling && nm[1] === naspeling.id) {
      if (m === "GET" && !nm[2]) return route.fulfill({ json: naspelingLees() });
      if (m === "POST" && nm[2]) {
        if (body.oordeel === "onduidelijk" && !body.reden.trim()) {
          return route.fulfill({ status: 422, json: { detail: [{ msg: "bij onduidelijk hoort een reden" }] } });
        }
        naspeling.oordelen[body.stap_id] = { oordeel: body.oordeel, reden: body.reden, door: "browser-test", op: nu };
        if (Object.keys(naspeling.oordelen).length === inhoudVanNaspeling.stappen.length) naspeling.afgerond = nu;
        return route.fulfill({ json: naspelingLees() });
      }
    }
    if (m === "PATCH" && !rest) {
      sc.inhoud = { ...body.inhoud, stappen: body.inhoud.stappen.map((st, i) => ({ id: st.id ?? `nieuw${i}`, ...st })) };
      sc.revisie += 1;
      return route.fulfill({ json: lees() });
    }
    return onbekend(route);
  }
  if (p === "/api/gesprekken") return route.fulfill({ json: [] });
  if (p.includes("/verbruik")) return route.fulfill({ json: { actief: false, geblokkeerd: false } });
  return onbekend(route, { stil: [...SCHIL, ...NIET_NAGEBOOTST], leeg: {}, stilStatus: 404 });
});

try {
  await page.goto(`${base}/werkgebieden/wg1/scenarios/s1`);
  const s1 = page.locator("[data-scenario-inhoud=s1]");
  await s1.waitFor();

  // Aanvullen (3c): de signalen staan er, met een reden besluit je dat er een niet hoort; terugnemen kan.
  const aanvul = page.locator("[data-scenario-aanvullen]");
  await aanvul.locator('[data-aanvul-signaal="begrip_zonder_stap"]').getByText("betalingstermijn", { exact: false }).first().waitFor();
  await aanvul.locator('[data-aanvul-signaal="rechtsfeit_zonder_bron"]').waitFor();
  await toetsToegankelijkheid(page, "scenario – aanvullen", { binnen: "[data-scenario-aanvullen]" });
  const revisieVoor = sc.revisie;
  await aanvul.locator('[data-signaal-niet="begrip_zonder_stap:b3"]').click();
  await aanvul.locator("[data-reden-veld]").fill("De termijn speelt alleen in een variant.");
  await aanvul.locator("[data-reden-bewaar]").click();
  await aanvul.locator('[data-aanvul-signaal="begrip_zonder_stap"]').waitFor({ state: "detached" });
  assert.deepEqual(verzoeken.at(-1).body, { sleutel: "begrip_zonder_stap:b3", reden: "De termijn speelt alleen in een variant." });
  assert.equal(sc.revisie, revisieVoor, "een besluit verandert de revisie van het scenario niet");
  await aanvul.locator("[data-signalen-besloten] summary").click();
  await aanvul.locator('[data-besloten-signaal="begrip_zonder_stap:b3"]').getByText("De termijn speelt alleen in een variant.", { exact: false }).waitFor();
  await aanvul.locator('[data-signaal-terug="begrip_zonder_stap:b3"]').click();
  await aanvul.locator('[data-aanvul-signaal="begrip_zonder_stap"]').waitFor();
  assert.equal(verzoeken.at(-1).m, "DELETE");
  assert.equal(verzoeken.at(-1).query, "?sleutel=begrip_zonder_stap%3Ab3");

  // Naspelen (4a): de modus toont per stap de juridische kern met de begrippen en regels.
  await page.locator('[data-modus="naspelen"]').click();
  const nasp = page.locator("[data-naspelen=s1]");
  await nasp.waitFor();
  await nasp.locator("[data-naspeling-stand]").getByText("Nog niet nagespeeld.").waitFor();
  const stap1 = nasp.locator('[data-naspeel-stap="S01.1"]');
  await stap1.locator("[data-rechtsgevolgen]").getByRole("link", { name: "uitstel van betaling" }).waitFor();
  await stap1.locator('[data-naspeel-context] [data-naspeel-element="b1"]').getByText("geaccordeerd").waitFor();
  await stap1.locator('[data-naspeel-context] [data-naspeel-element="r1"]').waitFor();
  await nasp.locator('[data-naspeel-stap="S01.2"]').getByText("Geen begrip bij deze stap.").waitFor();
  assert.equal(await nasp.locator("[data-oordeel-invoer]").count(), 0, "oordelen pas na het beginnen");

  await nasp.locator("[data-naspelen-begin]").click();
  await stap1.locator("[data-oordeel-invoer]").waitFor();
  await nasp.locator("[data-naspeling-stand]").getByText("Naspelen loopt (revisie 2, nog 2 stappen open).").waitFor();
  await toetsToegankelijkheid(page, "scenario – naspelen", { binnen: "[data-naspelen]" });

  // Onduidelijk zonder reden kan niet; klopt niet met een reden; klopt.
  await stap1.locator('[data-oordeel-kies="onduidelijk"]').click();
  assert.equal(await stap1.locator("[data-oordeel-bewaar]").isDisabled(), true, "onduidelijk vraagt een reden");
  await stap1.locator('[data-oordeel-kies="klopt_niet"]').click();
  await stap1.locator("[data-oordeel-reden]").fill("Uitstel volgt op verzoek, niet ambtshalve.");
  await stap1.locator("[data-oordeel-bewaar]").click();
  await stap1.locator('[data-stap-oordeel="klopt_niet"]').waitFor();
  await stap1.getByText("Er staat een open punt aan deze stap.").waitFor();
  assert.deepEqual(verzoeken.at(-1).body, { stap_id: "st1", oordeel: "klopt_niet", reden: "Uitstel volgt op verzoek, niet ambtshalve." });
  const stap2 = nasp.locator('[data-naspeel-stap="S01.2"]');
  await stap2.locator('[data-oordeel-kies="klopt"]').click();
  await stap2.locator("[data-oordeel-bewaar]").click();
  await nasp.locator("[data-naspeling-stand]").getByText("Nagespeeld op revisie 2: 1 klopt, 1 klopt niet.").waitFor();
  assert.equal(await nasp.locator("[data-oordeel-invoer]").count(), 0, "een afgeronde naspeling is af");
  if (process.env.NASPELEN_SCREENSHOT) await page.screenshot({ path: `${process.env.NASPELEN_SCREENSHOT}/naspelen.png`, fullPage: true });

  // Een wijziging van het scenario: het signaal *opnieuw naspelen*, niet beslisbaar.
  await page.locator('[data-modus="scenario"]').click();
  const st2 = s1.locator('[data-scenario-stap="S01.2"]');
  await st2.getByRole("button", { name: "Stap S01.2 bewerken" }).click();
  await st2.locator("[data-stap-formulier]").getByRole("textbox", { name: /^Gebeurtenis/ }).fill("Uitstel schriftelijk gevraagd");
  await st2.locator("[data-stap-formulier]").getByRole("button", { name: "Opslaan" }).click();
  const opnieuw = aanvul.locator('[data-aanvul-signaal="opnieuw_naspelen"]');
  await opnieuw.getByText("Speel het opnieuw na.", { exact: false }).waitFor();
  assert.equal(await opnieuw.locator("[data-signaal-niet]").count(), 0, "opnieuw naspelen los je op door na te spelen");
  await page.locator('[data-modus="naspelen"]').click();
  await nasp.locator("[data-naspeling-stand]").getByText("Het scenario veranderde daarna: speel het opnieuw na.", { exact: false }).waitFor();
  await nasp.locator("[data-naspelen-begin]").getByText("Opnieuw naspelen").waitFor();

  // Smal scherm.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await page.locator("[data-scenario-inhoud=s1]").waitFor();
  await page.locator('[data-modus="naspelen"]').click();
  await page.locator("[data-naspelen=s1]").waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true, "geen zijwaartse scroll");
  if (process.env.NASPELEN_SCREENSHOT) await page.screenshot({ path: `${process.env.NASPELEN_SCREENSHOT}/naspelen-390.png`, fullPage: true });

  assert.deepEqual(errors, []);
  controleerOnbekend();
  console.log("Browser OK: aanvullen met de signalen van 3c (axe), hoort er niet in met een reden en terugnemen; de modus naspelen met per stap de juridische kern, begrippen en regels met status (axe); naspelen beginnen, onduidelijk vraagt een reden, klopt niet met een open punt, klopt, afgerond; een wijziging geeft opnieuw naspelen; smal scherm.");
} finally {
  await browser.close();
}
