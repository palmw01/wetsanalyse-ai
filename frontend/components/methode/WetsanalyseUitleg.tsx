"use client";

import { Button } from "@/components/ui/Button";
import { ChevronOmlaag, MateCirkel } from "@/components/ui/Icoon";
import { KlasseLabel, Regel, Regels, StatusLabel } from "@/components/ui/Lijst";
import { Uitklap } from "@/components/ui/Uitklap";
import { JAS_KLASSEN } from "@/lib/jas";
import {
  BRON, KLASSE_UITLEG, MATE_LABEL, STAPPEN, buren, stapMate, type Deelactiviteit, type Mate, type StapKey, type VensterStand,
} from "@/lib/wetsanalyseUitleg";
import { MethodePlaat } from "./MethodePlaat";

/** Wat een mate van steun betekent voor een hele stap, voor de voorleesnaam. */
const STAP_MATE: Record<Mate, string> = {
  ja: "Lex ondersteunt deze stap",
  deels: "Lex ondersteunt deze stap deels",
  nee: "Lex ondersteunt deze stap niet",
};

/** De processtroom bovenaan: de startactiviteiten en de zes hoofdactiviteiten als klikbare stappen op één lijn, altijd
 *  allemaal, ook wat Lex niet ondersteunt (besluit gebruiker 5 dec 2026). Het cirkeltje rechtsboven een bolletje zegt hoe
 *  ver Lex de stap ondersteunt (vol, half, leeg), met de legenda eronder; de tekst staat ook in de voorleesnaam. Op een
 *  telefoon staat alleen onder de gekozen stap een naam, zodat zeven stappen op één regel passen. Het bolletje is
 *  versiering; de knop is de rechthoek eromheen (een element met `focus-ring` is nooit rond, `app/knoppen.test.ts`). */
function Processtroom({ actief, onKies }: { actief: StapKey; onKies: (key: StapKey) => void }) {
  const index = STAPPEN.findIndex((s) => s.key === actief);
  return (
    <nav aria-label="Stappen van de methode" className="shrink-0 border-b border-line px-2 pb-2 pt-3 sm:px-5">
      <ol className="relative grid grid-cols-7" data-processtroom>
        {/* De lijn tussen de bolletjes: van het midden van de eerste tot het midden van de laatste. */}
        <span aria-hidden className="absolute left-[7%] right-[7%] top-[1.375rem] h-px bg-line" />
        {STAPPEN.map((s, i) => {
          const gekozen = s.key === actief;
          const mate = stapMate(s);
          return (
            <li key={s.key} className="relative flex justify-center">
              <button type="button" onClick={() => onKies(s.key)} aria-current={gekozen ? "step" : undefined}
                data-stap={s.key} data-mate={mate}
                className="focus-ring flex min-h-[44px] w-full flex-col items-center gap-1 rounded-knop px-0.5 py-1 text-center hover:bg-surface">
                <span aria-hidden
                  className={`relative flex h-7 w-7 items-center justify-center rounded-full border font-semibold tabular-nums ${s.nummer.length > 1 ? "text-3xs" : "text-xs"} ${
                    gekozen ? "border-lint bg-lint text-paper"
                      : i < index ? "border-lint bg-paper text-lint" : "border-line bg-paper text-muted"}`}>
                  {s.nummer}
                  <span className="absolute -right-1.5 -top-1 rounded-full bg-paper text-2xs leading-none text-lint">
                    <MateCirkel mate={mate} />
                  </span>
                </span>
                <span aria-hidden className={`text-2xs leading-tight sm:text-xs ${gekozen ? "font-semibold text-lint" : "hidden text-muted sm:inline"}`}>
                  {s.kortTitel}
                </span>
                <span className="sr-only">{s.soort}: {s.titel}. {STAP_MATE[mate]}.</span>
              </button>
            </li>
          );
        })}
      </ol>
      <Legenda className="mt-1.5 justify-center" />
    </nav>
  );
}

/** Wat het cirkeltje zegt: vol, half of leeg. Voor een schermlezer staat het al bij elke stap zelf. */
function Legenda({ className = "" }: { className?: string }) {
  return (
    <p className={`flex flex-wrap gap-x-3 gap-y-0.5 text-2xs text-muted ${className}`} aria-hidden data-mate-legenda>
      {(["ja", "deels", "nee"] as const).map((m) => (
        <span key={m} className="inline-flex items-center gap-1">
          <MateCirkel mate={m} className="text-lint" />{MATE_LABEL[m]}
        </span>
      ))}
    </p>
  );
}

/** Waar de uitleg op rust, onderaan de plaat en onder elke stap. */
function Bron() {
  return (
    <p className="mt-6 border-t border-line pt-3 text-xs text-muted" data-wetsanalyse-bron>
      Bron: {BRON.tekst}{" "}
      <a href={BRON.link.href} target="_blank" rel="noreferrer" className="focus-ring rounded text-lint underline">
        {BRON.link.label}
      </a>
      . De activiteiten lopen in de praktijk door elkaar en je past ze telkens op een klein deel van de wetgeving toe.{" "}
      {BRON.opmerking}
    </p>
  );
}

