"use client";

// De bijlagen van één gesprek (ADR-019, fase 3): uploaden, de status peilen tot het document klaar of geweigerd is, en
// koppelen aan het gesprek. Een nieuw gesprek heeft nog geen id: dan wacht de koppeling tot het er is (de eerste beurt),
// net als de bronschakelaars. Een bijlage geldt vanaf de volgende beurt (D9).

import { useCallback, useEffect, useRef, useState } from "react";

import {
  haalDocument, haalDocumentStand, koppelDocument, lijstDocumenten, ontkoppelDocument, uploadDocument,
} from "./api";
import {
  DOCUMENTEN_UIT, loopt, toetsBestand, uploadFoutTekst, type BijlageFase, type DocumentStand, type EigenDocument,
} from "./documenten";

export interface Bijlage {
  /** Vast per chip, ook vóór er een document-id is. */
  sleutel: string;
  naam: string;
  grootte: number;
  fase: BijlageFase;
  reden?: string;
  document?: EigenDocument;
  /** Hangt het aan dit gesprek (bij de api)? */
  gekoppeld: boolean;
}

/** Hoe vaak de werkplek de status van een lopend document peilt. */
export const PEIL_MS = 1500;

let standBelofte: Promise<DocumentStand> | null = null;

/** De stand één keer per venster: elke mount van de werkplek leest dezelfde. */
export function documentStand(): Promise<DocumentStand> {
  standBelofte ??= haalDocumentStand().then((s) => {
    if (!s.aan) standBelofte = null; // uit is geen vaste stand: een volgende mount vraagt opnieuw
    return s;
  });
  return standBelofte;
}

/** Alleen voor tests: vergeet de stand. */
export function vergeetDocumentStand(): void {
  standBelofte = null;
}

export function bijlageVan(d: EigenDocument, gekoppeld: boolean): Bijlage {
  return {
    sleutel: d.id, naam: d.titel || d.bestandsnaam, grootte: d.grootte, fase: d.status, document: d, gekoppeld,
    ...(d.status === "geweigerd" ? { reden: d.weigerreden ?? "De controle keurde het document af." } : {}),
  };
}

let teller = 0;

