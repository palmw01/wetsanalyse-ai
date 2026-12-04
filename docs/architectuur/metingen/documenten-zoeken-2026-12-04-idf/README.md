# Zeldzame woorden zwaarder in de OF-terugval (ADR-019 fase 5, 5g stap 3)

Soort: *meting* · 4 december 2026 · plan [`plan-documenten-fase5.md`](../../plan-documenten-fase5.md) §5g · vergelijkt met
[titel en kop in de index](../documenten-zoeken-2026-12-04-context-index/README.md)

## Wat

De OF-terugval rangschikte op het aantal termen in een chunk (`dekking`) en daarbinnen op `ts_rank_cd`. Die telt een
zeldzaam woord niet zwaarder dan een gewoon woord, BM25 wel. Nu komt tussen die twee het **gewicht**: de som van de idf
van de gevonden termen (`ln((N − df + 0,5) / (df + 0,5) + 1)`, de idf van BM25). `N` en `df` zijn alleen geteld binnen
het zoekbereik van de vraag (de eigen documenten, de genoemde of de kennisbank): geen statistiek over de documenten van
een ander. `_zoek_python` (SQLite) volgt dezelfde regel. Code: branch `claude/kennisbank-rangschikking`, op titel en kop
in de index.

Dezelfde set en hetzelfde script, lokaal tegen `postgres:16-alpine`. Gemeten zijn drie varianten, elk drie keer:

- **gebouwd**: `dekking`, dan `gewicht`, dan `ts_rank_cd` — [`uitslagen.json`](uitslagen.json), [`rapport.md`](rapport.md);
- `gewicht` eerst (zonder `dekking`, zoals BM25) — [`uitslagen-variant-idfeerst.json`](uitslagen-variant-idfeerst.json);
- gebouwd plus lengtenormalisatie `ts_rank_cd(…, 2)` in beide zoekvragen —
  [`uitslagen-variant-idfnorm.json`](uitslagen-variant-idfnorm.json).

Tokens: 0.

## Uitkomst

recall@5 (recall@10), en MRR, vraag als zin / zoekwoorden:

| | kennisbank | MRR | eigen documenten | MRR |
|---|---|---|---|---|
| titel en kop (vorige stap) | 88% (91%) / 84% (91%) | 0,67 / 0,68 | 81% (88%) / 88% (88%) | 0,68 / 0,80 |
| **+ idf, na de dekking (gebouwd)** | **91% (97%) / 84% (94%)** | **0,77 / 0,69** | 81–88% (88%) / 88% (88%) | 0,71 / 0,76 |
| idf eerst | 91% (97%) / 84–88% (91%) | 0,77 / 0,69 | 81–84% (88%) / 88% (88%) | 0,73 / 0,76 |
| idf + lengtenormalisatie | 88% (97%) / 88% (94%) | 0,71 / **0,61** | 91% (91%) / 91% (94%) | 0,73 / 0,80 |

Drie keer gedraaid; de spreiding is één vraag (gelijke scores, uuid als tiebreak). De kennisbank per soort, gebouwd:
context 4/5 en 5/5, verdringing 4/5 en 2/5, zeldzaam 6/6 en 6/6, nummer 7/8 en 7/8.

## Wat het zegt

- **K26 is opgelost**: "Wat staat er op het exploot?" vindt de passage op plek 1 (was niet in de top 10). "Staat" komt in
  honderden chunks voor, "exploot" in één.
- **K31 ook**: "kosten aanmaning" staat op plek 4 (was niet in de top 10). "Aanmaning" is zeldzamer dan "kosten" en het
  Kostenbesluit heeft het in de passage. Daarmee was K31 de enige vraag die `pg_trgm` zou winnen.
- **K13** ("eisen bankgarantie") van plek 5 naar 2 met zoekwoorden, en als zin in de top 5.
- **Wat erop achteruitging**, elk één of twee plekken: Z05 en K06 met zoekwoorden (1 → 5, 5 → 8), P09 als zin (7 → buiten
  de top 10; met zoekwoorden plek 2), K21 (5 → 6). Netto beter, vooral in de MRR van de kennisbank (0,67 → 0,77).
- **Lengtenormalisatie bouwen we niet**: ze helpt de eigen documenten (één tot twee vragen), maar de MRR van de kennisbank
  met zoekwoorden zakt van 0,69 naar 0,61. Een lang stuk wordt dan te zwaar gestraft.
- **Idf eerst** scheelt niets meetbaars met idf na de dekking. De dekking eerst houden is de regel van 5b, die daar beter
  mat dan alleen `ts_rank_cd`.
- **Wat blijft**: K12 (de nieuwsbrief zegt "portaal" en "indienen", de vraag "digitaal aanvragen") en K14 met zoekwoorden.
  Dat is parafrase; daar helpt geen telling op woorden.

## Kanttekeningen

- De idf vraagt een telling over de chunks in het zoekbereik (een tabelscan), alleen als de OF-terugval draait. Bij de
  grens van de kennisbank (200 stukken) is dat ruim binnen een zoekvraag; bij veel meer chunks verdient het een meting.
- De set is zelf opgesteld en klein.
