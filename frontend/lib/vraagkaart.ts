// Lex stelt met de analist een werkgebied samen (startactiviteit a en activiteit 1, graph-qa
// `agent/werkgebied_intake.py`): naam, aanleiding, context, doel, analysevraag, praktijkvoorbeeld, het juridisch
// scenario (G10c: de opzet van Lex uit het praktijkvoorbeeld, overnemen of aanpassen), deelvragen, wat erbuiten valt, de regelingen (het zoekbereik) en de gebeurtenis. De bronnen per deelvraag komen
// daarna uit de bronselectie (4 nov 2026: één lijn, je kiest ze één keer). Een oud kaartje van de stap `bepalingen`
// (met `deel`) is nog te lezen.
//
// Elke vraag komt als kaartje: een `vraagkaart`-event, en hetzelfde kaartje op het bewaarde bericht
// (`Bericht.vraagkaart`, api `gesprek_contracts.Vraagkaart`), zodat het na herladen nog te
// beantwoorden is. Een klik start een gewone beurt met `intake_actie`; de volgorde van de vragen is
// van graph-qa, niet van de werkplek. De werkplek kiest alleen welk kaartje nog bedienbaar is: het
// laatste in de thread.
//
// Hetzelfde kaartje vult ook het dossier van een bestaand werkgebied aan (`modus: "aanvullen"`): alleen de
// gevraagde velden, vooringevuld, en een samenvatting toen → nu met *Opslaan* (`actie: "opslaan"`).
//
// En dezelfde kaartjes dragen de bronselectie per deelvraag (spoor J, `modus: "bronselectie"`, graph-qa
// `agent/bronselectie.py`): de stand staat bij de api, het kaartje noemt zijn deelvraag (`deelvraag_id`), en
// "n van N" is de deelvraag van het totaal.
//
// Pure functies, zodat ze zonder DOM te testen zijn (lib/vraagkaart.test.ts).

import { aantal } from "./aantal";

/** @public Gelezen door een drift-test buiten de frontend. */
export const STAPPEN = ["naam", "aanleiding", "context", "doel", "typologie", "activiteiten", "analysevraag", "praktijkvoorbeeld", "scenario",
  "deelvragen", "buiten", "regelingen", "gebeurtenis"] as const;
/** De kaartjes van de bronselectie (graph-qa `bronselectie.KAARTSTAPPEN`). */
const BRONSELECTIE_STAPPEN = ["bs_gebeurtenis", "bs_kies", "bs_bepalingen", "bs_afhankelijkheden", "bs_afronden", "bs_verder",
  "bs_toevoegen"] as const;
/** De keuzekaart van de begrippen-agent (`modus: "begrip"`, graph-qa `kaart_beurt.keuzekaart`). */
const BEGRIP_STAPPEN = ["begrip_kiezen"] as const;
/** Een subagent van de centrale agent (`modus: "subagent"`, graph-qa `agent/subagent.py`): zijn vraag aan de jurist,
 *  en de bevestiging vóór meer dan één subagent. */
const SUBAGENT_STAPPEN = ["sa_vraag", "sa_start"] as const;
/** Een gat in het juridisch scenario (`modus: "scenario"`, graph-qa `agent/scenario_aanvullen.py`, fase 5c): welke
 *  rechtsbetrekking ontstaat bij een stap, met hoogstens twee markeringen als kandidaat. */
const SCENARIO_STAPPEN = ["sc_gat"] as const;
/** `thema` (spoor I7) is een kaartje van het aanvullen alleen: het samenstellen kent het niet (`STAPPEN`). */
/** `bepalingen`: een kaartje van vóór 4 nov 2026, alleen nog om te lezen. */
export type IntakeStap = (typeof STAPPEN)[number] | "thema" | "samenvatting" | "bepalingen" | (typeof BRONSELECTIE_STAPPEN)[number]
  | (typeof BEGRIP_STAPPEN)[number] | (typeof SUBAGENT_STAPPEN)[number] | (typeof SCENARIO_STAPPEN)[number];

/** Bij de bepalingen: het kaartje van welke deelvraag (zonder deelvragen: de analysevraag). */
interface IntakeDeel {
  index: number;
  totaal: number;
  deelvraag: string | null;
}

/** De waarde van "Weet ik (nog) niet" (graph-qa `ONBEKEND`). */
export const ONBEKEND = "onbekend";

interface VraagOptie {
  label: string;
  waarde: string;
  bron: Record<string, unknown>;
  /** De tweede regel onder de optie ("wet · 2 delen over ‘box 3’"), uit de graaf. */
  omschrijving: string;
}

