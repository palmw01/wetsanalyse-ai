/** Browserregressie voor de juridische scenario's (G10b, plan methode-gaten fase 2b) en de praktijkvoorbeelden als lijst
 * (G7): de artefactkaart, de lijst, de tijdlijn van één scenario en het dossier, op de echte Next-UI met een gemockte
 * BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-scenarios.mjs`. Met `SCENARIOS_SCREENSHOT=<map>` maakt hij beelden van de tijdlijn.
 *
 * De mock gedraagt zich als de api (`api/app/scenario_store.py`): revisies, verwijzingen met `bestaat` en `label` bij het
 * lezen, `extra="forbid"` bij het schrijven (de werkplek stuurt niets wat de api zelf afleidt), een inhoudswijziging zet
 * een geaccordeerd scenario terug op concept, en 412 bij een oude revisie.
 *
 * Bewaakt:
 *  - de tab Artefacten heeft de kaart *Juridische scenario's* na het dossier, met de telling;
 *  - de lijst zet het happy scenario eerst en opent een scenario op zijn pagina;
 *  - de tijdlijn toont per stap S01.n, de toestand ervoor en erna (met *nog niet geanalyseerd*), het rechtsfeit, het
 *    rechtsgevolg met zijn grondslag (een relatie uit de catalogus) en *buiten het werkgebied* met de reden;
 *  - een stap bewerken houdt zijn id en stuurt geen afgeleide velden (`nr`, `stand`, `bestaat`, `label`);
 *  - een stap toevoegen, accorderen, en een 412 die de nieuwste stand laadt;
 *  - het dossier toont de praktijkvoorbeelden genummerd, en het formulier van het dossier stuurt de lijst met ids, niet het losse veld;
 *  - stap ↔ deelvraag (G10d): het signaalblok van 1e boven de stappen (met axe), een deelvraag koppelen bij de stap laat
 *    de signalen verdwijnen, losmaken brengt ze terug, en koppelen vanuit het signaalblok lost ze weer op; koppelen
 *    verandert de revisie van het scenario niet;
 *  - op 390 px schuift de pagina niet zijwaarts.
 */
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { sessieCookies } from "./sessie.mjs";
import { SCHIL, controleerOnbekend, onbekend } from "./nepApi.mjs";
import { toetsToegankelijkheid } from "./axe.mjs";

/** Paden die de werkplek hier aanroept en deze test bewust niet nabootst (`nepApi.mjs`); al het andere is een fout. */
const NIET_NAGEBOOTST = [
  /^GET \/api\/werkgebieden\/wg1\/kandidaten$/,
  /^GET \/api\/werkgebieden\/wg1\/bronselectie$/,
  /^GET \/api\/werkgebieden\/wg1\/thema-voorstel$/,
  /^GET \/api\/werkgebieden\/wg1\/werkvoorraad$/,
  /^GET \/api\/begrippen$/,
];

const base = process.env.TEST_URL || "http://localhost:3109";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
// Een eigen context: axe opent voor zijn eindberekening een tweede pagina, en dat mag niet in die van `browser.newPage()`.
const page = await (await browser.newContext({ viewport: { width: 1440, height: 1000 } })).newPage();
const errors = [], mutaties = [];
page.on("pageerror", (e) => errors.push(e.message));
await page.context().addCookies(await sessieCookies(base));
await page.addInitScript(() => localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true })));

const nu = "2026-12-07T10:00:00Z";
const voorbeelden = [{ id: "p1", tekst: "Sanne krijgt een aanslag en vraagt uitstel." }, { id: "p2", tekst: "Ahmed betaalt te laat." }];
const wg = {
  id: "wg1", naam: "Uitstel", status: "in_voorbereiding", revisie: 3, peildatum: null, aangemaakt_door: "t", aangemaakt: nu,
  gewijzigd: nu, analysevraag: "Wanneer krijgt iemand uitstel van betaling?", afbakening: "", aanleiding: "", context: "", doel: "",
  gebeurtenis: "uitstel", praktijkvoorbeeld: voorbeelden[0].tekst,
  praktijkvoorbeelden: voorbeelden.map((v, i) => ({ ...v, meest_gangbaar: i === 0 })), bronnen: [],
};
/** De deelvragen (G10d): d1 hangt nog nergens aan, d2 aan de stap buiten het werkgebied. */
const deelvragen = [
  { id: "d1", vraag: "Wanneer is de aanslag opgelegd?", volgorde: 0, status: "actief", herkomst: "analist", reden: "",
    aangemaakt_door: "t", aangemaakt: nu, bronnen: [], begrippen: [], soort: "direct", onderwerp: "", buiten_scenario: "" },
  { id: "d2", vraag: "Schorst bezwaar de betaling?", volgorde: 1, status: "actief", herkomst: "analist", reden: "",
    aangemaakt_door: "t", aangemaakt: nu, bronnen: [], begrippen: [], soort: "direct", onderwerp: "", buiten_scenario: "" },
];
/** Stap → deelvragen, zoals de koppeltabel van de api (soort `stap`). */
const koppel = { st2: ["d2"] };
const wgLees = () => ({ ...wg, scenarios: samenvatting(),
  deelvragen: deelvragen.map((d) => ({ ...d, stappen: Object.keys(koppel).filter((st) => koppel[st].includes(d.id)) })) });
