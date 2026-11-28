// Een reeks: meerdere leden (of subbepalingen) van één artikel, geannoteerd in één run.
//
// De jurist vinkt op de keuzekaart onderdelen aan; graph-qa draait ze na elkaar (`agent/reeks.py`)
// en deelt de eventstroom in: `reeks` (start/eind) om het geheel, `onderdeel` (start/eind) om elk
// lid, en elk event daartussen draagt `onderdeel: <bron_iri>`. Hier wordt die stroom één
// reeksblok in de thread: per lid een regel met zijn eigen "zo is dit tot stand gekomen", zijn
// eigen annotatie om te openen, en een status.
//
// Pure functies, zodat de volgorde- en statuslogica zonder DOM te testen is (lib/reeks.test.ts).
// De events komen ruw binnen (zie `onReeksEvent` in lib/api.ts) en worden hier gevalideerd:
// een misvormd event slaat over, het breekt de reeks niet af.

import { aantal } from "./aantal";
import { bepalingLabel, stapLabel } from "./bepalingLabel";
import { parseHergebruik, parseUitkomst } from "./agentEvents";
import { denkBij } from "./denkproces";
import { annotatieDoelVan, artefactVanBericht } from "./artefact";
import type { NodeDoel } from "./annotatieNode";
import type { AgentDoelInvoer, AgentHergebruik, AgentKandidaat, Bericht } from "./types";

export type OnderdeelStatus = "wacht" | "bezig" | "klaar" | "hergebruik" | "fout" | "gestopt" | "overgeslagen";

export interface ReeksOnderdeel {
  bron_iri: string;
  label: string;
  status: OnderdeelStatus;
  voorstellen: number;
  fout?: string;
  denk: string;
  /** Waar de annotatie van dit onderdeel staat; gezet zodra hij is vastgelegd. */
  annotatie_doel?: NodeDoel;
  hergebruik?: AgentHergebruik;
  /** Aantal bronnodes dat zonder zinsontleding draaide (`dekking.gedegradeerd`). */
  zonderZinsontleding?: number;
}

export interface Reeks {
  runId: string;
  ouder: { bron_iri: string; label: string };
  onderdelen: ReeksOnderdeel[];
  /** Het `reeks`-eind kwam binnen (of de berichten zijn uit de geschiedenis geladen). */
  afgerond: boolean;
  reden?: "gestopt" | "budget_op";
}

type Ruw = Record<string, unknown>;
const str = (v: unknown): string => (typeof v === "string" ? v : "");
const num = (v: unknown): number => (typeof v === "number" && Number.isFinite(v) ? v : 0);

const EIND_STATUS: Record<string, OnderdeelStatus> = {
  klaar: "klaar", hergebruik: "hergebruik", fout: "fout", gestopt: "gestopt",
};

/** Onder een bepaling (de reeks uit de keuzekaart) alleen de stap ("Lid 2", "1e streepje"); anders de hele plek. */
function nieuwOnderdeel(bron_iri: string, label: string, onderBepaling = false): ReeksOnderdeel {
  return { bron_iri, label: (onderBepaling ? stapLabel(bron_iri, label) : bepalingLabel(bron_iri, label)) || bron_iri, status: "wacht", voorstellen: 0, denk: "" };
}

function werkBij(reeks: Reeks, iri: string, f: (o: ReeksOnderdeel) => ReeksOnderdeel): Reeks {
  if (!reeks.onderdelen.some((o) => o.bron_iri === iri)) return reeks;
  return { ...reeks, onderdelen: reeks.onderdelen.map((o) => (o.bron_iri === iri ? f(o) : o)) };
}

/** Verwerk één event van de reeksstroom. Geeft een nieuwe `Reeks` terug (of `null` zolang het
 *  `reeks`-start nog niet binnen is); de invoer wordt nooit gemuteerd. */
