/** De layout van de graaf: deterministisch, in twee lagen.
 *
 *  1. **De wettekst** (regelingen, delen, artikelen, leden, onderdelen, randbepalingen) krijgt een
 *     krachtlayout: eerst een radiale boom per regeling als startpunt (de opbouw van de wet blijft zo
 *     herkenbaar), dan ForceAtlas2 met de verwijzingen als zwakke veren, en tot slot een fase met
 *     `adjustSizes` die overlap wegduwt. ForceAtlas2 kent geen willekeur, dus dezelfde structuur geeft
 *     dezelfde kaart. Dit is het dure deel. Het gebeurt per regeling (`verdeel`): de delen draaien naast
 *     elkaar in workers (`rekenaar.ts`, `layout.worker.ts`), elk deel wordt apart bewaard (`cache.ts`), en
 *     daarna komen ze samen op één kaart (`zetSamen`).
 *  2. **De annotaties** (markeringen en JAS-klassen) worden afgeleid, niet gesimuleerd
 *     (`plaatsAnnotaties`): een markering bij haar anker, de klassen op een ring om de kaart, een begrip of
 *     impliciete partij bij het zwaartepunt van wat ze verbindt. Een beoordeling, een nieuwe markering of een
 *     relatie verschuift daardoor niets en vraagt geen nieuwe layout.
 *
 *  Afstand en positie betekenen juridisch niets; ze houden de kaart herkenbaar en leesbaar. */
import Graph from "graphology";
import forceAtlas2 from "graphology-layout-forceatlas2";
import { jasVolgorde, JAS_KLASSEN } from "@/lib/jas";
import { ankerVan, isBron, voegToe, type GraafModel, type KnoopSoort, type RelatieData } from "./model";
import { grootste, kleinste } from "./getallen";

/** Verhoog bij elke wijziging die de uitkomst verandert: de cache onder de oude sleutel vervalt dan. */
export const LAYOUT_VERSIE = 3;

type Punt = [number, number];
export type Posities = Map<string, Punt>;

/** Wat de layout nodig heeft: de bronknopen en de relaties ertussen. Platte data, zodat het zonder
 *  omzetting naar een worker kan. */
export interface Structuur {
  knopen: { id: string; soort: KnoopSoort }[];
  relaties: { bron: string; doel: string; soort: RelatieData["soort"] }[];
}

/** Een definitiebepaling buiten wat geladen is: ze hangt alleen aan haar begrip. In de layout zou ze als losse
 *  boom ver van de rest belanden; ze staat daarom bij het begrip (`plaatsAnnotaties`). */
function losseDefinitie(g: GraafModel, id: string): boolean {
  return !!g.getNodeAttribute(id, "rand") && g.degree(id) > 0 && g.edges(id).every((e) => g.getEdgeAttribute(e, "soort") === "definieert");
}

export function structuurVan(g: GraafModel): Structuur {
  const knopen = g.filterNodes((id, a) => isBron(a) && !losseDefinitie(g, id)).map((id) => ({ id, soort: g.getNodeAttribute(id, "soort") }));
  const ids = new Set(knopen.map((k) => k.id));
  const relaties = g.filterEdges((_e, _a, bron, doel) => ids.has(bron) && ids.has(doel) && bron !== doel)
    .map((e) => ({ bron: g.source(e), doel: g.target(e), soort: g.getEdgeAttribute(e, "soort") }));
  return { knopen, relaties };
}

// ── Startposities: een radiale boom per regeling ────────────────────────────────────────────────

/** Afstand tussen twee ringen van de boom, in layout-eenheden. Op de schaal van ForceAtlas2 (een
 *  rustafstand van enkele eenheden), zodat de simulatie de boom niet eerst hoeft op te blazen of te
 *  laten krimpen. */
const RING = 6;
const TUSSENRUIMTE = 3 * RING;

// Eén collator voor de hele layout: `localeCompare` met een taal en opties bouwt er bij elke vergelijking een nieuwe, en
// dat was het grootste deel van de sorteertijd. Dezelfde volgorde, dus dezelfde layout (`LAYOUT_VERSIE` blijft).
const NATUURLIJK = new Intl.Collator("nl", { numeric: true });
const natuurlijk = (a: string, b: string) => NATUURLIJK.compare(a, b);

