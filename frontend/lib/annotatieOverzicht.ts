// Sorteren, filteren en groeperen voor het annotatie-overzicht.
//
// Bewust een eigen module zonder React: vitest draait node-env zonder DOM (`vitest.config.ts`), dus
// alleen pure helpers zijn te testen – dezelfde reden waarom `lib/selectie.ts` los staat van het
// documentpaneel. Het component eromheen doet alleen nog weergave.

import { aantal } from "./aantal";
import type { DocumentSamenvatting, WerkgebiedEenheid } from "./types";
import { bepalingKort } from "./herkomst";

export type Weergave = "te-beoordelen" | "af-te-ronden" | "afgerond" | "niet-geannoteerd" | "alles";

/** De weergaven volgen de weg van een annotatie: eerst beoordelen, dan afronden. "Te doen" heette de eerste vroeger,
 *  maar afronden is ook nog te doen. De eerste drie sluiten elkaar uit; *Alles* telt ook een laag zonder markeringen. */
export const WEERGAVEN: { waarde: Weergave; label: string }[] = [
  { waarde: "te-beoordelen", label: "Te beoordelen" },
  { waarde: "af-te-ronden", label: "Af te ronden" },
  { waarde: "afgerond", label: "Afgerond" },
  { waarde: "alles", label: "Alles" },
];

/** In een werkgebied komt *Nog niet geannoteerd* erbij, vóór *Alles* (keuze 1 van het plan annotaties-en-begrippen-
 *  scheiden): de werkvoorraad weet wat er ligt, dus een nieuw werkgebied is geen leeg overzicht. Buiten een werkgebied is
 *  er geen selectie en dus niets dat nog niet geannoteerd is. */
export function weergavenVoor(metWerkgebied: boolean): { waarde: Weergave; label: string }[] {
  if (!metWerkgebied) return WEERGAVEN;
  return [...WEERGAVEN.slice(0, 3), { waarde: "niet-geannoteerd", label: "Nog niet geannoteerd" }, WEERGAVEN[3]];
}

export function weergaveUitParam(param: string | null | undefined, metWerkgebied = false): Weergave {
  return weergavenVoor(metWerkgebied).find((w) => w.waarde === param)?.waarde ?? "te-beoordelen";
}

/** Een eenheid van het werkgebied zonder laag: nog niet geannoteerd, of geannoteerd zonder dat er iets uit kwam. Een
 *  eenheid met een laag staat er al als kaart. */
export interface OpenEenheid {
  bron_iri: string;
  label: string;
  regeling: string;
  bwbId: string;
  soort: "nieuw" | "leeg";
}

export function openEenheden(eenheden: readonly WerkgebiedEenheid[]): OpenEenheid[] {
  return eenheden
    .filter((e) => e.lagen.length === 0 && (e.stand.status === "nieuw" || e.stand.status === "zonder_markeringen"))
    .map((e) => ({ bron_iri: e.bron_iri, label: e.label, regeling: e.regeling, bwbId: e.bwb_id,
      soort: e.stand.status === "nieuw" ? "nieuw" as const : "leeg" as const }));
}

/** Welke open eenheden een weergave toont: *Nog niet geannoteerd* de nieuwe, *Alles* ook wat zonder markeringen bleef. */
export function openInWeergave(e: OpenEenheid, weergave: Weergave): boolean {
  if (weergave === "niet-geannoteerd") return e.soort === "nieuw";
  return weergave === "alles";
}

/** Zoeken in de open eenheden op dezelfde manier als in de kaarten: regeling, label en BWB-id, woord voor woord. */
export function zoekOpen(eenheden: OpenEenheid[], term: string): OpenEenheid[] {
  const woorden = term.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (woorden.length === 0) return eenheden;
  return eenheden.filter((e) => {
    const hooiberg = [e.regeling, e.label, e.bwbId].join(" ").toLowerCase();
    const heleWoorden = hooiberg.split(/[^\p{L}\p{N}]+/u);
    return woorden.every((w) => (w.length <= 2 ? heleWoorden.includes(w) : hooiberg.includes(w)));
  });
}

