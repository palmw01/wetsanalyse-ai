// De bronnen onder een antwoord: ontdubbeld per bronnode en gegroepeerd per regeling.
//
// graph-qa levert sinds de canonieke bronnen (`bronmodel.vindplaats`) al één bron per bepaling, met
// `bron_iri` en `regeling`. Oudere, bewaarde berichten dragen alleen `label` + `uri`, waarin dezelfde
// bepaling als graaf-IRI én als jci kan staan. Daarom normaliseert de werkplek zelf ook, met dezelfde
// regels (`vindplaatsVan`, de spiegel van bronmodel): één weergave voor oud en nieuw.

import { bepalingenVan, type Antwoord, type AntwoordVindplaats, type Rang } from "./antwoord";
import type { NodeDoel } from "./annotatieNode";
import { koppelVermelding, vindVermeldingen } from "./citaties";
import { bronHref } from "./url";
import { bronDoel, vindplaatsVan } from "./samenhang";
import type { Bron } from "./types";
import { documentPlek, isDocumentBron, plekLabel, type DocumentPlek } from "./documenten";

interface BronItem {
  sleutel: string;
  label: string;
  soort: string;
  href?: string;
  /** Een eigen document (ADR-019): waar het paneel opent. Zonder geldige `doc:`-vindplaats geen plek, dus geen link. */
  document?: DocumentPlek;
}

/** De sleutel van de groep *Eigen documenten*: altijd de laatste, gescheiden van wettekst en connectorbronnen (D4). */
export const EIGEN_DOCUMENTEN = "eigen:documenten";
/** De sleutel van de groep *Beleid en handleidingen*: de stukken uit de kennisbank (ADR-019 plan fase 5, 5f; spoor E),
 *  onder de bronnen naast de wet en boven de eigen documenten. Ook geen wettekst. */
export const KENNISBANK = "kennisbank:documenten";

interface BronGroep {
  bwb_id: string;
  naam: string;
  /** De link van de regeling zelf, als die als bron voorkwam. */
  href?: string;
  items: BronItem[];
}

export interface Bronnenlijst {
  groepen: BronGroep[];
  /** Verwijzingen zonder herkenbare bronnode, ongewijzigd. */
  overig: BronItem[];
  aantal: number;
}

/** De naam van de groep per brontype (ADR-013), in de volgorde van `bronmodel.extern.BRONTYPEN`. */
export const BRONTYPE_NAAM: Record<string, string> = {
  wettekst_live: "Wetgeving buiten de kennisgraaf", kamerstuk: "Parlementaire stukken",
  bekendmaking: "Staatsblad en Staatscourant", uitspraak: "Uitspraken", standpunt: "Kennisgroepstandpunten (beleid)",
  eu: "EU-recht", regel: "Afleidingsregels (analyse-uitkomst)",
};
/** De naam van een rang (ADR-020 R7), de spiegel van `RANGNAAM` in `bronmodel/rang.py`: een label bij het blok, zonder
 *  getal. De groepen in de bronnenlijst blijven per brontype. */
export const RANGNAAM: Record<Rang, string> = {
  1: "Norm", 2: "Gepubliceerd beleid", 3: "Uitleg", 4: "Intern beleid", 5: "Context",
};
/** Wat een bron van die rang draagt, de spiegel van `RANGREGEL` in `bronmodel/rang.py` (ADR-020 §5). */
export const RANGREGEL: Record<Rang, string> = {
  1: "wat de wet zegt",
  2: "hoe de uitvoering de norm toepast",
  3: "hoe de norm wordt uitgelegd of tot stand kwam",
  4: "wat volgens het beleid van de organisatie geldt",
  5: "achtergrond; nooit een vindplaats voor de norm",
};

/** De zin bij een blok met een bron naast de wet, uit haar rang: wat ze draagt, en vanaf rang 2 dat ze niet zegt wat de
 *  wet zegt. Zonder rang (een ouder bericht) de vaste zin van vóór ADR-020. */
export function rangZin(brontype: string, rang?: Rang | null): string {
  const naam = BRONTYPE_NAAM[brontype] ?? "Bron naast de wet";
  if (!rang) return `${naam}, geen wettekst: het onderbouwt een uitleg, niet wat de wet zegt.`;
  const regel = RANGREGEL[rang];
  return rang === 1 ? `${naam}: ${regel}.` : `${naam}, geen wettekst: het draagt ${regel}, niet wat de wet zegt.`;
}