/** Een deterministisch getal in [0, 1) uit een id (FNV-1a); `zaad` geeft per gebruik een eigen reeks. */
function hash01(id: string, zaad = 0): number {
  let h = 2166136261 ^ zaad;
  for (let i = 0; i < id.length; i++) h = Math.imul(h ^ id.charCodeAt(i), 16777619);
  return (h >>> 0) / 4294967296;
}

const pool = (r: number, hoek: number): Punt => [r * Math.cos(hoek), r * Math.sin(hoek)];

export function startposities(s: Structuur, vast: Posities = new Map()): Posities {
  const kinderen = new Map<string, string[]>();
  const ouder = new Map<string, string>();
  for (const r of s.relaties) {
    if (r.soort !== "bevat" || ouder.has(r.doel)) continue;
    ouder.set(r.doel, r.bron);
    voegToe(kinderen, r.bron, r.doel);
  }
  for (const lijst of kinderen.values()) lijst.sort(natuurlijk);
  const bladen = new Map<string, number>();
  const telBladen = (id: string): number => {
    let n = bladen.get(id);
    if (n === undefined) {
      const k = kinderen.get(id);
      n = k ? k.reduce((som, c) => som + telBladen(c), 0) : 1;
      bladen.set(id, n);
    }
    return n;
  };
  const diepte = (id: string): number => Math.max(0, ...(kinderen.get(id) ?? []).map((c) => 1 + diepte(c)));

  // Bomen: elke wortel met kinderen (een regeling, of een los deel). De rest – randbepalingen en
  // knopen zonder plaats in een boom – komt straks naast een buur.
  const wortels = s.knopen.filter((k) => !ouder.has(k.id) && kinderen.has(k.id)).map((k) => k.id)
    .sort((a, b) => telBladen(b) - telBladen(a) || natuurlijk(a, b));
  const boom = new Map<string, Punt>();
  const bomen = wortels.map((w) => {
    const lokaal = new Map<string, Punt>();
    const maxDiepte = Math.max(1, diepte(w));
    // De straal groeit met de wortel van het aantal bladen: de buitenste ring houdt dan per blad
    // ongeveer dezelfde ruimte, of de regeling nu 50 of 2.000 bepalingen heeft.
    const straal = Math.max(RING, RING * Math.sqrt(telBladen(w)) / 1.6);
    const leg = (id: string, van: number, tot: number, d: number) => {
      lokaal.set(id, pool((straal * d) / maxDiepte, (van + tot) / 2));
      let hoek = van;
      for (const c of kinderen.get(id) ?? []) {
        const breedte = ((tot - van) * telBladen(c)) / telBladen(id);
        leg(c, hoek, hoek + breedte, d + 1);
        hoek += breedte;
      }
    };
    leg(w, 0, 2 * Math.PI, 0);
    return { lokaal, straal };
  });
  // De grootste boom in het midden, de andere op een ring eromheen, elk met een hoek naar zijn breedte.
  if (bomen.length) {
    const [eerste, ...rest] = bomen;
    for (const [id, p] of eerste.lokaal) boom.set(id, p);
    const omtrek = rest.reduce((som, b) => som + 2 * b.straal + TUSSENRUIMTE, 0);
    const ring = Math.max(eerste.straal + TUSSENRUIMTE + Math.max(0, ...rest.map((b) => b.straal)), omtrek / (2 * Math.PI));
    let hoek = 0;
    for (const b of rest) {
      const breedte = ((2 * b.straal + TUSSENRUIMTE) / omtrek) * 2 * Math.PI;
      const [mx, my] = pool(ring, hoek + breedte / 2);
      for (const [id, [x, y]] of b.lokaal) boom.set(id, [x + mx, y + my]);
      hoek += breedte;
    }
  }

  // Met een vorige stand: wat daarin stond blijft staan; nieuwe bomen komen er rechts naast.
  const pos: Posities = new Map();
  for (const k of s.knopen) {
    const p = vast.get(k.id);
    if (p) pos.set(k.id, p);
  }
  if (pos.size) {
    const nieuw = [...boom.keys()].filter((id) => !pos.has(id));
    const rechts = grootste([...pos.values()].map(([x]) => x));
    const links = kleinste(nieuw.map((id) => boom.get(id)![0]));
    for (const id of nieuw) {
      const [x, y] = boom.get(id)!;
      pos.set(id, [x - links + rechts + TUSSENRUIMTE, y]);
    }
  } else for (const [id, p] of boom) pos.set(id, p);

  // Losse knopen naast hun eerste geplaatste buur (in vaste volgorde), anders op een ring buitenom.
  const buren = new Map<string, string[]>();
  for (const r of s.relaties) {
    voegToe(buren, r.bron, r.doel);
    voegToe(buren, r.doel, r.bron);
  }
  const los = s.knopen.map((k) => k.id).filter((id) => !pos.has(id)).sort(natuurlijk);
  const buiten = grootste([...pos.values()].map(([x, y]) => Math.hypot(x, y)), RING) + TUSSENRUIMTE;
  for (const id of los) {
    const buur = (buren.get(id) ?? []).filter((b) => pos.has(b)).sort(natuurlijk)[0];
    const [bx, by] = buur ? pos.get(buur)! : [0, 0];
    const [dx, dy] = pool(buur ? RING * (1 + hash01(id, 7)) : buiten, 2 * Math.PI * hash01(id, 3));
    pos.set(id, [bx + dx, by + dy]);
  }
  return pos;
}

