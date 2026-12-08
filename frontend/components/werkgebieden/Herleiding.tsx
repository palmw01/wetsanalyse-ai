"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { FilterChip, KeuzeRij } from "@/components/ui/FilterChip";
import { LaadStand } from "@/components/ui/LaadStand";
import { Leeg } from "@/components/ui/Leeg";
import { Lijst, LijstRij, StatusLabel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { Groep, Kaart } from "@/components/ui/Pagina";
import { Uitklap } from "@/components/ui/Uitklap";
import { ExportKnop } from "@/components/werkplek/ExportKnop";
import { aantal } from "@/lib/aantal";
import { exportHerleiding, foutTekst, herleiding } from "@/lib/api";
import {
  INGANGEN, SCHAKEL_LABEL, rijHref, schakelHref, schakelMeta,
  type Herleiding as HerleidingData, type HerleidingRij, type Ingang, type Schakel,
} from "@/lib/herleiding";

const WAT = "De herleiding";
const FORMATEN = [
  { formaat: "csv" as const, label: "CSV", uitleg: "één regel per schakel, van het resultaat tot de bepaling" },
];

/** De tab *Herleiding* van het analysedossier (G4, plan methode-gaten fase 3 §4): elk begrip, elke regel, elk open punt
 *  en elke scenariostap met de keten tot zijn bron, per soort of per scenario. Een rij zonder bron staat bovenaan.
 *  Alleen lezen: de tab start Lex niet; een vraag over een rij stel je in het gesprek. */
export function Herleiding({ werkgebiedId }: { werkgebiedId: string }) {
  const [ingang, setIngang] = useState<Ingang>("soort");
  const [lading, setLading] = useState(0);
  const sleutel = `${werkgebiedId}:${ingang}:${lading}`;
  // Wat geladen is hoort bij één sleutel: na een andere ingang staat er een laadstand, niet de vorige herleiding.
  const [stand, setStand] = useState<{ sleutel: string; data?: HerleidingData; fout?: string } | null>(null);
  const [exportFout, setExportFout] = useState<string | null>(null);
  const laad = useCallback(() => setLading((n) => n + 1), []);

  useEffect(() => {
    let levend = true;
    herleiding(werkgebiedId, ingang).then((d) => { if (levend) setStand({ sleutel, data: d }); })
      .catch((e) => levend && setStand({ sleutel, fout: foutTekst(e, `${WAT} kon niet worden geladen.`) }));
    return () => { levend = false; };
  }, [werkgebiedId, ingang, sleutel]);

  const huidig = stand?.sleutel === sleutel ? stand : null;
  const data = huidig?.data ?? null;
  const fout = huidig?.fout ?? null;

  return (
    <Kaart titel="Herleiding" telling={data?.telling.rijen} data-herleiding={ingang}
      toelichting="Elk resultaat van de analyse tot de bepaling waarop het rust. De herleiding volgt uit wat er ligt; ze wordt niet apart bewaard."
      acties={<span data-herleiding-csv><ExportKnop titel="Herleiding" formaten={FORMATEN} onFout={setExportFout}
        onDownload={() => exportHerleiding(werkgebiedId, ingang)} /></span>}>
      <KeuzeRij label="Ingang" rol="tablist" className="mb-3">
        {INGANGEN.map((i) => (
          <FilterChip key={i.key} rol="tab" gekozen={ingang === i.key} onKies={() => setIngang(i.key)}
            data-herleiding-ingang={i.key}>{i.label}</FilterChip>
        ))}
      </KeuzeRij>
      {exportFout && <Melding type="waarschuwing" compact className="mb-2">{exportFout}</Melding>}
      {!data ? <LaadStand wat={WAT} fout={fout} onOpnieuw={laad} skelet="rijen" /> : (
        <>
          <p className="mb-3 text-sm text-muted" data-herleiding-telling>
            {aantal(data.telling.rijen, "resultaat", "resultaten")}
            {data.telling.zonder_bron > 0 && `, waarvan ${aantal(data.telling.zonder_bron, "zonder bron", "zonder bron")}`}
            {data.telling.rust_op_contextbron > 0
              && `; ${aantal(data.telling.rust_op_contextbron, "rust", "rusten")} op een contextbron`}.
          </p>
          {data.groepen.some((g) => g.rijen.length) ? (
            <div className="space-y-4">
              {data.groepen.filter((g) => g.rijen.length).map((g) => (
                <Groep key={`${g.soort}:${g.id}`} kop={g.label} telling={g.rijen.length} label={g.label}
                  data-herleiding-groep={g.id}>
                  {g.rijen.map((r) => <Rij key={`${r.soort}:${r.id}`} werkgebiedId={werkgebiedId} rij={r} />)}
                </Groep>
              ))}
            </div>
          ) : (
            <Leeg kader>
              {ingang === "scenario"
                ? "Nog geen juridische scenario's om te herleiden."
                : "Nog geen begrippen, regels, open punten of scenariostappen om te herleiden."}
            </Leeg>
          )}
        </>
      )}
    </Kaart>
  );
}

function Rij({ werkgebiedId, rij }: { werkgebiedId: string; rij: HerleidingRij }) {
  const href = rijHref(werkgebiedId, rij);
  return (
    <LijstRij className="px-4" data-herleiding-rij={rij.id} data-zonder-bron={rij.zonder_bron || undefined}
      titel={href ? <Link href={href} className="focus-ring rounded font-semibold text-lint hover:underline">{rij.label}</Link>
        : <span className="font-semibold">{rij.label}</span>}
      meta={[SCHAKEL_LABEL[rij.soort], rij.stand, aantal(rij.bronnen.length, "bron", "bronnen")].filter(Boolean).join(" · ")}
      status={<>
        {rij.zonder_bron && <StatusLabel toon="geel" uitleg="Geen keten van dit resultaat eindigt bij een bepaling."
          data-label-zonder-bron>zonder bron</StatusLabel>}
        {rij.rust_op_contextbron.length > 0 && <StatusLabel toon="geel"
          uitleg={`Rust op een bron met de rol context: ${rij.rust_op_contextbron.join(", ")}.`}>op contextbron</StatusLabel>}
      </>}>
      {rij.ketens.length > 0 && (
        <Uitklap className="mt-2" samenvatting={aantal(rij.ketens.length, "keten", "ketens")} data-herleiding-ketens>
          <Lijst label={`De ketens van ${rij.label}`} className="mt-1">
            {rij.ketens.map((k, i) => <Keten key={i} werkgebiedId={werkgebiedId} keten={k} />)}
          </Lijst>
        </Uitklap>
      )}
    </LijstRij>
  );
}

function Keten({ werkgebiedId, keten }: { werkgebiedId: string; keten: Schakel[] }) {
  const bron = keten.at(-1)?.soort === "bronnode";
  return (
    <li className="py-2" data-herleiding-keten>
      <ol aria-label={bron ? "Keten tot de bron" : "Keten zonder bron"} className="flex flex-wrap items-baseline gap-x-1.5 gap-y-1 text-xs">
        {keten.map((s, i) => {
          const href = schakelHref(werkgebiedId, s);
          const meta = schakelMeta(s);
          return (
            <li key={`${s.soort}:${s.id}:${i}`} className="flex items-baseline gap-1.5" data-schakel={s.soort}>
              {i > 0 && <span aria-hidden className="text-faint">›</span>}
              <span className="text-muted">{SCHAKEL_LABEL[s.soort]}</span>
              {href
                ? <Link href={href} className="focus-ring rounded text-lint hover:underline [overflow-wrap:anywhere]">{s.label}</Link>
                : <span className="text-ink [overflow-wrap:anywhere]">{s.label}</span>}
              {meta && <span className="text-muted">({meta})</span>}
            </li>
          );
        })}
      </ol>
    </li>
  );
}