export function verwerkReeksEvent(reeks: Reeks | null, ev: Ruw): Reeks | null {
  const soort = str(ev.type);
  if (soort === "reeks" && ev.fase === "start") return reeksStart(ev);
  if (!reeks) return null;
  if (soort === "reeks" && ev.fase === "eind") return reeksEind(reeks, ev);
  if (soort === "onderdeel") return onderdeelEvent(reeks, ev);
  const iri = str(ev.onderdeel);
  const bij = ONDERDEEL_EVENTS.get(soort);
  if (!iri || !bij) return reeks;
  return bij(reeks, iri, ev);
}

function reeksStart(ev: Ruw): Reeks {
  const ouder = (ev.ouder && typeof ev.ouder === "object" ? ev.ouder : {}) as Ruw;
  const onderdelen = Array.isArray(ev.onderdelen) ? ev.onderdelen : [];
  return {
    runId: str(ev.run_id),
    ouder: { bron_iri: str(ouder.bron_iri), label: str(ouder.label) },
    onderdelen: onderdelen
      .filter((o): o is Ruw => !!o && typeof o === "object" && typeof (o as Ruw).bron_iri === "string")
      .map((o) => nieuwOnderdeel(str(o.bron_iri), str(o.label), str(ouder.bron_iri).startsWith("urn:bwb:"))),
    afgerond: false,
  };
}

function reeksEind(reeks: Reeks, ev: Ruw): Reeks {
  const overgeslagen = new Set(Array.isArray(ev.overgeslagen) ? ev.overgeslagen.map(str) : []);
  const reden = ev.reden === "gestopt" || ev.reden === "budget_op" ? ev.reden : undefined;
  return {
    ...reeks, afgerond: true, ...(reden ? { reden } : {}),
    onderdelen: reeks.onderdelen.map((o) =>
      overgeslagen.has(o.bron_iri) && (o.status === "wacht" || o.status === "bezig") ? { ...o, status: "overgeslagen" } : o),
  };
}

/** Het begin of eind van één onderdeel. */
function onderdeelEvent(reeks: Reeks, ev: Ruw): Reeks {
  const iri = str(ev.bron_iri);
  if (ev.fase === "start") return werkBij(reeks, iri, (o) => ({ ...o, status: "bezig" }));
  if (ev.fase !== "eind") return reeks;
  return werkBij(reeks, iri, (o) => ({
    ...o,
    status: EIND_STATUS[str(ev.uitkomst)] ?? "klaar",
    voorstellen: num(ev.voorstellen),
    ...(str(ev.fout) ? { fout: str(ev.fout) } : {}),
  }));
}

function opgeslagenEvent(reeks: Reeks, iri: string, ev: Ruw): Reeks {
  const doel = ev.annotatie_doel as Ruw | undefined;
  if (!doel || typeof doel.bron_iri !== "string") return reeks;
  return werkBij(reeks, iri, (o) => ({ ...o, annotatie_doel: { bron_iri: str(doel.bron_iri), label: str(doel.label) || o.label,
    ...(str(doel.snapshot_id) ? { snapshot_id: str(doel.snapshot_id) } : {}) } }));
}

/** De events die bij één onderdeel horen (`onderdeel: <bron_iri>`), per type. */
const ONDERDEEL_EVENTS = new Map<string, (reeks: Reeks, iri: string, ev: Ruw) => Reeks>([
  ["status", (r, iri, ev) => werkBij(r, iri, (o) => ({ ...o, denk: denkBij(o.denk, "status", str(ev.message)) }))],
  ["reason", (r, iri, ev) => werkBij(r, iri, (o) => ({ ...o, denk: denkBij(o.denk, "reason", str(ev.content)) }))],
  ["dekking", (r, iri, ev) => werkBij(r, iri, (o) => ({ ...o, zonderZinsontleding: zonderZinsontleding(ev.dekking) }))],
  ["hergebruik", (r, iri, ev) => {
    const h = parseHergebruik(ev.hergebruik);
    return h ? werkBij(r, iri, (o) => ({ ...o, hergebruik: h })) : r;
  }],
  ["opgeslagen", opgeslagenEvent],
  ["error", (r, iri, ev) => werkBij(r, iri, (o) => ({ ...o, status: "fout", fout: str(ev.message) || "Dit onderdeel is mislukt." }))],
]);

