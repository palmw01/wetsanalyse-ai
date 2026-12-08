// Meting regie langs het scenario (fase 4d, G11), stap 2: één klik op *Werk dit werkgebied uit* (of de bevestiging
// ervan), volgen tot de beurt klaar is, en de stand van de regie lezen.
// Gebruik: node stap.mjs <uitmap> <werkgebied_id> <gesprek_id|nieuw> <label> [plan_id]
import { AcceptatieClient, controleerUrl } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/client.js";
import { lexStart } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/beurt.js";
import fs from "node:fs";

const [uit, wg, gesprekArg, label, planId] = process.argv.slice(2);
const c = new AcceptatieClient(controleerUrl(process.env.WETSANALYSE_ACC_URL), process.env.WETSANALYSE_ACC_TOKEN.trim());
const verbruik = async () => (await c.bff("GET", "/api/account/verbruik")).data.gebruikt;

const v0 = await verbruik();
const t0 = Date.now();
let conv = gesprekArg;
if (conv === "nieuw") {
  conv = (await c.bff("POST", "/api/gesprekken", { titel: "acc-test-2026-12-08-regie uitwerken", werkgebied_id: wg })).data.id;
}
const r = await lexStart(c, {
  vraag: planId ? "Start de regie" : "Werk dit werkgebied uit", conversation_id: conv,
  actie: "regie_uitwerken", werkgebied_id: wg, ...(planId ? { extra: { plan_id: planId } } : {}),
});
const runId = r.data?.run_id;
if (!runId) throw new Error("geen run: " + JSON.stringify(r).slice(0, 600));
let vanaf = 0, events = [], tekst = "", klaar = false;
for (let i = 0; i < 40 && !klaar; i++) {
  const e = await c.runEvents(runId, vanaf, 110);
  events.push(...e.events); tekst += e.tekst; vanaf = e.vanaf + 1; klaar = e.klaar;
}
const stand = (await c.bff("GET", `/api/werkgebieden/${wg}`)).data.werkvoortgang;
const zoekBev = (e) => e.bevestiging ?? e.bericht?.bevestiging ?? e.data?.bevestiging;
const gesprek = (await c.bff("GET", `/api/gesprekken/${conv}`)).data;
const laatste = (gesprek.berichten ?? []).at(-1) ?? {};
const bev = [...events].reverse().map(zoekBev).find(Boolean) ?? laatste.bevestiging ?? null;
const opgeslagen = events.filter((e) => e.type === "opgeslagen");
const taken = events.filter((e) => e.type === "regie_taak").map((e) => e.regie_taak ?? e);
const res = { label, conv, runId, klaar, seconden: Math.round((Date.now() - t0) / 1000), tokens: (await verbruik()) - v0,
  tekst, bevestiging: bev, regie: events.filter((e) => e.type === "regie").map((e) => e.regie ?? e), taken,
  soorten: [...new Set(events.map((e) => e.type))], opgeslagen, stand };
fs.writeFileSync(`${uit}/${label}.json`, JSON.stringify(res, null, 1));
console.log(JSON.stringify({ label, conv, klaar, seconden: res.seconden, tokens: res.tokens, bevestiging: bev,
  taken: taken.length, soorten: res.soorten }, null, 1));
console.log("--- tekst ---\n" + tekst.slice(0, 2500));
console.log("--- stand ---\n" + JSON.stringify(stand).slice(0, 1500));
