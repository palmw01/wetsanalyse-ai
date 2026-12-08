"use client";

import { aantal } from "@/lib/aantal";
import { tijdOfDag } from "@/lib/datum";
import { LeegWaarde } from "@/components/ui/Leeg";
import Link from "next/link";

import { StatusLabel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { Kaart, ObjectRij, ObjectRijen, Teller, Tellers } from "@/components/ui/Pagina";
import { ProjectKop } from "@/components/werkgebieden/ProjectKop";
import { StartActiviteiten } from "@/components/werkgebieden/StartActiviteiten";
import { useWerkgebied } from "@/components/werkgebieden/WerkgebiedProject";
import { bronnenZin, deelvraagStand, voortgangZin } from "@/lib/bronselectie";
import { splits } from "@/lib/deelvragen";
import { doelLabels } from "@/lib/startactiviteiten";
import type { GesprekSamenvatting } from "@/lib/types";
import { useBronselectieStand } from "@/lib/useBronselectieStand";
import { artefactKaarten, artefactPad, deelvraagPad, projectPad } from "@/lib/werkgebiedPaden";

/** Het overzicht van een werkgebied (mock-up v4, `overview`): tellers, en daaronder twee kolommen. Links de
 *  analyseopdracht – de analysevraag centraal, aanleiding, context en doel bij elkaar (het doel met zijn codes uit de
 *  intake; de aanleidingcode staat bij de startactiviteiten, want het advies volgt eruit) – en de deelvragen met
 *  hun stand; rechts de laatste gesprekken en de artefacten. Lange lijsten staan op hun eigen tab. */
export function OverzichtTab() {
  const { wg, stand } = useWerkgebied();
  const { actief, voorgesteld } = splits(wg.deelvragen);
  const selectie = useBronselectieStand(wg.id, wg.revisie, actief.length);
  const standVan = new Map((selectie?.deelvragen ?? []).map((d) => [d.id, d]));
  const kaarten = artefactKaarten(wg, stand);
  const annotaties = kaarten.find((k) => k.soort === "annotaties")!;
  const wv = stand.werkvoorraad;
  const klaar = wv?.eenheden.filter((e) => ["afgerond", "beoordeeld", "zonder_markeringen"].includes(e.stand.status)).length;
  const doelen = doelLabels(wg.doel_codes);
  const begrippen = stand.begrippen?.filter((b) => b.status !== "vervangen").length;

  return (
    <div data-werkgebied-overzicht>
      <ProjectKop tab="overzicht" />
      <Tellers>
        <Teller getal={stand.gesprekken?.length} label="Gesprekken" href={projectPad(wg.id, "gesprekken")} />
        <Teller getal={wg.bronnen.length} label="Bronnen" href={projectPad(wg.id, "bronnen")} />
        <Teller getal={wv ? `${klaar}/${wv.eenheden.length}` : undefined} label="Bepalingen beoordeeld"
          href={artefactPad(wg.id, "annotaties")} />
        <Teller getal={begrippen} label="Begrippen" href={artefactPad(wg.id, "begrippen")} />
      </Tellers>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="min-w-0 space-y-4">
          <Kaart titel="Analyseopdracht" meer={{ href: artefactPad(wg.id, "dossier"), label: "Dossier" }} data-kaart="analyseopdracht">
            <p className="mb-3 rounded-md border-l-4 border-lint bg-lint/5 px-3 py-2.5 text-lees font-medium leading-relaxed text-ink"
              data-analysevraag>
              {wg.analysevraag.trim() || <LeegWaarde>Nog geen analysevraag.</LeegWaarde>}
            </p>
            <dl className="divide-y divide-line text-sm">
              {([["aanleiding", "Aanleiding"], ["context", "Context"], ["doel", "Doel"]] as const).map(([veld, label]) => (
                <div key={veld} className="grid gap-0.5 py-2 sm:grid-cols-[7rem_1fr] sm:gap-3" data-dossier-veld={veld}>
                  <dt className="text-muted">{label}</dt>
                  <dd className="min-w-0 whitespace-pre-line text-ink">
                    {(wg[veld] ?? "").trim() || (veld === "doel" && doelen.length > 0
                      ? null : <span className="text-muted">Nog niet ingevuld.</span>)}
                    {veld === "doel" && doelen.length > 0 && (
                      <ul className="mt-1.5 flex flex-wrap gap-1.5 whitespace-normal" aria-label="Gekozen doelen" data-doel-codes>
                        {doelen.map((d) => <li key={d}><StatusLabel klein>{d}</StatusLabel></li>)}
                      </ul>
                    )}
                  </dd>
                </div>
              ))}
            </dl>
          </Kaart>

          <StartActiviteiten alleenLezen />

          <Kaart titel="Deelvragen" telling={actief.length} toelichting={(selectie?.modus === "deelvragen" && voortgangZin(selectie)) || undefined}
            meer={{ href: artefactPad(wg.id, "dossier"), label: "Beheren" }} data-kaart="deelvragen">
            <ObjectRijen label="Deelvragen" leeg="Nog geen deelvragen. Lex stelt ze voor in het gesprek, of voeg ze toe in het dossier.">
              {actief.map((d, i) => {
                const s = deelvraagStand(standVan.get(d.id));
                return (
                  <ObjectRij key={d.id} href={deelvraagPad(wg.id, d.id)} voor={`${i + 1}.`} titel={d.vraag}
                    data-deelvraag-rij={d.id}
                    sub={bronnenZin(d.bronnen.length)}
                    status={s && <StatusLabel toon={s.toon}>{s.label}</StatusLabel>} />
                );
              })}
            </ObjectRijen>
            {voorgesteld.length > 0 && (
              <Link href={artefactPad(wg.id, "dossier")} className="focus-ring mt-2 inline-block rounded text-xs font-medium text-aandacht-geel-tekst hover:underline">
                {aantal(voorgesteld.length, "voorstel", "voorstellen")} van Lex om te beoordelen
              </Link>
            )}
          </Kaart>
        </div>

        <div className="min-w-0 space-y-4">
          <Kaart titel="Gesprekken" telling={stand.gesprekken?.length} meer={{ href: projectPad(wg.id, "gesprekken") }}
            toelichting="Deze gesprekken staan ook onder dit werkgebied in de linkernavigatie." data-kaart="gesprekken">
            <GesprekRijen gesprekken={stand.gesprekken?.slice(0, 3) ?? null} />
            <Link href={`/workbench?werkgebied=${encodeURIComponent(wg.id)}`}
              className="focus-ring mt-2 inline-block rounded text-xs font-medium text-lint hover:underline">
              Nieuw gesprek in dit werkgebied
            </Link>
          </Kaart>

          <Kaart titel="Artefacten" meer={{ href: projectPad(wg.id, "artefacten") }} data-kaart="artefacten">
            <ObjectRijen label="Artefacten">
              {kaarten.map((k) => (
                <ObjectRij key={k.soort} href={artefactPad(wg.id, k.soort)} titel={k.titel} sub={k.versie || undefined}
                  status={k.status && <StatusLabel toon={k.status.toon}>{k.status.tekst}</StatusLabel>} />
              ))}
            </ObjectRijen>
          </Kaart>

          <Melding type="uitleg" compact>
            Annotaties en begrippen zijn zelfstandige, gedeelde objecten. Wie een gesprek verwijdert, houdt ze.
            {!annotaties.status && wg.bronnen.length > 0 && !wv && " De stand van de annotaties wordt nog geladen."}
          </Melding>
        </div>
      </div>
    </div>
  );
}

function gesprekSub(g: GesprekSamenvatting): string {
  const wanneer = tijdOfDag(g.updated);
  return [wanneer, `${g.aantal_berichten} berichten`].filter(Boolean).join(" · ");
}

export function GesprekRijen({ gesprekken }: { gesprekken: GesprekSamenvatting[] | null }) {
  if (gesprekken === null) return <p className="text-sm text-muted">Laden…</p>;
  return (
    <ObjectRijen label="Gesprekken" leeg="Nog geen gesprekken in dit werkgebied.">
      {gesprekken.map((g) => (
        <ObjectRij key={g.id} href={`/workbench?gesprek=${encodeURIComponent(g.id)}`} titel={g.titel || "Nieuw gesprek"}
          sub={gesprekSub(g)} data-gesprek={g.id} />
      ))}
    </ObjectRijen>
  );
}
