/** De worker van pdf.js bewaken (het documentvenster, ADR-019). pdf.js merkt zelf niet dat zijn worker niet startte (na
 *  een uitrol: de chunk is weg, `lib/nieuweBuild.ts`) en blijft dan wachten op het document. Deze belofte faalt zodra de
 *  worker een `error` geeft; `opKapot` ruimt hem op, zodat een volgend document met een nieuwe worker begint. Een
 *  belofte die niemand afwacht, geeft zo geen onafgevangen afwijzing. */
export function bewaakWorker(w: EventTarget, opKapot: () => void): Promise<never> {
  const kapot = new Promise<never>((_, faal) => {
    w.addEventListener("error", (e) => {
      opKapot();
      faal(e);
    }, { once: true });
  });
  kapot.catch(() => {});
  return kapot;
}
