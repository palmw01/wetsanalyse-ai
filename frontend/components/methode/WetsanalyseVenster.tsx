"use client";

import { useSearchParams } from "next/navigation";
import { Dialog } from "@/components/ui/Dialog";
import { WETSANALYSE_PARAM, stapUitParam } from "@/lib/wetsanalyseUitleg";
import { kiesWetsanalyseStap, sluitWetsanalyse } from "@/lib/wetsanalyseVenster";
import { WetsanalyseUitleg } from "./WetsanalyseUitleg";

/** De uitleg van de methode op elke pagina: open zolang `?wetsanalyse=<stap>` in de URL staat, ook na herladen of via een
 *  link. Dezelfde vorm als het instellingenvenster (`Dialog` `center`, `lib/paramVenster.ts`); een stap kiezen vervangt de
 *  stap in de geschiedenis, dus de terugknop sluit het venster. Openen: `/wetsanalyse` in de werkplek (`openWetsanalyse`).
 *  De rondleiding kan hier later als eigen stap of tab bij: een regel in `STAPPEN` (`lib/wetsanalyseUitleg.ts`). */
export function WetsanalyseVenster() {
  const stap = stapUitParam(useSearchParams().get(WETSANALYSE_PARAM));
  if (!stap) return null;
  return (
    <Dialog label="Methode Wetsanalyse" variant="center" onSluit={sluitWetsanalyse}
      kop={{ titel: "Methode Wetsanalyse", uitleg: "Vier startactiviteiten en zes hoofdactiviteiten, ook wat Lex (nog) niet doet",
        sluitLabel: "Uitleg sluiten" }}>
      <WetsanalyseUitleg actief={stap} onKies={kiesWetsanalyseStap} />
    </Dialog>
  );
}
