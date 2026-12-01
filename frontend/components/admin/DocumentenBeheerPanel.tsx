"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Field, Input, Select } from "@/components/ui/Field";
import { LaadStand } from "@/components/ui/LaadStand";
import { Leeg } from "@/components/ui/Leeg";
import { Lijst, LijstRij, StatusLabel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { FormKnoppen, FormRaster, SettingGroup } from "@/components/ui/SettingRow";
import { aantal } from "@/lib/aantal";
import {
  beheerVerwijderDocument, beheerVerwijderDocumentenVan, foutTekst, haalDocumentAudit, haalDocumentInstellingen,
  lijstBeheerDocumenten, zetDocumentInstellingen,
} from "@/lib/api";
import { datumKort, datumTijd } from "@/lib/datum";
import {
  BELEID_LABEL, BELEID_SLEUTELS, FASE_LABEL, beleidWijziging, faseToon, grootteTekst,
  type DocumentAuditRegel, type DocumentBeheer, type DocumentBeleid, type DocumentInstellingen,
} from "@/lib/documenten";

/** Beheer › Documenten (ADR-019 D9): alle eigen documenten met eigenaar en metadata, nooit de inhoud (K9); de som per
 *  eigenaar; verwijderen van één document of alles van een gebruiker, altijd met een reden; de limieten en de
 *  bewaartermijn; en de audit, filterbaar op gebruiker en handeling. Achter het admin-token; verwijderen en instellen
 *  vraagt 2FA (de BFF en de api toetsen het). */
export function DocumentenBeheerPanel() {
  const [beheer, setBeheer] = useState<DocumentBeheer | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  const [melding, setMelding] = useState<string | null>(null);
  const [eigenaar, setEigenaar] = useState("");
  const [auditTeller, setAuditTeller] = useState(0);

  const laad = useCallback(async () => {
    setFout(null);
    try {
      setBeheer(await lijstBeheerDocumenten());
    } catch (e) {
      setFout(foutTekst(e, "De documenten konden niet worden geladen."));
    }
  }, []);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- data-load bij mount, setState na de fetch
    void laad();
  }, [laad]);

  const na = useCallback(async (zin: string) => {
    setMelding(zin);
    setAuditTeller((n) => n + 1);
    await laad();
  }, [laad]);

  const zichtbaar = useMemo(() => (beheer?.documenten ?? []).filter((d) => !eigenaar || d.eigenaar === eigenaar), [beheer, eigenaar]);

  return (
    <div data-documenten-beheer>
      {melding && <Melding type="bevestiging" compact className="mb-4">{melding}</Melding>}
      <SettingGroup titel="Per gebruiker" omschrijving="Hoeveel documenten elke gebruiker heeft en hoe groot ze samen zijn. Je ziet de metadata, nooit de inhoud.">
        {!beheer ? <LaadStand wat="De documenten" fout={fout} onOpnieuw={() => void laad()} skelet="rijen" /> : !beheer.per_eigenaar.length
          ? <Leeg>Nog geen documenten.</Leeg> : (
            <Lijst label="Documenten per gebruiker">
              {beheer.per_eigenaar.map((s) => (
                <LijstRij key={s.eigenaar} data-document-eigenaar={s.eigenaar} titel={<span className="font-medium">{s.eigenaar}</span>}
                  meta={`${aantal(s.aantal, "document", "documenten")} · ${grootteTekst(s.grootte)}`}
                  acties={<RedenVerwijderen label={`Alles van ${s.eigenaar} verwijderen`} knop="Alles verwijderen"
                    onBevestig={async (reden) => {
                      const weg = await beheerVerwijderDocumentenVan(s.eigenaar, reden);
                      await na(`${aantal(weg.length, "document", "documenten")} van ${s.eigenaar} verwijderd.`);
                    }} />} />
              ))}
            </Lijst>
          )}
      </SettingGroup>

      <SettingGroup titel="Alle documenten" count={beheer ? zichtbaar.length : undefined}
        acties={beheer && beheer.per_eigenaar.length > 1 ? (
          <Select aria-label="Filter op gebruiker" value={eigenaar} onChange={(e) => setEigenaar(e.target.value)}>
            <option value="">Alle gebruikers</option>
            {beheer.per_eigenaar.map((s) => <option key={s.eigenaar} value={s.eigenaar}>{s.eigenaar}</option>)}
          </Select>
        ) : undefined}>
        {fout && beheer && <Melding type="fout" compact className="mb-3">{fout}</Melding>}
        {beheer && (!zichtbaar.length ? <Leeg>Geen documenten.</Leeg> : (
          <Lijst label="Alle documenten">
            {zichtbaar.map((d) => (
              <LijstRij key={d.id} data-beheer-document={d.id}
                titel={<span className="font-medium">{d.titel}</span>}
                status={<StatusLabel toon={faseToon(d.status)}>{FASE_LABEL[d.status]}</StatusLabel>}
                meta={[d.eigenaar, grootteTekst(d.grootte), d.paginas ? aantal(d.paginas, "pagina", "pagina's") : null,
                  `in ${aantal(d.gesprekken.length, "gesprek", "gesprekken")}`,
                  d.verloopt_op ? `verloopt ${datumKort(d.verloopt_op)}` : null].filter(Boolean).join(" · ")}
                acties={<RedenVerwijderen label={`${d.titel} verwijderen`} knop="Verwijderen"
                  onBevestig={async (reden) => {
                    await beheerVerwijderDocument(d.id, reden);
                    await na(`${d.titel} is verwijderd.`);
                  }} />} />
            ))}
          </Lijst>
        ))}
      </SettingGroup>

      <BeleidBlok onGewijzigd={() => setAuditTeller((n) => n + 1)} />
      <AuditBlok eigenaren={beheer?.per_eigenaar.map((s) => s.eigenaar) ?? []} teller={auditTeller} />
    </div>
  );
}

