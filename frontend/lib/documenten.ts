// Eigen documenten (ADR-019, fase 3): de rekenkern van de werkplek. Wat de api (`api/app/documenten.py`) stuurt, lezen
// we hier streng in; de upload, de chips, het paneel en de beheertab rekenen alleen met wat hier staat.
//
// Een document is **nooit wettekst** (D4): het heeft een eigen vindplaats `doc:<id>:p<n>` met offsets in Unicode-
// codepoints binnen die pagina, een eigen groep in de bronnenlijst en een eigen paneel. Een document zonder pagina's
// (TXT, MD, DOCX; fase 4, 4c) heeft blokken: `doc:<id>:b<n>`, met de offsets binnen dat blok.

import { aantal } from "./aantal";
import { datumTekst, vandaagIso } from "./datum";
import type { HastKnoop } from "./markering";
import type { Bron } from "./types";
import { pathSegment } from "./url";

/** Het origineel van een eigen document: pdf.js leest het in het paneel, en een link downloadt het. */
export const documentBestandUrl = (id: string): string => `/api/documenten/${pathSegment(id)}/bestand`;

/** @public Gelezen door een drift-test buiten de frontend. */
export type DocumentStatus = "ontvangen" | "controle" | "verwerken" | "klaar" | "geweigerd" | "verwijderd" | "ingetrokken";
const STATUSSEN: readonly DocumentStatus[] = ["ontvangen", "controle", "verwerken", "klaar", "geweigerd", "verwijderd", "ingetrokken"];

/** Privé, gedeeld in een werkgebied (ADR-019, plan fase 5, 5e), of een stuk in de kennisbank (`platform`, 5f). */
export type DocumentScope = "gebruiker" | "werkgebied" | "platform";
const SCOPES: readonly DocumentScope[] = ["gebruiker", "werkgebied", "platform"];

/** De soort van een stuk in de kennisbank (spoor E). */
export type KennisSoort = "beleid" | "handleiding" | "overig";
export const KENNIS_SOORTEN: readonly KennisSoort[] = ["beleid", "handleiding", "overig"];
export const KENNIS_SOORT_LABEL: Record<KennisSoort, string> = { beleid: "Beleid", handleiding: "Handleiding", overig: "Overig" };

/** Versie, datum, geldigheid en intrekken van een stuk in de kennisbank (spoor E D8; api `kennisbank_velden`). */
export interface Kennisstuk {
  versie: string | null;
  /** De datum van het stuk (ISO). */
  datum: string | null;
  /** Het begin van de gelding (ADR-020 R3), door de beoordelaar ingevuld; null = onbekend (een ouder antwoord: weg). */
  geldig_vanaf?: string | null;
  geldig_tot: string | null;
  soort: KennisSoort | null;
  /** Het stuk dat dit vervangt (een vorige versie). */
  vervangt: string | null;
  /** De versie die dit verving (alleen in de lijst van de kennisbank). */
  vervangen_door: string | null;
  geupload_door: string | null;
  ingetrokken_op: string | null;
  ingetrokken_door: string | null;
  intrekreden: string | null;
  /** Het kennisvoorstel waaruit het stuk komt (plan contenttoets-bronnen, T3); leeg bij een eigen upload. */
  voorstel_id?: string | null;
  /** Wie in de organisatie het stuk bijhoudt (plan contenttoets-bronnen, P7). */
  eigenaar?: string | null;
  /** Wanneer de beheerder het opnieuw bekijkt (ISO); leeg bij een stuk met een einddatum. */
  herbeoordelen_op?: string | null;
  /** De wetsverwijzingen in het stuk (plan kennis-retrieval X1c; alleen in de lijst van de kennisbank). */
  verwijzingen?: Verwijzingstelling | null;
}

/** Hoeveel bepalingen een stuk noemt, en hoeveel daarvan niet meer kloppen: vervallen of vernummerd (X1c). `getoetst`
 * is false zolang de api de graaf niet kon bereiken. */
export interface Verwijzingstelling {
  aantal: number;
  kloppen_niet: number;
  getoetst: boolean;
}

/** De regel over de wetsverwijzingen van een stuk in *Beheer › Kennisbank*, of null als er niets te zeggen is. */
export function verwijzingenRegel(v: Verwijzingstelling | null | undefined): { tekst: string; klopt: boolean } | null {
  if (!v) return null;
  if (!v.getoetst) return { tekst: "Wetsverwijzingen nog niet getoetst tegen de kennisgraaf", klopt: true };
  if (!v.aantal) return null;
  if (!v.kloppen_niet) return { tekst: `${aantal(v.aantal, "wetsverwijzing", "wetsverwijzingen")}, alle bekend`, klopt: true };
  return { tekst: `${aantal(v.kloppen_niet, "wetsverwijzing klopt", "wetsverwijzingen kloppen")} niet meer `
    + `(vervallen of vernummerd), van ${v.aantal}`, klopt: false };
}