const BRONTYPE_VOLGORDE = ["wettekst_live", "kamerstuk", "bekendmaking", "uitspraak", "standpunt", "eu", "regel"];

/** De link van een bron: een externe vindplaats via `bronHref`; een afleidingsregel naar haar regelkaart in de werkplek
 *  (alleen een eigen pad, nooit een andere host). */
export function bronLinkVan(b: Pick<Bron, "brontype" | "link">): string | undefined {
  if (b.brontype === "regel") return b.link && /^\/werkgebieden\/[A-Za-z0-9._:-]+\/regels\/[A-Za-z0-9._:-]+$/.test(b.link) ? b.link : undefined;
  return bronHref(b.link);
}

const STRUCTUUR = ["hoofdstuk", "titeldeel", "afdeling", "paragraaf"];
const nummers = new Intl.Collator("nl", { numeric: true, sensitivity: "base" });

/** "VIIa" → [7, "a"]; geen Romeins getal → [Infinity, waarde]. Hoofdstukken heten I, II … X, VIIa, VIIbis. */
function romeins(waarde: string): [number, string] {
  const m = waarde.match(/^([IVXLC]+)([^IVXLC].*|)$/);
  if (!m) return [Infinity, waarde];
  const w: Record<string, number> = { I: 1, V: 5, X: 10, L: 50, C: 100 };
  let som = 0;
  for (let i = 0; i < m[1].length; i++) {
    const nu = w[m[1][i]], volgende = w[m[1][i + 1]] ?? 0;
    som += nu < volgende ? -nu : nu;
  }
  return [som, m[2]];
}

function vergelijkPad(a: [string, string][], b: [string, string][]): number {
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    if (!a[i] || !b[i]) return a.length - b.length;
    const [ka, va] = a[i], [kb, vb] = b[i];
    if (ka !== kb) return rang(ka) - rang(kb);
    if (va === vb) continue;
    if (ka === "hoofdstuk") {
      const [na, ra] = romeins(va), [nb, rb] = romeins(vb);
      if (na !== nb) return na - nb;
      return nummers.compare(ra, rb);
    }
    return nummers.compare(va, vb);
  }
  return 0;
}

const BIJLAGE_DELEN = ["bijlage", ...STRUCTUUR, "artikel", "lid", "o"];

/** De plek van een jci in een bijlage ("Bijlage 2, hoofdstuk 2, artikel 5"), of null. De volgorde is die van de jci;
 *  `z` en `g` (de stand) horen er niet bij. */
function bijlagePlek(ref: string): { bwb_id: string; label: string } | null {
  const m = ref.trim().match(/^jci[\d.]+:c:(BWB[RV]\d+)&(.*)$/i);
  if (!m) return null;
  const delen = m[2].split("&").map((d) => d.split("=")).filter(([k, v]) => k && v && BIJLAGE_DELEN.includes(k.toLowerCase()));
  if (!delen.length || delen[0][0].toLowerCase() !== "bijlage") return null;
  let tekst: string;
  try {
    tekst = delen.map(([k, v]) => `${k.toLowerCase() === "o" ? "onderdeel" : k.toLowerCase()} ${decodeURIComponent(v)}`).join(", ");
  } catch {
    return null;
  }
  return { bwb_id: m[1].toUpperCase(), label: tekst[0].toUpperCase() + tekst.slice(1) };
}

/** Structuur vóór artikelen, binnen de structuur in de volgorde van de boom; een bijlage staat achteraan, zoals in de wet. */
function rang(sleutel: string): number {
  if (sleutel === "bijlage") return STRUCTUUR.length + 1;
  const i = STRUCTUUR.indexOf(sleutel);
  return i >= 0 ? i : STRUCTUUR.length;
}

export function normaliseerBronnen(bronnen: readonly Bron[]): Bronnenlijst {
  const st: Verzameling = { groepen: new Map(), overig: [], gezien: new Set(), extern: new Map(), documenten: [], kennisbank: [] };
  for (const b of bronnen) voegBronToe(st, b);
  return sluitAf(st);
}

/** Wat `normaliseerBronnen` onderweg opbouwt. */
interface Verzameling {
  groepen: Map<string, BronGroep & { paden: Map<string, [string, string][]> }>;
  overig: BronItem[];
  gezien: Set<string>;
  extern: Map<string, BronGroep>;
  documenten: BronItem[];
  kennisbank: BronItem[];
}

