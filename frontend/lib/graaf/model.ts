/** Het graafmodel: één graphology-graaf uit wat de api levert, of dat nu de samenhang van één artikel
 *  is (`/samenhang`), de delen van een overzicht (`/samenhang/meer`) of de hele kennisgraaf (`/graaf`).
 *  Alle drie hebben dezelfde `Knoop`/`Relatie`-vorm (api/app/samenhang.py), dus er is één model.
 *
 *  Het model is pure data: geen posities, kleuren of zichtbaarheid. Posities komen uit de layout
 *  (`layout.ts`), het beeld uit de weergavestand (`weergave.ts`). Zo bouwt een wijziging in de
 *  annotaties het model opnieuw op zonder dat de kaart verschuift. */
import Graph from "graphology";
import { bepalingLabel, stapLabel } from "@/lib/bepalingLabel";
import { vindplaatsLabel, type SamenhangKnoop, type SamenhangRelatie } from "@/lib/samenhang";
import { opCodepunt } from "../rand";

export type { KnoopSoort, SamenhangKnoop } from "@/lib/samenhang";

/** Een knoop zoals het model hem draagt: de data van de api plus de naam waaronder hij in beeld komt. */
export interface KnoopData extends SamenhangKnoop {
  /** De volledige naam (inspector, zoeken, tooltip): "Artikel 9, lid 2", "Hoofdstuk II". */
  naam: string;
  /** Het label op de kaart: bij een lid binnen zijn artikel volstaat "Lid 2". */
  kort: string;
}
export interface RelatieData {
  soort: SamenhangRelatie["soort"];
  groep: SamenhangRelatie["groep"];
  anker_tekst: string;
  /** Alleen bij een `jas_relatie` (ADR-011): het type, de beoordeling en of een eindpunt veranderde. */
  type?: string;
  lifecycle?: string;
  veranderd?: boolean;
}
export type GraafModel = Graph<KnoopData, RelatieData>;

/** Wat de api levert, ongeacht het endpoint. */
export interface GraafBron {
  knopen: SamenhangKnoop[];
  relaties: SamenhangRelatie[];
}

/** Het antwoord van `GET /v1/annotatie/graaf` (api/app/graaf.py). */
export interface KennisgraafAntwoord extends GraafBron {
  schema_versie: 1;
  /** Hash van de regelingtoestanden: verandert alleen bij een herimport. (De layoutcache gebruikt
   *  een hash van de structuur zelf, `cache.ts:layoutSleutel`.) */
  versie: string;
  regelingen: { bwb_id: string; citeertitel: string; toestand: string }[];
}

/** Bron, soort en doel; bij een relatie tussen markeringen ook het type en de plek, want tussen dezelfde twee
 *  markeringen kunnen meer relaties liggen (en een operand op plek 1 en 2). */
const relatieSleutel = (r: Pick<SamenhangRelatie, "bron" | "soort" | "doel" | "type" | "volgorde">) =>
  r.soort === "jas_relatie" ? `${r.bron}|${r.soort}:${r.type ?? ""}:${r.volgorde ?? ""}|${r.doel}` : `${r.bron}|${r.soort}|${r.doel}`;

const KORT_MAX = 27;
const inkorten = (tekst: string) => (tekst.length > KORT_MAX ? tekst.slice(0, KORT_MAX - 2) + "…" : tekst);

/** Naam en kaartlabel. De api geeft een deel al met zijn nummer ("Hoofdstuk II") en een regeling met
 *  haar citeertitel. Een lid of onderdeel zegt los niets ("Lid 2", "Onderdeel d."): de naam is dan de
 *  vindplaats uit de boom ("Artikel 9.2, onderdeel d"), en bij een oudere import het artikel erbij. Het
 *  kaartlabel binnen het eigen artikel blijft kort. */
function namen(k: SamenhangKnoop): Pick<KnoopData, "naam" | "kort"> {
  let uit = bekendeNamen.get(k);
  if (!uit) bekendeNamen.set(k, (uit = berekenNamen(k)));
  return uit;
}

/** De namen per knoopobject. De wettekst van de hele kennisgraaf blijft per versie liggen (`data.ts`), dus na een
 *  annotatiewijziging of bij opnieuw openen zijn het dezelfde tienduizenden objecten; hun namen afleiden uit de IRI was
 *  de helft van `bouwModel`. Een WeakMap: wat niet meer geladen is, gaat vanzelf weg. Een knoop wordt nooit gewijzigd
 *  (het model kopieert hem), dus de naam blijft gelden. */
