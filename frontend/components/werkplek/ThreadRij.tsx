"use client";

// Eén beurt in de thread van de werkplek.
//
// Dit stond als één grote `items.map` in `WerkplekClient`. Tijdens het streamen rendert dat
// component elk frame opnieuw, en daarmee élke beurt in het gesprek – ook de tachtig die al lang
// klaar zijn. Als eigen `memo`-component rendert alleen de rij waarvan iets veranderde: de beurt
// die binnenstroomt. Dat werkt alleen als de props stabiel zijn, dus de handelingen komen binnen als
// één `acties`-object dat `WerkplekClient` één keer maakt (zie `useThreadActies` daar), en per rij
// alleen het eigen document en de eigen vlaggen – niet de hele `docs`-map.

import { memo, useId, useMemo, useState } from "react";

import { GraafIcoon } from "@/components/graaf/GraafIcoon";
import { Antwoord } from "@/components/antwoord/Antwoord";
import { BepalingChips } from "@/components/antwoord/BepalingChip";
import { BerichtRunContext, BerichtSamenhangContext, type BerichtSamenhang } from "@/components/werkplek/ContextPaneel";
import { Vindplaats } from "@/components/antwoord/Vindplaats";
import { controleSpreekt } from "@/lib/antwoord";
import { Button } from "@/components/ui/Button";
import { ButtonRow } from "@/components/ui/ButtonRow";
import { ChevronOmlaag, Cirkel, Waarschuwing } from "@/components/ui/Icoon";
import { HergebruikMelding } from "@/components/werkplek/HergebruikMelding";
import { Denkt } from "@/components/ui/Denkt";
import { Melding } from "@/components/ui/Melding";
import { PaneelChip, chipSub } from "@/components/ui/PaneelChip";
import { KeuzeKaart } from "@/components/werkplek/KeuzeKaart";
import { OpenPuntKeuzeKaart } from "@/components/werkplek/OpenPuntKeuzeKaart";
import { Markdown, StreamendeTekst } from "@/components/werkplek/Markdown";
import { ReeksBlok } from "@/components/werkplek/ReeksBlok";
import { CommandoOverzicht } from "@/components/werkplek/CommandoOverzicht";
import { DelegatieBlok } from "@/components/werkplek/DelegatieBlok";
import { VragenKaart } from "@/components/werkplek/VragenKaart";
import {
  doelVanKandidaat, kandidaatLabel, kandidaatPrompt,
} from "@/lib/annotatie";
import type { NodeDoel } from "@/lib/annotatieNode";
import { aantal } from "@/lib/aantal";
import { denkKop } from "@/lib/denkproces";
import { ARTEFACT_SOORT_LABEL, artefactKop, isTeOpenen, type Artefact } from "@/lib/artefact";
import { doelenVanKandidaten, reeksPrompt } from "@/lib/reeks";
import { EIGEN_DOCUMENTEN, KENNISBANK, kaartenVan, normaliseerBronnen, zonderKaarten } from "@/lib/bronnen";
import { DocumentVindplaats } from "@/components/antwoord/DocumentVindplaats";
import { lijstAantal, lijstAlsMarkdown, type Lijst } from "@/lib/lijst";
import { overzichtAlsMarkdown, telling } from "@/lib/overzicht";
import { beurtSamenvatting } from "@/lib/waarom";
import { KOPIEER_MISLUKT, KOPIEER_MISLUKT_KORT, useKopieer } from "@/lib/kopieer";
import type { ThreadItem } from "@/lib/threadItem";
import { ANNOTEER_PROMPT, PLAFOND, bepalingen, deelgesprekken, regiePrompt, type BevestigingKeuze } from "@/lib/werkgebiedAnnoteren";
import { MEEDENK_PROMPT } from "@/lib/begripVoorstellen";
import type { VragenGroep } from "@/lib/vraagkaart";
import type {
  AgentGrounding, AgentKandidaat, Bron, Overzicht,
  BeurtUitkomst,
} from "@/lib/types";

import type { BeurtVerzoek } from "@/lib/beurtVerzoek";
import { splitsAfgelezen } from "@/lib/documenten";

/** Wat een rij kan laten gebeuren. Eén stabiel object per venster, zodat `memo` iets oplevert. */
export interface ThreadActies {
  /** Een nieuwe beurt (`lib/beurtVerzoek.ts`): alleen wat erin staat gaat mee. */
  verstuur: (verzoek: BeurtVerzoek) => void;
  openArtefact: (slug: string, doel?: NodeDoel) => void;
  /** Een artefact dat geen annotatie is (begripsvoorstellen) in het artefactpaneel openen. */
  openArtefactVan: (artefact: Artefact) => void;
  /** De samenhang van een bron onder een antwoord in de graaf; `extra` zijn de andere genoemde
   *  artikelen, of de andere delen van een overzicht. `graaf`: met welk bereik hij opent en wat de
   *  nadruk krijgt (een overzicht: de hele kennisgraaf, met alles uit het overzicht). */
  /** Eén lid uit een reeksblok openen, met bladeren door de rest van de reeks. */
  openReeksLid: (runId: string, doel: NodeDoel) => void;
  stop: () => void;
  /** *Annuleren* bij een voorstel van Lex: niets starten, en dat vastleggen in het gesprek. */
  annuleer: () => void;
  /** Het overzicht van een antwoord naast het gesprek openen. */
  openOverzicht: (overzicht: Overzicht) => void;
  /** De lijst van een lijstcommando naast het gesprek openen. */
  openLijst: (lijst: Lijst) => void;
  /** "Een vraag stellen ›": de weggeklikte vraag onderaan weer openen (activiteit 1). */
  openVraag: () => void;
  /** Een ander gesprek openen: het deelgesprek van een subagent of regie. */
  openGesprek: (id: string) => void;
  /** Tekst in het invoerveld zetten, zonder te versturen: een commando uit het overzicht van `/help`. */
  vulIn: (tekst: string) => void;
}