/** De naam waaronder een annotatie in beeld komt, met dezelfde terugval als de server hanteert:
 *  citeertitel → werkgebied → bwbId. */
export function naamVan(d: { citeertitel?: string; werkgebied?: string; bwbId: string }): string {
  return d.citeertitel || d.werkgebied || d.bwbId;
}

/** Staan hier nog markeringen te beoordelen? Alleen documenten die de jurist niet heeft afgerond tellen mee —
 *  afronden is een expliciete handeling, dus een afgerond document met open elementen is een
 *  bewuste keuze en geen restpost. */
export function isTeBeoordelen(d: DocumentSamenvatting): boolean {
  return d.status === "in_review" && d.te_beoordelen > 0;
}

/** Alles is beoordeeld, maar de jurist heeft de annotatie nog niet afgerond. Dat blijft een eigen stap: `in_review`
 *  gaat niet vanzelf over, dus de status in de api verandert niet – dit is alleen hoe de stand in beeld komt.
 *
 *  Bij nul actuele markeringen is er niets beoordeeld, dus ook niets klaar: dat is een lege laag, of een laag waarvan
 *  alleen historie over is omdat de wettekst veranderde. */
export function isKlaarOmAfTeRonden(
  d: Pick<DocumentSamenvatting, "status" | "aantal_elementen" | "te_beoordelen">,
): boolean {
  return d.status === "in_review" && d.aantal_elementen > 0 && d.te_beoordelen === 0;
}

/** Hoort dit document bij de weergave? */
export function inWeergave(d: DocumentSamenvatting, weergave: Weergave): boolean {
  if (weergave === "te-beoordelen") return isTeBeoordelen(d);
  if (weergave === "af-te-ronden") return isKlaarOmAfTeRonden(d);
  if (weergave === "afgerond") return d.status !== "in_review";
  if (weergave === "niet-geannoteerd") return false;
  return true;
}

const UITLEG: Record<Weergave, string> = {
  "te-beoordelen": "Bepalingen met markeringen die je nog moet beoordelen, rood eerst.",
  "af-te-ronden": "Alle markeringen zijn beoordeeld; alleen het afronden ontbreekt. Dat doe je in de annotatie zelf.",
  afgerond: "Bepalingen waarvan een jurist de annotatie heeft afgerond, per regeling.",
  "niet-geannoteerd": "Bepalingen uit de analysebronnen van het werkgebied waar nog geen annotatie op ligt. Annoteren vraag je Lex.",
  alles: "Alle bepalingen met een annotatie, per regeling.",
};

/** De zin onder de weergaveknoppen. De aantallen tellen kaarten: één annotatie hoort bij één artikel, lid of onderdeel
 *  (een lid met onderdelen kan er dus meer hebben), en in een werkgebied één kaart per bepaling zonder annotatie. Nooit
 *  markeringen. */
export function uitlegWeergave(weergave: Weergave, metWerkgebied = false): string {
  const uitleg = metWerkgebied && weergave === "alles"
    ? "Alle bepalingen van het werkgebied, per regeling: met een annotatie, nog niet geannoteerd of zonder markeringen."
    : UITLEG[weergave];
  return `${uitleg} De aantallen tellen annotaties, niet markeringen; een lid met onderdelen kan meer annotaties hebben.`;
}

/** De telling boven het annotatieoverzicht van een werkgebied, in dezelfde eenheden als de kaart van het artefact:
 *  de bepalingen (om te analyseren, en als context) en de annotaties die erop liggen. Zo verklaart ze waarom er meer
 *  kaarten kunnen staan dan bepalingen. */
export function werkgebiedTelling(wg: { eenheden: { rol: "analyseren" | "context" }[]; totaal: number }): string {
  const analyse = wg.eenheden.filter((e) => e.rol === "analyseren").length;
  const context = wg.eenheden.length - analyse;
  const bepalingen = aantal(wg.eenheden.length, "bepaling", "bepalingen");
  const delen = [analyse ? `${analyse} om te analyseren` : "", context ? `${context} als context` : ""].filter(Boolean);
  return `${bepalingen}${context ? `: ${delen.join(", ")}` : ""} · ${aantal(wg.totaal, "annotatie", "annotaties")}`;
}

