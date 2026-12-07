"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { FilterChip, KeuzeRij } from "@/components/ui/FilterChip";
import { Field, Select } from "@/components/ui/Field";
import { LaadStand } from "@/components/ui/LaadStand";
import { Leeg } from "@/components/ui/Leeg";
import { Lijst, Regel, Regels } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { Kaart } from "@/components/ui/Pagina";
import { PuntRij } from "@/components/werkgebieden/OpenPunten";
import { ExportKnop } from "@/components/werkplek/ExportKnop";
import { VraagLexKnop } from "@/components/werkplek/VraagLexKnop";
import { exportOpenPunten, foutTekst, lijstOpenPunten } from "@/lib/api";
import { aantal } from "@/lib/aantal";
import {
  AAN_LABEL, ADRES_LABEL, OPEN_PUNT_STATUS_LABEL, SOORT_KEUZES, aanSoorten, filterPunten, ordenPunten, telPer, vraagOnderwerp,
  type AanSoort, type Adres, type Geadresseerde, type OpenPunt, type OpenPuntSoort, type OpenPuntStatus, type PuntFilter,
} from "@/lib/openPunten";

const WAT = "De lijst van open punten";
const ADRESSEN: Adres[] = ["beleid", "wetgever", "intern"];
const LIJST_VOOR: { aan: Geadresseerde; uitleg: string }[] = [
  { aan: "beleid", uitleg: "Het ontbrekende uitvoeringsbeleid, met de vorm, en de keuzes die in een beleidsregel horen." },
  { aan: "wetgever", uitleg: "Wat de wet zelf open laat of tegenspreekt: een signaal voor wie de wet wijzigt." },
];
const FORMATEN = [
  { formaat: "pdf" as const, label: "PDF", uitleg: "de besloten punten, met de opmaak van het rapport" },
  { formaat: "md" as const, label: "Markdown", uitleg: "dezelfde lijst, om in een eigen document te plakken" },
];

/** Het artefact *Open punten* van een werkgebied (G1, plan methode-gaten): alles wat de analyse niet stil mag beslissen,
 *  over regels, begrippen, markeringen en deelvragen heen. Filteren op aan wie het gaat, de soort, de stand en waar het
 *  aan hangt; besluiten met dezelfde rij als op de regelkaart (`PuntRij`, één besluitroute). Wat besloten is voor het
 *  beleid of de wetgever gaat als eigen document naar buiten (G2). Een nieuw punt leg je vast bij het object zelf (de
 *  regel, het begrip, de markering) of laat je Lex voorstellen in het gesprek: maken gaat niet op het artefact. */