/** Wat één invoerregel op een kaartje is (`Vraagkaart.regel`, 4 nov 2026): "deelvraag", "bepaling". */
export interface Regel { enkel: string; voorbeeld: string }

/** De teksten van de invoerregels (`MeerRegels`): zonder `regel` de deelvragen, zoals het altijd was. */
export function regelNamen(r: Regel | null) {
  const enkel = r?.enkel || "deelvraag";
  return {
    enkel,
    label: `Eigen ${enkel}`,
    lijst: `Je eigen ${enkel}en`,
    eerste: r?.voorbeeld ? `Bijv. ‘${r.voorbeeld}’` : `Typ een eigen ${enkel}…`,
    volgende: `Nog een ${enkel}…`,
  };
}

/** De soort van een stap in het scenario (api `scenario_contracts.StapSoort`). */
export type ScenarioSoort = "handeling" | "gebeurtenis" | "tijdsverloop";
const SCENARIO_SOORTEN = new Set<string>(["handeling", "gebeurtenis", "tijdsverloop"]);

/** Eén stap van het scenario op het kaartje: de gebeurtenis in de term van de wet, het moment en de soort. */
export interface ScenarioKaartStap { gebeurtenis: string; moment: string; soort: ScenarioSoort }

/** Bij de stap `scenario` (G10c, api `gesprek_contracts.ScenarioKaart`): de opzet van Lex of je eerdere antwoord, de
 *  vragen van Lex (wat het praktijkvoorbeeld niet zegt), en bij een variant de gebeurtenissen van het happy scenario. */
interface ScenarioKaart {
  stappen: ScenarioKaartStap[];
  rechtssubject: { rol: string; naam: string };
  vragen: string[];
  variant: boolean;
  happy: string[];
}

/** Hoeveel stappen het antwoord hoogstens draagt (graph-qa `models.ScenarioInvoer`). */
export const MAX_SCENARIOSTAPPEN = 30;

export interface Vraagkaart {
  intake_id: string;
  /** Een werkgebied samenstellen, het dossier van een bestaand werkgebied aanvullen, de bronselectie, of welk begrip. */
  modus: "samenstellen" | "aanvullen" | "bronselectie" | "begrip" | "subagent" | "scenario";
  /** Bij de bronselectie: de deelvraag van het kaartje (`analysevraag` zonder deelvragen; leeg bij de keuze). */
  deelvraag_id: string;
  soort: "vraag" | "samenvatting";
  stap: IntakeStap;
  nr: number;
  totaal: number;
  /** Alleen bij de bepalingen. */
  deel: IntakeDeel | null;
  vraag: string;
  toelichting: string;
  opties: VraagOptie[];
  meerkeuze: boolean;
  vrije_tekst: boolean;
  /** Meer dan één eigen antwoord: één regel is één ding, de dock biedt "+ Nog een …" en stuurt `teksten`. */
  meer_tekst: boolean;
  /** Wat één regel is; leeg = de deelvragen. */
  regel: Regel | null;
  overslaanbaar: boolean;
  /** Wat Lex uit je eerste zin haalde: voorgeselecteerd, nooit stil aangenomen. */
  vooringevuld: string[];
  /** Bij `soort: "samenvatting"`: wat er aangemaakt wordt. */
  samenvatting: Samenvatting | null;
  /** ‹: er is een eerdere stap. */
  terug: boolean;
  /** ›: deze stap had al een antwoord (na terugbladeren). */
  beantwoord: boolean;
  /** `paneel` (bronselectie, 3 nov 2026): een compact kaartje dat naar het paneel verwijst; beslissen gebeurt
   *  daar, *Klaar* (`actie: klaar`) gaat verder. `telling` komt dan uit `samenvatting`. */
  weergave: "kaart" | "paneel";
  telling: { kandidaten: number; opgenomen: number } | null;
  /** Alleen bij de stap `scenario`. */
  scenario: ScenarioKaart | null;
}

interface Samenvatting {
  naam: string;
  aanleiding: string;
  context: string;
  doel: string;
  analysevraag: string;
  praktijkvoorbeeld: string;
  /** De stappen van het juridisch scenario, als "gebeurtenis (moment)"; leeg = geen scenario. */
  scenario: string[];
  deelvragen: string[];
  /** Startactiviteit c: de gekozen activiteiten als "1a Hoofdvraag formuleren"; leeg = overgeslagen. */
  activiteiten: string[];
  afbakening: string;
  /** Het zoekbereik (de namen van de regelingen) en de gebeurtenis; een oud kaartje droeg `bronnen`. */
  regelingen: string[];
  gebeurtenis: string;
  bronnen: string[];
  /** Bij het aanvullen: alleen wat verandert. Leeg = er verandert niets, en er is niets op te slaan. */
  wijzigingen: Wijziging[];
}

