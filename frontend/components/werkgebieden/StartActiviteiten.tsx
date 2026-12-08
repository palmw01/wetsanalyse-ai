"use client";

import { BewerkKnop, BewerkVoet, useBewerken } from "@/components/ui/Bewerkbaar";
import { Field, Input, Select } from "@/components/ui/Field";
import { Lijst, Regel, Regels, StatusLabel, Voorstel } from "@/components/ui/Lijst";
import { Leeg, LeegWaarde } from "@/components/ui/Leeg";
import { Melding } from "@/components/ui/Melding";
import { Kaart } from "@/components/ui/Pagina";
import { Button } from "@/components/ui/Button";
import { useWerkgebied } from "@/components/werkgebieden/WerkgebiedProject";
import { wijzigWerkgebied } from "@/lib/api";
import { ACTIVITEITEN, afwijkingen } from "@/lib/jasStartactiviteiten";
import {
  AANLEIDINGEN, TYPOLOGIEEN, advies as adviesVan, aanleidingLabel, beginset, perHoofdactiviteit, stand,
  teBewaren, zonderReden,
} from "@/lib/startactiviteiten";
import type { ActiviteitenKeuze } from "@/lib/types";

const STAND_LABEL = {
  geen_advies: { toon: "neutraal", tekst: "Geen advies" },
  voorstel: { toon: "geel", tekst: "Voorstel" },
  overgenomen: { toon: "groen", tekst: "Advies overgenomen" },
  aangepast: { toon: "groen", tekst: "Eigen set" },
} as const;

const naam = (code: string) => {
  const a = ACTIVITEITEN.find((x) => x.code === code);
  return a ? `${a.code} ${a.label}` : code;
};

type Concept = { aanleiding: string; typologie: string; set: ActiviteitenKeuze | null };

/** Startactiviteiten a–c (G8): de aanleiding en typologie, het advies van de methode bij die aanleiding als voorstel,
 *  en de set van de jurist. Overnemen of aanpassen doet de jurist; een afwijking van het advies vraagt een reden. Lex
 *  beslist hier niets. Bewerken gaat zoals overal (`components/ui/Bewerkbaar`): één *Bewerken* in de kop van de kaart
 *  opent aanleiding, typologie en de set samen, en pas *Opslaan* wijzigt het werkgebied, in één PATCH. */
