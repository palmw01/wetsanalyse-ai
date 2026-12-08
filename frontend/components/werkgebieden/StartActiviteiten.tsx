"use client";

import { BewerkKnop, BewerkVoet, useBewerken } from "@/components/ui/Bewerkbaar";
import { Field, Input, Select } from "@/components/ui/Field";
import { Lijst, Regel, Regels, StatusLabel, Voorstel } from "@/components/ui/Lijst";
import { Melding } from "@/components/ui/Melding";
import { Kaart } from "@/components/ui/Pagina";
import { Button } from "@/components/ui/Button";
import { useWerkgebied } from "@/components/werkgebieden/WerkgebiedProject";
import { wijzigWerkgebied } from "@/lib/api";
import { ACTIVITEITEN, afwijkingen } from "@/lib/jasStartactiviteiten";
import {
  AANLEIDINGEN, TYPOLOGIEEN, advies as adviesVan, aanleidingLabel, beginset, doelLabels, perHoofdactiviteit, stand,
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

/** Startactiviteiten a–c (G8): de aanleiding en typologie, het advies van de methode bij die aanleiding als voorstel,
 *  en de set van de jurist. Overnemen of aanpassen doet de jurist; een afwijking van het advies vraagt een reden. Lex
 *  beslist hier niets. */
export function StartActiviteiten() {
  const { wg, muteer, zetOnbewaard } = useWerkgebied();
  const code = wg.aanleiding_code || undefined;
  const keuze = wg.activiteiten ?? null;
  const advies = wg.activiteiten_advies ?? adviesVan(code);
  const s = stand(code, keuze);
  const zonderRedenNu = wg.activiteiten_zonder_reden ?? [];

  const bewaar = (nieuw: ActiviteitenKeuze | null, gelukt: string) =>
    muteer((rev) => wijzigWerkgebied(wg.id, { verwachte_revisie: rev, activiteiten: nieuw }), { gelukt });
  const zetCode = (veld: "aanleiding_code" | "typologie", waarde: string) =>
    muteer((rev) => wijzigWerkgebied(wg.id, { verwachte_revisie: rev, [veld]: waarde }), { gelukt: "Opgeslagen." });

  const bewerk = useBewerken<ActiviteitenKeuze>({
    begin: { gekozen: beginset(code, keuze), redenen: keuze?.redenen ?? {} },
    opslaan: (nu) => bewaar(teBewaren(nu.gekozen, nu.redenen, code), "De set startactiviteiten is opgeslagen."),
    onOnbewaard: zetOnbewaard,
  });
  const concept = bewerk.concept;
  const open = zonderReden(concept.gekozen, concept.redenen, code);
  const conceptAf = afwijkingen(concept.gekozen, code);
  const zet = (c: string, aan: boolean) => bewerk.zet({
    ...concept, gekozen: aan ? [...concept.gekozen, c] : concept.gekozen.filter((x) => x !== c),
  });

  return (
    <Kaart titel="Startactiviteiten" data-kaart="startactiviteiten"
      toelichting="Welke activiteiten van de methode dit werkgebied doorloopt. Het advies volgt uit de aanleiding; jij kiest."
      acties={<StatusLabel toon={STAND_LABEL[s].toon}>{STAND_LABEL[s].tekst}</StatusLabel>}>
      <Regels className="text-sm">
        <Regel naam="Aanleiding">
          <Select aria-label="Aanleiding" value={wg.aanleiding_code ?? ""} data-startactiviteiten-aanleiding
            onChange={(e) => void zetCode("aanleiding_code", e.target.value)}>
            <option value="">Nog niet gekozen</option>
            {AANLEIDINGEN.map((a) => <option key={a.code} value={a.code}>{a.label}</option>)}
          </Select>
        </Regel>
        <Regel naam="Doel">{doelLabels(wg.doel_codes).join(" · ") || <span className="text-muted">Nog niet gekozen.</span>}</Regel>
        <Regel naam="Typologie">
          <Select aria-label="Typologie" value={wg.typologie ?? ""} data-startactiviteiten-typologie
            onChange={(e) => void zetCode("typologie", e.target.value)}>
            <option value="">Nog niet gekozen</option>
            {TYPOLOGIEEN.map((t) => <option key={t.code} value={t.code}>{t.label}</option>)}
          </Select>
        </Regel>
      </Regels>

      {advies?.open_punt && <Melding type="uitleg" compact className="mt-3">{advies.open_punt}</Melding>}

      {!bewerk.open && s === "voorstel" && advies && (
        <Lijst label="Advies" className="mt-3">
          <Voorstel data-startactiviteiten-advies
            titel={<>Bij &ldquo;{aanleidingLabel(code)}&rdquo; raadt de methode deze activiteiten aan:</>}
            acties={<>
              <Button size="sm" onClick={() => void bewaar({ gekozen: advies.activiteiten, redenen: {} }, "Het advies is overgenomen.")}
                data-startactiviteiten-overnemen>Overnemen</Button>
              <Button size="sm" variant="secondary" onClick={bewerk.start}>Aanpassen</Button>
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
            onClick={bewerk.start}>stel zelf een set samen</button>.
        </p>
      )}

      {!bewerk.open && keuze && (
        <div className="mt-3" data-startactiviteiten-set>
          <div className="flex items-start justify-between gap-2">
            <p className="text-sm font-medium text-ink">Gekozen set</p>
            <BewerkKnop wat="Set startactiviteiten" onClick={bewerk.start} />
          </div>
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
        <div className="mt-3 space-y-4" data-startactiviteiten-formulier>
          {perHoofdactiviteit().map((h) => (
            <fieldset key={h.hoofd}>
              <legend className="text-sm font-medium text-ink">{h.hoofd}. {h.naam}</legend>
              <ul className="mt-1 space-y-1">
                {h.activiteiten.map((a) => {
                  const gekozen = concept.gekozen.includes(a.code);
                  const wijkt = conceptAf.includes(a.code);
                  return (
                    <li key={a.code}>
                      <label className="flex items-center gap-2 text-sm text-ink">
                        <input type="checkbox" checked={gekozen} data-activiteit={a.code}
                          onChange={(e) => zet(a.code, e.target.checked)} />
                        {naam(a.code)}
                        {advies?.activiteiten.includes(a.code) && <span className="text-xs text-muted">· in het advies</span>}
                      </label>
                      {wijkt && (
                        <div className="ml-6 mt-1">
                          <Field label={`Reden: ${gekozen ? "erbij" : "weggelaten"}`}
                            error={open.includes(a.code) ? "Geef een reden bij deze afwijking." : undefined}>
                            <Input value={concept.redenen[a.code] ?? ""} data-reden={a.code} maxLength={1000}
                              onKeyDown={bewerk.toetsen(true)}
                              onChange={(e) => bewerk.zet({ ...concept, redenen: { ...concept.redenen, [a.code]: e.target.value } })} />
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