/** Verwijderen met een verplichte reden (D9): de eerste klik opent het veld, *Verwijderen* met een reden voert uit. */
function RedenVerwijderen({ label, knop, onBevestig }: { label: string; knop: string; onBevestig: (reden: string) => Promise<void> }) {
  const [open, setOpen] = useState(false);
  const [reden, setReden] = useState("");
  const [bezig, setBezig] = useState(false);
  const [fout, setFout] = useState<string | null>(null);
  if (!open) return <Button size="sm" variant="danger" onClick={() => setOpen(true)} aria-label={label}>{knop}…</Button>;
  const geldig = reden.trim().length >= 3;
  return (
    <div className="flex w-full flex-col gap-2" data-reden-verwijderen>
      <Field label="Reden (verplicht, staat in de audit)">
        <Input value={reden} onChange={(e) => setReden(e.target.value)} maxLength={500} autoFocus data-reden />
      </Field>
      {fout && <Melding type="fout" compact>{fout}</Melding>}
      <FormKnoppen>
        <Button size="sm" variant="danger" disabled={!geldig || bezig} onClick={async () => {
          setBezig(true);
          setFout(null);
          try {
            await onBevestig(reden.trim());
            setOpen(false);
            setReden("");
          } catch (e) {
            setFout(foutTekst(e, "Er is niets verwijderd."));
          } finally {
            setBezig(false);
          }
        }}>{bezig ? "Bezig…" : `${knop} (niet terug te halen)`}</Button>
        <Button size="sm" variant="secondary" onClick={() => { setOpen(false); setFout(null); }}>Annuleren</Button>
      </FormKnoppen>
    </div>
  );
}

