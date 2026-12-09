// Elk artefact als Markdown om te kopiëren of te downloaden (4 nov 2026: één knop voor kopiëren en exporteren bij
// elke soort). Kopieertekst die de jurist overneemt in een eigen document: kopjes en lijsten, geen tabellen
// (besluit gebruiker). Pure functies, zodat ze zonder DOM te testen zijn (lib/artefactMarkdown.test.ts); de vorm
// volgt `overzichtAlsMarkdown` (lib/overzicht.ts).

import { aantal } from "./aantal";
import { OORDEEL_LABEL, definitieAard } from "./begrippen";
import { BEWIJS_LABEL, STAND_LABEL, VOORTGANG_LABEL, zoekvraagZin, type BronselectieOverzicht, type DeelvraagSelectie } from "./bronselectie";
import { jasVolgorde, klasseLabel } from "./jas";
import type { AnnotatieDocument, Begrip, Werkgebied } from "./types";
import { ACTIVITEITEN } from "./jasStartactiviteiten";
import { aanleidingLabel, doelLabels, eigenToelichting, typologieLabel } from "./startactiviteiten";
import { ANALYSEOPDRACHT_VELDEN, ROL_LABEL, STATUS_LABEL, dossierRegelingen, praktijkvoorbeeldenVan } from "./werkgebied";
import { zonderRand } from "./rand";

const regels = (...xs: (string | false | null | undefined)[]) => xs.filter((x): x is string => typeof x === "string").join("\n");
const blok = (titel: string, tekst: string) => (tekst.trim() ? `**${titel}**\n\n${tekst.trim()}\n` : "");

/** Startactiviteiten a–c (Leidraad §2.2): aanleiding, context en doel met hun codes, de projecttypologie en de gekozen
 *  activiteiten. Leeg als er niets van is. */
function startactiviteitenAlsMarkdown(wg: Werkgebied): string {
  const naast = (code: string, tekst: string) => [code, tekst].filter(Boolean).join("\n\n");
  const aanleiding = aanleidingLabel(wg.aanleiding_code || undefined);
  const doelLijst = doelLabels(wg.doel_codes);
  const doelen = doelLijst.map((d) => `- ${d}`).join("\n");
  const gekozen = (wg.activiteiten?.gekozen ?? []).map((c) => {
    const a = ACTIVITEITEN.find((x) => x.code === c);
    const reden = wg.activiteiten?.redenen[c];
    return `- ${a ? `${a.code} ${a.label}` : c}${reden ? ` (${reden})` : ""}`;
  }).join("\n");
  const delen = [
    blok("Aanleiding", naast(aanleiding, eigenToelichting(wg.aanleiding, aanleiding ? [aanleiding] : []))),
    blok("Context", wg.context ?? ""),
    blok("Doel", naast(doelen, eigenToelichting(wg.doel, doelLijst))),
    blok("Projecttypologie", typologieLabel(wg.typologie)),
    blok("Activiteiten", gekozen),
  ].filter(Boolean);
  return delen.length ? regels("## Startactiviteiten", "", ...delen) : "";
}

/** Het dossier van een werkgebied in de volgorde van de methode: de startactiviteiten, dan de analyseopdracht
 *  (activiteit 1) met het zoekbereik en de deelvragen. Elk gegeven één keer. */
export function dossierAlsMarkdown(wg: Werkgebied, selectie?: BronselectieOverzicht): string {
  const stand = new Map((selectie?.deelvragen ?? []).map((d) => [d.id, d]));
  const deelvragen = (wg.deelvragen ?? []).filter((d) => d.status === "actief");
  return regels(
    `# ${wg.naam}`, "",
    `Status: ${STATUS_LABEL[wg.status]}${wg.peildatum ? ` · peildatum ${wg.peildatum}` : ""}`, "",
    startactiviteitenAlsMarkdown(wg), "",
    "## Analyseopdracht", "",
    ...ANALYSEOPDRACHT_VELDEN.map(({ veld, label }) => {
      const voorbeelden = veld === "praktijkvoorbeeld" ? praktijkvoorbeeldenVan(wg) : [];
      // G7: meer praktijkvoorbeelden als genummerde lijst (kopieertekst: geen tabel), van gangbaar naar zeldzaam.
      return voorbeelden.length > 1
        ? blok("Praktijkvoorbeelden", voorbeelden.map((t, i) => `${i + 1}. ${t}${i === 0 ? " (meest gangbaar)" : ""}`).join("\n"))
        : blok(label, wg[veld] ?? "");
    }),
    regelingenAlsMarkdown(wg),
    deelvragen.length ? `**Deelvragen**\n\n${deelvragen.map((d, i) => {
      const s = stand.get(d.id);
      return `${i + 1}. ${d.vraag}${s ? ` (${VOORTGANG_LABEL[s.status].toLowerCase()})` : ""}`;
    }).join("\n")}\n` : "",
  ).replace(/\n{3,}/g, "\n\n").trim() + "\n";
}