/** Eén veld van het dossier dat het aanvullen verandert: wat er stond, en wat het wordt. */
interface Wijziging {
  veld: string;
  label: string;
  toen: string;
  nu: string;
}

/** Op het user-bericht van een klik (api `Bericht.intake_antwoord`): zo herkent de thread een antwoord. */
export interface AntwoordOp {
  intake_id: string;
  stap: IntakeStap;
  deel?: number;
  actie: IntakeActie["actie"];
  deelvraag_id?: string;
}

/** Een klik op een kaartje, zoals graph-qa hem verwacht (`ChatRequest.intake_actie`). */
export interface IntakeActie {
  intake_id: string;
  stap: IntakeStap;
  /** Bij de bepalingen: het deel van het kaartje; een ander deel is een oud kaartje. */
  deel?: number;
  actie: "antwoord" | "overslaan" | "wijzig" | "aanmaken" | "opslaan" | "afbreken" | "klaar";
  keuzes?: string[];
  tekst?: string;
  /** Meer dan één eigen antwoord (`meer_tekst`). */
  teksten?: string[];
  naar?: string;
  naar_deel?: number;
  /** Bij de bronselectie: de deelvraag van het kaartje. */
  deelvraag_id?: string;
  /** Bij de stap `scenario`: de stappen in volgorde en het rechtssubject (graph-qa `models.ScenarioInvoer`). Wat er bij een
   *  variant anders is, staat in `tekst`. */
  scenario?: { stappen: ScenarioKaartStap[]; rechtssubject: { rol: string; naam: string } };
}

const tekst = (v: unknown) => (typeof v === "string" ? v : "");
const lijst = (v: unknown) => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : []);
// `bepalingen`: een bewaard kaartje van vóór 4 nov 2026 blijft leesbaar in de thread.
const STAP_SET = new Set<string>([...STAPPEN, "thema", "samenvatting", "bepalingen", ...BRONSELECTIE_STAPPEN, ...BEGRIP_STAPPEN,
  ...SUBAGENT_STAPPEN, ...SCENARIO_STAPPEN]);
const DEELVRAAG_ID = /^[A-Za-z0-9-]{0,64}$/;

type Ruw = Record<string, unknown>;
/** Een object, of null. */
const object = (v: unknown): Ruw | null => (v && typeof v === "object" ? v as Ruw : null);
/** Een positief geheel getal, anders `terug`. */
const getal = (v: unknown, terug: number) => (typeof v === "number" && Number.isInteger(v) && v > 0 ? v : terug);
const MODI = new Set<Vraagkaart["modus"]>(["aanvullen", "bronselectie", "begrip", "subagent", "scenario"]);

/** Streng: een kaartje zonder intake, met een onbekende stap of zonder vraag wordt niet getoond. Liever
 *  geen kaartje dan een kaartje dat een klik naar een niet-bestaande stap stuurt. */
export function parseVraagkaart(ruw: unknown): Vraagkaart | undefined {
  const r = object(ruw);
  if (!r) return undefined;
  const intake_id = tekst(r.intake_id), stap = tekst(r.stap), vraag = tekst(r.vraag);
  if (!/^[A-Za-z0-9-]{1,64}$/.test(intake_id) || !STAP_SET.has(stap) || !vraag) return undefined;
  const s = object(r.samenvatting);
  return {
    intake_id, stap: stap as IntakeStap, vraag, deel: stap === "bepalingen" ? parseDeel(object(r.deel)) : null,
    modus: MODI.has(r.modus as Vraagkaart["modus"]) ? r.modus as Vraagkaart["modus"] : "samenstellen",
    deelvraag_id: DEELVRAAG_ID.test(tekst(r.deelvraag_id)) ? tekst(r.deelvraag_id) : "",
    soort: r.soort === "samenvatting" ? "samenvatting" : "vraag",
    nr: getal(r.nr, 1), totaal: getal(r.totaal, STAPPEN.length),
    toelichting: tekst(r.toelichting),
    opties: Array.isArray(r.opties) ? r.opties.flatMap(parseOptie) : [],
    meerkeuze: r.meerkeuze === true,
    vrije_tekst: r.vrije_tekst !== false,
    meer_tekst: r.meer_tekst === true,
    regel: parseRegel(object(r.regel)),
    overslaanbaar: r.overslaanbaar === true,
    vooringevuld: lijst(r.vooringevuld),
    terug: r.terug === true,
    beantwoord: r.beantwoord === true,
    weergave: r.weergave === "paneel" ? "paneel" : "kaart",
    telling: r.weergave === "paneel" && s ? parseTelling(s) : null,
    samenvatting: s && r.soort === "samenvatting" ? parseSamenvatting(s) : null,
    scenario: stap === "scenario" ? parseScenario(object(r.scenario)) : null,
  };
}

