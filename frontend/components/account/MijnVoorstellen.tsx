"use client";

// Mijn voorstellen (plan contenttoets-bronnen, T2): de bronnen die je bij een contenttoets voorstelde, met hun stand en
// het besluit van de beheerder. Zolang een voorstel open is, trek je het hier terug (dan wist de api ook je besluit
// "behouden op beleid" bij de toets).

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { LaadStand } from "@/components/ui/LaadStand";
import { Leeg } from "@/components/ui/Leeg";
import { Lijst, LijstRij, StatusLabel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { SettingGroup } from "@/components/ui/SettingRow";
import { aantal } from "@/lib/aantal";
import { foutTekst, lijstMijnKennisvoorstellen, trekKennisvoorstelTerug } from "@/lib/api";
import { datumKort } from "@/lib/datum";
import {
  VOORSTELSTATUS_LABEL, VOORSTELSTATUS_TOON, isOpen, kennisRegel, statusZin, type Kennisvoorstel,
} from "@/lib/kennisvoorstel";

export const MIJN_VOORSTELLEN_UITLEG = "Bronnen die je bij een contenttoets voorstelde, omdat je een bewering op beleid hield. "
  + "Een beheerder beoordeelt ze; wie een voorstel indiende, beslist er niet zelf over.";

export function MijnVoorstellen() {
  const [voorstellen, setVoorstellen] = useState<Kennisvoorstel[] | null>(null);
  const [fout, setFout] = useState<string | null>(null);

  const laad = useCallback(async () => {
    setFout(null);
    try {
      setVoorstellen(await lijstMijnKennisvoorstellen());
    } catch (e) {
      setFout(foutTekst(e, "Je voorstellen konden niet worden geladen."));
    }
  }, []);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- data-load bij mount, setState na de fetch
    void laad();
  }, [laad]);

  return (
    <div data-mijn-voorstellen>
      <SettingGroup titel="Mijn voorstellen" count={voorstellen?.length} omschrijving={MIJN_VOORSTELLEN_UITLEG}>
        {voorstellen === null ? <LaadStand wat="De lijst met voorstellen" fout={fout} onOpnieuw={() => void laad()} skelet="rijen" />
          : !voorstellen.length ? <Leeg>Je stelde nog geen bron voor.</Leeg> : (
            <>
              {fout && <Melding type="fout" compact className="mb-3">{fout}</Melding>}
              <Lijst label="Mijn voorstellen">
                {voorstellen.map((v) => (
                  <MijnRij key={v.id} v={v} onTerug={async () => { await trekKennisvoorstelTerug(v.id); await laad(); }} />
                ))}
              </Lijst>
            </>
          )}
      </SettingGroup>
    </div>
  );
}

function MijnRij({ v, onTerug }: { v: Kennisvoorstel; onTerug: () => Promise<void> }) {
  const [bezig, setBezig] = useState(false);
  const [fout, setFout] = useState<string | null>(null);
  return (
    <LijstRij data-mijn-voorstel={v.id}
      titel={<span className="font-medium">{v.titel}</span>}
      status={<StatusLabel toon={VOORSTELSTATUS_TOON[v.status]}>{VOORSTELSTATUS_LABEL[v.status]}</StatusLabel>}
      meta={<>
        {[v.bronsoort === "regeling" ? "Gepubliceerde regeling" : kennisRegel(v.gegevens.kennis) || "Document",
          datumKort(v.ingediend_op), aantal(v.aantal_toetsen, "toets", "toetsen")].filter(Boolean).join(" · ")}
        {!isOpen(v) && <span className="block">{statusZin(v)}</span>}
        {fout && <span className="block text-fout">{fout}</span>}
      </>}
      acties={isOpen(v) ? (
        <Button size="sm" variant="secondary" disabled={bezig} data-mijn-voorstel-terug
          onClick={async () => {
            setBezig(true);
            setFout(null);
            try { await onTerug(); } catch (e) { setFout(foutTekst(e, "Het voorstel is niet teruggetrokken.")); } finally { setBezig(false); }
          }}>{bezig ? "Bezig…" : "Terugtrekken"}</Button>
      ) : undefined} />
  );
}
