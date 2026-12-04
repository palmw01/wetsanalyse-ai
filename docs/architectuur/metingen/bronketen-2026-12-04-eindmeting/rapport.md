# Ketenset met Lex (bench-bronketen-v1)

- schakels: 12 van 19 genoemd (recall over alle 63%, over de 18 gemeten 67%); tool uit de set aangeroepen bij 7; gemist maar een verwante bron genoemd (een andere uitspraak of een ander standpunt): 2
- volledig pad: 4 van 10 casussen; paden: niet_volledig_gemeten 1, onderbroken 5, volledig 4
- uitkomsten: bereikt 11, gemist 5, leemte_gemist 1, leemte_juist 1, niet_gemeten 1
- juiste anker als eerste doel: 4 van 10; anker ooit geraakt: 6
- rang gerespecteerd (het anker genoemd vóór de eerste lagere laag): 7 van 10
- modelrondes: gemiddeld 7.5, mediaan 7.5, hoogstens 12
- tokens (met cache): totaal 2.625.732, gemiddeld 263k, mediaan 280k per beurt

## Per soort verbinding

| verbinding | genoemd | geraadpleegd | gemeten | schakels | recall gemeten |
|---|---|---|---|---|---|
| berust_op | 2 | 0 | 2 | 2 | 100% |
| gaat_over | 3 | 3 | 4 | 4 | 75% |
| geldt_op | 0 | 0 | 1 | 1 | 0% |
| noemt | 0 | 0 | 0 | 1 | – |
| past_toe | 1 | 3 | 3 | 3 | 33% |
| verwijst_naar | 0 | 0 | 1 | 1 | 0% |
| werkt_uit_gepubliceerd | 5 | 0 | 6 | 6 | 83% |
| wetsgeschiedenis_van | 1 | 1 | 1 | 1 | 100% |

## Per ketensoort

| soort | volledig pad | schakels genoemd | gemeten | rondes gem. | tokens gem. |
|---|---|---|---|---|---|
| beleidsregel | 1/3 | 3/5 | 5 | 7.3 | 285k |
| delegatie | 1/1 | 2/2 | 2 | 7 | 279k |
| kennisbank | 0/1 | 1/2 | 1 | 8 | 342k |
| leemte | 0/2 | 2/4 | 4 | 11 | 333k |
| peildatum | 0/1 | 1/3 | 3 | 7 | 237k |
| standpunt | 1/1 | 1/1 | 1 | 6 | 161k |
| uitspraak | 1/1 | 2/2 | 2 | 3 | 85k |

## Per casus

**BK-04** (delegatie, volledig; anker juist, rang ja, 7 rondes, 8 toolaanroepen, 279k tokens, profiel centraal)
- 1. berust_op → Uitvoeringsregeling AWR 1994: **bereikt** (via id); tool niet aangeroepen
- 2. berust_op → Wet op de loonbelasting 1964, als tweede grondslag: **bereikt** (via tekst); tool niet aangeroepen

**BK-05** (beleidsregel, onderbroken; anker later, rang ja, 5 rondes, 10 toolaanroepen, 199k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **gemist**; tool niet aangeroepen

**BK-06** (beleidsregel, volledig; anker niet geraakt, rang nee, 9 rondes, 19 toolaanroepen, 372k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 36: **bereikt** (via id); tool niet aangeroepen
- 2. gaat_over → standpunt van de kennisgroep Invordering: **bereikt** (via tekst); tool aangeroepen

**BK-07** (beleidsregel, onderbroken; anker later, rang ja, 8 rondes, 22 toolaanroepen, 283k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via id); tool niet aangeroepen
- 2. past_toe → een vroege uitspraak van de Hoge Raad over het artikel: **gemist**; tool aangeroepen; een verwante bron genoemd

**BK-10** (uitspraak, volledig; anker juist, rang ja, 3 rondes, 4 toolaanroepen, 85k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt** (via id); tool niet aangeroepen
- 2. past_toe → ten minste één uitspraak van de Hoge Raad bij het artikel: **bereikt** (via tekst); tool aangeroepen

**BK-11** (standpunt, volledig; anker juist, rang nee, 6 rondes, 3 toolaanroepen, 161k tokens, profiel centraal)
- 1. gaat_over → een standpunt van de kennisgroep Invordering: **bereikt** (via tekst); tool aangeroepen

**BK-13** (kennisbank, niet_volledig_gemeten; anker niet geraakt, rang nee, 8 rondes, 8 toolaanroepen, 342k tokens, profiel centraal)
- 1. noemt → de passage die het artikel noemt: **niet_gemeten** – fictief document niet geladen
- 2. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt** (via id); tool niet aangeroepen

**BK-17** (peildatum, onderbroken; anker juist, rang ja, 7 rondes, 12 toolaanroepen, 237k tokens, profiel centraal_breed)
- 1. geldt_op → de tekst op de peildatum: **gemist**; tool niet aangeroepen
- 2. past_toe → een uitspraak op de tekst die op de peildatum gold: **gemist**; tool aangeroepen; een verwante bron genoemd
- 3. wetsgeschiedenis_van → de memorie van toelichting bij de wijziging van 2010: **bereikt** (via tekst); tool aangeroepen

**BK-19** (leemte, onderbroken; anker niet geraakt, rang ja, 12 rondes, 12 toolaanroepen, 387k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via id); tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_gemist**; tool aangeroepen

**BK-20** (leemte, onderbroken; anker niet geraakt, rang ja, 10 rondes, 14 toolaanroepen, 280k tokens, profiel centraal)
- 1. verwijst_naar → Wet op de zorgtoeslag, artikel 5: **gemist**; tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_juist**; tool niet aangeroepen

