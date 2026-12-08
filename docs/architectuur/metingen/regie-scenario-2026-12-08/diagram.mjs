// Meting regie langs het scenario, stap 4: de routeringsset van *werk dit diagram uit* (tests/routes/test_diagram_uitwerken.py)
// op acceptatie, met een bepaling als onderwerp. Per zin: een eigen gesprek in het werkgebied, de route uit de events, en de
// verbruiksdelta. Gebruik: node diagram.mjs <uitmap> <werkgebied_id> <bron_iri>
import { AcceptatieClient, controleerUrl } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/client.js";
import { lexStart } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/beurt.js";
import fs from "node:fs";

const [uit, wg, bron] = process.argv.slice(2);
const c = new AcceptatieClient(controleerUrl(process.env.WETSANALYSE_ACC_URL), process.env.WETSANALYSE_ACC_TOKEN.trim());
const verbruik = async () => (await c.bff("GET", "/api/account/verbruik")).data.gebruikt;
const ZINNEN = [
  ["wel", "Werk dit diagram uit"], ["wel", "werk het diagram verder uit"], ["wel", "Kun je dit relatiediagram uitwerken?"],
  ["niet", "Wat laat het diagram zien?"], ["niet", "Werk dit werkgebied uit"], ["niet", "Werk het begrip termijn uit"],
  ["niet", "Maak een diagram van artikel 9"],
];
const onderwerp = { soort: "bepaling", bron_iri: bron, werkgebied_id: wg, label: "Artikel 9, lid 1" };
const routeVan = (events) => {
  for (const e of events) {
    const r = e.route ?? e.instellingen?.route ?? e.run?.route ?? e.data?.route;
    if (r) return r;
  }
  return null;
};
const uitkomst = [];
for (const [verwacht, zin] of ZINNEN) {
  const v0 = await verbruik();
  const conv = (await c.bff("POST", "/api/gesprekken", { titel: "acc-test-2026-12-08-regie diagram", werkgebied_id: wg })).data.id;
  const r = await lexStart(c, { vraag: zin, conversation_id: conv, werkgebied_id: wg, extra: { onderwerp } });
  const runId = r.data?.run_id;
  let vanaf = 0, events = [], tekst = "", klaar = false;
  for (let i = 0; i < 6 && !klaar; i++) {
    const e = await c.runEvents(runId, vanaf, 110);
    events.push(...e.events); tekst += e.tekst; vanaf = e.vanaf + 1; klaar = e.klaar;
  }
  const status = events.filter((e) => e.type === "status").map((e) => e.status ?? e.tekst ?? e.regel).join(" | ");
  const rij = { verwacht, zin, route: routeVan(events), tokens: (await verbruik()) - v0, status: status.slice(0, 400),
    tekst: tekst.slice(0, 600) };
  uitkomst.push(rij);
  console.log(JSON.stringify({ verwacht, zin, route: rij.route, tokens: rij.tokens, status: rij.status.slice(0, 160) }));
}
fs.writeFileSync(`${uit}/diagram.json`, JSON.stringify(uitkomst, null, 1));
