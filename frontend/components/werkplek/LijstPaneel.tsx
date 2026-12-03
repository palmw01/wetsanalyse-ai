"use client";

// Eén lijst van een lijstcommando (`/regelingen`, `/klassen`, `/werkgebieden`, `/connectors`, `/graaf`), naast het gesprek.
// Elke lijst op dezelfde manier: zoeken, sorteren op een kenmerk, en de rijen als `GroepRij` met de kenmerken eronder. Er
// is geen weergave per commando: wat een rij toont, staat in de lijst zelf (`lib/lijst.ts`, de spiegel van
// `bronmodel.lijsten`). De inhoud komt uit het bericht, zoals een overzicht: graph-qa bouwde haar zonder model.

import { useMemo, useState } from "react";

import { FilterChip, KeuzeRij } from "@/components/ui/FilterChip";
import { Input } from "@/components/ui/Field";
import { Leeg } from "@/components/ui/Leeg";
import { KlasseLabel, StatusLabel } from "@/components/ui/Lijst";
import { Groep, GroepRij } from "@/components/ui/Pagina";
import {
  filterRijen, isBekendeKlasse, lijstAantal, metaRegel, sorteerbaar, sorteerRijen, waardeTekst, type Lijst, type LijstRij,
} from "@/lib/lijst";
import { bronHref } from "@/lib/url";
import { projectPad } from "@/lib/werkgebiedPaden";

/** Het label van een rij: een JAS-klasse in haar kleur, of een stand met zijn toon. */
function RijStatus({ rij }: { rij: LijstRij }) {
  const l = rij.label;
  if (!l) return null;
  if (l.klasse && isBekendeKlasse(l.klasse)) return <KlasseLabel klasse={l.klasse} />;
  return <StatusLabel toon={l.toon}>{l.tekst || l.klasse}</StatusLabel>;
}

function Rij({ lijst, rij, onOpenDocument }: { lijst: Lijst; rij: LijstRij; onOpenDocument?: (id: string, titel: string) => void }) {
  const meta = metaRegel(lijst, rij);
  const sub = [rij.sub, meta].filter(Boolean).join(" · ");
  // Een werkgebied opent zijn pagina; een regeling is een link naar wetten.overheid.nl (een hele regeling opent niet als
  // tab, een bepaling wel: het overzicht doet hetzelfde).
  const extern = rij.doel?.soort === "bron" ? bronHref(rij.doel.jci || rij.doel.id) : undefined;
  // Een eigen document (`/documenten`) opent als tab naast het gesprek.
  const document = rij.doel?.soort === "document" ? rij.doel.id : undefined;
  const titel = extern
    ? <a href={extern} target="_blank" rel="noopener noreferrer" className="underline underline-offset-2">{rij.titel}</a>
    : rij.titel;
  return (
    <GroepRij data-lijst-rij={rij.id} titel={titel} sub={sub || undefined} status={<RijStatus rij={rij} />}
      href={rij.doel?.soort === "werkgebied" ? projectPad(rij.doel.id) : undefined}
      onOpen={document && onOpenDocument ? { doe: () => onOpenDocument(document, rij.titel), label: `Open ${rij.titel}` } : undefined} />
  );
}

/** `onOpenDocument`: een rij van `/documenten` opent het document als tab naast het gesprek. */
export function LijstPaneel({ lijst, onOpenDocument }: { lijst: Lijst; onOpenDocument?: (id: string, titel: string) => void }) {
  const [zoek, setZoek] = useState("");
  const [sortering, setSortering] = useState("");
  const kenmerken = useMemo(() => sorteerbaar(lijst), [lijst]);
  const rijen = useMemo(() => sorteerRijen(filterRijen(lijst, zoek), sortering), [lijst, zoek, sortering]);
  const zoekbaar = lijst.rijen.length > 5;
  return (
    <div data-testid="lijst" data-lijst={lijst.soort} className="space-y-4 text-sm text-ink">
      {(zoekbaar || kenmerken.length > 0) && (
        <div className="space-y-2">
          {zoekbaar && (
            <Input type="search" value={zoek} onChange={(e) => setZoek(e.target.value)} aria-label={`Zoek in ${lijst.titel.toLowerCase()}`}
              placeholder="Zoeken…" data-lijst-zoek />
          )}
          {kenmerken.length > 0 && (
            <KeuzeRij label="Sorteren">
              <FilterChip gekozen={!sortering} onKies={() => setSortering("")}>Standaard</FilterChip>
              {kenmerken.map((k) => (
                <FilterChip key={k.sleutel} gekozen={sortering === k.sleutel} onKies={() => setSortering(k.sleutel)}
                  data-lijst-sorteer={k.sleutel}>{k.label}</FilterChip>
              ))}
            </KeuzeRij>
          )}
        </div>
      )}
      <Groep label={lijst.titel} kop={lijst.titel}
        telling={zoek.trim() ? `${rijen.length} van ${lijstAantal(lijst)}` : lijstAantal(lijst)}
        leeg={zoek.trim() ? `Geen ${lijst.eenheid[1]} met “${zoek.trim()}”.` : undefined}>
        {rijen.map((r) => <Rij key={r.id} lijst={lijst} rij={r} onOpenDocument={onOpenDocument} />)}
      </Groep>
      {!lijst.rijen.length && <Leeg>Er is niets te tonen.</Leeg>}
      <p className="text-xs text-muted" data-lijst-bron>
        {lijst.toelichting && <>{lijst.toelichting} </>}
        Uit {lijst.bron}{lijst.peildatum && <>, {waardeTekst(lijst.peildatum)}</>}. Zonder model: dezelfde vraag geeft
        dezelfde lijst.
      </p>
    </div>
  );
}
