import { veiligDecoderen } from "./url";
import { aantal } from "./aantal";
import { nodeRequest, type NodeDoel } from "./annotatieNode";
import { zonderAchteraan } from "./rand";

/** Het antwoord van `GET /v1/annotatie/samenhang` (api/app/samenhang.py). */
export type KnoopSoort = "regeling" | "deel" | "artikel" | "lid" | "onderdeel" | "markering" | "klasse" | "extern"
  /** Een begrip van het werkgebied (fase F3): alleen op de tab Samenhang, uit `lib/begripGraaf.ts`. */
  | "begrip"
  /** Een partij die de tekst niet noemt (ADR-011): een rechtssubject van de jurist, geen markering. */
  | "impliciet";
type RelatieGroep = "structuur" | "verwijzingen" | "annotaties" | "begrippen" | "relaties";
export interface SamenhangKnoop {
  id: string; soort: KnoopSoort; label: string; tekst: string; klasse: string; lifecycle: string;
  element_id: string; bwb_id: string; artikel: string; lid: string; rand: boolean;
  /** De vindplaats uit de echte boom ("Artikel 9.2, onderdeel d"); leeg bij een oudere import. */
  vindplaats?: string;
  /** Alleen bij een markering (api ≥ PR 10; bij een oudere api ontbreken ze). */
  herkomst?: string; aandacht?: string; subtype?: string; beslist_door?: string; twijfel?: boolean;
  /** Alleen bij een begrip: concept, geaccordeerd of vervangen (de definitie staat in `tekst`). */
  status?: string;
  /** Alleen in de ketting: waar het begrip vandaan komt, en bij de wet zijn definities met hun bereik. */
  begrip_bron?: "" | "wet" | "werkgebied" | "generiek";
  werkgebied_id?: string;
  definities?: BegripDefinitie[];
  /** Alleen bij een impliciete partij: waaruit ze volgt, in de woorden van de jurist. */
  toelichting?: string;
}
/** Eén wettelijke definitie van een begrip, zoals de bron haar geeft. */
interface BegripDefinitie {
  bron_iri: string; vindplaats: string; aanhef: string; tekst: string;
  bereik: "regeling" | "artikel" | "artikel_n" | "lid" | "structuur"; formule: string;
}

/** Welke markeringen in beeld blijven. Een kijkfilter: hij verbergt markeringen (en klassen die
 *  dan niets meer markeren), nooit bronstructuur of verwijzingen. */
export type MarkeringFilter = "alle" | "te_beoordelen" | "aandacht" | "jurist" | "twijfel";
export const MARKERING_FILTERS: { waarde: MarkeringFilter; label: string }[] = [
  { waarde: "alle", label: "alle" },
  { waarde: "te_beoordelen", label: "nog te beoordelen" },
  { waarde: "aandacht", label: "keuze voor de jurist (geel)" },
  { waarde: "jurist", label: "door een jurist gemarkeerd" },
  { waarde: "twijfel", label: "met twijfel in het spoor" },
];
export function pastBijMarkeringFilter(k: Pick<SamenhangKnoop, "lifecycle" | "aandacht" | "herkomst" | "twijfel">, f: MarkeringFilter): boolean {
  switch (f) {
    case "te_beoordelen": return k.lifecycle === "voorgesteld";
    case "aandacht": return k.aandacht === "geel";
    case "jurist": return k.herkomst === "mens";
    case "twijfel": return !!k.twijfel;
    default: return true;
  }
}
export interface SamenhangRelatie {
  bron: string; doel: string;
  /** `duidt`: een begrip en een passage die het draagt; `begripsrelatie` en `begripsvoorstel`: een
   *  vastgelegde en een voorgestelde relatie tussen twee begrippen (fase F3), de zin in `anker_tekst`. */
  soort: "bevat" | "verwijst_naar" | "markeert" | "heeft_klasse" | "duidt" | "begripsrelatie" | "begripsvoorstel"
    /** Alleen in de ketting: een bepaling definieert een begrip; een begrip staat letterlijk in een tekst
     *  (het fragment in `anker_tekst`). Dat laatste zegt niets over de juridische relatie. */
    | "definieert" | "komt_voor_in"
    /** Een vastgelegde relatie tussen markeringen (ADR-011), met de leesvorm in `anker_tekst`. */
    | "jas_relatie";
  groep: RelatieGroep; anker_tekst: string;
  /** Alleen bij een `jas_relatie`: het type uit de catalogus (`lib/jasRelaties.ts`), de leesvorm, de
   *  beoordeling, of een eindpunt sinds het vastleggen veranderde, en de plek bij invoer of operand. */
  type?: string; leesvorm?: string; lifecycle?: string; veranderd?: boolean; volgorde?: number | null;
}
export interface Samenhang {
  schema_versie: 1; doel: NodeDoel; snapshot_id: string; artikel_iri: string;
  knopen: SamenhangKnoop[]; relaties: SamenhangRelatie[]; verwijzingen_beschikbaar: boolean; afgekapt: boolean;
  /** Relaties tussen markeringen met een eindpunt buiten deze graaf (api ≥ ADR-011, stap 4B). */
  relaties_weggelaten?: number;
  /** Alleen de ketting bij een antwoord (`GET samenhang/antwoord`). */
  keten?: true; doelen?: string[]; begrippen_beschikbaar?: boolean; ingekort?: Ingekort;
  fouten?: { bron_iri: string; reden: string }[];
}
/** Wat de ketting niet toont, geteld: een willekeurig deel tonen is erger dan het zeggen. */
interface Ingekort {
  kinderen: Record<string, number>; markeringen: Record<string, number>; begrippen: number; onzekere_verwijzingen: number;
}

