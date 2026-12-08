"use client";

import { useCallback, useEffect, useState } from "react";
import { PuntRij } from "@/components/werkgebieden/OpenPunten";
import { LaadStand } from "@/components/ui/LaadStand";
import { Leeg } from "@/components/ui/Leeg";
import { Lijst } from "@/components/ui/Lijst";
import { aantal } from "@/lib/aantal";
import { foutTekst, lijstOpenPunten } from "@/lib/api";
import { puntenVanKaart, type Keuzekaart } from "@/lib/keuzekaart";
import type { OpenPunt } from "@/lib/openPunten";
import { KeuzeKaartKader } from "./KeuzeKaart";

/** De open punten die Lex in het gesprek voorlegt (plan methode-gaten fase 4a, R3-rest): per punt dezelfde rij als op de
 *  regelkaart (`PuntRij`), met de lezingen, hun tekst en grondslag, de methode en je reden. Lex kiest niets; het besluit
 *  gaat met jouw sessie naar `besluitOpenPunt`, dus het geldt meteen voor de regel. De punten komen live uit de api, zodat
 *  de kaart ook na herladen of een besluit elders de stand van nu toont. */
export function OpenPuntKeuzeKaart({ kaart, alleenLezen = false }: { kaart: Keuzekaart; alleenLezen?: boolean }) {
  const [punten, setPunten] = useState<OpenPunt[] | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  const [lading, setLading] = useState(0);
  const laad = useCallback(() => setLading((n) => n + 1), []);
  const wid = kaart.werkgebied_id;
  const regelId = kaart.regel?.id ?? "";

  useEffect(() => {
    let levend = true;
    lijstOpenPunten(wid, regelId ? { soort: "regel", id: regelId } : null, { labels: !regelId })
      .then((p) => { if (levend) { setPunten(puntenVanKaart(kaart, p)); setFout(null); } })
      .catch((e) => levend && setFout(foutTekst(e, "De open punten kon niet worden geladen.")));
    return () => { levend = false; };
  }, [wid, regelId, kaart, lading]);

  const kop = kaart.regel ? `Open punten bij ${kaart.regel.naam || "de regel"}` : "Open punten";
  const nogOpen = punten?.filter((p) => p.status === "open").length;
  return (
    <KeuzeKaartKader kop={kop} data-keuzekaart={wid}
      telling={nogOpen === undefined ? aantal(kaart.punten.length, "punt", "punten")
        : nogOpen ? `${nogOpen} open` : "alles besloten"}>
      <div className="px-4 py-2">
        {fout || !punten ? (
          <LaadStand wat="De open punten" fout={fout} onOpnieuw={laad} skelet="rijen" compact />
        ) : !punten.length ? (
          <Leeg>Deze punten staan er niet meer.</Leeg>
        ) : (
          <Lijst label={kop}>
            {punten.map((p) => (
              <PuntRij key={p.id} punt={p} werkgebiedId={wid} alleenLezen={alleenLezen} onGewijzigd={laad}
                metAanhaking={!regelId} />
            ))}
          </Lijst>
        )}
      </div>
    </KeuzeKaartKader>
  );
}
