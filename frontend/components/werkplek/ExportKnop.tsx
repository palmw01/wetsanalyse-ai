"use client";

import { useState } from "react";

import { ChevronOmlaag, Downloaden } from "@/components/ui/Icoon";
import { MENU_RIJ } from "@/components/ui/Menu";
import { foutTekst, type ExportFormaat } from "@/lib/api";

interface Props {
  onFout: (melding: string) => void;
  /** De download zelf. */
  onDownload: (formaat: ExportFormaat) => Promise<void>;
  /** De vormen die er te kiezen zijn (`WERKGEBIED_EXPORT_FORMATEN`: PDF en JSON). */
  formaten: { formaat: ExportFormaat; label: string; uitleg: string }[];
  /** Sluit het menu eromheen na een geslaagde keuze. */
  sluit: () => void;
}

/** *Exporteren* in het menu ⋯ van een werkgebied: één regel die openklapt naar de vormen eronder, zoals *Verbruik
 *  resetten* in de regel zelf verandert (besluit gebruiker 9 dec 2026). Het rapport van het werkgebied (PDF of JSON) is
 *  de enige export van Lex: geen Markdown, geen export per artefact en geen tweede PDF-keuze. Na een geslaagde keuze
 *  gaat het menu dicht. */
export function ExportRegels({ onFout, onDownload, formaten, sluit }: Props) {
  const [open, setOpen] = useState(false);
  const [bezig, setBezig] = useState<ExportFormaat | null>(null);

  async function download(formaat: ExportFormaat) {
    setBezig(formaat);
    try {
      await onDownload(formaat);
      sluit();
    } catch (e) {
      onFout(foutTekst(e, "Exporteren is niet gelukt."));
    } finally {
      setBezig(null);
    }
  }

  return (
    <>
      <li role="none">
        <button type="button" role="menuitem" aria-expanded={open} data-exporteren onClick={() => setOpen((o) => !o)}
          className={MENU_RIJ}>
          <span aria-hidden className="inline-flex w-4 shrink-0 justify-center text-muted"><Downloaden /></span>
          Exporteren
          <ChevronOmlaag className={`ml-auto text-muted transition-transform ${open ? "" : "-rotate-90"}`} />
        </button>
      </li>
      {open && formaten.map((f) => (
        <li key={f.formaat} role="none">
          <button type="button" role="menuitem" disabled={bezig !== null} onClick={() => void download(f.formaat)}
            data-export={f.formaat} title={f.uitleg} className={`${MENU_RIJ} pl-[2.125rem]`}>
            {bezig === f.formaat ? `${f.label} – bezig…` : f.label}
          </button>
        </li>
      ))}
    </>
  );
}
