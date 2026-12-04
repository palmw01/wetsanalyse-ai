/** De weergavestand: de énige plek waar staat wat er in beeld is en wat nadruk krijgt. De tekenaar
 *  vraagt per knoop en per lijn het beeld op (`knoopBeeld`, `lijnBeeld`) en houdt zelf geen stand bij.
 *
 *  Twee begrippen, strikt gescheiden:
 *
 *  - **Zichtbaar** = wat geladen is, binnen de lagen (*Leden en onderdelen*, *Verwijzingen*,
 *    *Annotaties*) en het markeringsfilter. Alleen de lagen en het filter veranderen dat; **een klik
 *    nooit**.
 *  - **Nadruk**, in deze volgorde: (1) de gekozen knoop met zijn directe buren; anders (2) de focus,
 *    de delen en bepalingen die het antwoord noemt; anders (3) alles. Wat geen nadruk heeft, is
 *    gedimd: het blijft als kaart staan, zonder eigen label (`label: null`); de tekenaar geeft het
 *    hooguit een grijs oriëntatielabel als er ruimte over is. Op de achtergrond klikken heft de keuze
 *    op en brengt de focus terug.
 *
 *  **Relaties tussen markeringen** (ADR-011, `jas_relatie`) zijn de ene uitzondering: met de laag *Relaties* uit
 *  (de standaard) staan ze alleen binnen de nadruk in beeld – rond de keuze of in de focus –, met de impliciete
 *  partijen rond de keuze. Anders worden ze op de hele kaart een tweede kluwen. Is de keuze een markering van een
 *  centrale klasse (`CENTRALE_KLASSEN`), dan is de nadruk het **diagram** (deelactiviteit 2c): de buurt over
 *  relaties tot diepte twee (`diagramBuurt`). */
import { CENTRALE_KLASSEN } from "@/lib/jasRelaties";
import { pastBijMarkeringFilter, type MarkeringFilter } from "@/lib/samenhang";
import { ankerVan, type GraafModel, type KnoopData, type RelatieData } from "./model";
import {
  DEKKINGSKLEUR, eigenKleur, GEDIMD, PAD_FACTOR, PADKLEUR, GEDIMDE_LIJN, GEKOZEN_FACTOR, GROOTTE, IMPLICIET_VULLING, LIJNDIKTE, LIJNKLEUR, NADRUK_LIJN,
  RANDKLEUR, relatieStijl,
} from "./stijl";

export interface Lagen {
  /** Leden en onderdelen; uit = de kaart tot op artikelniveau. */
  leden: boolean;
  /** Verwijzingen en de bepalingen buiten wat geladen is. */
  verwijzingen: boolean;
  /** Markeringen met hun JAS-klasse. */
  annotaties: boolean;
  /** Een okeromtrek om leden en onderdelen met zinsdelen zonder detectortreffer. */
  dekking: boolean;
  /** De begrippen van een werkgebied met hun passages en relaties (alleen op de tab Samenhang). */
  begrippen: boolean;
  /** Relaties tussen markeringen en impliciete partijen (ADR-011) op de hele kaart. Uit = alleen binnen de
   *  nadruk (de keuze, het diagram, de focus). */
  relaties: boolean;
}
export const STANDAARD_LAGEN: Lagen = { leden: true, verwijzingen: true, annotaties: true, dekking: true, begrippen: true, relaties: false };

/** Hoe ver het diagram rond een centrale markering reikt, in relaties. Twee stappen: de rechtsbetrekking met
 *  haar partijen en voorwerp, en wat daar weer aan hangt (de voorwaarde van een rechtsfeit, de invoer van de
 *  afleidingsregel die het voorwerp oplevert). Verder wordt het diagram de hele laag. */
export const DIAGRAM_DIEPTE = 2;

const isRelatie = (a: RelatieData) => a.soort === "jas_relatie" && a.lifecycle !== "rejected";

/** Het diagram rond een markering van een centrale klasse (deelactiviteit 2c): de markering en wat er over
 *  relaties tussen markeringen bereikbaar is tot `diepte`, in beide richtingen. `null` als de knoop geen
 *  markering van een centrale klasse is. Alleen wat is vastgelegd; afgewezen relaties tellen niet. */
