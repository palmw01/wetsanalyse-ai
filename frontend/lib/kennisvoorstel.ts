// De terugkoppeling van de contenttoets naar de kennisbank (plan docs/architectuur/plan-contenttoets-bronnen.md).
//
// T0: de procesafspraken als uitleg in Lex. Dezelfde eisen staan in de skill contenttoets (`references/bronkeuze.md`,
// *Wat de redacteur kan doen bij niet in de bron*); `kennisvoorstel.test.ts` bewaakt dat ze daar ook staan.
import type { StatusToon } from "@/components/ui/Lijst";
import { datumKort } from "./datum";
import { KENNIS_SOORT_LABEL, type KennisSoort } from "./documenten";
import { pathSegment } from "./url";

/** De eisen aan een brondocument: een stuk komt alleen in de kennisbank als het aan alle eisen voldoet. */
export const KENNIS_EISEN: readonly { kop: string; tekst: string }[] = [
  { kop: "Vastgesteld", tekst: "Geldend beleid van een bevoegde vaststeller. Geen concept, discussiestuk, e-mail of persoonlijke notitie; een werkinstructie alleen als ze formeel is vastgesteld." },
  { kop: "Gepubliceerd of publiceerbaar", tekst: "Staat het in de Staatscourant of de BWB, dan hoort het in de kennisgraaf, niet in de kennisbank. Intern beleid alleen als iedere gebruiker van Lex het mag lezen." },
  { kop: "Geen persoonsgegevens", tekst: "Ook geen vertrouwelijke casusinformatie en geen namen van behandelaars in voorbeelden. De beoordelaar kijkt daar zelf naar." },
  { kop: "Versie en datum", tekst: "Een versie, de datum van vaststelling en, als die bekend is, een einddatum. Zonder datum geen opname." },
  { kop: "Leesbaar", tekst: "Tekst die Lex kan citeren: PDF met tekstlaag, Word, TXT of Markdown. Een scan zonder tekst niet." },
  { kop: "Het hele stuk", tekst: "Geen uitknipsel: de passage staat in het voorstel, het stuk in de kennisbank, zodat de context meegaat." },
  { kop: "De wet gaat voor", tekst: "Een beleidsstuk gaat nooit boven de wet. Spreekt het de wet tegen, dan wint de wet en noemt Lex het verschil. Een beleidsstuk maakt een bewering over wat de wet zegt nooit juist." },
];

/** De afspraken tussen mensen: wie wat mag, intrekken, actueel houden en privacy. De code bewaakt wat ze kan (de
 *  verplichte velden, de rechten, de audit); de rest staat hier. */
export const KENNIS_AFSPRAKEN: readonly string[] = [
  "Iedere gebruiker van de contenttoets mag een bron voorstellen. Een voorstel is geen opname.",
  "Een beheerder beslist, nooit de persoon die het voorstel indiende (vier ogen).",
  "Wie het beleid vaststelde, staat in het voorstel. Lex stelt geen beleid vast.",
  "Wie een voorstel indient, geeft het document vrij voor beoordeling. Pas dan ziet de beheerder de inhoud. Het voorstel bewaart van de toets alleen het citaat van de bewering.",
  "Bij opname komt er een kopie in de kennisbank. Het privédocument van de indiener blijft van hem.",
  "Een nieuwe versie van het beleid wordt opgenomen als nieuwe versie; de vorige wordt dan ingetrokken. Ingetrokken beleid trekt de beheerder in, met een reden.",
  "Elk stuk heeft een eigenaar in de organisatie, die het meldt als er iets verandert, en een datum waarop de beheerder het opnieuw bekijkt.",
];

// ── Het kennisvoorstel (T1) ──────────────────────────────────────────────────────────────────────────────────────────
// De spiegel van BRONSOORTEN, VOORSTELSTATUSSEN en VOORSTELSTATUS_LABEL in `bronmodel/contenttoets.py` (drift:
// `kennisvoorstel.test.ts`); het object zelf is `api/app/kennisvoorstellen.py`.

export type Bronsoort = "regeling" | "document";
export type VoorstelStatus = "ingediend" | "in_behandeling" | "aanvulling_gevraagd" | "opgenomen" | "afgewezen" | "teruggetrokken";

