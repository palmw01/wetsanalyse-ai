"use client";

import { datumKort } from "@/lib/datum";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";

import { AutoTextarea } from "@/components/ui/AutoTextarea";
import { Button, knopKlasse } from "@/components/ui/Button";
import { BewerkVoet } from "@/components/ui/Bewerkbaar";
import { Field, Input, Select } from "@/components/ui/Field";
import { Melding } from "@/components/ui/Melding";
import { StatusLabel } from "@/components/ui/Lijst";
import { MeerMenu, MenuVerwijder } from "@/components/ui/MeerMenu";
import { VolgordeInvoer, nieuweSleutel } from "@/components/ui/VolgordeInvoer";
import { KleineActies, PaginaKop, Stip, TabLinks, type Kruimel } from "@/components/ui/Pagina";
import { useWerkgebied } from "@/components/werkgebieden/WerkgebiedProject";
import { ExportKnop } from "@/components/werkplek/ExportKnop";
import { exporteerWerkgebied, haalBronselectie, haalThemaVoorstel } from "@/lib/api";
import { dossierAlsMarkdown } from "@/lib/artefactMarkdown";
import { bewerkToets, isGewijzigd } from "@/lib/bewerken";
import { themaGroepen } from "@/lib/tooiThemas";
import { documentStand } from "@/lib/useBijlagen";
import type { ThemaVoorstel, Werkgebied, WerkgebiedStatus } from "@/lib/types";
import { VERWIJDER_UITLEG, verwijderLabel } from "@/lib/verwijderen";
import { DOSSIER_VELDEN, STATUS_LABEL, WERKGEBIED_EXPORT_FORMATEN, datumNl, type DossierVeld } from "@/lib/werkgebied";
import { ARTEFACT_SOORTEN, PROJECT_TABS, artefactPad, projectPad, type ProjectTab } from "@/lib/werkgebiedPaden";

/** De kop van een werkgebied boven de vijf tabs (mock-up v4, `projectHead` + `tabbar`): de naam, één zin,
 *  status en wanneer gewijzigd, en de knoppen *Exporteren*, *Dossier* en *Nieuw gesprek*. Verwijderen staat in
 *  het menu ernaast; de historie is een eigen tab. */
export function ProjectKop({ tab }: { tab: ProjectTab }) {
  const { wg, verwijder, stand } = useWerkgebied();
  const [fout, setFout] = useState<string | null>(null);
  // De tab Documenten alleen met de proefvlag (ADR-019, 5e); de stand is één keer per venster.
  const [documenten, setDocumenten] = useState(tab === "documenten");
  useEffect(() => {
    let levend = true;
    void documentStand().then((s) => { if (levend) setDocumenten(s.aan); });
    return () => { levend = false; };
  }, []);
  const tabs = PROJECT_TABS.filter((t) => t.key !== "documenten" || documenten);
  const tellers: Partial<Record<ProjectTab, number>> = {
    gesprekken: stand.gesprekken?.length, bronnen: wg.bronnen.length, artefacten: ARTEFACT_SOORTEN.length,
  };
  const kruimels: Kruimel[] = [{ label: "Werkgebieden", href: "/werkgebieden" }, { label: wg.naam, href: projectPad(wg.id) }];
  if (tab !== "overzicht") kruimels.push({ label: PROJECT_TABS.find((t) => t.key === tab)!.label });

  return (
    <>
      <PaginaKop
        kruimels={kruimels}
        titel={wg.naam}
        sub="Analysewerkruimte rond één analysevraag: gesprekken, bronnen en analyseproducten bij elkaar."
        meta={
          <>
            <StatusLabel>{STATUS_LABEL[wg.status]}</StatusLabel>
            <Stip />
            <span>Gewijzigd {datum(wg.gewijzigd)}</span>
            {wg.peildatum && <><Stip /><span>Peildatum {datumNl(wg.peildatum)}</span></>}
            <Stip />
            <span>Aangemaakt door {wg.aangemaakt_door}</span>
          </>
        }
        acties={
          <>
            <KleineActies
              links={<ExportKnop onFout={setFout} titel={wg.naam} formaten={WERKGEBIED_EXPORT_FORMATEN}
                onDownload={(f, o) => exporteerWerkgebied(wg.id, f, o)} voorstellenKeuze
                markdown={async () => dossierAlsMarkdown(wg, await haalBronselectie(wg.id).catch(() => undefined))} />}
              rechts={<MeerMenu label="Meer voor dit werkgebied" maat="sm">
                {() => <MenuVerwijder ariaLabel={verwijderLabel("werkgebied")} titel={VERWIJDER_UITLEG.werkgebied} onBevestig={verwijder} />}
              </MeerMenu>} />
            {/* De gegevens van het werkgebied bewerk je op het artefact Dossier, met *Bewerken* bij elk blok (4 nov 2026,
                8 dec 2026): de kop en het overzicht verwijzen daarheen, en bewerken zelf niets. */}
            <Link href={artefactPad(wg.id, "dossier")} className={knopKlasse("secondary", "sm")} data-kop-dossier>Dossier</Link>
            <Link href={`/workbench?werkgebied=${encodeURIComponent(wg.id)}`}
              className={knopKlasse("primary", "sm")}>
              Nieuw gesprek
            </Link>
          </>
        }
      />
      {fout && <Melding type="fout" className="mb-4">{fout}</Melding>}
      <TabLinks label="Werkgebied" actief={tab}
        tabs={tabs.map((t) => ({ key: t.key, label: t.label, href: projectPad(wg.id, t.key), telling: tellers[t.key] }))} />
    </>
  );
}