function parseScenarioStap(x: unknown): ScenarioKaartStap[] {
  const o = object(x) ?? {};
  const g = tekst(o.gebeurtenis).trim();
  return g ? [{ gebeurtenis: g.slice(0, 300), moment: tekst(o.moment).slice(0, 300),
    soort: SCENARIO_SOORTEN.has(tekst(o.soort)) ? tekst(o.soort) as ScenarioSoort : "gebeurtenis" }] : [];
}

/** Het scenario op het kaartje; zonder (een oud of kapot kaartje) een leeg scenario, dat je zelf invult. */
function parseScenario(x: Ruw | null): ScenarioKaart {
  const rs = object(x?.rechtssubject) ?? {};
  return {
    stappen: Array.isArray(x?.stappen) ? x.stappen.flatMap(parseScenarioStap).slice(0, MAX_SCENARIOSTAPPEN) : [],
    rechtssubject: { rol: tekst(rs.rol).slice(0, 200), naam: tekst(rs.naam).slice(0, 200) },
    vragen: lijst(x?.vragen).slice(0, 10),
    variant: x?.variant === true,
    happy: lijst(x?.happy).slice(0, 60),
  };
}

/** Het antwoord op de stap `scenario`: de stappen met een gebeurtenis (een lege regel telt niet), het rechtssubject, en
 *  bij een variant wat er anders is. Zonder één stap is er geen antwoord: *Sla over* is iets anders. */
export function scenarioActie(k: Vraagkaart, stappen: ScenarioKaartStap[], rechtssubject: { rol: string; naam: string },
  afwijking = ""): IntakeActie | undefined {
  const st = stappen
    .map((x) => ({ gebeurtenis: x.gebeurtenis.trim(), moment: x.moment.trim(), soort: x.soort }))
    .filter((x) => x.gebeurtenis)
    .slice(0, MAX_SCENARIOSTAPPEN);
  if (!st.length) return undefined;
  const t = afwijking.trim();
  return { intake_id: k.intake_id, stap: k.stap, actie: "antwoord",
    scenario: { stappen: st, rechtssubject: { rol: rechtssubject.rol.trim(), naam: rechtssubject.naam.trim() } },
    ...(t ? { tekst: t } : {}) };
}

/** Een stap als één regel: "Verzoek om uitstel van betaling (15 maart)". */
export function scenarioRegel(st: ScenarioKaartStap): string {
  return st.moment.trim() ? `${st.gebeurtenis} (${st.moment.trim()})` : st.gebeurtenis;
}

function parseOptie(o: unknown): VraagOptie[] {
  const x = object(o) ?? {};
  return tekst(x.label) && tekst(x.waarde)
    ? [{ label: tekst(x.label), waarde: tekst(x.waarde), omschrijving: tekst(x.omschrijving), bron: object(x.bron) ?? {} }]
    : [];
}

/** Het deel bij de bepalingen (een deelvraag van de reeks). */
function parseDeel(d: Ruw | null): IntakeDeel | null {
  if (!d || typeof d.index !== "number" || !Number.isInteger(d.index) || d.index < 0) return null;
  return { index: d.index, totaal: getal(d.totaal, d.index + 1), deelvraag: tekst(d.deelvraag) || null };
}

function parseRegel(g: Ruw | null): Regel | null {
  return g && tekst(g.enkel) ? { enkel: tekst(g.enkel).slice(0, 40), voorbeeld: tekst(g.voorbeeld).slice(0, 200) } : null;
}

function parseTelling(s: Ruw): NonNullable<Vraagkaart["telling"]> {
  return {
    kandidaten: typeof s.kandidaten === "number" ? s.kandidaten : 0,
    opgenomen: typeof s.opgenomen === "number" ? s.opgenomen : 0,
  };
}

function parseWijziging(w: unknown): Wijziging[] {
  const x = object(w) ?? {};
  return tekst(x.veld) && tekst(x.label) ? [{ veld: tekst(x.veld), label: tekst(x.label), toen: tekst(x.toen), nu: tekst(x.nu) }] : [];
}

