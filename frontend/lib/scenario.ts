// Juridische scenario's (G10b, plan methode-gaten fase 2b): de vorm uit de api (`api/app/scenario_contracts.py`,
// `scenario_store._scenario`), de namen die overal gelijk zijn, het opslaan en de export. De vorm komt uit de skill
// wetsanalyse (`references/juridisch-scenario.md`): een scenario heet S01, een stap S01.2, en een rechtsgevolg is een
// relatie (creëert, wijzigt, beëindigt), geen eigen element.

/** Dezelfde tonen als `StatusLabel` (`components/ui/Lijst`); `lib/` importeert geen componenten. */
type StatusToon = "groen" | "geel" | "rood" | "neutraal";

export type ScenarioStatus = "concept" | "geaccordeerd";
export type StapSoort = "handeling" | "gebeurtenis" | "tijdsverloop";
export type Effect = "ontstaat" | "wijzigt" | "eindigt";

export const SCENARIO_STATUS_LABEL: Record<ScenarioStatus, string> = { concept: "Concept", geaccordeerd: "Geaccordeerd" };
export const SCENARIO_STATUS_TOON: Record<ScenarioStatus, StatusToon> = { concept: "geel", geaccordeerd: "groen" };
export const STAP_SOORT_LABEL: Record<StapSoort, string> = {
  handeling: "Handeling", gebeurtenis: "Gebeurtenis", tijdsverloop: "Tijdsverloop",
};
export const EFFECT_LABEL: Record<Effect, string> = { ontstaat: "ontstaat", wijzigt: "wijzigt", eindigt: "eindigt" };
/** De relatie uit de catalogus (ADR-011) die bij elk effect de grondslag is, gelijk aan `scenario_contracts.RELATIETYPE`. */
export const EFFECT_RELATIE: Record<Effect, string> = { ontstaat: "creëert", wijzigt: "wijzigt", eindigt: "beëindigt" };

/** Een verwijzing zoals de api haar teruggeeft: met `bestaat` en wat ze is (`label`). Bij het opslaan gaan die weg. */
interface Gelezen { bestaat?: boolean; label?: string }
export interface Verwijzing extends Gelezen { soort: "begrip" | "markering"; id: string }
export interface StapBron extends Gelezen { soort: "bronselectie" | "markering"; id: string }

export interface Rechtsbetrekking {
  tekst: string;
  verwijzing: Verwijzing | null;
  bronnen: StapBron[];
  /** Afgeleid door de api: met een verwijzing is ze geanalyseerd. */
  stand?: "geanalyseerd" | "nog_niet_geanalyseerd";
}

export interface Rechtsgevolg {
  effect: Effect;
  rechtsbetrekking: Rechtsbetrekking;
  grondslag: ({ relatie_id: string } & Gelezen) | null;
}

export interface Rechtsfeit {
  markering_id: string;
  begrip_id: string;
  markering_bestaat?: boolean;
  markering_label?: string;
  begrip_bestaat?: boolean;
  begrip_label?: string;
}

export interface Stap {
  /** Stabiel: een stap met een bekend id blijft die stap (de koppeling met een deelvraag, fase 2c, hangt eraan). */
  id?: string;
  /** Afgeleid door de api: S01.3, de plaats in de tijd. */
  nr?: string;
  gebeurtenis: string;
  moment: string;
  soort: StapSoort;
  rechtsfeit: Rechtsfeit | null;
  toestand_voor: Rechtsbetrekking[];
  toestand_na: Rechtsbetrekking[];
  rechtsgevolgen: Rechtsgevolg[];
  bronnen: StapBron[];
  buiten_werkgebied: { reden: string } | null;
  toelichting: string;
}

export interface ScenarioInhoud {
  naam: string;
  praktijkvoorbeeld_id: string;
  happy: boolean;
  /** Het id van het scenario waarvan dit een variant is. */
  variant_van: string;
  afwijking: string;
  rechtssubject: { rol: string; naam: string };
  stappen: Stap[];
  toelichting: string;
}