const begrippen = { b1: "aanslag", b2: "uitstel van betaling" };

/** De opslag van de mock: wat de werkplek bewaart (zonder afgeleide velden). */
const opslag = {
  s1: { id: "s1", nr: 1, volgorde: 0, status: "concept", revisie: 1, herkomst: "jurist", besluit: null, inhoud: {
    naam: "Uitstel aangevraagd", praktijkvoorbeeld_id: "p1", happy: true, variant_van: "", afwijking: "",
    rechtssubject: { rol: "belastingschuldige", naam: "Sanne" }, toelichting: "",
    stappen: [
      { id: "st1", gebeurtenis: "Aanslag opgelegd", moment: "1 maart", soort: "gebeurtenis",
        rechtsfeit: { markering_id: "", begrip_id: "b1" }, toestand_voor: [],
        toestand_na: [{ tekst: "betalingsverplichting", verwijzing: null, bronnen: [] }],
        rechtsgevolgen: [{ effect: "ontstaat", rechtsbetrekking: { tekst: "", verwijzing: { soort: "begrip", id: "b2" }, bronnen: [] },
          grondslag: { relatie_id: "R0123456789abcdef" } }],
        bronnen: [], buiten_werkgebied: null, toelichting: "" },
      { id: "st2", gebeurtenis: "Bezwaar ingediend", moment: "", soort: "handeling", rechtsfeit: null, toestand_voor: [],
        toestand_na: [], rechtsgevolgen: [], bronnen: [], buiten_werkgebied: { reden: "Bezwaar valt onder de AWR." }, toelichting: "" },
    ] } },
  s2: { id: "s2", nr: 2, volgorde: 1, status: "concept", revisie: 1, herkomst: "lex", besluit: null, inhoud: {
    naam: "Uitstel geweigerd", praktijkvoorbeeld_id: "p2", happy: false, variant_van: "s1", afwijking: "De ontvanger weigert.",
    rechtssubject: { rol: "belastingschuldige", naam: "Ahmed" }, toelichting: "", stappen: [] } },
};

const sid = (nr) => `S${String(nr).padStart(2, "0")}`;
const betrekking = (b) => ({ ...b, stand: b.verwijzing ? "geanalyseerd" : "nog_niet_geanalyseerd",
  verwijzing: b.verwijzing && { ...b.verwijzing, bestaat: true, label: begrippen[b.verwijzing.id] ?? b.verwijzing.id } });
