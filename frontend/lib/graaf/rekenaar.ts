/** De layout van een model ophalen: per deel (een regeling) uit de cache, of gerekend in een paar workers naast
 *  elkaar, met voortgang. Dit is de enige ingang die de UI gebruikt; `layout.ts` blijft puur en testbaar, en
 *  `berekenLayout` daar geeft dezelfde uitkomst in één proces. */
import { bewaarLayouts, layoutSleutel, leesLayouts, naarReeksen, uitReeksen } from "./cache";
import { kosten, layoutSterrenstel, planLayout, plaatsAnnotaties, structuurVan, zetSamen, type Posities, type Structuur } from "./layout";
import type { GraafModel } from "./model";
import { herkenNieuweBuild, NieuweBuildFout } from "../nieuweBuild";

export interface LayoutVerzoek {
  structuur: Structuur;
  vast?: { ids: string[]; xy: Float64Array };
}
export type LayoutBericht =
  | { soort: "voortgang"; fractie: number }
  | { soort: "klaar"; ids: string[]; xy: Float64Array }
  | { soort: "fout"; reden: string };

/** Na elke `await`: is de vraag intussen vervallen, dan houdt het hier op. Anders komt een uitkomst
 *  uit de cache (IndexedDB) ná een nieuwere binnen en zet de UI een oude kaart in beeld. */
function blijfBijDeZaak(signal?: AbortSignal): void {
  if (signal?.aborted) throw new DOMException("Afgebroken", "AbortError");
}

/** Hoeveel workers naast elkaar: één kern blijft vrij voor de werkplek, en meer dan vier levert weinig op (de grootste
 *  regeling bepaalt dan de duur). */
function aantalWorkers(): number {
  const kernen = typeof navigator !== "undefined" && navigator.hardwareConcurrency ? navigator.hardwareConcurrency : 2;
  return Math.max(1, Math.min(4, kernen - 1));
}

/** Reken de verzoeken in een paar workers, het duurste eerst; elke worker pakt het volgende als hij klaar is. De
 *  voortgang is gewogen naar wat elk deel kost en wordt hoogstens per procent gemeld. Een fout of afbreken beëindigt
 *  alle workers. */
function rekenInWorkers(verzoeken: readonly LayoutVerzoek[], opVoortgang?: (f: number) => void, signal?: AbortSignal): Promise<Posities[]> {
  return new Promise((klaar, faal) => {
    if (signal?.aborted) return faal(new DOMException("Afgebroken", "AbortError"));
    if (!verzoeken.length) return klaar([]);
    const gewicht = verzoeken.map((v) => kosten(v.structuur));
    const totaal = gewicht.reduce((a, b) => a + b, 0);
    const gedaan = verzoeken.map(() => 0);
    const volgorde = verzoeken.map((_, i) => i).sort((a, b) => gewicht[b] - gewicht[a] || a - b);
    const uit: Posities[] = new Array(verzoeken.length);
    const workers: Worker[] = [];
    let volgende = 0, open = verzoeken.length, afgelopen = false, procent = -1;

    const opruimen = () => {
      afgelopen = true;
      signal?.removeEventListener("abort", afbreken);
      for (const w of workers) w.terminate();
    };
    const mislukt = (fout: Error) => {
      if (afgelopen) return;
      opruimen();
      faal(fout);
    };
    // Een worker die niet start of faalt: na een uitrol zijn de chunks van deze build weg (een 404 op `importScripts`).
    // Dan is het "Lex is bijgewerkt", en niet de ruwe tekst van de browser.
    const rekenfout = (reden: string, oorzaak: unknown) => {
      if (afgelopen) return;
      void herkenNieuweBuild(oorzaak).then((f) => mislukt(f instanceof NieuweBuildFout ? f
        : new Error(`De layout van de graaf kon niet worden berekend: ${reden}`)));
    };
    const afbreken = () => mislukt(new DOMException("Afgebroken", "AbortError"));
    signal?.addEventListener("abort", afbreken, { once: true });
    const meld = () => {
      const fractie = gedaan.reduce((a, b) => a + b, 0) / totaal;
      if (Math.floor(fractie * 100) === procent) return;
      procent = Math.floor(fractie * 100);
      opVoortgang?.(fractie);
    };
    const geef = (w: Worker) => {
      if (volgende >= volgorde.length) return;
      const i = volgorde[volgende++];
      w.onmessage = (e: MessageEvent<LayoutBericht>) => {
        if (afgelopen) return;
        const b = e.data;
        if (b.soort === "voortgang") {
          gedaan[i] = b.fractie * gewicht[i];
          meld();
        } else if (b.soort === "klaar") {
          uit[i] = uitReeksen(b.ids, b.xy);
          gedaan[i] = gewicht[i];
          meld();
          if (--open === 0) {
            opruimen();
            klaar(uit);
          } else geef(w);
        } else rekenfout(b.reden, b.reden);
      };
      w.onerror = (e) => rekenfout(e.message || "de rekenaar startte niet", e);
      const v = verzoeken[i];
      w.postMessage(v, v.vast ? [v.vast.xy.buffer] : []);
    };
    for (let n = Math.min(verzoeken.length, aantalWorkers()); n > 0 && !afgelopen; n--) {
      // De vorm `new Worker(new URL(…, import.meta.url))` is wat de bundler herkent en meeneemt.
      const w = new Worker(new URL("./layout.worker.ts", import.meta.url), { type: "module" });
      workers.push(w);
      geef(w);
    }
  });
}