/** Eén document zoals de api het toont: metadata, nooit de inhoud (K9). */
export interface EigenDocument {
  id: string;
  /** Wie het uploadde. Alleen die deelt, maakt privé en verwijdert (of de beheerder). */
  eigenaar: string;
  scope: DocumentScope;
  /** Het werkgebied waarin het gedeeld is; null = privé. */
  werkgebied_id: string | null;
  titel: string;
  bestandsnaam: string;
  grootte: number;
  /** Het aantal pagina's, of bij een blokdocument het aantal blokken (zie `eenheid`). */
  paginas: number | null;
  /** `pagina` (PDF) of `blok` (TXT, MD, DOCX; 4c). */
  eenheid: Eenheid;
  tokens_geschat: number | null;
  status: DocumentStatus;
  weigerreden: string | null;
  geupload_op: string | null;
  laatst_gebruikt_op: string | null;
  verloopt_op: string | null;
  verwijderd_op: string | null;
  verwijderd_door: string | null;
  /** De pagina's met een afbeelding en die alleen beeld zijn; null = onbekend (een document van vóór die telling). */
  beelden: DocumentBeelden | null;
  /** De gesprekken waaraan het hangt (ids). */
  gesprekken: string[];
  /** Een upload die een bestaand document trof (200 in plaats van 202). */
  bestond?: boolean;
  /** Alleen bij een stuk uit de kennisbank (scope `platform`). */
  kennisbank?: Kennisstuk;
}

/** Welke pagina's een afbeelding dragen (api `documenten_store.beeldstand`). De tekstlaag draagt hun inhoud niet. */
export interface DocumentBeelden {
  met_beeld: number[];
  alleen_beeld: number[];
}

function paginaLijst(x: unknown): number[] {
  return Array.isArray(x) ? x.filter((n): n is number => Number.isInteger(n) && n > 0) : [];
}

export function parseBeelden(x: unknown): DocumentBeelden | null {
  if (!isRecord(x)) return null;
  return { met_beeld: paginaLijst(x.met_beeld), alleen_beeld: paginaLijst(x.alleen_beeld) };
}

/** "p. 2" of "p. 1, 2 en 5". */
export function paginasTekst(nummers: readonly number[]): string {
  return "p. " + (nummers.length === 1 ? String(nummers[0]) : `${nummers.slice(0, -1).join(", ")} en ${nummers[nummers.length - 1]}`);
}

/** Het signaal van graph-qa voor een waarde die Lex van een paginabeeld afleest (`grounding.AFGELEZEN`). */
export const AFGELEZEN_VOORVOEGSEL = "afgelezen van het beeld van ";

/** De signalen van de controle in tweeën: wat van een paginabeeld is afgelezen ("p. 2: 250000 euro") en de rest. */
export function splitsAfgelezen(signalen: readonly string[]): { afgelezen: string[]; onbevestigd: string[] } {
  const afgelezen: string[] = [];
  const onbevestigd: string[] = [];
  for (const s of signalen) {
    if (s.startsWith(AFGELEZEN_VOORVOEGSEL)) afgelezen.push(s.slice(AFGELEZEN_VOORVOEGSEL.length));
    else onbevestigd.push(s);
  }
  return { afgelezen, onbevestigd };
}

/** Wat Lex met een afbeelding doet (ADR-019 fase 6): hij bekijkt de pagina als beeld als de vraag erover gaat. */
export const BEELD_UITLEG = "Lex bekijkt een afbeelding als beeld als je vraag erover gaat; controleer wat hij ervan afleest.";

/** Wat de jurist over de afbeeldingen in een document moet weten, of null: Lex leest alleen de tekst. */
export function beeldMelding(b: DocumentBeelden | null): string | null {
  if (!b?.met_beeld.length) return null;
  const alleen = b.alleen_beeld;
  const rest = b.met_beeld.filter((n) => !alleen.includes(n));
  const delen = [
    alleen.length ? `${paginasTekst(alleen)} ${alleen.length === 1 ? "is" : "zijn"} alleen beeld` : "",
    rest.length ? `op ${paginasTekst(rest)} ${rest.length === 1 ? "staat een afbeelding" : "staan afbeeldingen"}` : "",
  ].filter(Boolean);
  const zin = delen.join("; ");
  return `${zin[0].toUpperCase()}${zin.slice(1)}. ${BEELD_UITLEG}`;
}