// ── De krachtlayout ──────────────────────────────────────────────────────────────────────────────

/** Welke relaties de layout vormen. De plek van een bepaling volgt uit de opbouw van de wet
 *  (`bevat`): elke regeling wordt een eigen gebied, met haar hoofdstukken als deelgebieden. Een
 *  verwijzing trekt níét – de ~3.500 verwijzingen zouden alle regelingen tot één kluwen trekken – en
 *  loopt als lijn over de kaart. Alleen een knoop zonder plek in een boom (een randbepaling buiten wat
 *  geladen is) hangt aan zijn verwijzing, anders drijft hij weg. */
function vormend(r: Structuur["relaties"][number], inBoom: ReadonlySet<string>): number {
  if (r.soort === "bevat") return 1;
  if (r.soort === "verwijst_naar" && (!inBoom.has(r.bron) || !inBoom.has(r.doel))) return 0.5;
  return 0;
}

/** De ruimte die een knoop in de layout inneemt (voor `adjustSizes`), in layout-eenheden. */
const RUIMTE: Record<KnoopSoort, number> = {
  regeling: 3, deel: 1.6, artikel: 0.9, lid: 0.6, onderdeel: 0.45, extern: 0.45, markering: 0.4, klasse: 1, begrip: 0.8,
  impliciet: 0.5,
};

/** Hoeveel iteraties, naar grootte van één deel (`verdeel`): genoeg om uit te kristalliseren vanuit de radiale boom.
 *  Vergeleken op de grootste regelingen (29 nov 2026): 60 + 10 geeft hetzelfde beeld als 120 + 20 in de helft van de
 *  tijd, 30 + 10 is zichtbaar nog niet uitgekristalliseerd. Vast per grootte, dus deterministisch. */
function iteraties(order: number): { krachten: number; overlap: number } {
  return { krachten: order <= 1000 ? 100 : 60, overlap: 10 };
}

/** Wat een deel ongeveer kost: knopen maal iteraties. Voor de voortgang over meer delen en de volgorde in de workers. */
export function kosten(s: Structuur): number {
  const { krachten, overlap } = iteraties(s.knopen.length);
  return Math.max(1, s.knopen.length * (krachten + overlap));
}

const PER_STAP = 10;
const BARNES_HUT_VANAF = 300;

export interface LayoutOpties {
  /** Posities uit een vorige stand. Die knopen liggen vast; alleen wat nieuw is, wordt geplaatst. */
  vast?: Posities;
  /** Voortgang in [0, 1], na elke stap van tien iteraties. */
  opVoortgang?: (fractie: number) => void;
}

