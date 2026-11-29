/** De bediening van de graaf: zoeken, de relaties van een knoop, de ene hoofdactie en het doel waarop
 *  het paneel opent. Pure functies over het model, getest zonder DOM. */
import type { NodeDoel, NodeWeergave } from "@/lib/annotatieNode";
import { iriSegment, vindplaatsLabel } from "@/lib/samenhang";
import { voegToe, type GraafModel, type KnoopData, type KnoopSoort, type RelatieData } from "./model";

export const SOORT_LABEL: Record<KnoopSoort, string> = {
  regeling: "Regeling", deel: "Structuur", artikel: "Artikel", lid: "Lid", onderdeel: "Onderdeel",
  markering: "Markering", klasse: "JAS-klasse", extern: "Niet-geïmporteerde bepaling", begrip: "Begrip",
  impliciet: "Impliciete partij",
};

const normaal = (s: string) => s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLocaleLowerCase("nl");
const RANG: Record<KnoopSoort, number> = { artikel: 0, lid: 1, onderdeel: 2, regeling: 3, deel: 3, begrip: 4, markering: 4, impliciet: 4, klasse: 5, extern: 6 };
const VOLG = new Intl.Collator("nl", { numeric: true });

/** De zoekindex van een model: per knoop zijn naam, klasse en regeling, één keer genormaliseerd. De hele
 *  kennisgraaf heeft ~50.000 knopen; normaliseren bij elke toetsaanslag kostte seconden. Het model groeit alleen (een laag,
 *  een markering erbij), dus de index is opnieuw nodig als het aantal knopen verandert. */
interface Zoekregel { id: string; a: KnoopData; naam: string; klasse: string; regeling: string }
const INDEX = new WeakMap<GraafModel, { order: number; regels: Zoekregel[] }>();

function zoekindex(g: GraafModel): Zoekregel[] {
  const bewaard = INDEX.get(g);
  if (bewaard && bewaard.order === g.order) return bewaard.regels;
  const regelingen = new Map<string, string>();
  g.forEachNode((_, a) => { if (a.soort === "regeling" && a.bwb_id) regelingen.set(a.bwb_id, normaal(a.naam)); });
  const regels: Zoekregel[] = [];
  g.forEachNode((id, a) => {
    const regeling = a.soort !== "regeling" && a.bwb_id ? regelingen.get(a.bwb_id) ?? "" : "";
    regels.push({ id, a, naam: normaal(a.naam), klasse: normaal(a.klasse ?? ""), regeling });
  });
  INDEX.set(g, { order: g.order, regels });
  return regels;
}

const CIJFERS = /^\d/;

/** Of een woord past. Een woord dat met een cijfer begint, past alleen in de naam: anders vond "artikel 9 invorderingswet"
 *  elk artikel van de Invorderingswet 1990, want de "9" staat in "1990". Andere woorden mogen ook in de klasse of de
 *  regeling staan, zodat "artikel 9 invorderingswet" verfijnt op de wet. */
function past(r: Zoekregel, w: string): boolean {
  return r.naam.includes(w) || (!CIJFERS.test(w) && (r.klasse.includes(w) || r.regeling.includes(w)));
}

interface Treffer { id: string; a: KnoopData; naam: string; soort: number; inNaam: number; regelingBegint: boolean }

/** Hoe goed de naam past, laagste eerst: precies de woorden die erin staan (0), begint ermee (1), bevat ze als één reeks
 *  (2), bevat ze los (3), of geen enkel woord staat in de naam (4). Woorden die alleen in de regeling of klasse staan,
 *  verfijnen maar tellen hier niet. */
function soortTreffer(naam: string, inNaam: string[]): number {
  if (!inNaam.length) return 4;
  const reeks = inNaam.join(" ");
  if (naam === reeks) return 0;
  if (naam.startsWith(reeks)) return 1;
  return naam.includes(reeks) ? 2 : 3;
}

function eerder(x: Treffer, y: Treffer): number {
  return x.soort - y.soort || y.inNaam - x.inNaam || Number(x.a.rand) - Number(y.a.rand) || RANG[x.a.soort] - RANG[y.a.soort]
    || Number(y.regelingBegint) - Number(x.regelingBegint) || x.naam.length - y.naam.length || VOLG.compare(x.a.naam, y.a.naam);
}

/** Knopen die bij de zoekvraag passen, over het hele model (ook wat een laag verbergt). Elk woord van de vraag moet passen
 *  (`past`), dus "artikel 9 invorderingswet" vindt artikel 9 van die wet. Eerst hoe goed de naam past (`soortTreffer`), dan
 *  hoeveel woorden in de naam staan; daarbinnen geladen vóór rand, bronnen vóór markeringen en klassen, de regeling
 *  waarvan de naam met een zoekwoord begint (de Invorderingswet 1990 vóór de Uitvoeringsregeling Invorderingswet 1990),
 *  korte namen vóór lange en op naam in natuurlijke volgorde (artikel 9 vóór artikel 10). Alleen de beste `max` worden
 *  gesorteerd: "a" past op tienduizenden knopen. */