export interface Scenario {
  id: string;
  werkgebied_id: string;
  sid: string;
  nr: number;
  volgorde: number;
  status: ScenarioStatus;
  revisie: number;
  naam: string;
  happy: boolean;
  variant_van_sid: string;
  inhoud: ScenarioInhoud;
  besluit: { door: string; op: string; reden: string } | null;
  herkomst: "jurist" | "lex";
  aangemaakt_door: string;
  aangemaakt: string;
  gewijzigd: string;
}

export interface ScenarioRevisie {
  revisie: number; actie: string; detail: Record<string, unknown>; status: ScenarioStatus;
  inhoud: ScenarioInhoud; actor: string; tijdstip: string;
}

/** Een lege stap, om toe te voegen. */
export function nieuweStap(gebeurtenis = ""): Stap {
  return { gebeurtenis, moment: "", soort: "gebeurtenis", rechtsfeit: null, toestand_voor: [], toestand_na: [],
    rechtsgevolgen: [], bronnen: [], buiten_werkgebied: null, toelichting: "" };
}

const verw = <T extends { soort: string; id: string }>(v: T) => ({ soort: v.soort, id: v.id }) as T;
const betrekking = (b: Rechtsbetrekking): Rechtsbetrekking => ({
  tekst: b.tekst, verwijzing: b.verwijzing ? verw(b.verwijzing) : null, bronnen: b.bronnen.map(verw),
});

/** De inhoud zoals de api haar wil ontvangen (`extra="forbid"`): zonder wat de api bij het lezen afleidt (`nr`, `stand`,
 *  `bestaat`, `label`). Een stap houdt zijn id. */
export function teBewaren(i: ScenarioInhoud): ScenarioInhoud {
  return {
    naam: i.naam, praktijkvoorbeeld_id: i.praktijkvoorbeeld_id, happy: i.happy, variant_van: i.variant_van,
    afwijking: i.afwijking, rechtssubject: { rol: i.rechtssubject.rol, naam: i.rechtssubject.naam }, toelichting: i.toelichting,
    stappen: i.stappen.map((s) => ({
      ...(s.id ? { id: s.id } : {}),
      gebeurtenis: s.gebeurtenis, moment: s.moment, soort: s.soort, toelichting: s.toelichting,
      rechtsfeit: s.rechtsfeit && (s.rechtsfeit.markering_id || s.rechtsfeit.begrip_id)
        ? { markering_id: s.rechtsfeit.markering_id, begrip_id: s.rechtsfeit.begrip_id } : null,
      toestand_voor: s.toestand_voor.map(betrekking),
      toestand_na: s.toestand_na.map(betrekking),
      rechtsgevolgen: s.rechtsgevolgen.map((g) => ({
        effect: g.effect, rechtsbetrekking: betrekking(g.rechtsbetrekking),
        grondslag: g.grondslag ? { relatie_id: g.grondslag.relatie_id } : null,
      })),
      bronnen: s.bronnen.map(verw),
      buiten_werkgebied: s.buiten_werkgebied?.reden.trim() ? { reden: s.buiten_werkgebied.reden.trim() } : null,
    })),
  };
}

/** Een stap verschuiven in de tijd (−1 eerder, +1 later); daarbuiten blijft alles staan. */
export function verschuif<T>(lijst: T[], i: number, richting: -1 | 1): T[] {
  const j = i + richting;
  if (j < 0 || j >= lijst.length) return lijst;
  const uit = [...lijst];
  [uit[i], uit[j]] = [uit[j], uit[i]];
  return uit;
}

/** Wat de werkplek bij een rechtsbetrekking toont: de naam van het begrip of de tekst van de markering, anders de vrije
 *  tekst. Een verwijzing die niet meer bestaat, zegt dat. */
export function betrekkingTekst(b: Rechtsbetrekking): string {
  const v = b.verwijzing;
  if (!v) return b.tekst;
  if (v.bestaat === false) return `${b.tekst || v.id} (de ${v.soort} bestaat niet meer)`;
  return v.label || b.tekst || v.id;
}

export function isGeanalyseerd(b: Rechtsbetrekking): boolean {
  return (b.stand ?? (b.verwijzing ? "geanalyseerd" : "nog_niet_geanalyseerd")) === "geanalyseerd";
}

