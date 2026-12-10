"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { aantal } from "@/lib/aantal";
import { Button } from "@/components/ui/Button";
import { ButtonRow } from "@/components/ui/ButtonRow";
import { BewerkVoet } from "@/components/ui/Bewerkbaar";
import { Input, Select } from "@/components/ui/Field";
import { KlasseLabel } from "@/components/ui/Lijst";
import { Groep, GroepRij } from "@/components/ui/Pagina";
import { Uitklap } from "@/components/ui/Uitklap";
import {
  foutTekst, haalBegrip, haalDekking, haalGroepen, koppelElementen, maakBegrip, zetBuitenBehandeling,
} from "@/lib/api";
import { koppelbaar, landingTeller, perBlok, termenZonderBegrip, type TermRij } from "@/lib/begrippentabel";
import type { BegripSamenvatting, Dekking, GroepenAntwoord } from "@/lib/types";
import { isRevisieConflict } from "@/lib/werkgebied";

/** *Nog zonder begrip* (plan begrippen-uit-markeringen, S2): wat tussen *Te doen* (de voorstellen van Lex) en de
 *  begrippen in valt – de markeringen die nergens landen, per term en per blok in de volgorde van de methode. Bovenaan
 *  hoeveel er landt en hoeveel begrippen af zijn. Per term drie handelingen, één tegelijk: een begrip maken, koppelen aan
 *  een begrip (ook als waarde), of geen begrip met een reden. Wat Lex moet doen, vraag je in het gesprek.
 *
 *  Faalt de dekking, dan staat er niets: de lijst erboven is er gewoon. */
export function NogZonderBegrip({ id, begrippen, onGewijzigd }: {
  id: string;
  begrippen: readonly BegripSamenvatting[];
  /** Na een handeling: de begrippen erboven opnieuw laden. */
  onGewijzigd: () => void;
}) {
  const [dekking, setDekking] = useState<Dekking | null>(null);
  const [groepen, setGroepen] = useState<GroepenAntwoord | null>(null);
  const [open, setOpen] = useState<string | null>(null);

  const laad = useCallback(async () => {
    const [d, g] = await Promise.all([haalDekking(id).catch(() => null), haalGroepen(id).catch(() => null)]);
    setDekking(d);
    setGroepen(g);
  }, [id]);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void laad();
  }, [laad]);

  const blokken = useMemo(() => perBlok(termenZonderBegrip(dekking, groepen)), [dekking, groepen]);
  const teller = landingTeller(dekking);
  const doelen = useMemo(() => koppelbaar(begrippen), [begrippen]);
  if (!teller) return null;
  const aantalTermen = blokken.reduce((n, b) => n + b.rijen.length, 0);

  const klaar = async () => {
    setOpen(null);
    await laad();
    onGewijzigd();
  };

  return (
    <section className="space-y-4" aria-label="Nog zonder begrip" data-nog-zonder-begrip>
      <Groep kop="Nog zonder begrip" telling={aantalTermen ? aantal(aantalTermen, "term", "termen") : undefined}
        label="Termen zonder begrip"
        sub={<span data-landing>
          {teller.geland} van {aantal(teller.totaal, "markering landt", "markeringen landen")} bij een begrip ·{" "}
          {teller.begrippenAf} van {aantal(teller.begrippen, "begrip", "begrippen")} af
        </span>}
        leeg={aantalTermen ? undefined : "Elke markering landt bij een begrip, in een voorstel of bij haar drager."} />
      {blokken.map(({ blok, rijen }) => {
        const groep = (
          <Groep key={blok.id} kop={blok.kop} telling={rijen.length} sub={blok.uitleg} label={blok.kop} data-blok={blok.id}>
            {rijen.map((r) => (
              <TermRijItem key={r.sleutel} id={id} rij={r} doelen={doelen} open={open === r.sleutel}
                onWissel={() => setOpen((o) => (o === r.sleutel ? null : r.sleutel))} onKlaar={klaar} />
            ))}
          </Groep>
        );
        return blok.ingeklapt
          ? <Uitklap key={blok.id} vorm="sectie" samenvatting={`${blok.kop} (${rijen.length})`}>{groep}</Uitklap>
          : groep;
      })}
    </section>
  );
}

type Stap = "maken" | "koppelen" | "geen";

function TermRijItem({ id, rij: r, doelen, open, onWissel, onKlaar }: {
  id: string;
  rij: TermRij;
  doelen: readonly BegripSamenvatting[];
  open: boolean;
  onWissel: () => void;
  onKlaar: () => Promise<void>;
}) {
  return (
    <GroepRij data-term-rij={r.sleutel} uitklap={{ open, onWissel, label: `${r.naam}: markeringen en handelingen` }}
      titel={r.naam} sub={aantal(r.elementen.length, "markering", "markeringen")}
      status={r.klasse ? <KlasseLabel klasse={r.klasse} klein /> : undefined}
      onder={open ? <TermHandelingen id={id} rij={r} doelen={doelen} onKlaar={onKlaar} /> : undefined} />
  );
}

