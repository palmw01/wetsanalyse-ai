"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { aantal } from "@/lib/aantal";
import { Button } from "@/components/ui/Button";
import { BevestigKnop } from "@/components/ui/BevestigKnop";
import { Input, Select } from "@/components/ui/Field";
import { FilterChip, KeuzeRij } from "@/components/ui/FilterChip";
import { Leeg } from "@/components/ui/Leeg";
import { KlasseLabel, StatusLabel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { Groep, GroepRij } from "@/components/ui/Pagina";
import { Skeleton } from "@/components/ui/Skeleton";
import { Uitklap } from "@/components/ui/Uitklap";
import {
  akkoordGroep, besluitGroep, foutTekst, haalBegrip, haalDekking, haalGroepen, koppelElementen, koppelGroep, lijstBegrippen,
  maakBegrip, zetBuitenBehandeling,
} from "@/lib/api";
import {
  RIJSTAND_LABEL, RIJSTAND_VOLGORDE, filterRijen, groeneVoorstellen, klassenIn, landingTeller, perBlok, tabelRijen, uitwerking,
  type RijStand, type TabelFilter, type TabelRij,
} from "@/lib/begrippentabel";
import type { BegrippenLijst, Dekking, GroepenAntwoord, KoppelRol } from "@/lib/types";
import { isRevisieConflict } from "@/lib/werkgebied";
import { begripPad } from "@/lib/werkgebiedPaden";

const STAND_TOON: Record<RijStand, "geel" | "groen" | "neutraal" | "lint"> = {
  voorstel: "lint", kandidaat: "neutraal", aangenomen: "neutraal", af: "groen", geen: "neutraal",
};

/** De begrippentabel (plan begrippen-uit-markeringen, S2): één rij per begrip of kandidaatbegrip, per blok in de volgorde
 *  van de methode. Hier lees, bewerk en besluit je; een nieuwe ronde van Lex vraag je in het gesprek. Bovenaan de landing
 *  (maat 1) en hoeveel begrippen af zijn (maat 2). */
export function BegrippenTabel({ id }: { id: string }) {
  const [dekking, setDekking] = useState<Dekking | null>(null);
  const [lijst, setLijst] = useState<BegrippenLijst | null>(null);
  const [groepen, setGroepen] = useState<GroepenAntwoord | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  const [geladen, setGeladen] = useState(false);
  const [filter, setFilter] = useState<TabelFilter>({ stand: "alle", klasse: "alle" });
  const [open, setOpen] = useState<string | null>(null);

  const laad = useCallback(async () => {
    setFout(null);
    try {
      // De groepen zijn bijzaak: zonder ronde van Lex staat de tabel er toch, met de termen.
      const [d, l, g] = await Promise.all([haalDekking(id), lijstBegrippen(id), haalGroepen(id).catch(() => null)]);
      setDekking(d);
      setLijst(l);
      setGroepen(g);
    } catch (e) {
      setFout(foutTekst(e, "De begrippentabel kon niet worden geladen."));
    } finally {
      setGeladen(true);
    }
  }, [id]);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void laad();
  }, [laad]);

  const begrippen = useMemo(() => lijst?.begrippen ?? [], [lijst]);
  const rijen = useMemo(() => tabelRijen(dekking, begrippen, groepen), [dekking, begrippen, groepen]);
  const blokken = useMemo(() => perBlok(filterRijen(rijen, filter)), [rijen, filter]);
  const teller = landingTeller(dekking);
  const klassen = useMemo(() => klassenIn(rijen), [rijen]);

  if (!geladen) return <div className="space-y-2" aria-busy="true"><Skeleton className="h-10 w-full" /><Skeleton className="h-12 w-full" /></div>;
  if (fout) return <Melding type="fout">{fout}</Melding>;
  if (!dekking) return null;

  return (
    <section className="space-y-4" aria-label="Begrippentabel" data-begrippentabel>
      {teller && (
        <p className="text-sm text-ink" data-landing>
          <span className="font-semibold">{teller.geland}</span> van {teller.totaal} markeringen landen ergens ·{" "}
          <span className="font-semibold">{teller.begrippenAf}</span> van {aantal(teller.begrippen, "begrip", "begrippen")} af
        </p>
      )}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <KeuzeRij label="Stand">
          {(["alle", ...RIJSTAND_VOLGORDE] as const).map((s) => (
            <FilterChip key={s} gekozen={filter.stand === s} onKies={() => setFilter((f) => ({ ...f, stand: s }))}>
              {s === "alle" ? "Alle" : RIJSTAND_LABEL[s]}
            </FilterChip>
          ))}
        </KeuzeRij>
        <Select aria-label="Klasse" value={filter.klasse} onChange={(e) => setFilter((f) => ({ ...f, klasse: e.target.value }))} className="sm:ml-auto sm:w-64">
          <option value="alle">Alle klassen</option>
          {klassen.map((k) => <option key={k} value={k}>{k}</option>)}
        </Select>
      </div>

      {blokken.length === 0 && <Leeg>Geen rijen bij deze keuze.</Leeg>}
      {blokken.map(({ blok, rijen: br }) => {
        const inhoud = (
          <Groep key={blok.id} kop={blok.kop} telling={aantal(br.length, "rij", "rijen")} label={blok.kop} sub={blok.uitleg}
            data-blok={blok.id} status={<GroenAannemen id={id} rijen={br} onKlaar={laad} />}>
            {br.map((r) => (
              <TabelRijItem key={r.sleutel} id={id} rij={r} open={open === r.sleutel}
                onWissel={() => setOpen((o) => (o === r.sleutel ? null : r.sleutel))}
                rijen={rijen} begrippen={begrippen} onKlaar={async () => { setOpen(null); await laad(); }} />
            ))}
          </Groep>
        );
        return blok.ingeklapt
          ? <Uitklap key={blok.id} vorm="sectie" samenvatting={`${blok.kop} (${br.reduce((n, r) => n + r.elementen.length, 0)})`}>{inhoud}</Uitklap>
          : inhoud;
      })}
    </section>
  );
}

