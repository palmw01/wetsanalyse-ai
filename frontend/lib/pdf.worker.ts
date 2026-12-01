/// <reference lib="webworker" />
/** De worker van pdf.js voor het documentpaneel (ADR-019, fase 3). Een eigen bestand, zodat de bundler hem herkent in de
 *  vorm `new Worker(new URL("./pdf.worker.ts", import.meta.url))`, net als de layout van de graaf; de worker van pdf.js
 *  start zichzelf zodra hij in een worker wordt geladen. `worker-src 'self'` in de CSP (`lib/csp.ts`) laat hem toe. */
import "pdfjs-dist/build/pdf.worker.min.mjs";