/** De limieten en de bewaartermijn (D6, D8), zoals de beheerder ze zette. */
export interface DocumentBeleid {
  max_mb: number;
  max_paginas: number;
  max_per_gesprek: number;
  max_per_gebruiker: number;
  max_mb_per_gebruiker: number;
  bewaardagen: number;
  /** De kennisbank (5f): hoeveel stukken en hoeveel MB samen, ingetrokken versies meegeteld. */
  max_kennisbank: number;
  max_mb_kennisbank: number;
}
export const BELEID_SLEUTELS: readonly (keyof DocumentBeleid)[] = [
  "max_mb", "max_paginas", "max_per_gesprek", "max_per_gebruiker", "max_mb_per_gebruiker", "bewaardagen",
  "max_kennisbank", "max_mb_kennisbank",
];

export interface DocumentStand {
  aan: boolean;
  formaten: string[];
  beleid: DocumentBeleid | null;
}

/** Wat de werkplek doet als de stand niet te lezen is: alsof de functie uit staat (geen paperclip, geen tab). */
export const DOCUMENTEN_UIT: DocumentStand = { aan: false, formaten: [], beleid: null };

/** De vaste melding bij het uploaden (D8). */
export const UPLOAD_MELDING = "Upload geen documenten met persoonsgegevens of vertrouwelijke casusinformatie.";

/** De melding bij het delen in een werkgebied (besluit F5, 3 dec 2026): een werkgebied heeft geen ledenlijst. */
export const DELEN_MELDING = "Iedere gebruiker van Lex kan dit document lezen.";

export function isGedeeld(d: Pick<EigenDocument, "scope"> | undefined): boolean {
  return d?.scope === "werkgebied";
}

export function isKennisbank(d: Pick<EigenDocument, "scope"> | undefined): boolean {
  return d?.scope === "platform";
}

/** "3 pagina's" of, bij een document zonder pagina's (TXT, MD, DOCX; 4c), "8 blokken"; null zonder aantal. Elke lijst met
 *  documenten toont de omvang hiermee, zodat een blokdocument nergens pagina's heet. */
export function omvangTekst(d: Pick<EigenDocument, "paginas" | "eenheid">): string | null {
  if (!d.paginas) return null;
  return d.eenheid === "blok" ? aantal(d.paginas, "blok", "blokken") : aantal(d.paginas, "pagina", "pagina's");
}

/** Of een datum (ISO) voorbij is, gezien vanaf `vandaag` (ISO, standaard vandaag in de lokale kalender). */
export function nietMeerGeldig(k: Pick<Kennisstuk, "geldig_tot"> | undefined, vandaag?: string): boolean {
  if (!k?.geldig_tot) return false;
  const nu = vandaag ?? vandaagIso();
  return k.geldig_tot < nu;
}

/** "Handleiding · versie 2026-1 · 15 januari 2026 · geldig tot 31 december 2026": versie en datum staan altijd in beeld
 *  (spoor E). Een stuk waarvan de geldigheid voorbij is, zegt dat. */
export function kennisMeta(k: Kennisstuk | undefined, vandaag?: string): string {
  if (!k) return "";
  return [
    k.soort ? KENNIS_SOORT_LABEL[k.soort] : null,
    k.versie ? `versie ${k.versie}` : null,
    k.datum ? datumTekst(k.datum) : null,
    k.geldig_vanaf ? `geldig vanaf ${datumTekst(k.geldig_vanaf)}` : null,
    k.geldig_tot ? (nietMeerGeldig(k, vandaag) ? `niet meer geldig sinds ${datumTekst(k.geldig_tot)}`
      : `geldig tot ${datumTekst(k.geldig_tot)}`) : null,
    k.herbeoordelen_op ? `herbeoordelen op ${datumTekst(k.herbeoordelen_op)}` : null,
    k.eigenaar ? `eigenaar: ${k.eigenaar}` : null,
  ].filter(Boolean).join(" · ");
}

/** Moet de beheerder dit geldende stuk opnieuw bekijken (P7)? De datum is vandaag of voorbij. */
export function teHerbeoordelen(d: Pick<EigenDocument, "status" | "kennisbank">, vandaag = vandaagIso()): boolean {
  const op = d.kennisbank?.herbeoordelen_op;
  return d.status === "klaar" && !!op && op <= vandaag;
}

function parseKennisstuk(x: unknown): Kennisstuk | undefined {
  if (!isRecord(x)) return undefined;
  const soort = KENNIS_SOORTEN.find((s) => s === x.soort) ?? null;
  return {
    versie: ofNull(x.versie), datum: ofNull(x.datum), geldig_vanaf: ofNull(x.geldig_vanaf), geldig_tot: ofNull(x.geldig_tot), soort, vervangt: ofNull(x.vervangt),
    vervangen_door: ofNull(x.vervangen_door), geupload_door: ofNull(x.geupload_door), ingetrokken_op: ofNull(x.ingetrokken_op),
    ingetrokken_door: ofNull(x.ingetrokken_door), intrekreden: ofNull(x.intrekreden), voorstel_id: ofNull(x.voorstel_id),
    eigenaar: ofNull(x.eigenaar), herbeoordelen_op: ofNull(x.herbeoordelen_op),
    verwijzingen: parseVerwijzingen(x.verwijzingen),
  };
}