interface Props {
  item: ThreadItem;
  /** Is dit de beurt die nu binnenstroomt? Die krijgt platte tekst tot hij klaar is. */
  streamt: boolean;
  /** Er loopt een beurt (ergens in dit gesprek). */
  bezig: boolean;
  geblokkeerd: boolean;
  demo: boolean;
  /** Een reeksblok: loopt déze reeks nu? */
  loopt: boolean;
  /** Het eerste item van een reeks vragen (activiteit 1): de Vragen-kaart die het draagt. */
  vragen?: VragenGroep;
  /** Krijgt deze Vragen-kaart *Een vraag stellen ›*? Alleen de kaart van de weggeklikte open vraag (`teHeropenen`). */
  vraagTeOpenen?: boolean;
  /** Een voorstel van Lex met een bevestiging: al beantwoord (gestart of geannuleerd)? Dan geen knoppen. */
  keuze?: BevestigingKeuze;
  /** Het gesprek van deze thread: de stand van zijn delegaties staat bij de api per gesprek. */
  gesprekId?: string | null;
  acties: ThreadActies;
}

export const ThreadRij = memo(function ThreadRij(p: Props) {
  const { item } = p;
  if (p.vragen) return <VragenRij {...p} vragen={p.vragen} />;
  switch (item.type) {
    case "user": return item.doorgegeven ? <DoorgegevenRij item={item} doorgegeven={item.doorgegeven} /> : <UserRij item={item} />;
    case "antwoord": return <AntwoordRij {...p} item={item} />;
    case "kandidaten": return <KandidatenRij {...p} item={item} />;
    case "reeks": return <ReeksRij {...p} item={item} />;
    // Het overzicht van `/help`: een bericht van de werkplek zelf, geen beurt van Lex.
    case "hulp": return <LexRij naam="Werkplek · geen beurt"><CommandoOverzicht groepen={item.groepen} onKies={p.acties.vulIn} /></LexRij>;
    case "artefact": return <ArtefactRij {...p} item={item} />;
    default: return <AnnotatieRij {...p} item={item} />;
  }
}, zelfdeRij);

type ItemVan<T extends ThreadItem["type"]> = Extract<ThreadItem, { type: T }>;
type RijProps<T extends ThreadItem["type"]> = Omit<Props, "item"> & { item: ItemVan<T> };

function VragenRij({ item, demo, gesprekId, streamt, acties, vragen, vraagTeOpenen }: Props & { vragen: VragenGroep }) {
  return (
      <LexRij>
        {vragen.tekst && <div className="mb-2"><Markdown tekst={vragen.tekst} /></div>}
        {/* De vraag van een subagent (ADR-016 §A4): wat de subagents deden, boven de vraag. */}
        {(item.type === "antwoord" || item.type === "artefact") && item.delegatie && !demo && (
          <div className="mb-2"><DelegatieBlok weergave={item.delegatie} gesprekId={gesprekId} loopt={streamt}
            onOpenGesprek={acties.openGesprek} /></div>
        )}
        <VragenKaart groep={vragen} kanOpenen={!!vraagTeOpenen} onOpen={acties.openVraag} />
    </LexRij>
  );
}

function DoorgegevenRij({ item, doorgegeven }: { item: ItemVan<"user">; doorgegeven: NonNullable<ItemVan<"user">["doorgegeven"]> }) {
  return (
    // Wat de code in een deelgesprek doorgaf (B5): geen bubbel van de jurist, maar een blok van Lex met wat het is.
    <div className="flex animate-rise gap-3" data-doorgegeven={doorgegeven}>
      <LexAvatar />
      <div className="min-w-0 flex-1 text-sm text-ink">
        <p className="mb-1 text-xs font-medium text-muted">
          Lex · {doorgegeven === "opdracht" ? "Opdracht aan de subagent" : "Antwoorden van de jurist, doorgegeven"}
        </p>
        <div className="whitespace-pre-wrap break-words rounded-kaart border border-line bg-surface px-4 py-2.5 text-sm text-ink">
          {item.tekst}
        </div>
      </div>
    </div>
  );
}

function UserRij({ item }: { item: ItemVan<"user"> }) {
  return (
    <div className="flex animate-rise flex-col items-end gap-1">
      {item.over && (
        <span className="max-w-[85%] truncate rounded-full bg-surface px-2.5 py-0.5 text-2xs text-muted">
          bij {item.over}
        </span>
      )}
      <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-bubbel bg-lint/10 px-4 py-2.5 text-sm text-ink">
        {item.tekst}
      </div>
      {item.nietVerstuurd && (
        <span className="max-w-[85%] text-right text-2xs text-muted">
          Niet verstuurd: er liep al een vraag in dit gesprek. Je vraag staat weer in het invoerveld.
        </span>
      )}
    </div>
  );
}

