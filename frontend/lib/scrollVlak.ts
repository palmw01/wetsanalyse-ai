/** Een vlak dat zelf scrolt, ook bereikbaar met het toetsenbord (WCAG 2.1.1; axe `scrollable-region-focusable`).
 *
 * Zolang er een knop of link in staat, scrolt Tab vanzelf mee. Maar een gesprek met alleen tekst, of een bekendmaking
 * zonder links, krijgt anders geen focus, en dan scrolt een toetsenbordgebruiker er niet doorheen (poortrun 3 dec 2026).
 * Daarom krijgt het vlak zelf een plek in de tabvolgorde, met een rol en een naam zodat een schermlezer zegt wat er
 * scrolt. Gebruik het op het scrollende vlak zelf, samen met `focus-ring`:
 *
 *   <div {...scrollVlak("Gesprek")} className="focus-ring min-h-0 flex-1 overflow-y-auto">
 */
export function scrollVlak(naam: string) {
  return { tabIndex: 0, role: "region", "aria-label": naam } as const;
}