export function datum(iso: string | undefined): string {
  if (!iso) return "";
  return datumKort(iso);
}

// Startactiviteit a en activiteit 1b: wat de velden vragen, in de woorden van de vraagkaarten.
const DOSSIER_HINT: Partial<Record<DossierVeld, string>> = {
  aanleiding: "waarom we analyseren",
  context: "de situatie eromheen",
  doel: "wat de analyse moet opleveren",
  praktijkvoorbeeld: "hoe een burger of bedrijf het doorloopt",
  gebeurtenis: "de handeling in de term van de wet, zoals kwijtschelding of verrekening",
};

type VoorbeeldRegel = { sleutel: string; id?: string; tekst: string };

/** De praktijkvoorbeelden van een werkgebied als regels om te bewerken; een oudere api kent alleen het ene veld. */
function voorbeeldenVan(wg: Werkgebied): VoorbeeldRegel[] {
  const lijst = wg.praktijkvoorbeelden?.length ? wg.praktijkvoorbeelden
    : wg.praktijkvoorbeeld?.trim() ? [{ tekst: wg.praktijkvoorbeeld }] : [];
  return lijst.map((v) => ({ sleutel: v.id ?? nieuweSleutel(), ...(v.id ? { id: v.id } : {}), tekst: v.tekst }));
}

/** Wat de api krijgt: de gevulde voorbeelden in de volgorde van het formulier, bestaande met hun id. */
export function teBewarenVoorbeelden(r: VoorbeeldRegel[]): { id?: string; tekst: string }[] {
  return r.filter((v) => v.tekst.trim()).map((v) => ({ ...(v.id ? { id: v.id } : {}), tekst: v.tekst.trim() }));
}

/** Naam, dossier, thema, peildatum en status van het werkgebied bewerken – ter plekke, op de kaart van het dossier
 *  (4 nov 2026: één manier van bewerken, geen venster; `components/ui/Bewerkbaar`). Escape annuleert, Ctrl/⌘+Enter
 *  slaat op; wat er onbewaard openstaat, meldt het formulier aan de bewaker van het werkgebied (`onOnbewaard`). */