export async function haalSamenhang(doel: Pick<NodeDoel, "bron_iri">): Promise<Samenhang> {
  return nodeRequest(`samenhang?${new URLSearchParams({ bron_iri: doel.bron_iri })}`);
}

/** De ketting bij een antwoord: per doel de keten erboven, het doel, één niveau eronder, de markeringen,
 *  de begrippen die daar gelden en de uitgaande verwijzingen. Eén antwoord, ontdubbeld over de doelen. */
export async function haalKeten(doelen: Pick<NodeDoel, "bron_iri">[], werkgebiedId?: string): Promise<Samenhang> {
  const params = new URLSearchParams(uniekeDoelen(doelen).slice(0, MAX_SAMENHANG_MEER).map((d) => ["bron_iri", d.bron_iri]));
  if (werkgebiedId) params.set("werkgebied_id", werkgebiedId);
  return nodeRequest(`samenhang/antwoord?${params}`);
}

type SamenhangFout = { bron_iri: string; reden: string };

/** De samenhang van meerdere doelen – de delen van een overzicht, of de bronnen van een werkgebied. Per regeling
 *  één verzoek (`partijenPerRegeling`), tegelijk: de api haalt per verzoek per regeling één keer de bronboom op, en
 *  een regeling die niet op tijd komt, maakt alleen van haar eigen doelen een melding in `fouten` in plaats van het
 *  hele tabblad te laten falen. Alleen als geen enkel verzoek lukt, is het een fout. Resultaten in de volgorde van
 *  de doelen. */
export async function haalSamenhangen(doelen: Pick<NodeDoel, "bron_iri">[]): Promise<{
  resultaten: Samenhang[]; fouten: SamenhangFout[];
}> {
  const partijen = partijenPerRegeling(doelen, MAX_SAMENHANG_MEER);
  const uitkomsten = await Promise.allSettled(partijen.map((partij) => {
    const params = new URLSearchParams(partij.map((d) => ["bron_iri", d.bron_iri]));
    return nodeRequest<{ resultaten: Samenhang[]; fouten: SamenhangFout[] }>(`samenhang/meer?${params}`);
  }));
  const mislukt = uitkomsten.find((u): u is PromiseRejectedResult => u.status === "rejected");
  if (mislukt && uitkomsten.every((u) => u.status === "rejected")) throw mislukt.reason;
  const volgorde = new Map(uniekeDoelen(doelen).map((d, i) => [d.bron_iri, i]));
  const plek = (s: Samenhang) => volgorde.get(s.doel.bron_iri) ?? volgorde.size;
  return {
    resultaten: uitkomsten.flatMap((u) => (u.status === "fulfilled" ? u.value.resultaten : [])).sort((a, b) => plek(a) - plek(b)),
    fouten: uitkomsten.flatMap((u, i) => u.status === "fulfilled" ? u.value.fouten
      : partijen[i].map((d) => ({ bron_iri: d.bron_iri, reden: redenVan(u.reason) }))),
  };
}

function redenVan(fout: unknown): string {
  return (fout as Error)?.message || "De samenhang van deze regeling is niet geladen.";
}

/** De doelen per regeling (het BWB-id uit de bron-IRI), elke regeling in partijen van hoogstens `grootte` (de api
 *  weigert anders het geheel), in de volgorde waarin de regelingen voor het eerst voorkomen. */
export function partijenPerRegeling<T extends Pick<NodeDoel, "bron_iri">>(doelen: readonly T[], grootte: number): T[][] {
  const perRegeling = new Map<string, T[]>();
  for (const doel of uniekeDoelen(doelen)) {
    const regeling = /^urn:bwb:(BWB[RV]\d+)/.exec(doel.bron_iri)?.[1] ?? "";
    perRegeling.set(regeling, [...(perRegeling.get(regeling) ?? []), doel]);
  }
  return [...perRegeling.values()].flatMap((reeks) => inPartijen(reeks, grootte));
}

