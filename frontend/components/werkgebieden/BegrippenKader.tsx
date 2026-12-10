"use client";

import { aantal } from "@/lib/aantal";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/Button";
import { FilterChip, KeuzeRij } from "@/components/ui/FilterChip";
import { StatusLabel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { Groep, GroepRij } from "@/components/ui/Pagina";
import { Uitklap } from "@/components/ui/Uitklap";
import { Skeleton } from "@/components/ui/Skeleton";
import { BEGRIP_STATUS_TOON } from "@/components/werkgebieden/BegripInhoud";
import { GevalideerdLabel } from "@/components/werkgebieden/BegripKenmerken";
import { BegripVoorstellen } from "@/components/werkgebieden/BegripVoorstellen";
import { NogZonderBegrip } from "@/components/werkgebieden/NogZonderBegrip";
import { GeneriekGebruiken } from "@/components/werkgebieden/GeneriekGebruiken";
import { foutTekst, haalHerbeoordelingen, lijstBegrippen } from "@/lib/api";
import { filterBegrippen, isGevalideerd, type BegripStatusFilter } from "@/lib/begrippen";
import { BEGRIP_STATUS_LABEL, BEGRIP_STATUSSEN, kort } from "@/lib/begrippenOverzicht";
import { geraakteBegrippen, herbeoordelingZin, strookKop } from "@/lib/herbeoordeling";
import type { BegripSamenvatting, BegrippenLijst, Herbeoordelingen } from "@/lib/types";
import { ARTEFACT_LABEL, artefactPad, begripPad } from "@/lib/werkgebiedPaden";

/** Hoe lang het kader wacht op *Te doen* voordat de begrippen er toch staan: een haperende bron mag de lijst niet
 *  verbergen. Alleen wat daarna nog binnenkomt, schuift de lijst omlaag. */
const GEDULD_MS = 2500;

/** Het begrippenkader van een werkgebied, in de vorm van de tab Bronnen (spoor N): eerst *Te doen* – de termen die Lex
 *  voorstelt en de begrippen om te herbeoordelen –, dan de begrippen als rijen. Een rij opent de pagina van het begrip,
 *  daar lees en besluit je. Begrippen zijn analyse-uitkomsten, geen wettelijke definities.
 *
 *  *Te doen* staat boven de lijst en is pas bekend als de bronnen vergeleken zijn. Daarom verschijnt het kader in één
 *  keer; losse rijen die later binnenkomen duwen de lijst omlaag. */
export function BegrippenKader({ id }: { id: string }) {
  const [lijst, setLijst] = useState<BegrippenLijst | null>(null);
  // Herbeoordelen (fase F1) vraagt de bronboom en is dus trager dan de lijst; faalt stil, de lijst staat er gewoon.
  const [herbeoordeling, setHerbeoordeling] = useState<Herbeoordelingen | null>(null);
  const [herbeoordelingKlaar, setHerbeoordelingKlaar] = useState(false);
  const [voorstellenKlaar, setVoorstellenKlaar] = useState(false);
  const [geduldOp, setGeduldOp] = useState(false);
  const [fout, setFout] = useState<string | null>(null);
  const [zoek, setZoek] = useState("");
  const [status, setStatus] = useState<BegripStatusFilter>("alle");
  const [gebruiken, setGebruiken] = useState(false);

  const laad = useCallback(async () => {
    void haalHerbeoordelingen(id).then(setHerbeoordeling, () => setHerbeoordeling(null))
      .finally(() => setHerbeoordelingKlaar(true));
    try {
      setLijst(await lijstBegrippen(id));
    } catch (e) {
      setFout(foutTekst(e, "De begrippen konden niet worden geladen."));
    }
  }, [id]);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void laad();
    const klok = setTimeout(() => setGeduldOp(true), GEDULD_MS);
    return () => clearTimeout(klok);
  }, [laad]);
  const voorstellenGeladen = useCallback(() => setVoorstellenKlaar(true), []);

  const geraakt = geraakteBegrippen(herbeoordeling);
  const begrippen = useMemo(() => lijst?.begrippen ?? [], [lijst]);
  const getoond = useMemo(() => filterBegrippen(begrippen, { term: zoek, status }), [begrippen, zoek, status]);
  const teDoen = [...(herbeoordeling?.begrippen ?? []).map((b) => (
    <GroepRij key={b.begrip_id} href={begripPad(id, b.begrip_id)} data-herbeoordelen={b.begrip_id} titel={b.naam}
      sub={herbeoordelingZin(b.koppelingen.length, b.relaties?.length ?? 0)}
      status={<StatusLabel toon="geel">Herbeoordelen</StatusLabel>} />
  )), ...(herbeoordeling?.generiek ?? []).map((g) => (
    <GroepRij key={`generiek-${g.begrip_id}`} href={begripPad(id, g.begrip_id)} data-herbeoordelen={g.begrip_id} titel={g.naam}
      sub={g.opvolger ? `Vervangen door ${g.opvolger.naam}` : "Het generieke begrip veranderde"}
      status={<StatusLabel toon="geel">Herbeoordelen</StatusLabel>} />
  ))];

  const gereed = geduldOp || ((lijst !== null || fout !== null) && herbeoordelingKlaar && voorstellenKlaar);

  return (
    <div className="space-y-5" data-begrippen-kader aria-busy={!gereed}>
      {fout && <Melding type="fout">{fout}</Melding>}
      {!gereed && (
        <div className="space-y-2" data-kader-laadt><Skeleton className="h-12 w-full" /><Skeleton className="h-12 w-full" /><Skeleton className="h-12 w-full" /></div>
      )}

      {/* Verborgen in plaats van weg: BegripVoorstellen laadt zijn eigen deel. */}
      <div className="space-y-5" hidden={!gereed}>
      <BegripVoorstellen id={id} kop="Te doen" boven={teDoen} onGeladen={voorstellenGeladen}
        sub={herbeoordeling?.begrippen.length ? <>
          {strookKop(herbeoordeling)}
          {!herbeoordeling.volledig && " Niet elke bron kon worden opgehaald; wat daar veranderde staat er niet bij."}
        </> : undefined} />

      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
        <input type="search" value={zoek} onChange={(e) => setZoek(e.target.value)} placeholder="Zoek op naam, term of definitie"
          aria-label="Begrippen doorzoeken"
          className="focus-ring min-h-[36px] w-full rounded-field border border-line bg-paper px-3 text-sm sm:max-w-xs" />
        <KeuzeRij label="Status">
          {(["alle", ...BEGRIP_STATUSSEN, "gevalideerd"] as const).map((s) => (
            <FilterChip key={s} gekozen={status === s} onKies={() => setStatus(s)}>
              {s === "alle" ? "Alle" : s === "gevalideerd" ? "Gevalideerd" : BEGRIP_STATUS_LABEL[s]}
            </FilterChip>
          ))}
        </KeuzeRij>
        <div className="flex flex-col gap-2 sm:ml-auto sm:flex-row sm:items-center">
          <Button size="sm" variant="ghost" className="w-full sm:w-auto" onClick={() => setGebruiken(true)}>Generiek begrip gebruiken</Button>
        </div>
      </div>

      {/* Geen begrip zonder annotatie (19 nov 2026): een nieuw begrip ontstaat alleen uit passages, op de tab Elementen. */}
      <p className="text-sm text-ink-soft" data-nieuw-begrip-uitleg>
        Een begrip rust altijd op gemarkeerde passages. Een nieuw begrip maak je bij de{" "}
        <Link href={artefactPad(id, "annotaties")} className="underline">{ARTEFACT_LABEL.annotaties}</Link>: kies de
        passages en daarna <em>Nieuw begrip uit selectie</em>.
      </p>

      {lijst === null ? (
        !fout && <div className="space-y-2"><Skeleton className="h-12 w-full" /><Skeleton className="h-12 w-full" /></div>
      ) : (
        <Groep kop="Begrippen" telling={getoond.filter((b) => !b.regelbegrip).length} label="Begrippen in dit werkgebied"
          leeg={begrippen.length
            ? "Geen begrippen bij deze keuze."
            : `Nog geen begrippen. Kies bij de ${ARTEFACT_LABEL.annotaties} de passages waaruit een begrip ontstaat.`}>
          {getoond.filter((b) => !b.regelbegrip).map((b) => <BegripRij key={b.id} id={id} begrip={b}
            aandacht={geraakt.has(b.id)
              ? `Herbeoordelen: ${herbeoordelingZin(geraakt.get(b.id)!.passages, geraakt.get(b.id)!.relaties)}`
              : b.aandachtspunten[0]} />)}
        </Groep>
      )}
      {/* V11: een begrip dat een afleidingsregel benoemt ("bepalen …"), staat bij de regels, niet tussen de begrippen. */}
      {lijst !== null && getoond.some((b) => b.regelbegrip) && (
        <Uitklap vorm="sectie" samenvatting={`Regelbegrippen (${getoond.filter((b) => b.regelbegrip).length})`} data-regelbegrippen="">
          <Groep kop="Begrippen die een regel benoemen" label="Begrippen die een afleidingsregel benoemen" className="mt-2"
            sub="Het begrip van een regel staat bij de regel; je opent het hier of op de regelkaart.">
            {getoond.filter((b) => b.regelbegrip).map((b) => <BegripRij key={b.id} id={id} begrip={b}
              aandacht={b.aandachtspunten[0]} />)}
          </Groep>
        </Uitklap>
      )}
      {/* Wat tussen Te doen en de begrippen in valt (plan begrippen-uit-markeringen, S2). Onder de lijst, zodat er niets
          boven de begrippen bij komt als het later laadt. */}
      {lijst !== null && <NogZonderBegrip id={id} begrippen={begrippen} onGewijzigd={() => void laad()} />}
      </div>
      {gebruiken && <GeneriekGebruiken id={id} gebruikt={begrippen} onSluit={() => setGebruiken(false)} />}
    </div>
  );
}

function BegripRij({ id, begrip: b, aandacht }: { id: string; begrip: BegripSamenvatting; aandacht?: string }) {
  return (
    <GroepRij href={begripPad(id, b.id)} data-begrip-rij={b.id}
      titel={<span className={b.status === "vervangen" ? "line-through" : ""}>{b.inhoud.naam}</span>}
      status={<>
        {b.kader === "generiek" && <StatusLabel toon="lint">Generiek</StatusLabel>}
        <StatusLabel toon={BEGRIP_STATUS_TOON[b.status]}>{BEGRIP_STATUS_LABEL[b.status]}</StatusLabel>
        {isGevalideerd(b) && <GevalideerdLabel />}
      </>}
      sub={<>
        {aantal(b.aantal_koppelingen, "passage", "passages")}
        {b.inhoud.definitie && ` · ${kort(b.inhoud.definitie)}`}
        {b.vervangen_door && ` · vervangen door ${b.vervangen_door.naam}`}
        {aandacht && <span className="mt-0.5 block text-aandacht-geel-tekst">{aandacht}</span>}
      </>} />
  );
}
