"use client";

// Behouden op beleid (plan contenttoets-bronnen, P2): bij een bevinding "niet in de bron" houdt de redacteur de bewering
// aan en wijst hij de bron aan. Dat maakt een kennisvoorstel, dat een beheerder beoordeelt. Het formulier en de stand van
// het voorstel; het paneel (`ContenttoetsPaneel`) zet ze bij de bevinding.

import { useState } from "react";

import { KennisEisen } from "@/components/account/KennisEisen";
import { Button } from "@/components/ui/Button";
import { Field, Input, Textarea } from "@/components/ui/Field";
import { StatusLabel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { FormKnoppen } from "@/components/ui/SettingRow";
import { foutTekst } from "@/lib/api";
import {
  VOORSTELSTATUS_LABEL, VOORSTELSTATUS_TOON, isOpen, regelingFout, statusZin, type Kennisvoorstel, type RegelingBron,
} from "@/lib/kennisvoorstel";

/** De bron en de toelichting die het formulier aan het paneel geeft. */
export interface BehoudenInvoer { bron: RegelingBron; toelichting: string }

export function BehoudenFormulier({ nr, onIndienen, onAnnuleer }: {
  nr: number; onIndienen: (invoer: BehoudenInvoer) => Promise<void>; onAnnuleer: () => void;
}) {
  const [link, setLink] = useState("");
  const [titel, setTitel] = useState("");
  const [toelichting, setToelichting] = useState("");
  const [vrijgave, setVrijgave] = useState(false);
  const [fout, setFout] = useState<string | null>(null);
  const [bezig, setBezig] = useState(false);

  async function verstuur() {
    // Eén veld voor een BWB-id of een link: wat met BWBR begint is het id, de rest een link.
    const id = /^BWBR/i.test(link.trim()) ? link.trim() : "";
    const url = id ? "" : link.trim();
    const f = regelingFout({ bwb_id: id, url, citeertitel: titel });
    if (f) return setFout(f);
    setBezig(true);
    setFout(null);
    try {
      await onIndienen({ bron: { soort: "regeling", bwb_id: id, url, citeertitel: titel.trim() }, toelichting: toelichting.trim() });
    } catch (e) {
      setFout(foutTekst(e, "Het voorstel is niet ingediend."));
    } finally {
      setBezig(false);
    }
  }

  return (
    <form className="space-y-3 pt-1" data-behouden-formulier={nr} onSubmit={(e) => { e.preventDefault(); void verstuur(); }}>
      <p className="text-sm text-ink">
        Waar staat de regel? Noem de <span className="font-medium">gepubliceerde regeling</span> (een beleidsregel of
        leidraad in de Staatscourant of de BWB). Dan wordt het een verzoek om haar in de kennisgraaf te importeren.
      </p>
      <Field label="BWB-id of link naar wetten.overheid.nl" hint="bijvoorbeeld BWBR0024096">
        <Input value={link} onChange={(e) => setLink(e.target.value)} maxLength={500} data-behouden-link />
      </Field>
      <Field label="Citeertitel" hint="als je het id niet weet">
        <Input value={titel} onChange={(e) => setTitel(e.target.value)} maxLength={300} data-behouden-titel />
      </Field>
      <Field label="Welke regel staat daar, en waarom geldt hij?">
        <Textarea value={toelichting} onChange={(e) => setToelichting(e.target.value)} rows={2} maxLength={2000}
          data-behouden-toelichting />
      </Field>
      <KennisEisen />
      <label className="flex items-start gap-2 text-sm text-ink">
        <input type="checkbox" className="mt-1" checked={vrijgave} onChange={(e) => setVrijgave(e.target.checked)} data-behouden-vrijgave />
        <span>De bron voldoet aan de eisen. Ik geef haar met het citaat van de bewering vrij voor beoordeling door een beheerder.</span>
      </label>
      {fout && <Melding type="fout" compact>{fout}</Melding>}
      <FormKnoppen>
        <Button size="sm" type="submit" disabled={!vrijgave || bezig} data-behouden-indienen>{bezig ? "Bezig…" : "Voorstel indienen"}</Button>
        <Button size="sm" variant="secondary" type="button" onClick={onAnnuleer}>Annuleren</Button>
      </FormKnoppen>
    </form>
  );
}

/** De stand van het voorstel bij de bevinding: wat er gebeurde, en zolang het open is *Terugtrekken*. */
export function VoorstelStand({ voorstel, onTerugtrekken }: { voorstel: Kennisvoorstel; onTerugtrekken: () => Promise<void> }) {
  const [fout, setFout] = useState<string | null>(null);
  const [bezig, setBezig] = useState(false);
  const type = voorstel.status === "opgenomen" ? "bevestiging" : voorstel.status === "afgewezen" ? "waarschuwing" : "uitleg";
  return (
    <div className="space-y-2" data-voorstel-stand={voorstel.status}>
      <Melding type={type} compact>
        <span className="mr-1.5">{statusZin(voorstel)}</span>
        <StatusLabel toon={VOORSTELSTATUS_TOON[voorstel.status]} klein>{VOORSTELSTATUS_LABEL[voorstel.status]}</StatusLabel>
        {voorstel.status === "opgenomen" && (
          <span className="mt-1 block text-xs text-muted">Het oordeel van Lex blijft staan: de bron stond toen niet in wat Lex kon lezen.</span>
        )}
      </Melding>
      {fout && <Melding type="fout" compact>{fout}</Melding>}
      {isOpen(voorstel) && (
        <Button size="xs" variant="secondary" disabled={bezig} data-voorstel-terugtrekken
          onClick={async () => {
            setBezig(true);
            setFout(null);
            try { await onTerugtrekken(); } catch (e) { setFout(foutTekst(e, "Het voorstel is niet teruggetrokken.")); } finally { setBezig(false); }
          }}>
          {bezig ? "Bezig…" : "Voorstel terugtrekken"}
        </Button>
      )}
    </div>
  );
}