/** De krachtlayout van één deel: radiale boom als start, dan ForceAtlas2. Dit draait in de worker. */
export function berekenDeel(s: Structuur, opties: LayoutOpties = {}): Posities {
  const vast = opties.vast ?? new Map();
  const start = startposities(s, vast);
  const g = new Graph({ type: "directed", multi: true, allowSelfLoops: false });
  for (const k of s.knopen) {
    const [x, y] = start.get(k.id)!;
    g.addNode(k.id, { x, y, size: RUIMTE[k.soort], fixed: vast.has(k.id) });
  }
  const inBoom = new Set(s.relaties.filter((r) => r.soort === "bevat").flatMap((r) => [r.bron, r.doel]));
  for (const r of s.relaties) {
    const gewicht = vormend(r, inBoom);
    if (gewicht && r.bron !== r.doel && g.hasNode(r.bron) && g.hasNode(r.doel)) g.addDirectedEdge(r.bron, r.doel, { gewicht });
  }
  const nieuw = g.filterNodes((_, a) => !a.fixed).length;
  if (nieuw && g.size) {
    const { krachten, overlap } = iteraties(g.order);
    // Barnes-Hut al vanaf een paar honderd knopen: `inferSettings` zet het pas boven de 2.000 aan, en daaronder is elke
    // iteratie kwadratisch (een regeling van 1.700 knopen kostte zo 4,5 s, met Barnes-Hut een fractie).
    const basis = { ...forceAtlas2.inferSettings(g), barnesHutOptimize: g.order > BARNES_HUT_VANAF, edgeWeightInfluence: 1 };
    const totaal = krachten + overlap;
    for (let gedaan = 0; gedaan < totaal; gedaan += PER_STAP) {
      const settings = gedaan < krachten ? basis : { ...basis, adjustSizes: true };
      forceAtlas2.assign(g, { iterations: Math.min(PER_STAP, totaal - gedaan), settings, getEdgeWeight: "gewicht" });
      opties.opVoortgang?.(Math.min(1, (gedaan + PER_STAP) / totaal));
    }
  } else opties.opVoortgang?.(1);
  const uit: Posities = new Map();
  g.forEachNode((id, a) => uit.set(id, vast.get(id) ?? [a.x, a.y]));
  return uit;
}

// ── Delen: elke regeling haar eigen layout ──────────────────────────────────────────────────────

/** De structuur in delen die los van elkaar te leggen zijn: één per boom (een regeling, of een los deel). Een knoop
 *  zonder plek in een boom (een randbepaling) hoort bij de boom van zijn eerste buur, in vaste volgorde; zonder buur in
 *  een boom bij één restdeel.
 *
 *  Waarom: de vorm komt alleen uit `bevat` (`vormend`), dus de bomen trekken elkaar niet aan. Als één simulatie
 *  kostte de hele kennisgraaf (63 regelingen, ~51.000 knopen) ruim een minuut; per regeling zijn de delen hoogstens
 *  enkele duizenden knopen, ze kunnen naast elkaar in meer workers, en een deel dat niet veranderde komt uit de cache
 *  (`rekenaar.ts`). Gesorteerd van groot naar klein, dan op wortel: dezelfde structuur geeft dezelfde delen. */
export function verdeel(s: Structuur): Structuur[] {
  const ouder = new Map<string, string>();
  const heeftKind = new Set<string>();
  for (const r of s.relaties) {
    if (r.soort !== "bevat" || r.bron === r.doel || ouder.has(r.doel)) continue;
    ouder.set(r.doel, r.bron);
    heeftKind.add(r.bron);
  }
  const wortel = new Map<string, string>();
  const wortelVan = (id: string): string => {
    const pad: string[] = [];
    let x = id;
    while (!wortel.has(x) && ouder.has(x) && !pad.includes(x)) {
      pad.push(x);
      x = ouder.get(x)!;
    }
    const w = wortel.get(x) ?? x;
    for (const p of [x, ...pad]) wortel.set(p, w);
    return w;
  };
  const buren = new Map<string, string[]>();
  for (const r of s.relaties) {
    voegToe(buren, r.bron, r.doel);
    voegToe(buren, r.doel, r.bron);
  }
  const inBoom = (id: string) => ouder.has(id) || heeftKind.has(id);
  const groep = new Map<string, string>();
  for (const k of s.knopen) {
    if (inBoom(k.id)) groep.set(k.id, wortelVan(k.id));
    else {
      const buur = (buren.get(k.id) ?? []).filter(inBoom).sort(natuurlijk)[0];
      groep.set(k.id, buur ? wortelVan(buur) : "");
    }
  }
  const delen = new Map<string, Structuur>();
  for (const k of s.knopen) {
    const g = groep.get(k.id)!;
    let deel = delen.get(g);
    if (!deel) delen.set(g, (deel = { knopen: [], relaties: [] }));
    deel.knopen.push(k);
  }
  for (const r of s.relaties) {
    const g = groep.get(r.bron);
    if (g !== undefined && g === groep.get(r.doel)) delen.get(g)!.relaties.push(r);
  }
  return [...delen.entries()]
    .sort(([a, x], [b, y]) => y.knopen.length - x.knopen.length || natuurlijk(a, b))
    .map(([, deel]) => deel);
}