/** De lege staat van een weergave. Alleen voor als er wel annotaties zijn, maar geen in deze weergave. */
export function legeWeergave(weergave: Weergave): string {
  if (weergave === "te-beoordelen") return "Niets meer te beoordelen.";
  if (weergave === "af-te-ronden") return "Niets af te ronden.";
  if (weergave === "afgerond") return "Nog niets afgerond.";
  if (weergave === "niet-geannoteerd") return "Alles in de analysebronnen is geannoteerd.";
  return "Geen annotatie die hierop past.";
}

function aandacht(d: DocumentSamenvatting, niveau: string): number {
  return d.per_aandacht?.[niveau] ?? 0;
}

function tijd(d: DocumentSamenvatting): number {
  const t = d.updated ? Date.parse(d.updated) : Number.NaN;
  return Number.isNaN(t) ? 0 : t;
}

/** Werkvoorraad-volgorde: rood eerst, dan geel, dan wat het langst stil ligt.
 *
 *  Niet op "meeste te beoordelen": een document met dertig open elementen zonder aandachtssignaal
 *  is routinewerk, terwijl één rood element een echte vraag is. Het aandachtssignaal weegt dus
 *  zwaarder dan de omvang. */
export function sorteerTeBeoordelen(docs: DocumentSamenvatting[]): DocumentSamenvatting[] {
  return [...docs].sort(
    (a, b) =>
      aandacht(b, "rood") - aandacht(a, "rood") ||
      aandacht(b, "geel") - aandacht(a, "geel") ||
      tijd(a) - tijd(b),
  );
}

/** Alles-volgorde binnen een regeling: op artikel (numeriek, want '10' hoort ná '2'), dan lid, dan het
 *  onderdeel – dat alleen in het label staat. */
function sorteerBinnenRegeling(docs: DocumentSamenvatting[]): DocumentSamenvatting[] {
  return [...docs].sort(
    (a, b) => vergelijkNummer(a.artikel, b.artikel) || vergelijkNummer(a.lid, b.lid)
      || (a.label ?? "").localeCompare(b.label ?? "", "nl", { numeric: true }),
  );
}

/** Sorteersleutel per punt-gescheiden segment: [[25],[1],[1]] voor "25.1.1".
 *
 * Alleen het eerste cijferblok lezen gaf voor een beleidsregel overal dezelfde sleutel: alle
 * bepalingen "25.x.y" van de Leidraad sorteerden als 25 en stonden daarmee in willekeurige
 * volgorde in de werkvoorraad. Per segment komt 25.2 vóór 25.10 en valt 73.3a tussen 73.3 en 73.4. */
function sleutel(waarde: string): [number, string][] {
  const tekst = (waarde ?? "").trim();
  if (!tekst) return [[Number.MAX_SAFE_INTEGER, ""]];
  const delen = tekst.split(".");
  const uit: [number, string][] = [];
  for (const deel of delen) {
    const m = /^(\d*)([a-z]*)$/i.exec(deel);
    if (!m || !deel) return [[Number.MAX_SAFE_INTEGER, tekst]];
    uit.push([m[1] ? Number(m[1]) : Number.MAX_SAFE_INTEGER, m[2].toLowerCase()]);
  }
  return uit;
}

function vergelijkNummer(a: string, b: string): number {
  const x = sleutel(a);
  const y = sleutel(b);
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    const [xn, xs] = x[i] ?? [-1, ""];
    const [yn, ys] = y[i] ?? [-1, ""];
    if (xn !== yn) return xn - yn;
    if (xs !== ys) return xs < ys ? -1 : 1;
  }
  return 0;
}

export interface Regeling {
  naam: string;
  bwbId: string;
  documenten: DocumentSamenvatting[];
}

/** Groeperen op regeling: juristen denken in wetten, niet in losse documenten op datum.
 *  De groepen staan op naam; binnen een groep telt de artikelvolgorde. */
