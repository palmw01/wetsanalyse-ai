"use client";

import { aantal } from "@/lib/aantal";
import { Leeg } from "@/components/ui/Leeg";
import { LaadStand } from "@/components/ui/LaadStand";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Field";
import { FilterChip, KeuzeRij } from "@/components/ui/FilterChip";
import { Melding } from "@/components/ui/Melding";
import { Skeleton } from "@/components/ui/Skeleton";
import { LIFECYCLE_LABEL } from "@/lib/annotatie";
import {
  foutTekst, haalBegrip, haalDekking, haalInventaris, koppelElementen, lijstBegrippen, maakBegrip, zetBuitenBehandeling,
  zetTerugInBehandeling,
} from "@/lib/api";
import { KOPPELROL_LABEL } from "@/lib/begrippen";
import { DEKKING_LABEL, DEKKING_VOLGORDE, VERWACHT_LABEL } from "@/lib/herbeoordeling";
import { Uitklap } from "@/components/ui/Uitklap";
import type {
  BegripSamenvatting, BegrippenLijst, BronRol, Dekking, DekkingElement, Inventaris, InventarisElement, KoppelRol,
} from "@/lib/types";
import {
  ROL_LABEL, annotatieHref, filterElementen, groepeerPerSelectie, isBeoordeeld, isRevisieConflict, klasseTelling,
  voortgang, type ElementFilter,
} from "@/lib/werkgebied";
import { KlasseLabel, StatusLabel } from "@/components/ui/Lijst";

const ROL_KNOPPEN: { waarde: BronRol | "alle"; label: string }[] = [
  { waarde: "alle", label: "Alles" },
  { waarde: "analyseren", label: "Werkvoorraad" },
  { waarde: "context", label: "Context" },
];

/** De inventaris: alle actuele, niet-verworpen elementen binnen de selecties, elk één keer.
 *
 *  Wat de api meldt, laat deze tab zien in plaats van weg te poetsen: een onbereikbare bron is een
 *  open punt (de inventaris is dan niet volledig), een gewijzigde brontekst een signaal, en een
 *  element dat deels buiten de selecties valt staat er met een melding bij. Een onbeoordeeld element
 *  mag als input dienen, maar draagt dat voorbehoud zichtbaar. */
