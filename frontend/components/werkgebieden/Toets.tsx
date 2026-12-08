"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { LaadStand } from "@/components/ui/LaadStand";
import { Lijst, LijstRij, StatusLabel } from "@/components/ui/Lijst";
import { Kaart } from "@/components/ui/Pagina";
import { Uitklap } from "@/components/ui/Uitklap";
import { aantal } from "@/lib/aantal";
import { foutTekst, werkgebiedToets } from "@/lib/api";
import {
  OBJECT_LABEL, OORDEEL_LABEL, OORDEEL_TOON, objectHref, openBijStart,
  type ToetsAspect, type ToetsItem, type WerkgebiedToets,
} from "@/lib/toets";

const WAT = "De toets";

/** De tab *Toets* van het analysedossier (G5, plan methode-gaten fase 3 §5): per aspect van de kwaliteitsrubriek een
 *  oordeel, met de items die aandacht vragen en een link naar hun object. Grammatica en Interpretatie beoordeelt de
 *  jurist. Alleen lezen: de tab start Lex niet; een vraag over een item stel je in het gesprek. */
export function Toets({ werkgebiedId }: { werkgebiedId: string }) {
  const [lading, setLading] = useState(0);
  const sleutel = `${werkgebiedId}:${lading}`;
  const [stand, setStand] = useState<{ sleutel: string; data?: WerkgebiedToets; fout?: string } | null>(null);
  const laad = useCallback(() => setLading((n) => n + 1), []);

  useEffect(() => {
    let levend = true;
    werkgebiedToets(werkgebiedId).then((d) => { if (levend) setStand({ sleutel, data: d }); })
      .catch((e) => levend && setStand({ sleutel, fout: foutTekst(e, `${WAT} kon niet worden geladen.`) }));
    return () => { levend = false; };
  }, [werkgebiedId, sleutel]);

  const huidig = stand?.sleutel === sleutel ? stand : null;
  const data = huidig?.data ?? null;

  return (
    <Kaart titel="Toets" data-toets
      toelichting="Per aspect van de kwaliteitsrubriek wat af is. De toets volgt uit wat er ligt; hij wordt niet apart bewaard.">
      {!data ? <LaadStand wat={WAT} fout={huidig?.fout ?? null} onOpnieuw={laad} skelet="rijen" /> : (
        <>
          <p className="text-sm font-semibold text-ink" data-toets-samenvatting>{data.samenvatting.tekst}.</p>
          <p className="mb-3 mt-1 text-sm text-muted">{data.samenvatting.toelichting}</p>
          <Lijst label="De aspecten van de toets">
            {data.aspecten.map((a) => <Aspect key={a.sleutel} werkgebiedId={werkgebiedId} aspect={a} />)}
          </Lijst>
        </>
      )}
    </Kaart>
  );
}

function Aspect({ werkgebiedId, aspect }: { werkgebiedId: string; aspect: ToetsAspect }) {
  return (
    <LijstRij className="px-4" data-toets-aspect={aspect.sleutel} data-oordeel={aspect.oordeel}
      titel={<span className="font-semibold">{aspect.aspect}</span>}
      meta={aspect.toetst}
      status={<StatusLabel toon={OORDEEL_TOON[aspect.oordeel]}>{OORDEEL_LABEL[aspect.oordeel]}</StatusLabel>}>
      <p className="mt-1 text-sm text-ink" data-toets-zin>{aspect.zin}</p>
      {aspect.informatie.length > 0 && (
        <ul className="mt-1 space-y-0.5 text-sm text-muted" data-toets-informatie>
          {aspect.informatie.map((t) => <li key={t}>{t}</li>)}
        </ul>
      )}
      {aspect.items.length > 0 && (
        <Uitklap className="mt-2" open={openBijStart(aspect)} data-toets-items
          samenvatting={aantal(aspect.items.length, "item", "items")}>
          <Lijst label={`De items van ${aspect.aspect}`} className="mt-1">
            {aspect.items.map((it, i) => <Item key={`${it.object.soort}:${it.object.id}:${i}`} werkgebiedId={werkgebiedId} item={it} />)}
          </Lijst>
        </Uitklap>
      )}
    </LijstRij>
  );
}

function Item({ werkgebiedId, item }: { werkgebiedId: string; item: ToetsItem }) {
  const href = objectHref(werkgebiedId, item.object);
  return (
    <li className="py-2 text-sm" data-toets-item={item.object.soort}>
      <span className="text-muted">{OBJECT_LABEL[item.object.soort]} </span>
      {href
        ? <Link href={href} className="focus-ring rounded font-semibold text-lint hover:underline [overflow-wrap:anywhere]">{item.label}</Link>
        : <span className="font-semibold [overflow-wrap:anywhere]">{item.label}</span>}
      {item.punten.length > 0 && (
        <ul className="ml-4 mt-0.5 list-disc text-muted">
          {item.punten.map((p, i) => <li key={i}>{p}</li>)}
        </ul>
      )}
    </li>
  );
}