function AntwoordRij({ item, streamt, bezig, geblokkeerd, demo, keuze, gesprekId, acties }: RijProps<"antwoord">) {
  // De kaarten onder een antwoord (ontdubbelen PR 2): per bepaling één, en de samenhang van het bericht voor elke ingang
  // erin (kaart, vindplaats, citatie). De bronnenlijst laat weg wat een kaart heeft.
  const kaarten = useMemo(() => kaartenVan(item), [item]);
  const bericht = useMemo<BerichtSamenhang | null>(() => (kaarten.doelen.length
    // Het afgelegde pad (X3a) gaat mee: de graaf markeert zijn knopen.
    ? { doelen: kaarten.doelen, graaf: { keten: true, ...(item.pad ? { pad: item.pad.knopen } : {}) } } : null),
  [kaarten, item.pad]);
  // Het bewaarde bericht (gesprek + run), voor wat een blok bij zijn bericht bewaart (C7). Niet in een demo.
  const runId = item.runId;
  const runBericht = useMemo(() => (gesprekId && runId && !demo ? { gesprek_id: gesprekId, run_id: runId } : null),
    [gesprekId, runId, demo]);
  const restBronnen = useMemo(() => (item.bronnen ? zonderKaarten(item.bronnen, kaarten.bepalingen) : []), [item, kaarten]);
  return (
    <BerichtSamenhangContext.Provider value={bericht}>
    <LexRij denk={item.denk} denkt={streamt}>
        {item.delegatie && !demo && (
          <DelegatieBlok weergave={item.delegatie} gesprekId={gesprekId} loopt={streamt} onOpenGesprek={acties.openGesprek} />
        )}
        <AntwoordInhoud item={item} streamt={streamt} runBericht={runBericht} />
        {/* Wat het antwoord aanwijst, naast het gesprek te openen met wat de graaf er verder over weet (ADR-008). */}
        {!demo && <BepalingChips bepalingen={kaarten.bepalingen} />}
        <BeurtUitkomstBlok uitkomst={item.uitkomst} />
        {/* Het overzicht uit de graaf staat naast het gesprek: hier de samenvatting en een kaartje. */}
        {item.overzicht && item.overzicht.regelingen.length > 0 && !demo && (
          <div className="mt-3"><OverzichtKaartje overzicht={item.overzicht} onOpen={() => acties.openOverzicht(item.overzicht!)} /></div>
        )}
        {/* Een lijstcommando: de lijst staat naast het gesprek, hier het kaartje (`LijstPaneel`). */}
        {item.lijst && !demo && (
          <div className="mt-3"><LijstKaartje lijst={item.lijst} onOpen={() => acties.openLijst(item.lijst!)} /></div>
        )}
        {/* De open punten die Lex voorlegt: je kiest hier, met dezelfde rij als op de regelkaart (fase 4a). */}
        {item.keuzekaart && !demo && <OpenPuntKeuzeKaart kaart={item.keuzekaart} />}
        {/* Bij een overzicht linkt het paneel elke vindplaats: een bronnenlijst van 40–90 regels ernaast
            zegt niets nieuws. De bronnen blijven in het bericht (herkomst, eval). */}
        {!item.overzicht && !item.antwoord?.doelen.length && restBronnen.length > 0 && <Bronnen bronnen={restBronnen} />}
        {item.bevestiging && !demo && (
          <BevestigingBlok bevestiging={item.bevestiging} keuze={keuze} bezig={bezig} geblokkeerd={geblokkeerd} acties={acties} />
        )}
        {/* Een antwoord met alleen afgeleide duiding of tekst van de code (een leemte) heeft niets van het model te controleren. */}
        {item.tekst && toonBrongetrouwheid(item) && <Brongetrouwheid grounding={item.grounding!} />}
        {item.tekst && <KopieerKnop tekst={kopieerTekst(item)} />}
    </LexRij>
    </BerichtSamenhangContext.Provider>
  );
}

/** Het antwoord zelf: het sjabloon, of de tekst (live of bewaard), of de stippen zolang er nog niets is. */
function AntwoordInhoud({ item, streamt, runBericht }: {
  item: ItemVan<"antwoord">; streamt: boolean; runBericht: { gesprek_id: string; run_id: string } | null;
}) {
  if (item.antwoord) {
    return (
      <BerichtRunContext.Provider value={runBericht}>
      <Antwoord antwoord={item.antwoord} bronnen={item.bronnen} nietLetterlijk={item.grounding?.niet_letterlijk}
        interpretatie={item.grounding?.interpretatie} />
      </BerichtRunContext.Provider>
    );
  }
  if (item.tekst) {
    // De afgekeurde citaten worden in de tekst zelf aangewezen; het blok eronder blijft staan voor wat níét in de
    // weergave terug te vinden was.
    return streamt ? <StreamendeTekst tekst={item.tekst} />
      : <Markdown tekst={item.tekst} nietLetterlijk={item.grounding?.niet_letterlijk} bronnen={item.bronnen} />;
  }
  return item.denk || item.overzicht || !streamt ? null : <Denkt />;
}

/** Een antwoord uit code (`door: "code"`) of met alleen afgeleide duiding of een leemte heeft niets van het model te controleren. */
function toonBrongetrouwheid(item: ItemVan<"antwoord">): boolean {
  return controleSpreekt(item.grounding, item.antwoord);
}