/** Eén deel met wat er al vastligt. `klaar`: alles lag er al, er is niets te rekenen. */
export interface Taak {
  deel: Structuur;
  vast?: Posities;
  klaar?: Posities;
}

/** De delen met hun vaste posities. Een deel dat helemaal in `vast` ligt, is klaar; een deel met een paar nieuwe knopen
 *  rekent alleen die (de rest ligt vast); een nieuw deel wordt gewoon gelegd en komt naast de bestaande kaart. */
export function planLayout(s: Structuur, vast?: Posities): Taak[] {
  return verdeel(s).map((deel) => {
    if (!vast) return { deel };
    const eigen: Posities = new Map(deel.knopen.filter((k) => vast.has(k.id)).map((k) => [k.id, vast.get(k.id)!]));
    if (eigen.size === deel.knopen.length) return { deel, vast: eigen, klaar: eigen };
    return eigen.size ? { deel, vast: eigen } : { deel };
  });
}

interface Schijf { pos: Posities; cx: number; cy: number; r: number }

function schijf(pos: Posities): Schijf {
  const punten = [...pos.values()];
  const cx = punten.reduce((s, p) => s + p[0], 0) / Math.max(1, punten.length);
  const cy = punten.reduce((s, p) => s + p[1], 0) / Math.max(1, punten.length);
  return { pos, cx, cy, r: grootste(punten.map(([x, y]) => Math.hypot(x - cx, y - cy)), RING / 2) };
}

/** Losse delen samen op één kaart: het eerste (grootste) in het midden, de andere in ringen eromheen, elke ring zo vol
 *  als past en gelijk verdeeld. Alleen afhankelijk van de volgorde en de vorm van de delen, dus deterministisch. */
function pak(delen: Posities[]): Posities {
  const uit: Posities = new Map();
  const zet = (s: Schijf, mx: number, my: number) => {
    for (const [id, [x, y]] of s.pos) uit.set(id, [x - s.cx + mx, y - s.cy + my]);
  };
  const [eerste, ...rest] = delen.map(schijf);
  if (!eerste) return uit;
  zet(eerste, 0, 0);
  let binnen = eerste.r;
  for (let i = 0; i < rest.length;) {
    const straal = binnen + TUSSENRUIMTE + rest[i].r;
    const ring: { s: Schijf; breedte: number }[] = [];
    let hoek = 0;
    while (i < rest.length) {
      const breedte = (2 * rest[i].r + TUSSENRUIMTE) / straal;
      if (ring.length && hoek + breedte > 2 * Math.PI) break;
      ring.push({ s: rest[i], breedte });
      hoek += breedte;
      i++;
    }
    let a = -Math.PI / 2;
    for (const { s, breedte } of ring) {
      const b = (breedte * 2 * Math.PI) / hoek;
      const [mx, my] = pool(straal, a + b / 2);
      zet(s, mx, my);
      a += b;
    }
    binnen = straal + Math.max(...ring.map(({ s }) => s.r));
  }
  return uit;
}

/** De uitkomsten per deel samen. Een deel met vaste posities blijft waar het lag; de andere worden gepakt (`pak`) en
 *  staan, als er al een kaart ligt, rechts daarnaast. */
export function zetSamen(taken: readonly Taak[], uitkomsten: readonly Posities[]): Posities {
  const uit: Posities = new Map();
  const los: Posities[] = [];
  taken.forEach((t, i) => {
    if (t.vast) for (const [id, p] of uitkomsten[i]) uit.set(id, p);
    else los.push(uitkomsten[i]);
  });
  const gepakt = pak(los);
  if (!uit.size || !gepakt.size) {
    for (const [id, p] of gepakt) uit.set(id, p);
    return uit;
  }
  const rechts = grootste([...uit.values()].map(([x]) => x));
  const links = kleinste([...gepakt.values()].map(([x]) => x));
  for (const [id, [x, y]] of gepakt) uit.set(id, [x - links + rechts + TUSSENRUIMTE, y]);
  return uit;
}