/** *Alle groene aannemen* per blok, met een bevestiging die zegt hoeveel rijen en markeringen (besluit V5). Aannemen maakt
 *  een begrip als concept: af is het pas na het uitwerken en accorderen. */
function GroenAannemen({ id, rijen, onKlaar }: { id: string; rijen: readonly TabelRij[]; onKlaar: () => Promise<void> }) {
  const groen = groeneVoorstellen(rijen);
  const [fout, setFout] = useState<string | null>(null);
  if (!groen.rijen.length) return null;
  return (
    <span className="flex flex-col items-end gap-1">
      <BevestigKnop
        bevestigTekst={`${aantal(groen.rijen.length, "voorstel", "voorstellen")} met ${aantal(groen.markeringen, "markering", "markeringen")} aannemen?`}
        className="text-xs" ariaLabel="Alle groene voorstellen van dit blok aannemen"
        onBevestig={async () => {
          setFout(null);
          let mislukt = 0;
          for (const r of groen.rijen) {
            try {
              await akkoordGroep(id, { groep_ids: [r.groep!.id], naam: r.naam });
            } catch {
              mislukt++;
            }
          }
          if (mislukt) setFout(`${aantal(mislukt, "voorstel lukte", "voorstellen lukten")} niet; die staan er nog.`);
          await onKlaar();
        }}>
        Alle groene aannemen
      </BevestigKnop>
      {fout && <Melding type="fout" compact>{fout}</Melding>}
    </span>
  );
}