/** Zoals `scenario_store._scenario`: met S-ID, stapnummers en per verwijzing `bestaat` en `label`. */
function lees(s) {
  const id = sid(s.nr);
  return {
    id: s.id, werkgebied_id: "wg1", sid: id, nr: s.nr, volgorde: s.volgorde, status: s.status, revisie: s.revisie,
    naam: s.inhoud.naam, happy: s.inhoud.happy, variant_van_sid: s.inhoud.variant_van ? sid(opslag[s.inhoud.variant_van].nr) : "",
    besluit: s.besluit, herkomst: s.herkomst, aangemaakt_door: "t", aangemaakt: nu, gewijzigd: nu,
    inhoud: { ...s.inhoud, stappen: s.inhoud.stappen.map((st, n) => ({
      ...st, nr: `${id}.${n + 1}`, deelvragen: koppel[st.id] ?? [],
      rechtsfeit: st.rechtsfeit && { ...st.rechtsfeit, begrip_bestaat: !!st.rechtsfeit.begrip_id,
        begrip_label: begrippen[st.rechtsfeit.begrip_id] ?? "", markering_bestaat: false, markering_label: "" },
      toestand_voor: st.toestand_voor.map(betrekking), toestand_na: st.toestand_na.map(betrekking),
      rechtsgevolgen: st.rechtsgevolgen.map((g) => ({ ...g, rechtsbetrekking: betrekking(g.rechtsbetrekking),
        grondslag: g.grondslag && { ...g.grondslag, bestaat: true, label: "creëert" } })),
    })) },
  };
}
const lijst = () => Object.values(opslag).sort((a, b) => Number(b.inhoud.happy) - Number(a.inhoud.happy) || a.volgorde - b.volgorde).map(lees);
const samenvatting = () => ({ telling: { concept: lijst().filter((s) => s.status === "concept").length,
  geaccordeerd: lijst().filter((s) => s.status === "geaccordeerd").length }, afgekapt: 0,
  scenarios: lijst().map((s) => ({ id: s.id, sid: s.sid, naam: s.naam, happy: s.happy, status: s.status, variant_van: s.variant_van_sid,
    praktijkvoorbeeld_id: s.inhoud.praktijkvoorbeeld_id, rechtssubject: s.inhoud.rechtssubject.rol, stappen: s.inhoud.stappen.length,
    buiten_werkgebied: s.inhoud.stappen.filter((x) => x.buiten_werkgebied).length })) });

/** Zoals `scenario_controle.controle`: wat aan niets hangt, zonder de gemotiveerde uitzonderingen. */
function controle() {
  const stappen = Object.values(opslag).flatMap((s) => s.inhoud.stappen.map((st, n) => ({ s, st, n })));
  const gekoppeld = new Set(stappen.flatMap(({ st }) => koppel[st.id] ?? []));
  const zonderStap = deelvragen.filter((d) => !gekoppeld.has(d.id) && !d.buiten_scenario)
    .map((d) => ({ id: d.id, vraag: d.vraag, soort: d.soort, stap_verdwenen: false }));
  const zonderDeelvraag = stappen.filter(({ st }) => !(koppel[st.id] ?? []).length && !st.buiten_werkgebied)
    .map(({ s, st, n }) => ({ id: st.id, scenario_id: s.id, sid: sid(s.nr), nr: `${sid(s.nr)}.${n + 1}`, gebeurtenis: st.gebeurtenis }));
  const happy = Object.values(opslag).some((s) => s.inhoud.happy);
  return { deelvragen_zonder_stap: zonderStap, stappen_zonder_deelvraag: zonderDeelvraag,
    scenarios_zonder_happy: happy ? [] : Object.values(opslag).map((s) => ({ id: s.id, sid: sid(s.nr), naam: s.inhoud.naam })),
    in_orde: !zonderStap.length && !zonderDeelvraag.length && happy,
    telling: { deelvragen: deelvragen.length, stappen: stappen.length, scenarios: Object.keys(opslag).length,
      deelvragen_buiten_scenario: deelvragen.filter((d) => d.buiten_scenario).length,
      stappen_buiten_werkgebied: stappen.filter(({ st }) => st.buiten_werkgebied).length } };
}
const koppelingen = [];

/** Zoals `scenario_store.voorstel` (fase 5b), vereenvoudigd: zonder rechtsfeit-markering geen gevolgen; de toestand
 *  loopt door van de vorige stap. `overnemen` houdt een ingevuld veld en vult een leeg veld met het voorstel. */
function voorstel(s) {
  const l = lees(s);
  const VELDEN = ["toestand_voor", "toestand_na", "rechtsgevolgen"];
  let na = [];
  const stappen = l.inhoud.stappen.map((st) => {
    const toen = { toestand_voor: st.toestand_voor, toestand_na: st.toestand_na, rechtsgevolgen: st.rechtsgevolgen };
    const vs = { toestand_voor: na, toestand_na: na, rechtsgevolgen: [] };
    const overnemen = Object.fromEntries(VELDEN.map((v) => [v, toen[v].length ? toen[v] : vs[v]]));
    const over = VELDEN.some((v) => !toen[v].length && vs[v].length);
    na = st.toestand_na.length ? st.toestand_na : na;
    return { stap_id: st.id, nr: st.nr, gebeurtenis: st.gebeurtenis, toen, voorstel: vs, overnemen, verschillen: [],
      gaten: st.rechtsfeit?.markering_id ? [] : [{ code: "rechtsfeit_zonder_markering", reden: "Het rechtsfeit is geen markering." }],
      over_te_nemen: over };
  });
  return { scenario_id: s.id, sid: l.sid, revisie: s.revisie, status: s.status, stappen,
    telling: { stappen: stappen.length, met_voorstel: 0, met_gat: stappen.filter((x) => x.gaten.length).length,
      over_te_nemen: stappen.filter((x) => x.over_te_nemen).length } };
}

