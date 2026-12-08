// Meting 5c: één beurt van *vul het scenario aan uit de analyse*, of een klik op de vraagkaart.
// Gebruik: node beurt.mjs <uitmap> <label> <werkgebied_id> <gesprek_id|nieuw> <vraag> [intake_actie-json]
import { AcceptatieClient, controleerUrl } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/client.js";
import { lexStart } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/beurt.js";
import fs from "node:fs";
const [uit, label, wg, gesprekArg, vraag, actieJson] = process.argv.slice(2);
const c = new AcceptatieClient(controleerUrl(process.env.WETSANALYSE_ACC_URL), process.env.WETSANALYSE_ACC_TOKEN.trim());
const verbruik = async () => (await c.bff("GET", "/api/account/verbruik")).data.gebruikt;
let conv = gesprekArg;
if (conv === "nieuw") conv = (await c.bff("POST", "/api/gesprekken", { titel: "acc-test-2026-12-08-scenario-aanvullen", werkgebied_id: wg })).data.id;
const v0 = await verbruik(); const t0 = Date.now();
const r = await lexStart(c, { vraag, conversation_id: conv, werkgebied_id: wg, ...(actieJson ? { intake_actie: JSON.parse(actieJson) } : {}) });
const runId = r.data?.run_id;
if (!runId) throw new Error("geen run: " + JSON.stringify(r).slice(0, 600));
let vanaf = 0, events = [], tekst = "", klaar = false;
for (let i = 0; i < 40 && !klaar; i++) {
  const e = await c.runEvents(runId, vanaf, 110);
  events.push(...e.events); tekst += e.tekst; vanaf = e.vanaf + 1; klaar = e.klaar;
}
const tokens = (await verbruik()) - v0;
const kaart = events.find((e) => e.type === "vraagkaart")?.vraagkaart ?? null;
const artefact = events.find((e) => e.type === "artefact")?.artefact ?? null;
const meting = events.find((e) => e.type === "meting") ?? null;
const status = events.filter((e) => e.type === "status" || e.type === "stap").map((e) => e.content ?? e.tekst ?? e.bericht ?? e);
const res = { label, conv, runId, klaar, seconden: Math.round((Date.now() - t0) / 1000), tokens, tekst, kaart, artefact, meting, status,
  soorten: [...new Set(events.map((e) => e.type))] };
fs.writeFileSync(`${uit}/${label}.json`, JSON.stringify(res, null, 1));
console.log(JSON.stringify({ label, conv, klaar, seconden: res.seconden, tokens, artefact, kaart, soorten: res.soorten }, null, 1));
console.log("--- tekst ---\n" + tekst);