function BeleidBlok({ onGewijzigd }: { onGewijzigd: () => void }) {
  const [inst, setInst] = useState<DocumentInstellingen | null>(null);
  const [invoer, setInvoer] = useState<Record<keyof DocumentBeleid, string> | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  const [opgeslagen, setOpgeslagen] = useState(false);
  const [bezig, setBezig] = useState(false);

  const vul = (b: DocumentBeleid) => setInvoer(Object.fromEntries(BELEID_SLEUTELS.map((k) => [k, String(b[k])])) as Record<keyof DocumentBeleid, string>);
  const laad = useCallback(() => {
    setFout(null);
    haalDocumentInstellingen().then((i) => { setInst(i); vul(i.beleid); })
      .catch((e) => setFout(foutTekst(e, "De instellingen konden niet worden geladen.")));
  }, []);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- data-load bij mount, setState na de fetch
    laad();
  }, [laad]);

  async function bewaar() {
    if (!inst || !invoer) return;
    const { wijziging, fout: f } = beleidWijziging(inst.beleid, invoer, inst.maximum);
    setOpgeslagen(false);
    if (f) return setFout(f);
    if (!Object.keys(wijziging).length) return setFout("Er is niets gewijzigd.");
    setBezig(true);
    setFout(null);
    try {
      const beleid = await zetDocumentInstellingen(wijziging);
      setInst({ ...inst, beleid });
      vul(beleid);
      setOpgeslagen(true);
      onGewijzigd();
    } catch (e) {
      setFout(foutTekst(e, "De instellingen zijn niet opgeslagen."));
    } finally {
      setBezig(false);
    }
  }

  return (
    <SettingGroup titel="Limieten en bewaartermijn"
      omschrijving="Een document verloopt na de bewaartermijn, gerekend vanaf het laatste gebruik; een nieuwe termijn geldt vanaf het volgende gebruik."
      acties={invoer && <Button size="sm" disabled={bezig} onClick={() => void bewaar()}>{bezig ? "Bezig…" : "Opslaan"}</Button>}>
      {!inst || !invoer ? <LaadStand wat="De instellingen" fout={fout} onOpnieuw={laad} skelet="rijen" /> : (
        <div data-documenten-beleid>
          {fout && <Melding type="fout" compact className="mb-3">{fout}</Melding>}
          {opgeslagen && <Melding type="bevestiging" compact className="mb-3">De instellingen zijn opgeslagen.</Melding>}
          <FormRaster>
            {BELEID_SLEUTELS.map((k) => (
              <Field key={k} label={`${BELEID_LABEL[k].label} (${BELEID_LABEL[k].eenheid})`}
                hint={inst.maximum ? `Hoogstens ${inst.maximum[k]}` : undefined}>
                <Input inputMode="numeric" value={invoer[k]} data-beleid={k}
                  onChange={(e) => setInvoer({ ...invoer, [k]: e.target.value })} />
              </Field>
            ))}
          </FormRaster>
        </div>
      )}
    </SettingGroup>
  );
}

const ACTIES = ["geupload", "verwerkt", "geweigerd", "gekoppeld", "ontkoppeld", "verwijderd", "verlopen", "beleid"];

function AuditBlok({ eigenaren, teller }: { eigenaren: string[]; teller: number }) {
  const [regels, setRegels] = useState<DocumentAuditRegel[] | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  const [eigenaar, setEigenaar] = useState("");
  const [actie, setActie] = useState("");
  const [poging, setPoging] = useState(0);
  useEffect(() => {
    let levend = true;
    haalDocumentAudit({ eigenaar, actie }).then((r) => { if (levend) { setRegels(r); setFout(null); } })
      .catch((e) => { if (levend) setFout(foutTekst(e, "De audit kon niet worden geladen.")); });
    return () => { levend = false; };
  }, [eigenaar, actie, teller, poging]);

  return (
    <SettingGroup titel="Audit" omschrijving="Wie wat deed met een document, nieuwste eerst.">
      <div className="mb-3 flex flex-wrap gap-2 [&>*]:min-w-0 [&>*]:flex-[1_1_12rem]">
        <Select aria-label="Audit filteren op gebruiker" value={eigenaar} onChange={(e) => setEigenaar(e.target.value)}>
          <option value="">Alle gebruikers</option>
          {eigenaren.map((e) => <option key={e} value={e}>{e}</option>)}
        </Select>
        <Select aria-label="Audit filteren op handeling" value={actie} onChange={(e) => setActie(e.target.value)}>
          <option value="">Alle handelingen</option>
          {ACTIES.map((a) => <option key={a} value={a}>{a}</option>)}
        </Select>
      </div>
      {!regels ? <LaadStand wat="De audit" fout={fout} onOpnieuw={() => setPoging((n) => n + 1)} skelet="rijen" /> : !regels.length
        ? <Leeg>Geen regels.</Leeg> : (
          <Lijst label="Audit van de documenten">
            {regels.map((r) => (
              <LijstRij key={r.id} data-audit-regel={r.actie}
                titel={<><span className="font-medium">{r.actie}</span> door {r.actor}{r.rol ? ` (${r.rol})` : ""}</>}
                meta={[r.tijdstip ? datumTijd(r.tijdstip) : null, r.eigenaar ? `eigenaar ${r.eigenaar}` : null,
                  r.reden ? `reden: ${r.reden}` : null].filter(Boolean).join(" · ")} />
            ))}
          </Lijst>
        )}
    </SettingGroup>
  );
}
