// Meting scenario-opzet (G10c) op acceptatie: per geval een intake tot en met de deelvragen-kaart, dan afbreken.
// Gebruik (WETSANALYSE_ACC_URL en WETSANALYSE_ACC_TOKEN in de omgeving): node meting.mjs <uitmap> [ids...] [--tot scenario|deelvragen]
import { AcceptatieClient, controleerUrl } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/client.js";
import { lexStart } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/beurt.js";
import fs from "node:fs";

const SET = new URL("../../../../tools/graph-qa/eval/scenario_opzet.jsonl", import.meta.url).pathname;
const args = process.argv.slice(2);
const uit = args[0];
const totIdx = args.indexOf("--tot");
const tot = totIdx >= 0 ? args[totIdx + 1] : "deelvragen";
const zonder = args.includes("--zonder");
const aanmaken = args.includes("--aanmaken");
const ids = args.slice(1).filter((a, i, l) => a !== "--tot" && l[i - 1] !== "--tot" && a !== "--zonder" && a !== "--aanmaken");
fs.mkdirSync(uit, { recursive: true });
const c = new AcceptatieClient(controleerUrl(process.env.WETSANALYSE_ACC_URL), process.env.WETSANALYSE_ACC_TOKEN.trim());
const gevallen = fs.readFileSync(SET, "utf8").split("\n").filter((r) => r.trim() && !r.startsWith("#")).map((r) => JSON.parse(r))
  .filter((g) => !ids.length || ids.includes(g.id));
const PREFIX = "acc-test-2026-12-08-so";

async function verbruik() { return (await c.bff("GET", "/api/account/verbruik")).data.gebruikt; }

async function beurt(conv, vraag, intake_actie) {
  const r = await lexStart(c, { vraag, conversation_id: conv, ...(intake_actie ? { intake_actie } : {}) });
  const runId = r.data?.run_id;
  if (!runId) throw new Error("geen run: " + JSON.stringify(r).slice(0, 400));
  let vanaf = 0, events = [], tekst = "";
  for (let i = 0; i < 6; i++) {
    const e = await c.runEvents(runId, vanaf, 110);
    events.push(...e.events); tekst += e.tekst; vanaf = e.vanaf + 1;
    if (e.klaar) break;
  }
  const kaart = [...events].reverse().find((e) => e.type === "vraagkaart")?.vraagkaart;
  const meting = events.find((e) => e.type === "meting");
  return { runId, kaart, tekst, meting, events };
}

const samen = {};
for (const g of gevallen) {
  const v0 = await verbruik();
  const conv = (await c.bff("POST", "/api/gesprekken", { titel: `${PREFIX}${zonder ? "-zonder" : ""}${aanmaken ? "-aanmaken" : ""} ${g.id}` })).data.id;
  const log = [];
  let b = await beurt(conv, "Kunnen we een werkgebied samenstellen?");
  const res = { id: g.id, conv, runs: {} };
  for (let n = 0; n < 15 && b.kaart; n++) {
    const k = b.kaart;
    log.push({ stap: k.stap, run: b.runId, tekst: b.tekst, invoer: b.meting?.invoer, uitvoer: b.meting?.uitvoer });
    const basis = { intake_id: k.intake_id, stap: k.stap, ...(typeof k.deel === "number" ? { deel: k.deel } : {}) };
    if (k.stap === "scenario") { res.scenario_kaart = k; res.runs.scenario = b.runId; res.scenario_tekst = b.tekst; }
    if (k.stap === "deelvragen") { res.deelvragen_kaart = k; res.runs.deelvragen = b.runId; res.deelvragen_tekst = b.tekst; }
    if (k.stap === tot && !aanmaken) break;
    if (aanmaken && k.soort === "samenvatting") { res.samenvatting = k; b = await beurt(conv, "Aanmaken", { ...basis, actie: "aanmaken" }); res.aanmaken = { tekst: b.tekst, events: b.events.filter((e) => !["token","bronstand"].includes(e.type)) }; b.kaart = null; break; }
    if (aanmaken && k.stap === "deelvragen") { b = await beurt(conv, "Deze deelvragen", { ...basis, actie: "antwoord", keuzes: k.opties.map((o) => o.waarde) }); continue; }
    let actie, vraag;
    if (k.stap === "naam") { actie = { ...basis, actie: "antwoord", tekst: `${PREFIX}${aanmaken ? "-aanmaken" : ""} ${g.id}` }; vraag = actie.tekst; }
    else if (k.stap === "analysevraag") { actie = { ...basis, actie: "antwoord", tekst: g.analysevraag }; vraag = g.analysevraag; }
    else if (k.stap === "praktijkvoorbeeld") { actie = { ...basis, actie: "antwoord", tekst: g.praktijkvoorbeeld }; vraag = g.praktijkvoorbeeld; }
    else if (k.stap === "scenario" && !zonder) {
      const opzet = k.scenario || {};
      actie = { ...basis, actie: "antwoord", scenario: { stappen: opzet.stappen || [], rechtssubject: opzet.rechtssubject || {} } };
      vraag = "Neem de opzet over";
    }
    else { actie = { ...basis, actie: "overslaan" }; vraag = "Sla over"; }
    b = await beurt(conv, vraag, actie);
  }
  // afbreken: niets aanmaken
  if (b.kaart) await beurt(conv, "Stop", { intake_id: b.kaart.intake_id, stap: b.kaart.stap, actie: "afbreken" });
  res.log = log;
  res.tokens = (await verbruik()) - v0;
  fs.writeFileSync(`${uit}/${g.id}.json`, JSON.stringify(res, null, 1));
  console.log(g.id, "tokens", res.tokens, "stappen", log.map((l) => l.stap).join(">"));
}
