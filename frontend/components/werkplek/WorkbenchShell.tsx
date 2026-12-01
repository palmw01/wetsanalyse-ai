"use client";

import { Melding, MELDING_ACTIE, MeldingActie } from "@/components/ui/Melding";
import { Opstellen } from "@/components/ui/Icoon";
import { InstellingenLink } from "@/components/instellingen/InstellingenLink";
import { INSTELLINGEN_PARAM } from "@/lib/instellingen";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useSession } from "next-auth/react";

import { AppSidebar } from "@/components/werkplek/AppSidebar";
import { Teststrook } from "@/components/werkplek/Teststrook";
import { ChatKop } from "@/components/werkplek/ChatKop";
import { SkipLink, HOOFDINHOUD_ID } from "@/components/ui/SkipLink";
import { leesStand, moetStarten, RONDLEIDING_VERSIE, START_PARAMETER, startUitUrl } from "@/lib/rondleiding";
import { maakDemoScene, type DemoScene } from "@/lib/rondleidingDemo";
import type { PaneelTab } from "@/components/annotaties/NodeAnnotatiePaneel";
import { MobieleTopbar, TOPBAR_KNOP } from "@/components/werkplek/MobieleTopbar";
import { WerkplekClient } from "@/components/werkplek/WerkplekClient";
import { foutTekst, getAccount, getVerbruik, verwijderGesprek, wijzigGesprek, zetRondleiding } from "@/lib/api";
import { metSpoor } from "@/lib/uiSpoor";
import { useRunStanden } from "@/lib/runStanden";
import { GESPREKKEN_GEWIJZIGD, gevolgVoorWerkplek, type GesprekkenGewijzigd } from "@/lib/gesprekkenGewijzigd";
import { kaleTitel, tabTitel } from "@/lib/tabTitel";
import { resetdatum, tokensKort } from "@/lib/tokenbudget";
import type { BeslissingType, Gesprek, GesprekSamenvatting, Verbruiksstand } from "@/lib/types";
import { onderwerpUitUrl } from "@/lib/vraagLex";
import { startVraagUitUrl } from "@/lib/werkgebied";

// De rondleiding rendert alleen bij `demo` – eerste bezoek of een expliciete klik. Statisch
// geïmporteerd zat hij (met TourBubbel) toch in de bundel van iedereen die de werkplek opent,
// terwijl de terugkerende gebruiker hem nooit ziet. `moetStarten`/`leesStand` blijven wél eager:
// die bepalen hierboven of er überhaupt iets te laden valt.
const Rondleiding = dynamic(
  () => import("@/components/rondleiding/Rondleiding").then((m) => m.Rondleiding),
  { ssr: false },
);

/** De volledige werkplek-app: links de sidebar (logo → chatgeschiedenis → instellingen/gebruiker),
 *  rechts het chatvenster. `activeId` stuurt de highlight; `mountKey` bepaalt wanneer het chatvenster
 *  vers remount (nieuw/openen) – een gesprek dat tijdens een lopende beurt een id krijgt, remount NIET
 *  (anders breekt de SSE-stream). Op mobiel wordt de sidebar een off-canvas drawer. */
