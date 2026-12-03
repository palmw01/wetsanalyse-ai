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

**Wat er op acceptatie staat.** De vier kleine documenten (de drie fictieve en ON 957), geüpload via de werkplek in de
in-app browser: de bytes als base64 in het script, met een sha256-controle in de browser vóór de upload. Uploaden ging
niet via een lokale server of overheid.nl, want de CSP van de webapp staat alleen `connect-src 'self'` toe. Elk document
is een PDF met alleen de geëxtraheerde paginatekst (reportlab, Helvetica). Lokaal is getoetst dat de extractie daarvan
per pagina dezelfde tekst geeft. Het afbreekteken valt daarbij weg ("betalingsachterstand" staat aaneen). De Toelichting
aangifte C 2023 staat er niet op: ook als tekst-PDF is ze 128 kB, ±180.000 tekens base64. Dat is te veel voor deze weg.
Haar effect (de verdringing) is alleen lokaal gemeten.

**`GET /v1/documenten/zoek` is niet van buiten te bereiken.** De BFF heeft er geen route voor: `/api/documenten/zoek`
valt in de route `[id]` en verliest de query (422 `q` ontbreekt). Alleen graph-qa roept het zoeken aan, met het
agenttoken. Een controle van de zoekfunctie zelf op acceptatie kan dus alleen via Lex.

**De lichte Lex-controle** (ruw in [`lex-controle.json`](lex-controle.json)): één beurt per vraag die lokaal met
zoekwoorden miste, voor zover haar document op acceptatie staat. Dat zijn tien vragen: Z05, Z07–Z11, Z20, P02, P03 en
P05. Elke beurt liep in een eigen gesprek met de vier documenten eraan, met de vraag zoals de jurist hem stelt. Het model
was `claude-sonnet-4-6`.

| | aantal |
|---|---|
| beurten | 10 |
| `zoek_in_document` aangeroepen | **0** |
| een document gelezen (`lees_document`, het hele document) | 7 |
| de verwachte passage gelezen én in het antwoord | 3 (Z08, Z09, Z10) |
| het verkeerde document gelezen | 3 (Z05, Z07, P03) |
| geen document geraadpleegd, antwoord uit de wet of het Staatsblad | 3 (Z11, Z20, P05) |
| de passage gelezen en als "fictief document" terzijde gelegd | 1 (P02) |
| tokens (teller, met cache-lezen) | 2.674.522, van 74k tot 697k per beurt |

Wat het zegt:

- **Bij kleine documenten zoekt Lex niet, hij leest.** De tooltekst zegt "een klein document lees je helemaal", en dat
  doet hij, maar dan alleen het document dat op titel het meest belooft. Bij Z05 en Z07 stond het antwoord in de
  nieuwsbrief, en die las hij niet. Bij P03 stond het in ON 957, maar hij las het memo. Een zoekvraag over alle bijlagen
  had het goede document aangewezen: met zoekwoorden vond de zoekfunctie lokaal 6 van 7 letterlijke vragen.
- **Zonder verwijzing naar een document gaat Lex naar de wet.** Z11, Z20 en P05 noemen geen document, en Lex las er geen.
  Dat past bij de normhiërarchie, maar het kost veel: Z20 deed 14 rondes in het Staatsblad (697k).
- **De OF-terugval (5b) had in deze tien beurten niets veranderd**, want er werd niet gezocht. Lokaal is hij wel nodig:
  de vraag als zin vindt 16%, en bij een groot document (de toelichting) zoekt Lex wél, met de EN die één ontbrekend woord
  fataal maakt.
