# Zoeken in eigen documenten, met twee openbare PDF's (ADR-019 fase 5a)

Soort: *meting* · 3 december 2026 · plan [`plan-documenten-fase5.md`](../../plan-documenten-fase5.md) §5a · vervolg op
de [nulmeting](../documenten-zoeken-2026-12-03/README.md)

## Wat

Hetzelfde als de nulmeting: `documenten_store.zoek` zonder Lex en zonder model, op Postgres 16, op de zoekcode van master
`781c8162` (de zoekcode is sinds `c8001646` niet veranderd). De set `api/scripts/documenten_zoeken.json` heeft er twee
openbare brochures van de Belastingdienst bij. Het script haalt ze op en toetst hun sha256. Daarna gaan ze door de echte
upload en extractie (pypdfium2, in een eigen proces):

- **ON 957** *Als uw onderneming de belasting niet kan betalen*: 3 pagina's, met een echt afbreekteken (U+FFFE) in
  "onder-neming";
- de **Toelichting aangifte C 2023**: 78 pagina's, met tabellen, bedragen en vraagnummers.

Er zijn 11 vragen met een vindplaats bij gekomen (P01–P11) en 1 zonder antwoord (P12), elk weer in twee vormen. In totaal
zijn het nu 32 vragen met een vindplaats en 4 zonder. De documenten staan samen bij één eigenaar, zoals bij een gebruiker
met meer documenten. Elke zoekvraag gaat dus over alle vijf documenten.

Gedraaid met `api/scripts/meet_documenten_zoeken.py --dsn … --cache …` tegen `postgres:16-alpine`, in een eigen schema.
Tokens: 0. De ruwe uitslagen staan in [`uitslagen.json`](uitslagen.json), het verslag in [`rapport.md`](rapport.md).

## Uitkomst

| recall@5 | vraag | zoekwoorden |
|---|---|---|
| alles (32) | 16% | 59% |
| fictief (21) | 2/21 | 13/21 |
| openbaar (11) | 3/11 | 6/11 |

Per soort, zoekwoorden: letterlijk 6/7, parafrase 1/8, samenstelling 2/6, nummer 6/6, tabelwaarde 4/5. Recall@10 is
overal gelijk aan recall@5. Bij de vier vragen zonder antwoord kwam er in beide vormen niets terug.

## Wat het zegt

- **Het beeld van de nulmeting houdt stand op echte PDF's.** Nummers en vaste woorden vindt de fulltext. Parafrases
  vindt hij niet: P02 zoekt "beslistermijn", maar de tekst zegt "binnen zes maanden"; P09 zoekt "verhuizing", maar er
  staat "verhuiskosten". Ook P05 mist, omdat "aandeel" niet in de tekst staat. De vraag als zin vindt weer bijna niets.
- **Nieuw: een groot document verdringt de treffer.** Z13 ("WOZ-waarde") vond de nulmeting op plek 1. Nu staan er tien
  chunks van de toelichting boven, en de nieuwsbrief valt buiten de limiet van 10. Bij Z12 en Z19 zakt de treffer naar
  plek 2. Bij een gebruiker met veel documenten telt de rangschikking dus, niet alleen het vinden. `ts_rank_cd` geeft
  een lange pagina met het woord vaak een hogere score.
- **Een woord minder in een samenstelling laat de EN vallen.** P03 ("concurrentie bevoordelen ondernemers
  kwijtschelding") mist omdat er "concurrentievervalsing" staat. P11 ("verhoging zorgkosten inkomen") mist omdat er
  "drempelinkomen" staat.
- **De afbreking van PDFium werkt.** P01 en P03 staan op een pagina met "onder-neming" (U+FFFE). P01 vindt zijn
  passage, en P03 mist om de reden hierboven, niet door het afbreekteken.

## Kanttekeningen

- De set blijft klein: één vraag is 3 procentpunt.
- De vragen op de openbare PDF's heb ik zelf opgesteld, na het lezen van de tekst. Dat geeft een voorkeur voor woorden
  die er staan. Zoekwoorden zijn bewust ook in andere woorden gesteld (P02, P05, P09).

## Op acceptatie

*Volgt in deze PR (§5a): dezelfde vragen via `GET /v1/documenten/zoek`, en de lichte Lex-controle.*
