"use client";

import type { ReactNode } from "react";

import { Dialog } from "@/components/ui/Dialog";

/** Een tekening (de graaf, een 2c-diagram) groot in een venster boven de pagina, met haar titel en een kruisje: *Groot
 *  bekijken* in `GraafBeeld` (melding gebruiker 24 nov 2026). Alleen de tekening, niet het paneel: het paneel groot maken
 *  blijft *Vergroten* in de kop. Geen export (besluit gebruiker 9 dec 2026: de enige export is
 *  het rapport van het werkgebied). De inhoud vult het venster; Escape en de achtergrond sluiten. */
export function TekeningVenster({ titel, omschrijving, onSluit, children }: {
  /** Waar de tekening over gaat ("Samenhang van Artikel 9, lid 1", "Rond rechtsbetrekking …"), niet wat voor tekening. */
  titel: ReactNode;
  /** Een regel onder de kop (alleen zonder eigen kop van de tekening). */
  omschrijving?: ReactNode;
  onSluit: () => void;
  children: ReactNode;
}) {
  return (
    <Dialog label={typeof titel === "string" ? titel : "Tekening"} variant="fullscreen" onSluit={onSluit} kop={{ titel }}>
      <div className="flex min-h-0 flex-1 flex-col" data-tekening-venster>
        {omschrijving && <div className="flex shrink-0 items-center gap-3 border-b border-line px-5 py-2.5">
          <p className="min-w-0 flex-1 text-xs text-muted">{omschrijving}</p></div>}
        <div className="flex min-h-0 flex-1 flex-col p-3">{children}</div>
      </div>
    </Dialog>
  );
}