/** Voor het eerst gezien? Zo ja, dan telt hij vanaf nu als gezien. */
function eersteKeer(st: Verzameling, sleutel: string): boolean {
  if (st.gezien.has(sleutel)) return false;
  st.gezien.add(sleutel);
  return true;
}

/** De groep van een regeling; de naam van de regeling wint van het kale BWB-id zodra een bron hem noemt. */
function regelingGroep(st: Verzameling, bwbId: string, regeling: Bron["regeling"]) {
  let groep = st.groepen.get(bwbId);
  if (!groep) {
    groep = { bwb_id: bwbId, naam: bwbId, items: [], paden: new Map() };
    st.groepen.set(bwbId, groep);
  }
  if (regeling && groep.naam === bwbId) groep.naam = regeling;
  return groep;
}

function voegBronToe(st: Verzameling, b: Bron): void {
  // Een eigen document is nooit wettekst (ADR-019 D4): een eigen groep, onder alle andere.
  if (isDocumentBron(b)) return voegDocumentToe(st, b);
  // Een externe bron (ADR-013) staat in een eigen groep per brontype, onder de regelingen.
  if (b.brontype && b.brontype !== "wettekst") return voegExternToe(st, b, b.brontype);
  const vp = vindplaatsVan(b.bron_iri || b.uri) ?? vindplaatsVan(b.uri);
  const href = bronHref(b.jci || b.uri) ?? bronHref(b.uri);
  if (vp) return voegBepalingToe(st, b, vp, href);
  // Een plek in een bijlage wijst geen bronnode aan (`bronmodel.vindplaats`), maar heeft wél een plek in de regeling:
  // die staat leesbaar onder haar regeling, met de link naar de bron en zonder tab.
  const bijlage = bijlagePlek(b.jci || b.uri);
  if (bijlage) return voegBijlageToe(st, b, bijlage, href);
  if (eersteKeer(st, b.uri)) st.overig.push({ sleutel: b.uri, label: b.label || b.uri, soort: "", href });
}

function voegExternToe(st: Verzameling, b: Bron, brontype: string): void {
  if (!eersteKeer(st, b.uri)) return;
  let groep = st.extern.get(brontype);
  if (!groep) {
    groep = { bwb_id: `extern:${brontype}`, naam: BRONTYPE_NAAM[brontype] ?? brontype, items: [] };
    st.extern.set(brontype, groep);
  }
  groep.items.push({ sleutel: b.uri, label: b.label || b.uri, soort: brontype, href: bronLinkVan(b) });
}

function voegDocumentToe(st: Verzameling, b: Bron): void {
  const gevonden = documentPlek({ uri: b.uri, label: b.label, start: b.start, eind: b.eind });
  const plek = gevonden && b.kennisbank ? { ...gevonden, kennisbank: true } : gevonden;
  // Dezelfde pagina met een andere passage is een andere bron: elke passage opent op haar eigen markering.
  const sleutel = plek ? `${b.uri}#${plek.start ?? ""}-${plek.eind ?? ""}` : b.uri;
  if (!eersteKeer(st, sleutel)) return;
  (b.kennisbank ? st.kennisbank : st.documenten).push({ sleutel,
    label: plek ? plekLabel(plek) : b.label || (b.kennisbank ? "Stuk uit de kennisbank" : "Eigen document"), soort: "document",
    ...(plek ? { document: plek } : {}) });
}

function voegBijlageToe(st: Verzameling, b: Bron, bijlage: { bwb_id: string; label: string }, href: BronItem["href"]): void {
  const sleutel = b.jci || b.uri;
  if (!eersteKeer(st, sleutel)) return;
  const groep = regelingGroep(st, bijlage.bwb_id, b.regeling);
  groep.items.push({ sleutel, label: bijlage.label, soort: "bijlage", href });
  groep.paden.set(sleutel, [["bijlage", bijlage.label]]);
}

