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
import { Field, Input, Textarea } from "@/components/ui/Field";
import { FormKnoppen, FormRaster, SettingGroup } from "@/components/ui/SettingRow";
import { aantal } from "@/lib/aantal";
import { foutTekst, lijstMijnKennisvoorstellen, trekKennisvoorstelTerug, vulKennisvoorstelAan } from "@/lib/api";
import { datumKort } from "@/lib/datum";
import {
  VOORSTELSTATUS_LABEL, VOORSTELSTATUS_TOON, documentFout, isOpen, kennisRegel, statusZin, type Aanvulling, type Kennisvoorstel,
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
                  <MijnRij key={v.id} v={v} onTerug={async () => { await trekKennisvoorstelTerug(v.id); await laad(); }}
                    onAanvul={async (a) => { await vulKennisvoorstelAan(v.id, a); await laad(); }} />
                ))}
              </Lijst>
            </>
          )}
      </SettingGroup>
    </div>
  );
}

function MijnRij({ v, onTerug, onAanvul }: {
  v: Kennisvoorstel; onTerug: () => Promise<void>; onAanvul: (a: Aanvulling) => Promise<void>;
}) {
  const [bezig, setBezig] = useState(false);
  const [fout, setFout] = useState<string | null>(null);
  const [aanvullen, setAanvullen] = useState(false);
  return (
    <LijstRij data-mijn-voorstel={v.id}
      titel={<span className="font-medium">{v.titel}</span>}
      status={<StatusLabel toon={VOORSTELSTATUS_TOON[v.status]}>{VOORSTELSTATUS_LABEL[v.status]}</StatusLabel>}
      meta={<>
        {[v.bronsoort === "regeling" ? "Gepubliceerde regeling" : kennisRegel(v.gegevens.kennis) || "Document",
          datumKort(v.ingediend_op), aantal(v.aantal_toetsen, "toets", "toetsen")].filter(Boolean).join(" · ")}
        {(!isOpen(v) || v.status === "aanvulling_gevraagd") && <span className="block" data-mijn-voorstel-zin>{statusZin(v)}</span>}
        {fout && <span className="block text-fout">{fout}</span>}
      </>}
      acties={isOpen(v) && !aanvullen ? (
        <>
        {v.status === "aanvulling_gevraagd" && (
          <Button size="sm" onClick={() => setAanvullen(true)} data-mijn-voorstel-aanvullen>Aanvullen…</Button>
        )}
        <Button size="sm" variant="secondary" disabled={bezig} data-mijn-voorstel-terug
          onClick={async () => {
            setBezig(true);
            setFout(null);
            try { await onTerug(); } catch (e) { setFout(foutTekst(e, "Het voorstel is niet teruggetrokken.")); } finally { setBezig(false); }
          }}>{bezig ? "Bezig…" : "Terugtrekken"}</Button>
        </>
      ) : undefined}>
      {aanvullen && (
        <AanvulFormulier v={v} onAnnuleer={() => setAanvullen(false)}
          onBewaar={async (a) => { await onAanvul(a); setAanvullen(false); }} />
      )}
    </LijstRij>
  );
}

/** Aanvullen waar de beheerder om vroeg: de toelichting, en bij een document de gegevens voor de kennisbank. */
function AanvulFormulier({ v, onBewaar, onAnnuleer }: {
  v: Kennisvoorstel; onBewaar: (a: Aanvulling) => Promise<void>; onAnnuleer: () => void;
}) {
  const k = v.gegevens.kennis;
  const document = v.bronsoort === "document";
  const [toelichting, setToelichting] = useState(v.herkomst[0]?.toelichting ?? "");
  const [versie, setVersie] = useState(k?.versie ?? "");
  const [datum, setDatum] = useState(k?.datum ?? "");
  const [geldigTot, setGeldigTot] = useState(k?.geldig_tot ?? "");
  const [vaststeller, setVaststeller] = useState(k?.vaststeller ?? "");
  const [bezig, setBezig] = useState(false);
  const [fout, setFout] = useState<string | null>(null);

  async function bewaar() {
    const f = document ? documentFout({ pagina: "1", versie, datum, geldigTot, vaststeller }) : null;
    if (f) return setFout(f);
    setBezig(true);
    setFout(null);
    try {
      await onBewaar({ toelichting: toelichting.trim(), ...(document ? {
        versie: versie.trim(), datum, vaststeller: vaststeller.trim(), ...(geldigTot ? { geldig_tot: geldigTot } : { wis_geldig_tot: true }),
      } : {}) });
    } catch (e) {
      setFout(foutTekst(e, "De aanvulling is niet bewaard."));
    } finally {
      setBezig(false);
    }
  }

  return (
    <div className="flex w-full flex-col gap-3" data-mijn-voorstel-aanvulformulier>
      {document && (
        <FormRaster>
          <Field label="Versie" required><Input value={versie} onChange={(e) => setVersie(e.target.value)} maxLength={40} data-aanvul-versie /></Field>
          <Field label="Datum van vaststelling" required><Input type="date" value={datum} onChange={(e) => setDatum(e.target.value)} /></Field>
          <Field label="Geldig tot" hint="leeg = onbepaald"><Input type="date" value={geldigTot} onChange={(e) => setGeldigTot(e.target.value)} data-aanvul-geldig-tot /></Field>
          <Field label="Vastgesteld door" required><Input value={vaststeller} onChange={(e) => setVaststeller(e.target.value)} maxLength={300} /></Field>
        </FormRaster>
      )}
      <Field label="Welke regel staat daar, en waarom geldt hij?">
        <Textarea value={toelichting} onChange={(e) => setToelichting(e.target.value)} rows={2} maxLength={2000} data-aanvul-toelichting />
      </Field>
      {fout && <Melding type="fout" compact>{fout}</Melding>}
      <FormKnoppen>
        <Button size="sm" disabled={bezig} onClick={() => void bewaar()} data-aanvul-bewaar>{bezig ? "Bezig…" : "Aanvulling indienen"}</Button>
        <Button size="sm" variant="secondary" onClick={onAnnuleer}>Annuleren</Button>
      </FormKnoppen>
    </div>
  );
}
