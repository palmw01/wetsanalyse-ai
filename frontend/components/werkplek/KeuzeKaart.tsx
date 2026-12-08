"use client";

import { useEffect, useId, useRef, useState, type HTMLAttributes, type ReactNode } from "react";
import { kandidaatNaam } from "@/lib/annotatie";
import { stapLabel } from "@/lib/bepalingLabel";
import type { AgentKandidaat, AgentKeuze, KandidaatStand } from "@/lib/types";
import { knopKlasse } from "@/components/ui/Button";
import { StatusLabel } from "@/components/ui/Lijst";

/** De keuze uit de onderdelen van één bepaling (leden, of subbepalingen als 9.1), in de thread.
 *
 *  Volgt de vraagkaart van Claude: één lijst, met het toetsenbord te bedienen. Een klik op een
 *  regel, het vinkje of spatie selecteert; "Annoteer geselecteerde" annoteert de selectie als één
 *  reeks – elk onderdeel met een eigen laag. Een klik start dus nooit zelf een run: het vinkje is
 *  een klein doel, en een misklik ernaast kostte een beurt aan budget. Enter annoteert de selectie,
 *  of zonder selectie het onderdeel onder de cursor. Per onderdeel staat hoe ver het werk is, zodat
 *  je niet aanvinkt wat al af is.
 *
 *  Bij `keuze.soort === "bepaling"` (een dubbelzinnig artikelnummer) is er precies één te kiezen:
 *  geen vinkjes, en een klik kiest. */
