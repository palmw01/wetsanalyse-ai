"use client";

import { aantal } from "@/lib/aantal";
import { useState } from "react";

import { FilterChip, KeuzeRij } from "@/components/ui/FilterChip";
import { BronnenBijDeelvraag } from "@/components/werkgebieden/BronnenBijDeelvraag";
import { ProjectKop } from "@/components/werkgebieden/ProjectKop";
import { useWerkgebied } from "@/components/werkgebieden/WerkgebiedProject";
import { VraagLexKnop } from "@/components/werkplek/VraagLexKnop";
import { artefactOnderwerp } from "@/lib/vraagLex";
import { ARTEFACT_LABEL } from "@/lib/werkgebiedPaden";
import type { BronRol } from "@/lib/types";
import { ROL_LABEL } from "@/lib/werkgebied";

/** De rol, of *Uitgesloten*: de voorstellen die bij een deelvraag zijn uitgesloten. Zonder dat filter staan ze er niet
 *  (verzoek gebruiker 9 dec 2026): ze nemen ruimte in en gaan niet over de bronnen van de analyse. */
type RolFilter = "alle" | BronRol | "uitgesloten";

/** De bronnen van een werkgebied (mock-up v4, `projectSources`): één plek voor de bronselectie per deelvraag
 *  (spoor K en L, methode 1f/1g). Eén lijst voor het werkgebied, getoond onder de deelvragen waar ze bij hoort,
 *  met de voorstellen van Lex en hun besluiten, en wat bij geen deelvraag hoort onder *Zonder deelvraag*
 *  (`BronnenBijDeelvraag`, ook op de deelvraagpagina en naast het gesprek). Het artefact Bronselectie is deze tab.
 *  Erboven de afbakening als tekst, zoeken en de rol. Een bepaling zoeken en toevoegen doe je niet hier maar in het
 *  gesprek (*Bespreek met Lex* → *Noem een bepaling*): op het artefact lees, bewerk en besluit je; zoeken in de
 *  graaf en iets laten maken gaat via Lex, en het resultaat opent naast het gesprek. */
export function BronnenRegister() {
  const { wg, stand, muteer, laad } = useWerkgebied();
  const [zoek, setZoek] = useState("");
  const [rol, setRol] = useState<RolFilter>("alle");

  const term = zoek.trim().toLowerCase();
  const actief = rol !== "alle" || !!term;
  const past = (s: { label: string; bwb_id?: string; reden?: string } | undefined, label: string, r: BronRol) =>
    (rol === "alle" || rol === "uitgesloten" || r === rol) && (!term || `${label} ${s?.bwb_id ?? ""} ${s?.reden ?? ""}`.toLowerCase().includes(term));
  const weergegeven = wg.bronnen.filter((b) => past(b, b.label, b.rol)).length;

  return (
    <div data-bronnen-register>
      <ProjectKop tab="bronnen" />
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h2 className="font-display text-base font-semibold text-lint">Bronnen per deelvraag</h2>
          <p className="mt-0.5 text-xs text-muted">
            {aantal(wg.bronnen.length, "bronselectie", "bronselecties")}. Kiezen per deelvraag doe je
            hier of met Lex in het gesprek (<em>Bepaal de bronnen per deelvraag</em>); een bepaling toevoegen ook (<em>Voeg een
            bepaling toe</em>). Verwijderen uit het werkgebied laat de
            bepaling en haar annotaties staan.
          </p>
          {wg.afbakening.trim() && (
            <p className="mt-2 whitespace-pre-line text-xs text-ink" data-afbakening>
              <span className="font-medium text-muted">Afbakening · </span>{wg.afbakening}
            </p>
          )}
        </div>
        <VraagLexKnop primair onderwerp={artefactOnderwerp(wg.id, "bronselectie")}
          naam={`Bespreek ${ARTEFACT_LABEL["bronselectie"]} met Lex`} />
      </div>
      <div className="mb-5 flex flex-col gap-2 sm:flex-row sm:items-center">
        <input type="search" value={zoek} onChange={(e) => setZoek(e.target.value)} placeholder="Zoek op regeling of bepaling"
          aria-label="Bronnen doorzoeken"
          className="focus-ring min-h-[36px] w-full rounded-field border border-line bg-paper px-3 text-sm sm:max-w-sm" />
        <KeuzeRij label="Rol">
          {(["alle", "analyseren", "context", "uitgesloten"] as const).map((r) => (
            <FilterChip key={r} gekozen={rol === r} onKies={() => setRol(r)}>
              {r === "alle" ? "Alle" : r === "uitgesloten" ? "Uitgesloten" : ROL_LABEL[r]}
            </FilterChip>
          ))}
        </KeuzeRij>
        {rol !== "uitgesloten" && <span className="text-xs text-muted sm:ml-auto">{weergegeven} weergegeven</span>}
      </div>
      <BronnenBijDeelvraag werkgebiedId={wg.id} revisie={wg.revisie}
        beheer={{ wg, muteer, laad, werkvoorraad: stand.werkvoorraad }} filter={{ past, actief }}
        uitgesloten={rol === "uitgesloten" ? "alleen" : "verbergen"} />
    </div>
  );
}