/** De hele layout in dit proces: per deel (`planLayout`), dan samen (`zetSamen`). `rekenaar.ts` doet hetzelfde met de
 *  delen verdeeld over workers en uit de cache; de uitkomst is gelijk. */
export function berekenLayout(s: Structuur, opties: LayoutOpties = {}): Posities {
  const taken = planLayout(s, opties.vast);
  const gewicht = taken.map((t) => (t.klaar ? 0 : kosten(t.deel)));
  const totaal = gewicht.reduce((a, b) => a + b, 0);
  let gedaan = 0;
  const uitkomsten = taken.map((t, i) => {
    if (t.klaar) return t.klaar;
    const pos = berekenDeel(t.deel, { vast: t.vast, opVoortgang: (f) => opties.opVoortgang?.((gedaan + f * gewicht[i]) / totaal) });
    gedaan += gewicht[i];
    return pos;
  });
  if (!totaal) opties.opVoortgang?.(1);
  return zetSamen(taken, uitkomsten);
}

// ── Het sterrenstel: de kaart bij een antwoord ───────────────────────────────────────────────────

const GOUDEN_HOEK = Math.PI * (3 - Math.sqrt(5));

/** De ketting bij een antwoord als rond sterrenstel, dezelfde vorm als de hele kennisgraaf (besluit gebruiker 6 nov
 *  2026). Het gaat om de vorm: een schijf, ook bij een handvol knopen. Een ketting is een pad, dus elke layout met
 *  veren maakt er een lijn of boog van. Daarom een zonnebloemspiraal zonder krachten: de doelen in het hart, en verder
 *  naar buiten wat verder van ze af ligt. Synchroon en deterministisch; het zijn hoogstens enkele tientallen knopen. */
export function layoutSterrenstel(g: GraafModel, centrum: readonly string[]): Posities {
  const afstand = new Map<string, number>();
  let rand = centrum.filter((id) => g.hasNode(id));
  rand.forEach((id) => afstand.set(id, 0));
  for (let d = 1; rand.length; d++) {
    const volgende: string[] = [];
    for (const id of rand) for (const buur of g.neighbors(id)) {
      if (afstand.has(buur)) continue;
      afstand.set(buur, d);
      volgende.push(buur);
    }
    rand = volgende;
  }
  const volgorde = g.nodes().sort((a, b) => (afstand.get(a) ?? Infinity) - (afstand.get(b) ?? Infinity) || natuurlijk(a, b));
  const uit: Posities = new Map();
  volgorde.forEach((id, i) => {
    const straal = RING * Math.sqrt(i);
    uit.set(id, [straal * Math.cos(i * GOUDEN_HOEK), straal * Math.sin(i * GOUDEN_HOEK)]);
  });
  return uit;
}

// ── Annotaties: afgeleid van hun anker ──────────────────────────────────────────────────────────

const mediaan = (getallen: number[]) => {
  if (!getallen.length) return RING;
  const s = [...getallen].sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)] || RING;
};

/** De posities van markeringen en klassen, bij de posities van de wettekst.
 *
 *  - Een markering staat in een kleine kring om haar anker (het lid of onderdeel dat ze markeert), op
 *    een plek die alleen van haar eigen id afhangt: komt er een bij, dan schuift er niets.
 *  - De dertien JAS-klassen staan in de tabelvolgorde op een ring om de hele kaart: ze verbinden
 *    markeringen uit alle regelingen, dus elke plek binnen de kaart zou ergens anders scheef trekken.
 *
 *  De maat is de mediane lengte van een `bevat`-lijn, zodat de kring meeschaalt met de kaart. */
