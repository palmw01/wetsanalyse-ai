"use client";

import { useState } from "react";

import { MENU_RIJ } from "@/components/ui/Menu";
import { foutTekst, type ExportFormaat } from "@/lib/api";

interface Props {
  onFout: (melding: string) => void;
  /** De download zelf. */
  onDownload: (formaat: ExportFormaat, opties?: { metVoorstellen: boolean }) => Promise<void>;
  /** Standaard alleen wat een jurist beoordeelde, met een vinkje ook de voorstellen van Lex (WA TRM H1, 8 nov 2026). */
  voorstellenKeuze?: boolean;
  /** De vormen die er te kiezen zijn (`WERKGEBIED_EXPORT_FORMATEN`: de PDF en het rapport als JSON). */
  formaten: { formaat: ExportFormaat; label: string; uitleg: string }[];
  /** Sluit het menu eromheen na een geslaagde keuze. */
  sluit: () => void;
}

/** De regels van het exportmenu in het menu ⋯ van een werkgebied. Het rapport van het werkgebied (PDF of JSON) is de
 *  enige export van Lex (besluit gebruiker 9 dec 2026): geen Markdown en geen export per artefact. Elke regel is een
 *  `menuitem` in een `MenuLijst`; na een geslaagde keuze gaat het menu dicht. */
export function ExportRegels({ onFout, onDownload, formaten, sluit, voorstellenKeuze = false }: Props) {
  const [bezig, setBezig] = useState<ExportFormaat | null>(null);
  const [metVoorstellen, setMetVoorstellen] = useState(false);

  async function download(formaat: ExportFormaat) {
    setBezig(formaat);
    try {
      await onDownload(formaat, voorstellenKeuze ? { metVoorstellen } : undefined);
      sluit();
    } catch (e) {
      onFout(foutTekst(e, "Exporteren is niet gelukt."));
    } finally {
      setBezig(null);
    }
  }

  return (
    <>
      {voorstellenKeuze && (
        // Een keuze die meteen geldt en het menu openlaat, direct boven de download die haar gebruikt.
        <li role="none">
          <button type="button" role="menuitemcheckbox" aria-checked={metVoorstellen} data-met-voorstellen
            onClick={() => setMetVoorstellen((v) => !v)} className={`${MENU_RIJ} flex-col !items-start !gap-0.5`}>
            <span className="text-sm font-medium text-ink">{metVoorstellen ? "Met de voorstellen van Lex" : "Alleen beoordeeld"}</span>
            <span className="text-xs text-muted">{metVoorstellen
              ? "de PDF toont ook de voorstellen die nog niemand beoordeelde – klik voor alleen beoordeeld"
              : "de PDF toont wat een jurist beoordeelde – klik om de voorstellen van Lex mee te nemen"}</span>
          </button>
        </li>
      )}
      {formaten.map((f) => (
        <li key={f.formaat} role="none">
          <button type="button" role="menuitem" disabled={bezig !== null} onClick={() => void download(f.formaat)}
            data-export={f.formaat} className={`${MENU_RIJ} flex-col !items-start !gap-0.5`}>
            <span className="text-sm font-medium text-ink">{bezig === f.formaat ? `${f.label} – bezig…` : f.label}</span>
            <span className="text-xs text-muted">{f.uitleg}</span>
          </button>
        </li>
      ))}
    </>
  );
}
