/** De dekking van de browserregressie (plan SonarQube, stap G2), zonder de testscripts te wijzigen.
 *
 * Twee rollen in één bestand:
 *
 *   NODE_OPTIONS="--import ../scripts/browserdekking.mjs" BROWSERDEKKING=<map> node scripts/test-x.mjs
 *     als preload: omhult `chromium.launch` van Playwright en verzamelt per pagina de V8-dekking van de JavaScript die
 *     `next dev` serveert (`page.coverage`). Bij `browser.close()` gaat dat, met de sourcemaps die monocart dan bij de
 *     draaiende server ophaalt, als ruwe meting naar `<map>/ruw/<pid>-<n>/`. Zonder `BROWSERDEKKING` doet hij niets.
 *
 *   node ../scripts/browserdekking.mjs lcov <map> <lcov-bestand>
 *     voegt de ruwe metingen samen tot één LCOV, met de paden relatief aan `frontend/` (zoals vitest ze schrijft).
 *     Alleen eigen code: `node_modules` en wat niet onder `frontend/` valt, blijven buiten.
 *
 * De omzetting doet `monocart-coverage-reports` (devDependency van de frontend). Een fout in de meting laat de test
 * nooit falen: dan ontbreekt alleen de dekking, en dat meldt de preload op stderr. Tests: `frontend/lib/browserdekking.test.ts`.
 */
import { createRequire } from "node:module";
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const FRONTEND = fileURLToPath(new URL("../frontend/", import.meta.url));
const nodig = createRequire(FRONTEND);

/** Het pad van een bron in een sourcemap van Next (Turbopack of webpack), relatief aan `frontend/`; `null` voor wat niet
 * van ons is. Voorbeelden: `turbopack:///[project]/components/A.tsx`, `[project]/frontend/lib/b.ts`,
 * `webpack://_N_E/./components/A.tsx`, `file:///repo/frontend/lib/b.ts`. */
