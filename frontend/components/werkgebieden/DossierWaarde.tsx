import { metLeesbareBronnen } from "@/lib/bronKandidaten";
import type { ReactNode } from "react";

import { LeegWaarde } from "@/components/ui/Leeg";
import type { WerkgebiedSamenvatting } from "@/lib/types";
import { dossierRegelingen, praktijkvoorbeeldenVan, type DossierVeld } from "@/lib/werkgebied";

/** De waarde van één dossierveld, overal gelijk (de samenvatting en de kaart van het dossier). De praktijkvoorbeelden
 *  (G7) zijn een lijst: met meer dan één staan ze genummerd, van gangbaar naar zeldzaam. `null` als het veld leeg is: de
 *  plek zegt zelf wat er ontbreekt. */
export function DossierWaarde({ wg, veld }: { wg: WerkgebiedSamenvatting; veld: DossierVeld }) {
  if (veld === "praktijkvoorbeeld") {
    const v = praktijkvoorbeeldenVan(wg);
    if (v.length > 1) {
      return (
        <ol className="list-decimal space-y-1 pl-5" data-praktijkvoorbeelden>
          {v.map((t, i) => <li key={i} className="whitespace-pre-line">{metLeesbareBronnen(t)}{i === 0 ? " (meest gangbaar)" : ""}</li>)}
        </ol>
      );
    }
  }
  const tekst = (wg[veld] ?? "").trim();
  return tekst ? <span className="whitespace-pre-line">{metLeesbareBronnen(wg[veld] ?? "")}</span> : null;
}

/** De regelingen van het dossier, overal gelijk (de samenvatting en de kaart van het dossier): het zoekbereik en de
 *  regelingen uit de bronselectie (`dossierRegelingen`). Zonder zoekbereik zegt één regel waar de namen vandaan komen;
 *  naast een zoekbereik staat het bij de regeling zelf. */
export function DossierRegelingen({ wg, leeg }: {
  wg: Parameters<typeof dossierRegelingen>[0];
  leeg: ReactNode;
}) {
  const rijen = dossierRegelingen(wg);
  if (!rijen.length) return <LeegWaarde>{leeg}</LeegWaarde>;
  const zonderZoekbereik = rijen.every((r) => r.herkomst === "bronselectie");
  return (
    <div data-dossier-regelingen>
      <ul className="space-y-0.5">
        {rijen.map((r) => (
          <li key={r.bwb_id} data-regeling-herkomst={r.herkomst}>
            {r.label}
            {r.herkomst === "bronselectie" && !zonderZoekbereik && <span className="text-muted"> · alleen in de bronselectie</span>}
          </li>
        ))}
      </ul>
      {zonderZoekbereik && (
        <p className="mt-1 text-xs text-muted">De regelingen van de bronselectie; er is nog geen zoekbereik vastgelegd.</p>
      )}
    </div>
  );
}
