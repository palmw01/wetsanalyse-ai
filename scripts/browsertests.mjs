/** Draait één deel (shard) van de browserregressie, voor de parallelle jobs in `poort.yml`.
 *
 *   node ../scripts/browsertests.mjs 2/4      (vanuit frontend/, Next draait al, zie test-annotatie-nodes.mjs)
 *   node ../scripts/browsertests.mjs --lijst  (de indeling tonen, zonder iets te draaien)
 *
 * Het staat bij het gereedschap van de poort (naast `kruistests.sh` en `pytest_shard.py`); een wijziging eraan
 * draait de browserregressie (zie de detectie in `poort.yml`). De lijst komt uit `test:browser` in frontend/package.json – die blijft de enige bron, dus een nieuwe browsertest
 * hoeft niet hier bij te worden gezet en kan in de poort niet wegvallen. Lokaal draait `npm run test:browser`
 * gewoon alles na elkaar.
 *
 * Verdeling: grootste eerst naar de lichtste shard, op de duur in GEWICHT (seconden, gemeten in de poort van
 * 12 nov 2026, inclusief het compileren van een route door `next dev`). Die tijden sturen alleen de balans; een
 * test die er niet in staat telt als ONBEKEND. Bijhouden is dus nooit nodig voor de juistheid.
 *
 * Herkansing (3 dec 2026): faalt een script, dan draait het nog één keer (`BROWSER_HERKANSING`, standaard 1; 0 zet het
 * uit). Een vangnet, geen oplossing: de oorzaak hoort in het script (wacht op een toestand, `frontend/scripts/wacht.mjs`).
 * Daarom blijft elke herkansing zichtbaar: een `::warning` bij de PR, een tabel in de samenvatting van de job
 * (`GITHUB_STEP_SUMMARY`) en een JSON-bestand als `BROWSER_HERKANSINGEN` een pad geeft. Faalt ook de herkansing, dan is
 * de shard rood: een echte fout faalt twee keer.
 */