export function StartActiviteiten() {
  const { wg, muteer, zetOnbewaard } = useWerkgebied();
  const code = wg.aanleiding_code || undefined;
  const keuze = wg.activiteiten ?? null;
  const advies = wg.activiteiten_advies ?? adviesVan(code);
  const s = stand(code, keuze);
  const zonderRedenNu = wg.activiteiten_zonder_reden ?? [];

  const bewaar = (nieuw: ActiviteitenKeuze | null, gelukt: string) =>
    muteer((rev) => wijzigWerkgebied(wg.id, { verwachte_revisie: rev, activiteiten: nieuw }), { gelukt });

  const begin: Concept = { aanleiding: wg.aanleiding_code ?? "", typologie: wg.typologie ?? "", set: keuze };
  const bewerk = useBewerken<Concept>({
    begin,
    opslaan: (nu) => muteer((rev) => wijzigWerkgebied(wg.id, {
      verwachte_revisie: rev,
      ...(nu.aanleiding !== begin.aanleiding ? { aanleiding_code: nu.aanleiding } : {}),
      ...(nu.typologie !== begin.typologie ? { typologie: nu.typologie } : {}),
      ...(nu.set && setGewijzigd(nu.set, keuze)
        ? { activiteiten: teBewaren(nu.set.gekozen, nu.set.redenen, nu.aanleiding || undefined) } : {}),
    }), { gelukt: "De startactiviteiten zijn opgeslagen." }),
    onOnbewaard: zetOnbewaard,
  });
  const concept = bewerk.concept;
  const conceptCode = concept.aanleiding || undefined;
  const conceptAdvies = adviesVan(conceptCode);
  const set = concept.set;
  const open = set && setGewijzigd(set, keuze) ? zonderReden(set.gekozen, set.redenen, conceptCode) : [];
  const conceptAf = set ? afwijkingen(set.gekozen, conceptCode) : [];
  const zetSet = (nieuw: ActiviteitenKeuze) => bewerk.zet({ ...concept, set: nieuw });
  const vink = (c: string, aan: boolean) => set && zetSet({
    ...set, gekozen: aan ? [...set.gekozen, c] : set.gekozen.filter((x) => x !== c),
  });
  /** *Aanpassen* bij het advies en *stel zelf een set samen*: het formulier open, met de set erin. */
  const startMetSet = () => {
    bewerk.start();
    bewerk.zet({ ...begin, set: { gekozen: beginset(code, keuze), redenen: keuze?.redenen ?? {} } });
  };

  return (
    <Kaart titel="Startactiviteiten" data-kaart="startactiviteiten"
      toelichting="Welke activiteiten van de methode dit werkgebied doorloopt. Het advies volgt uit de aanleiding; jij kiest."
      acties={<>
        <StatusLabel toon={STAND_LABEL[s].toon}>{STAND_LABEL[s].tekst}</StatusLabel>
        {!bewerk.open && <BewerkKnop wat="Startactiviteiten" onClick={bewerk.start} />}
      </>}>
      {!bewerk.open && (
        <Regels className="text-sm">
          <Regel naam="Aanleiding" data-startactiviteiten-aanleiding>
            {aanleidingLabel(code) || <LeegWaarde>Nog niet gekozen.</LeegWaarde>}
          </Regel>
          <Regel naam="Typologie" data-startactiviteiten-typologie>
            {label(TYPOLOGIEEN, wg.typologie) || <LeegWaarde>Nog niet gekozen.</LeegWaarde>}
          </Regel>
        </Regels>
      )}

      {!bewerk.open && advies?.open_punt && <Melding type="uitleg" compact className="mt-3">{advies.open_punt}</Melding>}

      {!bewerk.open && s === "voorstel" && advies && (
        <Lijst label="Advies" className="mt-3">
          <Voorstel data-startactiviteiten-advies
            titel={<>Bij &ldquo;{aanleidingLabel(code)}&rdquo; raadt de methode deze activiteiten aan:</>}
            acties={<>
              <Button size="sm" onClick={() => void bewaar({ gekozen: advies.activiteiten, redenen: {} }, "Het advies is overgenomen.")}
                data-startactiviteiten-overnemen>Overnemen</Button>
              <Button size="sm" variant="secondary" onClick={startMetSet}>Aanpassen</Button>
            </>}>
            <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm text-ink">
              {advies.activiteiten.map((c) => (
                <li key={c}>{naam(c)}{advies.notities[c] && <span className="text-muted"> – {advies.notities[c]}</span>}</li>
              ))}
            </ul>
          </Voorstel>
        </Lijst>
      )}

      {!bewerk.open && s === "geen_advies" && !keuze && (
        <p className="mt-3 text-sm text-muted">
          Kies een aanleiding voor een advies, of <button type="button" className="focus-ring rounded text-lint hover:underline"
            onClick={startMetSet}>stel zelf een set samen</button>.
        </p>
      )}

      {!bewerk.open && keuze && (
        <div className="mt-3" data-startactiviteiten-set>
          <p className="text-sm font-medium text-ink">Gekozen set</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-ink">
            {keuze.gekozen.map((c) => <li key={c}>{naam(c)}</li>)}
          </ul>
          {(wg.activiteiten_afwijkingen ?? []).length > 0 && (
            <>
              <p className="mt-3 text-sm font-medium text-ink">Afwijkingen van het advies</p>
              <ul className="mt-1 space-y-1 text-sm">
                {(wg.activiteiten_afwijkingen ?? []).map((c) => (
                  <li key={c} data-startactiviteiten-afwijking={c}>
                    <span className="text-ink">{naam(c)}</span>
                    <span className="text-muted"> ({keuze.gekozen.includes(c) ? "erbij" : "weggelaten"})</span>:{" "}
                    {keuze.redenen[c] || <span className="text-aandacht-geel-tekst">nog geen reden</span>}
                  </li>
                ))}
              </ul>
            </>
          )}
          {zonderRedenNu.length > 0 && (
            <Melding type="waarschuwing" compact className="mt-3">
              De aanleiding veranderde. Geef een reden bij {zonderRedenNu.map(naam).join(", ")}, of pas de set aan.
            </Melding>
          )}
        </div>
      )}

      {bewerk.open && (
        <div className="space-y-4" data-startactiviteiten-formulier>
          <Field label="Aanleiding">
            <Select value={concept.aanleiding} data-startactiviteiten-aanleiding
              onChange={(e) => bewerk.zet({ ...concept, aanleiding: e.target.value })}>
              <option value="">Nog niet gekozen</option>
              {AANLEIDINGEN.map((a) => <option key={a.code} value={a.code}>{a.label}</option>)}
            </Select>
          </Field>
          <Field label="Typologie">
            <Select value={concept.typologie} data-startactiviteiten-typologie
              onChange={(e) => bewerk.zet({ ...concept, typologie: e.target.value })}>
              <option value="">Nog niet gekozen</option>
              {TYPOLOGIEEN.map((t) => <option key={t.code} value={t.code}>{t.label}</option>)}
            </Select>
          </Field>
          {conceptAdvies?.open_punt && <Melding type="uitleg" compact>{conceptAdvies.open_punt}</Melding>}

          {!set && (
            <Leeg>
              Nog geen set gekozen.{" "}
              <button type="button" className="focus-ring rounded text-lint hover:underline" data-startactiviteiten-zelf
                onClick={() => zetSet({ gekozen: beginset(conceptCode, null), redenen: {} })}>Stel de set samen</button>
              {conceptAdvies && " (begint bij het advies)"}.
            </Leeg>
          )}

          {set && perHoofdactiviteit().map((h) => (
            <fieldset key={h.hoofd}>
              <legend className="text-sm font-medium text-ink">{h.hoofd}. {h.naam}</legend>
              <ul className="mt-1 space-y-1">
                {h.activiteiten.map((a) => {
                  const gekozen = set.gekozen.includes(a.code);
                  const wijkt = conceptAf.includes(a.code);
                  return (
                    <li key={a.code}>
                      <label className="flex items-center gap-2 text-sm text-ink">
                        <input type="checkbox" checked={gekozen} data-activiteit={a.code}
                          onChange={(e) => vink(a.code, e.target.checked)} />
                        {naam(a.code)}
                        {conceptAdvies?.activiteiten.includes(a.code) && <span className="text-xs text-muted">· in het advies</span>}
                      </label>
                      {wijkt && (
                        <div className="ml-6 mt-1">
                          <Field label={`Reden: ${gekozen ? "erbij" : "weggelaten"}`}
                            error={open.includes(a.code) ? "Geef een reden bij deze afwijking." : undefined}>
                            <Input value={set.redenen[a.code] ?? ""} data-reden={a.code} maxLength={1000}
                              onKeyDown={bewerk.toetsen(true)}
                              onChange={(e) => zetSet({ ...set, redenen: { ...set.redenen, [a.code]: e.target.value } })} />
                          </Field>
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            </fieldset>
          ))}
          <BewerkVoet onAnnuleer={bewerk.annuleer} onOpslaan={() => void bewerk.slaOp()} bezig={bewerk.bezig}
            gewijzigd={bewerk.gewijzigd && open.length === 0} fout={bewerk.fout} />
        </div>
      )}
    </Kaart>
  );
}

const label = (lijst: readonly { code: string; label: string }[], c: string | undefined) =>
  lijst.find((x) => x.code === c)?.label ?? "";

/** Is de set in het formulier anders dan wat er staat? Alleen dan gaat `activiteiten` mee in de PATCH. */
function setGewijzigd(nu: ActiviteitenKeuze, was: ActiviteitenKeuze | null): boolean {
  if (!was) return true;
  return JSON.stringify([[...nu.gekozen].sort(), nu.redenen]) !== JSON.stringify([[...was.gekozen].sort(), was.redenen]);
}
