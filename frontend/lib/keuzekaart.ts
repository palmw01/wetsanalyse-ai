/** De keuzekaart voor open punten in het gesprek (plan methode-gaten fase 4a, R3-rest; graph-qa `agent/keuzekaart.py`).
 *
 * Lex legt de open punten voor en kiest niets. De kaart draagt alleen wat er openstaat (id, soort, vraag) en waar het bij
 * hoort (het werkgebied, eventueel één regel). De lezingen met hun tekst en grondslag, de methode en de reden toont de
 * werkplek live uit de api, met dezelfde rij als de regelkaart (`PuntRij`), en het besluit gaat met het userid van de
 * jurist naar `besluitOpenPunt`. Zelfde vorm als het `keuzekaart`-event en `Bericht.keuzekaart`. */

export interface KeuzekaartPunt { id: string; soort: string; soort_naam: string; vraag: string }

export interface Keuzekaart {
  werkgebied_id: string;
  werkgebied_naam: string;
  /** De regel die de vraag noemde, of null voor alle open punten van het werkgebied. */
  regel: { id: string; naam: string } | null;
  punten: KeuzekaartPunt[];
  /** Hoeveel punten er openstaan; meer dan `punten.length` als de kaart begrensd is. */
  open: number;
}

const isTekst = (x: unknown): x is string => typeof x === "string";
const isObject = (x: unknown): x is Record<string, unknown> => !!x && typeof x === "object" && !Array.isArray(x);

/** Streng op wat de kaart nodig heeft: zonder werkgebied of zonder punten is er geen kaart. */
export function parseKeuzekaart(x: unknown): Keuzekaart | undefined {
  if (!isObject(x) || !isTekst(x.werkgebied_id) || !x.werkgebied_id || !Array.isArray(x.punten)) return undefined;
  const punten = x.punten.filter((p): p is Record<string, unknown> => isObject(p) && isTekst(p.id) && !!p.id)
    .map((p) => ({ id: p.id as string, soort: isTekst(p.soort) ? p.soort : "", soort_naam: isTekst(p.soort_naam) ? p.soort_naam : "",
                   vraag: isTekst(p.vraag) ? p.vraag : "" }));
  if (!punten.length) return undefined;
  const r = x.regel;
  const regel = isObject(r) && isTekst(r.id) && r.id ? { id: r.id, naam: isTekst(r.naam) ? r.naam : "" } : null;
  return { werkgebied_id: x.werkgebied_id, werkgebied_naam: isTekst(x.werkgebied_naam) ? x.werkgebied_naam : "", regel, punten,
           open: typeof x.open === "number" && x.open >= punten.length ? x.open : punten.length };
}

/** De punten van de kaart in haar volgorde, met de verse stand uit de api; een punt dat er niet meer is valt weg. */
export function puntenVanKaart<T extends { id: string }>(kaart: Keuzekaart, live: T[]): T[] {
  const per = new Map(live.map((p) => [p.id, p]));
  return kaart.punten.map((p) => per.get(p.id)).filter((p): p is T => !!p);
}