/** Wat de api met `extra="forbid"` weigert: een veld dat ze zelf afleidt. */
const AFGELEID = /"(nr|stand|bestaat|label|begrip_label|markering_label|begrip_bestaat|markering_bestaat|deelvragen)"/;
let botsing = false;

await page.route("**/api/**", async (route) => {
  const req = route.request(), url = new URL(req.url()), p = url.pathname, m = req.method();
  if (p.startsWith("/api/auth/")) return route.continue();
  if (p === "/api/werkgebieden" && m === "GET") return route.fulfill({ json: { werkgebieden: [wg] } });
  if (p === "/api/werkgebieden/wg1" && m === "GET") return route.fulfill({ json: wgLees() });
  if (p === "/api/werkgebieden/wg1" && m === "PATCH") {
    const body = req.postDataJSON();
    mutaties.push({ m, rest: "", body });
    assert.equal("praktijkvoorbeeld" in body && "praktijkvoorbeelden" in body, false, "nooit allebei (422)");
    wg.praktijkvoorbeelden = body.praktijkvoorbeelden.map((v, i) => ({ id: v.id ?? `p${i + 10}`, tekst: v.tekst, meest_gangbaar: i === 0 }));
    wg.praktijkvoorbeeld = wg.praktijkvoorbeelden[0]?.tekst ?? "";
    wg.revisie += 1;
    return route.fulfill({ json: wgLees() });
  }
  if (p === "/api/werkgebieden/wg1/begrippen") {
    return route.fulfill({ json: { kader_iri: "k", primair: {}, begrippen: Object.entries(begrippen).map(([id, naam]) => ({
      id, status: "concept", inhoud: { naam } })) } });
  }
  if (p === "/api/werkgebieden/wg1/scenarios" && m === "GET") return route.fulfill({ json: { scenarios: lijst() } });
  if (p === "/api/werkgebieden/wg1/scenarios/controle" && m === "GET") return route.fulfill({ json: controle() });
  const stapKoppel = p.match(/^\/api\/werkgebieden\/wg1\/scenarios\/(s\d)\/stappen\/([^/]+)\/deelvragen$/);
  if (stapKoppel && m === "POST") {
    // De lijst vervangt; alleen actieve deelvragen (422), geen revisie van het scenario.
    const body = req.postDataJSON();
    koppelingen.push({ scenario: stapKoppel[1], stap: stapKoppel[2], body });
    if (body.deelvragen.some((id) => !deelvragen.some((d) => d.id === id))) {
      return route.fulfill({ status: 422, json: { detail: { fout: "deelvraag_onbekend", melding: "Onbekende deelvraag." } } });
    }
    koppel[stapKoppel[2]] = body.deelvragen;
    const stap = lees(opslag[stapKoppel[1]]).inhoud.stappen.find((x) => x.id === stapKoppel[2]);
    return route.fulfill({ json: { stap_id: stap.id, nr: stap.nr, scenario_id: stapKoppel[1],
      deelvragen: body.deelvragen.map((id) => ({ id, vraag: deelvragen.find((d) => d.id === id).vraag })) } });
  }
  const een = p.match(/^\/api\/werkgebieden\/wg1\/scenarios\/(s\d)(?:\/(.+))?$/);
  if (een) {
    const s = opslag[een[1]], rest = een[2] ?? "";
    if (m === "GET" && !rest) return route.fulfill({ json: lees(s) });
    if (m === "GET" && rest === "voorstel") return route.fulfill({ json: voorstel(s) });
    if (m === "GET" && rest === "revisies") {
      return route.fulfill({ json: { revisies: [{ revisie: s.revisie, actie: "scenario-aangemaakt", detail: {}, status: s.status,
        inhoud: s.inhoud, actor: "t", tijdstip: nu }] } });
    }
    const body = req.postDataJSON();
    mutaties.push({ m, rest, body });
    if (botsing) {
      botsing = false;
      s.revisie += 1;
      return route.fulfill({ status: 412, json: { detail: { fout: "revisie_conflict", melding: "Het scenario is intussen gewijzigd." } } });
    }
    if (body.verwachte_revisie !== s.revisie) return route.fulfill({ status: 412, json: { detail: { fout: "revisie_conflict" } } });
    if (m === "PATCH" && !rest) {
      assert.doesNotMatch(JSON.stringify(body.inhoud), AFGELEID, "de werkplek stuurt niets wat de api afleidt");
      // Een nieuwe stap krijgt een id, een bestaande houdt het zijne.
      s.inhoud = { ...body.inhoud, stappen: body.inhoud.stappen.map((st, i) => ({ id: st.id ?? `nieuw${i}`, ...st })) };
      s.status = "concept";
    } else if (rest === "accorderen") {
      s.status = "geaccordeerd";
      s.besluit = { door: "browser-test", op: nu, reden: body.reden ?? "" };
    } else if (rest === "heropenen") s.status = "concept";
    else return onbekend(route);
    s.revisie += 1;
    return route.fulfill({ json: lees(s) });
  }
  if (p === "/api/gesprekken") return route.fulfill({ json: [] });
  if (p.includes("/verbruik")) return route.fulfill({ json: { actief: false, geblokkeerd: false } });
  return onbekend(route, { stil: [...SCHIL, ...NIET_NAGEBOOTST], leeg: {}, stilStatus: 404 });
});

