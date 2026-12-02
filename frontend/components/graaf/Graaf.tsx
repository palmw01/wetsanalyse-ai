"use client";

import { aantal } from "@/lib/aantal";
import { LaadStand } from "@/components/ui/LaadStand";
import dynamic from "next/dynamic";
import { Component, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { MeldingActie } from "@/components/ui/Melding";
import { NieuweBuildMelding } from "@/components/ui/NieuweBuildMelding";
import { isNieuweBuild, NIEUWE_BUILD_TEKST } from "@/lib/nieuweBuild";
import { Meter } from "@/components/ui/Meter";
import type { NodeDoel, NodeWeergave } from "@/lib/annotatieNode";
import type { Onderwerp } from "@/lib/vraagLex";
import { hoofdactie as bepaalHoofdactie, knopenInWeergave, paneelDoel, relatieGroepen, telling, tellingTekst } from "@/lib/graaf/bediening";
import { ankerVan, bouwModel, type KnoopData } from "@/lib/graaf/model";
import { ketenZin } from "@/lib/graaf/ketenZin";
import { focusVan, ketenFocus, lagenVoor, weergaveContext } from "@/lib/graaf/weergave";
import { clusterOmschrijving, isDeelCluster } from "@/lib/samenhang";
import { GraafBeeld } from "./GraafBeeld";
import { GraafHint } from "./GraafHint";
import { GraafInspector } from "./GraafInspector";
import { GraafLagen } from "./GraafLagen";
import { GraafZoek } from "./GraafZoek";
import { ChevronOmlaag, Terug } from "@/components/ui/Icoon";
import { eigenKleur } from "@/lib/graaf/stijl";
import type { Bereik, GraafOpties, GraafStand } from "./useGraafStand";
import { useKnoopDetail, useKnoopInfo, useMarkeringElement } from "./useKnoopDetail";

// sigma en WebGL laden pas als de graaf echt in beeld komt.
const Tekenaar = dynamic(() => import("./GraafTekenaar").then((m) => m.GraafTekenaar), { ssr: false });

const GEEN_WEBGL = "Deze browser kan de graaf niet tekenen. Zoeken, lagen en de details blijven beschikbaar.";
/** Midden in het canvas, in dezelfde kaartvorm als de laadbalk: de bediening erboven blijft vrij. */
function CanvasMelding({ children, rol = "status" }: { children: ReactNode; rol?: "status" | "alert" }) {
  return <div className="absolute inset-0 flex items-center justify-center p-6">
    <p role={rol} className="max-w-xs rounded-kaart border border-line bg-paper/95 p-4 text-sm text-muted shadow-kaart">{children}</p>
  </div>;
}
/** Lex is bijgewerkt terwijl de graaf openstond: dezelfde plek, de generieke melding. */
function CanvasNieuweBuild() {
  return <div className="absolute inset-0 flex items-center justify-center p-6">
    <div className="max-w-xs rounded-kaart bg-paper shadow-kaart"><NieuweBuildMelding /></div>
  </div>;
}
/** Kan de tekenaar niet tekenen: meestal geen WebGL, maar na een uitrol kan ook zijn chunk weg zijn (`next/dynamic`). */
class TekenGrens extends Component<{ children: ReactNode }, { fout: false | "webgl" | "nieuwe-build" }> {
  state: { fout: false | "webgl" | "nieuwe-build" } = { fout: false };
  static getDerivedStateFromError(e: unknown) { return { fout: isNieuweBuild(e) ? "nieuwe-build" as const : "webgl" as const }; }
  render() {
    if (this.state.fout === "nieuwe-build") return <CanvasNieuweBuild />;
    return this.state.fout ? <CanvasMelding>{GEEN_WEBGL}</CanvasMelding> : this.props.children;
  }
}

const LEEG = bouwModel([]);
const ZIJBALK = "wa_graaf_zijbalk";

/** De samenhang als graaf: bronstructuur, letterlijke verwijzingen en de actuele markeringen met hun
 *  JAS-klasse, getekend met sigma.js. De graaf vult het vlak; de bediening zweeft erover zoals bij een
 *  kaart: zoeken linksboven, lagen en legenda linksonder, beeld rechtsonder. Wat een knoop is, staat
 *  in de inspector, met één hoofdactie. Leeft als tab naast de tekst in het annotatiepaneel; de gekozen
 *  markering is in beide tabs dezelfde.
 *
 *  Het selectiemodel staat in `lib/graaf/weergave.ts`: lagen bepalen wat zichtbaar is, een keuze
 *  bepaalt alleen de nadruk. */
/** De benamingen rond de doelen van de graaf: de bereikschakelaar, de weg terug, de focus en de kop
 *  in de inspector. */
export interface GraafContext {
  /** "Dit antwoord" – bereikschakelaar en inspectorkop. */
  naam: string;
  /** "Antwoord" – de schakelaar op een smal scherm. */
  kort: string;
  /** "het antwoord" – "Terug naar …". */
  terug: string;
  /** "wat het antwoord noemt" – "Nadruk op …". */
  focus: string;
}
export const ANTWOORD: GraafContext = { naam: "Dit antwoord", kort: "Antwoord", terug: "het antwoord", focus: "wat het antwoord noemt" };

export function Graaf({ stand, zichtbaar, groot, onGroot, kopActie, onOnderwerp, actiefElementId, weergave, dekking, onKiesElement, onOpenTekst, onWisselArtikel, vraagOnderwerp,
  benaming = ANTWOORD, bijKnoop, herkomst }: {
  stand: GraafStand; zichtbaar: boolean; groot: boolean;
  /** *Groot bekijken*: alleen de graaf in een venster (`GraafBeeld`, `TekeningVenster`); zonder ontbreekt de knop. */
  onGroot?: () => void;
  /** Rechts naast de kop, verticaal gecentreerd op het hele blok (titel en uitleg): *Exporteren* in `TekeningVenster`. */
  kopActie?: ReactNode;
  /** In `TekeningVenster`: de titel van het venster ("Samenhang van Artikel 9, lid 1"). De kop van de graaf noemt dan
   *  alleen de telling en de uitleg, niet nog een keer waar het over gaat. */
  onOnderwerp?: (titel: string) => void;
  /** Hoe het doel gekozen is: `eerste_bron` = Lex noemde geen bepaling (`antwoordDoelen`). */
  herkomst?: string;
  actiefElementId?: string;
  /** De weergave in het paneel: daaruit haalt de inspector tekst, markeringen en hun spoor zonder
   *  extra verzoek. */
  weergave?: NodeWeergave;
  /** Per bron-IRI de zinsdelen zonder detectortreffer, uit het paneel (alleen de geopende bepaling). */
  dekking?: Record<string, string[]>;
  onKiesElement: (elementId?: string) => void;
  /** *Bekijk in de tekst*. Bij een markering staat `anker` op de bronknoop waar zij op ligt. */
  onOpenTekst: (knoop: KnoopData, anker?: string) => void;
  /** Een knoop uit een ander geladen artikel: het paneel opent op dat artikel, met het bereik van nu
   *  en – als die actueel is – de kennisgraaf die al geladen is. Zonder deze haak is elke knoop "Toon
   *  in tekst". */
  onWisselArtikel?: (doel: NodeDoel, graaf: GraafOpties) => void;
  /** Waar *Vraag Lex* bij de gekozen knoop over gaat (een bepaling, een markering); zonder of `undefined` geen knop. */
  vraagOnderwerp?: (knoop: KnoopData) => Onderwerp | undefined;
  /** Hoe de graaf zijn doelen noemt: standaard het antwoord, op de werkgebiedpagina het werkgebied. */
  benaming?: GraafContext;
  /** Een extra handeling bij de gekozen knoop, naast de hoofdactie – bv. opnemen in een werkgebied. */
  bijKnoop?: (knoop: KnoopData & { id: string }) => ReactNode;
}) {
  const { bronnen, getekend, laadfase, fout, selectie, setSelectie,
    lagen, setLagen, markering, setMarkering, setAangeraakt, camera, bediening,
    laadErbij, laadtBij, bereik, setBereik, focusIds, eigenFocus } = stand;
  const [geenWebgl, setGeenWebgl] = useState(false);
  const bedekking = useRef<HTMLDivElement>(null);
  // De zijbalk (inspector naast de vergrote graaf) in te klappen tot een strook; per kijker onthouden.
  // Opslag kan ontbreken (privévenster): dan gewoon uitgeklapt.
  const [zijbalkIn, setZijbalkIn] = useState(false);
  useEffect(() => {
    // Pas na de eerste render lezen: de server kent geen localStorage.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    try { setZijbalkIn(localStorage.getItem(ZIJBALK) === "in"); } catch { /* geen opslag */ }
  }, []);
  function wisselZijbalk() {
    setZijbalkIn((v) => {
      try { localStorage.setItem(ZIJBALK, v ? "uit" : "in"); } catch { /* geen opslag: alleen deze sessie */ }
      return !v;
    });
  }
  // De markering die de graaf zelf koos (en aan het paneel doorgaf): een keuze uit de tekst is een
  // andere, en die moet in beeld komen.
  const eigenKeuze = useRef<string | undefined>(undefined);
  const model = getekend?.model ?? LEEG;
  const ketting = bronnen?.find((d) => d.keten);
  // Het hele artikel kan erbij zolang het er niet staat: de stap tussen de ketting en de hele kennisgraaf.
  const heelArtikel = heelArtikelVan(bronnen, ketting);
  const ongedekt = useMemo(() => new Set(Object.keys(dekking ?? {})), [dekking]);

  // De gekozen markering van het paneel gaat voor; anders de eigen keuze, zolang die nog bestaat (na
  // een annotatiewijziging kan een markering weg zijn).
  const gekozen = gekozenKnoop(model, actiefElementId, selectie);
  // Wat het antwoord noemt heeft de nadruk, in beide bereiken: dat is het begin, en waar een
  // achtergrondklik of Escape naar terugkeert. Beslaat de focus het hele model (een heel artikel), dan
  // is er niets te dimmen.
  const focus = useMemo(() => {
    if (!getekend) return null;
    if (ketting && (bereik === "antwoord" || !eigenFocus)) return ketenFocus(model, ketting.doelen ?? focusIds, ketting.knopen);
    const f = focusVan(model, focusIds);
    return f.bereik.size && f.bereik.size < model.order ? f : null;
  }, [getekend, model, focusIds, ketting, bereik, eigenFocus]);
  const context = useMemo(() => weergaveContext(model, { lagen, markering, selectie: gekozen, focus, ongedekt }),
    [model, lagen, markering, gekozen, focus, ongedekt]);
  // Een nieuwe kaart in beeld: op de keuze als die er is, anders op wat het antwoord noemt. De tekenaar
  // doet er alleen iets mee als de sleutel (het bereik) verandert.
  const inpassen = useMemo(() => getekend && {
    sleutel: getekend.bereik,
    ids: gekozen && getekend.model.hasNode(gekozen) ? [gekozen] : focus ? [...focus.bereik] : [],
  }, [getekend, gekozen, focus]);
  const wisselBereik = (nieuw: Bereik) => { setAangeraakt(true); setBereik(nieuw); };
  const groepen = useMemo(() => (gekozen ? relatieGroepen(model, gekozen) : []), [model, gekozen]);
  const tel = useMemo(() => telling(model), [model]);
  const hoofd = bronnen?.[0];
  // De knopen die het paneel als tekst kan tonen: wat in zijn weergave staat (vaak één lid), niet het
  // hele artikel dat de graaf laadt. Al het andere opent in het paneel in plaats van naar een tekst te
  // springen die het niet bevat.
  // Met een wissel en zonder tekst (een overzicht) staat niets van de kaart als tekst in het venster: elke bepaling opent
  // dan als eigen tab.
  const inPaneel = useMemo(() => (onWisselArtikel ? (weergave ? knopenInWeergave(model, weergave) : new Set<string>()) : undefined),
    [model, weergave, onWisselArtikel]);
  const gekozenData = gekozen ? model.getNodeAttributes(gekozen) : undefined;
  const heeftBegrippen = useMemo(() => model.someNode((_, a) => a.soort === "begrip"), [model]);
  const heeftRelaties = useMemo(() => model.someEdge((_, a) => a.soort === "jas_relatie") || model.someNode((_, a) => a.soort === "impliciet"), [model]);
  const actie = gekozen && gekozenData ? bepaalHoofdactie(gekozenData, gekozen, inPaneel) : null;
  // De tekst voor de inspector: van de gekozen bepaling, of bij een markering van haar anker. Alleen
  // bepalingen: de tekst van een heel hoofdstuk of een regeling past niet in een inspector.
  const tekstBron = tekstBronVan(model, gekozen, gekozenData);
  const detail = useKnoopDetail(tekstBron, weergave, stand.detailCache, stand.detailVersie, stand.bron);
  // Wat de kennisgraaf over een bronknoop weet; een markering of klasse staat niet in de BWB-graaf,
  // een niet-geïmporteerde bepaling evenmin.
  const info = useKnoopInfo(inKennisgraaf(gekozen, gekozenData), stand.infoCache, stand.bron);
  const bekendeElementen = useMemo(() => [...(weergave?.elementen ?? []), ...(detail && typeof detail === "object" ? detail.elementen : [])],
    [weergave, detail]);
  // Zolang de tekst van het anker laadt, wachten: het element zit er meestal in.
  const element = useMarkeringElement(markeringVan(gekozenData), bekendeElementen, detail === "laden", stand.bron);

  /** Kiezen, of met `null` de keuze opheffen. Via zoeken of de inspector vliegt de camera mee; in de
   *  graaf zelf niet – daar staat de knoop al onder je muis. Een knoop die een laag verbergt, zet die
   *  laag aan (`lagenVoor`). */
  function kies(id: string | null, vlieg = true) {
    // Een id dat niet op de kaart staat (een element uit de tekst dat de graaf niet kent) kiest niets:
    // anders is er een onzichtbare keuze en doet de eerste Escape schijnbaar niets.
    if (id && !model.hasNode(id)) return;
    setAangeraakt(true);
    const elementId = id ? model.getNodeAttribute(id, "element_id") || undefined : undefined;
    eigenKeuze.current = elementId;
    setSelectie(id);
    onKiesElement(elementId);
    if (!id) return;
    const nodig = lagenVoor(model, id, lagen, markering);
    if (nodig.lagen !== lagen) setLagen(nodig.lagen);
    if (nodig.markering !== markering) setMarkering(nodig.markering);
    if (vlieg) requestAnimationFrame(() => bediening.current?.focus(id));
  }

  // Een wachtende keuze wordt een gewone keuze zodra de kaart van dit bereik er is – met de lagen die
  // hij nodig heeft en de melding aan het paneel. Kent die kaart hem niet, dan vervalt hij.
  const opBereik = getekend?.bereik === bereik;

  // Een keuze die niet meer op de kaart staat (de markering is verworpen of verwijderd, of de keuze
  // kwam uit een bereik dat meer bevat) vervalt: anders is er een onzichtbare keuze en doet de eerste
  // Escape schijnbaar niets.
  useEffect(() => {
    if (selectie && opBereik && getekend && !getekend.model.hasNode(selectie)) setSelectie(null);
  }, [selectie, opBereik, getekend, setSelectie]);

  // Een markering die in de Tekst-tab gekozen is, staat in de graaf misschien buiten beeld: erheen
  // vliegen zodra de graaf zichtbaar is. Niet bij een keuze uit de graaf zelf.
  const getekendModel = getekend?.model;
  useEffect(() => {
    if (!zichtbaar || !actiefElementId || actiefElementId === eigenKeuze.current) return;
    const id = `element:${actiefElementId}`;
    if (!getekendModel?.hasNode(id)) return;
    eigenKeuze.current = actiefElementId;
    requestAnimationFrame(() => bediening.current?.focus(id));
  }, [zichtbaar, actiefElementId, getekendModel, bediening]);

  /** De zoeklijst wijst een knoop aan: die licht op in de graaf, zonder dat het beeld beweegt. */
  const wijsAan = (id: string | null) => bediening.current?.wijsAan(id);

  /** Terug naar het begin: geen keuze, en wat het antwoord noemt in beeld. */
  function naarAntwoord() {
    kies(null);
    requestAnimationFrame(() => bediening.current?.toon(focus ? [...focus.bereik] : []));
  }

  function doeHoofdactie() {
    if (!gekozen || !gekozenData) return;
    if (actie === "tekst") onOpenTekst(gekozenData, gekozenData.soort === "markering" ? ankerVan(model, gekozen) : undefined);
    else if (actie === "laden") void laadErbij(gekozen);
    else if (actie === "wissel") {
      // Een markering opent het paneel op haar anker (het lid), niet op het hele artikel.
      const anker = gekozenData.soort === "markering" ? ankerVan(model, gekozen) : undefined;
      const d = anker ? paneelDoel(anker, model.getNodeAttributes(anker)) : paneelDoel(gekozen, gekozenData);
      if (d) onWisselArtikel?.(d, { bereik, kennisgraaf: stand.kennisgraafActueel });
    }
  }

  // Waar de graaf over gaat, los van de schakelaar *Dit antwoord* / *Hele kennisgraaf*: de titel van het venster.
  const onderwerp = graafOnderwerp(model, bronnen, ketting);
  useEffect(() => { onOnderwerp?.(`Samenhang van ${onderwerp}`); }, [onderwerp, onOnderwerp]);

  if (!bronnen && fout) return <div className="p-5"><LaadStand wat="De graaf" fout={fout.tekst} onOpnieuw={fout.herstel} /></div>;

  return <div className="flex min-h-0 flex-1 flex-col" data-testid="samenhang-graaf" data-vergroot={groot}
    data-gereed={!!getekend && opBereik} data-bereik={bereik} data-zijbalk={groot && zijbalkIn ? "in" : "uit"} data-selectie={gekozen ?? ""}>
    <GraafKop stand={stand} model={model} onderwerp={onderwerp} getekend={!!getekend} opBereik={opBereik} tel={tel} focus={focus}
      ketting={ketting} heelArtikel={heelArtikel} herkomst={herkomst} benaming={benaming} weergave={weergave}
      metTelling={!!onOnderwerp} kopActie={kopActie} />
    <div className={`flex min-h-0 flex-1 ${groot ? "flex-col md:flex-row" : "flex-col"}`}>
      <div className="relative min-h-[260px] min-w-0 flex-1 bg-[#f7f9fc]">
        {geenWebgl ? <CanvasMelding>{GEEN_WEBGL}</CanvasMelding>
          : getekend && <TekenGrens><Tekenaar model={getekend.model} posities={getekend.posities} context={context} zichtbaar={zichtbaar}
            inpassen={inpassen || undefined} rand={kettingRand(ketting, bereik, bronnen)} cameraRef={camera} bedieningRef={bediening} bedekking={bedekking} onKies={(id) => kies(id, false)} onFout={() => setGeenWebgl(true)} /></TekenGrens>}
        <CanvasStand opBereik={opBereik} fout={fout} laadfase={laadfase} kennisgraaf={bereik === "kennisgraaf"} getekend={!!getekend} />
        {/* Bediening zweeft over het canvas; de lege ruimte ertussen laat klikken door naar de graaf. */}
        {getekend && <GraafBediening bedekking={bedekking} stand={stand} model={model} verborgen={context.verborgen} gekozen={gekozen}
          terug={!!(gekozen && focus)} benaming={benaming} dekking={ongedekt.size > 0} begrippen={heeftBegrippen} relaties={heeftRelaties}
          onKies={kies} onWijs={wijsAan} onBereik={wisselBereik} onNaarAntwoord={naarAntwoord}
          onAllesInBeeld={() => { kies(null); bediening.current?.pasIn(); }} onGroot={onGroot} />}
      </div>
      {/* De inspector heeft één scrollvak (de details erin); deze schil geeft alleen de hoogte door. Een
          tweede scrollvak eromheen slikte het muiswiel: met `overscroll-behavior: contain` op elke
          scroller gaf het binnenste, dat niets te scrollen had, het wiel niet door. */}
      <GraafZijbalk groot={groot} zijbalkIn={zijbalkIn} onWissel={wisselZijbalk} gekozenData={gekozenData}>
        <GraafInspector key={gekozen ?? ""} model={model} id={gekozen} smal={!groot}
          detail={detail} info={info} element={element} doelen={inspectorDoelen(focus, hoofd)}
          ongedekt={lagen.dekking ? ongedektBij(dekking, gekozen) : undefined}
          hoofdactie={actie} laadt={!!gekozen && laadtBij === gekozen}
          groepen={groepen} telling={tel}
          onCentreer={() => gekozen && bediening.current?.focus(gekozen)}
          onSluit={() => kies(null)}
          onHoofdactie={doeHoofdactie}
          vraag={vraagBijKnoop(vraagOnderwerp, gekozenData)}
          doelenKop={benaming.naam} extra={extraBijKnoop(bijKnoop, gekozen, gekozenData)}
          onKies={(id) => kies(id)} />
      </GraafZijbalk>
    </div>
  </div>;
}

type Model = ReturnType<typeof bouwModel>;
type Bronnen = GraafStand["bronnen"];
type Ketting = NonNullable<Bronnen>[number] | undefined;
type Focus = ReturnType<typeof focusVan> | null;

/** Waar de graaf over gaat, los van de schakelaar *Dit antwoord* / *Hele kennisgraaf*: de titel van het venster. */
function graafOnderwerp(model: Model, bronnen: Bronnen, ketting: Ketting): string {
  const doelen = ketting?.doelen ?? [];
  if (ketting && doelen.length > 1) {
    return `${doelen.length} ${ketting.knopen.some((k) => k.soort === "deel" && doelen.includes(k.id)) ? "delen en bepalingen" : "bepalingen"}`;
  }
  if (doelen[0] && model.hasNode(doelen[0])) return model.getNodeAttribute(doelen[0], "naam");
  if (bronnen && bronnen.length > 1) return clusterOmschrijving(bronnen);
  const hoofd = bronnen?.[0];
  return (hoofd && model.hasNode(hoofd.artikel_iri) ? model.getNodeAttribute(hoofd.artikel_iri, "naam") : hoofd?.doel.label) ?? "de bepaling";
}

/** Het hele artikel kan erbij zolang het er niet staat: de stap tussen de ketting en de hele kennisgraaf. */
function heelArtikelVan(bronnen: Bronnen, ketting: Ketting): string | null {
  return ketting && !bronnen?.some((d) => !d.keten && d.artikel_iri === ketting.artikel_iri) ? ketting.artikel_iri : null;
}

/** De gekozen markering van het paneel gaat voor; anders de eigen keuze, zolang die nog bestaat (na een annotatiewijziging
 *  kan een markering weg zijn). */
function gekozenKnoop(model: Model, actiefElementId: string | undefined, selectie: string | null): string | null {
  const actieveKnoop = actiefElementId ? `element:${actiefElementId}` : null;
  if (actieveKnoop && model.hasNode(actieveKnoop)) return actieveKnoop;
  return selectie && model.hasNode(selectie) ? selectie : null;
}

/** Het element van een gekozen markering; zolang de tekst van het anker laadt, wacht `useMarkeringElement`. */
function markeringVan(data: KnoopData | undefined): string | undefined {
  return data?.soort === "markering" ? data.element_id || undefined : undefined;
}

/** Ruimte rond de ketting van één bron in het eigen bereik, zodat de rand niet tegen de bediening valt. */
function kettingRand(ketting: Ketting, bereik: Bereik, bronnen: Bronnen): number | undefined {
  return ketting && bereik === "antwoord" && bronnen?.length === 1 ? 72 : undefined;
}

function ongedektBij(dekking: Record<string, string[]> | undefined, gekozen: string | null): string[] | undefined {
  return gekozen ? dekking?.[gekozen] : undefined;
}

function extraBijKnoop(bijKnoop: ((k: KnoopData & { id: string }) => ReactNode) | undefined, gekozen: string | null,
  data: KnoopData | undefined): ReactNode {
  return bijKnoop && gekozen && data ? bijKnoop({ ...data, id: gekozen }) : undefined;
}

/** Over het canvas: de laadbalk bij een wissel van bereik (de vorige kaart blijft eronder zichtbaar), of wat het tekenen
 *  in dit bereik tegenhoudt, midden op het canvas, met de weg terug. */
function CanvasStand({ opBereik, fout, laadfase, kennisgraaf, getekend }: {
  opBereik: boolean; fout: GraafStand["fout"]; laadfase: GraafStand["laadfase"]; kennisgraaf: boolean; getekend: boolean;
}) {
  if (fout?.tekst === NIEUWE_BUILD_TEKST) return <CanvasNieuweBuild />;
  if (fout) {
    return <CanvasMelding rol="alert"><span data-testid="graaf-fout">{fout.tekst}</span>{" "}
      <MeldingActie onClick={fout.herstel}>Opnieuw proberen</MeldingActie></CanvasMelding>;
  }
  return opBereik ? null : <Laadbalk fase={laadfase} kennisgraaf={kennisgraaf} over={getekend} />;
}

/** De tekst voor de inspector: van de gekozen bepaling, of bij een markering van haar anker. Alleen bepalingen: de tekst
 *  van een heel hoofdstuk of een regeling past niet in een inspector. */
function tekstBronVan(model: Model, gekozen: string | null, data: KnoopData | undefined): string | null {
  if (!gekozen || !data) return null;
  if (data.soort === "markering") return ankerVan(model, gekozen) ?? null;
  return ["artikel", "lid", "onderdeel"].includes(data.soort) ? gekozen : null;
}

/** Wat de kennisgraaf over een bronknoop weet; een markering of klasse staat niet in de BWB-graaf, een niet-geïmporteerde
 *  bepaling evenmin. */
function inKennisgraaf(gekozen: string | null, data: KnoopData | undefined): string | null {
  return gekozen && data && !["markering", "klasse", "extern", "begrip"].includes(data.soort) ? gekozen : null;
}

/** De doelen in de kop van de inspector: wat de nadruk heeft, anders de eerste bepaling. */
function inspectorDoelen(focus: Focus, hoofd: NonNullable<Bronnen>[number] | undefined): string[] {
  if (focus) return [...focus.doelen];
  return hoofd ? [hoofd.doel.bron_iri] : [];
}

/** *Vraag Lex* bij de gekozen knoop; niet bij een klasse, een begrip of een impliciete partij. */
function vraagBijKnoop(vraag: ((k: KnoopData) => Onderwerp | undefined) | undefined, data: KnoopData | undefined) {
  if (!vraag || !data || data.soort === "klasse" || data.soort === "begrip" || data.soort === "impliciet") return undefined;
  return vraag(data);
}

/** De kop boven de graaf: de titel met de telling, en wat de kaart wel en niet toont. */
function GraafKop({ stand, model, onderwerp, getekend, opBereik, tel, focus, ketting, heelArtikel, herkomst, benaming, weergave,
  metTelling, kopActie }: {
  stand: GraafStand; model: Model; onderwerp: string; getekend: boolean; opBereik: boolean; tel: ReturnType<typeof telling>;
  focus: Focus; ketting: Ketting; heelArtikel: string | null; herkomst?: string; benaming: GraafContext; weergave?: NodeWeergave;
  /** In `TekeningVenster` staat het onderwerp in de titel van het venster: hier dan alleen de telling. */
  metTelling: boolean; kopActie?: ReactNode;
}) {
  const { bronnen, bereik, laadErbij, laadtBij, melding } = stand;
  const hoofd = bronnen?.[0];
  const titel = bereik === "kennisgraaf" ? "de hele kennisgraaf" : onderwerp;
  const hoofdNaam = hoofd && model.hasNode(hoofd.artikel_iri) ? model.getNodeAttribute(hoofd.artikel_iri, "naam") : "het eerste artikel";
  const opAntwoord = opBereik && bereik === "antwoord";
  return (
    <div className="flex shrink-0 items-center gap-3 border-b border-line px-5 py-2.5">
    <div className="min-w-0 flex-1">
      {metTelling
        ? getekend && <p className="text-xs text-muted" data-testid="graaf-telling">{tellingTekst(tel)}</p>
        : <h2 className="text-sm font-semibold text-lint">
          {bereik === "kennisgraaf" ? "De hele kennisgraaf" : `Samenhang van ${titel}`}
          {getekend && <span className="ml-2 text-xs font-normal text-muted" data-testid="graaf-telling">{tellingTekst(tel)}</span>}
        </h2>}
      {ketting && opAntwoord && <p className="mt-1 text-xs text-muted" data-testid="graaf-keten-zin">
        {ketenZin(ketting, herkomst === "eerste_bron")}{" "}
        {heelArtikel && <button type="button" data-testid="graaf-heel-artikel" disabled={!!laadtBij} onClick={() => void laadErbij(heelArtikel)}
          className="focus-ring rounded text-lint underline disabled:opacity-50">Toon het hele artikel</button>}</p>}
      {focus && !(ketting && bereik === "antwoord") && opBereik && <p className="mt-1 text-xs text-muted" data-testid="graaf-focus">Nadruk op {benaming.focus}{" "}
        ({aantal(focus.doelen.size, "deel of bepaling", "delen en bepalingen")}<span className="hidden sm:inline">, met wat eronder valt en waarnaar het verwijst</span>)<span className="hidden sm:inline">; de rest staat gedimd op de kaart</span>.</p>}
      {hoofd && !hoofd.verwijzingen_beschikbaar && <p className="mt-1 text-xs text-muted">Verwijzingen zijn nu niet beschikbaar; je ziet de bronstructuur en de annotaties.</p>}
      {bronnen?.some((d) => d.afgekapt) && <p className="mt-1 text-xs text-muted">Er zijn meer verwijzingen dan getoond; de eerste 200 per richting staan in beeld.</p>}
      {weergave && bronnen && bronnen.length > 1 && bereik === "antwoord" && <p className="mt-1 text-xs text-muted">De tekst en de annotatie in het paneel gaan over {hoofdNaam}; een knoop uit een ander artikel opent dat artikel in het paneel.{bronnen.some(isDeelCluster) ? " Een hoofdstuk of afdeling staat er met zijn artikelen; open een artikel voor leden, annotaties en verwijzingen." : ""}</p>}
      {stand.nietGeladen > 0 && <p className="mt-1 text-xs text-muted">{aantal(stand.nietGeladen, "deel is", "delen zijn")} niet geladen.</p>}
      {melding && <p role="alert" className="mt-1 text-xs text-fout" data-testid="graaf-melding">{melding}</p>}
    </div>
    {kopActie}
    </div>
  );
}

/** De bediening die over het canvas zweeft: zoeken en het bereik linksboven, de weg terug eronder, lagen en legenda
 *  linksonder, het beeld rechtsonder. De lege ruimte ertussen laat klikken door naar de graaf. */
function GraafBediening({ bedekking, stand, model, verborgen, gekozen, terug, benaming, dekking, begrippen, relaties, onKies, onWijs,
  onBereik, onNaarAntwoord, onAllesInBeeld, onGroot }: {
  bedekking: React.RefObject<HTMLDivElement | null>; stand: GraafStand; model: Model; verborgen: ReadonlySet<string>; gekozen: string | null;
  /** Zolang er een keuze is: de weg terug naar het begin, onder het zoekveld. */
  terug: boolean; benaming: GraafContext; dekking: boolean; begrippen: boolean; relaties: boolean;
  onKies: (id: string | null) => void; onWijs: (id: string | null) => void; onBereik: (b: Bereik) => void;
  onNaarAntwoord: () => void; onAllesInBeeld: () => void; onGroot?: () => void;
}) {
  const { bereik, lagen, setLagen, markering, setMarkering, lagenOpen, setLagenOpen, aangeraakt } = stand;
  return (
    <div ref={bedekking} className="pointer-events-none absolute inset-0 flex flex-col justify-between p-3">
      <div className="flex flex-col items-start gap-2">
      <div className="flex w-full items-start justify-between gap-2">
        <GraafZoek model={model} verborgen={verborgen} gekozen={gekozen} onKies={(id) => onKies(id)} onWijs={onWijs} />
        {/* Zonder antwoord (`/graaf`) is er alleen de hele kennisgraaf: dan geen schakelaar. */}
        {stand.metAntwoord && <div role="group" aria-label="Wat de graaf toont" className="pointer-events-auto flex shrink-0 rounded-knop border border-line bg-paper/95 p-0.5 shadow-kaart">
          {/* Mobiel kort, zodat het zoekveld ernaast leesbaar blijft; de volle naam staat in het label. */}
          {(["antwoord", "kennisgraaf"] as const).map((b) => <button key={b} type="button" aria-pressed={bereik === b}
            aria-label={b === "antwoord" ? benaming.naam : "Hele kennisgraaf"}
            onClick={() => onBereik(b)}
            className={`focus-ring min-h-8 rounded-knop-xs px-3 text-xs coarse:min-h-11 ${bereik === b ? "bg-lint text-paper" : "text-muted hover:text-lint"}`}>
            <span className="sm:hidden">{b === "antwoord" ? benaming.kort : "Alles"}</span>
            <span className="hidden sm:inline">{b === "antwoord" ? benaming.naam : "Hele kennisgraaf"}</span></button>)}
        </div>}
      </div>
      {terug && <button type="button" onClick={onNaarAntwoord} data-testid="graaf-terug"
        className="focus-ring pointer-events-auto flex min-h-8 shrink-0 items-center gap-1.5 rounded-knop border border-line bg-paper/95 px-3 text-xs text-lint shadow-kaart hover:bg-surface coarse:min-h-11">
        <Terug />Terug naar {benaming.terug}</button>}
      </div>
      <div className="flex items-end justify-between gap-2">
        <GraafLagen lagen={lagen} open={lagenOpen} onOpen={setLagenOpen}
          onWissel={(l) => setLagen((oud) => ({ ...oud, [l]: !oud[l] }))}
          dekking={dekking} begrippen={begrippen} relaties={relaties} markering={{ waarde: markering, onKies: setMarkering }} />
        <GraafHint klaar={aangeraakt} terug={benaming.terug} />
        <GraafBeeld onTerug={onAllesInBeeld} onGroot={onGroot} />
      </div>
    </div>
  );
}

/** De zijbalk met de inspector: onder de graaf, of naast de vergrote graaf. Breed is hij in te klappen tot een strook,
 *  met een greep op zijn linkerrand. */
function GraafZijbalk({ groot, zijbalkIn, onWissel, gekozenData, children }: {
  groot: boolean; zijbalkIn: boolean; onWissel: () => void; gekozenData?: KnoopData; children: ReactNode;
}) {
  const breedte = zijbalkIn ? "md:w-10" : "md:w-[22rem] lg:w-[26rem] xl:w-[28rem]";
  return (
    <div data-testid="graaf-zijbalk" className={`relative flex shrink-0 flex-col border-t border-line bg-paper ${!groot ? "max-h-[45%]"
      : `max-h-[40dvh] md:max-h-none md:border-l md:border-t-0 ${breedte}`}`}>
      {groot && <button type="button" onClick={onWissel} aria-expanded={!zijbalkIn}
        aria-label={zijbalkIn ? "Zijbalk uitklappen" : "Zijbalk inklappen"} title={zijbalkIn ? "Zijbalk uitklappen" : "Zijbalk inklappen"}
        className="focus-ring absolute -left-3 top-1/2 z-10 hidden h-12 w-6 -translate-y-1/2 items-center justify-center rounded-knop border border-line bg-paper text-muted shadow-kaart hover:text-lint md:flex">
        <ChevronOmlaag className={zijbalkIn ? "rotate-90" : "-rotate-90"} /></button>}
      {groot && zijbalkIn && gekozenData && <div className="hidden flex-col items-center pt-4 md:flex">
        <span className="h-3 w-3 rounded-full border border-black/10" style={{ background: eigenKleur(gekozenData) }}
          title={`Gekozen: ${gekozenData.naam}`} data-testid="graaf-zijbalk-keuze" />
      </div>}
      <div className={`flex min-h-0 flex-1 flex-col ${groot && zijbalkIn ? "md:hidden" : ""}`}>
        {children}
      </div>
    </div>
  );
}

/** Zolang er niets te tekenen is: wat er gebeurt en hoe ver het is. Verschijnt pas na een kort moment,
 *  zodat een layout uit de cache geen flits van een balk geeft. */
function Laadbalk({ fase, kennisgraaf, over }: { fase: GraafStand["laadfase"]; kennisgraaf: boolean; over: boolean }) {
  const procent = fase.fase === "layout" ? Math.round(fase.fractie * 100) : null;
  const tekst = fase.fase === "ophalen" ? (kennisgraaf ? "Hele kennisgraaf ophalen…" : "Graaf ophalen…")
    : fase.fase === "layout" ? `Layout berekenen – ${procent} %` : "Tekenen…";
  return <div className={`absolute inset-0 flex items-center justify-center p-6 ${over ? "bg-[#f7f9fc]/70" : ""}`} data-testid="graaf-laadbalk">
    <div className="w-full max-w-xs animate-verschijn space-y-2 rounded-kaart border border-line bg-paper/95 p-4 shadow-kaart">
      <p className="text-xs text-muted" aria-hidden="true">{tekst}</p>
      <Meter percentage={procent} label={tekst} />
    </div>
  </div>;
}