/** Wat de kopieerknop meeneemt: de tekst, met het overzicht of de lijst erbij. */
function kopieerTekst(item: ItemVan<"antwoord">): string {
  if (item.overzicht) return `${item.tekst}\n\n${overzichtAlsMarkdown(item.overzicht)}`;
  return item.lijst ? `${item.tekst}\n\n${lijstAlsMarkdown(item.lijst)}` : item.tekst;
}

function KandidatenRij({ item, bezig, geblokkeerd, demo, acties }: RijProps<"kandidaten">) {
  return (
    <LexRij>
        {item.tekst && <Markdown tekst={item.tekst} />}
        {item.keuze ? (
          <KeuzeKaart
            kandidaten={item.kandidaten}
            keuze={item.keuze}
            uitgeschakeld={bezig || geblokkeerd || demo}
            onKies={(ks) => ks.length === 1
              ? acties.verstuur({ prompt: kandidaatPrompt(ks[0]), doel: doelVanKandidaat(ks[0]) })
              : acties.verstuur({ prompt: reeksPrompt(item.keuze?.ouder ?? "", ks), doelen: doelenVanKandidaten(ks) })}
          />
        ) : (
          <KandidatenKeuze
            kandidaten={item.kandidaten}
            uitgeschakeld={bezig || geblokkeerd}
            onKies={(k) => acties.verstuur({ prompt: kandidaatPrompt(k), doel: doelVanKandidaat(k) })}
          />
        )}
    </LexRij>
  );
}

function ReeksRij({ item, loopt, acties }: RijProps<"reeks">) {
  return (
    <LexRij>
        <BeurtUitkomstBlok uitkomst={item.uitkomst} />
        <ReeksBlok
          reeks={item.reeks}
          loopt={loopt}
          onStop={acties.stop}
          onOpen={(o) => {
            if (o.annotatie_doel) acties.openReeksLid(item.reeks.runId, o.annotatie_doel);
          }}
          spoor={(o, actief) => o.denk && <DenkProces tekst={o.denk} actief={actief} />}
        />
        {/* De samenvatting van een werkgebied-run komt ná de bepalingen. */}
        {item.tekst && <div className="mt-3"><Markdown tekst={item.tekst} /></div>}
    </LexRij>
  );
}

function ArtefactRij({ item, bezig, geblokkeerd, demo, keuze, gesprekId, streamt, acties }: RijProps<"artefact">) {
  return (
    // Een ander artefact (begripsvoorstellen): dezelfde vorm als een annotatie – naam, wat Lex erover
    // zegt en de chip naar het paneel; het denkproces bovenaan, zoals bij elke beurt.
    <LexRij denk={item.denk}>
        {item.tekst && <div className="mb-3"><Markdown tekst={item.tekst} /></div>}
        <ArtefactChip artefact={item.artefact} onOpen={() => acties.openArtefactVan(item.artefact)} />
        {item.delegatie && !demo && (
          <DelegatieBlok weergave={item.delegatie} gesprekId={gesprekId} loopt={streamt} onOpenGesprek={acties.openGesprek} />
        )}
        {/* De bundel van een regie draagt de knop voor de volgende fase (graph-qa #1521). */}
        {item.bevestiging && !demo && (
          <BevestigingBlok bevestiging={item.bevestiging} keuze={keuze} bezig={bezig} geblokkeerd={geblokkeerd} acties={acties} />
        )}
    </LexRij>
  );
}

function AnnotatieRij({ item, bezig, geblokkeerd, demo, acties }: RijProps<"annotatie">) {
  return (
    // Een annotatie is ook een beurt van Lex: zijn naam, wat hij erover zegt (hoogstens vier zinnen,
    // door graph-qa uit de data opgebouwd) en de kaart naar het artefact. Het denkproces staat bovenaan, net als bij
    // een antwoord: één plek en één label voor elke beurt (besluit gebruiker 15 nov 2026).
    <LexRij denk={item.denk}>
        {item.tekst && <div className="mb-3" data-testid="annotatie-samenvatting"><Markdown tekst={item.tekst} /></div>}
        <AnnotatieChip
          titel={item.titel}
          onOpen={() => acties.openArtefact(item.slug, item.annotatie_doel)}
        />
        {(() => {
          // De meting van deze ronde: wat er uitkwam, wat zonder zinsontleding ging en hoe lang het
          // duurde. Uit het bericht zelf.
          const samenvatting = beurtSamenvatting(item.meting);
          return samenvatting && <p className="mt-1 px-1 text-xs text-muted" data-testid="beurtsamenvatting">Laatste ronde van Lex: {samenvatting}</p>;
        })()}
        {(() => {
          // Alleen op een gedeelde laag, dus met een bronnode.
          const opnieuwDoel = item.annotatie_doel ? {
            bwbId: item.annotatie_doel.bwb_id || "", bron_iri: item.annotatie_doel.bron_iri,
          } : undefined;
          if (!item.hergebruik && !opnieuwDoel) return null;
          return (
            <HergebruikMelding
              hergebruik={item.hergebruik}
              uitgeschakeld={bezig || geblokkeerd || demo}
              onOpnieuw={opnieuwDoel ? () => acties.verstuur({
                prompt: `Annoteer ${item.annotatie_doel?.label || "deze bepaling"} opnieuw`,
                doel: opnieuwDoel, hergebruik: "opnieuw",
              }) : undefined}
            />
          );
        })()}
    </LexRij>
  );
}