function parseSamenvatting(s: Ruw): Samenvatting {
  return {
    naam: tekst(s.naam), aanleiding: tekst(s.aanleiding), context: tekst(s.context), doel: tekst(s.doel),
    analysevraag: tekst(s.analysevraag), praktijkvoorbeeld: tekst(s.praktijkvoorbeeld), scenario: lijst(s.scenario),
    deelvragen: lijst(s.deelvragen), activiteiten: lijst(s.activiteiten), afbakening: tekst(s.afbakening), regelingen: lijst(s.regelingen),
    gebeurtenis: tekst(s.gebeurtenis), bronnen: lijst(s.bronnen),
    wijzigingen: Array.isArray(s.wijzigingen) ? s.wijzigingen.flatMap(parseWijziging) : [],
  };
}

/** De beginstand van een kaartje: de vooringevulde waarden die als optie bestaan zijn geselecteerd; een
 *  vooringevulde waarde zonder optie staat in het eigen-tekstveld. Bij `meer_tekst` (de deelvragen)
 *  krijgt elke eigen waarde een eigen regel, met een lege regel erachter. */
export function beginstand(k: Vraagkaart): { gekozen: string[]; eigen: string; teksten: string[] } {
  const waarden = new Set(k.opties.map((o) => o.waarde));
  const gekozen = k.vooringevuld.filter((v) => waarden.has(v));
  const eigenWaarden = k.vooringevuld.filter((v) => !waarden.has(v));
  return {
    gekozen: k.meerkeuze ? gekozen : gekozen.slice(0, 1),
    eigen: k.meer_tekst ? "" : (eigenWaarden[0] ?? ""),
    teksten: k.meer_tekst ? [...eigenWaarden, ""] : [],
  };
}

/** Wat er bij een klik in het gesprek komt te staan: de leesbare weergave van het antwoord. graph-qa
 *  leest de `intake_actie`, niet deze tekst; ze staat er voor de jurist en voor de historie. */
export function antwoordTekst(k: Vraagkaart, actie: IntakeActie): string {
  return (ANTWOORD_TEKST.get(actie.actie) ?? antwoordZin)(k, actie);
}

/** Het antwoord zelf: de labels van de gekozen opties, en de eigen tekst. */
function antwoordZin(k: Vraagkaart, actie: IntakeActie): string {
  if (actie.scenario) {
    const kop = `Scenario met ${aantal(actie.scenario.stappen.length, "stap", "stappen")}: ${
      actie.scenario.stappen.map(scenarioRegel).join("; ")}`;
    return actie.tekst?.trim() ? `${kop}. Anders dan in het happy scenario: ${actie.tekst.trim()}` : kop;
  }
  const labels = (actie.keuzes ?? []).map((w) => k.opties.find((o) => o.waarde === w)?.label ?? w);
  const eigen = [...(actie.teksten ?? []), ...(actie.tekst?.trim() ? [actie.tekst.trim()] : [])];
  return [...labels, ...eigen].join("; ") || "—";
}

const AFBREKEN_TEKST: Record<Vraagkaart["modus"], string> = {
  samenstellen: "Stop met samenstellen.",
  aanvullen: "Stop met aanvullen.",
  bronselectie: "Zet de bronselectie even stil.",
  begrip: "Laat maar.",
  subagent: "Laat maar.",
  scenario: "Stop met aanvullen.",
};

/** Per actie (behalve het antwoord zelf) de tekst in het gesprek. */
const ANTWOORD_TEKST = new Map<IntakeActie["actie"], (k: Vraagkaart, actie: IntakeActie) => string>([
  ["aanmaken", () => "Maak het werkgebied aan."],
  ["opslaan", () => "Sla de wijziging op."],
  ["afbreken", (k) => AFBREKEN_TEKST[k.modus]],
  ["overslaan", (k) => {
    if (k.stap === "bs_gebeurtenis") return "Zonder gebeurtenis verder.";
    return k.modus === "bronselectie" ? "Niets erbij; verder." : "Sla deze vraag over.";
  }],
  ["klaar", (k, actie) =>
    actie.tekst?.trim() || (k.stap === "bs_afhankelijkheden" ? "Klaar; ronden we af." : "Klaar met de kernbepalingen; verder.")],
  ["wijzig", (k, actie) => {
    const metDeelvragen = !!k.deel?.deelvraag || !!k.samenvatting?.deelvragen.length;
    if (actie.naar === "bepalingen" && metDeelvragen && typeof actie.naar_deel === "number") {
      return `Terug naar de bepalingen bij deelvraag ${actie.naar_deel + 1}.`;
    }
    return `Terug naar ${STAP_NAAM[actie.naar as IntakeStap] ?? "de vorige vraag"}.`;
  }],
]);

/** Een antwoord-klik: de keuzes, en eigen tekst alleen als die er is. Zonder iets is er geen antwoord.
 *  `teksten` zijn de eigen regels van een kaartje met `meer_tekst`; lege regels tellen niet. */