function TabelRijItem({ id, rij: r, open, onWissel, rijen, begrippen, onKlaar }: {
  id: string;
  rij: TabelRij;
  open: boolean;
  onWissel: () => void;
  rijen: readonly TabelRij[];
  begrippen: BegrippenLijst["begrippen"];
  onKlaar: () => Promise<void>;
}) {
  const werk = uitwerking(r.begrip);
  const sub = [
    aantal(r.elementen.length, "markering", "markeringen"),
    r.bronnen ? aantal(r.bronnen, "vindplaats", "vindplaatsen") : "",
    werk.length ? werk.join(", ") : "",
    r.stand === "aangenomen" && r.mist.length ? `mist: ${r.mist[0]}` : "",
  ].filter(Boolean).join(" · ");
  return (
    <GroepRij data-tabel-rij={r.sleutel} uitklap={{ open, onWissel, label: `${r.naam}: markeringen en acties` }}
      titel={r.naam} sub={sub}
      status={<>
        {r.klasse && <KlasseLabel klasse={r.klasse} />}
        <StatusLabel toon={STAND_TOON[r.stand]}>{RIJSTAND_LABEL[r.stand]}</StatusLabel>
        {r.aandacht && <StatusLabel toon={r.aandacht === "groen" ? "groen" : "geel"}>{r.aandacht === "groen" ? "zeker" : "twijfel"}</StatusLabel>}
      </>}
      onder={open ? (
        <div className="space-y-3 border-t border-line px-4 py-3" data-rij-detail>
          <ul className="space-y-1 text-xs text-ink-soft">
            {r.elementen.map((e) => (
              <li key={e.element_id}>
                <span className="text-ink">“{e.tekst}”</span> · {e.klasse}
                {e.begrippen.length > 0 && ` · ${e.begrippen.map((b) => `${b.naam} (${b.rol})`).join(", ")}`}
                {e.buiten_behandeling && ` · geen begrip: ${e.buiten_behandeling.reden}`}
              </li>
            ))}
          </ul>
          {r.soort === "begrip" && r.begrip && (
            <Link href={begripPad(id, r.begrip.id)} className="text-sm text-lint underline" data-uitwerken>
              Uitwerken: definitie, uitleg en voorbeelden
            </Link>
          )}
          {(r.soort === "groep" || r.soort === "term") && (
            <RijActies id={id} rij={r} rijen={rijen} begrippen={begrippen} onKlaar={onKlaar} />
          )}
        </div>
      ) : undefined} />
  );
}

type Handeling = "aannemen" | "splitsen" | "samenvoegen" | "koppelen" | "geen";

/** De acties op een voorstel of een term: aannemen (eventueel met een andere naam), splitsen (homoniem: een deel van de
 *  markeringen), samenvoegen met een ander voorstel (synoniem), koppelen aan een bestaand begrip (ook als waarde), of geen
 *  begrip met een reden. */
