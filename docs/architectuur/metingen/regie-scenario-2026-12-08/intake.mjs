// Meting regie langs het scenario (fase 4d, G11), stap 1: een werkgebied met een happy scenario van drie stappen,
// via de intake op acceptatie (de opzet van Lex uit het praktijkvoorbeeld, alle voorgestelde deelvragen).
// Gebruik (WETSANALYSE_ACC_URL en WETSANALYSE_ACC_TOKEN in de omgeving): node intake.mjs <uitmap>
import { AcceptatieClient, controleerUrl } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/client.js";
import { lexStart } from "../../../../tools/wetsanalyse-acceptatie-mcp/dist/beurt.js";
import fs from "node:fs";

const uit = process.argv[2];
fs.mkdirSync(uit, { recursive: true });
const c = new AcceptatieClient(controleerUrl(process.env.WETSANALYSE_ACC_URL), process.env.WETSANALYSE_ACC_TOKEN.trim());
const NAAM = "acc-test-2026-12-08-regie Betaling en aanmaning";
const ANTWOORD = {
  analysevraag: "Wanneer moet een aanslag inkomstenbelasting worden betaald, en wat volgt als dat niet op tijd gebeurt?",
  praktijkvoorbeeld:
    "Mevrouw Jansen (voorbeeld) krijgt een aanslag inkomstenbelasting. Ze betaalt het bedrag niet binnen de " +
    "betalingstermijn. De ontvanger stuurt haar daarna een aanmaning.",
};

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
  return { runId, kaart, tekst, events };
}

const v0 = await verbruik();
const conv = (await c.bff("POST", "/api/gesprekken", { titel: `${NAAM} (intake)` })).data.id;
let b = await beurt(conv, "Kunnen we een werkgebied samenstellen?");
const res = { conv };
for (let n = 0; n < 16 && b.kaart; n++) {
  const k = b.kaart;
  const basis = { intake_id: k.intake_id, stap: k.stap, ...(typeof k.deel === "number" ? { deel: k.deel } : {}) };
  let actie, vraag;
  if (k.soort === "samenvatting") {
    res.samenvatting = k.samenvatting;
    b = await beurt(conv, "Aanmaken", { ...basis, actie: "aanmaken" });
    res.aanmaken = b.events.find((e) => e.type === "werkgebied_aanmaken") ?? null;
    res.werkgebied_id = b.events.find((e) => e.type === "opgeslagen")?.vervolg?.werkgebied_id
      ?? b.events.find((e) => e.type === "opgeslagen")?.artefact?.ref?.werkgebied_id;
    break;
  }
  if (k.stap === "naam") { actie = { ...basis, actie: "antwoord", tekst: NAAM }; vraag = NAAM; }
  else if (ANTWOORD[k.stap]) { actie = { ...basis, actie: "antwoord", tekst: ANTWOORD[k.stap] }; vraag = ANTWOORD[k.stap]; }
  else if (k.stap === "scenario") {
    const o = k.scenario || {};
    res.scenario_kaart = o;
    actie = { ...basis, actie: "antwoord", scenario: { stappen: o.stappen || [], rechtssubject: o.rechtssubject || {} } };
    vraag = "Neem de opzet over";
  } else if (k.stap === "deelvragen") {
    res.deelvragen_kaart = k.opties;
    actie = { ...basis, actie: "antwoord", keuzes: k.opties.map((o) => o.waarde) }; vraag = "Deze deelvragen";
  } else if (k.stap === "regelingen") {
    const iw = k.opties.find((o) => o.waarde === "BWBR0004770");
    actie = { ...basis, actie: "antwoord", keuzes: [iw ? iw.waarde : "onbekend"] }; vraag = "Invorderingswet 1990";
  } else { actie = { ...basis, actie: "overslaan" }; vraag = "Sla over"; }
  b = await beurt(conv, vraag, actie);
}
res.tokens = (await verbruik()) - v0;
fs.writeFileSync(`${uit}/intake.json`, JSON.stringify(res, null, 1));
console.log(JSON.stringify({ werkgebied_id: res.werkgebied_id, tokens: res.tokens,
  stappen: (res.scenario_kaart?.stappen || []).map((s) => s.gebeurtenis),
  deelvragen: (res.deelvragen_kaart || []).map((o) => `${o.label} [${o.omschrijving}]`) }, null, 1));
