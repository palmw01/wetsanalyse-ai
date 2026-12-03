/** De toegankelijkheid van elk scherm in de browserregressie, als rapport, zonder de testscripts te wijzigen.
 *
 *   NODE_OPTIONS="--import ../scripts/browsertoegankelijkheid.mjs" AXE_RAPPORT=<map> node scripts/test-x.mjs
 *
 * Als preload omhult hij `chromium.launch` van Playwright (zoals `scripts/browserdekking.mjs`) en draait axe-core (rechtstreeks
 * in de pagina, geen `AxeBuilder`) met de WCAG-regels van `frontend/scripts/axe.mjs` op elke pagina vlak voordat ze sluit: met de pagina, haar context of de
 * browser. Zo meet hij het scherm waarmee elk scenario eindigt. Wat hij vindt, gaat als JSON naar
 * `<map>/<script>-<pid>.json`: per pagina het pad en per overtreden regel het aantal plekken en de eerste paar (selector en wat axe mist). Het kwaliteitsrapport
 * (`scripts/kwaliteit.py`) telt ze.
 *
 * Een rapport, geen poort: een fout in de meting of een overtreding laat de test nooit falen. De harde toets blijft
 * `toetsToegankelijkheid` in de scripts die hem aanroepen. Zonder `AXE_RAPPORT` doet de preload niets.
 */
import { createRequire } from "node:module";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const FRONTEND = fileURLToPath(new URL("../frontend/", import.meta.url));
const nodig = createRequire(FRONTEND);
/** Zo lang mag één meting duren; daarna sluit de pagina toch. */
const MAX_MS = 8_000;
/** Zoveel plekken per regel gaan als voorbeeld mee in de JSON. */
const VOORBEELDEN = 3;

/** axe-core zelf, rechtstreeks in de pagina: `AxeBuilder` opent voor zijn eindmeting een extra pagina in dezelfde
 * context, en dat liep in de browserregressie vast (time-outs, "Please use browser.newContext()"; poortrun 3 dec 2026). */
let axeBron = null;
const bron = () => (axeBron ??= readFileSync(nodig.resolve("axe-core/axe.min.js"), "utf-8"));

export async function analyseer(page) {
  const { tags, uit } = await regels();
  await laatAnimatiesUitlopen(page);
  await page.evaluate(bron());
  return page.evaluate(async ({ tags, uit }) => {
    const opties = { runOnly: { type: "tag", values: tags }, rules: Object.fromEntries(uit.map((r) => [r, { enabled: false }])),
      resultTypes: ["violations"], iframes: false };
    const r = await globalThis.axe.run({ exclude: [["nextjs-portal"]] }, opties);
    return r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map((n) => ({
      target: n.target.join(" "), samenvatting: (n.failureSummary ?? "").split("\n").slice(1).join(" ").trim() })) }));
  }, { tags, uit });
}

/** Eerst de inkomende animaties laten uitlopen, net als de harde toets (`toetsToegankelijkheid`): midden in een
 * overgang (`animate-rise`: opacity 0 → 1) meet axe een mengkleur en meldt een contrastfout die de gebruiker nooit ziet.
 * In de poort sluit een scenario vaak vlak na zijn laatste klik, dus daar telde het rapport zulke schijnfouten (3 dec
 * 2026). Oneindige animaties (spinners) niet; hoogstens drie seconden. */
export function laatAnimatiesUitlopen(page) {
  return page.evaluate(() => Promise.race([
    Promise.all(document.getAnimations()
      .filter((a) => a.effect?.getTiming().iterations !== Infinity)
      .map((a) => a.finished.catch(() => null))),
    new Promise((klaar) => setTimeout(klaar, 3000)),
  ]));
}

/** De regels van de harde toets (`frontend/scripts/axe.mjs`), zodat rapport en toets hetzelfde meten. */
async function regels() {
  const axe = await import(pathToFileURL(path.join(FRONTEND, "scripts", "axe.mjs")).href);
  return { tags: axe.WCAG_TAGS, uit: Object.keys(axe.UITZONDERINGEN) };
}

