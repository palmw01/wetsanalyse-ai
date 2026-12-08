import { AcceptatieClient, controleerUrl } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/client.js";
import fs from "node:fs";
const [uit, wg, sc] = process.argv.slice(2);
const c = new AcceptatieClient(controleerUrl(process.env.WETSANALYSE_ACC_URL), process.env.WETSANALYSE_ACC_TOKEN.trim());
const s = (await c.bff("GET", `/api/werkgebieden/${wg}/scenarios/${sc}`)).data;
const revs = (await c.bff("GET", `/api/werkgebieden/${wg}/scenarios/${sc}/revisies`)).data;
const voorstel = (await c.bff("GET", `/api/werkgebieden/${wg}/scenarios/${sc}/voorstel`)).data;
const lagen = {};
for (const iri of ["urn:bwb:BWBR0004770:artikel:3:lid:1", "urn:bwb:BWBR0004770:artikel:9:lid:1", "urn:bwb:BWBR0004770:artikel:11", "urn:bwb:BWBR0004770:artikel:12:lid:1"]) {
  const w = (await c.bff("GET", `/api/annotatie/v2/weergave?bron_iri=${encodeURIComponent(iri)}&vorm=lijst`)).data;
  lagen[iri] = { relaties: (w.relaties ?? []).length, lagen: (w.lagen ?? []).map((l) => l.revisie) };
}
fs.writeFileSync(`${uit}/eind.json`, JSON.stringify({ scenario: s, revisies: revs, voorstel, lagen }, null, 1));
console.log("status", s.status, "revisie", s.revisie, "herkomst", s.herkomst);
for (const st of s.inhoud.stappen) console.log(st.id, JSON.stringify(st.rechtsgevolgen), "| na:", JSON.stringify(st.toestand_na.map(r=>r.tekst)));
console.log("revisies:", JSON.stringify((revs.revisies ?? revs).map?.((r) => [r.revisie, r.actie, r.door ?? r.actor]) ?? revs).slice(0, 600));
console.log("voorstel telling:", JSON.stringify(voorstel.telling));
console.log("lagen:", JSON.stringify(lagen));
