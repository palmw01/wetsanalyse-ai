"use client";

import { ChevronOmlaag, Lagen, MateCirkel, MethodeIcoon, Richten } from "@/components/ui/Icoon";
import { KLIK_KAART } from "@/components/ui/Pagina";
import {
  MATE_LABEL, STAPPEN, UITGANGSPUNTEN, stapMate, type IcoonNaam, type Mate, type Stap, type StapKey,
} from "@/lib/wetsanalyseUitleg";

/** Een icoon in een getinte tegel: de vaste vorm van de plaat. Lagen en het vizier bestaan al; de rest zijn de
 *  methode-iconen (`MethodeIcoon` in `components/ui/Icoon.tsx`). */
function IcoonTegel({ icoon, groot = false }: { icoon: IcoonNaam | "herhalen"; groot?: boolean }) {
  return (
    <span aria-hidden className={`flex shrink-0 items-center justify-center rounded-knop bg-lint/[0.07] text-lint ${
      groot ? "h-11 w-11 text-2xl" : "h-8 w-8 text-lg"}`}>
      {icoon === "lagen" ? <Lagen /> : icoon === "richten" ? <Richten /> : <MethodeIcoon naam={icoon} />}
    </span>
  );
}

/** Hoe ver Lex een stap ondersteunt: het cirkeltje met de tekst, klein. */
function Steun({ mate }: { mate: Mate }) {
  return (
    <span className="inline-flex items-center gap-1 text-2xs text-muted" data-mate={mate}>
      <MateCirkel mate={mate} className="text-lint" />{MATE_LABEL[mate]}
    </span>
  );
}

/** Een pijl naar beneden tussen twee lagen van de plaat. */
const VERBINDING = (
  <div aria-hidden className="flex flex-col items-center py-1.5 text-line">
    <span className="h-3 w-px bg-line" />
    <ChevronOmlaag className="-mt-1 text-base text-muted" />
  </div>
);

/** De overzichtsplaat van de methode (besluit gebruiker 6 dec 2026): in één beeld de startactiviteiten, de zes
 *  hoofdactiviteiten, dat 2 tot en met 6 in iteraties lopen, en de drie uitgangspunten. Een klik op de start of een
 *  hoofdactiviteit zoomt in op die stap (`onKies`). Puur uitleg: hier start niets. */
export function MethodePlaat({ onKies }: { onKies: (key: StapKey) => void }) {
  const [start, ...hoofd] = STAPPEN as readonly Stap[];
  // De codes van de deelactiviteiten van een stap als bereik ("1a–1g"); leeg als de stap ze niet kent.
  const bereik = hoofd.map((s) => s.delen.map((d) => d.code).filter(Boolean)).map((c) => (c.length > 1 ? `${c[0]}–${c.at(-1)}` : ""));
  return (
    <div className="space-y-1" data-methode-plaat>
      <p className="mb-3 text-sm text-muted">De methode in één beeld. Kies een stap om in te zoomen.</p>

      {/* De startactiviteiten: één knop, met de vier activiteiten als tegels erin. */}
      <button type="button" onClick={() => onKies(start.key as StapKey)} data-plaat-stap={start.key}
        className={`${KLIK_KAART} block w-full p-4 text-left`}>
        <span className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
          <span className="font-display text-sm font-semibold text-ink">
            <span className="text-muted">{start.soort} · </span>{start.titel}
          </span>
          <Steun mate={stapMate(start)} />
        </span>
        <span className="mt-3 grid gap-2 min-[30rem]:grid-cols-2 sm:grid-cols-4">
          {start.delen.map((d) => (
            <span key={d.code} className="flex items-center gap-2 rounded-knop bg-surface/70 px-2 py-2" data-lex={d.lex}>
              {d.icoon && <IcoonTegel icoon={d.icoon} />}
              <span className="min-w-0 text-xs leading-snug text-ink">
                <span className="font-semibold text-lint">{d.code}</span> {d.titel}
              </span>
            </span>
          ))}
        </span>
      </button>

      {VERBINDING}

      {/* De zes hoofdactiviteiten. */}
      <div className="methode-plaat-schil">
      <ol className="methode-plaat-raster" aria-label="Hoofdactiviteiten">
        {hoofd.map((s, i) => (
          <li key={s.key} className="relative flex">
            {/* De stroom: een pijl naar de volgende kaart. Of hij te zien is (alleen binnen een rij), en waar, bepaalt de
                containerquery in `app/globals.css` (`.methode-plaat-raster`). */}
            <span aria-hidden data-plaat-pijl
              className="h-6 w-6 items-center justify-center rounded-full border border-line bg-paper text-xs text-muted">
              <ChevronOmlaag className="-rotate-90" />
            </span>
            <button type="button" onClick={() => onKies(s.key as StapKey)} data-plaat-stap={s.key}
              className={`${KLIK_KAART} flex w-full flex-col p-4 text-left`}>
              <span className="flex items-start justify-between gap-3">
                <IcoonTegel icoon={s.icoon} groot />
                <span aria-hidden className="font-display text-2xl font-semibold leading-none tabular-nums text-line">{s.nummer}</span>
              </span>
              <span className="mt-3 font-display text-sm font-semibold text-ink">
                <span className="sr-only">{s.soort}: </span>{s.titel}
              </span>
              <span className="mt-1 text-xs leading-snug text-muted">{s.samenvatting}</span>
              <span className="mt-auto flex items-center justify-between gap-2 pt-3">
                <Steun mate={stapMate(s)} />
                <span className="inline-flex items-center gap-0.5 text-2xs font-medium text-lint">
                  {bereik[i] || "Bekijk"}
                  <ChevronOmlaag className="-rotate-90" />
                </span>
              </span>
            </button>
          </li>
        ))}
      </ol>
      </div>

      {/* 2 tot en met 6 lopen in iteraties. */}
      <div className="mt-3 flex items-center gap-3 rounded-kaart border border-dashed border-lint/30 bg-lint/[0.03] px-4 py-3"
        data-plaat-iteratie>
        <span aria-hidden className="flex h-8 w-8 shrink-0 items-center justify-center text-lg text-lint"><MethodeIcoon naam="herhalen" /></span>
        <p className="text-xs leading-snug text-ink">
          <span className="font-semibold">Hoofdactiviteit 2 tot en met 6 lopen in iteraties</span>: per formulering of per
          groep formuleringen, vaak in één adem door, te beginnen bij de eerste gebeurtenis van het meest gangbare scenario.
        </p>
      </div>

      {VERBINDING}

      {/* De uitgangspunten bij elke stap. */}
      <section aria-labelledby="plaat-uitgangspunten" className="rounded-kaart border border-line p-4">
        <h4 id="plaat-uitgangspunten" className="font-display text-sm font-semibold text-ink">Bij elke stap</h4>
        <ul className="mt-3 grid gap-3 sm:grid-cols-3">
          {UITGANGSPUNTEN.map((u) => (
            <li key={u.titel} className="flex items-start gap-2.5">
              <IcoonTegel icoon={u.icoon} />
              <span className="min-w-0">
                <span className="block text-xs font-semibold text-ink">{u.titel}</span>
                <span className="block text-xs leading-snug text-muted">{u.tekst}</span>
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