export function KeuzeKaart({
  kandidaten, keuze, uitgeschakeld, onKies,
}: {
  kandidaten: AgentKandidaat[];
  keuze: AgentKeuze;
  /** Er loopt al een beurt of het budget is op: de keuze blijft leesbaar, maar niet te bedienen. */
  uitgeschakeld: boolean;
  /** Eén onderdeel → een gewone beurt; meer → een reeks. */
  onKies: (gekozen: AgentKandidaat[]) => void;
}) {
  const meer = keuze.soort === "onderdeel";
  // De onderdelen van één bepaling staan onder hun ouder: alleen de stap ("Lid 2", "1e streepje"). Een keuze tussen
  // bepalingen noemt de hele plek (`kandidaatNaam`).
  const naam = (k: AgentKandidaat) => (meer && stapLabel(k.bron_iri ?? "", k.label ?? "")) || kandidaatNaam(k);
  const [actief, setActief] = useState(0);
  const [selectie, setSelectie] = useState<Set<number>>(
    () => new Set(meer ? kandidaten.flatMap((k, i) => (k.gekozen ? [i] : [])) : []),
  );
  const lijstId = useId();
  const lijst = useRef<HTMLUListElement>(null);

  // De kaart verschijnt als antwoord op je vraag: de focus hoort erin, net als bij Claude.
  useEffect(() => {
    if (!uitgeschakeld) lijst.current?.focus({ preventScroll: true });
    // Alleen bij verschijnen; later niet de focus weggrijpen.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function wissel(i: number) {
    setSelectie((s) => {
      const n = new Set(s);
      if (n.has(i)) n.delete(i); else n.add(i);
      return n;
    });
  }
  const geselecteerd = kandidaten.filter((_, i) => selectie.has(i));
  const verstuur = (ks: AgentKandidaat[]) => { if (!uitgeschakeld && ks.length) onKies(ks); };
  const soortNaam = kandidaten.every((k) => k.soort === "Lid") ? "leden" : "onderdelen";

  return (
    <KeuzeKaartKader kop={keuze.ouder} telling={`${kandidaten.length} ${meer ? soortNaam : "mogelijkheden"}`}>
      <ul
        ref={lijst}
        id={lijstId}
        role="listbox"
        aria-label={meer ? `Kies ${soortNaam} om te annoteren` : "Kies de bepaling"}
        aria-multiselectable={meer || undefined}
        aria-activedescendant={`${lijstId}-${actief}`}
        aria-disabled={uitgeschakeld || undefined}
        tabIndex={uitgeschakeld ? -1 : 0}
        onKeyDown={(e) => {
          if (uitgeschakeld) return;
          if (e.key === "ArrowDown") { e.preventDefault(); setActief((i) => Math.min(i + 1, kandidaten.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setActief((i) => Math.max(i - 1, 0)); }
          else if (e.key === "Home") { e.preventDefault(); setActief(0); }
          else if (e.key === "End") { e.preventDefault(); setActief(kandidaten.length - 1); }
          else if (e.key === " " && meer) { e.preventDefault(); wissel(actief); }
          else if (e.key === "Enter") {
            e.preventDefault();
            verstuur(geselecteerd.length ? geselecteerd : [kandidaten[actief]]);
          }
        }}
        className="max-h-80 overflow-y-auto p-1 outline-none focus-visible:ring-2 focus-visible:ring-lint/40"
      >
        {kandidaten.map((k, i) => (
          <li
            key={k.bron_iri ?? `${k.bwbId}|${k.artikel}|${k.lid ?? ""}`}
            id={`${lijstId}-${i}`}
            role="option"
            aria-selected={meer ? selectie.has(i) : i === actief}
            onMouseEnter={() => setActief(i)}
            onClick={() => { if (uitgeschakeld) return; if (meer) wissel(i); else verstuur([k]); }}
            className={`flex cursor-pointer items-start gap-3 rounded-lg px-3 py-2 text-left ${
              i === actief ? "bg-lint/[0.06]" : ""} ${uitgeschakeld ? "cursor-not-allowed opacity-50" : ""}`}
          >
            {meer && (
              <input
                type="checkbox"
                tabIndex={-1}
                checked={selectie.has(i)}
                disabled={uitgeschakeld}
                aria-label={`Selecteer ${naam(k)}`}
                onClick={(e) => e.stopPropagation()}
                onChange={() => wissel(i)}
                className="mt-0.5 h-4 w-4 shrink-0 accent-lint"
              />
            )}
            <span className="min-w-0 flex-1">
              <span className="flex items-center gap-2">
                <span className="text-sm font-medium text-ink">{naam(k)}</span>
                {k.stand && <StandBadge stand={k.stand} />}
              </span>
              {k.fragment && <span className="mt-0.5 block line-clamp-2 text-xs text-muted">{k.fragment}</span>}
            </span>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-center gap-2 border-t border-line px-3 py-2">
        {meer && keuze.alles && (
          <button type="button" disabled={uitgeschakeld} onClick={() => setSelectie(new Set(kandidaten.map((_, i) => i)))}
            className={`focus-ring ${knopKlasse("secondary", "sm")}`}>
            Alle {soortNaam}
          </button>
        )}
        {meer && (
          <button type="button" disabled={uitgeschakeld || !geselecteerd.length} onClick={() => verstuur(geselecteerd)}
            className={knopKlasse("primary", "sm")}>
            Annoteer geselecteerde ({geselecteerd.length})
          </button>
        )}
        {meer && geselecteerd.length > 0 && <Samenvatting gekozen={geselecteerd} />}
        {/* Op een telefoon een eigen regel: de hint duwt dan geen knop weg. */}
        <span className="basis-full text-2xs text-faint sm:ml-auto sm:basis-auto">
          ↑↓ kiezen · Enter {meer ? (geselecteerd.length ? "annoteert selectie" : "annoteert dit onderdeel") : "annoteert"}{meer ? " · klik of spatie selecteert" : ""}
        </span>
      </div>
    </KeuzeKaartKader>
  );
}

/** Het kader van een keuze in het gesprek: de kaart met een kop en een telling. Eén vorm voor elke keuze die Lex
 *  voorlegt: de onderdelen van een bepaling (hierboven) en de open punten (`OpenPuntKeuzeKaart`). */
export function KeuzeKaartKader({ kop, telling, children, ...rest }: {
  kop?: ReactNode;
  telling?: string;
  children: ReactNode;
} & HTMLAttributes<HTMLDivElement>) {
  return (
    <div {...rest} className="mt-2 rounded-kaart border border-line bg-surface shadow-zacht">
      {kop && (
        <p className="border-b border-line px-4 py-2.5 text-sm font-medium text-ink">
          {kop}
          {telling && <span className="ml-2 text-xs font-normal text-muted">{telling}</span>}
        </p>
      )}
      {children}
    </div>
  );
}

const STAND_TEKST: Record<KandidaatStand["status"], (s: KandidaatStand) => string> = {
  nieuw: () => "nieuw",
  te_beoordelen: (s) => `${s.te_beoordelen} te beoordelen`,
  beoordeeld: () => "beoordeeld",
  afgerond: () => "afgerond",
};

function StandBadge({ stand }: { stand: KandidaatStand }) {
  // Zoals de documentstatus: te beoordelen geel, beoordeeld en afgerond groen, nieuw neutraal.
  const toon = stand.status === "te_beoordelen" ? "geel" : stand.status === "beoordeeld" || stand.status === "afgerond" ? "groen" : "neutraal";
  return <StatusLabel toon={toon} klein>{STAND_TEKST[stand.status](stand)}</StatusLabel>;
}

/** "3 gekozen · 2 nieuw · 1 al geannoteerd" – vóór het versturen, want elk onderdeel kost budget. */
function Samenvatting({ gekozen }: { gekozen: AgentKandidaat[] }) {
  const nieuw = gekozen.filter((k) => !k.stand || k.stand.status === "nieuw").length;
  const al = gekozen.length - nieuw;
  return (
    <span className="text-2xs text-muted">
      {gekozen.length} gekozen{nieuw && al ? ` · ${nieuw} nieuw · ${al} al geannoteerd` : al ? " · al geannoteerd" : ""}
    </span>
  );
}