function voegBepalingToe(st: Verzameling, b: Bron, vp: NonNullable<ReturnType<typeof vindplaatsVan>>,
  href: BronItem["href"]): void {
  const groep = regelingGroep(st, vp.bwb_id, b.regeling);
  if (!eersteKeer(st, vp.bron_iri)) {
    // Dezelfde bepaling als IRI én als jci (een ouder bericht): de jci geeft de preciezere link.
    const item = groep.items.find((i) => i.sleutel === vp.bron_iri);
    if (item && b.jci && href) item.href = href;
    return;
  }
  if (vp.soort === "regeling") {
    groep.href ??= href;
    return;
  }
  // graph-qa geeft een structuurdeel zijn titel mee ("Hoofdstuk II – Invordering in eerste aanleg");
  // die wint van het kale vindplaatslabel, dat er het begin van is.
  const label = vp.label && b.label?.startsWith(`${vp.label} – `) ? b.label : vp.label || b.label || vp.bron_iri;
  groep.items.push({ sleutel: vp.bron_iri, label, soort: vp.soort, href });
  groep.paden.set(vp.bron_iri, vp.pad);
}

/** De regelingen met hun bepalingen in de volgorde van de wet, en daaronder de externe bronnen per brontype. */
function sluitAf(st: Verzameling): Bronnenlijst {
  const uit: BronGroep[] = [];
  for (const { paden, ...groep } of st.groepen.values()) {
    groep.items.sort((a, b) => vergelijkPad(paden.get(a.sleutel) ?? [], paden.get(b.sleutel) ?? []));
    uit.push(groep);
  }
  for (const b of BRONTYPE_VOLGORDE) if (st.extern.has(b)) uit.push(st.extern.get(b)!);
  for (const [b, groep] of st.extern) if (!BRONTYPE_VOLGORDE.includes(b)) uit.push(groep);
  if (st.kennisbank.length) uit.push({ bwb_id: KENNISBANK, naam: "Beleid en handleidingen", items: st.kennisbank });
  if (st.documenten.length) uit.push({ bwb_id: EIGEN_DOCUMENTEN, naam: "Eigen documenten", items: st.documenten });
  return { groepen: uit, overig: st.overig, aantal: st.gezien.size };
}

/** Hoeveel artikelen de graaf hoogstens tegelijk opent vanuit één antwoord. Meer wordt een
 *  kaart van eilandjes, en elk artikel is een eigen request. */
const MAX_SAMENHANG_DOELEN = 8;

/** Waar een doel vandaan komt, zodat de graaf eerlijk kan zeggen wat hij toont: het bericht wijst de
 *  bepaling zelf aan, of de tekst noemde niets te koppelen en het is de eerste bepaling uit de bronnen.
 *  `bronnen` is alles wat de tools teruggaven, niet waar het antwoord op rust. */
type DoelHerkomst = "vermelding" | "eerste_bron";
export type AntwoordDoel = NodeDoel & { herkomst: DoelHerkomst };

/** Waar `antwoordDoelen` uit leest: een antwoord (`ThreadItem`), een annotatie of een citatie-chip. */
export type AntwoordBron =
  | { type: "antwoord"; tekst: string; bronnen?: readonly Bron[]; antwoord?: Antwoord }
  | { type: "annotatie"; annotatie_doel?: NodeDoel }
  | { type: "citatie"; doel: NodeDoel };

function doelenVan(item: AntwoordBron): AntwoordDoel[] {
  if (item.type === "citatie") return [{ ...item.doel, herkomst: "vermelding" }];
  if (item.type === "annotatie") return item.annotatie_doel ? [{ ...item.annotatie_doel, herkomst: "vermelding" }] : [];
  // Een sjabloon draagt zijn doelen zelf (ADR-008): dan valt er niets uit de tekst te halen.
  if (item.antwoord) return item.antwoord.doelen.flatMap((v) => {
    const doel = bronDoel(v.iri);
    return doel ? [{ ...doel, label: v.label, ...(v.regeling ? { citeertitel: v.regeling } : {}), herkomst: "vermelding" as const }] : [];
  });
  const bronnen = item.bronnen ?? [];
  const gezien = new Map<string, AntwoordDoel>();
  for (const v of vindVermeldingen(item.tekst)) {
    const k = koppelVermelding(v, bronnen);
    if (!k?.doel.artikel || gezien.has(k.doel.bron_iri)) continue;
    const regeling = bronnen[k.index].regeling;
    gezien.set(k.doel.bron_iri, { ...k.doel, ...(regeling ? { citeertitel: regeling } : {}), herkomst: "vermelding" });
  }
  const genoemd = [...gezien.values()];
  if (genoemd.length) return genoemd.filter((d) => !genoemd.some((x) => x.bron_iri.startsWith(`${d.bron_iri}:`)));
  const eerste = bronnen.find((b) => bronDoel(b.bron_iri || b.uri)?.artikel);
  const doel = eerste && bronDoel(eerste.bron_iri || eerste.uri);
  return doel ? [{ ...doel, ...(eerste.regeling ? { citeertitel: eerste.regeling } : {}), herkomst: "eerste_bron" }] : [];
}

