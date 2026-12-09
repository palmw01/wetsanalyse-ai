"use client";

import { OverzichtRaster, OverzichtSkelet } from "@/components/ui/Pagina";
import { Leeg } from "@/components/ui/Leeg";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Melding } from "@/components/ui/Melding";
import { OverzichtBalk } from "@/components/ui/OverzichtBalk";
import { WerkgebiedKaart } from "@/components/werkgebieden/WerkgebiedKaart";
import { WerkgebiedSchil } from "@/components/werkgebieden/WerkgebiedSchil";
import { foutTekst, lijstWerkgebieden, verwijderWerkgebied } from "@/lib/api";
import type { WerkgebiedSamenvatting } from "@/lib/types";
import { metSpoor } from "@/lib/uiSpoor";
import { STATUS_LABEL, isRevisieConflict } from "@/lib/werkgebied";
import { VraagLexKnop } from "@/components/werkplek/VraagLexKnop";
import { STATUS_FILTERS, metStatus, perStatus, statusUitParam, zoek, type StatusFilter } from "@/lib/werkgebiedOverzicht";

/** Het overzicht van de werkgebieden, in de lijn van de annotaties: een statusfilter met tellers,
 *  *Door mij bewerkt* en zoeken, en kaarten in twee kolommen. Een werkgebied stel je samen met Lex in het
 *  gesprek (activiteit 1, de vraagkaarten); hier staat daarom geen formulier, maar een link naar de
 *  werkplek met de vraag klaar. */
export function WerkgebiedenClient() {
  const router = useRouter();
  const params = useSearchParams();
  const [lijst, setLijst] = useState<WerkgebiedSamenvatting[] | null>(null);
  const [status, setStatus] = useState<StatusFilter>(() => statusUitParam(params.get("status")));
  const [mijn, setMijn] = useState(false);
  const [term, setTerm] = useState("");
  const [fout, setFout] = useState<string | null>(null);

  const laad = useCallback(async () => {
    setFout(null);
    try {
      setLijst(await lijstWerkgebieden({ mijn }));
    } catch (e) {
      setFout(foutTekst(e, "De werkgebieden konden niet worden geladen."));
      setLijst([]);
    }
  }, [mijn]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    laad();
  }, [laad]);

  function kiesStatus(s: StatusFilter) {
    setStatus(s);
    // `replace`: een filterwissel is geen stap in de geschiedenis.
    router.replace(s === "alle" ? "/werkgebieden" : `/werkgebieden?status=${s}`, { scroll: false });
  }

  /** Echt wissen, zoals een annotatie (`lib/verwijderen.ts`): de kaart gaat meteen weg en komt bij een
   *  fout terug; een 412 laadt de lijst opnieuw. */
  async function verwijder(wg: WerkgebiedSamenvatting) {
    const voor = lijst;
    setLijst((l) => l?.filter((x) => x.id !== wg.id) ?? l);
    setFout(null);
    try {
      await metSpoor("werkgebied_verwijderen", () => verwijderWerkgebied(wg.id, wg.revisie));
    } catch (e) {
      setLijst(voor);
      setFout(foutTekst(e, "Het werkgebied is niet verwijderd."));
      if (isRevisieConflict(e)) await laad();
    }
  }

  const alles = lijst ?? [];
  const aantal = perStatus(alles);
  const getoond = zoek(metStatus(alles, status), term);
  return (
    <WerkgebiedSchil titel="Werkgebieden" onFout={setFout}>
      <header className="mb-5 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="font-display text-lg font-semibold text-lint">Werkgebieden</h1>
          <p className="mt-1 max-w-2xl text-sm text-muted">
            Een werkgebied brengt bepalingen samen rond één analysevraag. De bepalingen en hun
            annotaties blijven gedeeld; een werkgebied legt alleen vast welke erbij horen en waarom.
          </p>
        </div>
        {/* Een nieuw werkgebied stel je samen in het gesprek: de suggesties van het overzicht staan daar klaar. */}
        <VraagLexKnop primair overzicht="werkgebieden" naam="Bespreek met Lex, bijvoorbeeld een nieuw werkgebied" className="shrink-0" />
      </header>

      <OverzichtBalk
        filters={STATUS_FILTERS.map((s) => ({ waarde: s, label: s === "alle" ? "Alle" : STATUS_LABEL[s], aantal: aantal[s] }))}
        gekozen={status}
        onKies={kiesStatus}
        filterLabel="Status"
        mijn={mijn}
        onMijn={setMijn}
        zoekterm={term}
        onZoek={setTerm}
        zoekLabel="Zoeken in werkgebieden"
        placeholder="Zoek op naam of analysevraag"
      />

      {fout && (
        <Melding type="fout" className="mb-4">
          {fout}
        </Melding>
      )}

      {lijst === null ? (
        <OverzichtSkelet />
      ) : alles.length === 0 && !mijn ? (
        <Leeg kader>
          Nog geen werkgebieden. Stel er samen met Lex een samen: de knop rechtsboven opent het gesprek.
        </Leeg>
      ) : getoond.length === 0 ? (
        <Leeg kader>
          Geen werkgebied dat hierop past.
        </Leeg>
      ) : (
        <OverzichtRaster data-testid="werkgebieden-overzicht">
          {getoond.map((wg) => <WerkgebiedKaart key={wg.id} wg={wg} onVerwijder={() => verwijder(wg)} />)}
        </OverzichtRaster>
      )}
    </WerkgebiedSchil>
  );
}
