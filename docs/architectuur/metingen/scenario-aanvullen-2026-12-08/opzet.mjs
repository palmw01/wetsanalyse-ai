// Meting 5c, opzet: een vers werkgebied met de bronnen van de 4d-scenariostappen en het happy scenario zonder rechtsgevolgen.
import { AcceptatieClient, controleerUrl } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/client.js";
import fs from "node:fs";
const uit = process.argv[2];
const c = new AcceptatieClient(controleerUrl(process.env.WETSANALYSE_ACC_URL), process.env.WETSANALYSE_ACC_TOKEN.trim());
const ok = (r, w) => { if (r.status >= 300) throw new Error(w + " " + r.status + " " + JSON.stringify(r.data).slice(0, 600)); return r.data; };
const wg = ok(await c.bff("POST", "/api/werkgebieden", {
  naam: "acc-test-2026-12-08-scenario-aanvullen",
  analysevraag: "Wanneer moet een belastingschuldige een aanslag betalen, en wat gebeurt er als hij te laat betaalt?",
  praktijkvoorbeeld: "Een burger krijgt een aanslag inkomstenbelasting en betaalt niet binnen de betalingstermijn. De ontvanger stuurt een aanmaning.",
}), "werkgebied");
let rev = wg.revisie;
const bronnen = {};
for (const iri of ["urn:bwb:BWBR0004770:artikel:3:lid:1", "urn:bwb:BWBR0004770:artikel:9:lid:1",
                   "urn:bwb:BWBR0004770:artikel:11", "urn:bwb:BWBR0004770:artikel:12:lid:1"]) {
  const r = ok(await c.bff("POST", `/api/werkgebieden/${wg.id}/bronnen`, { verwachte_revisie: rev, bron_iri: iri, rol: "analyseren" }), iri);
  rev = r.revisie ?? r.werkgebied?.revisie ?? rev + 1;
  const sel = (r.bronnen ?? r.werkgebied?.bronnen ?? []).find((b) => b.bron_iri === iri) ?? r.selectie ?? r;
  bronnen[iri] = sel.id;
}
const b = (iri) => ({ soort: "bronselectie", id: bronnen[iri] });
const sc = ok(await c.bff("POST", `/api/werkgebieden/${wg.id}/scenarios`, { inhoud: {
  naam: "Aanslag tot aanmaning", happy: true, rechtssubject: { rol: "de belastingschuldige", naam: "Jan (voorbeeld)" },
  stappen: [
    { gebeurtenis: "De inspecteur legt een aanslag inkomstenbelasting op", soort: "handeling",
      bronnen: [b("urn:bwb:BWBR0004770:artikel:3:lid:1"), b("urn:bwb:BWBR0004770:artikel:9:lid:1")] },
    { gebeurtenis: "De betalingstermijn verstrijkt zonder betaling", soort: "tijdsverloop",
      bronnen: [b("urn:bwb:BWBR0004770:artikel:9:lid:1")] },
    { gebeurtenis: "De ontvanger zendt een aanmaning", soort: "handeling",
      bronnen: [b("urn:bwb:BWBR0004770:artikel:11"), b("urn:bwb:BWBR0004770:artikel:12:lid:1")] },
  ] } }), "scenario");
const voorstel = ok(await c.bff("GET", `/api/werkgebieden/${wg.id}/scenarios/${sc.id}/voorstel`), "voorstel");
const res = { werkgebied_id: wg.id, scenario_id: sc.id, bronnen, scenario: sc, voorstel };
fs.writeFileSync(`${uit}/opzet.json`, JSON.stringify(res, null, 1));
console.log(JSON.stringify({ werkgebied_id: wg.id, scenario_id: sc.id, bronnen, telling: voorstel.telling,
  stappen: (voorstel.stappen ?? []).map((s) => ({ nr: s.nr, gaten: (s.gaten ?? []).map((g) => g.code), voorstellen: (s.voorstellen ?? s.rechtsgevolgen ?? []).length })) }, null, 1));
