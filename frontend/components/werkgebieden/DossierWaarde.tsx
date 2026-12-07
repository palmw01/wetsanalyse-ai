import { metLeesbareBronnen } from "@/lib/bronKandidaten";
import type { WerkgebiedSamenvatting } from "@/lib/types";
import { praktijkvoorbeeldenVan, type DossierVeld } from "@/lib/werkgebied";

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
