import { isNieuweBuildNa } from "./nieuweBuild";

/** De fout van een worker als `Error`: de tekst van de browser (een `ErrorEvent` draagt `message`) blijft de tekst, zodat
 *  `isNieuweBuild` hem herkent, en het event zelf is de `cause`. Een kale `Event` (Firefox) heeft geen tekst. */
export function workerFout(e: Event): Error {
  const tekst = (e as { message?: unknown }).message;
  return new Error(typeof tekst === "string" && tekst ? tekst : "De worker van pdf.js gaf een fout.", { cause: e });
}

/** De worker van pdf.js bewaken (het documentvenster, ADR-019). pdf.js merkt zelf niet dat zijn worker niet startte (na
 *  een uitrol: de chunk is weg, `lib/nieuweBuild.ts`) en blijft dan wachten op het document. Deze belofte faalt zodra de
 *  worker een `error` geeft (als `workerFout`); `opKapot` ruimt hem op, zodat een volgend document met een nieuwe worker
 *  begint. Een belofte die niemand afwacht, geeft zo geen onafgevangen afwijzing. */
export function bewaakWorker(w: EventTarget, opKapot: () => void): Promise<never> {
  const kapot = new Promise<never>((_, faal) => {
    w.addEventListener("error", (e) => {
      opKapot();
      faal(workerFout(e));
    }, { once: true });
  });
  kapot.catch(() => {});
  return kapot;
}

/** Start de worker van pdf.js (`maak`) en zet hem in `opties` (`GlobalWorkerOptions`). Geeft de belofte van
 *  `bewaakWorker`: faalt de worker, dan gaat hij uit `opties` (alleen als hij er nog staat) en ruimt `opWeg` de rest op. */
export function koppelPdfWorker(opties: { workerPort: Worker | null }, maak: () => Worker, opWeg: () => void): Promise<never> {
  const w = maak();
  const kapot = bewaakWorker(w, () => {
    if (opties.workerPort === w) opties.workerPort = null;
    opWeg();
  });
  opties.workerPort = w;
  return kapot;
}

/** Wat het documentvenster toont als het origineel niet laadt: na een uitrol "Lex is bijgewerkt", anders de gewone fout. */
export async function standNaFout(fout: unknown, opties: { eigen?: string; haal?: typeof fetch } = {}): Promise<"nieuwe-build" | "fout"> {
  return (await isNieuweBuildNa(fout, opties)) ? "nieuwe-build" : "fout";
}