export function zoekKnopen(g: GraafModel, vraag: string, max = 12): string[] {
  const v = normaal(vraag.trim());
  if (!v) return [];
  const woorden = v.split(/\s+/);
  const beste: Treffer[] = [];
  for (const r of zoekindex(g)) {
    if (!woorden.every((w) => past(r, w))) continue;
    const inNaam = woorden.filter((w) => r.naam.includes(w));
    const t: Treffer = { id: r.id, a: r.a, naam: r.naam, soort: soortTreffer(r.naam, inNaam), inNaam: inNaam.length,
      regelingBegint: woorden.some((w) => !r.naam.includes(w) && r.regeling.startsWith(w)) };
    if (beste.length === max && eerder(t, beste[max - 1]) >= 0) continue;
    let i = beste.length;
    while (i > 0 && eerder(t, beste[i - 1]) < 0) i--;
    beste.splice(i, 0, t);
    if (beste.length > max) beste.pop();
  }
  return beste.map((t) => t.id);
}

export type RelatieGroepNaam = "Onderdeel van" | "Bevat" | "Markeringen" | "Markeert" | "Klasse" | "Verwijst naar" | "Wordt verwezen door"
  | "Begrippen" | "Dragende passages" | "Relaties met begrippen" | "Voorgestelde relaties" | "Definieert" | "Wettelijke definitie" | "Komt voor in"
  | "Relaties" | "Relaties hierheen";
export interface RelatieRegel { id: string; anker_tekst: string }

const UIT: Record<RelatieData["soort"], RelatieGroepNaam> = {
  bevat: "Bevat", verwijst_naar: "Verwijst naar", markeert: "Markeert", heeft_klasse: "Klasse",
  duidt: "Dragende passages", begripsrelatie: "Relaties met begrippen", begripsvoorstel: "Voorgestelde relaties",
  definieert: "Definieert", komt_voor_in: "Komt voor in", jas_relatie: "Relaties",
};
const IN: Record<RelatieData["soort"], RelatieGroepNaam> = {
  bevat: "Onderdeel van", verwijst_naar: "Wordt verwezen door", markeert: "Markeringen", heeft_klasse: "Markeringen",
  duidt: "Begrippen", begripsrelatie: "Relaties met begrippen", begripsvoorstel: "Voorgestelde relaties",
  definieert: "Wettelijke definitie", komt_voor_in: "Begrippen", jas_relatie: "Relaties hierheen",
};
const VOLGORDE: RelatieGroepNaam[] = ["Onderdeel van", "Bevat", "Begrippen", "Wettelijke definitie", "Definieert", "Komt voor in", "Markeringen", "Markeert", "Klasse",
  "Relaties", "Relaties hierheen", "Dragende passages", "Relaties met begrippen", "Voorgestelde relaties", "Verwijst naar", "Wordt verwezen door"];

/** De tekst bij een lijn in de inspector: het anker, en bij een relatie tussen markeringen de leesvorm met haar
 *  stand ("is plichthebbende van · voorstel van Lex"). Een relatie leest van bron naar doel. */
export function relatieTekst(a: Pick<RelatieData, "soort" | "anker_tekst" | "lifecycle" | "veranderd">): string {
  if (a.soort !== "jas_relatie") return a.anker_tekst;
  return [a.anker_tekst, a.lifecycle === "voorgesteld" ? "voorstel van Lex" : "", a.veranderd ? "veranderd, vraagt een oordeel" : ""]
    .filter(Boolean).join(" · ");
}

/** De relaties van een knoop, per soort en richting, in vaste volgorde. Over het hele model: een buur
 *  die een laag verbergt staat er ook in, zodat je hem vanuit de inspector kunt kiezen. */
export function relatieGroepen(g: GraafModel, id: string): { naam: RelatieGroepNaam; regels: RelatieRegel[] }[] {
  if (!g.hasNode(id)) return [];
  const groepen = new Map<RelatieGroepNaam, RelatieRegel[]>();
  const voeg = (naam: RelatieGroepNaam, ander: string, anker_tekst: string) => voegToe(groepen, naam, { id: ander, anker_tekst });
  g.forEachOutEdge(id, (_, a, __, doel) => voeg(UIT[a.soort], doel, relatieTekst(a)));
  g.forEachInEdge(id, (_, a, bron) => voeg(IN[a.soort], bron, relatieTekst(a)));
  const opNaam = (x: RelatieRegel, y: RelatieRegel) =>
    g.getNodeAttribute(x.id, "naam").localeCompare(g.getNodeAttribute(y.id, "naam"), "nl", { numeric: true });
  return VOLGORDE.filter((n) => groepen.has(n)).map((naam) => ({ naam, regels: groepen.get(naam)!.sort(opNaam) }));
}