export function useBijlagen(gesprekId: string | undefined) {
  const [stand, setStand] = useState<DocumentStand>(DOCUMENTEN_UIT);
  const [bijlagen, setBijlagen] = useState<Bijlage[]>([]);
  const gesprekRef = useRef(gesprekId);
  useEffect(() => { gesprekRef.current = gesprekId; }, [gesprekId]);

  useEffect(() => {
    let levend = true;
    void documentStand().then((s) => { if (levend) setStand(s); });
    return () => { levend = false; };
  }, []);

  const werkBij = useCallback((sleutel: string, patch: Partial<Bijlage>) => {
    setBijlagen((nu) => nu.map((b) => (b.sleutel === sleutel ? { ...b, ...patch } : b)));
  }, []);

  // De bijlagen die er al hangen; wat hier nog loopt (een upload vóór het gesprek bestond) blijft staan.
  useEffect(() => {
    if (!stand.aan || !gesprekId) return;
    let levend = true;
    lijstDocumenten(gesprekId).then((docs) => {
      if (!levend) return;
      setBijlagen((nu) => {
        const bekend = new Set(docs.map((d) => d.id));
        const eigen = nu.filter((b) => !b.document || !bekend.has(b.document.id));
        return [...docs.filter((d) => d.status !== "verwijderd").map((d) => bijlageVan(d, true)), ...eigen];
      });
    }).catch(() => { /* geen lijst: de chips van dit venster blijven staan */ });
    return () => { levend = false; };
  }, [stand.aan, gesprekId]);

  const koppel = useCallback(async (b: Bijlage, doc: EigenDocument, gid: string) => {
    try {
      const nieuw = await koppelDocument(doc.id, gid);
      werkBij(b.sleutel, { document: nieuw, gekoppeld: true });
    } catch (e) {
      werkBij(b.sleutel, { fase: "fout", reden: uploadFoutTekst(e as { status?: number; detail?: string }) });
    }
  }, [werkBij]);

  // Een gesprek dat er nu wel is: koppel wat er al lag.
  useEffect(() => {
    if (!gesprekId) return;
    for (const b of bijlagen) {
      if (b.document && !b.gekoppeld && b.fase !== "fout" && b.fase !== "geweigerd") {
        werkBij(b.sleutel, { gekoppeld: true }); // één keer, ook als de render opnieuw komt
        void koppel(b, b.document, gesprekId);
      }
    }
  }, [gesprekId, bijlagen, koppel, werkBij]);

  // Peil de status zolang de api nog bezig is: elke ronde plant de volgende (`tik`), ook als de status gelijk bleef.
  const lopend = bijlagen.filter((b) => b.document && loopt(b.fase)).map((b) => b.document!.id).join(",");
  const [tik, setTik] = useState(0);
  useEffect(() => {
    if (!lopend) return;
    let levend = true;
    const id = window.setTimeout(async () => {
      await Promise.all(lopend.split(",").map((docId) => haalDocument(docId)
        .then((d) => setBijlagen((nu) => nu.map((b) => (b.document?.id === d.id ? { ...bijlageVan(d, b.gekoppeld), sleutel: b.sleutel } : b))))
        .catch(() => { /* volgende ronde opnieuw */ })));
      if (levend) setTik((n) => n + 1);
    }, PEIL_MS);
    return () => { levend = false; window.clearTimeout(id); };
  }, [lopend, tik]);

  const upload = useCallback(async (b: Bijlage, bestand: File, werkgebiedId?: string) => {
    try {
      const doc = await uploadDocument(bestand, werkgebiedId);
      const gid = gesprekRef.current;
      const al = doc.gesprekken.includes(gid ?? "");
      setBijlagen((nu) => {
        // Hetzelfde bestand nog eens (een dubbel): één chip.
        const dubbel = nu.some((x) => x.sleutel !== b.sleutel && x.document?.id === doc.id);
        if (dubbel) return nu.filter((x) => x.sleutel !== b.sleutel);
        // Met een gesprek koppelt de upload zelf (hieronder); zonder doet het effect dat zodra het gesprek er is.
        return nu.map((x) => (x.sleutel === b.sleutel ? { ...bijlageVan(doc, al || !!gid), sleutel: b.sleutel } : x));
      });
      if (gid && !al && doc.status !== "geweigerd") void koppel({ ...b }, doc, gid);
    } catch (e) {
      werkBij(b.sleutel, { fase: "fout", reden: uploadFoutTekst(e as { status?: number; detail?: string }) });
    }
  }, [koppel, werkBij]);

  /** Voeg bestanden toe: de toets vooraf (type, grootte, het aantal per gesprek), dan uploaden. Met `werkgebiedId`
   *  worden ze meteen in dat werkgebied gedeeld (ADR-019, plan fase 5, 5e). */
  const voegToe = useCallback((bestanden: readonly File[], werkgebiedId?: string) => {
    if (!stand.aan) return;
    const max = stand.beleid?.max_per_gesprek;
    let telt = bijlagen.filter((b) => b.fase !== "fout" && b.fase !== "geweigerd").length;
    const nieuw: { b: Bijlage; f: File }[] = [];
    for (const f of bestanden) {
      let reden = toetsBestand(f, stand.beleid);
      if (!reden && max !== undefined && telt >= max) reden = `Hoogstens ${max} documenten per gesprek.`;
      const b: Bijlage = {
        sleutel: `nieuw-${++teller}`, naam: f.name || "document.pdf", grootte: f.size,
        fase: reden ? "fout" : "uploaden", gekoppeld: false, ...(reden ? { reden } : {}),
      };
      if (!reden) telt++;
      nieuw.push({ b, f });
    }
    setBijlagen((nu) => [...nu, ...nieuw.map((n) => n.b)]);
    for (const { b, f } of nieuw) if (b.fase === "uploaden") void upload(b, f, werkgebiedId);
  }, [stand, bijlagen, upload]);

  /** Uit het gesprek: de chip weg en, als hij gekoppeld was, losmaken. Het document blijft in *Mijn documenten*. */
  const verwijder = useCallback(async (sleutel: string) => {
    const b = bijlagen.find((x) => x.sleutel === sleutel);
    setBijlagen((nu) => nu.filter((x) => x.sleutel !== sleutel));
    const gid = gesprekRef.current;
    if (b?.document && b.gekoppeld && gid) {
      try {
        await ontkoppelDocument(b.document.id, gid);
      } catch (e) {
        setBijlagen((nu) => [...nu, { ...b, reden: uploadFoutTekst(e as { status?: number; detail?: string }) }]);
      }
    }
  }, [bijlagen]);

  return { aan: stand.aan, beleid: stand.beleid, bijlagen, voegToe, verwijder };
}