/** De regelingen van het dossier, zoals de kaart ze toont (`dossierRegelingen`): het zoekbereik en de regelingen uit de
 *  bronselectie. */
function regelingenAlsMarkdown(wg: Werkgebied): string {
  const rijen = dossierRegelingen(wg);
  if (!rijen.length) return "";
  const alleenSelectie = rijen.every((r) => r.herkomst === "bronselectie");
  const lijst = rijen.map((r) => `- ${r.label}${r.herkomst === "bronselectie" && !alleenSelectie ? " (alleen in de bronselectie)" : ""}`);
  return `**Regelingen**\n\n${lijst.join("\n")}\n${alleenSelectie ? "\nDe regelingen van de bronselectie; er is nog geen zoekbereik vastgelegd.\n" : ""}`;
}

/** Eén deelvraag met haar stand, bronnen per rol en open voorstellen. */
export function deelvraagAlsMarkdown(d: DeelvraagSelectie, titel = `Deelvraag ${d.nr}`): string {
  const bronnen = (rol: "analyseren" | "context") => d.bronnen.filter((b) => b.rol === rol);
  const open = d.kandidaten.filter((k) => k.stand === "voorgesteld");
  return regels(
    `## ${titel}`, "", d.vraag, "",
    `Stand: ${VOORTGANG_LABEL[d.status]}`, "",
    ...(["analyseren", "context"] as const).map((rol) => bronnen(rol).length
      ? `**${ROL_LABEL[rol]}**\n\n${bronnen(rol).map((b) => `- ${b.label || b.bron_iri}`).join("\n")}\n` : ""),
    open.length ? `**Ter beoordeling**\n\n${open.map((k) => `- ${k.label || k.bron_iri}${
      [...k.zoekvragen.map(zoekvraagZin), ...k.bewijs_soorten.map((s) => BEWIJS_LABEL[s])].length
        ? ` (${[...k.zoekvragen.map(zoekvraagZin), ...k.bewijs_soorten.map((s) => BEWIJS_LABEL[s])].join(", ")})` : ""}`).join("\n")}\n` : "",
    d.open_punten.length ? `**Onderzoekspunten**\n\n${d.open_punten.map((p) => `- ${p.tekst}`).join("\n")}\n` : "",
  ).replace(/\n{3,}/g, "\n\n").trim() + "\n";
}

/** De bronselectie per deelvraag: per deelvraag haar bronnen en voorstellen. */
export function bronselectieAlsMarkdown(o: BronselectieOverzicht): string {
  const kop = `# Bronselectie – ${o.naam}`;
  const delen = o.deelvragen.map((d) => deelvraagAlsMarkdown(d, o.modus === "analysevraag" ? "Analysevraag" : `Deelvraag ${d.nr}`));
  const niet = o.deelvragen.flatMap((d) => d.kandidaten.filter((k) => k.stand === "uitgesloten").map((k) => `- ${k.label || k.bron_iri} (${STAND_LABEL[k.stand]}, deelvraag ${d.nr})`));
  return [kop, ...delen, niet.length ? `## Uitgesloten\n\n${niet.join("\n")}\n` : ""].filter(Boolean).join("\n").trim() + "\n";
}