function RijActies({ id, rij: r, rijen, begrippen, onKlaar }: {
  id: string;
  rij: TabelRij;
  rijen: readonly TabelRij[];
  begrippen: BegrippenLijst["begrippen"];
  onKlaar: () => Promise<void>;
}) {
  const [handeling, setHandeling] = useState<Handeling>("aannemen");
  const [naam, setNaam] = useState(r.naam);
  const [gekozen, setGekozen] = useState<Set<string>>(new Set(r.elementen.map((e) => e.element_id)));
  const [ander, setAnder] = useState("");
  const [doel, setDoel] = useState("");
  const [rol, setRol] = useState<KoppelRol>(r.blok === "variabelen" ? "waarde" : "duiding");
  const [reden, setReden] = useState("");
  const [bezig, setBezig] = useState(false);
  const [fout, setFout] = useState<string | null>(null);
  const andereVoorstellen = rijen.filter((x) => x.soort === "groep" && x.sleutel !== r.sleutel);
  const kiesbaar = begrippen.filter((b) => b.status !== "vervangen" && !b.regelbegrip);
  const alle = r.elementen.map((e) => e.element_id);

  async function doe(actie: () => Promise<unknown>) {
    setBezig(true);
    setFout(null);
    try {
      await actie();
      await onKlaar();
    } catch (e) {
      setFout(foutTekst(e, "Dat is niet gelukt."));
    } finally {
      setBezig(false);
    }
  }

  async function koppel(elementIds: string[]) {
    if (r.soort === "groep" && rol === "duiding") return koppelGroep(id, r.groep!.id, doel, elementIds);
    // Zonder groep (of als waarde): koppelen met de revisie van nu, één keer opnieuw bij een tussentijdse wijziging.
    for (let poging = 0; ; poging++) {
      const huidig = await haalBegrip(id, doel);
      try {
        return await koppelElementen(id, doel, { verwachte_revisie: huidig.revisie, element_ids: elementIds, rol });
      } catch (e) {
        if (poging > 0 || !isRevisieConflict(e)) throw e;
      }
    }
  }

  async function aannemen(elementIds: string[], groepIds?: string[]) {
    if (r.soort === "groep") return akkoordGroep(id, { groep_ids: groepIds ?? [r.groep!.id], naam: naam.trim(), element_ids: elementIds });
    return maakBegrip(id, { inhoud: { naam: naam.trim() }, element_ids: elementIds, rol: "duiding" });
  }

  const KEUZES: { id: Handeling; label: string; alleenGroep?: boolean }[] = [
    { id: "aannemen", label: "Aannemen" },
    { id: "splitsen", label: "Splitsen" },
    { id: "samenvoegen", label: "Samenvoegen met…", alleenGroep: true },
    { id: "koppelen", label: "Koppelen aan begrip" },
    { id: "geen", label: "Geen begrip" },
  ];

  return (
    <div className="space-y-2" data-rij-acties>
      <KeuzeRij label="Handeling">
        {KEUZES.filter((k) => !k.alleenGroep || (r.soort === "groep" && andereVoorstellen.length)).map((k) => (
          <FilterChip key={k.id} gekozen={handeling === k.id} onKies={() => setHandeling(k.id)}>{k.label}</FilterChip>
        ))}
      </KeuzeRij>

      {(handeling === "aannemen" || handeling === "splitsen" || handeling === "samenvoegen") && (
        <Input value={naam} onChange={(e) => setNaam(e.target.value)} aria-label="Naam van het begrip" maxLength={200} />
      )}
      {(handeling === "splitsen" || handeling === "koppelen" || handeling === "geen") && r.elementen.length > 1 && (
        <fieldset className="space-y-1 text-xs">
          <legend className="text-muted">Welke markeringen</legend>
          {r.elementen.map((e) => (
            <label key={e.element_id} className="flex items-center gap-2">
              <input type="checkbox" checked={gekozen.has(e.element_id)} onChange={() => setGekozen((g) => {
                const n = new Set(g);
                if (n.has(e.element_id)) n.delete(e.element_id); else n.add(e.element_id);
                return n;
              })} />
              “{e.tekst}”
            </label>
          ))}
        </fieldset>
      )}
      {handeling === "samenvoegen" && (
        <Select value={ander} onChange={(e) => setAnder(e.target.value)} aria-label="Samenvoegen met voorstel">
          <option value="">Kies een voorstel…</option>
          {andereVoorstellen.map((x) => <option key={x.sleutel} value={x.groep!.id}>{x.naam} ({x.elementen.length})</option>)}
        </Select>
      )}
      {handeling === "koppelen" && (
        <div className="flex flex-col gap-2 sm:flex-row">
          <Select value={doel} onChange={(e) => setDoel(e.target.value)} aria-label="Bestaand begrip">
            <option value="">Kies een begrip…</option>
            {kiesbaar.map((b) => <option key={b.id} value={b.id}>{b.inhoud.naam}</option>)}
          </Select>
          <Select value={rol} onChange={(e) => setRol(e.target.value as KoppelRol)} aria-label="Als" className="sm:w-56">
            <option value="duiding">duidt het begrip aan</option>
            <option value="waarde">een waarde van het begrip</option>
            <option value="context">context</option>
          </Select>
        </div>
      )}
      {handeling === "geen" && (
        <Input value={reden} onChange={(e) => setReden(e.target.value)} placeholder="Waarom geen begrip nodig is"
          aria-label="Reden voor geen begrip" maxLength={2000} />
      )}

      <Button size="sm" disabled={bezig
        || ((handeling === "aannemen" || handeling === "splitsen" || handeling === "samenvoegen") && !naam.trim())
        || (handeling === "samenvoegen" && !ander) || (handeling === "koppelen" && !doel)
        || (handeling === "geen" && !reden.trim()) || (handeling !== "aannemen" && handeling !== "samenvoegen" && !gekozen.size)}
        className="w-full sm:w-auto"
        onClick={() => void doe(async () => {
          const keuze = r.elementen.length > 1 ? [...gekozen] : alle;
          if (handeling === "aannemen") return aannemen(alle);
          if (handeling === "splitsen") return aannemen(keuze);
          if (handeling === "samenvoegen") {
            const andere = rijen.find((x) => x.groep?.id === ander);
            return aannemen([...alle, ...(andere?.elementen.map((e) => e.element_id) ?? [])], [r.groep!.id, ander]);
          }
          if (handeling === "koppelen") return koppel(keuze);
          if (r.soort === "groep" && keuze.length === alle.length) return besluitGroep(id, r.groep!.id, "afwijzen", reden.trim(), "buiten_behandeling");
          return zetBuitenBehandeling(id, { element_ids: keuze, reden: reden.trim() });
        })}>
        {{ aannemen: "Aannemen als begrip", splitsen: "Neem de gekozen markeringen aan", samenvoegen: "Samen aannemen",
          koppelen: "Koppelen", geen: "Geen begrip" }[handeling]}
      </Button>
      {fout && <Melding type="fout" compact>{fout}</Melding>}
    </div>
  );
}