function parseVerwijzingen(x: unknown): Verwijzingstelling | null {
  if (!isRecord(x)) return null;
  const n = getal(x.aantal), weg = getal(x.kloppen_niet);
  if (n === null || weg === null) return null;
  return { aantal: n, kloppen_niet: weg, getoetst: x.getoetst !== false };
}

const PDF = "application/pdf";

function isRecord(x: unknown): x is Record<string, unknown> {
  return typeof x === "object" && x !== null && !Array.isArray(x);
}
const tekst = (x: unknown): string => (typeof x === "string" ? x : "");
const ofNull = (x: unknown): string | null => (typeof x === "string" && x ? x : null);
const getal = (x: unknown): number | null => (typeof x === "number" && Number.isFinite(x) ? x : null);

function parseBeleid(x: unknown): DocumentBeleid | null {
  if (!isRecord(x)) return null;
  const uit: Partial<DocumentBeleid> = {};
  for (const k of BELEID_SLEUTELS) {
    const w = getal(x[k]);
    if (w === null) return null;
    uit[k] = w;
  }
  return uit as DocumentBeleid;
}

export function parseDocumentStand(x: unknown): DocumentStand {
  if (!isRecord(x) || x.aan !== true) return DOCUMENTEN_UIT;
  const formaten = Array.isArray(x.formaten) ? x.formaten.filter((f): f is string => typeof f === "string") : [PDF];
  return { aan: true, formaten: formaten.length ? formaten : [PDF], beleid: parseBeleid(x.beleid) };
}

export function parseDocument(x: unknown): EigenDocument | null {
  if (!isRecord(x) || typeof x.id !== "string" || !x.id) return null;
  const status = STATUSSEN.find((s) => s === x.status);
  if (!status) return null;
  return {
    id: x.id, eigenaar: tekst(x.eigenaar), scope: SCOPES.find((s) => s === x.scope) ?? "gebruiker",
    werkgebied_id: ofNull(x.werkgebied_id), titel: tekst(x.titel) || tekst(x.bestandsnaam), bestandsnaam: tekst(x.bestandsnaam),
    grootte: getal(x.grootte) ?? 0, paginas: getal(x.paginas), eenheid: x.eenheid === "blok" ? "blok" : "pagina",
    tokens_geschat: getal(x.tokens_geschat), status,
    weigerreden: ofNull(x.weigerreden), geupload_op: ofNull(x.geupload_op), laatst_gebruikt_op: ofNull(x.laatst_gebruikt_op),
    verloopt_op: ofNull(x.verloopt_op), verwijderd_op: ofNull(x.verwijderd_op), verwijderd_door: ofNull(x.verwijderd_door),
    beelden: parseBeelden(x.beelden),
    gesprekken: Array.isArray(x.gesprekken) ? x.gesprekken.filter((g): g is string => typeof g === "string") : [],
    ...(x.bestond === true ? { bestond: true } : {}),
    ...(x.scope === "platform" && parseKennisstuk(x.kennisbank) ? { kennisbank: parseKennisstuk(x.kennisbank) } : {}),
  };
}

export function parseDocumenten(x: unknown): EigenDocument[] {
  return Array.isArray(x) ? x.flatMap((d) => parseDocument(d) ?? []) : [];
}

// --- de beheertab (K9: alleen metadata) ---------------------------------------------------------------------------

interface DocumentSom { eigenaar: string; aantal: number; grootte: number }
export interface DocumentBeheer { documenten: EigenDocument[]; per_eigenaar: DocumentSom[] }
export interface DocumentAuditRegel {
  id: number;
  document_id: string | null;
  eigenaar: string | null;
  actie: string;
  actor: string;
  rol: string;
  reden: string | null;
  tijdstip: string | null;
}
export interface DocumentInstellingen { beleid: DocumentBeleid; standaard: DocumentBeleid | null; maximum: DocumentBeleid | null }

export function parseDocumentBeheer(x: unknown): DocumentBeheer {
  if (!isRecord(x)) return { documenten: [], per_eigenaar: [] };
  const per = Array.isArray(x.per_eigenaar) ? x.per_eigenaar.flatMap((s): DocumentSom[] => (isRecord(s) && typeof s.eigenaar === "string"
    ? [{ eigenaar: s.eigenaar, aantal: getal(s.aantal) ?? 0, grootte: getal(s.grootte) ?? 0 }] : [])) : [];
  return { documenten: parseDocumenten(x.documenten), per_eigenaar: per };
}