export function plaatsAnnotaties(g: GraafModel, bron: Posities): Posities {
  const pos: Posities = new Map(bron);
  const lengtes: number[] = [];
  g.forEachEdge((_, a, van, naar) => {
    const p = bron.get(van), q = bron.get(naar);
    if (a.soort === "bevat" && p && q) lengtes.push(Math.hypot(p[0] - q[0], p[1] - q[1]));
  });
  const maat = mediaan(lengtes);

  const perAnker = new Map<string, string[]>();
  const zonderAnker: string[] = [];
  g.forEachNode((id, a) => {
    if (a.soort !== "markering") return;
    const anker = ankerVan(g, id);
    if (anker && bron.has(anker)) voegToe(perAnker, anker, id);
    else zonderAnker.push(id);
  });
  for (const [anker, ids] of perAnker) {
    const [ax, ay] = bron.get(anker)!;
    for (const id of ids) {
      const [dx, dy] = pool(maat * (0.4 + 0.25 * hash01(id, 13)), 2 * Math.PI * hash01(id, 5));
      pos.set(id, [ax + dx, ay + dy]);
    }
  }

  const punten = [...bron.values()];
  const midden: Punt = punten.length
    ? [punten.reduce((s, p) => s + p[0], 0) / punten.length, punten.reduce((s, p) => s + p[1], 0) / punten.length]
    : [0, 0];
  // Net buiten de kaart: verder weg en de ring bepaalt de omvang van het beeld, zodat een kleine
  // samenhang klein in een hoek van het canvas komt te staan.
  const straal = grootste(punten.map(([x, y]) => Math.hypot(x - midden[0], y - midden[1])), maat) + maat * 1.5;
  const plekken = JAS_KLASSEN.length + 1;
  g.forEachNode((id, a) => {
    if (a.soort !== "klasse") return;
    const [dx, dy] = pool(straal, -Math.PI / 2 + (2 * Math.PI * jasVolgorde(a.klasse || a.label)) / plekken);
    pos.set(id, [midden[0] + dx, midden[1] + dy]);
  });
  // Een markering zonder geladen anker (komt uit de api niet voor) staat bij haar klasse.
  for (const id of zonderAnker.sort(natuurlijk)) {
    const klasse = g.outNeighbors(id).find((n) => g.getNodeAttribute(n, "soort") === "klasse");
    const [kx, ky] = (klasse && pos.get(klasse)) || midden;
    const [dx, dy] = pool(maat, 2 * Math.PI * hash01(id, 9));
    pos.set(id, [kx + dx, ky + dy]);
  }
  // Een begrip (fase F3) staat bij de passages die het dragen: iets buiten hun zwaartepunt, op een plek
  // die alleen van zijn eigen id afhangt. Zonder geplaatste passage op een binnenring.
  g.forEachNode((id, a) => {
    if (a.soort !== "begrip") return;
    const passages = [
      ...g.outEdges(id).filter((e) => ["duidt", "komt_voor_in"].includes(g.getEdgeAttribute(e, "soort"))).map((e) => pos.get(g.target(e))),
      ...g.inEdges(id).filter((e) => g.getEdgeAttribute(e, "soort") === "definieert").map((e) => pos.get(g.source(e))),
    ].filter((p): p is Punt => !!p);
    const [cx, cy] = passages.length
      ? [passages.reduce((s, p) => s + p[0], 0) / passages.length, passages.reduce((s, p) => s + p[1], 0) / passages.length]
      : midden;
    const [dx, dy] = pool(passages.length ? maat * 1.2 : straal * 0.6, 2 * Math.PI * hash01(id, 17));
    pos.set(id, [cx + dx, cy + dy]);
  });
  // Een impliciete partij (ADR-011) staat bij de markeringen waarmee ze een relatie heeft, zoals een begrip bij zijn
  // passages. Relaties trekken niet: ze tellen niet in de layout, net als verwijzingen tussen geladen bepalingen.
  g.forEachNode((id, a) => {
    if (a.soort !== "impliciet") return;
    const eind = g.edges(id).filter((e) => g.getEdgeAttribute(e, "soort") === "jas_relatie")
      .map((e) => pos.get(g.opposite(id, e))).filter((p): p is Punt => !!p);
    const [cx, cy] = eind.length
      ? [eind.reduce((s, p) => s + p[0], 0) / eind.length, eind.reduce((s, p) => s + p[1], 0) / eind.length]
      : midden;
    const [dx, dy] = pool(eind.length ? maat * 0.9 : straal * 0.6, 2 * Math.PI * hash01(id, 23));
    pos.set(id, [cx + dx, cy + dy]);
  });
  g.forEachNode((id, a) => {
    if (!isBron(a) || pos.has(id) || !losseDefinitie(g, id)) return;
    const [bx, by] = pos.get(g.outNeighbors(id)[0]) ?? midden;
    const [dx, dy] = pool(maat, 2 * Math.PI * hash01(id, 19));
    pos.set(id, [bx + dx, by + dy]);
  });
  return pos;
}
