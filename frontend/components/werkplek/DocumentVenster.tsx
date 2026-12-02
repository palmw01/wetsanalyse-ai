"use client";

// Het documentpaneel naast het gesprek (ADR-019 D4, fase 3): het origineel met pdf.js, op de pagina van een
// `doc:<id>:p<n>`-bron, met de passage gemarkeerd. Twee lagen, elk met wat ze kunnen waarmaken:
//  - de **tekst van de pagina** zoals de api hem extraheerde (de canonieke tekst waar Lex uit citeert), met de passage
//    exact op de offsets (codepoints, `markeerDelen`);
//  - het **origineel**, getekend door pdf.js, met de passage als best-effort erover (`passageInStukken`): de tekstlaag van
//    pdf.js is niet onze tekst, dus vindt hij de passage niet letterlijk, dan staat er op het beeld geen markering.
// Een eigen document is nooit wettekst: geen lintblauwe wettekststijl, geen Vraag Lex over een bepaling, geen graaf.

import { useEffect, useRef, useState } from "react";

import { LaadStand, LaadRegel } from "@/components/ui/LaadStand";
import { StatusLabel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { NieuweBuildMelding } from "@/components/ui/NieuweBuildMelding";
import { herkenNieuweBuild, NieuweBuildFout } from "@/lib/nieuweBuild";
import { icoonKnopKlasse } from "@/components/ui/Button";
import { ChevronOmlaag, Downloaden } from "@/components/ui/Icoon";
import { foutTekst, haalDocument, haalDocumentPaginas } from "@/lib/api";
import { datumKort } from "@/lib/datum";
import { documentBestandUrl, grootteTekst, markeerDelen, passageInStukken, type EigenDocument } from "@/lib/documenten";

export interface DocumentDoel {
  id: string;
  titel: string;
  pagina?: number;
  start?: number;
  eind?: number;
}

type Pdfjs = typeof import("pdfjs-dist");
let pdfjsBelofte: Promise<Pdfjs> | null = null;
/** Faalt zodra de worker van pdf.js niet start. pdf.js zelf merkt dat niet en blijft dan wachten op het document. */
let workerKapot: Promise<never> = new Promise(() => {});

/** pdf.js pas laden als er een document open gaat, met zijn eigen worker. */
function laadPdfjs(): Promise<Pdfjs> {
  pdfjsBelofte ??= import("pdfjs-dist").then((m) => {
    if (!m.GlobalWorkerOptions.workerPort) {
      const w = new Worker(new URL("../../lib/pdf.worker.ts", import.meta.url), { type: "module" });
      workerKapot = new Promise((_, faal) => {
        w.addEventListener("error", (e) => {
          // Een volgend document begint met een nieuwe worker, in plaats van op deze kapotte te wachten.
          if (m.GlobalWorkerOptions.workerPort === w) m.GlobalWorkerOptions.workerPort = null;
          pdfjsBelofte = null;
          faal(e);
        }, { once: true });
      });
      workerKapot.catch(() => {});
      m.GlobalWorkerOptions.workerPort = w;
    }
    return m;
  }).catch((e) => {
    pdfjsBelofte = null;
    throw e;
  });
  return pdfjsBelofte;
}

interface Vlak { x: number; y: number; b: number; h: number }

export function DocumentVenster({ doel }: { doel: DocumentDoel }) {
  const [doc, setDoc] = useState<EigenDocument | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  const [poging, setPoging] = useState(0);
  const [pagina, setPagina] = useState(doel.pagina ?? 1);
  // Een andere bron uit hetzelfde document opent dezelfde tab op een andere pagina.
  const [vorigDoel, setVorigDoel] = useState(doel);
  if (vorigDoel !== doel) {
    setVorigDoel(doel);
    setPagina(doel.pagina ?? 1);
  }

  useEffect(() => {
    let levend = true;
    haalDocument(doel.id).then((d) => { if (levend) { setDoc(d); setFout(null); } })
      .catch((e) => { if (levend) setFout(foutTekst(e, "Het document kon niet worden geladen.")); });
    return () => { levend = false; };
  }, [doel.id, poging]);

  if (fout || !doc) return <LaadStand wat="Het document" fout={fout} onOpnieuw={() => setPoging((n) => n + 1)} skelet="tekst" />;
  if (doc.status === "verwijderd") {
    return <LaadStand wat="Het document" verwijderd={`Dit document is verwijderd${doc.verwijderd_op ? ` op ${datumKort(doc.verwijderd_op)}` : ""}.`} />;
  }
  if (doc.status !== "klaar") {
    return (
      <Melding type={doc.status === "geweigerd" ? "fout" : "uitleg"} compact>
        {doc.status === "geweigerd" ? `Dit document is geweigerd: ${doc.weigerreden ?? "de controle keurde het af."}`
          : "Dit document wordt nog verwerkt. Probeer het zo opnieuw."}
      </Melding>
    );
  }

  const totaal = doc.paginas ?? 1;
  const nu = Math.min(Math.max(1, pagina), totaal);
  // De markering hoort bij de pagina van de bron; blader je verder, dan niet meer.
  const markeer = nu === (doel.pagina ?? 1) ? { start: doel.start, eind: doel.eind } : {};
  return (
    <div data-document-venster={doc.id} className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
        <StatusLabel toon="neutraal" uitleg="Een eigen document onderbouwt een uitleg, niet wat de wet zegt.">Eigen document · geen wettekst</StatusLabel>
        <span>{grootteTekst(doc.grootte)}</span>
        <a href={documentBestandUrl(doc.id)} download={doc.bestandsnaam || undefined}
          className="focus-ring ml-auto inline-flex items-center gap-1 rounded text-lint underline underline-offset-2">
          <Downloaden /> Origineel downloaden
        </a>
      </div>
      <PaginaKiezer nu={nu} totaal={totaal} onKies={setPagina} />
      <PdfPagina id={doc.id} pagina={nu} />
      <PaginaTekst id={doc.id} pagina={nu} start={markeer.start} eind={markeer.eind} />
    </div>
  );
}

function PaginaKiezer({ nu, totaal, onKies }: { nu: number; totaal: number; onKies: (n: number) => void }) {
  return (
    <div className="flex items-center gap-2" data-pagina-kiezer>
      <button type="button" className={icoonKnopKlasse("xs")} disabled={nu <= 1} onClick={() => onKies(nu - 1)} aria-label="Vorige pagina">
        <ChevronOmlaag className="rotate-90" />
      </button>
      <span className="text-sm text-ink" data-pagina={nu} aria-live="polite">Pagina {nu} van {totaal}</span>
      <button type="button" className={icoonKnopKlasse("xs")} disabled={nu >= totaal} onClick={() => onKies(nu + 1)} aria-label="Volgende pagina">
        <ChevronOmlaag className="-rotate-90" />
      </button>
    </div>
  );
}

/** De canonieke tekst van de pagina, met de passage op de offsets. */
function PaginaTekst({ id, pagina, start, eind }: { id: string; pagina: number; start?: number; eind?: number }) {
  const [tekst, setTekst] = useState<{ sleutel: string; tekst: string; afbeeldingen: number | null; alleenBeeld: boolean } | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  const sleutel = `${id}:${pagina}`;
  useEffect(() => {
    let levend = true;
    haalDocumentPaginas(id, pagina).then((p) => {
      if (!levend) return;
      setTekst({ sleutel, tekst: p[0]?.tekst ?? "", afbeeldingen: p[0]?.afbeeldingen ?? null, alleenBeeld: p[0]?.alleen_beeld ?? false });
      setFout(null);
    })
      .catch((e) => { if (levend) setFout(foutTekst(e, "De tekst van deze pagina kon niet worden geladen.")); });
    return () => { levend = false; };
  }, [id, pagina, sleutel]);
  const markRef = useRef<HTMLElement>(null);
  const delen = tekst?.sleutel === sleutel ? markeerDelen(tekst.tekst, start, eind) : null;
  useEffect(() => { markRef.current?.scrollIntoView?.({ block: "center" }); }, [delen?.passage]);

  return (
    <section aria-label="Tekst van deze pagina">
      <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-faint">Tekst van deze pagina</h3>
      {fout ? <Melding type="fout" compact>{fout}</Melding>
        : tekst?.sleutel !== sleutel ? <LaadRegel />
          : (
            <p data-pagina-tekst className="whitespace-pre-wrap rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink">
              {delen ? <>{delen.voor}<mark ref={markRef} data-passage className="rounded-sm bg-aandacht-geel-bg px-0.5 text-ink ring-1 ring-aandacht-geel-rand">{delen.passage}</mark>{delen.na}</>
                : tekst.tekst || "Deze pagina heeft geen tekst."}
            </p>
          )}
      {tekst?.sleutel === sleutel && (tekst.alleenBeeld || (tekst.afbeeldingen ?? 0) > 0) && (
        <p className="mt-1 text-xs text-muted" data-pagina-beelden>
          {tekst.alleenBeeld ? "Deze pagina is een afbeelding" : `Op deze pagina ${tekst.afbeeldingen === 1 ? "staat een afbeelding" : `staan ${tekst.afbeeldingen} afbeeldingen`}`}
          . Lex leest alleen de tekst hierboven: wat in een afbeelding staat, ziet hij niet.
        </p>
      )}
      {start !== undefined && tekst?.sleutel === sleutel && !delen && (
        <p className="mt-1 text-xs text-muted">De aangehaalde passage valt buiten de tekst van deze pagina.</p>
      )}
    </section>
  );
}

/** Het origineel van één pagina, getekend door pdf.js. */
function PdfPagina({ id, pagina }: { id: string; pagina: number }) {
  const vak = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [stand, setStand] = useState<"laden" | "klaar" | "fout" | "nieuwe-build">("laden");
  const [docBelofte, setDocBelofte] = useState<{ id: string; doc: Promise<import("pdfjs-dist").PDFDocumentProxy> } | null>(null);

  useEffect(() => {
    let weg = false;
    let taak: { destroy: () => Promise<void> } | null = null;
    const doc = laadPdfjs().then((pdfjs) => {
      const t = pdfjs.getDocument({ url: documentBestandUrl(id), enableXfa: false });
      taak = t;
      return Promise.race([t.promise, workerKapot]);
    });
    // pdf.js of zijn worker niet te laden: na een uitrol zijn de chunks van deze build weg (`lib/nieuweBuild.ts`).
    doc.catch((e: unknown) => herkenNieuweBuild(e).then((f) => {
      if (!weg) setStand(f instanceof NieuweBuildFout ? "nieuwe-build" : "fout");
    }));
    // eslint-disable-next-line react-hooks/set-state-in-effect -- de belofte hoort bij dit document, één keer per id
    setDocBelofte({ id, doc });
    return () => { weg = true; void (taak as { destroy: () => Promise<void> } | null)?.destroy(); };
  }, [id]);

  useEffect(() => {
    if (!docBelofte || docBelofte.id !== id) return;
    let weg = false;
    let render: { cancel: () => void } | null = null;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- de laadstand van deze pagina
    setStand("laden");
    void (async () => {
      try {
        const [pdfjs, doc] = await Promise.all([laadPdfjs(), docBelofte.doc]);
        const page = await doc.getPage(pagina);
        const c = canvas.current, v = vak.current;
        if (weg || !c || !v) return;
        const basis = page.getViewport({ scale: 1 });
        const viewport = page.getViewport({ scale: Math.max(0.2, (v.clientWidth || basis.width) / basis.width) });
        const dpr = window.devicePixelRatio || 1;
        c.width = Math.floor(viewport.width * dpr);
        c.height = Math.floor(viewport.height * dpr);
        c.style.width = `${viewport.width}px`;
        c.style.height = `${viewport.height}px`;
        const r = page.render({ canvas: c, viewport, transform: dpr === 1 ? undefined : [dpr, 0, 0, dpr, 0, 0] });
        render = r;
        await r.promise;
        if (weg) return;
        setStand("klaar");
        // De markering op het beeld: uit de pagina-tekst die het paneel toont, en alleen als die er is.
        const passage = v.closest("[data-document-venster]")?.querySelector("[data-passage]")?.textContent ?? "";
        if (!passage) return setVlakken(v, []);
        const inhoud = await page.getTextContent();
        const stukken = inhoud.items.flatMap((i) => ("str" in i ? [i] : []));
        const vlakken = passageInStukken(stukken.map((s) => s.str), passage).map((n): Vlak => {
          const s = stukken[n];
          const tx = pdfjs.Util.transform(viewport.transform, s.transform);
          const h = Math.hypot(tx[2], tx[3]);
          return { x: tx[4], y: tx[5] - h, b: s.width * viewport.scale, h };
        });
        if (!weg) setVlakken(v, vlakken);
      } catch (e) {
        if (weg || (e as { name?: string })?.name === "RenderingCancelledException") return;
        const f = await herkenNieuweBuild(e);
        if (!weg) setStand((s) => (s === "nieuwe-build" || f instanceof NieuweBuildFout ? "nieuwe-build" : "fout"));
      }
    })();
    return () => { weg = true; render?.cancel(); };
  }, [docBelofte, id, pagina]);

  return (
    <section aria-label="Origineel">
      <div ref={vak} data-pdf-pagina={pagina} data-pdf-stand={stand}
        className="relative w-full overflow-hidden rounded-md border border-line bg-paper">
        <canvas ref={canvas} className={stand === "fout" || stand === "nieuwe-build" ? "hidden" : "block"} aria-label={`Pagina ${pagina} van het origineel`} role="img" />
        <div data-pdf-markeringen className="pointer-events-none absolute inset-0" />
        {stand === "laden" && <div className="absolute inset-0 flex items-center justify-center"><LaadRegel>Origineel laden…</LaadRegel></div>}
      </div>
      {stand === "nieuwe-build" && <NieuweBuildMelding compact />}
      {stand === "fout" && (
        <Melding type="waarschuwing" compact>Het origineel kon hier niet worden getoond. De tekst van de pagina staat hieronder; je kunt het origineel downloaden.</Melding>
      )}
    </section>
  );
}

/** De markeringen op het beeld als losse vlakken (zonder React-state: ze horen bij één render van het canvas). */
function setVlakken(vak: HTMLElement, vlakken: Vlak[]): void {
  const laag = vak.querySelector<HTMLElement>("[data-pdf-markeringen]");
  if (!laag) return;
  laag.replaceChildren(...vlakken.map((v) => {
    const el = document.createElement("span");
    el.dataset.pdfMarkering = "";
    el.className = "absolute rounded-sm bg-aandacht-geel-rand/40";
    Object.assign(el.style, { left: `${v.x}px`, top: `${v.y}px`, width: `${v.b}px`, height: `${v.h}px` });
    return el;
  }));
}
