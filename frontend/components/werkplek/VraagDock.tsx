"use client";

import { useEffect, useId, useRef, useState, useSyncExternalStore } from "react";

import { Button } from "@/components/ui/Button";
import { ChevronOmlaag, Kruis, PijlRechts, Vinkje } from "@/components/ui/Icoon";
import { Regel, Regels } from "@/components/ui/Lijst";
import { MeerRegels } from "@/components/werkplek/MeerRegels";
import { ScenarioKaartInvoer, useScenarioInvoer } from "@/components/werkplek/ScenarioKaartInvoer";
import {
  ONBEKEND, antwoordActie, beginstand, isLaatsteVraag, vorige as vorigeKaart, type IntakeActie, type Vraagkaart,
} from "@/lib/vraagkaart";

/** De open vraag van Lex bij het samenstellen van een werkgebied (activiteit 1), onderaan de werkplek op
 *  de plek van het invoerveld – zoals Claude een vraag stelt.
 *
 *  - **Bladeren**: ‹ gaat terug naar de vorige vraag (graph-qa vult je eerdere antwoord in), › gaat
 *    verder met het antwoord dat er staat, alleen als deze vraag al beantwoord was.
 *  - **✕** klapt de vraag weg en geeft het invoerveld terug, bijvoorbeeld voor een tussenvraag; "Een
 *    vraag stellen ›" in de thread opent hem weer. Wegklikken beantwoordt niets.
 *  - **Opties** zijn regels met een titel en een omschrijving; een klik selecteert alleen, pas
 *    *Volgende* (of Enter) stuurt in. "Weet ik (nog) niet" sluit de andere keuzes uit, en andersom.
 *  - **"Typ je antwoord…"** is de laatste regel: met tekst erin krijgt hij het vinkje. Bij één keuze
 *    vervangt hij een gekozen optie; bij de regelingen is hij een zoekopdracht. Met `meer_tekst` is elk
 *    eigen antwoord een regel (`MeerRegels`, ook op het compacte kaartje): Enter of *+ Nog een …* (wat één
 *    regel is, zegt `kaart.regel`) opent de volgende, *Volgende* stuurt alles in.
 *  - **Aanvullen** (`modus: "aanvullen"`): hetzelfde kaartje op een bestaand werkgebied. De samenvatting
 *    toont per veld toen → nu en de knop heet *Opslaan*; verandert er niets, dan is er geen knop.
 *  - **Het juridisch scenario** (stap `scenario`, G10c): de opzet van Lex als lijst met *Overnemen*, *Aanpassen* (de
 *    stappen op volgorde in `VolgordeInvoer`) en *Sla over*; bij een variant zeg je wat er anders is.
 *  - **Toetsenbord op mobiel**: de hoogte volgt `visualViewport`, zodat de sheet boven het toetsenbord
 *    past; kop en vraag scrollen mee, de knoppen ‹ › en ✕ blijven staan. */