/** De `memo`-vergelijking: alles op identiteit, behalve de Vragen-kaart – die wordt elke render opnieuw
 *  gegroepeerd (`groepeerVragen`) en telt als gelijk zolang de inhoud gelijk is. */
function zelfdeRij(a: Props, b: Props): boolean {
  const sleutels = Object.keys(b) as (keyof Props)[];
  if (Object.keys(a).length !== sleutels.length) return false;
  return sleutels.every((k) => k === "vragen" ? JSON.stringify(a.vragen) === JSON.stringify(b.vragen) : a[k] === b[k]);
}

/** Het kaartje van een lijst (`/regelingen`, …): dezelfde chip voor elke lijst, de rijen staan naast het gesprek. */
function LijstKaartje({ lijst, onOpen }: { lijst: Lijst; onOpen: () => void }) {
  return (
    <PaneelChip titel={`Bekijk de ${lijstAantal(lijst)}`} icoon={LIJSTICOON} onClick={onOpen} data-testid="lijst-kaartje"
      data-lijst-kaartje={lijst.soort} sub={lijst.titel} />
  );
}

const LIJSTICOON = (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01" />
  </svg>
);

/** Het kaartje van een overzicht, in de vorm van de artefactchip: de inhoud staat naast het gesprek. */
function OverzichtKaartje({ overzicht, onOpen }: { overzicht: Overzicht; onOpen: () => void }) {
  const t = telling(overzicht);
  const n = t.bepalingen + t.ookGenoemd;
  return (
    <PaneelChip titel={`Overzicht: ${overzicht.gevraagd}`} icoon={<GraafIcoon />} onClick={onOpen} data-testid="overzicht-kaartje"
      sub={`${aantal(t.regelingen, "regeling", "regelingen")} · ${aantal(n, "bepaling", "bepalingen")}`} />
  );
}

const ARTEFACTICOON = (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="6" cy="6" r="3" /><circle cx="18" cy="18" r="3" /><circle cx="18" cy="6" r="3" />
    <path d="M9 6h6M18 9v6M8.2 8.2l7.6 7.6" />
  </svg>
);

const ANNOTATIEICOON = (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
    <path d="M14 2v6h6M9 13l2 2 4-4" />
  </svg>
);

/** De chip van een artefact dat geen annotatie is. Afleidingsregels zijn gereserveerd: de kaart staat
 *  er, maar opent nog niets – en zegt dat, in plaats van een knop die niets doet. */
function ArtefactChip({ artefact, onOpen }: { artefact: Artefact; onOpen: () => void }) {
  const { soort, titel } = artefactKop(artefact);
  if (!isTeOpenen(artefact)) {
    return <PaneelChip titel={titel} data-artefact-soort={artefact.soort}
      sub={`${soort ? `${soort} · nog niet te openen` : "Nog niet te openen"} in de werkplek`} />;
  }
  return <PaneelChip titel={titel} icoon={ARTEFACTICOON} onClick={onOpen} data-artefact-soort={artefact.soort}
    sub={chipSub(soort, artefact.soort === "werkgebied" ? "bekijken" : "beoordelen")} />;
}

/** Compacte kaart in de chatstroom die naar het annotatie-artefact leidt (opent het slide-in paneel). */
function AnnotatieChip({ titel, onOpen }: {
  /** Het label uit het bericht zelf (de titel van het artefact). */
  titel?: string;
  onOpen: () => void;
}) {
  return <PaneelChip titel={titel || "Annotatie"} icoon={ANNOTATIEICOON} onClick={onOpen} data-tour="chip"
    sub={chipSub(ARTEFACT_SOORT_LABEL.annotatie, "beoordelen")} />;
}

/** De keuzelijst bij een onderwerp-vraag: welke bepaling gaat de werkvoorraad in?
 *
 *  Eén klik = één annotatie-opdracht. Bewust géén multi-select met "annoteer alle vijf": elke
 *  annotatie is een eigen document met een eigen review, en vijf tegelijk starten maakt de
 *  reviewlast onzichtbaar op het moment dat je hem aangaat.
 */
function KandidatenKeuze({
  kandidaten,
  uitgeschakeld,
  onKies,
}: {
  kandidaten: AgentKandidaat[];
  /** Er loopt al een beurt, of het tokenbudget is op. De keuzes blijven zichtbaar – wat de agent
   *  voorstelde hoort leesbaar te blijven – maar zijn dan niet aan te klikken. */
  uitgeschakeld: boolean;
  onKies: (k: AgentKandidaat) => void;
}) {
  return (
    <ul className="mt-2 flex flex-col gap-2">
      {kandidaten.map((k) => (
        <li key={`${k.bwbId}|${k.artikel}|${k.lid ?? ""}`}>
          <PaneelChip titel={kandidaatLabel(k)} sub={k.fragment || undefined} subRegels={2}
            uitgeschakeld={uitgeschakeld} onClick={() => onKies(k)} />
        </li>
      ))}
    </ul>
  );
}

/** Een voorstel dat Lex niet zonder akkoord start: de knop die het start en *Annuleren*, of wat er gekozen is. Eén blok voor
 *  een gewoon antwoord en een artefact (de bundel van een regie met de knop voor de volgende fase). */
