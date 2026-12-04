import { Uitklap } from "@/components/ui/Uitklap";
import { KENNIS_AFSPRAKEN, KENNIS_EISEN } from "@/lib/kennisvoorstel";

/** De eisen aan een stuk in de kennisbank en de afspraken eromheen (plan contenttoets-bronnen, T0), ingeklapt. Staat bij
 *  Beheer › Kennisbank en bij een voorstel vanuit de contenttoets. */
export function KennisEisen({ className = "" }: { className?: string }) {
  return (
    <Uitklap vorm="kader" className={className} data-kennis-eisen
      samenvatting="Eisen aan een stuk in de kennisbank, en de afspraken">
      <div className="space-y-3 pb-1 pt-2 text-sm text-ink">
        <ul className="list-disc space-y-1 pl-5">
          {KENNIS_EISEN.map((e) => <li key={e.kop}><span className="font-medium">{e.kop}.</span> {e.tekst}</li>)}
        </ul>
        <div>
          <p className="text-xs font-medium text-muted">Afspraken</p>
          <ul className="list-disc space-y-1 pl-5">
            {KENNIS_AFSPRAKEN.map((a) => <li key={a}>{a}</li>)}
          </ul>
        </div>
      </div>
    </Uitklap>
  );
}