export function VraagDock({ kaart, uitgeschakeld, onActie, onSluit }: {
  kaart: Vraagkaart;
  /** Het budget is op: de vraag blijft leesbaar, maar niet te bedienen. */
  uitgeschakeld: boolean;
  onActie: (actie: IntakeActie) => void;
  onSluit: () => void;
}) {
  const begin = beginstand(kaart);
  const [gekozen, setGekozen] = useState<string[]>(begin.gekozen);
  const [eigen, setEigen] = useState(begin.eigen);
  const [teksten, setTeksten] = useState<string[]>(begin.teksten);
  const [cursor, setCursor] = useState(0);
  const lijstId = useId();
  const lijst = useRef<HTMLUListElement>(null);
  const veld = useRef<HTMLTextAreaElement>(null);
  const hoogte = useZichtbareHoogte();
  const scenario = useScenarioInvoer(kaart);

  // De vraag verschijnt als antwoord op je vraag: de focus hoort erin. Op een touchscreen niet in het
  // tekstveld, want dat opent ongevraagd het toetsenbord.
  useEffect(() => {
    if (uitgeschakeld || kaart.soort === "samenvatting") return;
    if (kaart.opties.length) lijst.current?.focus({ preventScroll: true });
    else if (!window.matchMedia?.("(pointer: coarse)").matches) veld.current?.focus({ preventScroll: true });
    // Alleen bij verschijnen; later niet de focus weggrijpen.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function kies(waarde: string) {
    if (uitgeschakeld) return;
    setGekozen((g) => {
      if (!kaart.meerkeuze) return g[0] === waarde ? [] : [waarde];
      if (g.includes(waarde)) return g.filter((w) => w !== waarde);
      return waarde === ONBEKEND ? [ONBEKEND] : [...g.filter((w) => w !== ONBEKEND), waarde];
    });
    if (!kaart.meerkeuze) setEigen("");
  }

  const basis = { intake_id: kaart.intake_id, stap: kaart.stap, ...(kaart.deel ? { deel: kaart.deel.index } : {}) };
  const isScenario = kaart.stap === "scenario" && !!kaart.scenario && kaart.soort === "vraag";
  const actie = isScenario ? scenario.actie : antwoordActie(kaart, gekozen, eigen, teksten);
  const stuur = (a: IntakeActie | undefined) => { if (!uitgeschakeld && a) onActie(a); };
  const zoekt = kaart.stap === "regelingen" && !!eigen.trim() && !gekozen.length;
  const samenvatting = kaart.soort === "samenvatting" ? kaart.samenvatting : null;

  return (
    <section
      aria-label="Vraag van Lex"
      data-vraagdock={kaart.stap}
      data-deel={kaart.deel?.index}
      className="relative w-full overflow-hidden rounded-vraag border border-line bg-paper shadow-kaart"
    >
      <div className="overflow-y-auto overscroll-contain px-5 pb-4"
        style={{ maxHeight: hoogte ? `min(70dvh, ${Math.max(hoogte - 24, 240)}px)` : "70dvh" }}>
        {/* Bladeren en sluiten blijven staan terwijl de vraag meescrollt. */}
        <DockKop kaart={kaart} actie={actie} uitgeschakeld={uitgeschakeld} onVorige={(v) => stuur({ ...basis, actie: "wijzig", ...v })}
          onVolgende={() => stuur(actie)} onSluit={onSluit} />

        <h2 className="mt-1 font-display text-lg font-semibold leading-snug text-ink sm:text-xl">{kaart.vraag}</h2>
        {kaart.deel?.deelvraag && <p className="mt-1 text-lees text-ink">“{kaart.deel.deelvraag}”</p>}
        {kaart.toelichting && <p className="mt-1 text-sm text-muted">{kaart.toelichting}</p>}

        {samenvatting && kaart.modus === "aanvullen" ? (
          samenvatting.wijzigingen.length > 0 && <Wijzigingen wijzigingen={samenvatting.wijzigingen} />
        ) : samenvatting ? (
          <SamenvattingRegels samenvatting={samenvatting} />
        ) : isScenario ? (
          <ScenarioKaartInvoer kaart={kaart} invoer={scenario} uitgeschakeld={uitgeschakeld} />
        ) : (
          <OptieLijst kaart={kaart} lijst={lijst} veld={veld} lijstId={lijstId} cursor={cursor} setCursor={setCursor}
            gekozen={gekozen} kies={kies} eigen={eigen} setEigen={setEigen} setGekozen={setGekozen} teksten={teksten}
            setTeksten={setTeksten} uitgeschakeld={uitgeschakeld} actie={actie} stuur={stuur} />
        )}

        <DockKnoppen kaart={kaart} actie={actie} zoekt={zoekt} uitgeschakeld={uitgeschakeld}
          overnemen={isScenario && !scenario.aanpassen}
          onAfbreken={() => stuur({ ...basis, actie: "afbreken" })} onOverslaan={() => stuur({ ...basis, actie: "overslaan" })}
          onHoofd={() => stuur(kaart.soort === "samenvatting" ? { ...basis, actie: kaart.modus === "aanvullen" ? "opslaan" : "aanmaken" } : actie)} />
      </div>
    </section>
  );
}

type Samenvatting = NonNullable<Vraagkaart["samenvatting"]>;

/** ‹ naar de vorige vraag (graph-qa vult je eerdere antwoord in), › verder met het antwoord dat er staat (alleen als deze
 *  vraag al beantwoord was), en ✕ om de vraag weg te klappen. */
function DockKop({ kaart, actie, uitgeschakeld, onVorige, onVolgende, onSluit }: {
  kaart: Vraagkaart; actie?: IntakeActie; uitgeschakeld: boolean; onVorige: (v: NonNullable<ReturnType<typeof vorigeKaart>>) => void;
  onVolgende: () => void; onSluit: () => void;
}) {
  const vorige = vorigeKaart(kaart);
  return (
        <div className="sticky top-0 z-10 -mx-5 flex items-center gap-1 bg-paper/95 px-3 pt-3 pb-1 backdrop-blur">
          <button type="button" aria-label="Vorige vraag" disabled={!vorige || uitgeschakeld}
            onClick={() => vorige && onVorige(vorige)}
            className="focus-ring inline-flex h-9 w-9 items-center justify-center rounded-knop text-ink hover:bg-surface disabled:opacity-30 coarse:h-11 coarse:w-11">
            <ChevronOmlaag className="rotate-90 text-lg" />
          </button>
          <span className="text-sm tabular-nums text-muted">
            {kaart.soort === "samenvatting" ? "Samenvatting" : `${kaart.nr} van ${kaart.totaal}`}
          </span>
          <button type="button" aria-label="Volgende vraag" disabled={!kaart.beantwoord || !actie || uitgeschakeld}
            onClick={onVolgende}
            className="focus-ring inline-flex h-9 w-9 items-center justify-center rounded-knop text-ink hover:bg-surface disabled:opacity-30 coarse:h-11 coarse:w-11">
            <ChevronOmlaag className="-rotate-90 text-lg" />
          </button>
          <button type="button" aria-label="Vraag sluiten" onClick={onSluit}
            className="focus-ring ml-auto inline-flex h-10 w-10 items-center justify-center rounded-knop border border-line bg-paper text-ink shadow-zacht hover:bg-surface coarse:h-11 coarse:w-11">
            <Kruis className="text-base" />
          </button>
        </div>

  );
}

/** Bij het aanvullen: per veld toen → nu. */
function Wijzigingen({ wijzigingen }: { wijzigingen: Samenvatting["wijzigingen"] }) {
  return (
            <Regels className="mt-3 text-lees" data-wijzigingen>
              {wijzigingen.map((w) => (
                <Regel key={w.veld} naam={w.label} data-wijziging={w.veld}>
                  <span className="block text-muted" data-toen>
                    {w.toen.trim()
                      ? <><span className="sr-only">Was: </span><del className="whitespace-pre-line">{w.toen}</del></>
                      : "(leeg)"}
                  </span>
                  <span className="mt-0.5 flex gap-1.5" data-nu>
                    <PijlRechts className="mt-1 shrink-0 text-muted" />
                    <span className="whitespace-pre-line"><span className="sr-only">Wordt: </span>{w.nu}</span>
                  </span>
                </Regel>
              ))}
            </Regels>
  );
}

/** De samenvatting van het werkgebied: het hele dossier, het zoekbereik en de gebeurtenis. */
function SamenvattingRegels({ samenvatting }: { samenvatting: Samenvatting }) {
  return (
          <Regels className="mt-3 text-lees">
            <Regel naam="Naam">{samenvatting.naam}</Regel>
            {(["aanleiding", "context", "doel"] as const).map((v) => (
              <Regel key={v} naam={DOSSIER_NAAM[v]}>
                {samenvatting[v] || <span className="text-muted">geen</span>}
              </Regel>
            ))}
            <Regel naam="Activiteiten">
              {samenvatting.activiteiten.length
                ? <ul className="space-y-0.5" data-samenvatting-activiteiten>{samenvatting.activiteiten.map((x) => <li key={x}>{x}</li>)}</ul>
                : <span className="text-muted">nog te kiezen</span>}
            </Regel>
            <Regel naam="Analysevraag">{samenvatting.analysevraag || <span className="text-muted">geen</span>}</Regel>
            <Regel naam="Praktijkvoorbeeld">
              {samenvatting.praktijkvoorbeeld || <span className="text-muted">geen</span>}
            </Regel>
            {samenvatting.scenario.length > 0 && (
              <Regel naam="Juridisch scenario">
                <ol className="list-decimal space-y-0.5 pl-5" data-samenvatting-scenario>
                  {samenvatting.scenario.map((s, i) => <li key={`${i}-${s}`}>{s}</li>)}
                </ol>
              </Regel>
            )}
            <Regel naam="Deelvragen">
              {samenvatting.deelvragen.length
                ? <ol className="list-decimal space-y-0.5 pl-5">{samenvatting.deelvragen.map((d) => <li key={d}>{d}</li>)}</ol>
                : <span className="text-muted">geen</span>}
            </Regel>
            <Regel naam="Afbakening">
              {samenvatting.afbakening
                ? <span className="whitespace-pre-line">{samenvatting.afbakening}</span>
                : <span className="text-muted">geen</span>}
            </Regel>
            {/* Wat het werkgebied onderzoekt: het zoekbereik en de gebeurtenis. De bronnen per deelvraag volgen in de
                bronselectie, direct na het aanmaken (een oud kaartje toont nog zijn bronnen). */}
            <Regel naam="Regelingen">
              {samenvatting.regelingen.length
                ? <ul className="space-y-0.5">{samenvatting.regelingen.map((r) => <li key={r}>{r}</li>)}</ul>
                : <span className="text-muted">nog te bepalen</span>}
            </Regel>
            <Regel naam="Gebeurtenis">
              {samenvatting.gebeurtenis || <span className="text-muted">nog te bepalen</span>}
            </Regel>
            {samenvatting.bronnen.length > 0 && (
              <Regel naam="Bronnen">
                <ul className="space-y-0.5">{samenvatting.bronnen.map((b) => <li key={b}>{b}</li>)}</ul>
              </Regel>
            )}
          </Regels>
  );
}

/** De opties als regels (een klik selecteert, pas *Volgende* of Enter stuurt in), en het eigen antwoord: één tekstveld, of
 *  met `meer_tekst` een regel per antwoord. */
function OptieLijst({ kaart, lijst, veld, lijstId, cursor, setCursor, gekozen, kies, eigen, setEigen, setGekozen, teksten, setTeksten,
  uitgeschakeld, actie, stuur }: {
  kaart: Vraagkaart; lijst: React.RefObject<HTMLUListElement | null>; veld: React.RefObject<HTMLTextAreaElement | null>;
  lijstId: string; cursor: number; setCursor: React.Dispatch<React.SetStateAction<number>>; gekozen: string[];
  kies: (waarde: string) => void; eigen: string; setEigen: (e: string) => void; setGekozen: (g: string[]) => void;
  teksten: string[]; setTeksten: (t: string[]) => void; uitgeschakeld: boolean; actie?: IntakeActie;
  stuur: (a: IntakeActie | undefined) => void;
}) {
  // Een listbox bevat alleen opties (WCAG 1.3.1; axe `aria-required-children`): het eigen antwoord staat er daarom
  // onder, buiten de lijst, en niet als `<li role="presentation">` erin.
  return (
        <div className="mt-2">
          <ul
            ref={lijst}
            id={lijstId}
            role="listbox"
            aria-label={kaart.vraag}
            aria-multiselectable={kaart.meerkeuze || undefined}
            aria-activedescendant={kaart.opties.length ? `${lijstId}-${cursor}` : undefined}
            aria-disabled={uitgeschakeld || undefined}
            tabIndex={uitgeschakeld || !kaart.opties.length ? -1 : 0}
            onKeyDown={(e) => {
              if (uitgeschakeld || e.target !== lijst.current || !kaart.opties.length) return;
              if (e.key === "ArrowDown") { e.preventDefault(); setCursor((i) => Math.min(i + 1, kaart.opties.length - 1)); }
              else if (e.key === "ArrowUp") { e.preventDefault(); setCursor((i) => Math.max(i - 1, 0)); }
              else if (e.key === " ") { e.preventDefault(); kies(kaart.opties[cursor].waarde); }
              else if (e.key === "Enter") {
                e.preventDefault();
                stuur(actie ?? antwoordActie(kaart, [kaart.opties[cursor].waarde], ""));
              }
            }}
            className="group outline-none"
          >
            {kaart.opties.map((o, i) => {
              const aan = gekozen.includes(o.waarde);
              return (
                <li key={o.waarde} id={`${lijstId}-${i}`} role="option" aria-selected={aan}
                  onMouseEnter={() => setCursor(i)} onClick={() => kies(o.waarde)}
                  className={`-mx-2 flex cursor-pointer items-center gap-3 rounded-lg border-b border-line px-2 py-3.5 hover:bg-surface/60 ${
                    i === cursor ? "group-focus-visible:bg-surface group-focus-visible:ring-1 group-focus-visible:ring-lint/40" : ""} ${
                    uitgeschakeld ? "cursor-not-allowed opacity-50" : ""}`}>
                  <span className="min-w-0 flex-1">
                    <span className={`block text-lees font-medium ${o.waarde === ONBEKEND ? "text-muted" : "text-ink"}`}>{o.label}</span>
                    {o.omschrijving && <span className="mt-0.5 block text-sm text-muted">{o.omschrijving}</span>}
                  </span>
                  {aan && <Vinkje className="text-lg text-lint" />}
                </li>
              );
            })}
          </ul>
            {kaart.vrije_tekst && kaart.meer_tekst && (
              <div className="py-2">
                <MeerRegels teksten={teksten} onTeksten={setTeksten} regel={kaart.regel} uitgeschakeld={uitgeschakeld}
                  onInsturen={() => stuur(actie)} />
              </div>
            )}
            {kaart.vrije_tekst && !kaart.meer_tekst && (
              <div className="flex items-center gap-3 py-3">
                <label className="min-w-0 flex-1">
                  <span className="sr-only">Typ je antwoord</span>
                  <textarea
                    ref={veld}
                    rows={LANG.has(kaart.stap) ? 3 : 1}
                    value={eigen}
                    disabled={uitgeschakeld}
                    maxLength={kaart.stap === "naam" ? 200 : LANG.has(kaart.stap) ? 4000 : 2000}
                    placeholder={kaart.stap === "regelingen" ? "Zoek een regeling op naam of onderwerp…" : "Typ je antwoord…"}
                    onChange={(e) => {
                      setEigen(e.target.value);
                      // Bij één keuze is je eigen antwoord dé keuze.
                      if (!kaart.meerkeuze && e.target.value.trim()) setGekozen([]);
                    }}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); stuur(actie); }
                    }}
                    className="block min-h-[24px] w-full resize-none border-0 bg-transparent p-0 text-lees text-ink placeholder:text-faint focus:outline-none focus:ring-0 disabled:opacity-50"
                  />
                </label>
                {eigen.trim() && <Vinkje className="text-lg text-lint" />}
              </div>
            )}
        </div>
  );
}