export const BRONSOORTEN: readonly Bronsoort[] = ["regeling", "document"];
export const VOORSTELSTATUSSEN: readonly VoorstelStatus[] = ["ingediend", "in_behandeling", "aanvulling_gevraagd", "opgenomen",
  "afgewezen", "teruggetrokken"];
export const OPEN_STATUSSEN: readonly VoorstelStatus[] = ["ingediend", "in_behandeling", "aanvulling_gevraagd"];
export const VOORSTELSTATUS_LABEL: Record<VoorstelStatus, string> = {
  ingediend: "Ingediend", in_behandeling: "In behandeling", aanvulling_gevraagd: "Aanvulling gevraagd", opgenomen: "Opgenomen",
  afgewezen: "Afgewezen", teruggetrokken: "Teruggetrokken",
};
/** De toon van het label: geel wacht op iemand, groen is opgenomen, rood afgewezen. */
export const VOORSTELSTATUS_TOON: Record<VoorstelStatus, StatusToon> = {
  ingediend: "geel", in_behandeling: "geel", aanvulling_gevraagd: "geel", opgenomen: "groen", afgewezen: "rood",
  teruggetrokken: "neutraal",
};

export interface VoorstelHerkomst {
  gesprek_id: string; run_id: string; nr: number; citaat: string; oordeel: string; peildatum: string;
  toelichting: string; door: string; op: string;
  /** Bij een document: waar de regel staat. */
  passage?: { pagina: number; tekst: string } | null;
}

/** Wat de kennisbank vraagt (P6): soort, versie, datum, eventueel einddatum, en wie het vaststelde. */
export interface KennisGegevens { soort: KennisSoort; versie: string; datum: string; geldig_tot: string; vaststeller: string }

export interface VoorstelBesluitInfo {
  besluit: string; reden: string; door: string; op: string; waar?: string; link?: string;
  /** Bij opname in de kennisbank (T3): het stuk, de versie die het verving, en de gegevens zoals opgenomen. */
  kennisbank_id?: string; vervangt?: string; kennis?: KennisGegevens;
}

export interface Kennisvoorstel {
  id: string; bronsoort: Bronsoort; status: VoorstelStatus; titel: string;
  gegevens: {
    bwb_id?: string; url?: string; citeertitel?: string;
    document_id?: string; sha256?: string; bestandsnaam?: string; eenheid?: string; paginas?: number; kennis?: KennisGegevens;
  };
  besluit: VoorstelBesluitInfo | null;
  ingediend_door: string; ingediend_op: string; bijgewerkt_op: string;
  indieners: string[]; aantal_toetsen: number; herkomst: VoorstelHerkomst[];
}

/** Een gepubliceerde regeling als bron: een BWB-id, een link of een citeertitel (één is genoeg). */
export interface RegelingBron { soort: "regeling"; bwb_id?: string; url?: string; citeertitel?: string }

/** Een document dat al in Lex staat (eigen of gedeeld), met de plek van de regel en de gegevens voor de kennisbank. */
export interface DocumentBron {
  soort: "document"; document_id: string; pagina: number; passage: string; titel: string;
  kennissoort: KennisSoort; versie: string; datum: string; geldig_tot?: string; vaststeller: string;
}

export interface Indienen {
  herkomst: { gesprek_id: string; run_id: string; nr: number };
  bron: RegelingBron | DocumentBron;
  toelichting: string;
  vrijgave: boolean;
}

export interface BeheerBesluit {
  besluit: "in_behandeling" | "opgenomen" | "afgewezen" | "aanvulling"; reden?: string; link?: string;
  /** Bij opname van een document: wat de beheerder aanpaste, en de versie die het vervangt. */
  titel?: string; kennissoort?: KennisSoort; versie?: string; datum?: string; geldig_tot?: string; vervangt?: string;
}

/** Wat de indiener aanvult als de beheerder erom vraagt (T3). */
export interface Aanvulling {
  toelichting?: string; titel?: string; kennissoort?: KennisSoort; versie?: string; datum?: string; geldig_tot?: string;
  wis_geldig_tot?: boolean; vaststeller?: string;
}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