/** Het rechtsfeit in één regel: de markering en het begrip, wat er is. */
export function rechtsfeitTekst(f: Rechtsfeit | null): string {
  if (!f) return "";
  const delen = [f.begrip_id && (f.begrip_label || f.begrip_id), f.markering_id && `“${f.markering_label || f.markering_id}”`];
  return delen.filter(Boolean).join(" · ");
}

/** Het soort scenario in één woordgroep: het happy scenario, of een variant (van welk scenario). */
export function scenarioSoort(s: Pick<Scenario, "happy" | "variant_van_sid">): string {
  return s.happy ? "Happy scenario" : s.variant_van_sid ? `Variant van ${s.variant_van_sid}` : "Variant";
}

/** Het happy scenario eerst, dan de varianten op volgorde: dezelfde sortering als de api, voor een lijst die de client
 *  zelf ordent (na het verschuiven). */
export function opVolgorde(scenarios: Scenario[]): Scenario[] {
  return [...scenarios].sort((a, b) => Number(b.happy) - Number(a.happy) || a.volgorde - b.volgorde || a.nr - b.nr);
}

const betrekkingRegel = (b: Rechtsbetrekking) =>
  `${betrekkingTekst(b)}${isGeanalyseerd(b) ? "" : " (nog niet geanalyseerd)"}`;

/** Eén scenario als Markdown: kopieertekst, dus kopjes en lijsten, geen tabellen. */
export function scenarioAlsMarkdown(s: Scenario, praktijkvoorbeeld = ""): string {
  const i = s.inhoud;
  const r: string[] = [`# ${s.sid} ${s.naam}`, "", `${scenarioSoort(s)} · ${SCENARIO_STATUS_LABEL[s.status]}`, ""];
  if (i.afwijking.trim()) r.push(`Wat er anders is: ${i.afwijking.trim()}`, "");
  const persoon = [i.rechtssubject.rol, i.rechtssubject.naam].filter(Boolean).join(", ");
  if (persoon) r.push(`Persoon: ${persoon}`, "");
  if (praktijkvoorbeeld) r.push(`Praktijkvoorbeeld: ${praktijkvoorbeeld}`, "");
  if (i.toelichting.trim()) r.push(i.toelichting.trim(), "");
  for (const st of i.stappen) {
    r.push(`## ${st.nr ?? ""} ${st.gebeurtenis}`.replace("##  ", "## "), "");
    r.push(`- Soort: ${STAP_SOORT_LABEL[st.soort].toLowerCase()}${st.moment ? ` · moment: ${st.moment}` : ""}`);
    if (st.buiten_werkgebied) r.push(`- Buiten het werkgebied: ${st.buiten_werkgebied.reden}`);
    if (st.toestand_voor.length) r.push(`- Toestand ervoor: ${st.toestand_voor.map(betrekkingRegel).join("; ")}`);
    r.push(`- Rechtsfeit: ${rechtsfeitTekst(st.rechtsfeit) || "nog niet geanalyseerd"}`);
    for (const g of st.rechtsgevolgen) {
      r.push(`- Rechtsgevolg: ${betrekkingRegel(g.rechtsbetrekking)} ${EFFECT_LABEL[g.effect]}`
        + (g.grondslag ? ` (grondslag: relatie ${g.grondslag.label || EFFECT_RELATIE[g.effect]})` : ""));
    }
    if (st.toestand_na.length) r.push(`- Toestand erna: ${st.toestand_na.map(betrekkingRegel).join("; ")}`);
    if (st.toelichting.trim()) r.push(`- Toelichting: ${st.toelichting.trim()}`);
    r.push("");
  }
  return r.join("\n").replace(/\n{3,}/g, "\n\n").trim() + "\n";
}

/** Alle scenario's van een werkgebied, het happy scenario eerst. */
export function scenariosAlsMarkdown(scenarios: Scenario[], naam = ""): string {
  const delen = [`# Juridische scenario's${naam ? ` – ${naam}` : ""}`, ""];
  delen.push(...opVolgorde(scenarios).map((s) => scenarioAlsMarkdown(s).replace(/^#/gm, "##")));
  return delen.join("\n").replace(/\n{3,}/g, "\n\n").trim() + "\n";
}