export function GegevensFormulier({ wg, deel = "dossier", onBewaar, onSluit, onOnbewaard }: {
  wg: Werkgebied;
  /** Welk blok: `dossier` (de kaart *Analyseopdracht*: naam, dossiervelden, thema) of `versie` (de kaart *Versie*:
   *  peildatum en status). Je bewerkt een gegeven op de plek waar het staat; het formulier stuurt alleen dat blok. */
  deel?: "dossier" | "versie";
  onBewaar: (w: Partial<{ naam: string; peildatum: string | null; status: WerkgebiedStatus; thema: string;
    praktijkvoorbeelden: { id?: string; tekst: string }[] } & Record<DossierVeld, string>>) => Promise<void>;
  onSluit: () => void;
  onOnbewaard?: (onbewaard: boolean) => void;
}) {
  const [naam, setNaam] = useState(wg.naam);
  // Het dossier in één toestand: dezelfde velden en volgorde als de samenvatting (`DOSSIER_VELDEN`).
  const [dossier, setDossier] = useState<Record<DossierVeld, string>>(
    () => Object.fromEntries(DOSSIER_VELDEN.map(({ veld }) => [veld, wg[veld] ?? ""])) as Record<DossierVeld, string>);
  // G7: de praktijkvoorbeelden als lijst, van gangbaar naar zeldzaam. Een bestaand voorbeeld houdt zijn id (een scenario
  // verwijst ernaar); de api leidt `praktijkvoorbeeld` af uit de eerste.
  const [voorbeelden, setVoorbeelden] = useState(() => voorbeeldenVan(wg));
  const [peildatum, setPeildatum] = useState(wg.peildatum ?? "");
  const [status, setStatus] = useState<WerkgebiedStatus>(wg.status);
  const [thema, setThema] = useState(wg.thema ?? "");
  const [voorstel, setVoorstel] = useState<ThemaVoorstel | null>(null);
  const [bezig, setBezig] = useState(false);
  // Spoor I6: Lex stelt een thema voor uit de rechtsgebieden van de bronnen, zonder model; faalt stil.
  useEffect(() => {
    let levend = true;
    void haalThemaVoorstel(wg.id).then((v) => levend && setVoorstel(v));
    return () => { levend = false; };
  }, [wg.id]);
  const voorgesteld = voorstel?.voorstel[0];
  const versie = deel === "versie";
  const begin = useMemo((): Record<string, unknown> => versie ? { peildatum: wg.peildatum ?? "", status: wg.status }
    : { naam: wg.naam, thema: wg.thema ?? "", ...Object.fromEntries(DOSSIER_VELDEN.map(({ veld }) => [veld, wg[veld] ?? ""])),
      voorbeelden: teBewarenVoorbeelden(voorbeeldenVan(wg)) },
  [wg, versie]);
  const gewijzigd = isGewijzigd(begin, versie ? { peildatum, status }
    : { naam, thema, ...dossier, praktijkvoorbeeld: wg.praktijkvoorbeeld ?? "", voorbeelden: teBewarenVoorbeelden(voorbeelden) });
  useEffect(() => { onOnbewaard?.(gewijzigd); }, [gewijzigd, onOnbewaard]);
  useEffect(() => () => onOnbewaard?.(false), [onOnbewaard]);
  const formRef = useRef<HTMLFormElement>(null);

  async function bewaar(e: React.FormEvent) {
    e.preventDefault();
    if ((!versie && !naam.trim()) || bezig) return;
    setBezig(true);
    // `praktijkvoorbeeld` en `praktijkvoorbeelden` samen weigert de api (422): de lijst is de bron.
    const velden = Object.fromEntries(Object.entries(dossier).filter(([k]) => k !== "praktijkvoorbeeld"));
    await onBewaar(versie ? { peildatum: peildatum || null, status }
      : { naam: naam.trim(), ...velden, thema, praktijkvoorbeelden: teBewarenVoorbeelden(voorbeelden) });
    setBezig(false);
  }

  return (
      <form ref={formRef} onSubmit={bewaar} className="space-y-4" data-gegevens-formulier aria-label="Gegevens van het werkgebied bewerken"
        onKeyDown={(e) => {
          const wat = bewerkToets({ key: e.key, ctrlKey: e.ctrlKey, metaKey: e.metaKey, isComposing: e.nativeEvent.isComposing }, false);
          if (!wat) return;
          e.preventDefault(); e.stopPropagation();
          if (wat === "annuleren") onSluit(); else formRef.current?.requestSubmit();
        }}>
        {!versie && <>
        <Field label="Naam" required>
          <Input value={naam} onChange={(e) => setNaam(e.target.value)} maxLength={200} required autoFocus />
        </Field>
        {/* De tekstvakken groeien mee met hun inhoud: alles wat er staat is te zien, zonder te slepen. De gebeurtenis
            is één term ("kwijtschelding") en krijgt één regel. */}
        {DOSSIER_VELDEN.map(({ veld, label }) => veld === "praktijkvoorbeeld" ? (
          <fieldset key={veld} className="space-y-1" data-praktijkvoorbeelden-invoer>
            <legend className="text-sm font-medium text-ink">Praktijkvoorbeelden</legend>
            <p className="text-xs text-muted">{DOSSIER_HINT[veld]}; van gangbaar naar zeldzaam, het eerste is het meest gangbaar.</p>
            <VolgordeInvoer regels={voorbeelden} onWijzig={setVoorbeelden} wat="voorbeeld"
              label={(i) => `Praktijkvoorbeeld ${i + 1}`} nieuw={() => ({ sleutel: nieuweSleutel(), tekst: "" })} />
          </fieldset>
        ) : (
          <Field key={veld} label={label} hint={DOSSIER_HINT[veld]}>
            {veld === "gebeurtenis"
              ? <Input value={dossier[veld]} maxLength={200}
                  onChange={(e) => setDossier((d) => ({ ...d, [veld]: e.target.value }))} />
              : <AutoTextarea value={dossier[veld]} rows={2} maxLength={4000}
                  onChange={(e) => setDossier((d) => ({ ...d, [veld]: e.target.value }))} />}
          </Field>
        ))}
        <Field label="Thema" hint="TOOI-thema (tooitop): waar de analyse over gaat">
          <Select value={thema} onChange={(e) => setThema(e.target.value)}>
            <option value="">Nog geen thema</option>
            {themaGroepen().map(({ hoofd, subs }) => (
              <optgroup key={hoofd.uri} label={hoofd.label}>
                <option value={hoofd.uri}>{hoofd.label}</option>
                {subs.map((s) => <option key={s.uri} value={s.uri}>{s.label}</option>)}
              </optgroup>
            ))}
          </Select>
        </Field>
        {voorgesteld && voorgesteld.thema !== thema && (
          <p className="-mt-2 flex flex-wrap items-center gap-2 text-xs text-muted" data-thema-voorstel>
            <span>Voorstel van Lex: <span className="font-medium text-ink">{voorgesteld.label}</span>
              {voorstel?.rechtsgebieden.length ? ` (uit ${voorstel.rechtsgebieden.join(", ")})` : ""}</span>
            <Button type="button" size="xs" variant="secondary" onClick={() => setThema(voorgesteld.thema)}>Overnemen</Button>
          </p>
        )}
        </>}
        {versie && <>
        {/* Peildatum en status onder elkaar: ze staan op de smalle kaart *Versie*; de uitleg van de peildatum staat eronder. */}
        <div className="space-y-4" data-peildatum-status>
          <Field label="Peildatum">
            <Input type="date" value={peildatum} onChange={(e) => setPeildatum(e.target.value)} />
          </Field>
          <Field label="Status">
            <Select value={status} onChange={(e) => setStatus(e.target.value as WerkgebiedStatus)}>
              {(Object.keys(STATUS_LABEL) as WerkgebiedStatus[]).map((s) => (
                <option key={s} value={s}>{STATUS_LABEL[s]}</option>
              ))}
            </Select>
          </Field>
        </div>
        <p className="-mt-2 text-xs text-faint">
          De peildatum is standaard de aanmaakdatum; leeg zet hem daarop terug. De wettekst komt uit de actuele graaf:
          geldt die pas na de peildatum, dan staat dat bij de bronnen.
        </p>
        </>}
        <BewerkVoet submit onAnnuleer={onSluit} bezig={bezig} gewijzigd={gewijzigd && (versie || !!naam.trim())} />
      </form>
  );
}