export interface LayoutResultaat {
  posities: Posities;
  /** Er was niets te rekenen: alles uit de cache of de vorige stand (de UI toont dan geen laadbalk). */
  uitCache: boolean;
}

/** Posities voor alle knopen van het model, per deel (`layout.ts:planLayout`).
 *
 *  - Een deel zonder vaste posities komt uit de cache als zijn structuur bekend is, anders wordt het gerekend en
 *    bewaard. Zo rekent een herimport van één regeling alleen die regeling.
 *  - Met `vast` (bijladen in een bestaande kaart): een deel dat er al lag, blijft staan; in een deel met nieuwe knopen
 *    worden alleen die geplaatst. Zo'n uitkomst hangt af van wat er eerder lag en gaat de cache niet in. Niets nieuw in
 *    de wettekst – alleen annotaties veranderd – dan wordt er niets gerekend.
 *
 *  Daarna komen de delen samen (`zetSamen`) en worden markeringen en klassen afgeleid (`plaatsAnnotaties`). */
export async function layoutVoor(g: GraafModel, opties: { vast?: Posities; opVoortgang?: (f: number) => void; signal?: AbortSignal; sterrenstel?: readonly string[] } = {}): Promise<LayoutResultaat> {
  const { vast, signal } = opties;
  blijfBijDeZaak(signal);
  if (opties.sterrenstel) return { posities: layoutSterrenstel(g, opties.sterrenstel), uitCache: true };
  const taken = planLayout(structuurVan(g), vast);
  const sleutels = await Promise.all(taken.map((t) => (t.vast ? undefined : layoutSleutel(t.deel))));
  blijfBijDeZaak(signal);
  const bewaard = await leesLayouts(sleutels);
  blijfBijDeZaak(signal);
  const uitkomsten = taken.map((t, i) => t.klaar ?? (t.deel.knopen.every((k) => bewaard[i]?.has(k.id)) ? bewaard[i] : undefined));
  const open = taken.map((_, i) => i).filter((i) => !uitkomsten[i]);
  const gerekend = await rekenInWorkers(open.map((i) => {
    const t = taken[i];
    return { structuur: t.deel, ...(t.vast ? { vast: naarReeksen(t.vast) } : {}) };
  }), opties.opVoortgang, signal);
  open.forEach((i, j) => { uitkomsten[i] = gerekend[j]; });
  const nieuw = open.flatMap((i, j) => { const sleutel = sleutels[i]; return sleutel ? [[sleutel, gerekend[j]] as const] : []; });
  if (nieuw.length) void bewaarLayouts(nieuw);
  const posities = zetSamen(taken, uitkomsten as Posities[]);
  return { posities: plaatsAnnotaties(g, posities), uitCache: !open.length };
}