export function diagramBuurt(g: GraafModel, id: string, diepte = DIAGRAM_DIEPTE): Set<string> | null {
  if (!g.hasNode(id)) return null;
  const a = g.getNodeAttributes(id);
  if (a.soort !== "markering" || !CENTRALE_KLASSEN.includes(a.klasse)) return null;
  const buurt = new Set([id]);
  let rand = [id];
  for (let d = 0; d < diepte && rand.length; d++) {
    const volgende: string[] = [];
    for (const knoop of rand) {
      for (const e of g.edges(knoop)) {
        if (!isRelatie(g.getEdgeAttributes(e))) continue;
        const ander = g.opposite(knoop, e);
        if (buurt.has(ander)) continue;
        buurt.add(ander);
        volgende.push(ander);
      }
    }
    rand = volgende;
  }
  return buurt;
}

/** Wat het antwoord noemt: de `doelen` zelf (krijgen altijd een label) en hun `bereik` (de doelen met
 *  wat ze bevatten, plus de markeringen daarop). */
export interface Focus {
  doelen: ReadonlySet<string>;
  bereik: ReadonlySet<string>;
}

export interface WeergaveStand {
  lagen: Lagen;
  markering: MarkeringFilter;
  selectie: string | null;
  focus: Focus | null;
  /** Bron-IRI's met zinsdelen zonder detectortreffer (de laag Dekking). */
  ongedekt: ReadonlySet<string>;
  /** De knopen van het afgelegde pad (X3a): een eigen omtrek en altijd hun label, behalve gedimd. */
  pad?: ReadonlySet<string>;
}

/** Soorten waarvan de focus ook de verwijzingen meeneemt: een bepaling. Bij een regeling of een
 *  hoofdstuk zouden dat er honderden zijn, en dan is de nadruk geen nadruk meer. */
const BEPALING = new Set(["artikel", "lid", "onderdeel"]);

/** De focus voor een reeks doelen: de doelen, alles wat ze bevatten, de markeringen daarop met hun
 *  klasse, en – bij een bepaling – de bepalingen waarnaar ze verwijst of die naar haar verwijzen (één
 *  stap). Doelen die niet in het model staan, vallen weg. */
export function focusVan(g: GraafModel, doelen: Iterable<string>): Focus {
  const eigen = new Set([...doelen].filter((id) => g.hasNode(id)));
  // De wettekst onder de doelen; de bepalingen daarin onthouden we apart voor hun verwijzingen.
  const tekst = new Set<string>();
  const bepalingen = new Set<string>();
  for (const doel of eigen) {
    const metVerwijzingen = BEPALING.has(g.getNodeAttribute(doel, "soort"));
    const stapel = [doel];
    while (stapel.length) {
      const id = stapel.pop()!;
      if (tekst.has(id) && (!metVerwijzingen || bepalingen.has(id))) continue;
      tekst.add(id);
      if (metVerwijzingen) bepalingen.add(id);
      for (const e of g.outEdges(id)) if (g.getEdgeAttribute(e, "soort") === "bevat") stapel.push(g.target(e));
    }
  }
  const bereik = new Set(tekst);
  // Alleen de markeringen op de eigen wettekst – niet die op een bepaling waarnaar verwezen wordt.
  for (const e of g.edges()) {
    if (g.getEdgeAttribute(e, "soort") !== "markeert" || !tekst.has(g.target(e))) continue;
    const m = g.source(e);
    bereik.add(m);
    for (const k of g.outNeighbors(m)) if (g.getNodeAttribute(k, "soort") === "klasse") bereik.add(k);
  }
  for (const id of bepalingen) {
    for (const e of g.edges(id)) if (g.getEdgeAttribute(e, "soort") === "verwijst_naar") bereik.add(g.opposite(id, e));
  }
  return { doelen: eigen, bereik };
}

/** De focus in de ketting: de doelen, met als bereik wat de ketting toont. In *Dit antwoord* staat er niets
 *  anders op de kaart, dus er valt niets te dimmen; in de kennisgraaf licht de ketting op. */
