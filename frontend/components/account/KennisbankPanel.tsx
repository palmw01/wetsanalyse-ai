"use client";

import { useCallback, useEffect, useState } from "react";

import { MijnVoorstellen } from "@/components/account/MijnVoorstellen";
import { LaadStand } from "@/components/ui/LaadStand";
import { Leeg } from "@/components/ui/Leeg";
import { Lijst, LijstRij, StatusLabel } from "@/components/ui/Lijst";
import { SettingGroup } from "@/components/ui/SettingRow";
import { foutTekst, lijstKennisbank } from "@/lib/api";
import { documentBestandUrl, grootteTekst, omvangTekst, kennisMeta, nietMeerGeldig, type EigenDocument } from "@/lib/documenten";

/** De uitleg boven de lijst: wat de kennisbank is en hoe Lex hem gebruikt (spoor E, normhiërarchie). */
export const KENNISBANK_UITLEG = "Beleid en handleidingen van de organisatie, door de beheerder geplaatst. Lex zoekt erin als je "
  + "vraag over beleid, een werkwijze of de uitvoering gaat, en noemt dan de titel en de versie. Een stuk uit de kennisbank is "
  + "geen wettekst: de wet is de norm, beleid is de toepassing ervan.";

/** De kennisbank (ADR-019 plan fase 5, 5f): de geldende stukken, voor iedereen om te lezen. Uploaden, een nieuwe versie en
 *  intrekken doet de beheerder (`KennisbankBeheerPanel`). Een ingetrokken versie staat hier niet. */
export function KennisbankPanel() {
  const [stukken, setStukken] = useState<EigenDocument[] | null>(null);
  const [fout, setFout] = useState<string | null>(null);

  const laad = useCallback(async () => {
    setFout(null);
    try {
      setStukken(await lijstKennisbank());
    } catch (e) {
      setFout(foutTekst(e, "De kennisbank kon niet worden geladen."));
    }
  }, []);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- data-load bij mount, setState na de fetch
    void laad();
  }, [laad]);

  return (
    <div className="space-y-8">
    <SettingGroup titel="Kennisbank" count={stukken?.length} omschrijving={KENNISBANK_UITLEG}>
      {stukken === null ? <LaadStand wat="De kennisbank" fout={fout} onOpnieuw={() => void laad()} skelet="rijen" />
        : !stukken.length ? <Leeg>De kennisbank is nog leeg.</Leeg> : (
          <Lijst label="Kennisbank">
            {stukken.map((d) => (
              <LijstRij key={d.id} data-kennisbank-rij={d.id}
                titel={<span className="font-medium">{d.titel}</span>}
                status={nietMeerGeldig(d.kennisbank) ? <StatusLabel toon="geel">Niet meer geldig</StatusLabel> : undefined}
                meta={[kennisMeta(d.kennisbank), omvangTekst(d),
                  grootteTekst(d.grootte)].filter(Boolean).join(" · ")}
                acties={d.status === "klaar" ? (
                  <a href={documentBestandUrl(d.id)} download={d.bestandsnaam || undefined}
                    className="focus-ring text-sm text-lint underline underline-offset-2">Origineel downloaden</a>
                ) : undefined} />
            ))}
          </Lijst>
        )}
    </SettingGroup>
    <MijnVoorstellen />
    </div>
  );
}