/** Hoeveel doelen `/samenhang/meer` per verzoek aanneemt (`MAX_SAMENHANG_MEER` in
 *  api/app/annotatie_v2.py). */
export const MAX_SAMENHANG_MEER = 30;

/** Een reeks in opeenvolgende partijen van hoogstens `grootte`. */
export function inPartijen<T>(reeks: readonly T[], grootte: number): T[][] {
  const uit: T[][] = [];
  for (let i = 0; i < reeks.length; i += grootte) uit.push(reeks.slice(i, i + grootte));
  return uit;
}

/** Elk doel één keer, in de volgorde van eerste voorkomen (de api ontdubbelt ook, maar per partij). */
function uniekeDoelen<T extends Pick<NodeDoel, "bron_iri">>(doelen: readonly T[]): T[] {
  return doelen.filter((d, i) => doelen.findIndex((x) => x.bron_iri === d.bron_iri) === i);
}

let capabilities: Promise<boolean> | undefined;
/** Heeft de API het samenhang-endpoint? Eén keer per pagina gevraagd.
 *
 *  Alleen een ántwoord wordt onthouden. Een fout (een koude start, een deploy) betekent "nu even
 *  niet" – bleef die hangen, dan was de graaf de rest van de sessie weg tot een volledige
 *  herlaadbeurt. Bij een fout vraagt de volgende aanroep het dus opnieuw. */
export function samenhangBeschikbaar(): Promise<boolean> {
  capabilities ??= nodeRequest<{ samenhang?: boolean }>("capabilities")
    .then((c) => Boolean(c.samenhang))
    .catch(() => {
      capabilities = undefined;
      return false;
    });
  return capabilities;
}

const BWB = /^BWB[RV]\d+$/;
const PADSLEUTELS = new Set(["hoofdstuk", "titeldeel", "afdeling", "paragraaf", "artikel", "lid", "o"]);

/** De bronnode van een verwijzing (graaf-IRI, jci of kaal BWB-id): de spiegel van
 *  `bronmodel.vindplaats` (packages/bronmodel). `soort` is `regeling`, een structuursoort, `artikel`,
 *  `lid`, `onderdeel` of `node` (een wet-lokale `id:`-IRI, zonder label). De vectoren in
 *  `jci-vectoren.json` toetsen beide kanten. */
export interface Vindplaats { bron_iri: string; bwb_id: string; pad: [string, string][]; soort: string; label: string }

export function vindplaatsVan(uri: string): Vindplaats | undefined {
  const ref = zonderAchteraan(uri.trim(), ".,;\\");
  let bwb = "", paren: [string, string][] = [];
  if (BWB.test(ref)) return { bron_iri: `urn:bwb:${ref}`, bwb_id: ref, pad: [], soort: "regeling", label: "" };
  if (ref.startsWith("urn:bwb:")) {
    // Veilig decoderen: dit draait tijdens het renderen van een antwoord, en één kapotte IRI uit de
    // tool-trace mag de werkplek niet onderuit halen.
    const delen = ref.slice("urn:bwb:".length).split(":").map(veiligDecoderen);
    if (delen.some((d) => d === undefined)) return undefined;
    const [id, ...rest] = delen as string[];
    if (!BWB.test(id) || rest.length % 2 || rest.some((d) => !d)) return undefined;
    bwb = id;
    for (let i = 0; i < rest.length; i += 2) paren.push([rest[i], rest[i + 1]]);
    if (paren.some(([k]) => k === "id")) return { bron_iri: ref, bwb_id: bwb, pad: paren, soort: "node", label: "" };
    if (paren.some(([k]) => !PADSLEUTELS.has(k))) return undefined;
  } else if (/^jci/i.test(ref)) {
    const m = ref.match(/^jci[\d.]+:c:(BWB[RV]\d+)(\D.*|)$/i);
    if (!m) return undefined;
    bwb = m[1].toUpperCase();
    const ruw = [...new URLSearchParams(m[2].replace(/^&?/, ""))]
      .map(([k, v]) => [k.toLowerCase(), v] as [string, string]).filter(([k]) => k !== "z" && k !== "g");
    if (ruw.some(([, v]) => !v)) return undefined;
    paren = jciPad(ruw);
    // Een jci met `&bijlage=` wijst geen node aan die hieruit valt af te leiden: die heeft een `id:`-IRI.
    if (ruw.length && !paren.length) return undefined;
  } else return undefined;
  const soort = paren.length ? (paren.at(-1)![0] === "o" ? "onderdeel" : paren.at(-1)![0]) : "regeling";
  return {
    bron_iri: `urn:bwb:${bwb}` + paren.map(([k, v]) => `:${k}:${iriSegment(v)}`).join(""),
    bwb_id: bwb, pad: paren, soort, label: vindplaatsLabel(paren),
  };
}

