"use client";

import { useCallback, useEffect, useState } from "react";

import { LaadStand } from "@/components/ui/LaadStand";
import { Leeg } from "@/components/ui/Leeg";
import { StatusLabel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { Groep, GroepRij, Kaart } from "@/components/ui/Pagina";
import { ExportKnop } from "@/components/werkplek/ExportKnop";
import { exportValidatiegevallen, foutTekst, haalValidatiegevallen } from "@/lib/api";
import { aantal } from "@/lib/aantal";
import { OORDEEL_LABEL, OORDEEL_TOON, gevalZin, perObject, type Validatiegevallen as Gevallen } from "@/lib/validatiegevallen";
import { begripPad, regelPad } from "@/lib/werkgebiedPaden";

const WAT = "Het overzicht van de validatiegevallen";
const FORMATEN = [
  { formaat: "csv" as const, label: "CSV", uitleg: "één rij per geval, om een toets of uitvoeringssysteem mee te voeden" },
  { formaat: "json" as const, label: "JSON", uitleg: "dezelfde gevallen, machineleesbaar, met schema" },
];

/** De beoordeelde voorbeelden van de regels en begrippen als validatiegevallen (G16, stap 1): een overzicht en een export.
 *  Alleen lezen; het oordeel valt op de regel of het begrip zelf. `goedgekeurd` zegt dat de regel of het begrip
 *  geaccordeerd is. */
export function Validatiegevallen({ werkgebiedId }: { werkgebiedId: string }) {
  const [data, setData] = useState<Gevallen | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  const [exportFout, setExportFout] = useState<string | null>(null);
  const [lading, setLading] = useState(0);
  const laad = useCallback(() => setLading((n) => n + 1), []);

  useEffect(() => {
    let levend = true;
    haalValidatiegevallen(werkgebiedId).then((d) => { if (levend) { setData(d); setFout(null); } })
      .catch((e) => levend && setFout(foutTekst(e, `${WAT} kon niet worden geladen.`)));
    return () => { levend = false; };
  }, [werkgebiedId, lading]);

  if (!data) return <LaadStand wat={WAT} fout={fout} onOpnieuw={laad} skelet="rijen" />;
  const groepen = perObject(data.gevallen);
  return (
    <Kaart titel="Validatiegevallen" telling={data.telling.totaal} className="mt-4" data-validatiegevallen
      toelichting={data.telling.totaal
        ? `De beoordeelde voorbeelden van regels en begrippen; ${aantal(data.telling.goedgekeurd, "geval hoort", "gevallen horen")} bij iets dat geaccordeerd is.`
        : "De voorbeelden waarover de jurist oordeelde, als gevallen om een uitvoering mee te toetsen."}
      acties={data.telling.totaal > 0 && <ExportKnop titel="Validatiegevallen" formaten={FORMATEN} onFout={setExportFout}
        onDownload={(formaat) => exportValidatiegevallen(werkgebiedId, formaat === "csv" ? "csv" : "json")} />}>
      {exportFout && <Melding type="waarschuwing" compact className="mb-2">{exportFout}</Melding>}
      {groepen.length ? (
        <div className="space-y-3">
          {groepen.map((g) => (
            <Groep key={`${g.soort}:${g.id}`} label={`Gevallen van ${g.naam}`} data-validatie-object={g.id}
              kop={`${g.soort === "regel" ? "Regel" : "Begrip"} ${g.naam}`} telling={g.gevallen.length}
              status={<StatusLabel toon={g.goedgekeurd ? "groen" : "neutraal"}>{g.goedgekeurd ? "geaccordeerd" : "nog niet geaccordeerd"}</StatusLabel>}>
              {g.gevallen.map((v) => (
                <GroepRij key={v.nr} href={g.soort === "regel" ? regelPad(werkgebiedId, g.id) : begripPad(werkgebiedId, g.id)}
                  titel={gevalZin(v)} sub={[v.reden, v.beoordeeld_door].filter(Boolean).join(" · ")}
                  status={<StatusLabel toon={OORDEEL_TOON[v.oordeel]}>{OORDEEL_LABEL[v.oordeel]}</StatusLabel>} />
              ))}
            </Groep>
          ))}
        </div>
      ) : (
        <Leeg kader>Nog geen beoordeelde voorbeelden. Beoordeel ze op de regel of het begrip.</Leeg>
      )}
    </Kaart>
  );
}