/** Hoeveel bronnodes zonder zinsontleding draaiden: dezelfde `dekking`, live en op het bewaarde bericht. */
function zonderZinsontleding(dekking: unknown): number {
  const lijst = dekking && typeof dekking === "object" ? (dekking as { gedegradeerd?: unknown }).gedegradeerd : undefined;
  return Array.isArray(lijst) ? lijst.length : 0;
}

/** De melding onder een reeks als er onderdelen zonder zinsontleding draaiden. Juist belangrijk als er weinig gevonden
 *  is: dan zegt de reeks anders niet waaróm. */
export function reeksDegradatie(reeks: Reeks): string {
  const n = reeks.onderdelen.reduce((som, o) => som + (o.zonderZinsontleding ?? 0), 0);
  if (!n) return "";
  return `De zinsontleding was niet beschikbaar voor ${aantal(n, "bronnode", "bronnodes")}. Alleen vaste patronen `
    + "(termijnen, bedragen, verwijzingen, formules) zijn gezocht; onderwerpen, voorwerpen en bijzinnen kunnen ontbreken.";
}

/** "3 van 5 klaar" – of, na afloop, wat er is gebeurd. */
export function reeksSamenvatting(reeks: Reeks): string {
  const totaal = reeks.onderdelen.length;
  const gedaan = reeks.onderdelen.filter((o) => o.status === "klaar" || o.status === "hergebruik").length;
  const mislukt = reeks.onderdelen.filter((o) => o.status === "fout").length;
  const niet = reeks.onderdelen.filter((o) => o.status === "overgeslagen").length;
  if (!reeks.afgerond) return `${gedaan} van ${totaal} klaar`;
  const delen = [`${gedaan} van ${totaal} geannoteerd`];
  if (mislukt) delen.push(`${mislukt} mislukt`);
  if (niet) delen.push(`${niet} niet aan bod gekomen${reeks.reden === "budget_op" ? " (tokenbudget op)" : reeks.reden === "gestopt" ? " (gestopt)" : ""}`);
  return delen.join(" · ");
}

/** Het onderdeel waar nu aan gewerkt wordt – dat staat open; de rest is ingeklapt. */
export function actiefOnderdeel(reeks: Reeks): string | undefined {
  return reeks.onderdelen.find((o) => o.status === "bezig")?.bron_iri;
}

/** De opgeslagen berichten van één reeks → het reeksblok zoals het na afloop stond.
 *
 *  Elk onderdeel is een eigen bericht met `reeks: {run_id, index, totaal, ouder}`. Een bericht dat
 *  ontbreekt (een onderdeel dat niet aan bod kwam) heeft geen bericht; dat onderdeel staat dan als
 *  "niet aan bod gekomen" – het aantal is bekend uit `totaal`. */
export function reeksUitBerichten(berichten: Bericht[]): Reeks | null {
  const eerste = berichten.find((b) => b.reeks);
  if (!eerste?.reeks) return null;
  const perIndex = new Map(berichten.filter((b) => b.reeks).map((b) => [b.reeks!.index, b]));
  const onderdelen = Array.from({ length: eerste.reeks.totaal }, (_, i) => {
    const b = perIndex.get(i);
    return b ? onderdeelUitBericht(b, i) : { ...nieuwOnderdeel(`onbekend:${i}`, `${i + 1}e uit de reeks`), status: "overgeslagen" as const };
  });
  return { runId: eerste.reeks.run_id, ouder: { bron_iri: "", label: eerste.reeks.ouder }, onderdelen, afgerond: true };
}