/** Of Lex een deelactiviteit ondersteunt: een label met het cirkeltje, en één zin hoe (of waar het werk dan gebeurt). */
function LexSteun({ deel }: { deel: Deelactiviteit }) {
  return (
    <p className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted" data-lex={deel.lex}>
      <StatusLabel toon={deel.lex === "nee" ? "neutraal" : "lint"} klein className="gap-1">
        <MateCirkel mate={deel.lex} />{MATE_LABEL[deel.lex]}
      </StatusLabel>
      <span>{deel.lexUitleg}</span>
    </p>
  );
}

/** Eén deelactiviteit: code en titel, één of twee zinnen, of Lex hem ondersteunt, en uitklapbaar wat erbij hoort. */
function Deel({ deel }: { deel: Deelactiviteit }) {
  const meer = Boolean(deel.detail?.length || deel.voorbeeld);
  return (
    <li className="py-3" data-deelactiviteit={deel.code || deel.titel}>
      <h4 className="flex items-baseline gap-2 text-sm font-semibold text-ink">
        {deel.code && <span className="tabular-nums text-lint">{deel.code}</span>}
        {deel.titel}
      </h4>
      <p className="mt-0.5 text-sm text-ink">{deel.kort}</p>
      <LexSteun deel={deel} />
      {deel.klassen && (
        <Uitklap samenvatting="De dertien JAS-klassen" className="mt-2" data-jas-klassen="">
          <ul className="mt-2 grid gap-2">
            {JAS_KLASSEN.map((k) => (
              <li key={k} className="grid gap-1 sm:grid-cols-[minmax(0,15rem)_1fr] sm:items-start sm:gap-3">
                <span><KlasseLabel klasse={k} klein className="whitespace-normal text-left" /></span>
                <span className="text-xs text-muted">{KLASSE_UITLEG[k]}</span>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted">Met <code>/klassen</code> zie je ze ook naast het gesprek, met de herkenningsvraag.</p>
        </Uitklap>
      )}
      {meer && (
        <Uitklap samenvatting={deel.detail?.length ? "Meer uitleg" : "Voorbeeld"} className="mt-2">
          {deel.detail && (
            <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-ink">
              {deel.detail.map((d) => <li key={d}>{d}</li>)}
            </ul>
          )}
          {deel.voorbeeld && (
            <p className="mt-1.5 border-l-2 border-line pl-3 text-sm text-ink">
              <span className="text-muted">Bijvoorbeeld: </span>{deel.voorbeeld}
            </p>
          )}
        </Uitklap>
      )}
    </li>
  );
}

/** De uitleg van de methode Wetsanalyse (`/wetsanalyse`). Eerst de overzichtsplaat (`MethodePlaat`, besluit gebruiker
 *  6 dec 2026): de hele methode in één beeld. Een klik zoomt in op een stap: dan bovenaan de processtroom met de
 *  startactiviteiten en de zes hoofdactiviteiten, en daaronder de uitleg van de gekozen stap, met *‹ Overzicht* terug naar
 *  de plaat. Alleen uitleg: hier start niets. De inhoud staat in `lib/wetsanalyseUitleg.ts`. */
export function WetsanalyseUitleg({ actief, onKies }: { actief: VensterStand; onKies: (stand: VensterStand) => void }) {
  if (actief === "overzicht") {
    return (
      <section aria-label="Overzicht van de methode" className="min-h-0 flex-1 overflow-y-auto px-4 py-4 sm:px-6"
        data-wetsanalyse-stap="overzicht">
        <MethodePlaat onKies={onKies} />
        <Legenda className="mt-4" />
        <Bron />
      </section>
    );
  }
  const stap = STAPPEN.find((s) => s.key === actief) ?? STAPPEN[0];
  const { vorige, volgende } = buren(stap.key);
  const kopId = `wetsanalyse-stap-${stap.key}`;
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <Processtroom actief={stap.key} onKies={onKies} />
      <section aria-labelledby={kopId} className="min-h-0 flex-1 overflow-y-auto px-4 py-4 sm:px-6" data-wetsanalyse-stap={stap.key}>
        <div className="max-w-2xl">
          <button type="button" onClick={() => onKies("overzicht")} data-naar-overzicht
            className="focus-ring -ml-1 mb-2 inline-flex min-h-[24px] items-center gap-1 rounded-knop px-1 text-xs text-lint hover:underline coarse:min-h-[44px]">
            <ChevronOmlaag className="rotate-90" />Overzicht
          </button>
          <p className="text-xs text-muted">{stap.soort}</p>
          <h3 id={kopId} className="font-display text-lg font-semibold text-lint">{stap.titel}</h3>
          <p className="mt-2 text-sm text-ink">{stap.inleiding}</p>

          <ul className="mt-2 divide-y divide-line">
            {stap.delen.map((d) => <Deel key={d.code || d.titel} deel={d} />)}
          </ul>

          <Regels className="mt-2 border-t border-line text-sm">
            <Regel naam="Levert op">{stap.oplevert}</Regel>
          </Regels>

          <div className="mt-4 flex items-center justify-between gap-2">
            {vorige
              ? <Button variant="secondary" size="sm" onClick={() => onKies(vorige.key as StapKey)}>‹ {vorige.kortTitel}</Button>
              : <span />}
            {volgende && <Button variant="secondary" size="sm" onClick={() => onKies(volgende.key as StapKey)}>{volgende.kortTitel} ›</Button>}
          </div>

          <Bron />
        </div>
      </section>
    </div>
  );
}
