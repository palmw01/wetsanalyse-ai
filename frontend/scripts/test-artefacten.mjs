/** Browserregressie voor het artefactmodel van de werkplek (spoor D, fase AF): één `artefact` per
 * beurt, met een chip en een paneel per soort. Op de echte Next-UI met een gemockte BFF. Start Next met
 * AUTH_SECRET=annotatie-browser-test-only-secret AUTH_TRUST_HOST=true npm run dev -- --port 3109
 * en draai `node scripts/test-artefacten.mjs`.
 *
 * Bewaakt:
 *  - een bewaard begrippenartefact komt na herladen terug als chip en opent de voorstellen van Lex
 *    in het artefactpaneel (kolom naast de chat), met de link naar het werkgebied en zonder Lex-knoppen;
 *  - een annotatie-artefact in de nieuwe vorm (alleen `artefact`, geen `annotatie_doel`) opent de
 *    annotatie, en het sluit het begrippenpaneel – er staat er één open;
 *  - afleidingsregels (R2, ADR-018): de chip opent de keten in het paneel, met *Open volledige pagina*;
 *  - de balk boven de chat brengt het laatste artefact terug, ook als dat begrippen zijn;
 *  - een live beurt waarvan het `opgeslagen`-event een begrippenartefact draagt, opent dat paneel;
 *  - één begrip (F3d): de chip heet *Begrip*, het paneel is de leesweergave zonder Lex-knoppen, een open
 *    voorstel van Lex wordt er overgenomen, en een eigen bewerking vraagt bevestiging bij sluiten;
 *  - vanuit een werkgebied (`?werkgebied=`): de balk noemt het werkgebied en heeft geen actieknoppen meer;
 *    de suggestie *Stel begrippen voor* boven het invoerveld stuurt een beurt mét `werkgebied_id` en de
 *    actie `begrippen_voorstellen`, en na *Naar recente gesprekken* draagt een beurt het niet meer (fase AF2, F3c, F3d, G1);
 *  - één deelvraag (F3d): *Vraag Lex* bij de deelvraag → *Formuleer scherper* stuurt de actie met het
 *    onderwerp → het deelvraagpaneel opent met het voorstel dat haar vervangt → *Overnemen* → na herladen
 *    zegt het paneel dat ze vervangen is en opent het de opvolger; de kandidaat bij de deelvraag staat erin.
 */
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { sessieCookies } from "./sessie.mjs";
import { enkel } from "./wacht.mjs";
import { sse } from "./nepApi.mjs";
/** De link naar de volle pagina zonder het gesprek waar hij vandaan kwam (`?vanuit=`, `lib/terugNaarGesprek.ts`). */
const zonderVanuit = (href) => href?.replace(/[?&]vanuit=[^&#]*$/, "");
/** *Openen als pagina* staat in het menu ⋯ van de paneelkop (besluit gebruiker 23 nov 2026): open het menu, geef de regel. */
async function paginaLink(paneel) {
  await paneel.locator("[data-kop-gereedschap]").first().getByRole("button", { name: /^Meer:/ }).click();
  const regel = page.getByRole("menuitem", { name: "Openen als pagina" });
  await regel.waitFor();
  return regel;
}
/** De link van *Openen als pagina*; het menu gaat daarna weer dicht. */
async function paginaHref(paneel) {
  const href = await (await paginaLink(paneel)).getAttribute("href");
  await paneel.locator("[data-kop-gereedschap]").first().getByRole("button", { name: /^Meer:/ }).click();
  await page.getByRole("menuitem", { name: "Openen als pagina" }).waitFor({ state: "detached" });
  return href;
}

/** Open het menu ⋯ van de paneelkop in `paneel`, doe `fn` op het menu en sluit het weer (Escape). */
async function inKopMenu(paneel, fn) {
  await paneel.locator("[data-paneel-kop] [data-meer-knop]").first().click();
  const menu = paneel.page().locator("[data-meer-menu]").last();
  await menu.waitFor();
  const uit = await fn(menu);
  await paneel.page().keyboard.press("Escape");
  await menu.waitFor({ state: "detached" });
  return uit;
}

const base = process.env.TEST_URL || "http://localhost:3109";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const errors = [], runs = [], requests = [];
// De samenhangsgraaf staat in dit script uit; alleen het wisselen van tab bij de versiekiezer heeft hem nodig.
let metGraaf = false;
page.on("pageerror", (e) => errors.push(e.message));
await page.context().addCookies(await sessieCookies(base));
await page.addInitScript(() => localStorage.setItem("wa_rondleiding", JSON.stringify({ versie: 999, gezien: true })));

const nu = "2026-10-15T10:00:00+00:00";
const doel = { bron_iri: "urn:lid1", label: "Invorderingswet – artikel 9 lid 1", snapshot_id: "snapshot" };
const view = { schema_versie: 2, doel: { ...doel, type: "Lid", bwb_id: "BWBR0004770", artikel: "9", lid: "1", citeertitel: "Invorderingswet 1990" },
  snapshot_id: "snapshot",
  segmenten: [{ bron_iri: "urn:lid1", parent_iri: "urn:artikel9", type: "Lid", nummer: "1", label: "Lid 1",
    tekst: "De ontvanger stelt de belastingschuldige in kennis.", bron_hash: "hash1", volgorde: 1 }],
  lagen: [{ id: "laag1", bron_iri: "urn:lid1", status: "in_review", revisie: 1 }],
  elementen: [], verwijzingen: [], dekking: {} };
const begrippenArtefact = { soort: "begrippen", ref: { werkgebied_id: "wg1", run_id: "r1" }, titel: "Invordering" };
// Bij welk werkgebied een gesprek hoort (spoor G1), en de PATCH-verzoeken van de chatkop.
const gesprekWg = { g5: "wg1" };
const patches = [];
const leeg = { denk: "", bronnen: [], annotatie_slug: "", annotatie_titel: "" };
const gesprekken = {
  g1: [
    { rol: "user", tekst: "Annoteer artikel 9 lid 1", ...leeg },
    { rol: "assistant", tekst: "", ...leeg, run_id: "a1",
      artefact: { soort: "annotatie", ref: doel, titel: "Invorderingswet – artikel 9 lid 1" } },
    { rol: "assistant", tekst: "", ...leeg, run_id: "c1", artefact: { soort: "regels", ref: { werkgebied_id: "wg1" }, titel: "Regels bij invordering" } },
    { rol: "user", tekst: "Stel begrippen voor", ...leeg },
    { rol: "assistant", tekst: "Ik stel 1 begrip voor.", ...leeg, run_id: "b1", artefact: begrippenArtefact },
  ],
  // Een werkgebied dat Lex samenstelde (activiteit 1): verwijderen kan in het paneel.
  g5: [
    { rol: "assistant", tekst: "Werkgebied *Invordering* is aangemaakt.", ...leeg, run_id: "w1",
      artefact: { soort: "werkgebied", titel: "Invordering", ref: { werkgebied_id: "wg1" } } },
  ],
  // De versiekiezer (deel 2 van de artefacten): twee beurten van Lex op hetzelfde werkgebied, elk met de versie die
  // de api bij het bewaren vastlegde.
  g6: [
    { rol: "assistant", tekst: "Werkgebied aangemaakt.", ...leeg, run_id: "w6a",
      artefact: { soort: "werkgebied", titel: "Invordering", ref: { werkgebied_id: "wg1", versie: "v1" } } },
    { rol: "assistant", tekst: "Dossier aangevuld.", ...leeg, run_id: "w6b",
      artefact: { soort: "werkgebied", titel: "Invordering", ref: { werkgebied_id: "wg1", versie: "v2" } } },
  ],
  // De versiekiezer voor een annotatie en een begrip: de chips wijzen naar een oude versie.
  g7: [
    { rol: "assistant", tekst: "", ...leeg, run_id: "a7",
      artefact: { soort: "annotatie", ref: { ...doel, versie: "a1" }, titel: "Invorderingswet – artikel 9 lid 1" } },
    { rol: "assistant", tekst: "Begrip uitgewerkt.", ...leeg, run_id: "b7",
      artefact: { soort: "begrip", titel: "Termijn", ref: { werkgebied_id: "wg1", begrip_id: "b9", versie: "b1" } } },
  ],
  // Een kaartactie vanuit het gesprek (fase F4): het artefact wijst naar één begrip.
  g3: [
    { rol: "user", tekst: "Geef voorbeelden van termijn", ...leeg },
    { rol: "assistant", tekst: "Voorbeelden voor *Termijn*: 2 voorstellen staan bij de voorbeelden op de begripskaart.", ...leeg,
      run_id: "k1", artefact: { soort: "begrip", titel: "Termijn",
        ref: { werkgebied_id: "wg1", begrip_id: "b9", kaart_run_id: "kr1", actie: "voorbeelden" } } },
  ],
};
const LEEG = { naam: "", alternatieve_termen: [], context: "", definitie: "",
  definitie_herkomst: null, definitie_door: "", uitleg: "", voorbeelden: []  };
const termijn = { id: "b9", iri: "urn:wa:begrip:b9", werkgebied_id: "wg1", kader_iri: "urn:wa:kader:wg1", status: "concept", revisie: 1,
  inhoud: { ...LEEG, naam: "Termijn", definitie: "Een tijdvak." }, koppelingen: [], aangemaakt_door: "t", aangemaakt: nu, gewijzigd: nu,
  geaccordeerd_door: null, geaccordeerd_op: null, geaccordeerd_revisie: null,
  accorderen: { mag: false, redenen: ["De toelichting ontbreekt."] }, aandachtspunten: [], vervangen_door: null, vervangt: [] };
const P = (id, tekst) => ({ element_id: id, tekst, jas_klasse: "Rechtssubject", review_status: "human_approved", bron_iri: "urn:x",
  vindplaats: "Artikel 9 · Lid 1 – IW 1990" });
const groep = { id: "G1", aandacht: "groen", voorstel: { naam: "belastingschuldige" }, uitleg: [], conflicten: [],
  leden: [P("e1", "belastingschuldige"), P("e2", "de belastingschuldige")], besluit: "open", reden: "", begrip_id: null,
  besloten_door: null, lijkt_op: [] };
const run = { id: "r1", werkgebied_id: "wg1", manifest_id: "M1", status: "klaar", reden: "", aantal_formuleringen: 2, overgeslagen: [],
  uitkomst: { groep_ids: ["G1"], meting: {}, vragen: [], relaties: [] }, vragen_besluiten: {}, gestart_door: "t", gestart: nu, gewijzigd: nu };
// Eén open voorstel van Lex op de definitie van termijn; overnemen zet het in het begrip.
const kaartVoorstellen = [{ id: "v1", begrip_id: "b9", run_id: "kr1", actie: "scherper", veld: "definitie", volgorde: 0,
  basis: { definitie: "Een tijdvak." }, waarde: { definitie: "Het tijdvak waarbinnen betaald moet zijn.", herkomst: "geformuleerd",
    fragmenten: [{ id: "F1", bron_iri: "urn:bwb:BWBR0004770:artikel:9:lid:1", start: 0, eind: 13, tekst: "binnen de termijn" },
      { id: "F2", bron_iri: "urn:bwb:BWBR0004770:artikel:9:lid:2", start: 4, eind: 20, tekst: "moet worden betaald" }] }, aandacht: "geel", aandachtspunten: [], status: "open", reden: "", besloten_door: null,
  besloten_op: null, verouderd: false }];
// Het werkgebied met een deelvraag; *Formuleer scherper* laat Lex een verbetering voorstellen (d2 vervangt d1).
const dv = (id, vraag, status, extra = {}) => ({ id, vraag, volgorde: id === "d1" ? 0 : 1, status, herkomst: status === "voorgesteld" ? "lex" : "analist",
  reden: "", vervangt: "", aangemaakt_door: "t", aangemaakt: nu, bronnen: [], begrippen: [], ...extra });
const wg1 = { id: "wg1", naam: "Invordering", revisie: 1, analysevraag: "Wanneer is een aanslag invorderbaar?",
  bronnen: [{ id: "s1", bron_iri: "urn:lid1", label: "art. 9 lid 1 Iw", rol: "analyseren", bereik: "precies" }],
  deelvragen: [dv("d1", "Wie betaalt?", "actief", { bronnen: ["s1"] })] };
const alleDv = {};
const dvDetail = (id) => {
  const d = alleDv[id] ?? wg1.deelvragen.find((x) => x.id === id);
  const verwant = wg1.deelvragen.filter((x) => x.vervangt === id);
  return { ...d, opvolgers: verwant.filter((x) => x.status === "actief").map((x) => ({ id: x.id, vraag: x.vraag })),
    voorstellen: verwant.filter((x) => x.status === "voorgesteld") };
};
const kandidaat = { id: "k1", bron_iri: "urn:art10", label: "art. 10 Iw", bwb_id: "BWBR0004770", rol: "kern",
  bewijs: [{ methode: "deelvraag", vanuit: "", detail: { deelvraag_id: "d1", vraag: "Wie betaalt?" } }], status: "voorgesteld",
  reden: "", run_id: "br1", in_laatste_run: true, in_selectie: false, besloten_door: null, besloten_op: null };

await page.route("**/api/**", async (route) => {
  requests.push({ p: new URL(route.request().url()).pathname, m: route.request().method() });
  const req = route.request(), url = new URL(req.url()), p = url.pathname, m = req.method();
  if (p.startsWith("/api/auth/")) return route.continue();
  if (p === "/api/annotatie/run") {
    if (m === "GET") return route.fulfill({ json: null });
    runs.push(req.postDataJSON());
    return route.fulfill({ json: { run_id: "live", conversation_id: req.postDataJSON().conversation_id, status: "loopt" } });
  }
  if (p === "/api/annotatie/run/live/events") {
    const laatste = runs[runs.length - 1];
    if (laatste?.actie === "deelvraag_herformuleren") {
      // graph-qa: de verbetering landt als voorstel dat d1 vervangt, en het bericht draagt het deelvraagartefact.
      if (!wg1.deelvragen.some((d) => d.id === "d2"))
        wg1.deelvragen.push(dv("d2", "Wie is de belastingschuldige?", "voorgesteld", { vervangt: "d1" }));
      const artefact = { soort: "deelvraag", ref: { werkgebied_id: "wg1", deelvraag_id: "d1" }, titel: "Wie betaalt?" };
      (gesprekken.g2 ??= []).push({ rol: "assistant", tekst: "Ik stel een scherpere formulering voor.", ...leeg, run_id: "dv", artefact });
      return route.fulfill({ contentType: "text/event-stream", body: sse([
        { type: "token", content: "Ik stel een scherpere formulering voor." },
        { type: "opgeslagen", run_id: "live", artefact }, { type: "done" }]) });
    }
    return route.fulfill({ contentType: "text/event-stream", body: sse([
      { type: "token", content: "Ik stel 1 begrip voor." },
      { type: "opgeslagen", run_id: "live", artefact: { ...begrippenArtefact, titel: "Live voorstellen" } },
      { type: "done" }]) });
  }
  if (p.endsWith("/weergave")) return route.fulfill({ json: view });
  // Verwijderd: een 404 met wanneer en door wie, zoals de api (`werkgebied_store.niet_gevonden`).
  const weg = (soort) => route.fulfill({ status: 404, json: { detail: { fout: "verwijderd", soort, op: nu, door: "t",
    melding: "Is verwijderd." } } });
  if (p === "/api/artefact-versies" && url.searchParams.get("sleutel") === "werkgebied:wg1")
    return route.fulfill({ json: { sleutel: "werkgebied:wg1", versies: [{ id: "v1", nr: 1, gemaakt: "2026-11-04T09:00:00Z" },
      { id: "v2", nr: 2, gemaakt: "2026-11-05T09:42:00Z" }] } });
  // Een oude en een nieuwere versie van een annotatie en een begrip.
  const oud = { a1: { soort: "annotatie", sleutel: "annotatie:urn:lid1", inhoud: { weergave: { ...view,
      segmenten: [{ ...view.segmenten[0], tekst: "De oude tekst van de opname." }] } } },
    b1: { soort: "begrip", sleutel: "begrip:wg1:b9", inhoud: { relaties: { relaties: [], voorstellen: [] },
      begrip: { ...termijn, inhoud: { ...termijn.inhoud, definitie: "De oude definitie." } } } } };
  if (p === "/api/artefact-versies" && (url.searchParams.get("sleutel") ?? "") in { "annotatie:urn:lid1": 1, "begrip:wg1:b9": 1 }) {
    const a = url.searchParams.get("sleutel").startsWith("annotatie");
    return route.fulfill({ json: { versies: [{ id: a ? "a1" : "b1", nr: 1, gemaakt: "2026-11-04T09:00:00Z" },
      { id: a ? "a2" : "b2", nr: 2, gemaakt: "2026-11-05T09:42:00Z" }] } });
  }
  const oudeVersie = p.match(/^\/api\/artefact-versies\/([ab]1)$/);
  if (oudeVersie?.[1] === "b1") await new Promise((klaar) => setTimeout(klaar, 700));
  if (oudeVersie) return route.fulfill({ json: { id: oudeVersie[1], ...oud[oudeVersie[1]], nr: 1, totaal: 2, gemaakt: "2026-11-04T09:00:00Z",
    vorige: null, volgende: `${oudeVersie[1][0]}2` } });
  const versie = p.match(/^\/api\/artefact-versies\/(v[12])$/);
  if (versie) {
    const een = versie[1] === "v1";
    return route.fulfill({ json: { id: versie[1], soort: "werkgebied", sleutel: "werkgebied:wg1", nr: een ? 1 : 2, totaal: 2,
      gemaakt: een ? "2026-11-04T09:00:00Z" : "2026-11-05T09:42:00Z", vorige: een ? null : "v1", volgende: een ? "v2" : null,
      inhoud: { werkgebied: { ...wg1, aanleiding: een ? "De oude aanleiding." : "De nieuwe aanleiding.", revisie: een ? 1 : 2 },
        bronselectie: { deelvragen: [] } } } });
  }
  if (p === "/api/werkgebieden/wg1" && m === "DELETE") {
    assert.equal(url.searchParams.get("verwachte_revisie"), String(wg1.revisie));
    wg1.verwijderd = true;
    return route.fulfill({ json: { verwijderd: "wg1" } });
  }
  if (p === "/api/werkgebieden/wg1/regels") return route.fulfill({ json: { regels: [] } });
  if (p === "/api/werkgebieden/wg1/regels/hierarchie")
    return route.fulfill({ json: { regels: [], volgorde: [], pijlen: [], basisgegevens: [], signalen: [] } });
  if (p === "/api/werkgebieden/wg1") return wg1.verwijderd ? weg("werkgebied") : route.fulfill({ json: wg1 });
  if (p === "/api/werkgebieden/wg1/begrippen/b9" && m === "DELETE") {
    assert.equal(url.searchParams.get("verwachte_revisie"), String(termijn.revisie));
    termijn.verwijderd = true;
    return route.fulfill({ json: { verwijderd: "b9", hersteld: [] } });
  }
  if (p === "/api/werkgebieden/wg1/begrippen/b9" && termijn.verwijderd) return weg("begrip");
  if (p === "/api/werkgebieden/wg1/bronselectie") {
    // De stand per deelvraag is de voortgang van haar bronselectie (spoor K).
    const actief = wg1.deelvragen.filter((d) => d.status === "actief");
    return route.fulfill({ json: { werkgebied_id: "wg1", naam: wg1.naam, revisie: wg1.revisie, modus: "deelvragen",
      actief: null, volgende: null, alle_klaar: false, zonder_deelvraag: [],
      zoekdekking: { gezocht: false, verouderd: false, volledig: true, onvolledig: [], reden: "" },
      deelvragen: actief.map((d, i) => ({ id: d.id, nr: i + 1, vraag: d.vraag, status: d.bronnen.length ? "in_behandeling" : "niet_gestart",
        fase: "kern", open_punten: [], revisie: 0, opnieuw_bekijken: false, klaar: false,
        // Wat Lex bij d1 vond, als voorstel bij die deelvraag (spoor L: de deelvraag toont de bronselectie).
        kandidaten: d.id === "d1" ? [{ id: kandidaat.id, bron_iri: kandidaat.bron_iri, label: kandidaat.label, rol: "kern",
          bewijs_soorten: [], stand: "voorgesteld" }] : [],
        bronnen: d.bronnen.map((b) => ({ selectie_id: b, bron_iri: "", label: "art. 9 lid 1 Iw", rol: "analyseren" })),
        telling: { voorgesteld: 0, niet_gekozen: 0, uitgesloten: 0, opgenomen: d.bronnen.length }, beoordelen: { mag: false, redenen: [] } })) } });
  }
  const deelvraag = p.match(/^\/api\/werkgebieden\/wg1\/deelvragen\/(d\d)$/);
  if (deelvraag && m === "GET") return route.fulfill({ json: dvDetail(deelvraag[1]) });
  if (deelvraag && m === "PATCH") {
    // De api: overnemen van een verbetering vervangt de oude, op haar plek en met haar koppelingen.
    const body = req.postDataJSON(), d = wg1.deelvragen.find((x) => x.id === deelvraag[1]);
    assert.equal(body.verwachte_revisie, wg1.revisie);
    const oud = wg1.deelvragen.find((x) => x.id === d.vervangt);
    Object.assign(d, { status: body.status, volgorde: oud.volgorde, bronnen: [...oud.bronnen] });
    alleDv[oud.id] = { ...oud, status: "vervangen" };
    wg1.deelvragen = wg1.deelvragen.filter((x) => x !== oud);
    wg1.revisie += 1;
    return route.fulfill({ json: wg1 });
  }
  if (p === "/api/werkgebieden/wg1/kandidaten") return route.fulfill({ json: { kandidaten: [kandidaat], run: null } });
  if (p === "/api/werkgebieden/wg1/bronnen-runs/laatste") return route.fulfill({ json: { run: null } });
  if (p === "/api/werkgebieden/wg1/begrippen-runs/laatste") return route.fulfill({ json: { run } });
  if (p === "/api/werkgebieden/wg1/groepen") return route.fulfill({ json: { run, groepen: [groep], passages: {} } });
  if (p === "/api/werkgebieden/wg1/begrippen" && m === "GET")
    return route.fulfill({ json: { kader_iri: "urn:wa:kader:wg1", begrippen: [], primair: {} } });
  if (p === "/api/werkgebieden/wg1/begrippen/b9") return route.fulfill({ json: termijn });
  if (p === "/api/werkgebieden/wg1/begrippen/b9/voorstellen")
    return route.fulfill({ json: { voorstellen: kaartVoorstellen, runs: {}, schatting: {}, budget: null } });
  if (p === "/api/werkgebieden/wg1/begrippen/b9/voorstellen/v1/overnemen" && m === "POST") {
    assert.equal(req.postDataJSON().verwachte_revisie, termijn.revisie);
    kaartVoorstellen[0].status = "overgenomen";
    // De api leidt de onderbouwing af uit het overgenomen voorstel (spoor M, `definitie_onderbouwing`).
    const w = kaartVoorstellen[0].waarde;
    Object.assign(termijn, { revisie: termijn.revisie + 1,
      inhoud: { ...termijn.inhoud, definitie: w.definitie, definitie_herkomst: "geformuleerd", definitie_door: "lex" },
      definitie_onderbouwing: { voorstel_id: "v1", actie: "scherper", herkomst: "geformuleerd", definitie_bron_iri: "",
        definitie_vindplaats: "", fragmenten: w.fragmenten.map(({ id, ...f }) => ({ ...f, rol: "ondersteunend" })),
        duiding: { soort: "begrip", bereik: "algemeen", voorkeursterm: "", ontbreekt: "" }, onderzoek_id: "O1" } });
    return route.fulfill({ json: termijn });
  }
  if (p === "/api/werkgebieden/wg1/relaties") return route.fulfill({ json: { relaties: [], voorstellen: [] } });
  const gesprek = p.match(/^\/api\/gesprekken\/(g\d)$/);
  if (gesprek && m === "PATCH") {
    // Verplaatsen in de chatkop (spoor G1): het gesprek krijgt een ander werkgebied of wordt los.
    const body = req.postDataJSON();
    patches.push({ id: gesprek[1], ...body });
    if (body.werkgebied_id !== undefined) gesprekWg[gesprek[1]] = body.werkgebied_id;
    return route.fulfill({ json: { id: gesprek[1], titel: "Test", werkgebied_id: gesprekWg[gesprek[1]] ?? "", berichten: [] } });
  }
  if (gesprek) return route.fulfill({ json: { id: gesprek[1], titel: "Test", werkgebied_id: gesprekWg[gesprek[1]] ?? "", berichten: gesprekken[gesprek[1]] ?? [] } });
  if (p === "/api/gesprekken" && m === "POST") {
    // Een nieuw gesprek vanuit een werkgebied hoort er meteen bij.
    gesprekWg.g2 = req.postDataJSON().werkgebied_id ?? "";
    return route.fulfill({ status: 201, json: { id: "g2", titel: "", werkgebied_id: gesprekWg.g2, berichten: [] } });
  }
  if (p === "/api/gesprekken/g2/berichten" && m === "POST") {
    (gesprekken.g2 ??= []).push({ ...leeg, ...req.postDataJSON() });
    return route.fulfill({ json: { id: gesprekken.g2.length } });
  }
  if (p === "/api/gesprekken") return route.fulfill({ json: [{ id: "g1", titel: "Test", aantal_berichten: 5 }] });
  if (p.includes("/verbruik")) return route.fulfill({ json: { actief: false, geblokkeerd: false } });
  if (p.endsWith("/capabilities")) return route.fulfill({ json: { samenhang: metGraaf } });
  if ((p.endsWith("/annotatie/v2/samenhang") || p.endsWith("/annotatie/v2/samenhang/antwoord"))) return route.fulfill({ json: { doel: "urn:lid1", knopen: [{ id: "urn:lid1", soort: "lid", label: "Lid 1",
    tekst: "", klasse: "", lifecycle: "", element_id: "", bwb_id: "BWBR0004770", artikel: "9", lid: "1", rand: false }], relaties: [] } });
  return route.fulfill({ json: p.endsWith("/berichten") && m === "POST" ? { id: 1 } : [] });
});

// In de kolomvariant is het paneel een `section` met een naam (niet modaal), dus de rol `region`.
// Een verzameling heet naar haar soort, nooit naar het werkgebied (7 nov 2026): de bewaarde titel "Invordering" telt niet.
const begrippenPaneel = () => page.getByRole("region", { name: "Begripsvoorstellen", exact: true });
const begrippenChip = () => page.locator('button[data-artefact-soort="begrippen"]');

try {
  // --- Na herladen: drie soorten, elk met zijn eigen kaart ---
  await page.goto(`${base}/workbench?gesprek=g1`);
  // Wachten op de tekst, niet alleen op de knop: op een koude server staat de chip er even leeg.
  await begrippenChip().filter({ hasText: /Begripsvoorstellen[\s\S]*beoordelen/ }).waitFor();
  assert.doesNotMatch(await begrippenChip().first().innerText(), /Invordering/, "de chip noemt het werkgebied niet");
  const regels = page.locator('[data-artefact-soort="regels"]');
  assert.equal(await regels.count(), 1, "de kaart van de afleidingsregels hoort er te staan");
  assert.equal(await regels.evaluate((el) => el.tagName), "BUTTON", "afleidingsregels openen naast het gesprek (R2)");
  await regels.click();
  const regelsPaneel = page.getByRole("region", { name: "Afleidingsregels", exact: true });
  await regelsPaneel.locator("[data-regel-keten-lijst]").getByText("Nog geen afleidingsregels", { exact: false }).waitFor();
  assert.equal(zonderVanuit(await paginaHref(regelsPaneel)),
    "/werkgebieden/wg1/artefacten/regels");
  await regelsPaneel.getByRole("button", { name: "Sluiten" }).click();
  await regelsPaneel.waitFor({ state: "detached" });

  // --- Begrippen openen: de voorstellen van Lex in het paneel ---
  await begrippenChip().click();
  await begrippenPaneel().waitFor();
  await begrippenPaneel().getByText("belastingschuldige", { exact: true }).first().waitFor();
  assert.equal(await begrippenPaneel().getByText("eerdere ronde van Lex", { exact: false }).count(), 0,
    "de chip wijst naar de laatste ronde: geen melding");
  // F3e: geen Lex-knoppen in het paneel; starten en meedenken vraag je in het gesprek.
  for (const naam of ["Stel begrippen voor", "Opnieuw voorstellen", /^Laat Lex meedenken/])
    assert.equal(await begrippenPaneel().getByRole("button", { name: naam }).count(), 0, String(naam));
  assert.equal(zonderVanuit(await paginaHref(begrippenPaneel())),
    "/werkgebieden/wg1/artefacten/begrippen");
  assert.equal(await begrippenPaneel().locator('button[aria-expanded]').filter({ hasText: "Voorstellen van Lex" }).count(), 0,
    "in het paneel is de strook niet in te klappen");
  // Spoor H4: per term één rij naar de pagina van de term; geen reviewlijst en geen sneltoetsen in het paneel.
  assert.equal(await begrippenPaneel().locator('[data-term="belastingschuldige"] a').getAttribute("href"),
    "/werkgebieden/wg1/artefacten/begrippen/term/belastingschuldige");
  assert.equal(await begrippenPaneel().locator("[data-review-item]").count(), 0);
  await begrippenPaneel().locator('[data-term="belastingschuldige"]').hover();
  await page.keyboard.press("a");
  assert.equal(requests.filter((r) => r.p.includes("/groepen/")).length, 0, "een letter beslist niets");

  // --- Een annotatie openen sluit de begrippen: er staat één artefact open ---
  await page.locator("button", { hasText: "Invorderingswet – artikel 9 lid 1" }).first().click();
  await page.locator('[data-tour="wettekst"]').waitFor();
  assert.equal(await begrippenPaneel().count(), 0, "het begrippenpaneel hoort dicht te gaan");

  // De begrippen staan als tab ernaast (het bronvenster, PR 3b): de annotatie sluiten brengt de buur terug.
  assert.equal(await page.locator("[data-paneel-tab]").count(), 2, "twee tabs: begrippen en de annotatie");
  await page.getByRole("button", { name: "Sluiten" }).first().click();
  await begrippenPaneel().waitFor();

  // --- Alles dicht: de balk brengt het laatste artefact terug (de begrippen staan het laatst) ---
  await begrippenPaneel().getByRole("button", { name: "Sluiten" }).click();
  const balk = page.locator("button", { hasText: /^Begripsvoorstellen\s*Openen$/ });
  await balk.waitFor();
  assert.doesNotMatch(await balk.innerText(), /Invordering|· begripsvoorstellen/, "geen werkgebiednaam en geen dubbele soort in de balk");
  // Intussen deed Lex een nieuwe ronde: het paneel toont die, en zegt dat de chip ouder is.
  run.id = "r2";
  await balk.click();
  await begrippenPaneel().waitFor();
  await begrippenPaneel().getByText("Dit gesprek wijst naar een eerdere ronde van Lex", { exact: false }).waitFor();
  run.id = "r1";
  await begrippenPaneel().getByRole("button", { name: "Sluiten" }).click();
  await balk.waitFor();

  // --- Eén begrip (F3d): de chip heet "Begrip" en opent de leesweergave, zonder Lex-knoppen ---
  await page.goto(`${base}/workbench?gesprek=g3`);
  const begripChip = page.locator('button[data-artefact-soort="begrip"]', { hasText: "Termijn" });
  await begripChip.waitFor();
  assert.match(await begripChip.innerText(), /Termijn[\s\S]*Begrip · beoordelen/);
  await begripChip.click();
  const begripPaneel = page.getByRole("region", { name: "Begrip: Termijn" });
  await begripPaneel.locator("[data-begrip-paneel=b9]").waitFor();
  assert.equal(await begripPaneel.getByRole("button", { name: /Bedenk voorbeelden|Zoek de brondefinitie/ }).count(), 0,
    "het paneel is voor beoordelen: geen Lex-knoppen");
  assert.equal(zonderVanuit(await paginaHref(begripPaneel)),
    "/werkgebieden/wg1/begrippen/b9");
  // Het open voorstel van Lex staat erin en wordt overgenomen: een nieuwe revisie.
  await begripPaneel.locator('[data-voorstel="v1"]').waitFor();
  if (process.env.SCREENSHOT_DIR) await page.screenshot({ path: `${process.env.SCREENSHOT_DIR}/begrippaneel.png` });
  // Dezelfde indeling op elke plek (`SplitDetail`, melding gebruiker 23 nov 2026): naast het gesprek onder elkaar,
  // vergroot de beoordeling in een zijkolom ernaast.
  const kolommen = async () => begripPaneel.locator("[data-split-detail]").first().evaluate((el) => {
    const [h, z] = [el.children[0].getBoundingClientRect(), el.children[1].getBoundingClientRect()];
    return z.left >= h.right - 1 ? "naast" : "onder";
  });
  assert.equal(await kolommen(), "onder", "het begrip naast het gesprek: onder elkaar");
  await begripPaneel.locator("[data-kop-gereedschap]").getByRole("button", { name: "Vergroten", exact: true }).click();
  await page.locator('[data-zijpaneel="vergroot"]').waitFor();
  assert.equal(await kolommen(), "naast", "het begrip vergroot: de zijkolom ernaast");
  if (process.env.SCREENSHOT_DIR) await page.screenshot({ path: `${process.env.SCREENSHOT_DIR}/begrippaneel-vergroot.png` });
  await begripPaneel.locator("[data-kop-gereedschap]").getByRole("button", { name: "Verkleinen", exact: true }).click();
  await page.locator('[data-zijpaneel="open"]').waitFor();
  await begripPaneel.locator('[data-voorstel="v1"]').getByRole("button", { name: /^Overnemen/ }).click();
  await begripPaneel.getByText("Overgenomen van Lex", { exact: false }).waitFor();
  // Eerst tot het voorstel weg is: vlak na het overnemen staat de definitie kort twee keer in beeld (in het begrip en in
  // het voorstel dat nog sluit), en een strikte locator faalt dan op twee elementen (poort 3 dec 2026, onder belasting).
  await begripPaneel.locator('[data-voorstel="v1"]').waitFor({ state: "detached" });
  await enkel(begripPaneel.locator("[data-begrip-lees]").getByText("Het tijdvak waarbinnen betaald moet zijn."));
  assert.equal(await begripPaneel.locator('[data-voorstel="v1"]').count(), 0, "een overgenomen voorstel is niet meer open");
  // Spoor M: na het overnemen blijft zichtbaar waarop de definitie rust – de fragmenten, met een link naar de bepaling.
  const onderbouwing = begripPaneel.locator("[data-begrip-lees] [data-definitie-onderbouwing]");
  assert.match(await onderbouwing.locator("summary").innerText(), /Rust op 2 fragmenten uit de bron – via een voorstel van Lex/);
  await onderbouwing.locator("summary").click();
  await onderbouwing.getByText("“binnen de termijn”", { exact: false }).waitFor();
  assert.equal(await onderbouwing.getByRole("link").first().getAttribute("href"),
    "/bronnen?bron_iri=urn%3Abwb%3ABWBR0004770%3Aartikel%3A9%3Alid%3A1&werkgebied=wg1");
  await onderbouwing.getByText("Lex duidt dit als een begrip (algemeen)").waitFor();
  // Spoor I2: er is nu een definitie maar nog geen uitleg; in het paneel staat *Vraag Lex* alleen in de kop (ontdubbelen
  // PR 5), niet bij het veld.
  await begripPaneel.getByText("Nog geen uitleg.").waitFor();
  assert.equal(await begripPaneel.locator("[data-vraag-lex]").count(), 1, "één Vraag Lex, in de kop");
  assert.equal(await begripPaneel.locator('[data-paneel-kop] [data-vraag-lex="begrip"]').count(), 1);
  // Een eigen bewerking: sluiten vraagt eerst, net als een tabwissel in het werkgebied.
  await begripPaneel.getByRole("button", { name: "Betekenis bewerken" }).click();
  await begripPaneel.getByLabel(/^Uitleg/).fill("Nog niet bewaard");
  await begripPaneel.getByRole("button", { name: "Sluiten" }).first().click();
  await begripPaneel.getByRole("button", { name: "Blijf hier" }).click();
  assert.equal(await begripPaneel.getByLabel(/^Uitleg/).inputValue(), "Nog niet bewaard");
  // FB-05: een wissel vanuit het gesprek (hier de chip, die het paneel opnieuw opent) vraagt net zo goed eerst.
  await begripChip.click();
  await begripPaneel.getByRole("button", { name: "Toch wisselen" }).waitFor();
  await begripPaneel.getByRole("button", { name: "Blijf hier" }).click();
  assert.equal(await begripPaneel.getByLabel(/^Uitleg/).inputValue(), "Nog niet bewaard", "de wissel gooide de invoer niet weg");
  await begripPaneel.getByRole("button", { name: "Sluiten" }).first().click();
  await begripPaneel.getByRole("button", { name: "Toch sluiten" }).click();
  await page.locator("button", { hasText: "· begrip" }).waitFor();

  // --- UI-08: een half getypte vraag blijft per gesprek bewaard, ook na een ander gesprek of herladen ---
  await page.goto(`${base}/workbench`);
  const invoer = page.getByRole("textbox").last();
  await invoer.fill("Half getypt");
  await page.goto(`${base}/workbench?gesprek=g3`);
  await begripChip.waitFor();
  assert.equal(await page.getByRole("textbox").last().inputValue(), "", "een ander gesprek heeft zijn eigen concept");
  await page.goto(`${base}/workbench`);
  await page.waitForFunction(() => [...document.querySelectorAll("textarea")].some((t) => t.value === "Half getypt"));

  // --- Live: een beurt die begrippen oplevert, opent het paneel ---
  await invoer.fill("Stel begrippen voor");
  await invoer.press("Enter");
  await begrippenPaneel().waitFor();
  assert.equal(await page.evaluate(() => Object.keys(sessionStorage).filter((k) => k.startsWith("lex.concept.")).length), 0,
    "versturen wist het concept");
  await page.locator('button[data-artefact-soort="begrippen"]', { hasText: "Begripsvoorstellen" }).last().waitFor();
  assert.equal(await page.locator('[data-artefact-soort="begrippen"]', { hasText: "Live voorstellen" }).count(), 0,
    "de bewaarde titel van een verzameling komt niet in beeld");

  // --- Vanuit een werkgebied: de context reist mee met elke beurt ---
  runs.length = 0;
  await page.goto(`${base}/workbench?werkgebied=wg1`);
  const balk2 = page.locator("[data-werkgebied=wg1]");
  await balk2.getByRole("link", { name: "Invordering" }).waitFor();
  assert.equal(await balk2.getByRole("button", { name: "Acties voor dit gesprek" }).count(), 0,
    "een nieuw gesprek heeft nog geen menu: er valt niets te archiveren");
  await balk2.getByRole("button", { name: "Bronnen" }).waitFor();
  // De handelingen op het werkgebied staan als suggesties boven het invoerveld, zonder chip.
  const suggesties = page.locator('[data-testid="vraag-suggesties"][data-suggesties-van="werkgebied"]');
  await suggesties.waitFor();
  await page.setViewportSize({ width: 960, height: 800 });
  assert.ok((await suggesties.boundingBox()).height <= 48, "de suggesties blijven één rij, ook in een smalle chat");
  // Een plaatshouder die op een telefoon afbreekt, houdt zijn hoogte niet na het verbreden.
  await page.setViewportSize({ width: 300, height: 800 });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.waitForFunction(() => document.querySelector("[data-tour=invoer] textarea").offsetHeight <= 44);
  await suggesties.getByRole("button", { name: "Stel begrippen voor" }).click();
  await begrippenPaneel().waitFor();
  assert.equal(runs[0]?.werkgebied_id, "wg1", "de beurt hoort het werkgebied te dragen");
  assert.equal(runs[0]?.question, "Stel begrippen voor");
  assert.equal(runs[0]?.actie, "begrippen_voorstellen", "de suggestie is een vaste handeling, geen tekstpatroon (F3c)");
  // Typen laat de suggesties wijken.
  await page.getByRole("textbox").last().fill("Een eigen vraag");
  await suggesties.waitFor({ state: "detached" });
  await page.getByRole("textbox").last().fill("");

  // --- Eén deelvraag (F3d): Vraag Lex → suggestie → paneel → overnemen → herladen ---
  // *Vraag Lex* bij een deelvraag (buiten de werkplek een link: `vraagUrl`) zet haar als onderwerp.
  await page.goto(`${base}/workbench?werkgebied=wg1&vraag=deelvraag:d1&vraag_label=${encodeURIComponent("Wie betaalt?")}`);
  await page.locator('[data-onderwerp="deelvraag"]').waitFor();
  const dvSuggesties = page.locator('[data-testid="vraag-suggesties"][data-suggesties-van="deelvraag"]');
  assert.deepEqual(await dvSuggesties.locator("button").evaluateAll((bs) => bs.map((b) => b.dataset.actie)),
    ["deelvraag_herformuleren", "deelvraag_splitsen", "bronselectie", "bepaling_toevoegen", "deelvragen_annoteren", "dekking"]);
  runs.length = 0;
  await dvSuggesties.getByRole("button", { name: "Formuleer scherper" }).click();
  const dvPaneel = page.getByRole("region", { name: "Deelvraag: Wie betaalt?" });
  await dvPaneel.locator("[data-deelvraag-paneel=d1]").waitFor();
  assert.equal(runs[0]?.actie, "deelvraag_herformuleren");
  assert.deepEqual(runs[0]?.onderwerp, { soort: "deelvraag", werkgebied_id: "wg1", id: "d1", label: "Wie betaalt?" });
  // De kandidaat die Lex bij deze deelvraag vond, en de bron die er al bij hoort.
  await dvPaneel.getByText("art. 10 Iw").first().waitFor();
  await dvPaneel.locator("[data-bron=s1]").waitFor();
  const voorstel = dvPaneel.locator('[data-voorstel-deelvraag="d2"]');
  await voorstel.getByText("Vervangt “Wie betaalt?”").waitFor();
  await voorstel.getByRole("button", { name: "Overnemen: Wie is de belastingschuldige?" }).click();
  await dvPaneel.getByText("Deelvraag vervangen", { exact: false }).waitFor();
  assert.equal(wg1.deelvragen.find((d) => d.id === "d2").status, "actief");
  // Na herladen: de chip opent het paneel van d1, dat zegt dat ze vervangen is en de opvolger opent.
  await page.goto(`${base}/workbench?gesprek=g2`);
  const dvChip = page.locator('button[data-artefact-soort="deelvraag"]');
  await dvChip.waitFor();
  await dvChip.click();
  await dvPaneel.locator('[data-deelvraag-paneel=d1][data-status="vervangen"]').waitFor();
  await dvPaneel.locator("[data-opvolger=d2]").click();
  await page.getByRole("region", { name: "Deelvraag: Wie is de belastingschuldige?" }).locator("[data-deelvraag-paneel=d2]").waitFor();

  // --- Naar recente gesprekken (spoor G1): het gesprek wordt los, en een beurt draagt geen werkgebied ---
  runs.length = 0;
  await page.goto(`${base}/workbench?werkgebied=wg1`);
  const invoer3 = page.getByRole("textbox").last();
  await invoer3.fill("Wat valt hieronder?");
  await invoer3.press("Enter");
  for (let i = 0; i < 50 && runs.length < 1; i++) await page.waitForTimeout(100);
  assert.equal(gesprekWg.g2, "wg1", "een gesprek vanuit een werkgebied wordt eraan gekoppeld");
  await balk2.getByRole("button", { name: "Acties voor dit gesprek" }).click();
  await page.getByRole("menuitem", { name: "Naar recente gesprekken" }).click();
  await balk2.waitFor({ state: "detached" });
  await page.locator("[data-chatkop]").getByText("Los gesprek").waitFor();
  assert.deepEqual(patches.at(-1), { id: "g2", werkgebied_id: "" });
  assert.ok(!new URL(page.url()).searchParams.has("werkgebied"), "los haalt het werkgebied uit de URL");
  runs.length = 0;
  const invoer2 = page.getByRole("textbox").last();
  await invoer2.fill("Stel begrippen voor");
  await invoer2.press("Enter");
  for (let i = 0; i < 50 && runs.length < 1; i++) await page.waitForTimeout(100);
  assert.equal(runs[0]?.werkgebied_id, undefined, "een los gesprek draagt geen werkgebied meer");

  // --- Verwijderen in het paneel, zoals een annotatie: begrip en werkgebied, daarna de verwijderd-stand ---
  // De versiekiezer bij een annotatie: de oude tekst, vergrendeld, zonder graaf en zonder afronden of verwijderen; Nu geeft
  // de bediening terug. Bij een begrip de oude definitie, zonder bewerken.
  metGraaf = true;
  await page.goto(`${base}/workbench?gesprek=g7`);
  await page.locator("button", { hasText: "Invorderingswet – artikel 9 lid 1" }).first().click();
  const ap = page.locator("[data-artefact-schil]");
  await ap.locator("[data-versiekiezer]").getByText("Versie 1 van 2").waitFor();
  await ap.getByText("De oude tekst van de opname.").waitFor();
  assert.equal(await inKopMenu(ap, (m) => m.getByRole("menuitem", { name: "Annotatie verwijderen" }).count()), 0, "een oude annotatie is niet te verwijderen");
  assert.equal(await ap.getByRole("tab", { name: "Graaf", exact: true }).count(), 0, "een oude annotatie heeft geen graaf");
  assert.equal(await ap.getByText("op slot", { exact: false }).count(), 0, "geen uitleg over heropenen");
  await ap.locator("[data-oude-versie]").getByRole("button", { name: "Ga naar de huidige versie" }).click();
  await ap.locator('[data-versiekiezer][data-versie-plek="nu"]').waitFor();
  await inKopMenu(ap, (m) => m.getByRole("menuitem", { name: "Annotatie verwijderen" }).waitFor());
  await ap.getByText("De ontvanger stelt de belastingschuldige in kennis.").waitFor();
  // Op Nu naar de graaf en terug: de kiezer blijft op Nu (hij wordt daar opnieuw gemonteerd).
  await ap.getByRole("tab", { name: "Graaf", exact: true }).click();
  await ap.locator('[data-versiekiezer][data-versie-plek="nu"]').waitFor();
  await ap.getByRole("tab", { name: "Tekst", exact: true }).click();
  await ap.locator('[data-versiekiezer][data-versie-plek="nu"]').waitFor();
  metGraaf = false;
  await page.locator('button[data-artefact-soort="begrip"]', { hasText: "Termijn" }).click();
  const bv = page.getByRole("region", { name: "Begrip: Termijn" });
  // Zolang de kiezer de versie laadt (de mock wacht even) is er niets te exporteren: het zou de stand van nu zijn.
  await bv.locator("[data-artefact]").waitFor();
  // In ⋯ staat dan alleen *Openen als pagina* (de pagina hangt niet van de versie af). Alleen toetsen als de kiezer na
  // het lezen nog laadt: dan las het menu een stand van vóór de versie.
  const kopRegels = await inKopMenu(bv, (m) => m.getByRole("menuitem").allInnerTexts());
  if (!await bv.locator("[data-versiekiezer]").getByText("Versie 1 van 2").count())
    assert.deepEqual(kopRegels.map((t) => t.trim()), ["Openen als pagina"], "geen export voordat de versie vaststaat");
  await bv.locator("[data-versiekiezer]").getByText("Versie 1 van 2").waitFor();
  await bv.locator("[data-begrip-paneel][data-alleen-lezen]").getByText("De oude definitie.").waitFor();
  assert.equal(await bv.getByRole("button", { name: "Betekenis bewerken" }).count(), 0, "een oude versie is niet te bewerken");
  assert.equal(await inKopMenu(bv, (m) => m.getByRole("menuitem", { name: "Begrip verwijderen" }).count()), 0);
  await bv.locator("[data-oude-versie]").getByRole("button", { name: "Ga naar de huidige versie" }).click();
  await bv.getByRole("button", { name: "Betekenis bewerken" }).waitFor();

  await page.goto(`${base}/workbench?gesprek=g3`);
  await page.locator('button[data-artefact-soort="begrip"]', { hasText: "Termijn" }).click();
  const bp = page.getByRole("region", { name: "Begrip: Termijn" });
  await bp.locator("[data-paneel-kop] [data-meer-knop]").click();
  await bp.getByRole("menuitem", { name: "Begrip verwijderen" }).click();
  await bp.getByRole("menuitem", { name: /verwijderen/i }).click();
  await bp.locator("[data-verwijderd]").getByText("Dit begrip is verwijderd op 15 okt 2026 door t.").waitFor();
  // De versiekiezer: de chip van beurt 1 opent versie 1 van 2, alleen lezen; › en ‹ bladeren, Ga naar de huidige versie
  // toont Nu met de knoppen; de chip van de laatste beurt opent meteen Nu.
  await page.goto(`${base}/workbench?gesprek=g6`);
  const chips6 = page.locator('button[data-artefact-soort="werkgebied"]');
  await chips6.first().click();
  const vp = page.getByRole("region", { name: "Werkgebied: Invordering" });
  const kiezer = vp.locator("[data-versiekiezer]");
  await kiezer.getByText("Versie 1 van 2").waitFor();
  await vp.locator("[data-oude-versie]").getByText("alleen lezen", { exact: false }).waitFor();
  await vp.locator("[data-werkgebied-inhoud][data-alleen-lezen]").getByText("De oude aanleiding.").waitFor();
  assert.equal(await inKopMenu(vp, (m) => m.getByRole("menuitem", { name: "Werkgebied verwijderen" }).count()), 0, "een oude versie heeft geen knoppen");
  await kiezer.getByRole("button", { name: "Naar de huidige versie", exact: true }).count().then((n) => assert.equal(n, 0));
  await kiezer.getByRole("button", { name: "Volgende versie" }).click();
  await kiezer.getByText("Versie 2 van 2").waitFor();
  await vp.getByText("De nieuwe aanleiding.").waitFor();
  await kiezer.getByRole("button", { name: "Naar de huidige versie", exact: true }).click();
  await kiezer.getByText("Nu", { exact: true }).waitFor();
  await inKopMenu(vp, (m) => m.getByRole("menuitem", { name: "Werkgebied verwijderen" }).waitFor());
  assert.equal(await vp.locator("[data-oude-versie]").count(), 0);
  await kiezer.getByRole("button", { name: "Vorige versie" }).click();
  await kiezer.getByText("Versie 2 van 2").waitFor();
  await vp.locator("[data-oude-versie]").getByRole("button", { name: "Ga naar de huidige versie" }).click();
  await vp.locator('[data-versiekiezer][data-versie-plek="nu"]').waitFor();
  // De chip van de laatste beurt is het werk van nu.
  await chips6.nth(1).click();
  await vp.locator('[data-versiekiezer][data-versie-plek="nu"]').locator("[data-laatste-versie]", { hasText: "laatste versie van Lex: 5 nov" }).waitFor();
  await inKopMenu(vp, (m) => m.getByRole("menuitem", { name: "Werkgebied verwijderen" }).waitFor());

  // Werkgebied: g5 hoort bij wg1, dus de werkplek staat erin; na verwijderen wordt het gesprek los.
  await page.goto(`${base}/workbench?gesprek=g5`);
  await balk2.waitFor();
  await page.locator('button[data-artefact-soort="werkgebied"]').click();
  const wp = page.getByRole("region", { name: "Werkgebied: Invordering" });
  await wp.locator("[data-werkgebied-inhoud]").waitFor();
  assert.equal(await wp.locator("[data-versiekiezer]").count(), 0, "een bericht zonder versie heeft geen kiezer");
  // Kopiëren en exporteren in het menu ⋯ van elke paneelkop (8 nov 2026): het dossier als Markdown, als bestand.
  await wp.locator("[data-paneel-kop] [data-meer-knop]").click();
  const [md] = await Promise.all([page.waitForEvent("download"), page.locator("[data-markdown=md]").click()]);
  assert.match(md.suggestedFilename(), /^invordering.*\.md$/);
  const mdTekst = await (await import("node:fs/promises")).readFile(await md.path(), "utf8");
  assert.match(mdTekst, /^# Invordering/);
  await page.locator("[data-markdown=kopie]").count().then((n) => assert.equal(n, 0, "het menu sluit na de download"));
  await wp.locator("[data-paneel-kop] [data-meer-knop]").click();
  await wp.getByRole("menuitem", { name: "Werkgebied verwijderen" }).click();
  await wp.getByRole("menuitem", { name: "Verwijderen?", exact: true }).click();
  await wp.locator("[data-verwijderd]").getByText("Dit werkgebied is verwijderd op 15 okt 2026 door t.").waitFor();
  await balk2.waitFor({ state: "detached" });
  // Een oud gesprek dat het opent, krijgt dezelfde stand in plaats van een fout.
  await page.goto(`${base}/workbench?gesprek=g5`);
  await page.locator('button[data-artefact-soort="werkgebied"]').click();
  await wp.locator("[data-verwijderd]").waitFor();
  assert.equal(await wp.getByText("kon niet worden geladen", { exact: false }).count(), 0);

  assert.deepEqual(errors, []);
  console.log("Browser OK: begrippenartefact na herladen en live, één artefact tegelijk, laatste-artefactbalk, het regelpaneel, begrip- en deelvraagpaneel, suggesties, werkgebiedcontext in de werkplek, verwijderen in het begrip- en werkgebiedpaneel, Markdown uit de paneelkop, de versiekiezer.");
} finally {
  await browser.close();
}
