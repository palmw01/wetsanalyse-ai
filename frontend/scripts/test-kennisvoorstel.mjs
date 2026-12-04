/** Browserregressie voor de terugkoppeling van de contenttoets naar de kennisbank (plan
 * docs/architectuur/plan-contenttoets-bronnen.md, T1–T2), op de echte Next-UI met een gemockte BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-kennisvoorstel.mjs` (met `KENNISVOORSTEL_SCREENSHOT=<map>` beelden).
 *
 * Bewaakt:
 *  - bij een bevinding *niet in de bron* staat *Behouden op beleid* (met de proefvlag documenten), en niet bij een andere;
 *  - het formulier: drie soorten bron, de eisen, de vrijgave; een document dat al in Lex staat met de gegevens voor de
 *    kennisbank; indienen stuurt de herkomst (gesprek, run, bevinding) en de bron;
 *  - daarna staat de stand van het voorstel bij de bevinding, ligt eens/oneens vast, en kan het voorstel terug;
 *  - *Mijn voorstellen* in het instellingenvenster;
 *  - Beheer › Kennisbank › Voorstellen: de herkomst, het document lezen na de vrijgave, en afwijzen met een reden.
 */
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { chromium } from "playwright";
import { sessieCookies } from "./sessie.mjs";
import { SCHIL, controleerOnbekend, onbekend, sse } from "./nepApi.mjs";

const base = process.env.TEST_URL || "http://localhost:3109";
const shots = process.env.KENNISVOORSTEL_SCREENSHOT || "";
if (shots) mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
const errors = [];

const CONTENT = "U kunt online een betalingsregeling aanvragen. Uw belastingschuld is niet hoger dan € 90.000.";
const plek = (s) => { const b = [...CONTENT].length - [...CONTENT.slice(CONTENT.indexOf(s))].length; return { begin: b, eind: b + [...s].length }; };
const VP = { iri: "urn:bwb:BWBR0024096:x", label: "Artikel 25.3a.1", jci: "", regeling: "Leidraad Invordering 2008" };
const RAPPORT = {
  soort: "contenttoets", door: "lex", content: CONTENT, peildatum: "2026-12-04", getoetst_tegen: ["Leidraad Invordering 2008"],
  voor_redacteur: [], niet_getoetst: [], ontbreekt: [],
  bevindingen: [
    { nr: 1, citaat: "online een betalingsregeling aanvragen", ...plek("online een betalingsregeling aanvragen"), oordeel: "juist",
      criterium: "", bronnen: [{ tekst: "Een verzoek om een betalingsregeling", vindplaats: VP }], toelichting: "", twijfel: "", voorstel: "" },
    { nr: 2, citaat: "niet hoger dan € 90.000", ...plek("niet hoger dan € 90.000"), oordeel: "niet_in_de_bron", criterium: "",
      bronnen: [], toelichting: "Gezocht in de Leidraad.", twijfel: "", voorstel: "Waar komt € 90.000 vandaan?" },
  ],
};
const STROOM = [{ type: "antwoord", antwoord: { sjabloon: "contenttoets", versie: 1, doelen: [VP], blokken: [
  { soort: "toelichting", door: "lex", kop: "Kort antwoord", tekst: "Getoetst tegen de Leidraad." }, RAPPORT] } },
{ type: "token", content: "Het rapport." }, { type: "grounding", grounded: true, cited: 1, unsupported: [], niet_letterlijk: [], niveau: "gegrond" },
{ type: "opgeslagen", run_id: "r1" }, { type: "done" }];

const DOC = { id: "d1", eigenaar: "browser-test", scope: "gebruiker", werkgebied_id: null, titel: "Werkinstructie betalingsregeling",
  bestandsnaam: "werkinstructie.pdf", grootte: 2048, paginas: 5, eenheid: "pagina", tokens_geschat: 900, status: "klaar",
  weigerreden: null, geupload_op: "2026-12-01T10:00:00Z", laatst_gebruikt_op: null, verloopt_op: null, verwijderd_op: null,
  verwijderd_door: null, beelden: null, gesprekken: [], kennisbank: null };