export function eigenPad(bron) {
  let p = decodeURIComponent(String(bron)).replace(/\\/g, "/");
  // Zonder regex: `\?.*$` vraagt bij veel vraagtekens kwadratisch veel stappen (Sonar S8786).
  const vraag = p.indexOf("?");
  if (vraag >= 0) p = p.slice(0, vraag);
  if (p.includes("node_modules/")) return null;
  p = p.replace(/^[a-z]+:\/\/\/?/i, "/").replace(/^\/?_N_E\//, "/");
  const project = p.indexOf("[project]/");
  if (project >= 0) p = p.slice(project + "[project]/".length);
  const frontend = p.lastIndexOf("frontend/");
  if (frontend >= 0) p = p.slice(frontend + "frontend/".length);
  p = p.replace(/^\/+/, "").replace(/^\.\//, "");
  if (!/^(app|components|lib|merk|hooks|types)\/.+\.(tsx?|jsx?|mjs)$/.test(p)) return null;
  return p;
}

/** Alleen de scripts die `next dev` zelf serveert; de chunks van browser-extensies en `data:`-scripts niet. */
export function eigenScript(url) {
  return /^https?:\/\/[^/]+\/_next\/static\//.test(String(url));
}

async function mcr() {
  const mod = await import(pathToFileURL(nodig.resolve("monocart-coverage-reports")).href);
  return mod.default ?? mod;
}

/** De opties van monocart: alleen de scripts van `next dev`, en daarvan alleen de eigen bronnen. */
export function opties(uitvoer, extra = {}) {
  return {
    name: "browserregressie",
    outputDir: uitvoer,
    logging: "error",
    entryFilter: (e) => eigenScript(e.url),
    sourceFilter: (bron) => eigenPad(bron) !== null,
    sourcePath: (bron) => eigenPad(bron) ?? bron,
    ...extra,
  };
}

let teller = 0;

/** Omhult één browser: elke pagina meet vanaf het begin, en `close()` schrijft de meting weg. Een pagina meet tot ze
 * sluit, met haar context of met de browser; zo werkt het voor `browser.newPage()`, `context.newPage()` en een popup. */
export function meetBrowser(browser, map, maakRapport = async (o) => new (await mcr())(o)) {
  const paginas = new Map(); // pagina → belofte van het starten
  const metingen = [];
  const start = (page) => {
    if (!paginas.has(page)) {
      paginas.set(page, page.coverage.startJSCoverage({ resetOnNavigation: false })
        .then(() => true, (e) => console.error(`browserdekking: start mislukt: ${e.message}`)));
    }
    return paginas.get(page);
  };
  const stop = async (page) => {
    if (!paginas.has(page)) return;
    const gestart = await paginas.get(page);
    paginas.delete(page);
    if (!gestart) return;
    try {
      metingen.push(...(await page.coverage.stopJSCoverage()).filter((e) => eigenScript(e.url)));
    } catch (e) {
      console.error(`browserdekking: stop mislukt: ${e.message}`);
    }
  };
  const volg = (context) => {
    if (context.__browserdekking) return context;
    context.__browserdekking = true;
    context.on("page", (page) => {
      start(page);
      const sluit = page.close.bind(page);
      page.close = async (...a) => { await stop(page); return sluit(...a); };
    });
    const nieuwePagina = context.newPage.bind(context);
    context.newPage = async (...a) => { const page = await nieuwePagina(...a); await start(page); return page; };
    const sluit = context.close.bind(context);
    context.close = async (...a) => {
      await Promise.all([...paginas.keys()].filter((p) => p.context() === context).map(stop));
      return sluit(...a);
    };
    return context;
  };
  for (const c of browser.contexts()) volg(c);
  const nieuweContext = browser.newContext.bind(browser);
  browser.newContext = async (...a) => volg(await nieuweContext(...a));
  const nieuwePagina = browser.newPage.bind(browser);
  browser.newPage = async (...a) => {
    const page = await nieuwePagina(...a);
    volg(page.context());
    await start(page);
    return page;
  };
  const sluit = browser.close.bind(browser);
  browser.close = async (...a) => {
    await Promise.all([...paginas.keys()].map(stop));
    if (metingen.length) {
      try {
        // monocart verzamelt in `<outputDir>/.cache` en hernoemt die map tot het ruwe rapport.
        const id = `${process.pid}-${++teller}`;
        const werk = path.join(map, "werk", id);
        mkdirSync(werk, { recursive: true });
        const rapport = await maakRapport(opties(werk, { reports: [["raw", { outputDir: path.join(map, "ruw", id) }]] }));
        await rapport.add(metingen);
        await rapport.generate();
        rmSync(werk, { recursive: true, force: true });
      } catch (e) {
        console.error(`browserdekking: wegschrijven mislukt: ${e.stack ?? e.message}`);
      }
    }
    return sluit(...a);
  };
  return browser;
}

/** Zet de preload aan: `chromium.launch` levert voortaan een gemeten browser. */
export function installeer(chromium, map, meet = meetBrowser) {
  if (chromium.__browserdekking) return;
  chromium.__browserdekking = true;
  const launch = chromium.launch.bind(chromium);
  chromium.launch = async (...a) => meet(await launch(...a), map);
}

/** Alleen de records van eigen code, met `/` als scheidingsteken (zoals vitest). Een chunk zonder bruikbare sourcemap
 * houdt monocart als zichzelf (`localhost-3109/_next/…`); die hoort niet bij een bestand in de repo. */
export function alleenEigen(lcov) {
  return lcov.split(/^end_of_record\r?\n?/m)
    .map((r) => r.replace(/^SF:(.*)$/m, (_, p) => `SF:${p.replace(/\\/g, "/")}`))
    .filter((r) => {
      const sf = /^SF:(.*)$/m.exec(r);
      return sf !== null && eigenPad(sf[1]) === sf[1];
    })
    .map((r) => `${r}end_of_record\n`)
    .join("");
}

/** De ruwe metingen in `<map>/ruw/*` samen naar één LCOV op `doel`; `null` zonder meting. */
export async function naarLcov(map, doel, Rapport) {
  const ruw = path.join(map, "ruw");
  const mappen = existsSync(ruw) ? readdirSync(ruw).map((d) => path.join(ruw, d)) : [];
  if (!mappen.length) return null;
  Rapport ??= await mcr();
  // istanbul schrijft alleen binnen de uitvoermap; daarna gefilterd naar het doel.
  const samen = path.join(map, "samen");
  await new Rapport(opties(samen, { inputDir: mappen, reports: [["lcovonly", { file: "lcov.info" }]] })).generate();
  mkdirSync(path.dirname(path.resolve(doel)), { recursive: true });
  writeFileSync(doel, alleenEigen(readFileSync(path.join(samen, "lcov.info"), "utf8")));
  return doel;
}

/** De opdrachtregel (`lcov <map> <doel>`) of, als preload, het omhullen van Playwright. Geeft de exitcode. */
export async function hoofd(argv, env, laad = () => nodig("playwright"), Rapport = undefined) {
  if (argv.length) {
    const [opdracht, map, doel] = argv;
    if (opdracht !== "lcov" || !map || !doel) {
      console.error("gebruik: node scripts/browserdekking.mjs lcov <map> <lcov-bestand>");
      return 2;
    }
    const uit = await naarLcov(path.resolve(map), doel, Rapport);
    console.log(uit ? `browserdekking: ${doel}` : "browserdekking: geen meting");
    return 0;
  }
  if (env.BROWSERDEKKING) {
    try {
      installeer(laad().chromium, path.resolve(env.BROWSERDEKKING));
    } catch (e) {
      console.error(`browserdekking: niet actief: ${e.message}`);
    }
  }
  return 0;
}

const alsScript = process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href;
if (alsScript) process.exitCode = await hoofd(process.argv.slice(2), process.env);
else if (!process.env.VITEST) await hoofd([], process.env);