/** Eén begrip: termen, definitie met haar aard, uitleg, toelichting en voorbeelden. */
export function begripAlsMarkdown(b: Pick<Begrip, "inhoud">): string {
  const i = b.inhoud;
  const aard = i.definitie ? definitieAard(i).titel : "";
  return regels(
    `# ${i.naam}`, "",
    i.alternatieve_termen.length ? `Ook: ${i.alternatieve_termen.join(", ")}\n` : "",
    i.definitie ? `**Definitie**\n\n${i.definitie}${aard ? `\n\n_${aard}_` : ""}\n` : "",
    blok("Uitleg", i.uitleg), blok("Toelichting", i.context),
    i.voorbeelden.length ? `**Voorbeelden**\n\n${i.voorbeelden.map((v) => `- ${v.tekst} (${OORDEEL_LABEL[v.oordeel]})${v.toelichting ? ` – ${v.toelichting}` : ""}`).join("\n")}\n` : "",
  ).replace(/\n{3,}/g, "\n\n").trim() + "\n";
}

const LIFECYCLE: Record<string, string> = {
  voorgesteld: "voorstel van Lex", human_approved: "akkoord", edited: "door de jurist aangepast", rejected: "verworpen",
  published: "gepubliceerd", reused: "hergebruikt", vervangen: "vervangen door een nieuwe ronde",
};

/** Een annotatie: de markeringen per JAS-klasse (in de volgorde van de tabel) met hun fragment en stand. Verworpen
 *  markeringen gaan niet mee: ze zijn er niet. */
export function annotatieAlsMarkdown(doc: AnnotatieDocument, titel: string): string {
  const per = new Map<string, AnnotatieDocument["elementen"]>();
  for (const el of doc.elementen.filter((e) => e.lifecycle !== "rejected" && !e.verouderd)) {
    per.set(el.klasse, [...(per.get(el.klasse) ?? []), el]);
  }
  const klassen = [...per.keys()].sort((a, b) => jasVolgorde(a) - jasVolgorde(b));
  return [`# ${titel}`, "", ...klassen.map((k) => `## ${klasseLabel(k)}\n\n${per.get(k)!.map((el) =>
    `- “${el.tekst}”${el.lid ? ` (lid ${el.lid})` : ""} – ${LIFECYCLE[el.lifecycle] ?? el.lifecycle}${el.toelichting ? `: ${el.toelichting}` : ""}`).join("\n")}\n`)]
    .join("\n").trim() + "\n";
}

/** Alle begrippen van een werkgebied, na elkaar. */
export function begrippenAlsMarkdown(naam: string, begrippen: Pick<Begrip, "inhoud">[]): string {
  return [`# Begrippen – ${naam}`, "", ...begrippen.map((b) => begripAlsMarkdown(b).replace(/^# /, "## "))].join("\n").trim() + "\n";
}

/** Een bestandsnaam uit een titel: kleine letters, streepjes, zonder tekens die een bestandssysteem weigert. Met datum en
 *  tijd, zodat elke download een eigen bestand is; dezelfde vorm als de exports van de api (`app/bestandsnaam.py`). */
/** De eerste kop (`# …`) van een Markdown-tekst, of leeg. Een download heet naar zijn eigen kop: die noemt ook het
 *  werkgebied, terwijl de titel van een artefact dat bewust niet doet (`artefactKop` in `lib/artefact.ts`). */
export function kopVan(tekst: string): string {
  return /^# +([^ ].*|)$/m.exec(tekst)?.[1].trim() ?? "";
}

export function bestandsnaam(titel: string, extensie = "md", nu = new Date()): string {
  const stam = zonderRand(titel.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase()
    .replace(/[^a-z0-9]+/g, "-"), "-").slice(0, 80) || "artefact";
  const twee = (n: number) => String(n).padStart(2, "0");
  const dag = `${nu.getFullYear()}${twee(nu.getMonth() + 1)}${twee(nu.getDate())}`;
  return `${stam}-${dag}-${twee(nu.getHours())}${twee(nu.getMinutes())}${twee(nu.getSeconds())}.${extensie}`;
}

/** De voorstellen van Lex per term, voor een oude versie van het artefact: wat er toen lag, zonder de passages. */
export function voorstellenAlsMarkdown(titel: string, termen: readonly { naam: string; passages: number; open: readonly unknown[] }[]): string {
  const regels = [`# ${titel}`, ""];
  if (!termen.length) regels.push("Geen voorstellen.");
  for (const t of termen)
    regels.push(`- ${t.naam} (${aantal(t.passages, "passage", "passages")}${t.open.length ? ", te beoordelen" : ", beoordeeld"})`);
  return `${regels.join("\n")}\n`;
}
