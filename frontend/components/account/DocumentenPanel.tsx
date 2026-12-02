"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Leeg } from "@/components/ui/Leeg";
import { LaadStand } from "@/components/ui/LaadStand";
import { Lijst, LijstRij, StatusLabel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { SettingGroup } from "@/components/ui/SettingRow";
import { VerwijderKnop } from "@/components/ui/VerwijderKnop";
import { aantal } from "@/lib/aantal";
import { foutTekst, lijstDocumenten, lijstGesprekken, verwijderDocument } from "@/lib/api";
import { datumKort } from "@/lib/datum";
import { FASE_LABEL, UPLOAD_MELDING, beeldMelding, documentBestandUrl, faseToon, grootteTekst, type EigenDocument } from "@/lib/documenten";
import { gesprekHref } from "@/lib/terugNaarGesprek";

/** *Mijn documenten* (ADR-019 D9): de eigen documenten met hun status, grootte, pagina's, in welke gesprekken ze hangen,
 *  wanneer ze laatst gebruikt zijn en wanneer ze verlopen; zelf verwijderen met een bevestiging die zegt wat er weggaat.
 *  Toevoegen doe je in het gesprek (de paperclip of slepen); daar hangt het document meteen aan het gesprek. */
export function DocumentenPanel() {
  const [docs, setDocs] = useState<EigenDocument[] | null>(null);
  const [titels, setTitels] = useState<Map<string, string>>(new Map());
  const [fout, setFout] = useState<string | null>(null);
  const [melding, setMelding] = useState<string | null>(null);

  const laad = useCallback(async () => {
    setFout(null);
    try {
      setDocs(await lijstDocumenten());
    } catch (e) {
      setFout(foutTekst(e, "Je documenten konden niet worden geladen."));
    }
    // De namen van de gesprekken: een hint, dus stil falend.
    lijstGesprekken({ limit: 200 }).then((g) => setTitels(new Map(g.map((x) => [x.id, x.titel])))).catch(() => {});
  }, []);

  useEffect(() => {
    // Data-load bij mount: setState gebeurt async ná de fetch.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void laad();
  }, [laad]);

  async function verwijder(d: EigenDocument) {
    setMelding(null);
    try {
      await verwijderDocument(d.id);
      setDocs((nu) => nu?.filter((x) => x.id !== d.id) ?? null);
      setMelding(`${d.titel} is verwijderd.`);
    } catch (e) {
      setFout(foutTekst(e, "Het document is niet verwijderd."));
    }
  }

  return (
    <SettingGroup titel="Mijn documenten" count={docs?.length}
      omschrijving={`Documenten die je aan een gesprek toevoegde, met de paperclip of door ze in het gesprek te slepen. Alleen jij ziet ze. ${UPLOAD_MELDING}`}>
      {melding && <Melding type="bevestiging" compact className="mb-3">{melding}</Melding>}
      {docs === null || (fout && !docs.length) ? (
        <LaadStand wat="Je documenten" fout={fout} onOpnieuw={() => void laad()} skelet="rijen" />
      ) : (
        <>
          {fout && <Melding type="fout" compact className="mb-3">{fout}</Melding>}
          {!docs.length ? <Leeg>Nog geen documenten. Voeg er een toe in het gesprek, met de paperclip of door het te slepen.</Leeg> : (
            <Lijst label="Mijn documenten">
              {docs.map((d) => <DocumentRij key={d.id} d={d} titels={titels} onVerwijder={() => verwijder(d)} />)}
            </Lijst>
          )}
        </>
      )}
    </SettingGroup>
  );
}

function DocumentRij({ d, titels, onVerwijder }: { d: EigenDocument; titels: Map<string, string>; onVerwijder: () => Promise<void> }) {
  const meta = [
    grootteTekst(d.grootte),
    d.paginas ? aantal(d.paginas, "pagina", "pagina's") : null,
    d.laatst_gebruikt_op ? `laatst gebruikt ${datumKort(d.laatst_gebruikt_op)}` : null,
    d.verloopt_op ? `verloopt ${datumKort(d.verloopt_op)}` : null,
  ].filter(Boolean).join(" · ");
  return (
    <LijstRij data-document-rij={d.id}
      titel={<span className="font-medium">{d.titel}</span>}
      status={<StatusLabel toon={faseToon(d.status)}>{FASE_LABEL[d.status]}</StatusLabel>}
      meta={<>
        {meta}
        {d.status === "geweigerd" && d.weigerreden && <span className="block text-fout">{d.weigerreden}</span>}
        {d.status === "klaar" && beeldMelding(d.beelden) && <span className="block" data-document-beelden>{beeldMelding(d.beelden)}</span>}
        <span className="block">
          {d.gesprekken.length ? <>In {aantal(d.gesprekken.length, "gesprek", "gesprekken")}: {d.gesprekken.map((g, i) => (
            <span key={g}>{i > 0 && ", "}<Link href={gesprekHref(g)} className="text-lint underline underline-offset-2">{titels.get(g) || "gesprek"}</Link></span>
          ))}</> : "In geen enkel gesprek."}
        </span>
      </>}
      acties={<>
        {d.status === "klaar" && (
          <a href={documentBestandUrl(d.id)} download={d.bestandsnaam || undefined}
            className="focus-ring text-sm text-lint underline underline-offset-2">Origineel downloaden</a>
        )}
        <VerwijderKnop soort="document" maat="sm" bevestigTekst="Definitief verwijderen?" onBevestig={onVerwijder} />
      </>} />
  );
}
