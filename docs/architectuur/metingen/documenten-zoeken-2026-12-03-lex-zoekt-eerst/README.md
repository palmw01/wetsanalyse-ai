# Lex zoekt eerst over alle bijlagen (ADR-019 fase 5, 5b stap 2)

Soort: *meting* · 3 december 2026 · plan [`plan-documenten-fase5.md`](../../plan-documenten-fase5.md) §5b · na-meting van
de [Lex-controle van 5a](../documenten-zoeken-2026-12-03-openbaar/README.md#op-acceptatie)

## Wat

Dezelfde lichte Lex-controle als in 5a (ADR-010, licht regime: één beurt per vraag). Nu met 5b op acceptatie: de
OF-terugval in de api (#2069) en "eerst zoeken over alle bijlagen" in de beurtcontext en de toolteksten (#2070), uitgerold
met bundel #2071 (`311d9c55`). Tien vragen: Z05, Z07–Z11, Z20, P02, P03 en P05. Elke vraag liep in een eigen gesprek met
de vier documenten "Meting 5a ·", gesteld zoals de jurist hem stelt. Model `claude-sonnet-4-6`. Ruw:
[`lex-controle.json`](lex-controle.json).

## Uitkomst

| | 5a (voor) | 5b (na) |
|---|---|---|
| beurten | 10 | 10 |
| `zoek_in_document` aangeroepen | 0 | **10** (elke beurt één keer, in de eerste ronde) |
| het verkeerde document gelezen | 3 | **0** |
| de verwachte passage gelezen én in het antwoord | 3 | **8** |
| geen document geraadpleegd | 3 | 0 |
| tokens (teller, met cache-lezen) | 2.674.522 | **2.094.373** (−22%) |
| per beurt | 74k – 697k | 76k – 410k |

Per vraag gevonden: Z05, Z07, Z09, Z10, Z11, Z20, P02 en P03. In 5a waren dat Z08, Z09 en Z10. Niet gevonden: Z08
en P05. In beide zocht Lex wel, maar het antwoord kwam uit de Uitvoeringsregeling Invorderingswet 1990 (art. 21 en
art. 22). Dat is dezelfde regel als in het memo en ON 957, inhoudelijk juist, maar zonder het document te citeren. Z08
zegt alleen "de eigen documenten bevestigen dit beeld".

## Wat het zegt

- **De sturing werkt.** Lex zoekt nu in elke beurt eerst over alle bijlagen, ook als de vraag geen document noemt
  (Z11, Z20, P05). Hij kiest geen document meer op zijn titel. Daarna leest hij gericht één pagina of citeert hij de
  treffer meteen (Z10, P02: twee modelrondes, ±77k).
- **Het is ook goedkoper.** De dure omzwervingen van 5a vallen weg: Z20 ging van 697k (14 rondes Staatsblad) naar 118k,
  P02 van 639k naar 78k. De duurste beurten zijn nu Z07 en P05 (±400k). Daar zocht Lex na de documenten ook de wet en de
  Leidraad op, en dat hoort zo bij de normhiërarchie.
- **Parafrase is geen probleem meer voor de jurist.** Lokaal vindt de api Z07 ("afbetalen termijnen"), Z09 en Z10 niet
  met zoekwoorden. Lex vond ze wel, omdat hij met zijn eigen woorden zocht (*agentic search*, D3). Dat maakt 5c
  (embeddings) voor deze soort vragen niet nodig.
- **Wat overblijft, is een keuze in het antwoord, geen zoekprobleem.** Bij Z08 en P05 stond de passage in de treffers,
  maar Lex onderbouwde met de regeling. Dat past bij "de wet gaat voor", maar de jurist ziet zo niet dat het document
  hetzelfde zegt.

## Kanttekeningen

- Eén run per vraag; de spreiding tussen runs is bij Lex groot. Tien vragen is klein.
- Twee beurten hadden een grounding-signaal dat los staat van de documenten: Z07 (twee Leidraad-citaten niet letterlijk)
  en Z20 (`artikel 29a` onbevestigd). Z11 had één geweigerde aanroep (`zoek_wetgeving`, `tool_buiten_profiel`).
- De Toelichting aangifte C 2023 (78 pagina's) staat niet op acceptatie, dus de verdringing bij een groot document (Z13)
  is hier niet gemeten.
