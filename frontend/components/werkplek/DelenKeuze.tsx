"use client";

// Een bestaand eigen document achteraf delen in een werkgebied (ADR-019, plan fase 5, 5e): één keuze met de vaste
// melding, op twee plekken. In *Mijn documenten* kies je het werkgebied, op de tab *Documenten* van een werkgebied het
// document. Delen is de BFF-route `PUT /api/documenten/{id}/werkgebied`; de api laat alleen de eigenaar delen.

import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { ButtonRow } from "@/components/ui/ButtonRow";
import { Field, Select } from "@/components/ui/Field";
import { Leeg } from "@/components/ui/Leeg";
import { LaadRegel } from "@/components/ui/LaadStand";
import { Melding } from "@/components/ui/Melding";
import { foutTekst } from "@/lib/api";
import { DELEN_MELDING } from "@/lib/documenten";

export interface DelenOptie {
  id: string;
  naam: string;
}

/** `opties` null is laden; een lege lijst zegt `leeg`. `onDeel` gooit bij een fout: de melding staat dan hier. */
export function DelenKeuze({ label, opties, leeg, onDeel, onAnnuleer }: {
  label: string;
  opties: DelenOptie[] | null;
  leeg: string;
  onDeel: (id: string) => Promise<void>;
  onAnnuleer: () => void;
}) {
  const [keuze, setKeuze] = useState("");
  const [bezig, setBezig] = useState(false);
  const [fout, setFout] = useState<string | null>(null);
  const gekozen = keuze || opties?.[0]?.id || "";

  async function deel() {
    if (!gekozen) return;
    setBezig(true);
    setFout(null);
    try {
      await onDeel(gekozen);
    } catch (e) {
      setFout(foutTekst(e, "Het document is niet gedeeld."));
    } finally {
      setBezig(false);
    }
  }

  return (
    <div className="mt-3 space-y-3 rounded-kaart border border-line bg-paper p-3" data-delen-keuze>
      {opties === null ? <LaadRegel /> : !opties.length ? <Leeg>{leeg}</Leeg> : (
        <>
          <Field label={label}>
            <Select value={gekozen} onChange={(e) => setKeuze(e.target.value)} data-delen-optie>
              {opties.map((o) => <option key={o.id} value={o.id}>{o.naam}</option>)}
            </Select>
          </Field>
          <Melding type="waarschuwing" compact data-delen-melding="">{DELEN_MELDING}</Melding>
        </>
      )}
      {fout && <Melding type="fout" compact>{fout}</Melding>}
      <ButtonRow>
        <Button variant="secondary" size="sm" onClick={onAnnuleer} disabled={bezig}>Annuleren</Button>
        {!!opties?.length && (
          <Button size="sm" onClick={() => void deel()} disabled={bezig || !gekozen}>{bezig ? "Bezig…" : "Delen"}</Button>
        )}
      </ButtonRow>
    </div>
  );
}
