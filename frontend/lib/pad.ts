/** Het afgelegde pad van een beurt (plan kennis-retrieval X3a): de spiegel van graph-qa `agent/pad.py`. De code
 *  bouwt het uit de tool-trace, nooit uit de tekst van het model; de werkplek toont het en rekent er niets bij. */

export interface PadStap {
  van: string;
  van_label?: string;
  verbinding: string;
  naar: string;
  naar_label?: string;
  rang?: string;
  toestand?: string;
  ronde?: number;
}

export interface PadLeemte {
  van: string;
  van_label?: string;
  verbinding: string;
}

export interface Pad {
  stappen: PadStap[];
  leemtes: PadLeemte[];
  /** De id's op het pad: de knopen die de graaf-tab markeert. */
  knopen: string[];
  /** De korte route uit het denkproces. */
  route: string;
  meer?: number;
}

const tekst = (v: unknown): v is string => typeof v === "string" && v.length > 0;

function stap(v: unknown): PadStap | null {
  if (!v || typeof v !== "object") return null;
  const r = v as Record<string, unknown>;
  if (!tekst(r.van) || !tekst(r.naar) || !tekst(r.verbinding)) return null;
  return {
    van: r.van, verbinding: r.verbinding, naar: r.naar,
    ...(tekst(r.van_label) ? { van_label: r.van_label } : {}),
    ...(tekst(r.naar_label) ? { naar_label: r.naar_label } : {}),
    ...(tekst(r.rang) ? { rang: r.rang } : {}),
    ...(tekst(r.toestand) ? { toestand: r.toestand } : {}),
    ...(typeof r.ronde === "number" ? { ronde: r.ronde } : {}),
  };
}

function leemte(v: unknown): PadLeemte | null {
  if (!v || typeof v !== "object") return null;
  const r = v as Record<string, unknown>;
  if (!tekst(r.van) || !tekst(r.verbinding)) return null;
  return { van: r.van, verbinding: r.verbinding, ...(tekst(r.van_label) ? { van_label: r.van_label } : {}) };
}

/** Een pad uit een event of een bewaard bericht; zonder stappen én leemtes, of in een andere vorm: geen pad. Een rij
 *  die niet past, valt weg: liever een korter pad dan een verzonnen schakel. */
export function parsePad(v: unknown): Pad | undefined {
  if (!v || typeof v !== "object") return undefined;
  const r = v as Record<string, unknown>;
  const stappen = (Array.isArray(r.stappen) ? r.stappen : []).map(stap).filter((s): s is PadStap => !!s);
  const leemtes = (Array.isArray(r.leemtes) ? r.leemtes : []).map(leemte).filter((l): l is PadLeemte => !!l);
  if (!stappen.length && !leemtes.length) return undefined;
  const knopen = (Array.isArray(r.knopen) ? r.knopen : []).filter(tekst);
  return {
    stappen, leemtes, knopen: knopen.length ? knopen : [...new Set(stappen.flatMap((s) => [s.van, s.naar]))],
    route: tekst(r.route) ? r.route : "",
    ...(typeof r.meer === "number" && r.meer > 0 ? { meer: r.meer } : {}),
  };
}