/** De markeringen van een term (bij meer: aan te vinken, zo splits je een homoniem) en één handeling tegelijk. */
function TermHandelingen({ id, rij: r, doelen, onKlaar }: {
  id: string;
  rij: TermRij;
  doelen: readonly BegripSamenvatting[];
  onKlaar: () => Promise<void>;
}) {
  const [stap, setStap] = useState<Stap | null>(null);
  const [gekozen, setGekozen] = useState<Set<string>>(() => new Set(r.elementen.map((e) => e.element_id)));
  const [naam, setNaam] = useState(r.naam);
  const [doel, setDoel] = useState("");
  const [alsWaarde, setAlsWaarde] = useState(r.kanWaarde && r.blok === "variabelen");
  const [reden, setReden] = useState("");
  const [bezig, setBezig] = useState(false);
  const [fout, setFout] = useState<string | null>(null);
  const ids = r.elementen.filter((e) => gekozen.has(e.element_id)).map((e) => e.element_id);

  async function doe(actie: () => Promise<unknown>) {
    setBezig(true);
    setFout(null);
    try {
      await actie();
      await onKlaar();
    } catch (e) {
      setFout(foutTekst(e, "Dat is niet gelukt."));
      setBezig(false);
    }
  }

  async function koppel() {
    const rol = alsWaarde ? "waarde" : "duiding";
    // Met de revisie van nu; één keer opnieuw als iemand het begrip intussen wijzigde.
    for (let poging = 0; ; poging++) {
      const huidig = await haalBegrip(id, doel);
      try {
        return await koppelElementen(id, doel, { verwachte_revisie: huidig.revisie, element_ids: ids, rol });
      } catch (e) {
        if (poging > 0 || !isRevisieConflict(e)) throw e;
      }
    }
  }

  const sluit = () => { setStap(null); setFout(null); };

  return (
    <div className="space-y-3 border-t border-line px-4 py-3" data-term-handelingen>
      {r.elementen.length > 1 ? (
        <fieldset className="space-y-1.5">
          <legend className="sr-only">Welke markeringen</legend>
          {r.elementen.map((e) => (
            <label key={e.element_id} className="flex items-start gap-2 text-sm text-ink">
              <input type="checkbox" className="mt-1" checked={gekozen.has(e.element_id)} onChange={() => setGekozen((g) => {
                const n = new Set(g);
                if (n.has(e.element_id)) n.delete(e.element_id); else n.add(e.element_id);
                return n;
              })} />
              <span>“{e.tekst}” <span className="text-muted">· {e.klasse}</span></span>
            </label>
          ))}
        </fieldset>
      ) : (
        <p className="text-sm text-ink">“{r.elementen[0].tekst}” <span className="text-muted">· {r.elementen[0].klasse}</span></p>
      )}

      {stap === null && (
        <ButtonRow align="start">
          <Button size="sm" disabled={!ids.length} onClick={() => setStap("maken")}>Begrip maken</Button>
          <Button size="sm" variant="secondary" disabled={!ids.length || !doelen.length} onClick={() => setStap("koppelen")}>
            Koppelen aan begrip
          </Button>
          <Button size="sm" variant="ghost" disabled={!ids.length} onClick={() => setStap("geen")}>Geen begrip</Button>
        </ButtonRow>
      )}

      {stap === "maken" && (
        <div>
          <Input value={naam} onChange={(e) => setNaam(e.target.value)} aria-label="Naam van het begrip" maxLength={200} autoFocus />
          <BewerkVoet onAnnuleer={sluit} bezig={bezig} gewijzigd={!!naam.trim()} opslaanTekst="Begrip maken" fout={fout}
            onOpslaan={() => void doe(() => maakBegrip(id, { inhoud: { naam: naam.trim() }, element_ids: ids, rol: "duiding" }))} />
        </div>
      )}

      {stap === "koppelen" && (
        <div className="space-y-2">
          <Select value={doel} onChange={(e) => setDoel(e.target.value)} aria-label="Begrip" autoFocus>
            <option value="">Kies een begrip…</option>
            {doelen.map((b) => <option key={b.id} value={b.id}>{b.inhoud.naam}</option>)}
          </Select>
          {r.kanWaarde && (
            <label className="flex items-center gap-2 text-sm text-ink">
              <input type="checkbox" checked={alsWaarde} onChange={(e) => setAlsWaarde(e.target.checked)} />
              Als waarde van dit begrip
            </label>
          )}
          <BewerkVoet onAnnuleer={sluit} bezig={bezig} gewijzigd={!!doel} opslaanTekst="Koppelen" fout={fout}
            onOpslaan={() => void doe(koppel)} />
        </div>
      )}

      {stap === "geen" && (
        <div>
          <Input value={reden} onChange={(e) => setReden(e.target.value)} placeholder="Waarom deze markering geen begrip nodig heeft"
            aria-label="Reden voor geen begrip" maxLength={2000} autoFocus />
          <BewerkVoet onAnnuleer={sluit} bezig={bezig} gewijzigd={!!reden.trim()} opslaanTekst="Geen begrip" fout={fout}
            onOpslaan={() => void doe(() => zetBuitenBehandeling(id, { element_ids: ids, reden: reden.trim() }))} />
        </div>
      )}
    </div>
  );
}