export function OpenPuntenLijst({ werkgebiedId, naam, alleenLezen = false }: {
  werkgebiedId: string;
  naam: string;
  alleenLezen?: boolean;
}) {
  const [punten, setPunten] = useState<OpenPunt[] | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  const [exportFout, setExportFout] = useState<string | null>(null);
  const [lading, setLading] = useState(0);
  const [f, setF] = useState<PuntFilter>({});
  const laad = useCallback(() => setLading((n) => n + 1), []);

  useEffect(() => {
    let levend = true;
    lijstOpenPunten(werkgebiedId, null, { labels: true })
      .then((p) => { if (levend) { setPunten(p); setFout(null); } })
      .catch((e) => levend && setFout(foutTekst(e, `${WAT} kon niet worden geladen.`)));
    return () => { levend = false; };
  }, [werkgebiedId, lading]);

  const perAdres = useMemo(() => telPer(punten ?? [], (p) => [p.geadresseerde ?? "intern"]), [punten]);
  const perAan = useMemo(() => telPer(punten ?? [], aanSoorten), [punten]);
  if (!punten) return <LaadStand wat={WAT} fout={fout} onOpnieuw={laad} skelet="rijen" />;

  const zichtbaar = ordenPunten(filterPunten(punten, f));
  const open = punten.filter((p) => p.status === "open").length;
  const zet = (nieuw: PuntFilter) => setF({ ...f, ...nieuw });
  return (
    <div className="space-y-4" data-open-punten-lijst>
      <Kaart titel="Open punten" telling={punten.length}
        toelichting={open ? `${aantal(open, "punt wacht", "punten wachten")} op een besluit van de jurist.`
          : "Wat de analyse niet stil mag beslissen, met het besluit."}>
        <KeuzeRij label="Aan wie" className="mb-3">
          <FilterChip gekozen={!f.adres} onKies={() => zet({ adres: "" })}>Alles ({punten.length})</FilterChip>
          {ADRESSEN.map((a) => (
            <FilterChip key={a} gekozen={f.adres === a} onKies={() => zet({ adres: a })} data-filter-adres={a}>
              {ADRES_LABEL[a]} ({perAdres[a] ?? 0})
            </FilterChip>
          ))}
        </KeuzeRij>
        <div className="mb-3 grid gap-3 sm:grid-cols-3">
          <Field label="Soort">
            <Select value={f.soort ?? ""} onChange={(e) => zet({ soort: e.target.value as OpenPuntSoort | "" })} data-filter-soort>
              <option value="">Alle soorten</option>
              {SOORT_KEUZES.map((s) => <option key={s.waarde} value={s.waarde}>{s.label}</option>)}
            </Select>
          </Field>
          <Field label="Stand">
            <Select value={f.status ?? ""} onChange={(e) => zet({ status: e.target.value as OpenPuntStatus | "" })} data-filter-stand>
              <option value="">Elke stand</option>
              {(Object.keys(OPEN_PUNT_STATUS_LABEL) as OpenPuntStatus[]).map((s) => (
                <option key={s} value={s}>{OPEN_PUNT_STATUS_LABEL[s]}</option>
              ))}
            </Select>
          </Field>
          <Field label="Waar het aan hangt">
            <Select value={f.aan ?? ""} onChange={(e) => zet({ aan: e.target.value as AanSoort | "" })} data-filter-aan>
              <option value="">Overal</option>
              {(Object.keys(AAN_LABEL) as AanSoort[]).filter((a) => perAan[a]).map((a) => (
                <option key={a} value={a}>{AAN_LABEL[a]} ({perAan[a]})</option>
              ))}
            </Select>
          </Field>
        </div>
        {zichtbaar.length ? (
          <Lijst label="Open punten van het werkgebied">
            {zichtbaar.map((p) => (
              <PuntRij key={p.id} punt={p} werkgebiedId={werkgebiedId} alleenLezen={alleenLezen} onGewijzigd={laad} metAanhaking
                vraag={<VraagLexKnop onderwerp={vraagOnderwerp(p, naam)} />} />
            ))}
          </Lijst>
        ) : (
          <Leeg kader>{punten.length
            ? "Geen open punten met deze filters."
            : "Nog geen open punten. Een punt leg je vast bij de regel, het begrip of de markering, of Lex stelt het voor in het gesprek."}</Leeg>
        )}
      </Kaart>
      <Kaart titel="Lijsten voor buiten"
        toelichting="Alleen wat de jurist besloot; wat nog open staat, telt het document mee maar staat er niet in.">
        {exportFout && <Melding type="waarschuwing" compact className="mb-2">{exportFout}</Melding>}
        <Regels className="text-sm" data-oplevering>
          {LIJST_VOOR.map(({ aan, uitleg }) => (
            <Regel key={aan} naam={ADRES_LABEL[aan]} data-oplevering-voor={aan}>
              <span className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <span className="text-muted">{uitleg}</span>
                <ExportKnop titel={`Open punten ${ADRES_LABEL[aan].toLowerCase()}`} formaten={FORMATEN}
                  onDownload={(formaat) => exportOpenPunten(werkgebiedId, aan, formaat === "pdf" ? "pdf" : "md")}
                  onFout={setExportFout} />
              </span>
            </Regel>
          ))}
        </Regels>
      </Kaart>
    </div>
  );
}