function BevestigingBlok({ bevestiging, keuze, bezig, geblokkeerd, acties }: {
  bevestiging: import("@/lib/types").Bevestiging;
  keuze?: BevestigingKeuze;
  bezig: boolean;
  geblokkeerd: boolean;
  acties: ThreadActies;
}) {
  if (bevestiging.aantal <= 0) return null;
  return (
    <>
      {/* Lex begint niet zonder akkoord: het voorstel noemt aantal en kosten, de knop start. */}
      {keuze && (
        <p className="mt-3 text-xs text-muted" data-bevestiging-keuze={keuze}>
          {keuze === "geannuleerd" ? "Geannuleerd: Lex is niet begonnen." : "Gestart."}
        </p>
      )}
      {!keuze && (
        <ButtonRow align="start" className="mt-3">
        {bevestiging.soort === "regie" && bevestiging.plan_id && bevestiging.opdracht ? (
          <Button size="sm" className="w-full sm:w-auto" disabled={bezig || geblokkeerd}
            data-bevestiging={bevestiging.aantal}
            onClick={() => acties.verstuur({ prompt: regiePrompt(bevestiging.opdracht!, bevestiging.volgorde), regie:
              { werkgebiedId: bevestiging.werkgebied_id, opdracht: bevestiging.opdracht!,
                planId: bevestiging.plan_id!, ...(bevestiging.volgorde ? { volgorde: true } : {}) } })}>
            Start de regie ({deelgesprekken(bevestiging.aantal)})
          </Button>
        ) : bevestiging.soort === "begrippen_verdiepen" ? (
          <Button size="sm" className="w-full sm:w-auto" disabled={bezig || geblokkeerd}
            data-bevestiging={bevestiging.aantal}
            onClick={() => acties.verstuur({ prompt: MEEDENK_PROMPT, annoteren:
              { werkgebiedId: bevestiging.werkgebied_id, bevestigd: bevestiging.aantal,
                modus: "begrippen_verdiepen",
                ...(bevestiging.werkvoorraad_id ? { werkvoorraadId: bevestiging.werkvoorraad_id } : {}) } })}>
            Laat Lex meedenken ({bevestiging.aantal})
          </Button>
        ) : (
          <Button size="sm" className="w-full sm:w-auto" disabled={bezig || geblokkeerd}
            data-bevestiging={bevestiging.aantal}
            onClick={() => acties.verstuur({ prompt: ANNOTEER_PROMPT, annoteren:
              { werkgebiedId: bevestiging.werkgebied_id, bevestigd: bevestiging.aantal,
                ...(bevestiging.bereik ? { bereik: bevestiging.bereik } : {}),
                ...(bevestiging.deelvraag_id ? { deelvraagId: bevestiging.deelvraag_id } : {}) } })}>
            Laat Lex annoteren ({bepalingen(Math.min(bevestiging.aantal, PLAFOND))})
          </Button>
        )}
          <Button size="sm" variant="secondary" className="w-full sm:w-auto" disabled={bezig}
            onClick={() => acties.annuleer()}>
            Annuleren
          </Button>
        </ButtonRow>
      )}
    </>
  );
}

/** Klein avatar links van een antwoord van Lex (zelfde icoonstijl als de AnnotatieChip).
 *  Bewust een machine-icoon en geen monogram of gezicht: Lex heeft een naam om over te kunnen
 *  praten, niet om als collega te lezen – zijn voorstellen zijn voorstellen. */
function LexAvatar() {
  return (
    <span
      className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-lint/10 text-lint"
      aria-hidden
    >
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 8V4H8" />
        <rect width="16" height="12" x="4" y="8" rx="2" />
        <path d="M2 14h2M20 14h2M15 13v2M9 13v2" />
      </svg>
    </span>
  );
}

/** Kopieert de letterlijke antwoordtekst; toont kort "Gekopieerd". Subtiel, hover-onthullend op desktop. */
function KopieerKnop({ tekst }: { tekst: string }) {
  const { stand, kopieer } = useKopieer();
  return (
    <button
      type="button"
      onClick={() => void kopieer(tekst)}
      aria-label="Antwoord kopiëren"
      className="mt-2 inline-flex items-center gap-1.5 rounded px-1.5 py-1 text-xs text-muted transition-opacity hover:text-lint focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-lint lg:opacity-0 lg:group-hover:opacity-100 lg:group-focus-within:opacity-100 coarse:opacity-100"
    >
      {stand === "mislukt" ? (
        <span className="text-fout" title={KOPIEER_MISLUKT}>{KOPIEER_MISLUKT_KORT}</span>
      ) : stand === "gekopieerd" ? (
        <>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
            <path d="M20 6 9 17l-5-5" />
          </svg>
          Gekopieerd
        </>
      ) : (
        <>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
            <rect width="14" height="14" x="8" y="8" rx="2" />
            <path d="M4 16V4a2 2 0 0 1 2-2h10" />
          </svg>
          Kopiëren
        </>
      )}
    </button>
  );
}

/** Een beurt van Lex: avatar, naam en, als er een spoor is, het denkproces bovenaan. Elke soort rij van Lex gebruikt
 *  dit, zodat het denkproces overal op dezelfde plek en met hetzelfde label staat (besluit gebruiker 15 nov 2026). */