function voorstelVan(body, door = "browser-test") {
  const b = body.bron;
  const document = b.soort === "document";
  return {
    id: "v1", bronsoort: b.soort, status: "ingediend", titel: document ? (b.titel || DOC.titel) : b.citeertitel,
    gegevens: document ? { document_id: b.document_id, eenheid: "pagina", paginas: 5,
      kennis: { soort: b.kennissoort, versie: b.versie, datum: b.datum, geldig_tot: b.geldig_tot ?? "", vaststeller: b.vaststeller } } : {},
    besluit: null, ingediend_door: door, ingediend_op: "2026-12-04T10:00:00Z", bijgewerkt_op: "2026-12-04T10:00:00Z",
    indieners: [door], aantal_toetsen: 1,
    herkomst: [{ ...body.herkomst, citaat: "niet hoger dan € 90.000", oordeel: "niet_in_de_bron", peildatum: "2026-12-04",
      toelichting: body.toelichting, door, op: "2026-12-04T10:00:00Z", passage: document ? { pagina: b.pagina, tekst: b.passage } : null }],
  };
}

async function open({ role = "analist" } = {}) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await context.addCookies(await sessieCookies(base, { role }));
  await context.addInitScript(() => localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true })));
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  const st = { voorstellen: [], besluiten: [], ingediend: [], beheer: [], terug: 0, besloten: [], kennisbank: [], herbeoordeeld: 0 };
  await page.route("**/api/**", async (route) => {
    const req = route.request(), url = new URL(req.url()), p = url.pathname, m = req.method();
    if (p.startsWith("/api/auth/")) return route.continue();
    const body = m === "GET" ? null : req.postDataJSON?.() ?? null;
    if (p === "/api/documenten/stand") return route.fulfill({ json: { aan: true, formaten: ["application/pdf"], beleid: null } });
    if (p === "/api/documenten" && m === "GET") return route.fulfill({ json: [DOC] });
    if (p === "/api/gesprekken" && m === "POST") return route.fulfill({ status: 201, json: { id: "g9", titel: "", berichten: [] } });
    if (p === "/api/gesprekken") return route.fulfill({ json: [] });
    if (p === "/api/gesprekken/g9") return route.fulfill({ json: { id: "g9", titel: "Contenttoets", berichten: [] } });
    if (p.endsWith("/berichten") && m === "POST") return route.fulfill({ status: 201, json: { id: 1 } });
    if (p === "/api/gesprekken/g9/runs/r1/toetsbesluiten") return route.fulfill({ json: st.besluiten });
    if (p === "/api/kennisvoorstellen" && m === "POST") {
      st.ingediend.push(body);
      const v = voorstelVan(body);
      st.voorstellen = [v];
      st.besluiten = [{ nr: body.herkomst.nr, oordeel: "behouden", voorstel: null, tekst: "", reden: "", door: "browser-test", op: "", voorstel_id: v.id }];
      return route.fulfill({ status: 201, json: v });
    }
    if (p === "/api/kennisvoorstellen") return route.fulfill({ json: st.voorstellen });
    if (p === "/api/kennisvoorstellen/v1/terugtrekken") {
      st.terug++;
      st.voorstellen = [];
      st.besluiten = [];
      return route.fulfill({ json: { ...voorstelVan(st.ingediend.at(-1)), status: "teruggetrokken", herkomst: [] } });
    }
    if (p === "/api/admin/kennisvoorstellen") return route.fulfill({ json: st.beheer });
    if (p === "/api/admin/kennisvoorstellen/v7/paginas") {
      return route.fulfill({ json: { document: { id: "d1" }, paginas: [{ nummer: Number(url.searchParams.get("van")), tekst: `Het online verzoek kan tot € 90.000 (pagina ${url.searchParams.get("van")}).` }] } });
    }
    const besluitPad = /^\/api\/admin\/kennisvoorstellen\/(v\d+)\/besluit$/.exec(p);
    if (besluitPad) {
      const id = besluitPad[1];
      st.besloten.push({ id, ...body });
      const status = body.besluit === "aanvulling" ? "aanvulling_gevraagd" : body.besluit;
      st.beheer = st.beheer.map((v) => v.id !== id ? v : { ...v, status, besluit: { besluit: body.besluit, reden: body.reden ?? "",
        door: "browser-test", op: "2026-12-05T09:00:00Z", ...(body.besluit === "opgenomen" ? { waar: "kennisbank", kennisbank_id: "kb9" } : {}) } });
      if (body.besluit === "opgenomen") st.kennisbank = [...st.kennisbank, { ...DOC, id: "kb9", eigenaar: "@kennisbank", scope: "platform", titel: body.titel,
        kennisbank: { versie: body.versie, datum: body.datum, geldig_tot: null, soort: body.kennissoort, vervangt: null, vervangen_door: null,
          geupload_door: "browser-test", ingetrokken_op: null, ingetrokken_door: null, intrekreden: null, voorstel_id: id } }];
      return route.fulfill({ json: st.beheer.find((v) => v.id === id) });
    }
    if (p === "/api/admin/kennisbank" || p === "/api/kennisbank") return route.fulfill({ json: st.kennisbank });
    if (p === "/api/admin/kennisbank/kb1/herbeoordeeld") {
      st.herbeoordeeld++;
      st.kennisbank = st.kennisbank.map((d) => d.id !== "kb1" ? d : { ...d, kennisbank: { ...d.kennisbank, herbeoordelen_op: "2027-12-05" } });
      return route.fulfill({ json: st.kennisbank.find((d) => d.id === "kb1") });
    }
    // De schil van een beheerder: het aantal aanvragen en de ongelezen feedback (zoals in test-documenten.mjs).
    if (p.endsWith("/ongelezen-aantal")) return route.fulfill({ json: { aantal: 0 } });
    if (p === "/api/admin/registraties") return route.fulfill({ json: [] });
    if (p === "/api/annotatie/run" && m === "POST") return route.fulfill({ status: 201, json: { run_id: "r1", conversation_id: body.conversation_id, status: "loopt" } });
    if (p === "/api/annotatie/run") return route.fulfill({ json: null });
    if (p === "/api/annotatie/run/r1/events") return route.fulfill({ contentType: "text/event-stream", body: sse(STROOM) });
    if (p === "/api/plugins") return route.fulfill({ json: { aan: ["contenttoets"], plugins: [{ naam: "contenttoets",
      label: "Contenttoets", beschrijving: "Toetst content.", commando: "contenttoets" }] } });
    if (p.includes("/verbruik")) return route.fulfill({ json: { actief: false, geblokkeerd: false } });
    if (p.endsWith("/capabilities")) return route.fulfill({ json: { samenhang: false } });
    return onbekend(route, { stil: [...SCHIL, /^GET \/api\/annotatie\/v2\/(weergave|bepaling)$/], leeg: { detail: "Niet in deze test." }, stilStatus: 404 });
  });
  return { context, page, st };
}