const bekendeNamen = new WeakMap<SamenhangKnoop, Pick<KnoopData, "naam" | "kort">>();

function berekenNamen(k: SamenhangKnoop): Pick<KnoopData, "naam" | "kort"> {
  const isLid = k.soort === "lid" && k.lid && k.artikel;
  const binnen = (k.soort === "lid" || k.soort === "onderdeel") && !k.rand;
  const vindplaats = k.soort === "lid" || k.soort === "onderdeel" ? k.vindplaats : "";
  // Het label via `bepalingLabel`: een kaal "Onderdeel –" wordt "Artikel 25.3a.1, 1e streepje", binnen het artikel "1e streepje".
  const naam = vindplaats || (isLid ? vindplaatsLabel([["artikel", k.artikel], ["lid", k.lid]]) : bepalingLabel(k.id, k.label) || k.label);
  const kort = binnen ? (isLid ? stapLabel(k.id, vindplaatsLabel([["lid", k.lid]])) : stapLabel(k.id, k.label) || k.label) : naam;
  return { naam, kort: inkorten(kort) };
}

/** Bouwt één model uit een of meer antwoorden. Een knoop die in het ene antwoord rand is (een
 *  bepaling buiten wat dat antwoord laadde) en in het andere niet, is geen rand: het geladen antwoord
 *  wint. Relaties ontdubbeld op bron, soort en doel; een relatie naar een knoop die er niet is, valt
 *  weg. Volgorde-onafhankelijk in de uitkomst: knopen en relaties staan gesorteerd, zodat dezelfde
 *  bronnen in een andere volgorde hetzelfde model geven (en dus dezelfde layout). */
export function bouwModel(bronnen: readonly GraafBron[]): GraafModel {
  const knopen = new Map<string, SamenhangKnoop>();
  const relaties = new Map<string, SamenhangRelatie>();
  for (const bron of bronnen) {
    for (const k of bron.knopen) {
      const oud = knopen.get(k.id);
      knopen.set(k.id, !oud ? k : oud.rand && !k.rand ? k : { ...oud, rand: oud.rand && k.rand });
    }
    for (const r of bron.relaties) relaties.set(relatieSleutel(r), r);
  }
  const g: GraafModel = new Graph({ type: "directed", multi: true, allowSelfLoops: true });
  for (const id of [...knopen.keys()].sort(opCodepunt)) {
    const k = knopen.get(id)!;
    g.addNode(id, { ...k, ...namen(k) });
  }
  for (const sleutel of [...relaties.keys()].sort(opCodepunt)) {
    const r = relaties.get(sleutel)!;
    if (!g.hasNode(r.bron) || !g.hasNode(r.doel)) continue;
    g.addDirectedEdgeWithKey(sleutel, r.bron, r.doel, {
      soort: r.soort, groep: r.groep, anker_tekst: r.anker_tekst ?? "",
      ...(r.soort === "jas_relatie" ? { type: r.type ?? "", lifecycle: r.lifecycle ?? "", veranderd: !!r.veranderd } : {}),
    });
  }
  return g;
}

/** Voegt `waarde` toe aan de lijst onder `sleutel`, zonder de lijst te kopiëren: in de hete paden
 *  (layout, labelkeuze per beeld, relaties van een klasse met honderden markeringen) werd
 *  `[...oud, x]` kwadratisch. */
export function voegToe<K, V>(map: Map<K, V[]>, sleutel: K, waarde: V): void {
  const lijst = map.get(sleutel);
  if (lijst) lijst.push(waarde);
  else map.set(sleutel, [waarde]);
}

/** Een bronknoop (wettekst: regeling, deel, artikel, lid, onderdeel, extern) en geen annotatie, begrip of
 *  impliciete partij. */
export const isBron = (k: Pick<SamenhangKnoop, "soort">) =>
  k.soort !== "markering" && k.soort !== "klasse" && k.soort !== "begrip" && k.soort !== "impliciet";

/** De bronknoop die een markering markeert (`markeert`). */
export function ankerVan(g: GraafModel, markering: string): string | undefined {
  for (const e of g.outEdges(markering)) if (g.getEdgeAttribute(e, "soort") === "markeert") return g.target(e);
  return undefined;
}
