# Tweede nameting: Lex vult het scenario aan (fase 5c), na fixronde 2

9 december 2026, acceptatie, commit `9c252398` (bundel #2241, fix uit #2239). Licht regime: één run, met dezelfde opzet als
[de eerste nameting](../scenario-aanvullen-2026-12-09-nameting/README.md) in een vers werkgebied
(`acc-test-2026-12-09-scenario-aanvullen-nameting2`).

De kaarten zijn beantwoord zoals de werkplek dat doet: `intake_actie` met `stap`. Er werd geen enkele optie aangeboden,
dus alle antwoorden zijn getypt.

| Beurt | Modelstap | Tokens | Kaart |
|---|---|---|---|
| 01 *Vul het scenario aan uit de analyse* | ja | 2.152 | S01.1, 1/3, geen opties |
| 02 antwoord S01.1 | nee | 0 | S01.2, 2/3, uit code, geen opties |
| 03 antwoord S01.2 | ja | 2.166 | S01.3, 3/3, geen opties |
| 04 antwoord S01.3 | nee | 0 | geen stap meer open |
| 05 opnieuw, in een nieuw gesprek | nee | 0 | geen |

In totaal 4.318 tokens.

## Oordeel

- **A. Een passende kandidaat wordt weer aangeboden: niet opgelost.** Bij S01.3 zat de markering bij art. 12 lid 1 (het
  dwangbevel) in het aanbod van de code, maar `opties` is leeg. Over de twee nametingen na de fixes is dat 0 van 4
  modelstappen met een aangeboden kandidaat. Vermoedelijk weegt de uitsluiting in de instructie ("een verkeerde optie is
  erger dan geen optie") zwaarder dan de nieuwe zin over een gevolg na een termijn. Dat is niet gemeten.
- **Een niet-passende kandidaat wordt niet aangeboden: opgelost.** S01.1 biedt de taakbepaling van art. 3 lid 1 niet aan.
- **De punten van 8 dec blijven opgelost:**
  - geen verkeerde kandidaat;
  - na het aanvullen telt de samenvatting geen gaten meer (0 tokens);
  - de teller is absoluut;
  - elke kaart stelt één vraag.
- **Het voorbehoud bij een voorstel** is niet getoetst langs de weg van de jurist: er was niets te kiezen.

## Wat dit betekent

Een meting van één run sluit A niet meer. De opties zijn een gerichte eval (enkele passende en niet-passende gevallen,
een paar runs per geval), of de passendheid in code voorsorteren op de markeringen van de bepalingen van de stap.