/** De knoppen onder de vraag: stoppen links, overslaan en de hoofdknop rechts. */
function DockKnoppen({ kaart, actie, zoekt, uitgeschakeld, overnemen = false, onAfbreken, onOverslaan, onHoofd }: {
  kaart: Vraagkaart; actie?: IntakeActie; zoekt: boolean; uitgeschakeld: boolean;
  /** Het scenario zoals Lex het opzette: de hoofdknop neemt het over. */
  overnemen?: boolean;
  onAfbreken: () => void; onOverslaan: () => void; onHoofd: () => void;
}) {
  const aanvullen = kaart.modus === "aanvullen";
  const knop = overnemen ? "Overnemen" : hoofdknopTekst(kaart, zoekt);
  // Bij het aanvullen zonder wijziging is er niets op te slaan: dan geen knop, alleen "Er verandert niets."
  const toonKnop = !(kaart.soort === "samenvatting" && aanvullen && !kaart.samenvatting?.wijzigingen.length);
  return (
        <div className="mt-3 flex flex-col-reverse gap-2 sm:flex-row sm:items-center">
          <button type="button" disabled={uitgeschakeld} onClick={onAfbreken}
            className="focus-ring self-center rounded text-xs text-muted underline-offset-2 hover:underline disabled:opacity-50 sm:mr-auto sm:self-auto">
            {AFBREKEN[kaart.modus]}
          </button>
          <div className="flex gap-2 sm:justify-end">
            {kaart.overslaanbaar && (
              <Button variant="secondary" disabled={uitgeschakeld} className="flex-1 px-5 sm:flex-none"
                onClick={onOverslaan}>
                Sla over
              </Button>
            )}
            {toonKnop && (
              <Button disabled={uitgeschakeld || (kaart.soort !== "samenvatting" && !actie)} className="flex-1 px-5 sm:flex-none"
                onClick={onHoofd}>
                {knop}{knop !== "Verzend" && knop !== "Opslaan" && knop !== "Overnemen" && <PijlRechts />}
              </Button>
            )}
          </div>
        </div>
  );
}