/** Eén bewaard bericht van een reeks als onderdeel: klaar (of hergebruikt) met een annotatie, anders gestopt of fout. */
function onderdeelUitBericht(b: Bericht, i: number): ReeksOnderdeel {
  const art = artefactVanBericht(b);
  const doel = annotatieDoelVan(art);
  const hergebruik = b.hergebruik ? parseHergebruik(b.hergebruik) : undefined;
  const uitkomst = parseUitkomst(b.uitkomst);
  const gestopt = uitkomst?.status === "gestopt";
  const zonder = zonderZinsontleding(b.dekking);
  return {
    bron_iri: doel?.bron_iri ?? `onbekend:${i}`,
    label: (doel && bepalingLabel(doel.bron_iri, doel.label)) || art?.titel || b.annotatie_titel || `${i + 1}e uit de reeks`,
    status: onderdeelStatus(!!doel, hergebruik?.volledig, gestopt),
    voorstellen: 0,
    ...(doel || gestopt ? {} : { fout: uitkomst?.melding || b.tekst || "Niet vastgelegd." }),
    denk: b.denk ?? "",
    ...(doel ? { annotatie_doel: doel } : {}),
    ...(hergebruik ? { hergebruik } : {}),
    ...(zonder ? { zonderZinsontleding: zonder } : {}),
  };
}

function onderdeelStatus(vastgelegd: boolean, volledigHergebruikt: boolean | undefined, gestopt: boolean): ReeksOnderdeel["status"] {
  if (vastgelegd) return volledigHergebruikt ? "hergebruik" : "klaar";
  return gestopt ? "gestopt" : "fout";
}

/** De gekozen opties van de keuzekaart als doelen voor één reeks-run. Alleen opties met een
 *  `bron_iri` – zonder is het geen onderdeel van de kaart maar een onderwerpkandidaat. */
export function doelenVanKandidaten(kandidaten: AgentKandidaat[]): AgentDoelInvoer[] {
  return kandidaten
    .filter((k) => k.bron_iri)
    .map((k) => ({
      bron_iri: k.bron_iri, bwbId: k.bwbId, artikel: k.artikel,
      ...(k.lid ? { lid: k.lid } : {}),
      ...(k.label ? { label: k.label } : {}),
      ...(k.citeertitel ? { citeertitel: k.citeertitel } : {}),
    }));
}

/** De leesbare opdracht in de thread voor een keuze van meerdere onderdelen. */
export function reeksPrompt(ouder: string, kandidaten: AgentKandidaat[]): string {
  const namen = kandidaten.map((k) => stapLabel(k.bron_iri ?? "", k.label ?? "") || (k.lid ? `lid ${k.lid}` : k.artikel));
  const opsomming = namen.length > 1 ? `${namen.slice(0, -1).join(", ")} en ${namen[namen.length - 1]}` : namen[0] ?? "";
  return `Annoteer ${ouder ? `${ouder}: ` : ""}${opsomming}`;
}

/** De leden van een reeks in het annotatiepaneel: welke staat er open, en waar ga je heen met
 *  vorige/volgende. Alleen onderdelen met een vastgelegde annotatie tellen mee – een mislukt of
 *  overgeslagen lid heeft niets om te openen. `null` als het paneel iets anders toont. */
export interface ReeksNavigatie {
  ouder: string;
  index: number;
  totaal: number;
  vorige?: NodeDoel;
  volgende?: NodeDoel;
}

export function reeksNavigatie(reeks: Reeks, bronIri: string): ReeksNavigatie | null {
  const leden = reeks.onderdelen.flatMap((o) => (o.annotatie_doel ? [o.annotatie_doel] : []));
  const index = leden.findIndex((d) => d.bron_iri === bronIri);
  if (index < 0 || leden.length < 2) return null;
  return {
    ouder: reeks.ouder.label,
    index,
    totaal: leden.length,
    ...(index > 0 ? { vorige: leden[index - 1] } : {}),
    ...(index < leden.length - 1 ? { volgende: leden[index + 1] } : {}),
  };
}
