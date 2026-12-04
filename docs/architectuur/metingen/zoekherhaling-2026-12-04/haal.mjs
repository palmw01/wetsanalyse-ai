// X7a: haal de gesprekken van de testaccounts op acceptatie op, met per bericht de `tool_executions` (geen tekst).
// Gebruikt de client van de acceptatie-MCP (eerst `npm run build` in tools/wetsanalyse-acceptatie-mcp).
//   WETSANALYSE_ACC_URL=… WETSANALYSE_ACC_TOKEN=… [WETSANALYSE_ACC_TOKEN_TEST_ANALIST=…] [ALLE=1] \
//     node docs/architectuur/metingen/zoekherhaling-2026-12-04/haal.mjs > gesprekken.json
// Zonder ALLE alleen de gesprekken in een werkgebied. Schrijf de uitvoer buiten de repo: ze noemt gespreks-id's.
import { AcceptatieClient, controleerUrl } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/client.js";

const url = controleerUrl(process.env.WETSANALYSE_ACC_URL ?? "");
const accounts = { analist: process.env.WETSANALYSE_ACC_TOKEN, "test-analist": process.env.WETSANALYSE_ACC_TOKEN_TEST_ANALIST };
const uit = [];
for (const [naam, token] of Object.entries(accounts)) {
  if (!token) continue;
  const c = new AcceptatieClient(url, token.trim());
  const lijst = [];
  for (let offset = 0; ; offset += 200) {
    const r = await c.bff("GET", `/api/gesprekken?limit=200&offset=${offset}`);
    if (r.status !== 200) { console.error(naam, r.status); break; }
    lijst.push(...r.data);
    if (r.data.length < 200) break;
  }
  const gekozen = process.env.ALLE ? lijst : lijst.filter((g) => g.werkgebied_id);
  console.error(naam, "gesprekken", lijst.length, "gekozen", gekozen.length);
  for (const g of gekozen) {
    const r = await c.bff("GET", `/api/gesprekken/${encodeURIComponent(g.id)}`);
    if (r.status !== 200) { console.error("fout", g.id, r.status); continue; }
    const berichten = (r.data.berichten ?? []).map((b) => ({ rol: b.rol, run_id: b.run_id, tool_executions: b.tool_executions ?? [] }));
    uit.push({ account: naam, id: g.id, werkgebied_id: g.werkgebied_id, ouder_id: r.data.ouder_id ?? "", created: r.data.created, berichten });
  }
}
process.stdout.write(JSON.stringify(uit));