function LexRij({ denk, denkt = false, naam = "Lex", children }: {
  denk?: string; denkt?: boolean;
  /** Wie spreekt: Lex, of de werkplek zelf (het overzicht van `/help`). */
  naam?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="group flex animate-rise gap-3">
      <LexAvatar />
      <div className="min-w-0 flex-1 text-sm text-ink">
        <p className="mb-1 text-xs font-medium text-muted">{naam}</p>
        {denk && <DenkProces tekst={denk} actief={denkt} />}
        {children}
      </div>
    </div>
  );
}

/** Het denkproces van een beurt, zoals Claude het toont (besluit gebruiker 28 nov 2026): altijd ingeklapt, ook tijdens de
 *  beurt, dus geen sprong in de lay-out. De kop is één regel: tijdens de beurt de drie puntjes van Lex en de huidige stap
 *  met een zachte glans, na afloop "Denkproces · N stappen". Alleen een klik (of Enter/Spatie) klapt de tijdlijn uit; die tijdlijn zelf – de
 *  stapregels met "·" – blijft zoals hij was. */
function DenkProces({
  tekst,
  actief,
}: {
  tekst: string;
  actief: boolean;
}) {
  const [open, setOpen] = useState(false);
  const blokId = useId();
  const { stappen, laatsteStap } = denkKop(tekst);
  const lopend = actief ? (laatsteStap ?? "Denkt na…") : null;

  return (
    <div data-tour="denkproces" className="mb-2">
      {/* Zolang de beurt loopt staan de drie puntjes van Lex (`Denkt`, ongewijzigd) vóór de kop, ook na de eerste stap;
          ze gaan weg als de beurt klaar is (besluit gebruiker 29 nov 2026). Buiten de knop: de naam van de knop is de stap. */}
      <div className="flex min-w-0 items-center gap-1.5">
      {actief && <Denkt />}
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="inline-flex max-w-full items-center gap-1.5 rounded-knop-xs px-1 text-sm text-muted transition-colors hover:text-ink"
        aria-expanded={open}
        aria-controls={blokId}
        title={lopend ?? undefined}
        data-denkproces={actief ? "lopend" : "klaar"}
      >
        {lopend !== null ? (
          <span className="min-w-0 truncate motion-safe:animate-glans motion-safe:bg-glans motion-safe:[background-size:250%_100%] motion-safe:bg-clip-text motion-safe:text-transparent"
            aria-live="polite">{lopend}</span>
        ) : (
          <span className="min-w-0 truncate">
            <span>Denkproces</span>
            {stappen > 0 && <span> · {aantal(stappen, "stap", "stappen")}</span>}
          </span>
        )}
        {/* De chevron wijst naar rechts (ingeklapt) en draait omlaag bij openen. */}
        <ChevronOmlaag className={`shrink-0 transition-transform ${open ? "" : "-rotate-90"}`} />
      </button>
      </div>
      {open && (
        <div id={blokId} className="mt-1.5 whitespace-pre-wrap rounded-kaart border border-line bg-surface px-3 py-2 text-xs leading-relaxed text-muted [overflow-wrap:anywhere]">
          {tekst}
        </div>
      )}
    </div>
  );
}

// Inklapbare bronnenlijst – standaard dicht met een teller, want de lijst kan lang zijn.
/** Wat de brongetrouwheidstoets van dit antwoord vond – alleen als er iets te melden is.
 *
 *  Bij een schoon resultaat zwijgt dit blok: de bronnenlijst eronder is dan het signaal, en een
 *  groen vinkje bij elk antwoord leert mensen er overheen te kijken. De twee gevallen die er wél
 *  toe doen:
 *
 *  - **onbepaald** – het antwoord noemde geen vindplaats en geen citaat, dus er viel niets te
 *    controleren. Dat is nadrukkelijk niet hetzelfde als "gecontroleerd en juist"; in één bool
 *    vallen die twee samen, en dan laat de UI ze allebei weg.
 *  - **ongegrond** – er staat een verwijzing in die niet uit de graaf kwam, of een citaat dat niet
 *    letterlijk in de opgehaalde tekst staat. Dat is precies waar een jurist op afgaat. */