export function ketenFocus(g: GraafModel, doelen: Iterable<string>, ketting: readonly { id: string }[]): Focus {
  return { doelen: new Set([...doelen].filter((id) => g.hasNode(id))), bereik: new Set(ketting.map((k) => k.id).filter((id) => g.hasNode(id))) };
}

/** De knopen die buiten de lagen of het markeringsfilter vallen. */
export function verborgenKnopen(g: GraafModel, lagen: Lagen, markering: MarkeringFilter): Set<string> {
  const weg = new Set<string>();
  g.forEachNode((id, a) => {
    if (!lagen.annotaties && (a.soort === "markering" || a.soort === "klasse" || a.soort === "impliciet")) weg.add(id);
    else if (!lagen.relaties && a.soort === "impliciet") weg.add(id);
    else if (!lagen.begrippen && a.soort === "begrip") weg.add(id);
    else if (!lagen.leden && (a.soort === "lid" || a.soort === "onderdeel")) weg.add(id);
    else if (!lagen.verwijzingen && (a.rand || a.soort === "extern")) weg.add(id);
  });
  // Een markering verdwijnt met haar anker of door het filter; een klasse als ze niets meer markeert.
  const klasseInGebruik = new Set<string>();
  g.forEachNode((id, a) => {
    if (a.soort !== "markering" || weg.has(id)) return;
    const anker = ankerVan(g, id);
    if ((anker && weg.has(anker)) || !pastBijMarkeringFilter(a, markering)) weg.add(id);
    else for (const k of g.outNeighbors(id)) klasseInGebruik.add(k);
  });
  g.forEachNode((id, a) => {
    if (a.soort === "klasse" && !klasseInGebruik.has(id)) weg.add(id);
  });
  return weg;
}

export interface WeergaveContext {
  stand: WeergaveStand;
  verborgen: ReadonlySet<string>;
  /** Wat nadruk heeft; `null` = alles (geen keuze en geen focus). */
  nadruk: ReadonlySet<string> | null;
  /** Wat altijd een label krijgt: de keuze, haar buren (als dat er niet te veel zijn) en de doelen van
   *  de focus. De rest krijgt een label als er ruimte is. */
  vastLabel: ReadonlySet<string>;
}

/** Tot hoeveel buren de keuze ze allemaal benoemt; daarboven (een regeling met honderden artikelen)
 *  beslist de ruimte, anders wordt het een muur van tekst. */
const MAX_VASTE_LABELS = 30;

export function weergaveContext(g: GraafModel, stand: WeergaveStand): WeergaveContext {
  let verborgen = verborgenKnopen(g, stand.lagen, stand.markering);
  let nadruk: Set<string> | null = null;
  let vastLabel = new Set<string>();
  const sel = stand.selectie;
  if (sel && g.hasNode(sel) && !verborgen.has(sel)) {
    const diagram = diagramBuurt(g, sel);
    // Een buur alleen via een afgewezen relatie is geen buur: die lijn staat niet in beeld.
    const buren = g.neighbors(sel).filter((n) => g.edges(sel, n).concat(g.edges(n, sel))
      .some((e) => g.getEdgeAttribute(e, "lifecycle") !== "rejected"));
    const buurt = [...buren, ...(diagram ?? [])];
    // Met de laag Relaties uit komen de impliciete partijen rond de keuze toch in beeld (zie de kop).
    if (!stand.lagen.relaties && stand.lagen.annotaties) {
      const partijen = buurt.filter((n) => verborgen.has(n) && g.getNodeAttribute(n, "soort") === "impliciet");
      if (partijen.length) {
        verborgen = new Set(verborgen);
        for (const n of partijen) verborgen.delete(n);
      }
    }
    nadruk = new Set([sel, ...buurt.filter((n) => !verborgen.has(n))]);
    vastLabel = nadruk.size <= MAX_VASTE_LABELS + 1 ? nadruk : new Set([sel]);
  } else if (stand.focus) {
    const zichtbaar = [...stand.focus.bereik].filter((id) => g.hasNode(id) && !verborgen.has(id));
    if (zichtbaar.length) nadruk = new Set(zichtbaar);
    vastLabel = new Set([...stand.focus.doelen].filter((id) => !verborgen.has(id)));
  }
  return { stand, verborgen, nadruk, vastLabel };
}