/** Een bron onder een antwoord (graaf-IRI of jci) als bronnode; de spiegel van `uitGraafIri` in
 *  `lib/url.ts`. Alleen een bepaling ónder een regeling telt: bij een hele wet is er geen artikel. */
export function bronDoel(uri: string): NodeDoel | undefined {
  const vp = vindplaatsVan(uri);
  if (!vp || vp.soort === "regeling" || vp.soort === "node") return undefined;
  const waarde = Object.fromEntries(vp.pad);
  return { bron_iri: vp.bron_iri, bwb_id: vp.bwb_id, artikel: waarde.artikel, lid: waarde.lid, label: vp.label || undefined };
}

/** Het leesbare label van een bronpad: "Artikel 2, lid 1, onderdeel aa, 1", "Hoofdstuk VI, afdeling 1".
 *  Zelfde vorm als `vindplaats` in packages/bronmodel; de vectoren in `jci-vectoren.json` toetsen beide. */
export function vindplaatsLabel(paren: [string, string][]): string {
  const onderdelen = paren.filter(([k]) => k === "o").map(([, v]) => v);
  const delen = paren.filter(([k]) => k !== "o").map(([k, v]) => `${k} ${v}`);
  if (onderdelen.length) delen.push(`onderdeel ${onderdelen.join(", ")}`);
  const tekst = delen.join(", ");
  return tekst.charAt(0).toUpperCase() + tekst.slice(1);
}

const STRUCTUUR = new Set(["hoofdstuk", "titeldeel", "afdeling", "paragraaf"]);

/** Het pad van een jci zoals de importer het als node-identiteit gebruikt
 *  (`jci_node_ref_key` in packages/bronmodel/bronmodel/bwb/references.py):
 *
 *  - met een artikel: `artikel` (het laatste), `lid` (het laatste) en elke `o` – het structuurpad
 *    ernaartoe hoort er níét in, want een artikel is binnen de regeling al uniek;
 *  - zonder artikel: het volledige structuurpad (hoofdstuk, titeldeel, afdeling, paragraaf),
 *    want "afdeling 1" komt in elk hoofdstuk terug.
 *
 *  De vectoren in `lib/jci-vectoren.json` toetsen beide kanten; wijkt dit af van de importer, dan
 *  opent "Bekijk in de graaf" een bronnode die niet bestaat. */
function jciPad(ruw: [string, string][]): [string, string][] {
  if (ruw.some(([n]) => n === "bijlage")) return [];
  // Een sub-paragraaf is een geneste paragraaf, zoals de importer haar schrijft (`_SEGMENTNAAM` in references.py).
  const paren = ruw.map(([n, v]) => [n === "sub-paragraaf" ? "paragraaf" : n, v] as [string, string]);
  const laatste = (k: string) => paren.filter(([n]) => n === k).at(-1)?.[1];
  const artikel = laatste("artikel");
  if (artikel) {
    const lid = laatste("lid");
    return [["artikel", artikel], ...(lid ? [["lid", lid] as [string, string]] : []),
      ...paren.filter(([n]) => n === "o")];
  }
  return paren.filter(([n]) => STRUCTUUR.has(n));
}

/** Een waarde als IRI-segment, zoals de importer hem schrijft (`quote(s, safe="")`): een `:` in
 *  een Awb-artikelnummer ("3:40") wordt `%3A`, anders leest hij als een extra segment. */
export function iriSegment(waarde: string): string {
  return encodeURIComponent(waarde).replace(/[!'()*]/g, (c) => `%${c.charCodeAt(0).toString(16).toUpperCase()}`);
}

/** Is dit cluster een structuurdeel (hoofdstuk, afdeling …) in plaats van een artikel? */
export function isDeelCluster(d: Samenhang): boolean {
  return d.knopen.find((k) => k.id === d.artikel_iri)?.soort === "deel";
}

/** Wat de clusters zijn, voor de kop van de graaf: "8 artikelen", of bij een overzichtsantwoord
 *  "7 delen en 1 artikel" (een deel – hoofdstuk, afdeling – toont de api met zijn artikelen). */
export function clusterOmschrijving(delen: readonly Samenhang[]): string {
  const n = delen.filter(isDeelCluster).length, m = delen.length - n;
  if (!n) return aantal(m, "artikel", "artikelen");
  return aantal(n, "deel", "delen") + (m ? ` en ${aantal(m, "artikel", "artikelen")}` : "");
}