export function ElementenTab({ id, onNaarBegrip }: { id: string; onNaarBegrip: (begripId: string) => void }) {
  const [inv, setInv] = useState<Inventaris | null>(null);
  const [begrippen, setBegrippen] = useState<BegrippenLijst | null>(null);
  // Dekking (fase F1): per element te verwerken / voorstel / gekoppeld / buiten behandeling.
  const [dekking, setDekking] = useState<Dekking | null>(null);
  const [dekkingFout, setDekkingFout] = useState<string | null>(null);
  const [fout, setFout] = useState<string | null>(null);
  const [filter, setFilter] = useState<ElementFilter>({ rol: "alle", klasse: "alle", term: "" });
  // Apart te bekijken: wat een jurist verwierp, en wat een nieuwe ronde van Lex verving. Geen van beide telt mee.
  const [apart, setApart] = useState<"" | "verworpen" | "vervangen">("");
  // De gekozen elementen, voor "nieuw begrip uit selectie" of "koppelen aan begrip".
  const [selectie, setSelectie] = useState<Set<string>>(new Set());

  const laad = useCallback(async () => {
    setFout(null);
    setInv(null);
    try {
      // De begrippen zijn bijzaak (wie welk element aanduidt): mislukt dat, dan staat de inventaris er
      // toch, alleen zonder die regel.
      const [i, b, d] = await Promise.all([
        haalInventaris(id), lijstBegrippen(id).catch(() => null), haalDekking(id).catch(() => null),
      ]);
      setInv(i);
      setBegrippen(b);
      setDekking(d);
    } catch (e) {
      setFout(foutTekst(e, "De inventaris kon niet worden geladen."));
    }
  }, [id]);

  function wissel(elementId: string) {
    setSelectie((oud) => {
      const nieuw = new Set(oud);
      if (nieuw.has(elementId)) nieuw.delete(elementId);
      else nieuw.add(elementId);
      return nieuw;
    });
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    laad();
  }, [laad]);

  const laadDekking = useCallback(async () => {
    setDekking(await haalDekking(id).catch(() => null));
  }, [id]);

  if (fout) return <LaadStand wat="De inventaris" fout={fout} onOpnieuw={laad} />;
  if (!inv)
    return (
      <div className="space-y-3" aria-busy="true">
        <p className="text-sm text-muted">De wettekst en de annotaties van de bronnen worden opgehaald…</p>
        <Skeleton className="h-4 w-56" />
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-16 w-full" />
      </div>
    );
  if (inv.selecties.length === 0)
    return <Leeg kader>Nog geen bronnen, dus nog geen elementen. Neem eerst een bepaling op.</Leeg>;

  const verworpenElementen = inv.afgewezen ?? [];
  const vervangenElementen = inv.vervangen ?? [];
  const getoond = filterElementen(
    apart === "verworpen" ? verworpenElementen : apart === "vervangen" ? vervangenElementen : inv.elementen, filter);
  const groepen = groepeerPerSelectie(inv.selecties, getoond).filter(
    (g) => g.elementen.length > 0 || g.selectie.onbereikbaar || filter.rol === "alle",
  );
  const { totaal, beoordeeld } = voortgang(inv.elementen);
  const klassen = klasseTelling(inv.elementen);
  const dekkingPer = new Map((dekking?.elementen ?? []).map((d) => [d.element_id, d]));

  return (
    <div className="space-y-5">
      {selectie.size > 0 && (
        <SelectieBalk
          id={id}
          selectie={[...selectie]}
          begrippen={begrippen?.begrippen ?? []}
          onWis={() => setSelectie(new Set())}
          onKlaar={onNaarBegrip}
          onBuiten={async () => {
            setSelectie(new Set());
            await laadDekking();
          }}
        />
      )}
      {!inv.volledig && (
        <Melding type="waarschuwing" titel="De inventaris is niet volledig">
          Niet elke bron kon worden opgehaald; die staan hieronder als open punt. Wat er wel staat klopt,
          maar er kunnen elementen ontbreken.
        </Melding>
      )}

      <p className="text-sm text-ink">
        {aantal(inv.elementen.length, "element", "elementen")} in{" "}
        {aantal(inv.selecties.length, "bron", "bronnen")} ·{" "}
        {beoordeeld} van {totaal} in de werkvoorraad beoordeeld
      </p>

      {dekking && <DekkingBalk dekking={dekking} />}
      {dekkingFout && <Melding type="fout" compact>{dekkingFout}</Melding>}

      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <KeuzeRij label="Rol">
          {ROL_KNOPPEN.map((k) => (
            <FilterChip key={k.waarde} gekozen={filter.rol === k.waarde} onKies={() => setFilter({ ...filter, rol: k.waarde })}>
              {k.label}
            </FilterChip>
          ))}
          {([["verworpen", "Verworpen", verworpenElementen.length], ["vervangen", "Vervangen", vervangenElementen.length]] as const)
            .filter(([, , n]) => n > 0)
            .map(([soort, label, n]) => (
              <FilterChip key={soort} gekozen={apart === soort} onKies={() => setApart(apart === soort ? "" : soort)}
                title={soort === "vervangen" ? "Voorstellen die een nieuwe ronde van Lex niet meer maakte" : undefined}>
                {label} ({n})
              </FilterChip>
            ))}
        </KeuzeRij>
        <div className="flex flex-col gap-2 sm:flex-row lg:shrink-0">
          <Select
            aria-label="Klasse"
            value={filter.klasse}
            onChange={(e) => setFilter({ ...filter, klasse: e.target.value })}
            className="sm:w-56"
          >
            <option value="alle">Alle klassen</option>
            {klassen.map((k) => (
              <option key={k.klasse} value={k.klasse}>
                {k.klasse} ({k.aantal})
              </option>
            ))}
          </Select>
          <input
            type="search"
            value={filter.term}
            onChange={(e) => setFilter({ ...filter, term: e.target.value })}
            aria-label="Zoeken in elementen"
            placeholder="Zoek in tekst of toelichting"
            className="w-full rounded-field border border-line bg-paper px-3 py-2 text-sm text-ink outline-none transition-colors placeholder:text-faint focus:border-lint focus:ring-2 focus:ring-lint/20 coarse:min-h-[48px] sm:flex-1 lg:w-60 lg:flex-none"
          />
        </div>
      </div>

      {groepen.length === 0 ? (
        <Leeg kader>
          Geen element dat hierop past.
        </Leeg>
      ) : (
        groepen.map(({ selectie: s, elementen }) => (
          <section key={s.id} aria-label={s.label || s.bron_iri}>
            <div className="mb-2 flex flex-wrap items-baseline gap-x-3 gap-y-1 border-b border-line pb-2">
              <h3 className="font-display text-sm font-semibold text-lint">{s.label || s.bron_iri}</h3>
              <span className="text-xs text-muted">{ROL_LABEL[s.rol]}</span>
              {s.bron_gewijzigd && (
                <StatusLabel toon="geel">Brontekst gewijzigd sinds opname</StatusLabel>
              )}
            </div>
            {s.onbereikbaar ? (
              <Melding type="waarschuwing" compact>
                Open punt: {s.onbereikbaar}
              </Melding>
            ) : elementen.length === 0 ? (
              <p className="text-xs text-muted">
                {s.aantal > 0 ? "Geen element dat hierop past." : "Nog geen annotaties binnen deze selectie."}
              </p>
            ) : (
              <ul className="space-y-2">
                {elementen.map((e) => (
                  <ElementRij
                    key={e.id}
                    element={e}
                    gekozen={selectie.has(e.id)}
                    onWissel={apart ? undefined : () => wissel(e.id)}
                    primair={begrippen?.primair[e.id]}
                    onNaarBegrip={onNaarBegrip}
                    dekking={dekkingPer.get(e.id)}
                    onTerug={async () => {
                      setDekkingFout(null);
                      try {
                        await zetTerugInBehandeling(id, e.id);
                      } catch (err) {
                        setDekkingFout(foutTekst(err, "Terughalen is niet gelukt."));
                      }
                      await laadDekking();
                    }}
                  />
                ))}
              </ul>
            )}
          </section>
        ))
      )}
    </div>
  );
}