export function antwoordActie(k: Vraagkaart, gekozen: string[], eigen: string, teksten: string[] = []):
  IntakeActie | undefined {
  const t = eigen.trim();
  const ts = teksten.map((x) => x.trim()).filter(Boolean);
  if (!gekozen.length && !t && !ts.length) return undefined;
  return { intake_id: k.intake_id, stap: k.stap, ...(k.deel ? { deel: k.deel.index } : {}), actie: "antwoord",
    keuzes: gekozen, ...(t ? { tekst: t } : {}), ...(ts.length ? { teksten: ts } : {}),
    ...(k.deelvraag_id ? { deelvraag_id: k.deelvraag_id } : {}) };
}

/** Hoe de samenvatting een stap noemt, voor *Aanpassen*. */
const STAP_NAAM: Record<IntakeStap, string> = {
  naam: "de naam",
  aanleiding: "de aanleiding",
  context: "de context",
  doel: "het doel",
  typologie: "de typologie",
  activiteiten: "de activiteiten",
  analysevraag: "de analysevraag",
  praktijkvoorbeeld: "het praktijkvoorbeeld",
  scenario: "het juridisch scenario",
  thema: "het thema",
  deelvragen: "de deelvragen",
  regelingen: "de regelingen",
  bepalingen: "de bepalingen",
  gebeurtenis: "de gebeurtenis",
  buiten: "wat erbuiten valt",
  samenvatting: "de samenvatting",
  bs_gebeurtenis: "de gebeurtenis",
  bs_kies: "de keuze van de deelvraag",
  bs_bepalingen: "de kernbepalingen",
  bs_afhankelijkheden: "wat eraan hangt",
  bs_afronden: "het afronden",
  bs_verder: "hoe we verder gaan",
  bs_toevoegen: "de bepaling",
  begrip_kiezen: "het begrip",
  sa_vraag: "de vraag van de subagent",
  sa_start: "het plan met subagents",
  sc_gat: "de rechtsbetrekking bij de stap",
};

export function parseAntwoordOp(ruw: unknown): AntwoordOp | undefined {
  if (!ruw || typeof ruw !== "object") return undefined;
  const r = ruw as Record<string, unknown>;
  const intake_id = tekst(r.intake_id), stap = tekst(r.stap), actie = tekst(r.actie) || "antwoord";
  if (!/^[A-Za-z0-9-]{1,64}$/.test(intake_id) || !STAP_SET.has(stap)) return undefined;
  if (!["antwoord", "overslaan", "wijzig", "aanmaken", "opslaan", "afbreken", "klaar"].includes(actie)) return undefined;
  const deel = typeof r.deel === "number" && Number.isInteger(r.deel) && r.deel >= 0 ? r.deel : undefined;
  const dv = tekst(r.deelvraag_id);
  return { intake_id, stap: stap as IntakeStap, ...(deel !== undefined ? { deel } : {}),
    actie: actie as IntakeActie["actie"], ...(dv && DEELVRAAG_ID.test(dv) ? { deelvraag_id: dv } : {}) };
}

/** De gegevens van een klik, zoals ze op het user-bericht komen (api `IntakeAntwoord`). */
export function antwoordOp(a: IntakeActie): AntwoordOp {
  return { intake_id: a.intake_id, stap: a.stap, ...(typeof a.deel === "number" ? { deel: a.deel } : {}), actie: a.actie,
    ...(a.deelvraag_id ? { deelvraag_id: a.deelvraag_id } : {}) };
}

/** Het kaartje vóór dit (‹): de vorige stap; vanaf de samenvatting de laatste (de gebeurtenis). Bij het aanvullen
 *  kent de werkplek de gevraagde stappen niet: graph-qa neemt dan de laatste gevraagde stap die niet na deze komt. */
export function vorige(k: Vraagkaart): { naar: IntakeStap; naar_deel?: number } | undefined {
  if (!k.terug) return undefined;
  if (k.stap === "samenvatting") return { naar: STAPPEN[STAPPEN.length - 1] };
  // Het thema staat bij het aanvullen na het scenario; vanaf de afbakening vraagt de werkplek de deelvragen, en
  // graph-qa maakt daar het thema van (`VOLGORDE_AANVULLEN`). Was het scenario niet gevraagd, dan neemt graph-qa de
  // laatste gevraagde stap ervoor.
  if (k.stap === "thema") return { naar: "scenario" };
  const i = STAPPEN.indexOf(k.stap as (typeof STAPPEN)[number]);
  return i > 0 ? { naar: STAPPEN[i - 1] } : undefined;
}

