/** Browserregressie voor eigen documenten (ADR-019, fase 3) op de echte Next-UI met een gemockte BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-documenten.mjs`.
 *
 * Bewaakt:
 *  - zonder de proefvlag (`stand.aan: false`) geen paperclip en geen tab *Mijn documenten*;
 *  - de paperclip: eerst het akkoord met de melding (D8), dan de upload als kale body met `Content-Type: application/pdf`,
 *    de chip loopt van *Controleren* naar *Klaar* en het document hangt aan het gesprek (`PUT …/gesprekken/g1`);
 *  - een weigering van de api staat met haar reden op de chip; de toets vooraf weigert een ander type zonder upload;
 *  - slepen op het gesprek toont de dropzone, en loslaten voegt het bestand toe;
 *  - ✕ op een chip haalt het document uit het gesprek (`DELETE …/gesprekken/g1`);
 *  - de bron `doc:<id>:p3` staat in de groep *Eigen documenten* van de bronnenlijst, en opent naast het gesprek op
 *    pagina 3 van het origineel (pdf.js), met de passage gemarkeerd op de offsets;
 *  - *Mijn documenten*: status, grootte, pagina's, de gesprekken, en verwijderen met een bevestiging;
 *  - delen in een werkgebied (fase 5, 5e): de tab *Documenten* van het werkgebied met de melding "iedere gebruiker van
 *    Lex kan dit document lezen", uploaden met `werkgebied_id`, *Maak privé* alleen bij een eigen document; en in een
 *    gesprek in een werkgebied de keuze privé of het werkgebied; een privé-document achteraf delen, vanuit *Mijn
 *    documenten* (kies het werkgebied) en vanuit de tab (kies het document);
 *  - de beheertab *Documenten*: de som per eigenaar, verwijderen met een verplichte reden, alles van een gebruiker, de
 *    limieten en de audit (met `DOCUMENTEN_SCREENSHOT=<map>` beelden van het paneel en de beheertab).
 */
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { sessieCookies } from "./sessie.mjs";
import { SCHIL, controleerOnbekend, onbekend } from "./nepApi.mjs";

const base = process.env.TEST_URL || "http://localhost:3109";
const shots = process.env.DOCUMENTEN_SCREENSHOT || "";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
const errors = [];

const ID = "0b9e2c1a-3f4d-4e5f-8a9b-0c1d2e3f4a5b";
const NIEUW = "1c2d3e4f-5a6b-4c7d-8e9f-0a1b2c3d4e5f";
const BELEID = { max_mb: 20, max_paginas: 300, max_per_gesprek: 10, max_per_gebruiker: 50, max_mb_per_gebruiker: 500, bewaardagen: 90, max_kennisbank: 200, max_mb_kennisbank: 2000 };
const PAGINAS = ["Inleiding van de notitie.", "Achtergrond en aanleiding.", "De invorderingstermijn is zes weken na dagtekening.",
  "Uitvoering.", "Slot."];
const PASSAGE = "invorderingstermijn is zes weken";
const START = PAGINAS[2].indexOf(PASSAGE);
// Een Markdown-memo in blokken (fase 4, 4c): een kop, twee alinea's, een lijstitem en een tabel.
const MEMO = "2d3e4f5a-6b7c-4d8e-9f0a-1b2c3d4e5f6a";
const BLOKKEN = [["kop", "Memo uitstel"], ["alinea", "Het project heeft de codenaam IJsvogel-5823."],
  ["alinea", "De termijn is zes weken."], ["lijst", "eerste voorwaarde"], ["tabel", "termijn | weken\nuitstel | 6"]];
const BLOKPASSAGE = "codenaam IJsvogel-5823";
const BLOKSTART = BLOKKEN[1][1].indexOf(BLOKPASSAGE);