/** De dekking van het werkgebied: elk element één keer. Een voortgang, geen juridische dekking. */
function DekkingBalk({ dekking: d }: { dekking: Dekking }) {
  return (
    <section aria-label="Dekking" className="rounded-kaart border border-line bg-paper px-3 py-2">
      <p className="text-xs font-medium text-ink">Dekking door begrippen</p>
      {d.geland !== undefined && (
        <p className="mt-1 text-sm text-ink" data-twee-maten>
          <span className="font-semibold">{d.geland}</span> van {d.totaal} elementen landen ergens ·{" "}
          <span className="font-semibold">{d.begrip_af ?? 0}</span> dragen een geaccordeerd begrip
          {d.begrippen && <> · {d.begrippen.af} van {aantal(d.begrippen.totaal, "begrip", "begrippen")} af</>}
        </p>
      )}
      <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {DEKKING_VOLGORDE.map((st) => (
          <li key={st}><span className="font-semibold text-ink">{d.totalen[st]}</span> {DEKKING_LABEL[st]}</li>
        ))}
      </ul>
      {!!d.per_klasse?.length && (
        <Uitklap samenvatting="Per klasse" className="mt-1">
          <ul aria-label="Dekking per klasse" className="mt-1 space-y-0.5 text-xs text-muted">
            {d.per_klasse.map((k) => (
              <li key={k.klasse}>
                <span className="font-medium text-ink">{k.klasse}</span> ({VERWACHT_LABEL[k.verwacht]}):{" "}
                {DEKKING_VOLGORDE.filter((st) => k.totalen[st] > 0).map((st) => `${k.totalen[st]} ${DEKKING_LABEL[st]}`).join(", ")}
              </li>
            ))}
          </ul>
          <p className="mt-1 text-2xs text-faint">
            Elke geclassificeerde formulering krijgt een begrip, behalve een voorwaarde (een omschrijving bij haar drager)
            en een brondefinitie (de definitie van een begrip).
          </p>
        </Uitklap>
      )}
      {!!d.zonder_samenhang && (
        <p className="mt-1 text-xs text-aandacht-geel-tekst">
          {aantal(d.zonder_samenhang, "element hangt", "elementen hangen")} nergens aan een rechtsbetrekking, rechtsfeit,
          afleidingsregel of voorwaarde. Hoort het bij de analyse? Zo niet, zet het buiten behandeling.
        </p>
      )}
      {d.nieuw_sinds_run > 0 && (
        <p className="mt-1 text-xs text-aandacht-geel-tekst">
          {aantal(d.nieuw_sinds_run, "element zag", "elementen zagen")} de laatste
          begrippenronde van Lex nog niet; vraag Lex in het gesprek opnieuw om voorstellen.
        </p>
      )}
      <p className="mt-1 text-2xs text-faint">Dit zegt hoeveel er verwerkt is, niet of de analyse juridisch volledig is.</p>
    </section>
  );
}