export function WorkbenchShell({
  beginGesprekId = null,
}: {
  /** Gesprek dat bij binnenkomst open moet staan (deep-link vanuit het annotatie-overzicht). */
  beginGesprekId?: string | null;
} = {}) {
  const [gesprekken, setGesprekken] = useState<GesprekSamenvatting[]>([]);
  const [activeId, setActiveId] = useState<string | null>(beginGesprekId);
  // Het werkgebied hoort bij het gesprek (spoor G1): een geopend gesprek neemt het zijne mee, uit de
  // lijst of uit het geladen gesprek. Een nieuw gesprek krijgt het van `?werkgebied=<id>` (*Vraag Lex*
  // op een werkgebiedpagina, of *Nieuw gesprek* bij een groep) en wordt er bij de eerste beurt aan
  // gekoppeld. Een expliciete keuze (verplaatsen, een werkgebied dat Lex net samenstelde) staat in
  // `gekozenWg` en gaat vóór; op de native `replaceState` alleen leunen bleek niet genoeg.
  const zoek = useSearchParams();
  const [gekozenWg, setGekozenWg] = useState<{ id: string | null } | null>(null);
  const [geladen, setGeladen] = useState<Gesprek | null>(null);
  const actief = gesprekken.find((g) => g.id === activeId);
  const geladenActief = geladen && geladen.id === activeId ? geladen : null;
  const werkgebiedId = gekozenWg
    ? gekozenWg.id
    : activeId
      ? (actief?.werkgebied_id ?? geladenActief?.werkgebied_id) || null
      : werkgebiedUitUrl(zoek.get("werkgebied"));
  const gearchiveerd = Boolean(actief ? actief.gearchiveerd : geladenActief?.gearchiveerd);
  // *Vraag Lex* van buiten de werkplek (`?vraag=<soort>:<id>&vraag_label=…`, F3b): de chip staat klaar
  // in een vers gesprek. Eén keer gelezen en meteen uit de URL gehaald – herladen zet hem niet opnieuw;
  // het werkgebied blijft in de URL.
  const [beginOnderwerp] = useState(() => onderwerpUitUrl(zoek));
  // *Samenstellen met Lex* vanuit het overzicht Werkgebieden (`?start=werkgebied`): de vraag staat klaar
  // in het invoerveld, versturen doet de analist. Ook één keer gelezen.
  const [beginInvoer] = useState(() => startVraagUitUrl(zoek));
  // *Start de rondleiding* in de instellingen: ook één keer gelezen.
  const [beginRondleiding] = useState(() => startUitUrl(zoek));
  useEffect(() => {
    if (beginOnderwerp === null && beginInvoer === null && !beginRondleiding) return;
    const url = new URL(window.location.href);
    for (const naam of ["vraag", "vraag_label", "vraag_veld", "vraag_bron", "vraag_connector", "vraag_stuk", "start", START_PARAMETER]) url.searchParams.delete(naam);
    window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
  }, [beginOnderwerp, beginInvoer, beginRondleiding]);
  const [mountKey, setMountKey] = useState(0);
  const [drawerOpen, setDrawerOpen] = useState(false);
  // Verhoogd zodra de chat een gesprek aanmaakte: de sidebar bezit de lijst en haalt hem dan opnieuw.
  const [verversSignaal, setVerversSignaal] = useState(0);
  // *Bronnen* in de chatkop: het venster opent de bronnen van het werkgebied naast het gesprek.
  const [bronnenSignaal, setBronnenSignaal] = useState(0);
  // Een mislukte hernoem- of verwijderactie mag de werkplek niet blokkeren, maar hoort ook niet stil
  // te blijven: zonder melding is "de nieuwe naam staat er niet" niet te onderscheiden van "de naam
  // is niet aangeslagen", en blijft een gesprek na een bevestigde verwijdering gewoon staan.
  const [fout, setFout] = useState<string | null>(null);
  // De rondleiding draait op een eigen mount van het chatvenster met een voorbeeldscène erin. Zo
  // hoeft het echte gesprek niets van de demo te weten: bij het afsluiten verdwijnt deze mount en
  // hydrateert de gewone werkplek zichzelf weer uit de api.
  const [demo, setDemo] = useState<DemoScene | null>(null);
  const [demoArtefact, setDemoArtefact] = useState(false);
  const [demoBeslissingen, setDemoBeslissingen] = useState(0);
  const [laatsteBeslissing, setLaatsteBeslissing] = useState<BeslissingType | null>(null);
  // Staat de werkplek op slot? De rondleiding bepaalt dat per stap: in een stap die om een handeling
  // vraagt moet de knop eronder juist bereikbaar blijven.
  const [achtergrondSlot, setAchtergrondSlot] = useState(false);
  const [demoOpenSignaal, setDemoOpenSignaal] = useState(0);
  const [demoSluitSignaal, setDemoSluitSignaal] = useState(0);
  // De tab van het voorbeeldpaneel die de stap aanwijst (Tekst, Diagram, Graaf).
  const [demoTab, setDemoTab] = useState<PaneelTab | undefined>(undefined);
  const { data: session } = useSession();
  const isBeheerder = session?.user?.role === "beheerder";
  // De verbruiksstand: voedt de meterregel in de sidebar, de waarschuwingsstrook en de blokkade van
  // de invoerbalk. Eén bron voor die drie, zodat ze niet uit elkaar kunnen lopen.
  const [verbruik, setVerbruik] = useState<Verbruiksstand | null>(null);
  const [strookGesloten, setStrookGesloten] = useState(false);

  // Welke gesprekken zijn bezig of hebben een nieuw antwoord (E6): de stip in de sidebar en de tabtitel. Niet in de
  // rondleiding: die toont een voorbeeldlijst, en een echte stip ertussen zou verwarren.
  const runStanden = useRunStanden(activeId, verversSignaal);
  const basisTitel = useRef<string | null>(null);
  useEffect(() => {
    basisTitel.current ??= kaleTitel(document.title);
    const zet = () => {
      const gewenst = tabTitel(basisTitel.current ?? kaleTitel(document.title), runStanden);
      if (document.title !== gewenst) document.title = gewenst;
    };
    zet();
    // Next zet de titel uit de metadata soms ná dit effect (gestreamde metadata, een navigatie): dan stond "Bezig · …"
    // er even en was hij daarna weg. Verandert de titel buiten ons om, dan is dat de nieuwe basis en zetten we hem opnieuw.
    const waarnemer = new MutationObserver(() => {
      const nu = document.title;
      if (nu === tabTitel(basisTitel.current ?? "", runStanden)) return;
      basisTitel.current = kaleTitel(nu);
      zet();
    });
    waarnemer.observe(document.head, { subtree: true, childList: true, characterData: true });
    return () => waarnemer.disconnect();
  }, [runStanden.bezig, runStanden.klaarVerborgen]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => {
    if (basisTitel.current !== null) document.title = basisTitel.current;
  }, []);

  const laadVerbruik = useCallback(async () => {
    try {
      setVerbruik(await getVerbruik());
    } catch {
      /* Stil: de meter is een hulpmiddel, geen blokkade van het scherm. */
    }
  }, []);

  useEffect(() => {
    // Bij binnenkomst, en daarna elke minuut als vangnet. De echte verversing is event-gedreven
    // (na een beurt, hieronder) – dit interval vangt alleen het geval dat er elders is verbruikt.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void laadVerbruik();
    // Niet in een verborgen tabblad: tien open tabbladen hielden anders elk minuut de api (en een
    // op nul geschaalde replica) wakker. Wordt het tabblad weer zichtbaar, dan meteen bijwerken.
    const id = setInterval(() => {
      if (!document.hidden) void laadVerbruik();
    }, 60_000);
    const bijZicht = () => {
      if (!document.hidden) void laadVerbruik();
    };
    document.addEventListener("visibilitychange", bijZicht);
    return () => {
      clearInterval(id);
      document.removeEventListener("visibilitychange", bijZicht);
    };
  }, [laadVerbruik]);

  function startRondleiding() {
    setDemoArtefact(false);
    setDemoBeslissingen(0);
    setLaatsteBeslissing(null);
    setDemoOpenSignaal(0);
    setDemoTab(undefined);
    setDemo(maakDemoScene());
  }

  // Staat de knop op het startscherm? `null` tot de api antwoordt, zodat wie hem uit heeft hem niet even ziet
  // opflitsen. Weg gaat hij alleen op eigen keuze: het vinkje aan het eind van de rondleiding, of de instellingen.
  // Antwoordt de api niet, dan staat hij er: de knop is onschuldig en een nieuwe gebruiker heeft hem nodig.
  const [rondleidingKnop, setRondleidingKnop] = useState<boolean | null>(null);
  const aanbodGedaan = useRef(false);
  // Staan de instellingen over de werkplek heen (`?instellingen=`), dan leeft dit component door. Bij het sluiten opnieuw
  // lezen: daar kan de knop net veranderd zijn.
  const inInstellingen = useSearchParams().has(INSTELLINGEN_PARAM);

  // Eerste bezoek aan de werkplek: de rondleiding biedt zichzelf aan. Bewust hier en niet in een
  // effect verderop – dit is het enige scherm waar hij iets kan aanwijzen. Bewust in een effect en
  // niet in een lazy initializer: `localStorage` bestaat niet tijdens de server-render.
  useEffect(() => {
    if (inInstellingen) return;
    let weg = false;
    const klaar = (aangeboden: number | null, knop: boolean) => {
      if (weg) return;
      setRondleidingKnop(knop);
      if (aanbodGedaan.current) return;
      aanbodGedaan.current = true;
      if (beginRondleiding || moetStarten(leesStand(), aangeboden)) startRondleiding();
    };
    getAccount().then((a) => klaar(a.rondleiding_aangeboden ?? null, a.rondleiding_knop !== false), () => klaar(null, true));
    return () => { weg = true; };
  }, [inInstellingen, beginRondleiding]);

  const rondleidingAfgehandeld = useCallback(() => {
    // Stil: lukt dit niet, dan biedt hij zich op een andere computer nog één keer aan.
    zetRondleiding({ aangeboden: RONDLEIDING_VERSIE }).catch(() => {});
  }, []);

  /** Het vinkje aan het eind van de rondleiding. Lukt het opslaan niet, dan springt het terug. */
  const zetKnop = useCallback((aan: boolean) => {
    setRondleidingKnop(aan);
    zetRondleiding({ knop: aan }).catch(() => setRondleidingKnop(!aan));
  }, []);

  function nieuwGesprek(werkgebied: string | null = null) {
    setActiveId(null);
    setGekozenWg({ id: werkgebied });
    setMountKey((k) => k + 1);
    setDrawerOpen(false);
    zetGesprekInUrl(null, werkgebied);
  }

  function openGesprek(id: string) {
    setActiveId(id);
    setGekozenWg(null);
    setMountKey((k) => k + 1);
    setDrawerOpen(false);
    zetGesprekInUrl(id, gesprekken.find((g) => g.id === id)?.werkgebied_id || null);
  }

  // Gesprekken die in de instellingen in één keer weggingen of naar het archief verhuisden: de sidebar haalt zijn lijst
  // opnieuw, en was het open gesprek erbij, dan blijft de werkplek leeg achter (zoals bij `onVerwijderd`). Via een ref,
  // zodat de luisteraar één keer hangt en toch het open gesprek van nu ziet.
  const bijGesprekkenGewijzigd = useRef<(d: GesprekkenGewijzigd) => void>(() => {});
  useEffect(() => {
    bijGesprekkenGewijzigd.current = (d) => {
      setVerversSignaal((s) => s + 1);
      if (gevolgVoorWerkplek(d, activeId).sluit) nieuwGesprek();
    };
  });
  useEffect(() => {
    const bij = (e: Event) => bijGesprekkenGewijzigd.current((e as CustomEvent<GesprekkenGewijzigd>).detail);
    window.addEventListener(GESPREKKEN_GEWIJZIGD, bij);
    return () => window.removeEventListener(GESPREKKEN_GEWIJZIGD, bij);
  }, []);

  // Wat de werkplek als laatste in de URL zette (`schrijfUrl`). Het instellingenvenster sluit met Terug
  // (`sluitInstellingen`), en dan komt het adres van vóór het openen terug: met een gesprek dat je intussen in het
  // venster verwijderde. Bij `popstate` zet de werkplek daarom haar eigen stand terug, zodat herladen niet een gesprek
  // probeert te openen dat er niet meer is. Alleen op de werkplek zelf: Terug naar een andere pagina blijft ongemoeid.
  const urlStand = useRef<{ gesprek: string | null; werkgebied: string | null } | null>(null);
  useEffect(() => {
    const bij = () => {
      const stand = urlStand.current;
      if (!stand || window.location.pathname !== "/workbench") return;
      const url = new URL(window.location.href);
      if (url.searchParams.get("gesprek") === stand.gesprek && url.searchParams.get("werkgebied") === stand.werkgebied) return;
      for (const [naam, waarde] of [["gesprek", stand.gesprek], ["werkgebied", stand.werkgebied]] as const) {
        if (waarde) url.searchParams.set(naam, waarde);
        else url.searchParams.delete(naam);
      }
      window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
    };
    window.addEventListener("popstate", bij);
    return () => window.removeEventListener("popstate", bij);
  }, []);

  /** Het open gesprek archiveren, verplaatsen of verwijderen vanuit de chatkop. Daarna haalt de
   *  sidebar zijn lijst opnieuw; een fout landt in dezelfde strook als die van de sidebar. */
  async function archiveerActief(a: boolean) {
    if (!activeId) return;
    try {
      await metSpoor("gesprek_archiveren", () => wijzigGesprek(activeId, { gearchiveerd: a }));
      setVerversSignaal((n) => n + 1);
    } catch (e) {
      setFout(`Het gesprek is niet ${a ? "gearchiveerd" : "hersteld"}. ${foutTekst(e)}`);
    }
  }

  async function hernoemActief(titel: string) {
    if (!activeId) return;
    try {
      await metSpoor("gesprek_hernoemen", () => wijzigGesprek(activeId, { titel }));
      setVerversSignaal((n) => n + 1);
    } catch (e) {
      setFout(`De nieuwe naam is niet opgeslagen. ${foutTekst(e)}`);
    }
  }

  async function verplaatsActief(w: string) {
    if (!activeId) return;
    try {
      await metSpoor("gesprek_verplaatsen", () => wijzigGesprek(activeId, { werkgebied_id: w }));
      setGekozenWg({ id: w || null });
      zetWerkgebiedInUrl(w || null);
      setVerversSignaal((n) => n + 1);
    } catch (e) {
      setFout(`Het gesprek is niet verplaatst. ${foutTekst(e)}`);
    }
  }

  async function verwijderActief() {
    if (!activeId) return;
    try {
      await metSpoor("gesprek_verwijderen", () => verwijderGesprek(activeId));
      nieuwGesprek();
      setVerversSignaal((n) => n + 1);
    } catch (e) {
      setFout(`Het gesprek is niet verwijderd. ${foutTekst(e)}`);
    }
  }

  // Het chatvenster maakte zojuist (bij de eerste beurt) een gesprek aan → highlight bijwerken zónder
  // remount, en de lijst verversen zodat het bovenaan verschijnt.
  function gesprekAangemaakt(id: string) {
    // Het gesprek is net gekoppeld aan het werkgebied van dit moment; de lijst weet dat pas na het
    // verversen, en tot dan zou de context anders even wegvallen.
    setGekozenWg({ id: werkgebiedId });
    setActiveId(id);
    setVerversSignaal((n) => n + 1);
    zetGesprekInUrl(id);
  }

  /** Het actieve gesprek hoort in de URL: anders opende herladen een leeg gesprek (of weer het
   *  gesprek uit de oorspronkelijke deep-link), en was een gesprek niet te bookmarken.
   *
   *  Bewust de native `history.replaceState` en geen `router.replace`: die laatste rendert de
   *  server-pagina opnieuw, terwijl hier alleen het adres hoeft mee te bewegen – het venster zelf
   *  wisselt al in lokale state. Next houdt `useSearchParams` in de pas met deze native aanroep.
   *  `replace` en geen `push`: van gesprek wisselen is geen stap die je met Terug ongedaan maakt, net
   *  als de weergavewissel op `/annotaties`. Een meegekomen `?annotatie=` hoort bij het vorige
   *  gesprek en gaat weg. */
  /** Een werkgebied dat Lex net samenstelde of dat uit een overzicht kwam: de werkplek gaat erin
   *  verder, en een gesprek dat al bestaat hoort er voortaan bij. */
  function zetWerkgebied(id: string | null) {
    setGekozenWg({ id });
    zetWerkgebiedInUrl(id);
    if (activeId) {
      void wijzigGesprek(activeId, { werkgebied_id: id ?? "" })
        .then(() => setVerversSignaal((n) => n + 1))
        .catch((e) => setFout(`Het gesprek is niet aan het werkgebied gekoppeld. ${foutTekst(e)}`));
    }
  }

  function zetWerkgebiedInUrl(id: string | null) {
    const url = new URL(window.location.href);
    if (id) url.searchParams.set("werkgebied", id);
    else url.searchParams.delete("werkgebied");
    schrijfUrl(url);
  }

  /** De ene schrijver van het adres van de werkplek: `replace`, en onthouden wat er staat (`urlStand`). */
  function schrijfUrl(url: URL) {
    window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
    urlStand.current = { gesprek: url.searchParams.get("gesprek"), werkgebied: url.searchParams.get("werkgebied") };
  }

  /** Het actieve gesprek hoort in de URL: anders opende herladen een leeg gesprek (of weer het
   *  gesprek uit de oorspronkelijke deep-link), en was een gesprek niet te bookmarken.
   *
   *  Bewust de native `history.replaceState` en geen `router.replace`: die laatste rendert de
   *  server-pagina opnieuw, terwijl hier alleen het adres hoeft mee te bewegen – het venster zelf
   *  wisselt al in lokale state. `replace` en geen `push`: van gesprek wisselen is geen stap die je
   *  met Terug ongedaan maakt, net als de weergavewissel op `/annotaties`. Een meegekomen
   *  `?annotatie=` hoort bij het vorige gesprek en gaat weg; het werkgebied volgt het gesprek. */
  function zetGesprekInUrl(id: string | null, werkgebied?: string | null) {
    const url = new URL(window.location.href);
    url.searchParams.delete("annotatie");
    if (id) url.searchParams.set("gesprek", id);
    else url.searchParams.delete("gesprek");
    if (werkgebied !== undefined) {
      if (werkgebied) url.searchParams.set("werkgebied", werkgebied);
      else url.searchParams.delete("werkgebied");
    }
    schrijfUrl(url);
  }

  // Uit de lijst, anders uit het geladen gesprek: een gearchiveerd gesprek staat pas in de lijst als het archief open is.
  const actieveTitel = (actief?.titel ?? geladenActief?.titel) || "Nieuw gesprek";

  return (
    <div className="relative flex h-full flex-col">
      <SkipLink />
      {/* Waar zit ik? Deze strook staat bovenaan de schil en niet in de globale sitekop: die verbergt zichzelf op de
          werkplek, dus juist waar je de hele dag werkt, zag je hem dan nooit. Wegklikbaar voor de rest van de login. */}
      <Teststrook />

      {/* Tokenbudget: één strook die twee standen kent. Hij wordt uit de SERVERSTAND afgeleid en
          niet uit een eerder gezette vlag, zodat hij niet kan blijven hangen als hij niet meer
          geldt – de klacht die mensen over Claude's "Approaching usage limit" hebben. Om diezelfde
          reden noemt hij het percentage én de resetdatum, in plaats van alleen dat er "een" limiet
          nadert. Wegklikken geldt voor deze sessie; bij 100% kan het niet, want dan is het geen
          waarschuwing meer maar de reden dat de invoer dicht is. */}
      {verbruik?.actief && verbruik.geblokkeerd && (
        <Melding type="fout" strook>
          <span className="font-semibold">Je tokenbudget is op.</span>{" "}
          Je kunt geen nieuwe vragen stellen tot {resetdatum(verbruik.reset_op)}.{" "}
          <InstellingenLink tab="verbruik" className={MELDING_ACTIE}>
            Bekijk je verbruik
          </InstellingenLink>
        </Melding>
      )}
      {verbruik?.actief && !verbruik.geblokkeerd && verbruik.waarschuwing && !strookGesloten && (
        <Melding type="waarschuwing" strook>
          <span className="font-semibold">{verbruik.percentage}% van je tokenbudget gebruikt.</span>{" "}
          Nog {tokensKort(verbruik.resterend)} tokens tot {resetdatum(verbruik.reset_op)}.{" "}
          <MeldingActie onClick={() => setStrookGesloten(true)}>Sluiten</MeldingActie>
        </Melding>
      )}

      {fout && (
        <Melding type="fout" strook>
          {fout}{" "}
          <MeldingActie onClick={() => setFout(null)}>Sluiten</MeldingActie>
        </Melding>
      )}

      {/* Tijdens de rondleiding gaat de werkplek op slot: klikken vangt de dimlaag op, maar zonder
          `inert` tab je er alsnog naartoe en druk je Enter op "Nieuw gesprek". In de stap die om een
          handeling vraagt staat het slot uit — daar moet je de knop juist kunnen bereiken. */}
      <div className="flex min-h-0 flex-1" inert={achtergrondSlot}>
      <AppSidebar
        activeId={activeId}
        onNieuw={() => nieuwGesprek()}
        onNieuwInWerkgebied={(w) => nieuwGesprek(w)}
        onOpen={openGesprek}
        onVerplaatst={(id, w) => {
          if (id !== activeId) return;
          setGekozenWg({ id: w || null });
          zetWerkgebiedInUrl(w || null);
        }}
        onVerwijderd={(id) => {
          if (id === activeId) nieuwGesprek();
        }}
        onFout={setFout}
        onLijst={setGesprekken}
        verversSignaal={verversSignaal}
        drawerOpen={drawerOpen}
        onDrawerSluit={() => setDrawerOpen(false)}
        demoGesprekken={demo?.gesprekken}
        verbruik={verbruik}
        runStanden={demo ? undefined : runStanden.standen}
      />

      {/* Rechterkolom: mobiele topbar + chatvenster. `tabIndex={-1}` zodat de skip-link de focus
          hier echt neer kan zetten – zonder dat springt alleen de scrollpositie. */}
      <div id={HOOFDINHOUD_ID} tabIndex={-1} className="flex min-w-0 flex-1 flex-col outline-none">
        <MobieleTopbar
          titel={actieveTitel}
          onOpenSidebar={() => setDrawerOpen(true)}
          actie={
            <button
              type="button"
              onClick={() => nieuwGesprek()}
              aria-label="Nieuw gesprek"
              className={TOPBAR_KNOP}
            >
              <Opstellen className="text-2xl" />
            </button>
          }
        />

        {!demo && (activeId || werkgebiedId) && (
          <ChatKop
            titel={actieveTitel}
            gesprekId={activeId}
            werkgebiedId={werkgebiedId}
            gearchiveerd={gearchiveerd}
            onArchiveer={(a) => void archiveerActief(a)}
            onVerplaats={(w) => void verplaatsActief(w)}
            onVerwijder={() => void verwijderActief()}
            onHernoem={hernoemActief}
            onBronnen={() => setBronnenSignaal((n) => n + 1)}
          />
        )}

        {demo ? (
          <WerkplekClient
            key="rondleiding"
            demo={demo}
            initialGesprekId={null}
            onGesprekAangemaakt={() => {}}
            onGewijzigd={() => {}}
            demoOpenSignaal={demoOpenSignaal}
            demoSluitSignaal={demoSluitSignaal}
            demoTab={demoTab}
            onDemoArtefact={setDemoArtefact}
            onDemoBeslissing={(type) => {
              setDemoBeslissingen((n) => n + 1);
              setLaatsteBeslissing(type);
            }}
          />
        ) : (
          <WerkplekClient
            key={mountKey}
            initialGesprekId={activeId}
            werkgebiedId={werkgebiedId}
            onNieuwGesprek={() => nieuwGesprek(werkgebiedId ?? null)}
            onOpenGesprek={openGesprek}
            // Alleen het venster waarmee de pagina opende; een nieuw gesprek start niets.
            beginOnderwerp={mountKey === 0 && !beginGesprekId ? beginOnderwerp : null}
            beginInvoer={mountKey === 0 && !beginGesprekId ? beginInvoer : null}
            onVerlaatWerkgebied={() => zetWerkgebied(null)}
            onKiesWerkgebied={zetWerkgebied}
            onGesprekGeladen={setGeladen}
            bronnenSignaal={bronnenSignaal}
            onGesprekAangemaakt={gesprekAangemaakt}
            onGewijzigd={() => setVerversSignaal((n) => n + 1)}
            onRondleiding={rondleidingKnop ? startRondleiding : undefined}
            verbruik={verbruik}
            // Na een beurt is de stand net veranderd; wachten op het minuut-interval zou de meter
            // achter laten lopen op precies het moment dat de gebruiker ernaar kijkt.
            onBeurtKlaar={() => void laadVerbruik()}
          />
        )}
      </div>
      </div>

      {demo && (
        <Rondleiding
          onAchtergrondSlot={setAchtergrondSlot}
          isBeheerder={isBeheerder}
          artefactOpen={demoArtefact}
          beslissingen={demoBeslissingen}
          laatsteBeslissing={laatsteBeslissing}
          onOpenArtefact={() => setDemoOpenSignaal((n) => n + 1)}
          onSluitArtefact={() => setDemoSluitSignaal((n) => n + 1)}
          onTab={setDemoTab}
          onKlaar={() => setDemo(null)}
          onAfgehandeld={rondleidingAfgehandeld}
          knopZichtbaar={rondleidingKnop !== false}
          onKnop={zetKnop}
        />
      )}
    </div>
  );
}

/** Alleen een geldig werkgebied-id; al het andere is geen context (de api kent de vorm ook zo). */
function werkgebiedUitUrl(waarde: string | null): string | null {
  return waarde && /^[A-Za-z0-9-]{1,64}$/.test(waarde) ? waarde : null;
}