/** De ene handeling die bij een knoop het meest voor de hand ligt.
 *
 *  - `tekst` – een bron of markering in de bepaling die het paneel toont: *Toon in tekst*;
 *  - `wissel` – een bron uit een ánder geladen artikel: het paneel opent op dat artikel;
 *  - `laden` – een bepaling buiten wat geladen is (rand), die in de kennisgraaf staat: erbij laden;
 *  - `null` – een klasse (staat al met haar markeringen in beeld), een niet-geïmporteerde bepaling of
 *    een regeling buiten het paneel. */
export type Hoofdactie = "tekst" | "wissel" | "laden" | null;

export function hoofdactie(a: Pick<KnoopData, "soort" | "rand" | "bwb_id">, id: string, inPaneel?: ReadonlySet<string>): Hoofdactie {
  if (a.soort === "klasse" || a.soort === "extern" || a.soort === "begrip" || a.soort === "impliciet") return null;
  if (a.rand) return a.bwb_id ? "laden" : null;
  if (inPaneel && !inPaneel.has(id)) return a.soort === "regeling" ? null : "wissel";
  return "tekst";
}

/** Hoort deze knoop bij de weergave die het paneel toont? Het paneel toont zijn doel (vaak één lid),
 *  niet het hele artikel dat de graaf laadt: een bron hoort erbij als hij het doel is, er een segment
 *  van is of een IRI eronder heeft (leden en onderdelen onder hun artikel); een markering als zij in
 *  de elementen van de weergave staat. Zonder model: een artikel hangt in de IRI niet onder zijn
 *  hoofdstuk – daarvoor is `knopenInWeergave`. */
export function hoortBijWeergave(id: string, w: Pick<NodeWeergave, "doel" | "segmenten" | "elementen">): boolean {
  if (id.startsWith("element:")) return w.elementen.some((e) => `element:${e.id}` === id);
  const doel = w.doel.bron_iri;
  return id === doel || id.startsWith(`${doel}:`) || w.segmenten.some((s) => s.bron_iri === id);
}

/** De knopen van het model die het paneel als tekst kan tonen: `hoortBijWeergave`, plus alles wat het
 *  doel in de opbouw bevat (`bevat`) – bij een hoofdstuk zijn artikelen. */
export function knopenInWeergave(g: GraafModel, w: Pick<NodeWeergave, "doel" | "segmenten" | "elementen">): Set<string> {
  const uit = new Set(g.filterNodes((id) => hoortBijWeergave(id, w)));
  const stapel = g.hasNode(w.doel.bron_iri) ? [w.doel.bron_iri] : [];
  while (stapel.length) {
    const id = stapel.pop()!;
    uit.add(id);
    g.forEachOutEdge(id, (_, a, __, doel) => { if (a.soort === "bevat" && !uit.has(doel)) stapel.push(doel); });
  }
  return uit;
}

/** Het doel waarop het paneel opent voor een knoop: de bronnode zelf, of voor een markering het
 *  artikel waarin ze staat. */
export function paneelDoel(id: string, a: Pick<KnoopData, "bwb_id" | "artikel" | "naam">): NodeDoel | undefined {
  if (id.startsWith("urn:bwb:")) return { bron_iri: id, bwb_id: a.bwb_id, label: a.naam };
  if (a.bwb_id && a.artikel) {
    return { bron_iri: `urn:bwb:${a.bwb_id}:artikel:${iriSegment(a.artikel)}`, bwb_id: a.bwb_id, artikel: a.artikel, label: vindplaatsLabel([["artikel", a.artikel]]) };
  }
  return undefined;
}

export interface Telling { regelingen: number; bepalingen: number; markeringen: number; verwijzingen: number; begrippen?: number }

/** Wat er geladen is, voor de kop en de inspector zonder keuze. Randbepalingen tellen niet mee. */
export function telling(g: GraafModel): Telling {
  const t: Telling = { regelingen: 0, bepalingen: 0, markeringen: 0, verwijzingen: 0, begrippen: 0 };
  g.forEachNode((_, a) => {
    if (a.rand) return;
    if (a.soort === "regeling") t.regelingen++;
    else if (a.soort === "markering") t.markeringen++;
    else if (a.soort === "begrip") t.begrippen!++;
    else if (a.soort === "artikel" || a.soort === "lid" || a.soort === "onderdeel") t.bepalingen++;
  });
  g.forEachEdge((_, a) => { if (a.soort === "verwijst_naar") t.verwijzingen++; });
  return t;
}

const getal = new Intl.NumberFormat("nl-NL");
/** "2 regelingen · 1.240 bepalingen · 85 markeringen · 3.488 verwijzingen", zonder de nullen. */
export function tellingTekst(t: Telling): string {
  const deel = (n: number, een: string, meer: string) => (n ? `${getal.format(n)} ${n === 1 ? een : meer}` : "");
  return [deel(t.regelingen, "regeling", "regelingen"), deel(t.bepalingen, "bepaling", "bepalingen"),
    deel(t.markeringen, "markering", "markeringen"), deel(t.begrippen ?? 0, "begrip", "begrippen"),
    deel(t.verwijzingen, "verwijzing", "verwijzingen")].filter(Boolean).join(" · ");
}