function ElementRij({ element: e, gekozen, onWissel, primair, onNaarBegrip, dekking, onTerug }: {
  element: InventarisElement;
  gekozen: boolean;
  /** Weglaten: niet te kiezen, zoals een verworpen element. */
  onWissel?: () => void;
  /** Het begrip dat dit element primair aanduidt, als er een is. */
  primair?: { begrip_id: string; naam: string };
  onNaarBegrip: (begripId: string) => void;
  dekking?: DekkingElement;
  onTerug: () => Promise<void>;
}) {
  const beoordeeld = isBeoordeeld(e);
  return (
    <li className={`rounded-kaart border bg-paper px-3 py-2 ${gekozen ? "border-lint" : "border-line"}`}>
      <div className="flex items-start gap-2.5">
          {onWissel && (
            <input
              type="checkbox"
              checked={gekozen}
              onChange={onWissel}
              aria-label={`Kies "${e.tekst}"`}
              className="focus-ring mt-1 h-4 w-4 shrink-0 accent-lint coarse:h-5 coarse:w-5"
            />
          )}
          <div className="min-w-0 flex-1 space-y-1">
            {/* Labels links, de link rechts op dezelfde regel: op elke breedte, zodat de rechterkant van het kaartje
                niet leeg blijft en de link niet een eigen regel onder de tekst krijgt. */}
            <div className="flex items-start gap-2">
              <div className="flex min-w-0 flex-1 flex-wrap items-center gap-1.5">
              <KlasseLabel klasse={e.klasse} />
              {e.rol === "context" && (
                <StatusLabel>context</StatusLabel>
              )}
              <span className={`text-2xs ${beoordeeld ? "text-muted" : "text-aandacht-geel-tekst"}`}>
                {beoordeeld ? LIFECYCLE_LABEL[e.lifecycle] : `${LIFECYCLE_LABEL[e.lifecycle]} · nog niet beoordeeld`}
              </span>
              </div>
              <Link
                href={annotatieHref(e.eigenaar_iri, e.id)}
                className="focus-ring inline-flex min-h-[24px] shrink-0 items-center rounded-knop-xs border border-line px-2.5 py-0.5 text-2xs font-medium text-lint transition-colors hover:bg-surface coarse:min-h-[44px]"
              >
                Annotatie openen
              </Link>
            </div>
            <p className="text-sm text-ink">“{e.tekst}”</p>
            {e.deels_buiten && (
              <p className="text-xs text-aandacht-geel-tekst">
                Valt deels buiten de selecties van dit werkgebied; het werkgebied is niet stil verbreed.
              </p>
            )}
            {dekking?.verwacht && dekking.verwacht !== "begrip" && (
              <p className="text-xs text-muted">{dekking.verwacht === "omschrijving"
                ? "Een voorwaarde krijgt geen begrip, wel een plek bij haar drager (een relatie in de annotatie)."
                : "Een brondefinitie is de definitie van een begrip: koppel haar met de rol “Ondersteunt de definitie”."}</p>
            )}
            {dekking?.zonder_samenhang && dekking.stand === "te_verwerken" && (
              <p className="text-xs text-aandacht-geel-tekst">
                Hangt nergens aan een rechtsbetrekking, rechtsfeit, afleidingsregel of voorwaarde. Hoort het bij de analyse?
              </p>
            )}
            {dekking?.nieuw_sinds_run && (
              <p className="text-xs text-aandacht-geel-tekst">Nieuw sinds de laatste begrippenronde van Lex.</p>
            )}
            {dekking?.buiten_behandeling && (
              <p className="text-xs text-muted">
                Bewust buiten behandeling: {dekking.buiten_behandeling.reden} ({dekking.buiten_behandeling.door}){" "}
                <button type="button" onClick={() => void onTerug()} aria-label={`Haal "${e.tekst}" terug in behandeling`}
                  className="focus-ring rounded text-lint underline">
                  terughalen
                </button>
              </p>
            )}
            {primair && (
              <p className="text-xs text-muted">
                Duidt het begrip{" "}
                <button type="button" onClick={() => onNaarBegrip(primair.begrip_id)} className="focus-ring rounded text-lint underline">
                  {primair.naam}
                </button>{" "}
                aan
              </p>
            )}
        </div>
      </div>
    </li>
  );
}

/** Wat er met de gekozen elementen kan: een nieuw begrip ervan maken, of ze aan een bestaand begrip
 *  koppelen. Daarna opent de pagina van dat begrip. */