try {
  // --- De redacteur: behouden op beleid en de bron voorstellen ---
  {
    const { context, page, st } = await open();
    await page.goto(`${base}/workbench`);
    const veld = page.locator('[data-tour="invoer"] textarea');
    await veld.fill(`/contenttoets ${CONTENT}`);
    await veld.press("Enter");
    const chip = page.locator("[data-contenttoets-chip]");
    await chip.waitFor();
    await chip.click();
    const paneel = page.locator("[data-contenttoets-paneel]");
    await paneel.waitFor();
    const b2 = paneel.locator('[data-toets-beoordeling="2"]');
    await b2.locator('[data-toets-oordeel="behouden"]').waitFor();
    assert.equal(await paneel.locator('[data-toets-beoordeling="1"] [data-toets-oordeel="behouden"]').count(), 0,
      "alleen bij niet in de bron");
    await b2.locator('[data-toets-oordeel="behouden"]').click();
    const form = b2.locator("[data-behouden-formulier]");
    await form.waitFor();
    assert.equal(await form.locator("[data-behouden-keuze]").count(), 3);
    assert.equal(await form.locator("[data-behouden-indienen]").isDisabled(), true, "zonder vrijgave geen indienen");
    await form.locator('[data-behouden-keuze="bestaand"]').check();
    await form.locator("[data-behouden-document]").selectOption("d1");
    await form.locator("[data-behouden-pagina]").fill("4");
    await form.locator("[data-behouden-vaststeller]").fill("MT Invordering");
    await form.locator("[data-behouden-versie]").fill("3");
    await form.locator("[data-behouden-datum]").fill("2026-03-12");
    await form.locator("[data-behouden-passage]").fill("Het online verzoek kan tot € 90.000.");
    await form.locator("[data-behouden-toelichting]").fill("Grens van het online formulier.");
    await form.locator("[data-behouden-vrijgave]").check();
    if (shots) { await form.scrollIntoViewIfNeeded(); await page.screenshot({ path: `${shots}/kennisvoorstel-formulier-1440.png` }); }
    await form.locator("[data-behouden-indienen]").click();
    await b2.locator('[data-voorstel-stand="ingediend"]').waitFor();
    assert.deepEqual(st.ingediend[0].herkomst, { gesprek_id: "g9", run_id: "r1", nr: 2 });
    assert.deepEqual(st.ingediend[0].bron, { soort: "document", document_id: "d1", pagina: 4, passage: "Het online verzoek kan tot € 90.000.",
      titel: "", kennissoort: "beleid", versie: "3", datum: "2026-03-12", vaststeller: "MT Invordering" });
    assert.equal(st.ingediend[0].vrijgave, true);
    assert.equal(await b2.locator('[data-toets-oordeel="eens"]').isDisabled(), true, "eens ligt vast zolang het voorstel open is");
    if (shots) { await b2.scrollIntoViewIfNeeded(); await page.screenshot({ path: `${shots}/kennisvoorstel-ingediend-1440.png` }); }
    await b2.locator("[data-voorstel-terugtrekken]").click();
    await b2.locator("[data-voorstel-stand]").waitFor({ state: "detached" });
    assert.equal(st.terug, 1);
    assert.equal(await b2.locator('[data-toets-oordeel="eens"]').isDisabled(), false);

    // Na opname (T5): de stand zegt het, en *Opnieuw toetsen* zet een nieuwe toets klaar in het invoerveld.
    st.voorstellen = [{ ...voorstelVan(st.ingediend[0]), status: "opgenomen",
      besluit: { besluit: "opgenomen", waar: "kennisbank", kennisbank_id: "kb9", reden: "", door: "beheer", op: "2026-12-05T09:00:00Z" } }];
    st.besluiten = [{ nr: 2, oordeel: "behouden", voorstel: null, tekst: "", reden: "", door: "browser-test", op: "", voorstel_id: "v1" }];
    await page.locator('[data-context-paneel="contenttoets"]').getByRole("button", { name: "Sluiten", exact: true }).click();
    await paneel.waitFor({ state: "detached" });
    await chip.click();
    await b2.locator('[data-voorstel-stand="opgenomen"]').waitFor();
    assert.match(await b2.locator("[data-voorstel-stand]").innerText(), /opgenomen in de kennisbank/);
    await b2.locator("[data-voorstel-opnieuw]").click();
    assert.equal(await veld.inputValue(), `/contenttoets ${CONTENT}`);
    if (shots) await page.screenshot({ path: `${shots}/kennisvoorstel-opnieuw-1440.png` });

    // Mijn voorstellen, in het instellingenvenster.
    st.voorstellen = [voorstelVan(st.ingediend[0])];
    await page.goto(`${base}/workbench?instellingen=kennisbank`);
    const mijn = page.locator("[data-mijn-voorstellen]");
    await mijn.locator('[data-mijn-voorstel="v1"]').waitFor();
    assert.match(await mijn.innerText(), /Werkinstructie betalingsregeling[\s\S]*Ingediend[\s\S]*vastgesteld door MT Invordering/);
    if (shots) await page.screenshot({ path: `${shots}/kennisvoorstel-mijn-1440.png` });
    await context.close();
  }

  // --- De beheerder: lezen na de vrijgave, en afwijzen met een reden ---
  {
    const { context, page, st } = await open({ role: "beheerder" });
    st.beheer = [{ ...voorstelVan({ herkomst: { gesprek_id: "g1", run_id: "r1", nr: 2 }, toelichting: "Grens van het formulier.",
      bron: { soort: "document", document_id: "d1", pagina: 4, passage: "tot € 90.000", titel: "", kennissoort: "beleid", versie: "3",
        datum: "2026-03-12", vaststeller: "MT Invordering" } }, "jurist-b"), id: "v7" },
    { ...voorstelVan({ herkomst: { gesprek_id: "g2", run_id: "r1", nr: 1 }, toelichting: "",
      bron: { soort: "document", document_id: "d2", pagina: 1, passage: "", titel: "Beleidsregel kwijtschelding", kennissoort: "beleid",
        versie: "2", datum: "2026-01-01", vaststeller: "DG Belastingdienst" } }, "jurist-c"), id: "v8" }];
    // Een stuk dat opnieuw bekeken moet worden (T5, P7).
    st.kennisbank = [{ ...DOC, id: "kb1", eigenaar: "@kennisbank", scope: "platform", titel: "Werkinstructie kwijtschelding",
      kennisbank: { versie: "2", datum: "2025-11-01", geldig_tot: null, soort: "beleid", vervangt: null, vervangen_door: null,
        geupload_door: "beheer", ingetrokken_op: null, ingetrokken_door: null, intrekreden: null, eigenaar: "Kennisgroep Invordering",
        herbeoordelen_op: "2026-11-01" } }];
    await page.goto(`${base}/workbench?instellingen=kennisbankbeheer`);
    const beheer = page.locator("[data-kennisvoorstellen-beheer]");
    const rij = beheer.locator('[data-kennisvoorstel="v7"]');
    await rij.waitFor();
    assert.match(await rij.innerText(), /voorgesteld door jurist-b[\s\S]*vastgesteld door MT Invordering/);
    await rij.locator("[data-kennisvoorstel-document] summary").click();
    await rij.getByText("Het online verzoek kan tot € 90.000 (pagina 4).").waitFor();
    if (shots) { await rij.scrollIntoViewIfNeeded(); await page.screenshot({ path: `${shots}/kennisvoorstel-beheer-1440.png` }); }
    await rij.locator("[data-kennisvoorstel-afwijzen]").click();
    await rij.locator("[data-reden]").fill("Een e-mail is geen vastgesteld beleid.");
    await rij.locator("[data-kennisvoorstel-wijs-af]").click();
    for (let i = 0; i < 50 && !st.besloten.length; i++) await page.waitForTimeout(50);
    assert.deepEqual(st.besloten[0], { id: "v7", besluit: "afgewezen", reden: "Een e-mail is geen vastgesteld beleid." });

    // Van voorstel tot opname (T3): een kopie in de kennisbank, met de gegevens uit het voorstel.
    const v8 = beheer.locator('[data-kennisvoorstel="v8"]');
    await v8.locator("[data-kennisvoorstel-opnemen]").click();
    const opnemen = v8.locator("[data-kennisvoorstel-opnemen-formulier]");
    assert.equal(await opnemen.locator("[data-opnemen-versie]").inputValue(), "2");
    if (shots) { await opnemen.scrollIntoViewIfNeeded(); await page.screenshot({ path: `${shots}/kennisvoorstel-opnemen-1440.png` }); }
    await opnemen.locator("[data-kennisvoorstel-neem-op]").click();
    for (let i = 0; i < 50 && st.besloten.length < 2; i++) await page.waitForTimeout(50);
    assert.deepEqual(st.besloten[1], { id: "v8", besluit: "opgenomen", titel: "Beleidsregel kwijtschelding", kennissoort: "beleid",
      versie: "2", datum: "2026-01-01", reden: "" });
    // De kopie staat in de kennisbank, met de herkomst.
    await page.locator('[data-kennisbank-stuk="kb9"]').waitFor();

    // Herbeoordelen (T5): het filter, het label en de knop.
    const kb1 = page.locator('[data-kennisbank-stuk="kb1"]');
    assert.match(await kb1.innerText(), /Herbeoordelen[\s\S]*eigenaar: Kennisgroep Invordering/);
    await page.locator('[data-kennisbank-filter="herbeoordelen"]').click();
    assert.equal(await page.locator("[data-kennisbank-stuk]").count(), 1);
    if (shots) { await kb1.scrollIntoViewIfNeeded(); await page.screenshot({ path: `${shots}/kennisbank-herbeoordelen-1440.png` }); }
    await kb1.locator("[data-kennisbank-herbeoordeeld]").click();
    for (let i = 0; i < 50 && !st.herbeoordeeld; i++) await page.waitForTimeout(50);
    assert.equal(st.herbeoordeeld, 1);
    await page.locator('[data-kennisbank-filter="alle"]').click();
    assert.match(await page.locator('[data-kennisbank-stuk="kb9"]').innerText(), /uit een voorstel bij de contenttoets/);
    await context.close();
  }

  controleerOnbekend();
  assert.deepEqual(errors, []);
  console.log("OK kennisvoorstel");
} finally {
  await browser.close();
}