export interface KnoopBeeld {
  verborgen: boolean;
  kleur: string;
  /** Omtrekkleur (een bepaling buiten wat geladen is, of de laag Dekking), anders `null`. */
  omtrek: string | null;
  grootte: number;
  /** `null` = geen label (gedimd). Of het getoond wordt, beslist de tekenaar naar ruimte. */
  label: string | null;
  /** Altijd een label, ook als het ruimte kost (`vastLabel`). */
  altijdLabel: boolean;
  gedimd: boolean;
  gekozen: boolean;
  /** Tekenvolgorde: gedimd 0, gewoon 1, nadruk 2, gekozen 3. */
  niveau: number;
}

export function knoopBeeld(id: string, a: KnoopData, ctx: WeergaveContext): KnoopBeeld {
  const { stand, nadruk } = ctx;
  const verborgen = ctx.verborgen.has(id);
  const gekozen = stand.selectie === id;
  const gedimd = !!nadruk && !nadruk.has(id);
  const eigen = eigenKleur(a);
  const dekking = stand.lagen.dekking && stand.ongedekt.has(id);
  // Een impliciete partij is hol: wit, met een omtrek in haar klasse (gedimd: een grijze omtrek).
  const hol = a.soort === "impliciet";
  const opPad = !!stand.pad?.has(id);
  return {
    verborgen,
    kleur: hol ? IMPLICIET_VULLING : gedimd ? GEDIMD : eigen,
    omtrek: hol ? (gedimd ? GEDIMD : eigen) : gedimd ? null : opPad ? PADKLEUR : dekking ? DEKKINGSKLEUR : a.rand ? RANDKLEUR : null,
    // Op het pad iets groter, anders valt de omtrek bij een klein lid weg (X3a).
    grootte: GROOTTE[a.soort] * (gekozen ? GEKOZEN_FACTOR : opPad && !gedimd ? PAD_FACTOR : 1),
    label: gedimd ? null : a.kort,
    altijdLabel: ctx.vastLabel.has(id) || (opPad && !gedimd),
    gedimd,
    gekozen,
    niveau: gekozen ? 3 : gedimd ? 0 : nadruk ? 2 : 1,
  };
}

export interface LijnBeeld {
  verborgen: boolean;
  kleur: string;
  dikte: number;
  /** Een verwijzing heeft een richting; de opbouw en de annotaties lezen zonder pijl. */
  pijl: boolean;
  niveau: number;
}

/** Staat de laag van deze lijn uit? Alleen verwijzingen, annotaties en begrippen hebben een eigen laag. */
function laagUit(a: RelatieData, lagen: Lagen): boolean {
  return (a.groep === "verwijzingen" && !lagen.verwijzingen) || (a.groep === "annotaties" && !lagen.annotaties)
    || (a.groep === "begrippen" && !lagen.begrippen);
}

