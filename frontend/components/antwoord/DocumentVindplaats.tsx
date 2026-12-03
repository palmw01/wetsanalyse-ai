"use client";

import { Document } from "@/components/ui/Icoon";
import { useOpenBron } from "@/components/werkplek/ContextPaneel";
import { docVindplaats, plekLabel, type DocumentPlek } from "@/lib/documenten";

/** De vindplaats van een eigen document (ADR-019 D4): het icoon van een blad en "titel, p. 3", nooit de lintblauwe
 *  wettekststijl ("memo, blok 4" bij een document zonder pagina's). Een klik opent het document naast het gesprek op die
 *  pagina of dat blok, met de passage gemarkeerd. Buiten de
 *  werkplek (geen gesprek om naast te staan) staat alleen de tekst. Fase 2 tekent een `doc:`-bron in een antwoord hiermee. */
export function DocumentVindplaats({ plek }: { plek: DocumentPlek }) {
  const open = useOpenBron();
  const tekst = <><Document className="mr-0.5 inline h-3.5 w-3.5 align-[-2px]" />{plekLabel(plek)}</>;
  if (!open) return <span data-document-vindplaats={docVindplaats(plek)}>{tekst}</span>;
  return (
    <button type="button" data-document-vindplaats={docVindplaats(plek)}
      onClick={() => open({ soort: "document", id: plek.id, titel: plek.titel, pagina: plek.pagina,
        ...(plek.kennisbank ? { kennisbank: true } : {}),
        ...(plek.start !== undefined && plek.eind !== undefined ? { start: plek.start, eind: plek.eind } : {}) })}
      title="Open het document naast het gesprek"
      className="focus-ring rounded text-left text-ink underline decoration-line decoration-dotted underline-offset-2 hover:decoration-ink [overflow-wrap:anywhere]">
      {tekst}
    </button>
  );
}