/** Tolerant lezen: een voorstel zonder id, status of titel valt weg. */
export function parseKennisvoorstellen(v: unknown): Kennisvoorstel[] {
  if (!Array.isArray(v)) return [];
  return v.filter((x): x is Kennisvoorstel => isObj(x) && typeof x.id === "string" && typeof x.titel === "string" &&
    VOORSTELSTATUSSEN.includes(x.status as VoorstelStatus) && BRONSOORTEN.includes(x.bronsoort as Bronsoort))
    .map((x) => ({ ...x, gegevens: isObj(x.gegevens) ? x.gegevens : {}, besluit: isObj(x.besluit) ? x.besluit : null,
      indieners: Array.isArray(x.indieners) ? x.indieners : [], aantal_toetsen: Number(x.aantal_toetsen) || 0,
      herkomst: Array.isArray(x.herkomst) ? x.herkomst : [] }));
}

export function isOpen(v: Pick<Kennisvoorstel, "status">): boolean {
  return OPEN_STATUSSEN.includes(v.status);
}

/** Wat de redacteur over de bron invult; de fout die het formulier vooraf toont (de api beslist). */
export function regelingFout(r: { bwb_id: string; url: string; citeertitel: string }): string | null {
  if (!r.bwb_id.trim() && !r.url.trim() && !r.citeertitel.trim()) return "Noem de regeling: een BWB-id, een link of de citeertitel.";
  if (r.bwb_id.trim() && !/^BWBR\d{7}$/i.test(r.bwb_id.trim())) return "Een BWB-id heeft de vorm BWBR0024096.";
  if (r.url.trim() && !/^https?:\/\//.test(r.url.trim())) return "Een link begint met https://.";
  return null;
}

/** De gegevens van een document als bron, vooraf getoetst (de api beslist). */
export function documentFout(d: { pagina: string; versie: string; datum: string; geldigTot: string; vaststeller: string }): string | null {
  if (!/^\d+$/.test(d.pagina.trim()) || Number(d.pagina) < 1) return "Vul de pagina of het blok in waar de regel staat.";
  if (!d.vaststeller.trim()) return "Vul in wie het beleid vaststelde.";
  if (!d.versie.trim()) return "Vul de versie in.";
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d.datum)) return "Vul de datum van vaststelling in.";
  if (d.geldigTot && d.geldigTot < d.datum) return "Geldig tot ligt voor de datum van vaststelling.";
  return null;
}

/** Een regel over de gegevens voor de kennisbank: "Beleid · versie 3 · 12 mrt 2026 · vastgesteld door MT Invordering". */
export function kennisRegel(k: KennisGegevens | undefined): string {
  if (!k) return "";
  return [KENNIS_SOORT_LABEL[k.soort] ?? k.soort, k.versie && `versie ${k.versie}`, k.datum && datumKort(k.datum),
    k.geldig_tot && `geldig tot ${datumKort(k.geldig_tot)}`, k.vaststeller && `vastgesteld door ${k.vaststeller}`]
    .filter(Boolean).join(" · ");
}

/** De zin bij een bevinding in het paneel: wat er met het voorstel gebeurde. */
export function statusZin(v: Kennisvoorstel): string {
  const b = v.besluit;
  switch (v.status) {
    case "opgenomen":
      return b?.waar === "graaf"
        ? `${v.titel} is opgenomen in de graaf${b.op ? ` op ${datumKort(b.op)}` : ""}. Na de volgende import leest Lex de regeling.`
        : `${v.titel} is opgenomen in de kennisbank${b?.op ? ` op ${datumKort(b.op)}` : ""}. Lex vindt het bij een volgende toets.`;
    case "afgewezen":
      return `Je voorstel is afgewezen${b?.reden ? `: “${b.reden}”` : "."}`;
    case "teruggetrokken":
      return "Je voorstel is teruggetrokken.";
    case "aanvulling_gevraagd":
      return `De beheerder vraagt een aanvulling${b?.reden ? `: “${b.reden}”` : "."}`;
    default:
      return `${v.titel} is voorgesteld${v.bronsoort === "regeling" ? " voor de graaf" : " voor de kennisbank"}. Een beheerder beoordeelt het.`;
  }
}

/** Het origineel van het document van een voorstel, als bijlage (beheer; een gewone link, zoals `documentBestandUrl`). */
export function voorstelBestandUrl(id: string): string {
  return `/api/admin/kennisvoorstellen/${pathSegment(id)}/bestand`;
}
