"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { AnnotatieOverzicht } from "@/components/annotaties/AnnotatieOverzicht";
import { AppSidebar } from "@/components/werkplek/AppSidebar";
import { MobieleTopbar } from "@/components/werkplek/MobieleTopbar";
import { Select } from "@/components/ui/Field";
import { Melding } from "@/components/ui/Melding";
import { SkipLink, HOOFDINHOUD_ID } from "@/components/ui/SkipLink";
import { lijstWerkgebieden } from "@/lib/api";
import { overzichtUrl, weergaveUitParam, type Weergave } from "@/lib/annotatieOverzicht";
import type { WerkgebiedSamenvatting } from "@/lib/types";

/** Het annotatie-overzicht: de annotaties los van de gesprekken waarin ze zijn gemaakt.
 *
 *  Dat zijn de GEDEELDE lagen: één laag per bronnode voor iedereen, zodat Lex een bepaling die al
 *  geannoteerd is niet opnieuw hoeft te doen. "Door mij bewerkt" beperkt de lijst
 *  tot de lagen waar je zelf iets aan deed – een laag heeft geen eigenaar, dus dat staat in de audit.
 *
 *  De lijst zelf is `AnnotatieOverzicht`, dezelfde als het artefact JAS-annotaties van een werkgebied. Deze schil
 *  voegt de sidebar toe en de keuze van een werkgebied; weergave en werkgebied staan in de URL, zodat terugbladeren
 *  en delen werken. */
export function AnnotatiesClient({ beginWeergave, beginWerkgebied = "" }: { beginWeergave: Weergave; beginWerkgebied?: string }) {
  const router = useRouter();
  const [weergave, setWeergave] = useState<Weergave>(beginWeergave);
  const [werkgebied, setWerkgebied] = useState(beginWerkgebied);
  const [werkgebieden, setWerkgebieden] = useState<WerkgebiedSamenvatting[] | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  // Onder `lg` is de sidebar een drawer. Zonder deze state was er op een smal scherm géén sidebar
  // én geen manier om er een te openen: geen gesprekken, geen account, geen uitloggen.
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    // De keuzelijst faalt stil: zonder werkgebieden is het overzicht er gewoon, zonder filter.
    lijstWerkgebieden().then(setWerkgebieden, () => setWerkgebieden([]));
  }, []);

  function naar(nieuweWeergave: Weergave, nieuwWerkgebied: string) {
    // `replace`, niet `push`: een wissel tussen twee weergaven van dezelfde lijst is geen stap in de
    // geschiedenis – anders moet je vijf keer terug om weg te komen.
    router.replace(overzichtUrl(nieuweWeergave, nieuwWerkgebied), { scroll: false });
  }

  function kiesWeergave(nieuw: Weergave) {
    setWeergave(nieuw);
    naar(nieuw, werkgebied);
  }

  function kiesWerkgebied(id: string) {
    // *Nog niet geannoteerd* bestaat alleen in een werkgebied.
    const w = id ? weergave : weergaveUitParam(weergave, false);
    setWerkgebied(id);
    setWeergave(w);
    naar(w, id);
  }

  const keuze = (
    <label className="inline-flex items-center gap-2 text-xs text-muted sm:ml-auto">
      Werkgebied
      <Select value={werkgebied} onChange={(e) => kiesWerkgebied(e.target.value)} data-werkgebied-filter
        aria-label="Werkgebied" className="w-full sm:w-64">
        <option value="">Alle werkgebieden</option>
        {(werkgebieden ?? []).map((w) => <option key={w.id} value={w.id}>{w.naam}</option>)}
        {werkgebied && werkgebieden && !werkgebieden.some((w) => w.id === werkgebied) && (
          <option value={werkgebied}>Dit werkgebied</option>
        )}
      </Select>
    </label>
  );

  return (
    <div className="relative flex h-screen h-[100dvh] flex-col overflow-hidden bg-surface">
      <SkipLink />
      <div className="flex min-h-0 flex-1">
        <AppSidebar
          activeId={null}
          onNieuw={() => router.push("/workbench")}
          onOpen={(id) => router.push(`/workbench?gesprek=${encodeURIComponent(id)}`)}
          onFout={setFout}
          drawerOpen={drawerOpen}
          onDrawerSluit={() => setDrawerOpen(false)}
        />

        <div className="flex min-w-0 flex-1 flex-col">
        <MobieleTopbar titel="Annotaties" onOpenSidebar={() => setDrawerOpen(true)} />
        <main id={HOOFDINHOUD_ID} tabIndex={-1} className="min-w-0 flex-1 overflow-y-auto outline-none">
          <div className="mx-auto w-full max-w-5xl px-5 py-6 pb-[max(1.5rem,env(safe-area-inset-bottom))]">
            <header className="mb-5">
              <h1 className="font-display text-lg font-semibold text-lint">Annotaties</h1>
              <p className="mt-1 text-sm text-muted">
                De JAS-annotaties per bepaling, gedeeld met iedereen – los van het gesprek waarin
                ze zijn gemaakt.
              </p>
            </header>
            {fout && <Melding type="fout" className="mb-4">{fout}</Melding>}
            <AnnotatieOverzicht key={werkgebied} werkgebiedId={werkgebied || undefined}
              weergave={weergave} onWeergave={kiesWeergave} extra={keuze} />
          </div>
        </main>
        </div>
      </div>
    </div>
  );
}