export function parseDocumentAudit(x: unknown): DocumentAuditRegel[] {
  if (!Array.isArray(x)) return [];
  return x.flatMap((r): DocumentAuditRegel[] => (isRecord(r) && typeof r.actie === "string" ? [{
    id: getal(r.id) ?? 0, document_id: ofNull(r.document_id), eigenaar: ofNull(r.eigenaar), actie: r.actie,
    actor: tekst(r.actor), rol: tekst(r.rol), reden: ofNull(r.reden), tijdstip: ofNull(r.tijdstip),
  }] : []));
}

export function parseDocumentInstellingen(x: unknown): DocumentInstellingen | null {
  if (!isRecord(x)) return null;
  const beleid = parseBeleid(x.beleid);
  return beleid ? { beleid, standaard: parseBeleid(x.standaard), maximum: parseBeleid(x.maximum) } : null;
}

/** De namen van de instellingen in de beheertab. */
export const BELEID_LABEL: Record<keyof DocumentBeleid, { label: string; eenheid: string }> = {
  max_mb: { label: "Grootte per document", eenheid: "MB" },
  max_paginas: { label: "Pagina's per document", eenheid: "pagina's" },
  max_per_gesprek: { label: "Documenten per gesprek", eenheid: "documenten" },
  max_per_gebruiker: { label: "Documenten per gebruiker", eenheid: "documenten" },
  max_mb_per_gebruiker: { label: "Omvang per gebruiker", eenheid: "MB" },
  bewaardagen: { label: "Bewaartermijn na het laatste gebruik", eenheid: "dagen" },
  max_kennisbank: { label: "Stukken in de kennisbank", eenheid: "stukken" },
  max_mb_kennisbank: { label: "Omvang van de kennisbank", eenheid: "MB" },
};

/** De wijzigingen ten opzichte van wat er stond, of een fout als een waarde geen geheel getal binnen 1 en het maximum is. */
export function beleidWijziging(oud: DocumentBeleid, invoer: Record<keyof DocumentBeleid, string>, maximum: DocumentBeleid | null):
  { wijziging: Partial<DocumentBeleid>; fout?: string } {
  const wijziging: Partial<DocumentBeleid> = {};
  for (const k of BELEID_SLEUTELS) {
    const ruw = invoer[k].trim();
    if (!/^\d+$/.test(ruw)) return { wijziging: {}, fout: `${BELEID_LABEL[k].label}: vul een heel getal in.` };
    const w = Number(ruw);
    const max = maximum?.[k];
    if (w < 1 || (max !== undefined && w > max)) {
      return { wijziging: {}, fout: `${BELEID_LABEL[k].label}: kies een waarde tussen 1 en ${max ?? "het maximum"}.` };
    }
    if (w !== oud[k]) wijziging[k] = w;
  }
  return { wijziging };
}

// --- de upload en de chips ----------------------------------------------------------------------------------------

/** Waar een bijlage staat: de client is nog aan het uploaden, de api verwerkt (status), of het ging mis. */
export type BijlageFase = "uploaden" | DocumentStatus | "fout";

export const FASE_LABEL: Record<BijlageFase, string> = {
  uploaden: "Uploaden", ontvangen: "Ontvangen", controle: "Controleren", verwerken: "Verwerken", klaar: "Klaar",
  geweigerd: "Geweigerd", verwijderd: "Verwijderd", ingetrokken: "Ingetrokken", fout: "Niet toegevoegd",
};

export function faseToon(fase: BijlageFase): "groen" | "geel" | "rood" | "neutraal" {
  if (fase === "klaar") return "groen";
  if (fase === "geweigerd" || fase === "fout") return "rood";
  if (fase === "verwijderd" || fase === "ingetrokken") return "neutraal";
  return "geel";
}

/** Loopt de verwerking nog (dan peilt de werkplek de status)? */
export function loopt(fase: BijlageFase): boolean {
  return fase === "uploaden" || fase === "ontvangen" || fase === "controle" || fase === "verwerken";
}