try {
  // De kaart op de tab Artefacten, na het dossier.
  await page.goto(`${base}/werkgebieden/wg1/artefacten`);
  const kaart = page.locator('[data-artefact-kaart="scenarios"]');
  await kaart.waitFor();
  await kaart.getByText("2 scenario's").waitFor();
  await kaart.getByText("0 van 2 geaccordeerd").waitFor();
  const soorten = await page.locator("[data-artefact-kaart]").evaluateAll((els) => els.map((e) => e.getAttribute("data-artefact-kaart")));
  assert.deepEqual(soorten.slice(0, 2), ["dossier", "scenarios"], "de scenario's na het dossier");

  // De lijst: het happy scenario eerst; een rij opent het scenario.
  await kaart.click();
  await page.waitForURL("**/werkgebieden/wg1/artefacten/scenarios");
  const rijen = page.locator("[data-scenario-lijst] [data-scenario-rij]");
  await rijen.first().waitFor();
  assert.deepEqual(await rijen.evaluateAll((els) => els.map((e) => e.getAttribute("data-scenario-rij"))), ["S01", "S02"]);
  await page.locator("[data-scenario-rij=S02]").getByText("Variant van S01", { exact: false }).waitFor();
  await page.locator("[data-scenario-rij=S01] a").click();
  await page.waitForURL("**/werkgebieden/wg1/scenarios/s1");

  // De tijdlijn.
  const s1 = page.locator("[data-scenario-inhoud=s1]");
  await s1.waitFor();
  await page.getByRole("heading", { name: "S01 Uitstel aangevraagd", level: 1 }).waitFor();
  await s1.locator("[data-scenario-praktijkvoorbeeld]").getByText(voorbeelden[0].tekst).waitFor();
  const stap1 = s1.locator('[data-scenario-stap="S01.1"]');
  await stap1.getByRole("heading", { name: "S01.1 Aanslag opgelegd" }).waitFor();
  await stap1.getByRole("link", { name: "aanslag", exact: true }).waitFor();
  await stap1.locator("[data-rechtsgevolgen]").getByRole("link", { name: "uitstel van betaling" }).waitFor();
  await stap1.locator("[data-grondslag]").getByText("grondslag: relatie creëert").waitFor();
  await stap1.locator('[data-rechtsbetrekking="open"]').getByText("nog niet geanalyseerd").waitFor();
  await s1.locator('[data-scenario-stap="S01.2"] [data-scenario-buiten]').getByText("Bezwaar valt onder de AWR.", { exact: false }).waitFor();
  if (process.env.SCENARIOS_SCREENSHOT) await page.screenshot({ path: `${process.env.SCENARIOS_SCREENSHOT}/tijdlijn.png`, fullPage: true });

  // Stap ↔ deelvraag (G10d): het signaalblok noemt de stap zonder deelvraag en de deelvraag zonder gebeurtenis.
  const signalen = page.locator("[data-scenario-signalen]");
  await signalen.locator('[data-signaal="stap"][data-signaal-id="st1"]').waitFor();
  await signalen.locator('[data-signaal="deelvraag"][data-signaal-id="d1"]').getByText("zonder gebeurtenis").waitFor();
  await toetsToegankelijkheid(page, "scenario – signaalblok", { binnen: "[data-scenario-signalen]" });
  await s1.locator('[data-scenario-stap="S01.2"] [data-stap-deelvraag="d2"]').waitFor();
  const revisieVoor = opslag.s1.revisie;
  // Koppelen bij de stap: beide signalen zijn opgelost, het blok verdwijnt.
  await stap1.locator("select[data-stap-koppel=st1]").selectOption("d1");
  await stap1.locator('[data-stap-deelvraag="d1"]').waitFor();
  await signalen.waitFor({ state: "detached" });
  assert.deepEqual(koppelingen.at(-1), { scenario: "s1", stap: "st1", body: { deelvragen: ["d1"] } });
  assert.equal(opslag.s1.revisie, revisieVoor, "koppelen verandert de revisie van het scenario niet");
  // Losmaken: de signalen komen terug; koppelen vanuit het signaalblok lost ze weer op.
  await stap1.getByRole("button", { name: "Deelvraag 1 losmaken van stap S01.1" }).click();
  await signalen.locator('[data-signaal="stap"][data-signaal-id="st1"]').waitFor();
  assert.deepEqual(koppelingen.at(-1).body, { deelvragen: [] });
  await signalen.locator("select[data-signaal-koppel=st1]").selectOption("d1");
  await signalen.waitFor({ state: "detached" });
  await stap1.locator('[data-stap-deelvraag="d1"]').waitFor();
  if (process.env.SCENARIOS_SCREENSHOT) await page.screenshot({ path: `${process.env.SCENARIOS_SCREENSHOT}/gekoppeld.png`, fullPage: true });

  // Een stap bewerken: het id blijft, en er gaat niets mee wat de api afleidt (de mock toetst het).
  await stap1.getByRole("button", { name: "Stap S01.1 bewerken" }).click();
  const form = stap1.locator("[data-stap-formulier]");
  await form.getByRole("textbox", { name: /^Gebeurtenis/ }).fill("Aanslag inkomstenbelasting opgelegd");
  await form.getByRole("button", { name: "Opslaan" }).click();
  await stap1.getByRole("heading", { name: "S01.1 Aanslag inkomstenbelasting opgelegd" }).waitFor();
  const patch = mutaties.at(-1);
  assert.equal(patch.body.verwachte_revisie, revisieVoor);
  assert.deepEqual(patch.body.inhoud.stappen.map((s) => s.id), ["st1", "st2"]);
  assert.deepEqual(patch.body.inhoud.stappen[0].rechtsgevolgen[0], { effect: "ontstaat",
    rechtsbetrekking: { tekst: "", verwijzing: { soort: "begrip", id: "b2" }, bronnen: [] }, grondslag: { relatie_id: "R0123456789abcdef" } });

  // Een stap toevoegen: zonder id, met een rechtsgevolg in vrije tekst.
  await s1.locator("[data-scenario-stap-erbij]").click();
  const nieuw = s1.locator("[data-scenario-nieuwe-stap]");
  await nieuw.getByRole("textbox", { name: /^Gebeurtenis/ }).fill("Uitstel verleend");
  await nieuw.getByRole("button", { name: "Nog een rechtsgevolg" }).click();
  await nieuw.getByLabel("Rechtsgevolg 1", { exact: true }).fill("uitstel");
  await nieuw.getByRole("button", { name: "Toevoegen" }).click();
  await s1.locator('[data-scenario-stap="S01.3"]').getByRole("heading", { name: "S01.3 Uitstel verleend" }).waitFor();
  const toegevoegd = mutaties.at(-1).body.inhoud.stappen[2];
  assert.equal("id" in toegevoegd, false, "een nieuwe stap heeft nog geen id");
  assert.deepEqual(toegevoegd.rechtsgevolgen, [{ effect: "ontstaat", rechtsbetrekking: { tekst: "uitstel", verwijzing: null, bronnen: [] }, grondslag: null }]);

  // Accorderen, en een 412 die de nieuwste stand laadt.
  await s1.locator("[data-scenario-accorderen]").click();
  await page.locator('[data-scenario-inhoud=s1][data-scenario-status="geaccordeerd"]').waitFor();
  botsing = true;
  const voor = mutaties.length;
  await s1.locator("[data-scenario-heropenen]").click();
  await page.locator("[data-scenario-melding]").getByText("Iemand anders wijzigde dit scenario net", { exact: false }).waitFor();
  assert.equal(mutaties.length, voor + 1, "de handeling gaat niet stil opnieuw");
  await s1.locator("[data-scenario-heropenen]").click();
  await page.locator('[data-scenario-inhoud=s1][data-scenario-status="concept"]').waitFor();

  // Voorstel uit de analyse (fase 5b): Overnemen vult alleen het lege veld, via de gewone PATCH met de revisie, en er
  // gaat niets mee wat de api afleidt (de mock toetst het).
  const vs = page.locator("[data-scenario-voorstel]");
  await vs.locator('[data-voorstel-stap="S01.2"]').waitFor();
  await toetsToegankelijkheid(page, "scenario – voorstel uit de analyse", { binnen: "[data-scenario-voorstel]" });
  const revisieOver = opslag.s1.revisie;
  await vs.locator('[data-voorstel-overnemen="st2"]').click();
  await vs.locator('[data-voorstel-overnemen="st2"]').waitFor({ state: "detached" });
  const over = mutaties.at(-1);
  assert.equal(over.body.verwachte_revisie, revisieOver);
  assert.deepEqual(over.body.inhoud.stappen[1].toestand_voor, [{ tekst: "betalingsverplichting", verwijzing: null, bronnen: [] }]);
  assert.deepEqual(over.body.inhoud.stappen[0].toestand_na, [{ tekst: "betalingsverplichting", verwijzing: null, bronnen: [] }]);

  // Het dossier: de praktijkvoorbeelden genummerd; bewerken stuurt de lijst met ids.
  await page.goto(`${base}/werkgebieden/wg1/artefacten/dossier`);
  const veld = page.locator("[data-dossier-veld=praktijkvoorbeeld] [data-praktijkvoorbeelden]");
  await veld.getByText("(meest gangbaar)", { exact: false }).waitFor();
  assert.equal(await veld.locator("li").count(), 2);
  await page.goto(`${base}/werkgebieden/wg1/artefacten/dossier?bewerk=1`);
  const invoer = page.locator("[data-praktijkvoorbeelden-invoer]");
  await invoer.getByLabel("Praktijkvoorbeeld 2", { exact: true }).waitFor();
  await invoer.getByRole("button", { name: "Praktijkvoorbeeld 2 eerder" }).click();
  await invoer.getByRole("button", { name: "Nog een voorbeeld" }).click();
  await invoer.getByLabel("Praktijkvoorbeeld 3", { exact: true }).fill("Een bedrijf vraagt uitstel tijdens surseance.");
  await page.locator("[data-gegevens-formulier]").getByRole("button", { name: "Opslaan" }).click();
  await page.locator("[data-dossier-veld=praktijkvoorbeeld] [data-praktijkvoorbeelden] li").nth(2).waitFor();
  assert.deepEqual(mutaties.at(-1).body.praktijkvoorbeelden, [{ id: "p2", tekst: voorbeelden[1].tekst },
    { id: "p1", tekst: voorbeelden[0].tekst }, { tekst: "Een bedrijf vraagt uitstel tijdens surseance." }]);

  // Smal scherm.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${base}/werkgebieden/wg1/scenarios/s1`);
  await page.locator("[data-scenario-inhoud=s1]").waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true, "geen zijwaartse scroll");
  if (process.env.SCENARIOS_SCREENSHOT) await page.screenshot({ path: `${process.env.SCENARIOS_SCREENSHOT}/tijdlijn-390.png`, fullPage: true });

  assert.deepEqual(errors, []);
  controleerOnbekend();
  console.log("Browser OK: kaart Juridische scenario's na het dossier; de lijst met het happy scenario eerst; de tijdlijn met stapnummers, toestanden, rechtsfeit, rechtsgevolg met grondslag en buiten het werkgebied; stap ↔ deelvraag met het signaalblok van 1e (axe), koppelen, losmaken en koppelen vanuit het signaal; stap bewerken zonder afgeleide velden, stap toevoegen, accorderen, 412 en heropenen; voorstel uit de analyse (axe) met Overnemen per stap via de PATCH; praktijkvoorbeelden als lijst in het dossier; smal scherm.");
} finally {
  await browser.close();
}