/** Is dit de laatste vraag vóór de samenvatting? Dan heet de knop *Verzend*. Bij het aanvullen is dat de
 *  laatste gevraagde stap. */
export function isLaatsteVraag(k: Vraagkaart): boolean {
  // Bij de bronselectie staat elk kaartje op zichzelf: wat erna komt, hangt af van het antwoord.
  if (k.modus === "bronselectie" || k.modus === "begrip" || k.modus === "subagent" || k.modus === "scenario") return true;
  if (k.modus === "aanvullen") return k.soort === "vraag" && k.nr >= k.totaal;
  return k.stap === STAPPEN[STAPPEN.length - 1];
}

/** Eén vraag met het antwoord erop, voor de Vragen-kaart in de thread. */
interface VraagPaar {
  stap: IntakeStap;
  /** Bij de bepalingen: het deel (een paar per deelvraag). */
  deel?: number;
  /** Bij de bronselectie: de deelvraag (een paar per deelvraag en stap). */
  deelvraag_id?: string;
  vraag: string;
  antwoord: string;
  overgeslagen: boolean;
}

/** Een reeks opeenvolgende vragen van één intake: wat de thread als één "Vragen"-kaart toont. */
export interface VragenGroep {
  sleutel: string;
  intake_id: string;
  /** Wat Lex bij de eerste vraag zei (bijvoorbeeld de uitleg bij "wetsanalyse uitvoeren"). */
  tekst: string;
  paren: VraagPaar[];
  /** De vraag die nog openstaat, als die er is. */
  open?: Vraagkaart;
  /** Het item van de open vraag (sleutel voor wegklikken). */
  openId?: string;
  /** Er loopt een beurt na het laatste antwoord: "Nadenken…". */
  denkt: boolean;
}

type GroepItem = {
  id: string; type: string; tekst?: string; vraagkaart?: Vraagkaart; antwoordOp?: AntwoordOp;
};

/** De thread-weergave van het samenstellen: per item of het een Vragen-kaart draagt (`kop`), of
 *  verdwijnt omdat zijn inhoud in die kaart staat (`verborgen`).
 *
 *  Een groep is een aaneengesloten reeks: een Lex-item met een vraagkaart, het antwoord daarop (een
 *  user-item met `antwoordOp` van dezelfde intake), de volgende vraag, enzovoort. Een ander item – een
 *  getypte tussenvraag en het antwoord van Lex daarop – breekt de reeks; de volgende vraag begint een
 *  nieuwe kaart. Een Lex-item zonder kaartje direct na een antwoord is de lopende beurt (`bezig`): dat
 *  verdwijnt ook, de kaart zegt "Nadenken…". */
export function groepeerVragen<T extends GroepItem>(items: T[], bezig: boolean):
  { groepen: Map<string, VragenGroep>; verborgen: Set<string> } {
  const groepen = new Map<string, VragenGroep>();
  const verborgen = new Set<string>();
  let huidig: VragenGroep | null = null;
  items.forEach((x, i) => {
    if (x.type === "antwoord" && x.vraagkaart) {
      huidig = volgendeVraag(huidig, x, x.vraagkaart, groepen, verborgen);
      return;
    }
    if (x.type === "user" && x.antwoordOp && huidig && huidig.intake_id === x.antwoordOp.intake_id) {
      verborgen.add(x.id);
      verwerkAntwoord(huidig, x.antwoordOp, x.tekst ?? "");
      return;
    }
    if (x.type === "user" && x.antwoordOp && x.antwoordOp.actie !== "wijzig") {
      // Een antwoord op een open vraag van een eerdere reeks, na een tussenvraag: de dock toonde die vraag nog. Het
      // beantwoordt haar (zeker bij afbreken, waarna geen kaartje meer volgt); anders bleef ze open en stelde de dock
      // haar opnieuw (melding gebruiker 9 dec 2026: *Stop met aanvullen* stopte niet). De bubbel blijft staan.
      const eerder = [...groepen.values()].reverse().find((g) => g.intake_id === x.antwoordOp?.intake_id && g.open);
      if (eerder) verwerkAntwoord(eerder, x.antwoordOp, x.tekst ?? "");
    }
    if (x.type === "antwoord" && huidig && !huidig.open && bezig && i === items.length - 1) {
      verborgen.add(x.id);
      huidig.denkt = true;
      return;
    }
    huidig = null;
  });
  return { groepen, verborgen };
}