function SelectieBalk({ id, selectie, begrippen, onWis, onKlaar, onBuiten }: {
  id: string;
  selectie: string[];
  begrippen: BegripSamenvatting[];
  onWis: () => void;
  onKlaar: (begripId: string) => void;
  /** Na *Buiten behandeling*: de selectie gaat leeg en de dekking ververst. */
  onBuiten: () => Promise<void>;
}) {
  const [reden, setReden] = useState("");
  const [naam, setNaam] = useState("");
  const [doel, setDoel] = useState("");
  const [rol, setRol] = useState<KoppelRol>("duiding");
  const [bezig, setBezig] = useState(false);
  const [fout, setFout] = useState<string | null>(null);

  async function doe(actie: () => Promise<{ id: string }>) {
    setBezig(true);
    setFout(null);
    try {
      const b = await actie();
      onKlaar(b.id);
    } catch (e) {
      // `al_primair` en `element_buiten_werkgebied` dragen een leesbare melding van de api.
      setFout(foutTekst(e, "Dat is niet gelukt."));
      setBezig(false);
    }
  }

  /** Hier is geen revisie van het begrip in beeld: haal hem op. Wijzigde iemand het begrip daartussen
   *  (412), dan één keer opnieuw – de bedoeling ("deze passages erbij") hangt niet af van de rest van
   *  het begrip, en koppelen is idempotent. */
  async function koppel() {
    for (let poging = 0; ; poging++) {
      const huidig = await haalBegrip(id, doel);
      try {
        return await koppelElementen(id, doel, { verwachte_revisie: huidig.revisie, element_ids: selectie, rol });
      } catch (e) {
        if (poging > 0 || !isRevisieConflict(e)) throw e;
      }
    }
  }

  const gekozen = aantal(selectie.length, "element", "elementen");
  return (
    <section aria-label="Gekozen elementen" className="sticky top-0 z-10 space-y-3 rounded-kaart border border-lint bg-paper p-3 shadow-kaart">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-medium text-lint">{gekozen} gekozen</p>
        <button type="button" onClick={onWis} className="focus-ring rounded text-xs text-muted underline hover:text-ink">
          Selectie wissen
        </button>
      </div>
      <label className="flex items-center gap-2 text-xs text-muted">
        Als
        <Select value={rol} onChange={(e) => setRol(e.target.value as KoppelRol)} className="sm:w-60">
          {(Object.keys(KOPPELROL_LABEL) as KoppelRol[]).map((r) => (
            <option key={r} value={r}>{KOPPELROL_LABEL[r]}</option>
          ))}
        </Select>
      </label>
      <div className="grid gap-3 md:grid-cols-2">
        <form
          className="flex flex-col gap-2 sm:flex-row"
          onSubmit={(e) => {
            e.preventDefault();
            if (naam.trim()) void doe(() => maakBegrip(id, { inhoud: { naam: naam.trim() }, element_ids: selectie, rol }));
          }}
        >
          <Input value={naam} onChange={(e) => setNaam(e.target.value)} placeholder="Naam van het nieuwe begrip" aria-label="Naam van het nieuwe begrip" maxLength={200} />
          <Button type="submit" size="sm" disabled={bezig || !naam.trim() || rol === "waarde"} className="w-full sm:w-auto"
            title={rol === "waarde" ? "Een waarde landt bij een bestaand begrip; ze draagt geen eigen begrip." : undefined}>
            Nieuw begrip uit selectie
          </Button>
        </form>
        {begrippen.length > 0 && (
          <div className="flex flex-col gap-2 sm:flex-row">
            <Select value={doel} onChange={(e) => setDoel(e.target.value)} aria-label="Bestaand begrip">
              <option value="">Kies een begrip…</option>
              {begrippen.map((b) => (
                <option key={b.id} value={b.id}>{b.inhoud.naam}</option>
              ))}
            </Select>
            <Button type="button" size="sm" variant="secondary" disabled={bezig || !doel} onClick={() => void doe(koppel)} className="w-full sm:w-auto">
              Koppelen
            </Button>
          </div>
        )}
      </div>
      <form
        className="flex flex-col gap-2 sm:flex-row"
        onSubmit={(e) => {
          e.preventDefault();
          if (!reden.trim() || bezig) return;
          setBezig(true);
          setFout(null);
          zetBuitenBehandeling(id, { element_ids: selectie, reden: reden.trim() })
            .then(async () => { setReden(""); await onBuiten(); })
            .catch((err) => setFout(foutTekst(err, "Dat is niet gelukt.")))
            .finally(() => setBezig(false));
        }}
      >
        <Input value={reden} onChange={(e) => setReden(e.target.value)} placeholder="Waarom geen begrip nodig is"
          aria-label="Reden om buiten behandeling te zetten" maxLength={2000} />
        <Button type="submit" size="sm" variant="secondary" disabled={bezig || !reden.trim()} className="w-full sm:w-auto">
          Buiten behandeling
        </Button>
      </form>
      {fout && <Melding type="fout" compact>{fout}</Melding>}
    </section>
  );
}