export function lijnBeeld(a: RelatieData, bron: string, doel: string, ctx: WeergaveContext): LijnBeeld {
  const { stand, nadruk, verborgen } = ctx;
  const sel = stand.selectie;
  const raaktKeuze = !!sel && (bron === sel || doel === sel);
  if (a.soort === "jas_relatie") return relatieLijnBeeld(a, bron, doel, ctx, raaktKeuze);
  // Lijnen naar een klasse alleen bij een gekozen markering of klasse: dertien knopen met elk honderden
  // lijnen dekken anders de hele kaart af.
  const klasselijn = a.soort === "heeft_klasse" && !raaktKeuze;
  // Een begripsrelatie heeft een richting ("X omvat ook Y"); de zin staat in de inspector.
  const pijl = a.soort === "verwijst_naar" || a.soort === "begripsrelatie" || a.soort === "begripsvoorstel";
  if (laagUit(a, stand.lagen) || klasselijn || verborgen.has(bron) || verborgen.has(doel)) {
    return { verborgen: true, kleur: GEDIMDE_LIJN, dikte: 0, pijl, niveau: 0 };
  }
  if (raaktKeuze) return { verborgen: false, kleur: NADRUK_LIJN, dikte: LIJNDIKTE[a.soort] * 2, pijl, niveau: 2 };
  // Een lijn tussen twee knopen op het afgelegde pad (X3a): in de kleur van het pad en dikker, zodat de route ook te
  // volgen is waar de omtrek van een kleine knoop wegvalt.
  if (stand.pad?.has(bron) && stand.pad.has(doel)) return { verborgen: false, kleur: PADKLEUR, dikte: LIJNDIKTE[a.soort] * 2.5, pijl, niveau: 2 };
  const gedimd = !!nadruk && !(nadruk.has(bron) && nadruk.has(doel));
  return { verborgen: false, kleur: gedimd ? GEDIMDE_LIJN : LIJNKLEUR[a.soort], dikte: LIJNDIKTE[a.soort], pijl, niveau: gedimd ? 0 : 1 };
}

/** Een relatie tussen markeringen: gericht, in de kleur van haar beoordeling (`relatieStijl`). Met de laag uit
 *  alleen binnen de nadruk; rond de keuze (en in het diagram) dikker, maar in haar eigen kleur: een voorstel blijft
 *  zo ook in de nadruk geel. */
function relatieLijnBeeld(a: RelatieData, bron: string, doel: string, ctx: WeergaveContext, raaktKeuze: boolean): LijnBeeld {
  const { stand, nadruk, verborgen } = ctx;
  const { kleur, zichtbaar } = relatieStijl(a);
  const binnen = !!nadruk && nadruk.has(bron) && nadruk.has(doel);
  if (!zichtbaar || !stand.lagen.annotaties || verborgen.has(bron) || verborgen.has(doel) || (!stand.lagen.relaties && !binnen)) {
    return { verborgen: true, kleur: GEDIMDE_LIJN, dikte: 0, pijl: true, niveau: 0 };
  }
  const opDeKeuze = raaktKeuze || (!!stand.selectie && binnen);
  if (opDeKeuze) return { verborgen: false, kleur, dikte: LIJNDIKTE.jas_relatie * 1.6, pijl: true, niveau: 2 };
  const gedimd = !!nadruk && !binnen;
  return { verborgen: false, kleur: gedimd ? GEDIMDE_LIJN : kleur, dikte: LIJNDIKTE.jas_relatie, pijl: true, niveau: gedimd ? 0 : 1 };
}

/** De lagen (en het markeringsfilter) waarin `id` zichtbaar is: zoeken en de inspector kunnen een
 *  knoop aanwijzen die een laag verbergt, en wie hem kiest wil hem zien. Alleen wat nodig is gaat aan;
 *  de rest van de stand blijft. Een klik in de graaf raakt dit niet – daar is alles al zichtbaar. */
export function lagenVoor(g: GraafModel, id: string, lagen: Lagen, markering: MarkeringFilter): { lagen: Lagen; markering: MarkeringFilter } {
  if (!g.hasNode(id) || !verborgenKnopen(g, lagen, markering).has(id)) return { lagen, markering };
  const a = g.getNodeAttributes(id);
  const nieuw = { ...lagen };
  const anker = a.soort === "markering" ? ankerVan(g, id) : undefined;
  const raakt = (k: KnoopData) => {
    if (k.soort === "markering" || k.soort === "klasse") nieuw.annotaties = true;
    if (k.soort === "lid" || k.soort === "onderdeel") nieuw.leden = true;
    if (k.rand || k.soort === "extern") nieuw.verwijzingen = true;
    if (k.soort === "begrip") nieuw.begrippen = true;
    if (k.soort === "impliciet") { nieuw.annotaties = true; nieuw.relaties = true; }
  };
  raakt(a);
  if (anker) raakt(g.getNodeAttributes(anker));
  const filterWeg = (a.soort === "markering" && !pastBijMarkeringFilter(a, markering)) || a.soort === "klasse";
  return { lagen: nieuw, markering: filterWeg ? "alle" : markering };
}
