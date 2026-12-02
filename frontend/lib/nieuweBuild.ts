/** Lex is bijgewerkt terwijl dit tabblad openstond.
 *
 *  Bij elke uitrol vervangt Azure de frontendcontainer, en de nieuwe heeft de `_next/static`-chunks van de vorige build
 *  niet meer. Een tabblad dat al openstond, laadt zijn code lui (een worker, `next/dynamic`, `import()`), en krijgt dan
 *  een 404: "Failed to execute 'importScripts'", "ChunkLoadError", "Failed to fetch dynamically imported module". Die
 *  tekst zegt de jurist niets; herladen lost het op. Dit bestand herkent zo'n fout en geeft er één zin voor
 *  (`NIEUWE_BUILD_TEKST`), die `NieuweBuildMelding` toont met *Herladen*.
 *
 *  Herkennen gaat in twee stappen. `isNieuweBuild` kijkt naar de fout zelf (synchroon, voor een error boundary).
 *  `herkenNieuweBuild` vraagt daarnaast de server welke build hij nu levert (`/api/build`) en vergelijkt die met de build
 *  van deze bundel (`NEXT_PUBLIC_BUILD_ID`, gezet in `next.config.mjs`): dan hoeft er niet op tekst te worden geraden. Een
 *  worker die niet startte geeft in Firefox een kale `Event` zonder tekst; alleen de vergelijking ziet dan wat er speelt. */

export const NIEUWE_BUILD_KOP = "Lex is bijgewerkt";
export const NIEUWE_BUILD_ZIN = "Herlaad de pagina om verder te gaan.";
export const NIEUWE_BUILD_TEKST = `${NIEUWE_BUILD_KOP}. ${NIEUWE_BUILD_ZIN}`;

/** Een fout die zeker door een nieuwe build komt; `foutTekst` geeft dan vanzelf `NIEUWE_BUILD_TEKST`. */
export class NieuweBuildFout extends Error {
  readonly oorzaak: unknown;
  constructor(oorzaak?: unknown) {
    super(NIEUWE_BUILD_TEKST);
    this.name = "NieuweBuildFout";
    this.oorzaak = oorzaak;
  }
}

/** De tekst van wat er mislukte: een `Error`, een `ErrorEvent` van een worker (`message`), een `PromiseRejectionEvent`
 *  (`reason`) of een kale string. */
function tekstVan(fout: unknown): string {
  if (typeof fout === "string") return fout;
  if (!fout || typeof fout !== "object") return "";
  const f = fout as { name?: unknown; message?: unknown; reason?: unknown };
  const delen = [f.name, f.message].filter((d): d is string => typeof d === "string");
  if (f.reason !== undefined && f.reason !== fout) delen.push(tekstVan(f.reason));
  return delen.join(" ");
}

/** De vormen waarin de browsers en de bundlers een mislukte lading van code melden. Alleen die: een gewone netwerkfout
 *  van een `fetch` naar de BFF ("Failed to fetch") is géén nieuwe build. */
const LAADFOUTEN: readonly RegExp[] = [
  /ChunkLoadError/,
  /Loading (CSS )?chunk [\w./-]+ failed/i,
  /Failed to load chunk/i,
  /Failed to fetch dynamically imported module/i,
  /error loading dynamically imported module/i,
  /Importing a module script failed/i,
  /Failed to execute 'importScripts' on 'WorkerGlobalScope'/i,
  /\/_next\/static\/[^\s'"]+ failed to load/i,
];

/** Lijkt deze fout op een stuk code dat niet meer te laden is, of is hij al als nieuwe build herkend? */
export function isNieuweBuild(fout: unknown): boolean {
  if (fout instanceof NieuweBuildFout) return true;
  if ((fout as { name?: unknown } | null)?.name === "NieuweBuildFout") return true;
  const tekst = tekstVan(fout);
  return !!tekst && LAADFOUTEN.some((r) => r.test(tekst));
}

/** De build van deze bundel; leeg in een test of als de config hem niet zette. */
export function dezeBuild(): string {
  return process.env.NEXT_PUBLIC_BUILD_ID ?? "";
}

/** Levert de server een andere build dan deze bundel? `null` als dat niet vast te stellen is (geen eigen build-id, de
 *  server antwoordt niet, of hij kent `/api/build` nog niet). */
export async function serverHeeftNieuweBuild(eigen = dezeBuild(), haal: typeof fetch = fetch): Promise<boolean | null> {
  if (!eigen) return null;
  try {
    const res = await haal("/api/build", { cache: "no-store" });
    if (!res.ok) return null;
    const { build } = (await res.json()) as { build?: unknown };
    return typeof build === "string" && build ? build !== eigen : null;
  } catch {
    return null;
  }
}

/** Komt deze fout door een nieuwe build (`herkenNieuweBuild`)? Voor een plek die alleen de stand wil kiezen. */
export async function isNieuweBuildNa(fout: unknown, opties: { eigen?: string; haal?: typeof fetch } = {}): Promise<boolean> {
  return (await herkenNieuweBuild(fout, opties)) instanceof NieuweBuildFout;
}

/** Maak van een fout een `NieuweBuildFout` als hij door een nieuwe build komt, anders blijft hij wat hij was.
 *
 *  De vergelijking met de server beslist; alleen als die niets zegt, telt de tekst van de fout. Zo wordt een lading die
 *  om een andere reden mislukte (het netwerk viel even weg) niet "Lex is bijgewerkt", en een worker zonder foutmelding
 *  na een uitrol wel. */
export async function herkenNieuweBuild(fout: unknown, opties: { eigen?: string; haal?: typeof fetch } = {}): Promise<unknown> {
  if (fout instanceof NieuweBuildFout) return fout;
  const anders = await serverHeeftNieuweBuild(opties.eigen ?? dezeBuild(), opties.haal ?? fetch);
  if (anders === true) return new NieuweBuildFout(fout);
  if (anders === false) return fout;
  return isNieuweBuild(fout) ? new NieuweBuildFout(fout) : fout;
}