/** Stoppen, per soort vraagkaart. Een vraag van een subagent (ADR-016 §A4) of van de begrippen-agent: niets samen te
 *  stellen. */
const AFBREKEN: Record<Vraagkaart["modus"], string> = {
  aanvullen: "Stop met aanvullen",
  bronselectie: "Zet de bronselectie stil",
  begrip: "Laat maar",
  subagent: "Laat maar",
  scenario: "Stop met aanvullen",
  samenstellen: "Stop met samenstellen",
};

function hoofdknopTekst(kaart: Vraagkaart, zoekt: boolean): string {
  if (kaart.soort === "samenvatting") return kaart.modus === "aanvullen" ? "Opslaan" : "Werkgebied aanmaken";
  if (zoekt) return "Zoek";
  return isLaatsteVraag(kaart) ? "Verzend" : "Volgende";
}

// Vrije tekst die meer dan een regel vraagt (Shift+Enter voor een nieuwe regel).
const LANG = new Set<string>(["context", "praktijkvoorbeeld"]);

const DOSSIER_NAAM = { aanleiding: "Aanleiding", context: "Context", doel: "Doel" } as const;

/** De zichtbare hoogte boven het toetsenbord (`visualViewport`), of `null` zonder die API. */
function useZichtbareHoogte(): number | null {
  return useSyncExternalStore(
    (opNieuw) => {
      const vv = window.visualViewport;
      vv?.addEventListener("resize", opNieuw);
      return () => vv?.removeEventListener("resize", opNieuw);
    },
    () => window.visualViewport?.height ?? null,
    () => null,
  );
}