/** Eén meting van een pagina als rij voor het rapport, of null als er niets te meten valt. */
export function rij(url, violations) {
  let adres;
  try { adres = new URL(url); } catch { return null; }
  // Alleen schermen van de app: `about:blank` en dergelijke tellen niet.
  if (!adres.protocol.startsWith("http")) return null;
  const pad = adres.pathname;
  return {
    pad,
    overtredingen: violations.map((v) => ({ regel: v.id, impact: v.impact ?? null, plekken: v.nodes.length, uitleg: v.help,
      // De eerste plekken, zodat een melding uit de poort te herleiden is zonder hem lokaal na te spelen.
      voorbeelden: v.nodes.slice(0, VOORBEELDEN).map((n) => ({ target: n.target ?? "", samenvatting: n.samenvatting ?? "" })) })),
  };
}

/** Omhult één browser: vóór elke `close` van een pagina, context of de browser meet axe de open pagina's één keer. */
export function meetBrowser(browser, map, { script = path.basename(process.argv[1] ?? "script"), analyse } = {}) {
  const gemeten = new WeakSet();
  const rijen = [];
  const meet = async (page) => {
    if (gemeten.has(page) || page.isClosed()) return;
    gemeten.add(page);
    try {
      const doe = analyse ?? analyseer;
      // De klok gaat weg zodra de meting klaar is: een open timer van 8 s per pagina hield het testproces na het laatste
      // scenario nog seconden in leven (en telde zo mee in de duur van elke shard).
      let klok;
      const grens = new Promise((_, nee) => { klok = setTimeout(() => nee(new Error(`time-out na ${MAX_MS} ms`)), MAX_MS); });
      const violations = await Promise.race([doe(page), grens]).finally(() => clearTimeout(klok));
      const r = rij(page.url(), violations);
      if (r) rijen.push(r);
    } catch (e) {
      console.error(`browsertoegankelijkheid: meting mislukt: ${e.message}`);
    }
  };
  const volg = (context) => {
    if (context.__axe) return context;
    context.__axe = true;
    context.on("page", (page) => {
      const sluit = page.close.bind(page);
      page.close = async (...a) => { await meet(page); return sluit(...a); };
    });
    const sluit = context.close.bind(context);
    context.close = async (...a) => { for (const p of context.pages()) await meet(p); return sluit(...a); };
    return context;
  };
  for (const c of browser.contexts()) volg(c);
  const nieuweContext = browser.newContext.bind(browser);
  browser.newContext = async (...a) => volg(await nieuweContext(...a));
  const nieuwePagina = browser.newPage.bind(browser);
  browser.newPage = async (...a) => {
    const page = await nieuwePagina(...a);
    volg(page.context());
    const sluit = page.close.bind(page);
    page.close = async (...b) => { await meet(page); return sluit(...b); };
    return page;
  };
  const sluit = browser.close.bind(browser);
  browser.close = async (...a) => {
    for (const c of browser.contexts()) for (const p of c.pages()) await meet(p);
    if (rijen.length) {
      try {
        mkdirSync(map, { recursive: true });
        writeFileSync(path.join(map, `${script.replace(/\.m?js$/, "")}-${process.pid}.json`), JSON.stringify({ script, paginas: rijen }));
      } catch (e) {
        console.error(`browsertoegankelijkheid: wegschrijven mislukt: ${e.message}`);
      }
    }
    return sluit(...a);
  };
  return browser;
}

/** Zet de preload aan: `chromium.launch` levert voortaan een browser die bij het sluiten meet. */
export function installeer(chromium, map, meet = meetBrowser) {
  if (chromium.__axe) return;
  chromium.__axe = true;
  const launch = chromium.launch.bind(chromium);
  chromium.launch = async (...a) => meet(await launch(...a), map);
}

/** Als preload: met `AXE_RAPPORT` omhult hij Playwright; zonder doet hij niets. Een fout laat de test nooit falen. */
export function hoofd(env, laad = () => nodig("playwright")) {
  if (!env.AXE_RAPPORT) return;
  try {
    installeer(laad().chromium, path.resolve(env.AXE_RAPPORT));
  } catch (e) {
    console.error(`browsertoegankelijkheid: niet actief: ${e.message}`);
  }
}

if (!process.env.VITEST) hoofd(process.env);