/** De doelen van de graaf bij een antwoord: per bepaling één doel, zo diep als het bericht aanwijst, in
 *  de volgorde van de tekst. Een ouder valt weg als een kind ook genoemd is (de keten toont hem toch).
 *  De tekst selecteert alleen uit de bronnen en voegt niets toe (`koppelVermelding`), dezelfde regel als
 *  de citatie-chips. Noemt de tekst niets te koppelen, dan de eerste bepaling uit de bronnen, met
 *  `herkomst: "eerste_bron"`. Een annotatie, een chip en een sjabloon dragen hun doel zelf.
 *
 *  Een overzichtsantwoord gaat hier niet langs. */
export function antwoordDoelen(item: AntwoordBron, max = MAX_SAMENHANG_DOELEN): { doelen: AntwoordDoel[]; totaal: number } {
  const alle = doelenVan(item);
  return { doelen: alle.slice(0, max), totaal: alle.length };
}


/** De kaarten onder een antwoord (ontdubbelen PR 2): per bepaling die het bericht aanwijst één kaart, en de doelen van de
 *  graaf van die kaarten (wat de tab Graaf als "Dit antwoord" toont). Eén regel voor elk soort antwoord:
 *  - een sjabloon draagt zijn bepalingen zelf (`bepalingenVan`); de doelen zijn die bepalingen, zo diep als ze zijn;
 *  - vrije tekst: de bepalingen die de tekst éénduidig noemt (`antwoordDoelen`, herkomst `vermelding`). Noemt de tekst er
 *    geen, dan is er geen kaart: de eerste bron is een gok, en die staat al in de bronnenlijst;
 *  - een overzicht heeft zijn eigen kaartje, en geen kaarten hier.
 *  De bronnenlijst eronder laat weg wat een kaart heeft (`zonderKaarten`). */
export function kaartenVan(item: { tekst: string; bronnen?: readonly Bron[]; antwoord?: Antwoord; overzicht?: unknown }):
  { bepalingen: AntwoordVindplaats[]; doelen: NodeDoel[] } {
  if (item.overzicht) return { bepalingen: [], doelen: [] };
  const genoemd = antwoordDoelen({ type: "antwoord", tekst: item.tekst, bronnen: item.bronnen, antwoord: item.antwoord }).doelen
    .filter((d) => d.herkomst === "vermelding");
  if (item.antwoord) {
    const bepalingen = bepalingenVan(item.antwoord);
    const doelen = genoemd.length ? genoemd
      : bepalingen.flatMap((v) => { const d = bronDoel(v.iri); return d ? [{ ...d, label: v.label }] : []; });
    return { bepalingen, doelen: doelen.map(zonderHerkomst) };
  }
  const bronnen = item.bronnen ?? [];
  const bepalingen = genoemd.map((d): AntwoordVindplaats => {
    const bron = bronnen.find((b) => vindplaatsVan(b.bron_iri || b.uri)?.bron_iri === d.bron_iri && b.jci);
    return { iri: d.bron_iri, label: d.label ?? "", jci: bron?.jci ?? "", regeling: d.citeertitel ?? "" };
  });
  return { bepalingen, doelen: genoemd.map(zonderHerkomst) };
}

function zonderHerkomst(d: NodeDoel & { herkomst?: string }): NodeDoel {
  const { herkomst: _h, ...rest } = d;
  void _h;
  return rest;
}

/** De bronnen zonder de bepalingen die al een kaart hebben: één ingang per bepaling. Regelingen, stukken uit een
 *  bronconnector en externe bronnen blijven. */
export function zonderKaarten(bronnen: readonly Bron[], kaarten: readonly AntwoordVindplaats[]): Bron[] {
  if (!kaarten.length) return [...bronnen];
  const weg = new Set(kaarten.map((k) => vindplaatsVan(k.iri)?.bron_iri ?? k.iri));
  return bronnen.filter((b) => {
    if (b.brontype && b.brontype !== "wettekst") return true;
    const vp = vindplaatsVan(b.bron_iri || b.uri) ?? vindplaatsVan(b.uri);
    return !vp || vp.soort === "regeling" || !weg.has(vp.bron_iri);
  });
}
