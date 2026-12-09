/** Het grootste en kleinste getal uit een reeks, met een lus. `Math.max(...reeks)` zet elk getal als argument op de
 *  stack: over de hele kennisgraaf (51.000 knopen in dec 2026, en hij groeit) loopt die bij ruim honderdduizend over
 *  ("Maximum call stack size exceeded"), en dan komt er geen graaf. Een lege reeks geeft `begin`. */
export function grootste(reeks: Iterable<number>, begin = -Infinity): number {
  let uit = begin;
  for (const n of reeks) if (n > uit) uit = n;
  return uit;
}

export function kleinste(reeks: Iterable<number>, begin = Infinity): number {
  let uit = begin;
  for (const n of reeks) if (n < uit) uit = n;
  return uit;
}