import { spawnSync } from "node:child_process";
import { appendFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const GEWICHT = {
  "test-annotatie-nodes": 20, "test-samenhang": 80, "test-reeks": 6, "test-toetsen": 17, "test-werkgebieden": 22,
  "test-begrippen": 18, "test-begripvoorstellen": 13, "test-artefacten": 21, "test-bronkandidaten": 7,
  "test-werkgebied-annoteren": 9, "test-begrippen-verdieping": 6, "test-herbeoordeling": 4, "test-begriprelaties": 7,
  "test-begrippengraaf": 4, "test-begrippenoverzicht": 5, "test-generieke-begrippen": 6, "test-deelvragen": 6,
  "test-werkgebied-intake": 5, "test-dossier-aanvullen": 2, "test-bronselectie": 5, "test-bronselectie-paneel": 4,
  "test-vraaglex": 5, "test-beurtuitkomst": 5, "test-sidebar-groepen": 4, "test-gesprekken-opruimen": 4,
  "test-teststrook": 10, "test-runstanden": 19, "test-detailpaginas": 5, "test-contextpaneel": 5, "test-zijpaneel": 5,
  "test-bronvenster-stuk": 6, "test-bronvenster-bekendmaking": 4, "test-bronvenster-wettekst": 4,
  "test-rondleiding": 50, "test-api-tokens": 3, "test-connectors": 3, "test-connectors-menu": 24,
  "test-instellingen": 17, "test-instellingen-breedte": 61, "test-antwoordweergave": 11, "test-commandos": 8,
};
const ONBEKEND = 8;
const FRONTEND = fileURLToPath(new URL("../frontend/", import.meta.url));

export function lijst() {
  const pakket = JSON.parse(readFileSync(new URL("../frontend/package.json", import.meta.url), "utf8"));
  const tests = [...pakket.scripts["test:browser"].matchAll(/node (scripts\/[\w-]+\.mjs)/g)].map((m) => m[1]);
  if (!tests.length) throw new Error("geen browsertests gevonden in scripts.test:browser");
  return tests;
}

export function verdeel(tests, totaal) {
  const naam = (t) => t.replace(/^scripts\//, "").replace(/\.mjs$/, "");
  const duur = (t) => GEWICHT[naam(t)] ?? ONBEKEND;
  const shards = Array.from({ length: totaal }, () => ({ tests: [], duur: 0 }));
  const opDuur = tests.map((t, i) => [t, i]).sort((a, b) => duur(b[0]) - duur(a[0]) || a[1] - b[1]);
  for (const [t] of opDuur) {
    const doel = shards.reduce((min, s) => (s.duur < min.duur ? s : min), shards[0]);
    doel.tests.push(t);
    doel.duur += duur(t);
  }
  // Binnen een shard in de volgorde van package.json, zodat een shard leest als een stuk van de lijst.
  for (const s of shards) s.tests.sort((a, b) => tests.indexOf(a) - tests.indexOf(b));
  return shards;
}

/** Draai `test` met `draai(test) → exitcode`, en bij een fout hoogstens `max` keer opnieuw. Geeft de laatste exitcode en,
 *  als er een herkansing was, een rij voor het verslag: welke test, de exitcodes per poging en of hij uiteindelijk slaagde. */
export function metHerkansing(test, draai, max) {
  const codes = [draai(test)];
  while (codes.at(-1) !== 0 && codes.length <= max) {
    console.log(`::warning title=Browsertest herkansing::${test} faalde (exit ${codes.at(-1)}); poging ${codes.length + 1}`);
    codes.push(draai(test));
  }
  const status = codes.at(-1);
  return { status, herkansing: codes.length > 1 ? { test, codes, geslaagd: status === 0 } : null };
}

/** De herkansingen van een shard als Markdown voor de samenvatting van de job; leeg als er geen waren. */
export function verslag(shard, herkansingen) {
  if (!herkansingen.length) return "";
  const rijen = herkansingen.map((h) => `| ${h.test} | ${h.codes.join(" → ")} | ${h.geslaagd ? "geslaagd bij herkansing" : "faalde opnieuw"} |`);
  return [`### Browsertests shard ${shard}: ${herkansingen.length} herkansing(en)`, "",
    "Een herkansing die slaagt, is een hapering: de oorzaak hoort in het script.", "",
    "| script | exitcodes | uitkomst |", "|---|---|---|", ...rijen, ""].join("\n");
}

function schrijfVerslag(shard, herkansingen, env = process.env) {
  if (!herkansingen.length) return;
  try {
    if (env.GITHUB_STEP_SUMMARY) appendFileSync(env.GITHUB_STEP_SUMMARY, verslag(shard, herkansingen) + "\n");
    if (env.BROWSER_HERKANSINGEN) {
      mkdirSync(path.dirname(env.BROWSER_HERKANSINGEN), { recursive: true });
      writeFileSync(env.BROWSER_HERKANSINGEN, JSON.stringify({ shard, herkansingen }));
    }
  } catch (e) {
    console.error(`browsertests: verslag van de herkansingen niet geschreven: ${e.message}`);
  }
}

/** De hele run als functie, zodat hij te testen is: `args` zijn de argumenten na het script, `draaiScript(test)` geeft de
 *  exitcode van één browserscript. Geeft de exitcode van de shard. */
export function hoofd(args, { env = process.env, tests = lijst(), draaiScript = draaiInFrontend, log = console.log } = {}) {
  const arg = args[0] ?? "";
  if (arg === "--lijst") {
    const n = Number(args[1] ?? 4);
    verdeel(tests, n).forEach((s, i) => log(`shard ${i + 1}/${n} (~${s.duur} s): ${s.tests.join(" ")}`));
    return 0;
  }
  const m = /^(\d+)\/(\d+)$/.exec(arg);
  if (!m || +m[1] < 1 || +m[1] > +m[2]) {
    console.error("gebruik: node scripts/browsertests.mjs i/n   (1 <= i <= n)");
    return 2;
  }
  const shard = verdeel(tests, +m[2])[+m[1] - 1];
  log(`browsertests shard ${arg}: ${shard.tests.length} van ${tests.length} (~${shard.duur} s)`);
  const max = Number(env.BROWSER_HERKANSING ?? 1);
  const draai = (t) => {
    const begin = Date.now();
    log(`─── ${t}`);
    const status = draaiScript(t);
    log(`    ${t}: ${((Date.now() - begin) / 1000).toFixed(1)} s`);
    return status;
  };
  const herkansingen = [];
  for (const t of shard.tests) {
    const { status, herkansing } = metHerkansing(t, draai, max);
    if (herkansing) herkansingen.push(herkansing);
    // Net als de `&&`-keten van test:browser: de eerste fout stopt de shard.
    if (status !== 0) {
      schrijfVerslag(arg, herkansingen, env);
      return status;
    }
  }
  schrijfVerslag(arg, herkansingen, env);
  if (herkansingen.length) log(`browsertests shard ${arg}: ${herkansingen.length} herkansing(en), zie de samenvatting`);
  return 0;
}

function draaiInFrontend(test) {
  return spawnSync(process.execPath, [test], { stdio: "inherit", cwd: FRONTEND }).status ?? 1;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) process.exit(hoofd(process.argv.slice(2)));