/** Een Lex-item met een vraagkaart: de volgende vraag van de lopende reeks, of het begin van een nieuwe. */
function volgendeVraag(huidig: VragenGroep | null, x: GroepItem, k: Vraagkaart, groepen: Map<string, VragenGroep>,
  verborgen: Set<string>): VragenGroep {
  if (huidig && huidig.intake_id === k.intake_id) {
    verborgen.add(x.id);
    huidig.open = k; huidig.openId = x.id; huidig.denkt = false;
    return huidig;
  }
  const nieuw: VragenGroep = { sleutel: x.id, intake_id: k.intake_id, tekst: (x.tekst ?? "").trim(), paren: [], open: k,
    openId: x.id, denkt: false };
  groepen.set(x.id, nieuw);
  return nieuw;
}

/** Een antwoord op de open vraag van de reeks: het paar erbij, en de vraag is niet meer open. */
function verwerkAntwoord(huidig: VragenGroep, op: AntwoordOp, antwoord: string): void {
  const k = huidig.open;
  // Terugbladeren is geen antwoord: de vraag waar je naartoe gaat komt als nieuw kaartje. Beantwoord
  // je een stap opnieuw, dan vervangt dat het eerdere paar en wat erna kwam – de reeks begint daar opnieuw.
  if (k && op.actie !== "wijzig") {
    // Bij de bepalingen is elk deel een eigen vraag: het antwoord op deelvraag 2 vervangt dat op 1 niet.
    // Bij de bronselectie komt dezelfde stap per deelvraag terug, en ook bij dezelfde deelvraag (verder
    // onderzoeken): dat is een nieuw antwoord in de reeks, geen vervanging van het vorige.
    // Een subagent stelt elke vraag één keer, en een volgende ronde is een nieuwe vraag.
    const eerder = k.modus === "bronselectie" || k.modus === "subagent" || k.modus === "scenario" ? -1
      : huidig.paren.findIndex((p) => p.stap === k.stap && p.deel === k.deel?.index);
    if (eerder >= 0) huidig.paren.splice(eerder);
    huidig.paren.push({ stap: k.stap, ...(k.deel ? { deel: k.deel.index } : {}),
      ...(k.deelvraag_id ? { deelvraag_id: k.deelvraag_id } : {}), vraag: k.vraag,
      antwoord, overgeslagen: op.actie === "overslaan" });
  }
  huidig.open = undefined; huidig.openId = undefined;
}

/** Welke Vragen-kaart *Een vraag stellen ›* krijgt: alleen de kaart van de open vraag (`openVraag`), en alleen als
 *  die vraag onderaan weggeklikt is en er geen beurt loopt. Een oudere kaart met een vraag die nooit beantwoord werd,
 *  krijgt de knop niet: de dock opent alleen de laatste open vraag, dus een klik daar deed zichtbaar niets (melding
 *  gebruiker 17 nov 2026). Geeft de `sleutel` van die kaart, of niets. */
export function teHeropenen(open: VragenGroep | undefined, dockZichtbaar: boolean, bezig: boolean): string | undefined {
  return open?.open && !dockZichtbaar && !bezig ? open.sleutel : undefined;
}

/** De vraag die nu te beantwoorden is: de open vraag van de laatste reeks met vragen – ook als er
 *  daarna een tussenvraag kwam. Is die vraag beantwoord (of afgebroken), dan geen. */
export function openVraag(groepen: Map<string, VragenGroep>): VragenGroep | undefined {
  const laatste = [...groepen.values()].at(-1);
  return laatste?.open ? laatste : undefined;
}


/** *Klaar* op het compacte kaartje van de bronselectie (`weergave: paneel`): de besluiten staan al bij de api. */
export function klaarActie(k: Vraagkaart): IntakeActie {
  return { intake_id: k.intake_id, stap: k.stap, actie: "klaar", ...(k.deelvraag_id ? { deelvraag_id: k.deelvraag_id } : {}) };
}

/** De bronselectie stilzetten vanaf het compacte kaartje: dezelfde actie als *Zet de bronselectie stil* op het
 *  gewone kaartje. De stand blijft bij de api bewaard; Lex zegt hoe je verder gaat. */
export function stilActie(k: Vraagkaart): IntakeActie {
  return { intake_id: k.intake_id, stap: k.stap, actie: "afbreken", ...(k.deelvraag_id ? { deelvraag_id: k.deelvraag_id } : {}) };
}

/** Eigen bepalingen op het compacte kaartje, één per regel (`MeerRegels`): Lex zet ze als voorstel in het paneel. */
export function typActie(k: Vraagkaart, regels: string[]): IntakeActie | undefined {
  const ts = regels.map((x) => x.trim()).filter(Boolean);
  return ts.length ? { intake_id: k.intake_id, stap: k.stap, actie: "antwoord", teksten: ts,
    ...(k.deelvraag_id ? { deelvraag_id: k.deelvraag_id } : {}) } : undefined;
}