/** Een kleine, geldige PDF met één regel tekst per pagina (Helvetica), met een kloppende xref: pdf.js tekent hem. */
function maakPdf(paginas) {
  const objecten = [];
  const kids = paginas.map((_, i) => `${4 + i * 2} 0 R`).join(" ");
  objecten[1] = "<< /Type /Catalog /Pages 2 0 R >>";
  objecten[2] = `<< /Type /Pages /Kids [${kids}] /Count ${paginas.length} >>`;
  objecten[3] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>";
  paginas.forEach((tekst, i) => {
    const inhoud = `BT /F1 14 Tf 40 760 Td (${tekst.replace(/[()\\]/g, "\\$&")}) Tj ET`;
    objecten[4 + i * 2] = `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents ${5 + i * 2} 0 R >>`;
    objecten[5 + i * 2] = `<< /Length ${inhoud.length} >>\nstream\n${inhoud}\nendstream`;
  });
  let pdf = "%PDF-1.4\n";
  const plek = [];
  for (let n = 1; n < objecten.length; n++) {
    plek[n] = pdf.length;
    pdf += `${n} 0 obj\n${objecten[n]}\nendobj\n`;
  }
  const xref = pdf.length;
  pdf += `xref\n0 ${objecten.length}\n0000000000 65535 f \n`;
  for (let n = 1; n < objecten.length; n++) pdf += `${String(plek[n]).padStart(10, "0")} 00000 n \n`;
  pdf += `trailer\n<< /Size ${objecten.length} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(pdf, "latin1");
}
const PDF = maakPdf(PAGINAS);

const docVan = (over = {}) => ({
  id: ID, scope: "gebruiker", eigenaar: "browser-test", titel: "Beleidsnotitie invordering", bestandsnaam: "notitie.pdf",
  mimetype: "application/pdf", grootte: 2_400_000, sha256: "x", paginas: 5, tokens_geschat: 400, status: "klaar", weigerreden: null,
  extractor_versie: "1", virusscan: "overgeslagen", geupload_op: "2026-12-01T10:00:00Z", bijgewerkt_op: "2026-12-01T10:00:00Z",
  laatst_gebruikt_op: "2026-12-01T11:00:00Z", verloopt_op: "2027-03-01T11:00:00Z", verwijderd_op: null, verwijderd_door: null,
  gesprekken: ["g1"], in_gebruik: 1, ...over,
});
const leeg = { denk: "", bronnen: [], annotatie_slug: "", annotatie_titel: "" };
const BERICHTEN = [
  { rol: "user", tekst: "Wat zegt mijn notitie over de termijn?", ...leeg },
  { rol: "assistant", tekst: "Volgens je notitie is de termijn zes weken; dat is een uitleg, geen wettekst.", ...leeg,
    bronnen: [{ label: "Beleidsnotitie invordering", uri: `doc:${ID}:p3`, brontype: "document", start: START, eind: START + PASSAGE.length }] },
];

/** Een venster met een eigen nep-api. `stand` zegt of de proefvlag aan staat; `log` houdt de aanroepen bij. */
async function open({ aan = true, role = "analist", viewport = { width: 1440, height: 1000 }, akkoord = false, memo = false } = {}) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await context.addCookies(await sessieCookies(base, { role }));
  await context.addInitScript((a) => {
    localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true }));
    if (a) localStorage.setItem("wa_documenten_akkoord", "1");
  }, akkoord);
  const log = [];
  // De memo in blokken alleen in zijn eigen scenario: andere scenario's tellen de documenten van de gebruiker.
  const memoDoc = docVan({ id: MEMO, titel: "Memo uitstel", bestandsnaam: "memo.md", mimetype: "text/markdown",
    paginas: BLOKKEN.length, eenheid: "blok", grootte: 300, gesprekken: ["g2"] });
  const st = { docs: memo ? [docVan(), memoDoc] : [docVan()], peil: 0, beleid: { ...BELEID }, audit: [
    { id: 2, document_id: ID, eigenaar: "browser-test", actie: "geupload", actor: "browser-test", rol: "gebruiker", reden: null, details: {}, tijdstip: "2026-12-01T10:00:00Z" },
  ] };
  await page.route("**/api/**", async (route) => {
    const req = route.request(), url = new URL(req.url()), p = url.pathname, m = req.method();
    if (p.startsWith("/api/auth/")) return route.continue();
    if (p.startsWith("/api/documenten") || p.startsWith("/api/admin/documenten")) log.push(`${m} ${p}${url.search}`);
    if (p === "/api/documenten/stand") return route.fulfill({ json: aan ? { aan: true, formaten: ["application/pdf"], beleid: st.beleid } : { aan: false } });
    if (!aan && p.startsWith("/api/documenten")) return route.fulfill({ status: 404, json: { detail: "Eigen documenten staan op deze omgeving niet aan." } });
    if (p === "/api/documenten" && m === "GET") {
      const g = url.searchParams.get("gesprek_id"), w = url.searchParams.get("werkgebied_id");
      if (w) return route.fulfill({ json: st.docs.filter((d) => d.werkgebied_id === w) });
      return route.fulfill({ json: g ? st.docs.filter((d) => d.gesprekken.includes(g)) : st.docs });
    }
    if (p === "/api/documenten" && m === "POST") {
      const naam = url.searchParams.get("bestandsnaam");
      assert.equal(req.headers()["content-type"], "application/pdf", "de upload is de kale body met het type");
      if (naam === "scan.pdf") return route.fulfill({ status: 415, json: { detail: { melding: "Dit document heeft geen tekstlaag; scans kunnen nog niet.", code: "type" } } });
      // Elk nieuw bestand een eigen id; hetzelfde id zou de werkplek terecht als een dubbel tonen (één chip).
      const wg = url.searchParams.get("werkgebied_id");
      const nieuw = docVan({ id: naam === "memo.pdf" ? NIEUW : `${NIEUW.slice(0, -2)}${String(st.docs.length).padStart(2, "0")}`, titel: naam, bestandsnaam: naam, status: "ontvangen", paginas: null, gesprekken: [],
        ...(wg ? { scope: "werkgebied", werkgebied_id: wg } : {}) });
      st.docs.push(nieuw);
      return route.fulfill({ status: 202, json: nieuw });
    }
    const een = p.match(/^\/api\/documenten\/([^/]+)$/);
    if (een) {
      const d = st.docs.find((x) => x.id === een[1]);
      if (!d) return route.fulfill({ status: 404, json: { detail: "Onbekend document." } });
      if (m === "DELETE") {
        st.docs = st.docs.filter((x) => x.id !== d.id);
        return route.fulfill({ json: { ...d, status: "verwijderd", verwijderd_op: "2026-12-01T12:00:00Z" } });
      }
      // Een nieuw document loopt in twee peilingen van controle naar klaar.
      if (d.status !== "klaar") { d.status = st.peil++ === 0 ? "controle" : "klaar"; if (d.status === "klaar") d.paginas = 2; }
      return route.fulfill({ json: d });
    }
    const deel = p.match(/^\/api\/documenten\/([^/]+)\/werkgebied$/);
    if (deel) {
      const d = st.docs.find((x) => x.id === deel[1]);
      Object.assign(d, m === "PUT" ? { scope: "werkgebied", werkgebied_id: req.postDataJSON().werkgebied_id } : { scope: "gebruiker", werkgebied_id: null });
      return route.fulfill({ json: d });
    }
    if (p === "/api/werkgebieden/wg1") return route.fulfill({ json: WG });
    if (p === "/api/werkgebieden" && m === "GET" && st.metWerkgebieden) return route.fulfill({ json: { werkgebieden: [WG] } });
    if (p === "/api/gesprekken/g3") return route.fulfill({ json: { id: "g3", titel: "In het werkgebied", werkgebied_id: "wg1", berichten: [] } });
    const koppel = p.match(/^\/api\/documenten\/([^/]+)\/gesprekken\/([^/]+)$/);
    if (koppel) {
      const d = st.docs.find((x) => x.id === koppel[1]);
      d.gesprekken = m === "PUT" ? [...new Set([...d.gesprekken, koppel[2]])] : d.gesprekken.filter((g) => g !== koppel[2]);
      return route.fulfill({ json: d });
    }
    if (p === `/api/documenten/${ID}/paginas`) {
      const n = Number(url.searchParams.get("van"));
      return route.fulfill({ json: { document: { id: ID, titel: "Beleidsnotitie invordering", paginas: 5, extractor_versie: "1" },
        paginas: [{ nummer: n, tekst: PAGINAS[n - 1], teksthash: "h", masker: [] }] } });
    }
    if (p === `/api/documenten/${ID}/bestand`) {
      return route.fulfill({ body: PDF, headers: { "Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="notitie.pdf"' } });
    }
    if (p === "/api/admin/documenten" && m === "GET") {
      return route.fulfill({ json: { documenten: [...st.docs, docVan({ id: "d-ander", eigenaar: "jurist-b", titel: "Memo", grootte: 1000, gesprekken: [] })],
        per_eigenaar: [{ eigenaar: "browser-test", aantal: st.docs.length, grootte: 2_400_000 }, { eigenaar: "jurist-b", aantal: 1, grootte: 1000 }] } });
    }
    if (p.startsWith("/api/admin/documenten/") && m === "DELETE" && !p.endsWith("/audit")) {
      st.audit.unshift({ id: 9, document_id: ID, eigenaar: "browser-test", actie: "verwijderd", actor: "beheer", rol: "beheerder",
        reden: url.searchParams.get("reden"), details: {}, tijdstip: "2026-12-01T12:00:00Z" });
      st.docs = st.docs.filter((x) => !p.endsWith(x.id));
      return route.fulfill({ json: { status: "verwijderd" } });
    }
    if (p === "/api/admin/documenten" && m === "DELETE") return route.fulfill({ json: { eigenaar: url.searchParams.get("eigenaar"), verwijderd: ["d-ander"] } });
    if (p === "/api/admin/documenten/audit") {
      const actie = url.searchParams.get("actie");
      return route.fulfill({ json: st.audit.filter((r) => !actie || r.actie === actie) });
    }
    if (p === "/api/admin/documenten/instellingen" && m === "GET")
      return route.fulfill({ json: { beleid: st.beleid, standaard: BELEID, maximum: { ...BELEID, max_mb: 50, bewaardagen: 365, max_kennisbank: 200, max_mb_kennisbank: 2000 } } });
    if (p === "/api/admin/documenten/instellingen" && m === "PUT") {
      st.beleid = { ...st.beleid, ...req.postDataJSON() };
      return route.fulfill({ json: { beleid: st.beleid } });
    }
    if (p === "/api/gesprekken/g1") return route.fulfill({ json: { id: "g1", titel: "Termijnen", berichten: BERICHTEN } });
    if (p === "/api/gesprekken/g2") return route.fulfill({ json: { id: "g2", titel: "Memo", berichten: [
      { rol: "user", tekst: "Wat is de codenaam?", ...leeg },
      { rol: "assistant", tekst: `De codenaam staat in blok 2 (doc:${MEMO}:b2).`, ...leeg,
        bronnen: [{ label: "Memo uitstel, blok 2", uri: `doc:${MEMO}:b2`, brontype: "document", start: BLOKSTART, eind: BLOKSTART + BLOKPASSAGE.length }] },
    ] } });
    if (p === `/api/documenten/${MEMO}/paginas`) {
      const van = Number(url.searchParams.get("van")), tot = Number(url.searchParams.get("tot"));
      return route.fulfill({ json: { document: { id: MEMO, titel: "Memo uitstel", paginas: BLOKKEN.length, eenheid: "blok" },
        paginas: BLOKKEN.map(([soort, tekst], i) => ({ nummer: i + 1, tekst, soort, teksthash: "h", masker: [] }))
          .filter((b) => b.nummer >= van && b.nummer <= tot) } });
    }
    if (p === "/api/gesprekken") return route.fulfill({ json: [{ id: "g1", titel: "Termijnen", aantal_berichten: 2 },
      { id: "g3", titel: "In het werkgebied", werkgebied_id: "wg1", aantal_berichten: 0 }] });
    if (p === "/api/account/me") return route.fulfill({ json: { userid: "browser-test", email: "t@example.test", role, totp_enabled: true, tfa_nodig: false, herstelcodes_over: 5 } });
    if (p === "/api/annotatie/run") return route.fulfill({ json: m === "GET" ? null : {} });
    if (p.includes("/verbruik")) return route.fulfill({ json: { actief: false, geblokkeerd: false } });
    if (p.endsWith("/ongelezen-aantal")) return route.fulfill({ json: { aantal: 0 } });
    if (p === "/api/admin/registraties" || p === "/api/admin/feedback/ongelezen-aantal") return route.fulfill({ json: [] });
    return onbekend(route, { stil: [...SCHIL, /^GET \/api\/admin\//, /^GET \/api\/annotatie\/v2\/capabilities$/, ...WERKGEBIED_STIL], leeg: [] });
  });
  return { context, page, log, st };
}

const chip = (page, naam) => page.locator("[data-bijlage]").filter({ hasText: naam });

/** Een werkgebied voor het delen (5e); wat de projectpagina en de werkplek er verder van vragen, mag leeg zijn. */
const WG = { id: "wg1", naam: "Invorderbaarheid", status: "in_voorbereiding", revisie: 1, peildatum: null, aangemaakt_door: "t",
  aangemaakt: "2026-12-01T10:00:00Z", gewijzigd: "2026-12-01T10:00:00Z", analysevraag: "Wanneer is een aanslag invorderbaar?",
  afbakening: "", aanleiding: "", context: "", doel: "", praktijkvoorbeeld: "", deelvragen: [], bronnen: [] };
const WERKGEBIED_STIL = [/^GET \/api\/werkgebieden\/wg1\/[a-z-/]+$/, /^GET \/api\/werkgebieden$/, /^GET \/api\/begrippen$/,
  /^GET \/api\/delegaties$/];

try {
  // --- Zonder de proefvlag: geen paperclip, geen tab ---
  {
    const { context, page, log } = await open({ aan: false });
    await page.goto(`${base}/workbench?gesprek=g1&instellingen=account`);
    await page.getByRole("tab", { name: "Account" }).waitFor();
    await page.waitForTimeout(300);
    assert.equal(await page.getByRole("tab", { name: "Mijn documenten" }).count(), 0, "geen tab zonder de vlag");
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("[data-paperclip]").count(), 0, "geen paperclip zonder de vlag");
    assert.ok(log.every((r) => r.startsWith("GET /api/documenten/stand")), `zonder de vlag alleen de stand: ${log}`);
    await context.close();
  }

  // --- De paperclip, de chips, slepen, verwijderen uit het gesprek, de bron naast het gesprek ---
  {
    const { context, page, log } = await open();
    await page.goto(`${base}/workbench?gesprek=g1`);
    await page.locator("[data-paperclip]").waitFor();
    // Wat er al aan het gesprek hangt, staat er.
    await chip(page, "Beleidsnotitie invordering").locator("text=Klaar").waitFor();

    // De paperclip: eerst het akkoord bij het eerste gebruik.
    await page.locator("[data-bestandsveld]").setInputFiles({ name: "memo.pdf", mimeType: "application/pdf", buffer: PDF });
    const akkoord = page.locator("[data-upload-akkoord]");
    await akkoord.getByText(/Upload geen documenten met persoonsgegevens/).waitFor();
    assert.ok(!log.some((r) => r.startsWith("POST")), "niets geüpload vóór het akkoord");
    assert.equal(await akkoord.getByRole("button", { name: "1 document toevoegen" }).isDisabled(), true);
    await akkoord.getByRole("checkbox").check();
    await akkoord.getByRole("button", { name: "1 document toevoegen" }).click();
    await chip(page, "memo.pdf").locator("text=Klaar").waitFor({ timeout: 15000 });
    assert.ok(log.some((r) => r.startsWith("POST /api/documenten?bestandsnaam=memo.pdf")), "de upload");
    assert.ok(log.includes(`PUT /api/documenten/${NIEUW}/gesprekken/g1`), "aan het gesprek gekoppeld");
    assert.ok(log.filter((r) => r === `GET /api/documenten/${NIEUW}`).length >= 2, "de status gepeild");

    // Een weigering van de api, met haar reden; een ander type gaat niet eens de deur uit.
    await page.locator("[data-bestandsveld]").setInputFiles([
      { name: "scan.pdf", mimeType: "application/pdf", buffer: PDF },
      { name: "brief.odt", mimeType: "application/vnd.oasis.opendocument.text", buffer: Buffer.from("x") },
    ]);
    await chip(page, "scan.pdf").getByText("Dit document heeft geen tekstlaag; scans kunnen nog niet.").waitFor();
    await chip(page, "brief.odt").getByText("Alleen PDF-, Word-, tekst- en Markdown-bestanden kunnen erbij.").waitFor();
    assert.ok(!log.some((r) => r.includes("bestandsnaam=brief.odt")), "de toets vooraf houdt een ander type tegen");

    // Slepen op het gesprek: de dropzone, en loslaten voegt toe.
    const overdracht = await page.evaluateHandle((bytes) => {
      const dt = new DataTransfer();
      dt.items.add(new File([new Uint8Array(bytes)], "gesleept.pdf", { type: "application/pdf" }));
      return dt;
    }, [...PDF]);
    const doel = page.locator("[data-tour=thread]");
    await doel.dispatchEvent("dragenter", { dataTransfer: overdracht });
    await page.locator("[data-dropzone]").waitFor();
    if (shots) await page.screenshot({ path: `${shots}/documenten-dropzone.png` });
    await doel.dispatchEvent("drop", { dataTransfer: overdracht });
    await page.locator("[data-dropzone]").waitFor({ state: "detached" });
    await chip(page, "gesleept.pdf").waitFor();
    assert.ok(log.some((r) => r.includes("bestandsnaam=gesleept.pdf")), "het gesleepte bestand is geüpload");

    // ✕ haalt een document uit het gesprek, niet uit Mijn documenten.
    await page.getByRole("button", { name: "memo.pdf uit het gesprek verwijderen" }).click();
    await chip(page, "memo.pdf").waitFor({ state: "detached" });
    assert.ok(log.includes(`DELETE /api/documenten/${NIEUW}/gesprekken/g1`), "losgemaakt van het gesprek");
    assert.ok(!log.includes(`DELETE /api/documenten/${NIEUW}`), "niet verwijderd");

    // De bron in het antwoord: een eigen groep, en hij opent op pagina 3 met de passage gemarkeerd.
    await page.getByRole("button", { name: /^Bronnen \(1\)/ }).click();
    const groep = page.locator("[data-bronnen-documenten]");
    await groep.getByText("Eigen documenten").waitFor();
    await groep.getByRole("button", { name: "Beleidsnotitie invordering, p. 3" }).click();
    const paneel = page.locator("[data-context-paneel=document]");
    await paneel.waitFor();
    await paneel.locator("[data-pagina='3']").waitFor();
    assert.equal((await paneel.locator("[data-pagina-kiezer] [data-pagina]").textContent()).trim(), "Pagina 3 van 5");
    assert.equal(await paneel.locator("mark[data-passage]").textContent(), PASSAGE, "de passage op de offsets");
    await paneel.locator("[data-pdf-pagina='3'][data-pdf-stand=klaar]").waitFor({ timeout: 20000 });
    await paneel.locator("[data-pdf-markering]").first().waitFor({ timeout: 5000 });
    assert.equal(await paneel.getByText("Eigen document · geen wettekst").count(), 1, "nooit wettekst");
    if (shots) await page.screenshot({ path: `${shots}/documenten-paneel.png` });
    // Verder bladeren: de markering hoort bij de pagina van de bron.
    await paneel.getByRole("button", { name: "Volgende pagina" }).click();
    await paneel.locator("[data-pagina-tekst]", { hasText: "Uitvoering." }).waitFor();
    assert.equal(await paneel.locator("mark[data-passage]").count(), 0);
    // Een klare chip opent hetzelfde paneel.
    await page.getByTitle("Open het document naast het gesprek").first().click();
    await paneel.waitFor();
    await context.close();
  }

  // --- Een Markdown-memo in blokken (4c): de bron opent het blokkenvenster op het blok, met de passage gemarkeerd ---
  {
    const { context, page, log } = await open({ akkoord: true, memo: true });
    await page.goto(`${base}/workbench?gesprek=g2`);
    await page.getByRole("button", { name: /^Bronnen \(1\)/ }).click();
    await page.locator("[data-bronnen-documenten]").getByRole("button", { name: "Memo uitstel, blok 2" }).click();
    const paneel = page.locator("[data-context-paneel=document]");
    await paneel.locator("[data-document-venster][data-eenheid=blok]").waitFor();
    assert.equal(await paneel.locator("mark[data-passage]").textContent(), BLOKPASSAGE, "de passage op de offsets in het blok");
    assert.equal(await paneel.locator("[data-blok='1']").getAttribute("data-blok-soort"), "kop");
    assert.equal(await paneel.locator("[data-blok]").count(), BLOKKEN.length);
    assert.equal(await paneel.locator("canvas").count(), 0, "geen pdf.js bij een blokdocument");
    assert.equal((await paneel.locator("[data-blok-kiezer] span").textContent()).trim(), `Blok 1–${BLOKKEN.length} van ${BLOKKEN.length}`);
    assert.ok(await paneel.getByRole("button", { name: "Volgende blokken" }).isDisabled());
    assert.ok(!log.some((r) => r.includes(`/api/documenten/${MEMO}/bestand`)), "het origineel hoeft niet geladen");
    // In de tekst van het antwoord staat de vindplaats als "Memo uitstel, blok 2", niet als ruwe uuid.
    await page.locator(`[data-document-vindplaats="doc:${MEMO}:b2"]`).first().waitFor();
    if (shots) await page.screenshot({ path: `${shots}/documenten-blokken.png` });
    await context.close();
  }

  // --- Slepen kan ook direct (met akkoord van een eerder gebruik), op een telefoon zonder horizontaal scrollen ---
  {
    const { context, page } = await open({ akkoord: true, viewport: { width: 375, height: 800 } });
    await page.goto(`${base}/workbench?gesprek=g1`);
    await page.locator("[data-paperclip]").waitFor();
    await page.locator("[data-bestandsveld]").setInputFiles({ name: "direct.pdf", mimeType: "application/pdf", buffer: PDF });
    await chip(page, "direct.pdf").waitFor();
    assert.equal(await page.locator("[data-upload-akkoord]").count(), 0, "het akkoord is al gegeven");
    const breedte = await page.evaluate(() => document.documentElement.scrollWidth);
    assert.ok(breedte <= 375, `niets scrolt horizontaal (${breedte})`);
    await context.close();
  }

  // --- Een lang gesprek blijft onderaan als de chips van de bijlagen later binnenkomen (melding gebruiker 2 dec 2026) ---
  {
    const { context, page } = await open({ viewport: { width: 1000, height: 650 } });
    const lang = Array.from({ length: 24 }, (_, i) => ({
      ...BERICHTEN[i % 2], tekst: `${BERICHTEN[i % 2].tekst} (${i + 1})`, ...(i % 2 ? {} : { bronnen: undefined }) }));
    await page.route("**/api/gesprekken/g1", (route) => route.fulfill({ json: { id: "g1", titel: "Termijnen", berichten: lang } }));
    // De bijlagen komen pas binnen als het gesprek al onderaan staat: dan groeit het invoerblok.
    await page.route("**/api/documenten?gesprek_id=g1", async (route) => {
      await new Promise((r) => setTimeout(r, 1200));
      return route.fulfill({ json: [docVan()] });
    });
    await page.goto(`${base}/workbench?gesprek=g1`);
    await chip(page, "Beleidsnotitie invordering").waitFor();
    await page.waitForTimeout(400);
    // En de inhoud groeit daarna nog, zonder nieuw bericht (zoals bronnen of de controle die later binnenkomen).
    await page.locator('[data-tour="thread"] > div').evaluate((el) => {
      const extra = document.createElement("div");
      extra.style.height = "300px";
      el.appendChild(extra);
    });
    await page.waitForTimeout(300);
    const afstand = await page.locator('[data-tour="thread"]').evaluate((el) => el.scrollHeight - el.scrollTop - el.clientHeight);
    assert.ok(afstand < 4, `het gesprek blijft onderaan als het invoerblok groeit (nog ${afstand}px eronder)`);
    await context.close();
  }

  // --- Mijn documenten: de lijst en verwijderen met een bevestiging ---
  {
    const { context, page, log } = await open();
    await page.goto(`${base}/workbench?instellingen=documenten`);
    const rij = page.locator(`[data-document-rij="${ID}"]`);
    await rij.waitFor();
    for (const t of ["Beleidsnotitie invordering", "Klaar", "2,3 MB", "5 pagina's", "In 1 gesprek", "Termijnen", "verloopt 1 mrt 2027"]) {
      await rij.getByText(t, { exact: false }).first().waitFor();
    }
    await rij.getByRole("button", { name: "Document verwijderen" }).click();
    assert.ok(!log.includes(`DELETE /api/documenten/${ID}`), "de eerste klik vraagt alleen bevestiging");
    await rij.getByRole("button", { name: "Definitief verwijderen?" }).click();
    await page.getByText("Beleidsnotitie invordering is verwijderd.").waitFor();
    assert.ok(log.includes(`DELETE /api/documenten/${ID}`));
    await page.getByText("Nog geen documenten.", { exact: false }).waitFor();
    await context.close();
  }

  // --- Mijn documenten: een privé-document achteraf delen in een werkgebied, en weer privé ---
  {
    const { context, page, log, st } = await open();
    st.metWerkgebieden = true;
    await page.goto(`${base}/workbench?instellingen=documenten`);
    const rij = page.locator(`[data-document-rij="${ID}"]`);
    await rij.getByRole("button", { name: "Delen in werkgebied" }).click();
    const kies = rij.locator("[data-delen-keuze]");
    await kies.getByText("Iedere gebruiker van Lex kan dit document lezen.").waitFor();
    await kies.locator("select").selectOption({ label: "Invorderbaarheid" });
    if (shots) await page.screenshot({ path: `${shots}/documenten-achteraf-delen.png` });
    await kies.getByRole("button", { name: "Delen" }).click();
    await rij.locator("[data-document-gedeeld]").getByText("Gedeeld in Invorderbaarheid", { exact: false }).waitFor();
    assert.ok(log.includes(`PUT /api/documenten/${ID}/werkgebied`), `delen vanuit Mijn documenten: ${log}`);
    assert.equal(st.docs[0].werkgebied_id, "wg1");
    await rij.getByRole("button", { name: "Maak privé" }).click();
    await rij.getByRole("button", { name: "Weer privé?" }).click();
    await page.getByText("Beleidsnotitie invordering is weer privé.").waitFor();
    assert.ok(log.includes(`DELETE /api/documenten/${ID}/werkgebied`));
    await context.close();
  }

  // --- De beheertab Documenten ---
  {
    const { context, page, log, st } = await open({ role: "beheerder" });
    await page.goto(`${base}/workbench?instellingen=documentenbeheer`);
    const beheer = page.locator("[data-documenten-beheer]");
    await beheer.locator("[data-document-eigenaar=jurist-b]").waitFor();
    await beheer.locator("[data-document-eigenaar=browser-test]").getByText("1 document · 2,3 MB").waitFor();
    // Geen inhoud (K9): geen downloadlink of paneel in de beheertab.
    assert.equal(await beheer.getByText("Origineel downloaden").count(), 0);
    if (shots) await page.screenshot({ path: `${shots}/documenten-beheer.png`, fullPage: true });

    // Eén document verwijderen: een reden is verplicht.
    const rij = beheer.locator(`[data-beheer-document="${ID}"]`);
    await rij.getByRole("button", { name: "Beleidsnotitie invordering verwijderen" }).click();
    const knop = rij.getByRole("button", { name: "Verwijderen (niet terug te halen)" });
    assert.equal(await knop.isDisabled(), true, "zonder reden niet");
    await rij.locator("[data-reden]").fill("Bevat persoonsgegevens");
    await knop.click();
    await page.getByText("Beleidsnotitie invordering is verwijderd.").waitFor();
    assert.ok(log.includes(`DELETE /api/admin/documenten/${ID}?reden=Bevat+persoonsgegevens`), log.join("\n"));
    await beheer.locator("[data-audit-regel=verwijderd]").getByText("reden: Bevat persoonsgegevens", { exact: false }).waitFor();

    // Alles van een gebruiker.
    const ander = beheer.locator("[data-document-eigenaar=jurist-b]");
    await ander.getByRole("button", { name: "Alles van jurist-b verwijderen" }).click();
    await ander.locator("[data-reden]").fill("Uit dienst");
    await ander.getByRole("button", { name: "Alles verwijderen (niet terug te halen)" }).click();
    await page.getByText("1 document van jurist-b verwijderd.").waitFor();
    assert.ok(log.includes("DELETE /api/admin/documenten?eigenaar=jurist-b&reden=Uit+dienst"));

    // De limieten en de bewaartermijn.
    const beleid = beheer.locator("[data-documenten-beleid]");
    await beleid.locator("[data-beleid=bewaardagen]").fill("400");
    await beheer.getByRole("button", { name: "Opslaan" }).click();
    await beleid.getByText(/kies een waarde tussen 1 en 365/).waitFor();
    await beleid.locator("[data-beleid=bewaardagen]").fill("30");
    await beheer.getByRole("button", { name: "Opslaan" }).click();
    await beleid.getByText("De instellingen zijn opgeslagen.").waitFor();
    assert.equal(st.beleid.bewaardagen, 30);

    // De audit filtert op handeling.
    await beheer.getByLabel("Audit filteren op handeling").selectOption("geupload");
    await beheer.locator("[data-audit-regel=verwijderd]").waitFor({ state: "detached" });
    await beheer.locator("[data-audit-regel=geupload]").waitFor();
    await context.close();
  }

  // --- Delen in een werkgebied (ADR-019, fase 5, 5e) ---
  {
    const { context, page, log, st } = await open();
    st.docs.push(docVan({ id: "d-ander", eigenaar: "jurist-b", titel: "Memo van een collega", scope: "werkgebied", werkgebied_id: "wg1", gesprekken: [] }));
    await page.goto(`${base}/werkgebieden/wg1/documenten`);
    const tab = page.locator("[data-documenten-pagina]");
    await tab.waitFor();
    await page.getByRole("link", { name: "Documenten" }).first().waitFor();
    // Een gedeeld document van een ander: lezen en downloaden, niet privé maken of verwijderen.
    const ander = tab.locator("[data-gedeeld-document=d-ander]");
    await ander.getByText("gedeeld door jurist-b", { exact: false }).waitFor();
    assert.equal(await ander.getByRole("button", { name: "Maak privé" }).count(), 0);
    // Delen met de paperclip: eerst het akkoord met de melding, dan de upload in het werkgebied.
    await tab.locator("[data-bestandsveld]").setInputFiles({ name: "werkinstructie.pdf", mimeType: "application/pdf", buffer: PDF });
    const akkoord = tab.locator("[data-upload-akkoord]");
    await akkoord.getByText("Iedere gebruiker van Lex kan dit document lezen.").waitFor();
    assert.equal(await akkoord.locator("[data-upload-keuze]").count(), 0, "op de tab valt er niets te kiezen");
    await akkoord.getByRole("checkbox").check();
    await akkoord.getByRole("button", { name: "1 document delen" }).click();
    await tab.getByText(/Gedeeld in dit werkgebied/).waitFor();
    assert.ok(log.some((r) => r.startsWith("POST /api/documenten?bestandsnaam=werkinstructie.pdf&werkgebied_id=wg1")), `delen: ${log}`);
    const eigen = tab.locator("[data-gedeeld-document]").filter({ hasText: "werkinstructie.pdf" });
    await eigen.getByText("gedeeld door jou", { exact: false }).waitFor();
    if (shots) await page.screenshot({ path: `${shots}/documenten-werkgebied.png`, fullPage: true });
    // Weer privé, met een tweede klik.
    await eigen.getByRole("button", { name: "Maak privé" }).click();
    await eigen.getByRole("button", { name: "Weer privé?" }).click();
    await tab.getByText(/is weer privé/).waitFor();
    assert.ok(log.some((r) => /^DELETE \/api\/documenten\/[^/]+\/werkgebied$/.test(r)), "privé gemaakt");

    // Een eigen privé-document dat er al is, achteraf delen vanuit de tab: kies het document.
    await tab.getByRole("button", { name: "Eigen document delen" }).click();
    const kies = tab.locator("[data-delen-keuze]");
    await kies.getByText("Iedere gebruiker van Lex kan dit document lezen.").waitFor();
    await kies.locator("select").selectOption({ label: "Beleidsnotitie invordering" });
    await kies.getByRole("button", { name: "Delen" }).click();
    await tab.getByText(/Beleidsnotitie invordering is gedeeld in dit werkgebied/).waitFor();
    assert.ok(log.includes(`PUT /api/documenten/${ID}/werkgebied`), `achteraf delen vanuit de tab: ${log}`);
    await tab.locator(`[data-gedeeld-document="${ID}"]`).getByText("gedeeld door jou", { exact: false }).waitFor();

    // In een gesprek in het werkgebied: de keuze privé of het werkgebied, ook na het eerste akkoord.
    await page.goto(`${base}/workbench?gesprek=g3`);
    await page.locator("[data-paperclip]").waitFor();
    await page.locator("[data-bestandsveld]").setInputFiles({ name: "notitie-wg.pdf", mimeType: "application/pdf", buffer: PDF });
    const keuze = page.locator("[data-upload-akkoord]");
    await keuze.locator("[data-upload-keuze]").waitFor();
    assert.equal(await keuze.getByRole("checkbox").count(), 0, "het akkoord is al gegeven");
    await keuze.locator("[data-keuze-werkgebied]").check();
    await keuze.getByText("Iedere gebruiker van Lex kan dit document lezen.").waitFor();
    if (shots) await page.screenshot({ path: `${shots}/documenten-keuze.png` });
    await keuze.getByRole("button", { name: "1 document delen" }).click();
    await chip(page, "notitie-wg.pdf").locator("[data-bijlage-gedeeld]").waitFor({ timeout: 15000 });
    assert.ok(log.some((r) => r.startsWith("POST /api/documenten?bestandsnaam=notitie-wg.pdf&werkgebied_id=wg1")), `delen vanuit het gesprek: ${log}`);
    await context.close();
  }

  controleerOnbekend();
  assert.deepEqual(errors, [], `paginafouten: ${errors.join(" | ")}`);
  console.log("ok – eigen documenten: upload, slepen, weigering, verwijderen, de bron op de juiste pagina, Mijn documenten en de beheertab");
} finally {
  await browser.close();
}