/** "2,4 MB", "820 kB", "312 bytes". */
export function grootteTekst(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toLocaleString("nl-NL", { maximumFractionDigits: 1 })} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} kB`;
  return `${bytes} bytes`;
}

/** Een PDF volgens wat de browser weet: het type, of bij een leeg type de extensie. */
export function isPdf(bestand: { name: string; type: string }): boolean {
  return bestand.type === PDF || (!bestand.type && /\.pdf$/i.test(bestand.name));
}

const DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";

/** Wat Lex leest (api `documenten_store.SOORTEN`): PDF, en Word, tekst en Markdown in blokken (4c). */
export const BESTANDSTYPEN = `application/pdf,.pdf,${DOCX},.docx,text/plain,.txt,text/markdown,.md,.markdown`;
const SOORTEN_TEKST = "PDF-, Word-, tekst- en Markdown-bestanden";
/** De soorten kort, voor de paperclip en de dropzone. */
export const BESTANDSSOORTEN = "PDF, Word, tekst of Markdown";

/** Een Word-, tekst- of Markdownbestand op de extensie: een browser stuurt bij `.md` vaak geen of een algemeen type. */
function isTekstbestand(bestand: { name: string; type: string }): boolean {
  if (/\.docx$/i.test(bestand.name)) return ["", DOCX, "application/octet-stream", "application/zip"].includes(bestand.type);
  return /\.(txt|md|markdown)$/i.test(bestand.name)
    && ["", "text/plain", "text/markdown", "text/x-markdown", "application/octet-stream"].includes(bestand.type);
}

/** Het type van een upload: wat de browser weet, of bij een leeg type de extensie (een `.pdf` zonder type is een PDF;
 *  een `.md` komt vaak zonder type, en de api toetst de inhoud). */
export function uploadType(bestand: { name: string; type: string }): string {
  if (bestand.type) return bestand.type;
  return /\.pdf$/i.test(bestand.name) ? "application/pdf" : "application/octet-stream";
}

/** De toets vooraf: alleen wat Lex leest en niet groter dan de grens. De api beslist; dit spaart alleen een vergeefse
 *  upload. Geeft de reden, of `null` als het bestand door mag. */
export function toetsBestand(bestand: { name: string; type: string; size: number }, beleid: DocumentBeleid | null): string | null {
  if (!isPdf(bestand) && !isTekstbestand(bestand)) return `Alleen ${SOORTEN_TEKST} kunnen erbij.`;
  if (bestand.size === 0) return "Het bestand is leeg.";
  if (beleid && bestand.size > beleid.max_mb * 1024 * 1024) return `Het bestand is groter dan ${beleid.max_mb} MB.`;
  return null;
}

/** De leesbare reden van een mislukte upload of koppeling; de melding van de api gaat voor. */
export function uploadFoutTekst(e: { status?: number; detail?: string } | null | undefined): string {
  const detail = e?.detail?.trim();
  if (detail && !detail.startsWith("{") && !/^HTTP \d+$/.test(detail)) return detail;
  switch (e?.status) {
    case 413: return "Het bestand is te groot.";
    case 415: return `Alleen ${SOORTEN_TEKST} kunnen erbij.`;
    case 409: return "Je zit aan de grens van het aantal documenten.";
    case 404: return "Eigen documenten staan hier niet aan.";
    default: return "Het document kon niet worden toegevoegd.";
  }
}

// --- de vindplaats en de bron in een antwoord ---------------------------------------------------------------------

/** `doc:<uuid>:p<n>` of `doc:<uuid>:b<n>` (D4, 4c). Streng: alleen deze vorm met een uuid, zodat het model geen
 *  document kan "verzinnen". De letter is klein, zoals in `bronmodel.extern._DOC_RE`. */
const VINDPLAATS = /^doc:([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}):([pb])([1-9]\d{0,5})$/;

export type Eenheid = "pagina" | "blok";

/** `pagina` is het nummer van de pagina of het blok; `eenheid` zegt welke van de twee. */
export interface DocVindplaats { id: string; pagina: number; eenheid: Eenheid }

const eenheidVan = (letter: string): Eenheid => (letter === "b" ? "blok" : "pagina");

export function parseDocVindplaats(s: string | null | undefined): DocVindplaats | null {
  const m = (s ?? "").trim().match(VINDPLAATS);
  return m ? { id: m[1].toLowerCase(), pagina: Number(m[3]), eenheid: eenheidVan(m[2]) } : null;
}

export const docVindplaats = (v: DocVindplaats): string => `doc:${v.id}:${v.eenheid === "blok" ? "b" : "p"}${v.pagina}`;

/** "p. 3" of "blok 4". */
const eenheidLabel = (v: Pick<DocVindplaats, "pagina" | "eenheid">): string =>
  v.eenheid === "blok" ? `blok ${v.pagina}` : `p. ${v.pagina}`;

/** Een bron uit een eigen document: brontype `document` of een `doc:`-vindplaats. */
export function isDocumentBron(b: Pick<Bron, "brontype" | "uri">): boolean {
  return b.brontype === "document" || parseDocVindplaats(b.uri) !== null;
}

/** Wat het paneel nodig heeft om een documentbron te openen: welk document, welke pagina en de passage. */
export interface DocumentPlek extends DocVindplaats {
  titel: string;
  /** Een stuk uit de kennisbank (5f): het venster noemt het zo, niet "Eigen document". */
  kennisbank?: boolean;
  /** De offsets in codepoints binnen de paginatekst; samen of geen van beide. */
  start?: number;
  eind?: number;
}

/** De plek van een documentbron, of `null` als de vindplaats niet klopt (dan geen link: liever niets dan iets verkeerds).
 *  De offsets gelden alleen als ze samen een geldig, niet-leeg bereik zijn. */
export function documentPlek(b: Pick<Bron, "uri" | "label"> & { start?: unknown; eind?: unknown }): DocumentPlek | null {
  const v = parseDocVindplaats(b.uri);
  if (!v) return null;
  const start = getal(b.start), eind = getal(b.eind);
  const bereik = start !== null && eind !== null && Number.isInteger(start) && Number.isInteger(eind) && start >= 0 && eind > start;
  return { ...v, titel: documentTitel(b.label, v.pagina, v.eenheid), ...(bereik ? { start, eind } : {}) };
}

/** De titel uit het label van een bron. graph-qa noemt de pagina al in het label ("notitie, p. 3"); zonder dit werd het
 *  "notitie, p. 3, p. 3" (bevinding B7, proef op acceptatie 1 dec 2026). Alleen de eigen pagina valt weg. */
export function documentTitel(label: string | null | undefined, pagina: number, eenheid: Eenheid = "pagina"): string {
  const plek = eenheid === "blok" ? String.raw`blok\s*${pagina}` : String.raw`p\.\s*${pagina}`;
  const titel = (label ?? "").trim().replace(new RegExp(String.raw`,\s*${plek}$`), "").trim();
  return titel || "Eigen document";
}

// --- de vindplaats in de lopende tekst ------------------------------------------------------------------------------

/** `doc:<uuid>:p<n>` of `doc:<uuid>:b<n>` in een antwoord, eventueel tussen haakjes (zoals Lex citeert: `"…" (doc:<id>:p3)`). Dezelfde grenzen
 *  als `bronmodel.extern._DOC_RE`: alleen kleine letters, niet midden in een woord of een andere vindplaats. */
const VINDPLAATS_IN_TEKST =
  /(?:\(\s*)?(?<![0-9A-Za-z:])doc:([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}):([pb])([1-9]\d{0,5})(?![0-9A-Za-z_-]|:[0-9A-Za-z])(?:\s*\))?/g;

export interface TekstVindplaats extends DocVindplaats { start: number; eind: number }

/** De vindplaatsen van eigen documenten in een tekst, met haakjes erom als die er allebei staan. Zo kan de werkplek de
 *  ruwe vindplaats met de uuid vervangen door "titel, p. 3" (bevinding B3, proef op acceptatie 1 dec 2026). */
export function docVindplaatsenIn(tekst: string): TekstVindplaats[] {
  const uit: TekstVindplaats[] = [];
  for (const m of tekst.matchAll(VINDPLAATS_IN_TEKST)) {
    let start = m.index ?? 0, eind = start + m[0].length;
    const open = m[0].startsWith("("), dicht = m[0].endsWith(")");
    if (open !== dicht) {
      // Eén haakje hoort bij de zin, niet bij de vindplaats: laat het staan.
      if (open) start += m[0].indexOf("doc:");
      else eind = start + m[0].lastIndexOf(m[3]) + m[3].length;
    }
    uit.push({ id: m[1].toLowerCase(), pagina: Number(m[3]), eenheid: eenheidVan(m[2]), start, eind });
  }
  return uit;
}

/** De plek van een vindplaats in de tekst, alleen als ze een bron van de beurt is (met titel en passage). Een vindplaats
 *  die graph-qa niet als bron leverde (verzonnen, afgekeurd, van een ander) blijft platte tekst (review 1 dec 2026). */
export function plekInTekst(v: DocVindplaats, bronnen: readonly Pick<Bron, "uri" | "label" | "start" | "eind">[]): DocumentPlek | null {
  const uri = docVindplaats(v);
  const bron = bronnen.find((b) => b.uri === uri);
  return bron ? documentPlek(bron) : null;
}

/** Rehype-plugin: elke `doc:`-vindplaats in de tekst wordt een `cite` met `data-document`, die `Markdown` als
 *  `DocumentVindplaats` tekent. Op de hast-boom, net als `markeerCitaties`: de bewaarde tekst verandert niet. */
export function markeerDocumentVindplaatsen() {
  return () => (boom: HastKnoop) => {
    const loop = (knoop: HastKnoop): void => {
      if (!knoop.children?.length || ["code", "pre", "a", "cite"].includes(knoop.tagName ?? "")) return;
      const nieuw: HastKnoop[] = [];
      for (const kind of knoop.children) {
        if (kind.type !== "text" || !kind.value) {
          loop(kind);
          nieuw.push(kind);
          continue;
        }
        let pos = 0;
        for (const v of docVindplaatsenIn(kind.value)) {
          if (v.start > pos) nieuw.push({ type: "text", value: kind.value.slice(pos, v.start) });
          nieuw.push({ type: "element", tagName: "cite", properties: { dataDocument: docVindplaats(v) },
            children: [{ type: "text", value: kind.value.slice(v.start, v.eind) }] });
          pos = v.eind;
        }
        nieuw.push(pos === 0 ? kind : { type: "text", value: kind.value.slice(pos) });
      }
      knoop.children = nieuw.filter((k) => k.type !== "text" || k.value);
    };
    loop(boom);
  };
}

/** "notitie.pdf, p. 3" of "memo, blok 4". */
export function plekLabel(p: Pick<DocumentPlek, "titel" | "pagina"> & { eenheid?: Eenheid }): string {
  return `${p.titel}, ${eenheidLabel({ pagina: p.pagina, eenheid: p.eenheid ?? "pagina" })}`;
}

// --- de markering op de offsets -----------------------------------------------------------------------------------

/** De paginatekst in drie delen rond de passage, op codepoints (zoals de tekstankers van `bronmodel`): een emoji of een
 *  teken buiten het BMP telt als één. Valt het bereik buiten de tekst, dan geen markering. */
/** Een woord dat in een PDF aan het eind van een regel is afgebroken, staat in de canonieke tekst met U+FFFE op de plek
 *  van het streepje ("pachtover￾eenkomst"; meting 4d, 3 dec 2026). De werkplek toont daar een streepje: één teken
 *  voor één teken, dus de offsets van een passage blijven kloppen, en pdf.js heeft op het origineel ook een streepje. */
const AFBREEKTEKEN = "￾";

export function leesbaar(tekst: string): string {
  return tekst.replaceAll(AFBREEKTEKEN, "-");
}

export function markeerDelen(paginatekst: string, start?: number, eind?: number): { voor: string; passage: string; na: string } | null {
  if (start === undefined || eind === undefined) return null;
  const tekens = [...paginatekst];
  if (start < 0 || eind <= start || eind > tekens.length) return null;
  return { voor: tekens.slice(0, start).join(""), passage: tekens.slice(start, eind).join(""), na: tekens.slice(eind).join("") };
}

/** Witruimte telt niet mee bij het terugvinden in de tekstlaag van pdf.js: die knipt regels anders dan onze extractie. */
function zonderWit(s: string): { tekst: string; plek: number[] } {
  let tekst = "";
  const plek: number[] = [];
  [...s].forEach((c, i) => {
    if (/\s/.test(c)) return;
    tekst += c;
    plek.push(i);
  });
  return { tekst, plek };
}

/** Welke tekststukken van pdf.js (een `item` per stuk, in leesvolgorde) de passage dragen, voor de markering op het
 *  origineel. Een best-effort: de tekst van pdf.js is niet onze canonieke tekst. Vindt hij de passage niet letterlijk
 *  (zonder witruimte), dan geen markering op het beeld; de markering in de tekst staat er altijd. */
export function passageInStukken(stukken: readonly string[], passage: string): number[] {
  const gezocht = zonderWit(passage).tekst;
  if (!gezocht) return [];
  let alles = "";
  const eigenaar: number[] = [];
  stukken.forEach((s, i) => {
    const z = zonderWit(s).tekst;
    alles += z;
    for (let k = 0; k < [...z].length; k++) eigenaar.push(i);
  });
  const tekens = [...alles];
  const doel = [...gezocht];
  const begin = tekens.join("").indexOf(gezocht);
  if (begin < 0) return [];
  // indexOf telt UTF-16; reken terug naar codepoints.
  const beginCp = [...tekens.join("").slice(0, begin)].length;
  return [...new Set(eigenaar.slice(beginCp, beginCp + doel.length))];
}

/** Wat het formulier toetst voor het naar de api gaat: versie en datum verplicht, de geldigheid niet vóór de datum. */
export function kennisFout(g: { versie: string; datum: string; geldigVanaf?: string; geldigTot?: string }): string | null {
  if (!g.versie.trim()) return "Vul de versie in.";
  if (!/^\d{4}-\d{2}-\d{2}$/.test(g.datum)) return "Vul de datum van het stuk in.";
  if (g.geldigTot && g.geldigTot < g.datum) return "Geldig tot ligt voor de datum van het stuk.";
  if (g.geldigTot && g.geldigVanaf && g.geldigTot < g.geldigVanaf) return "Geldig tot ligt voor geldig vanaf.";
  return null;
}
