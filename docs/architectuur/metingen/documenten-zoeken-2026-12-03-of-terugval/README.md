# Zoeken in eigen documenten met de OF-terugval (ADR-019 fase 5, 5b stap 1)

Soort: *meting* · 3 december 2026 · plan [`plan-documenten-fase5.md`](../../plan-documenten-fase5.md) §5b · vergelijkt met
de [meting met de openbare PDF's](../documenten-zoeken-2026-12-03-openbaar/README.md)

## Wat

`documenten_store.zoek` met de OF-terugval: geeft de EN-vraag (`websearch_to_tsquery`) minder dan k treffers, dan vult
een OF-vraag aan met dezelfde termen (gestemd met `dutch`, zonder stopwoorden). Binnen de aanvulling gaat eerst het aantal
termen in de chunk (`dekking`), daarna `ts_rank_cd`. Een frase blijft een frase en een uitsluiting (`-woord`) blijft
buiten. Elke treffer draagt `alle_termen`.

Dezelfde set (`api/scripts/documenten_zoeken.json`, 32 vragen met een vindplaats en 4 zonder, elk in twee vormen) en
hetzelfde script (`api/scripts/meet_documenten_zoeken.py`), lokaal tegen `postgres:16-alpine`, op de code van branch
`claude/documenten-of-terugval`. Vóór de wijziging is de meting op die machine eerst herhaald: precies de uitkomst van
3 december (59% en 16%). Tokens: 0.

- [`uitslagen.json`](uitslagen.json) en [`rapport.md`](rapport.md): de gebouwde vorm (dekking eerst).
- [`uitslagen-alleen-ts-rank-cd.json`](uitslagen-alleen-ts-rank-cd.json) en
  [`rapport-alleen-ts-rank-cd.md`](rapport-alleen-ts-rank-cd.md): de variant die het plan noemde, de aanvulling alleen op
  `ts_rank_cd`.

## Uitkomst

| recall@5 (recall@10) | vraag als zin | zoekwoorden |
|---|---|---|
| nulmeting (alleen EN) | 16% (16%) | 59% (59%) |
| OF-terugval, alleen `ts_rank_cd` | 69% (81%) | 88% (88%) |
| **OF-terugval, dekking eerst** (gebouwd) | **81% (88%)** | **88% (88%)** |

Per soort, gebouwde vorm, recall@5 vraag / zoekwoorden: letterlijk 7/7 / 7/7, parafrase 4/8 / 5/8, samenstelling 5/6 /
5/6, nummer 5/6 / 6/6, tabelwaarde 5/5 / 5/5. MRR vraag 0,156 → 0,678, zoekwoorden 0,562 → 0,773.

**Geen antwoord.** Vóór de wijziging kwam er bij de vier vragen zonder antwoord niets terug. Nu wel: als zin elke keer
10 treffers, met zoekwoorden 3, 7, 10 en 1. Geen ervan draagt `alle_termen`. Dat is de prijs van de OF: nul treffers
betekende "staat er niet", nu betekent het "geen enkele term". Lex moet daarom een aanvulling lezen voor hij iets
aanneemt, en de tool zegt dat (stap 2).

## Wat het zegt

- **De OF-terugval is de stap waard.** De vraag als zin gaat van bijna niets naar vier op de vijf, en met zoekwoorden
  vindt de fulltext nu ook wat één ontbrekend woord eerder liet vallen (P03 "concurrentievervalsing", P11
  "drempelinkomen", Z05, Z08, Z11, Z20, P02, P05, P09).
- **Dekking eerst is beter dan alleen `ts_rank_cd`.** Bij de vraag als zin 81% tegen 69% recall@5. `ts_rank_cd` geeft een
  chunk met één vaak herhaalde term een hogere score dan een chunk met meer verschillende termen.
- **Wat blijft missen, is parafrase en verdringing.** Z07 ("afbetalen termijnen" tegen "betalingsregeling"), Z09
  ("behandeltermijn") en Z10 ("voortbestaan") delen geen woord met hun passage. Z13 ("WOZ-waarde") vindt zijn passage in de
  nieuwsbrief nog steeds niet: de toelichting heeft er tien chunks over boven. Dat is het terrein van `pg_trgm` of
  embeddings (5c), niet van de OF.

## Kanttekeningen

- De set blijft klein (één vraag is 3 procentpunt) en ik stelde de vragen zelf op.
- Op SQLite (de tests) volgt `_zoek_python` dezelfde regel met een korte stopwoordenlijst; de meting telt alleen op
  Postgres.