export function groepeerPerRegeling(docs: DocumentSamenvatting[]): Regeling[] {
  const perId = new Map<string, Regeling>();
  for (const d of docs) {
    const bestaand = perId.get(d.bwbId);
    if (bestaand) bestaand.documenten.push(d);
    else perId.set(d.bwbId, { naam: d.citeertitel || d.bwbId, bwbId: d.bwbId, documenten: [d] });
  }
  return [...perId.values()]
    .map((r) => ({ ...r, documenten: sorteerBinnenRegeling(r.documenten) }))
    .sort((a, b) => a.naam.localeCompare(b.naam, "nl"));
}

/** Zoeken op wat de jurist ziet: regelingnaam, bwbId, artikel/lid/onderdeel en werkgebied. Woord voor woord,
 *  zodat "zorgverzekering 43" werkt zonder dat de volgorde uitmaakt. Het woord "artikel" hoort erbij: wie dat typt,
 *  ziet op de kaart "art." staan. Een kort woord (een nummer, de letter van een onderdeel) moet heel kloppen: anders
 *  vindt "artikel 9" elk artikel van de Invorderingswet 1990. */
export function zoek(docs: DocumentSamenvatting[], term: string): DocumentSamenvatting[] {
  const woorden = term.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (woorden.length === 0) return docs;
  return docs.filter((d) => {
    const hooiberg = [
      d.citeertitel, d.werkgebied, d.bwbId, `artikel ${d.artikel}`, d.lid, bepalingKort(d),
    ]
      .join(" ")
      .toLowerCase();
    const heleWoorden = hooiberg.split(/[^\p{L}\p{N}]+/u);
    return woorden.every((w) => (w.length <= 2 ? heleWoorden.includes(w) : hooiberg.includes(w)));
  });
}

/** De JAS-kleurstrip: welk aandeel heeft elke klasse in dit document?
 *
 *  Terug in canonieke tabelvolgorde, zodat dezelfde verdeling er altijd hetzelfde uitziet en twee
 *  documenten naast elkaar te vergelijken zijn. */
export function kleurstrip(
  perKlasse: Record<string, number>,
  volgorde: readonly string[],
): { klasse: string; aantal: number }[] {
  const bekend = volgorde
    .filter((k) => (perKlasse?.[k] ?? 0) > 0)
    .map((k) => ({ klasse: k, aantal: perKlasse[k] }));
  // Klassen die niet in de canonieke lijst staan (oude data, drift) achteraan in plaats van weg:
  // een strip die stilzwijgend elementen weglaat liegt over de verdeling.
  const rest = Object.entries(perKlasse ?? {})
    .filter(([k, n]) => n > 0 && !volgorde.includes(k))
    .map(([klasse, aantal]) => ({ klasse, aantal }));
  return [...bekend, ...rest];
}

/** De lagen per regeling, met de open eenheden van dezelfde regeling erachter; een regeling met alleen open eenheden
 *  komt na de andere (het overzicht van een werkgebied, plan annotaties-en-begrippen-scheiden A3). */
export function groepeerMetOpen(docs: DocumentSamenvatting[], open: readonly OpenEenheid[]):
  (Regeling & { open: OpenEenheid[] })[] {
  const groepen = groepeerPerRegeling(docs).map((g) => ({ ...g, open: [] as OpenEenheid[] }));
  for (const e of open) {
    let g = groepen.find((x) => x.bwbId === e.bwbId);
    if (!g) {
      g = { bwbId: e.bwbId, naam: e.regeling || e.bwbId, documenten: [], open: [] };
      groepen.push(g);
    }
    g.open.push(e);
  }
  return groepen;
}

/** De URL van `/annotaties` bij een weergave en een werkgebied; de standaard blijft weg. */
export function overzichtUrl(weergave: Weergave, werkgebiedId?: string): string {
  const qs = new URLSearchParams();
  if (weergave !== "te-beoordelen") qs.set("weergave", weergave);
  if (werkgebiedId) qs.set("werkgebied", werkgebiedId);
  return qs.size ? `/annotaties?${qs}` : "/annotaties";
}
