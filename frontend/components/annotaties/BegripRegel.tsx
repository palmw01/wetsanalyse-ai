"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { haalDekking } from "@/lib/api";
import { begripRegel, dekkingPerElement } from "@/lib/begripRegel";
import type { DekkingElement } from "@/lib/types";

/** De dekking van een werkgebied per element, voor de begripregel op de reviewkaart. Opnieuw bij een andere `sleutel`
 *  (de revisies in beeld). Faalt stil: zonder dekking staat er geen regel. Zonder werkgebied haalt hij niets. */
export function useDekkingPerElement(werkgebiedId: string | null | undefined, sleutel = ""): Map<string, DekkingElement> | null {
  const [stand, setStand] = useState<{ wg: string; per: Map<string, DekkingElement> } | null>(null);
  useEffect(() => {
    if (!werkgebiedId) return;
    let actief = true;
    haalDekking(werkgebiedId)
      .then((d) => { if (actief) setStand({ wg: werkgebiedId, per: dekkingPerElement(d) }); })
      .catch(() => { if (actief) setStand(null); });
    return () => { actief = false; };
  }, [werkgebiedId, sleutel]);
  return werkgebiedId && stand?.wg === werkgebiedId ? stand.per : null;
}

const LINK = "font-semibold text-lint underline-offset-2 hover:underline focus-ring rounded";

/** *Begrip: …* of *Nog zonder begrip* (plan annotaties-en-begrippen-scheiden A5): waar de markering in het werkgebied
 *  landt, met een link naar de begrippagina of naar *Nog zonder begrip* in het kader. Begrippen maken gebeurt daar. */
export function BegripRegel({ werkgebiedId, element }: { werkgebiedId: string; element: DekkingElement | undefined }) {
  const r = begripRegel(werkgebiedId, element);
  if (!r) return null;
  return (
    <p className="text-sm text-ink-soft" data-begrip-regel={r.soort}>
      {r.soort === "begrip" ? (
        <>
          {r.begrippen.length > 1 ? "Begrippen: " : "Begrip: "}
          {r.begrippen.map((b, i) => (
            <span key={b.href}>
              {i > 0 && ", "}
              <Link href={b.href} className={LINK}>{b.naam}</Link>
              {b.waarde && " (als waarde)"}
            </span>
          ))}
        </>
      ) : r.soort === "geen" ? (
        <>{r.reden ? `Geen begrip: ${r.reden}` : "Geen begrip"} · <Link href={r.href} className={LINK}>Naar de begrippen</Link></>
      ) : r.soort === "drager" ? (
        <>Geen eigen begrip: landt bij haar drager · <Link href={r.href} className={LINK}>Naar de begrippen</Link></>
      ) : r.soort === "voorstel" ? (
        <>Nog zonder begrip, in een voorstel van Lex · <Link href={r.href} className={LINK}>Naar de begrippen</Link></>
      ) : (
        <Link href={r.href} className={LINK}>Nog zonder begrip</Link>
      )}
    </p>
  );
}
