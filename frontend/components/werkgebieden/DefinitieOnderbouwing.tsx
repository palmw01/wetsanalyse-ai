"use client";

import { Uitklap } from "@/components/ui/Uitklap";
import Link from "next/link";

import { interpretatiebronZin } from "@/lib/begrippen";
import { plekNaam } from "@/lib/bronKandidaten";
import { duidingZin, onderbouwingKop } from "@/lib/kaartVoorstel";
import type { DefinitieOnderbouwing as Onderbouwing, GeciteerdeBron } from "@/lib/types";
import { bronPad } from "@/lib/werkgebiedPaden";

/** Waarop een overgenomen definitie rust (spoor M): de fragmenten uit de bron met hun vindplaats, of bij
 *  een letterlijke definitie de bepaling zelf, en de duiding van Lex. Dezelfde vorm als het fragmentblok
 *  bij een voorstel (`KaartVoorstel`), zodat de onderbouwing na het overnemen niet uit beeld verdwijnt.
 *  Alleen lezen; een link opent de bepaling. */
type Props = { werkgebiedId: string } & (
  | { onderbouwing: Onderbouwing; bronnen?: never; kop?: never }
  /** G12: de onderbouwing van een lezing van een open punt, per bron met de letterlijke passage. */
  | { onderbouwing?: never; bronnen: GeciteerdeBron[]; kop: string });

export function DefinitieOnderbouwing(props: Props) {
  if (props.bronnen) return <GeciteerdeBronnen bronnen={props.bronnen} kop={props.kop} />;
  const { onderbouwing: o, werkgebiedId } = props;
  const bron = o.herkomst === "letterlijk" && o.definitie_bron_iri && !o.fragmenten.length ? o.definitie_bron_iri : "";
  return (
    <Uitklap className="mt-1" data-definitie-onderbouwing samenvatting={onderbouwingKop(o)}>
      <ul className="mt-1 space-y-1 pl-1 text-ink">
        {o.fragmenten.map((f) => (
          <li key={`${f.bron_iri}:${f.start}:${f.eind}`}>
            “{f.tekst}”{" "}
            <Link href={bronPad(f.bron_iri, werkgebiedId)} className="focus-ring rounded text-lint hover:underline">
              {plekNaam(f.bron_iri)}
            </Link>
          </li>
        ))}
        {bron && (
          <li>
            <Link href={bronPad(bron, werkgebiedId)} className="focus-ring rounded text-lint hover:underline">
              {o.definitie_vindplaats || plekNaam(bron)}
            </Link>
          </li>
        )}
      </ul>
      {o.duiding && <p className="mt-1 text-muted">{duidingZin(o.duiding)}</p>}
    </Uitklap>
  );
}

const DOOR = { lex: "gevonden door Lex", jurist: "gevonden door de jurist" } as const;

/** Dezelfde uitklap voor de bronnen naast de wettekst (G12): per bron de vindplaats (met instantie en of de uitspraak
 *  onherroepelijk is), wat ze zegt, de letterlijke passage en wie haar vond. Een onderbouwing is geen beslissing. */
function GeciteerdeBronnen({ bronnen, kop }: { bronnen: GeciteerdeBron[]; kop: string }) {
  return (
    <Uitklap className="mt-1" data-onderbouwing samenvatting={kop}>
      <ul className="mt-1 space-y-2 pl-1 text-ink">
        {bronnen.map((b) => (
          <li key={`${b.soort}:${b.vindplaats}:${b.passage.slice(0, 40)}`} data-onderbouwing-bron={b.vindplaats}>
            <p>{interpretatiebronZin(b)}{b.door && <span className="text-muted"> · {DOOR[b.door]}</span>}</p>
            {b.duiding && <p className="text-muted">{b.duiding}</p>}
            <blockquote className="mt-0.5 whitespace-pre-line border-l-2 border-line pl-3">“{b.passage}”</blockquote>
          </li>
        ))}
      </ul>
    </Uitklap>
  );
}