function Brongetrouwheid({ grounding }: { grounding: AgentGrounding }) {
  if (grounding.niveau === "gegrond" && !grounding.afgekapt) return null;
  const alleSignalen = grounding.onbevestigd ?? [];
  const { afgelezen, onbevestigd } = splitsAfgelezen(alleSignalen);
  const onbepaald = grounding.niveau === "onbepaald" && !grounding.afgekapt && !alleSignalen.length;
  return (
    <div
      data-tour="grounding"
      className={`mt-2 flex items-start gap-2 rounded-kaart border px-3 py-2 text-xs ${
        onbepaald
          ? "border-line bg-surface text-muted"
          : "border-aandacht-geel-rand bg-aandacht-geel-bg text-aandacht-geel-tekst"
      }`}
    >
      <span className="mt-0.5">{onbepaald ? <Cirkel /> : <Waarschuwing />}</span>
      <span className="min-w-0">
        {onbepaald ? (
          grounding.vermeld?.length
            ? `Dit antwoord noemt ${grounding.vermeld.join(", ")} in gewone taal. Dat staat in wat Lex ophaalde, maar zonder vindplaats of letterlijk citaat valt het niet hard te controleren tegen de graaf.`
            : "Dit antwoord noemt geen vindplaats of letterlijk citaat, dus er valt niets te controleren tegen de graaf."
        ) : (
          <>
            {grounding.afgekapt && (
              <span className="block" data-afgekapt>
                Dit antwoord is afgekapt: het is langer dan Lex in één keer kan schrijven. Stel een gerichtere vraag voor de rest.
              </span>
            )}
            {onbevestigd.length > 0 && (
              <span className="block break-words" data-onbevestigd>
                Niet teruggevonden in wat Lex ophaalde: {onbevestigd.join(" · ")}. Controleer dit zelf.
              </span>
            )}
            {afgelezen.length > 0 && (
              <span className="block break-words" data-afgelezen>
                Afgelezen van een afbeelding in je document, dus niet als tekst te controleren: {afgelezen.join(" · ")}.
                Controleer dit zelf op de pagina.
              </span>
            )}
            {grounding.unsupported.length > 0 && (
              <span className="block break-words">
                Niet in de gelezen bronnen: {grounding.unsupported.join(", ")}
              </span>
            )}
            {grounding.niet_letterlijk.length > 0 && (
              <span className="block break-words">
                {grounding.niet_letterlijk.length === 1 ? "Dit citaat staat" : "Deze citaten staan"} niet
                letterlijk in de opgehaalde tekst: {grounding.niet_letterlijk.map((c) => `“${c}”`).join(" · ")}
              </span>
            )}
          </>
        )}
      </span>
    </div>
  );
}

/** Een mislukte beurt: dezelfde melding live en na herladen. Gestopt zegt de tekst zelf (`_(gestopt)_`). */
function BeurtUitkomstBlok({ uitkomst }: { uitkomst?: BeurtUitkomst }) {
  if (uitkomst?.status !== "mislukt") return null;
  return (
    <div className="mt-2" data-beurt-uitkomst="mislukt">
      <Melding type="fout" compact>{uitkomst.melding || "Er ging iets mis."}</Melding>
    </div>
  );
}

function Bronnen({ bronnen }: { bronnen: Bron[] }) {
  const [open, setOpen] = useState(false);
  // Eén bepaling is één bron, gegroepeerd per regeling (`lib/bronnen.ts`) – ook voor oudere
  // berichten, waarin dezelfde bepaling nog als graaf-IRI én als jci kon staan.
  const lijst = useMemo(() => normaliseerBronnen(bronnen), [bronnen]);
  const link = (item: { label: string; href?: string }) => item.href ? (
    <a href={item.href} target="_blank" rel="noopener noreferrer"
      className="text-lint underline underline-offset-2 [overflow-wrap:anywhere]">{item.label}</a>
  ) : item.label;
  return (
    <div data-tour="bronnen" className="mt-2">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="inline-flex items-center gap-1.5 text-xs text-muted transition-colors hover:text-ink"
        aria-expanded={open}
      >
        <span className="font-medium">Bronnen ({lijst.aantal})</span>
        {/* De chevron wijst naar rechts (ingeklapt) en draait omlaag bij openen. */}
        <ChevronOmlaag className={`-rotate-90 transition-transform ${open ? "rotate-0" : ""}`} />
      </button>
      {open && (
        <ul className="mt-1.5 space-y-1 break-words rounded-kaart border border-line bg-surface px-3 py-2 text-xs text-muted [overflow-wrap:anywhere]">
          {lijst.groepen.map((g) => g.bwb_id === EIGEN_DOCUMENTEN || g.bwb_id === KENNISBANK ? (
            // Eigen documenten (ADR-019 D4) en de kennisbank (5f): een eigen groep, met een scheidingslijn en zonder
            // wettekststijl.
            <li key={g.bwb_id} {...(g.bwb_id === KENNISBANK ? { "data-bronnen-kennisbank": "" } : { "data-bronnen-documenten": "" })}
              className="mt-1.5 border-t border-line pt-1.5 first:mt-0 first:border-t-0 first:pt-0">
              <span className="font-medium text-ink">{g.naam}</span>
              <span className="text-faint"> (geen wettekst)</span>{" – "}
              {g.items.map((item, i) => (
                <span key={item.sleutel}>{i > 0 && ", "}{item.document ? <DocumentVindplaats plek={item.document} /> : item.label}</span>
              ))}
            </li>
          ) : (
            <li key={g.bwb_id}>
              <span className="font-medium text-ink">{link({ label: g.naam, href: g.href })}</span>
              {g.items.length > 0 && <>{" – "}{g.items.map((item, i) => (
                // Een bepaling opent als tab naast het gesprek (het bronvenster, PR 4); met Ctrl/⌘ de bron zelf.
                <span key={item.sleutel}>{i > 0 && ", "}{item.sleutel.startsWith("urn:bwb:") && item.soort !== "regeling"
                  ? <Vindplaats vindplaats={{ iri: item.sleutel, label: item.label, jci: "", regeling: g.naam }} kort />
                  : link(item)}</span>
              ))}</>}
            </li>
          ))}
          {lijst.overig.length > 0 && (
            <li>{lijst.overig.map((item, i) => <span key={item.sleutel}>{i > 0 && ", "}{link(item)}</span>)}</li>
          )}
        </ul>
      )}
    </div>
  );
}
