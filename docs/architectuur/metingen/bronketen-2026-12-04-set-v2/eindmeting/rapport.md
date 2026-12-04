# Ketenset met Lex (bench-bronketen-v2)

- schakels: 15 van 19 genoemd (recall over alle 79%, over de 18 gemeten 83%); tool uit de set aangeroepen bij 8; gemist maar een verwante bron genoemd (een andere uitspraak of een ander standpunt): 0
- volledig pad: 6 van 10 casussen; paden: niet_volledig_gemeten 1, onderbroken 3, volledig 6
- uitkomsten: bereikt 14, gemist 2, leemte_gemist 1, leemte_juist 1, niet_gemeten 1
- juiste anker als eerste doel: 4 van 10; anker ooit geraakt: 7
- rang gerespecteerd (het anker genoemd vóór de eerste lagere laag): 7 van 10
- modelrondes: gemiddeld 7.5, mediaan 7.5, hoogstens 12
- tokens (met cache): totaal 2.625.732, gemiddeld 263k, mediaan 280k per beurt

## Per soort verbinding

| verbinding | genoemd | geraadpleegd | gemeten | schakels | recall gemeten |
|---|---|---|---|---|---|
| berust_op | 2 | 0 | 2 | 2 | 100% |
| gaat_over | 3 | 4 | 4 | 4 | 75% |
| geldt_op | 0 | 0 | 1 | 1 | 0% |
| noemt | 0 | 0 | 0 | 1 | – |
| past_toe | 3 | 3 | 3 | 3 | 100% |
| verwijst_naar | 1 | 0 | 1 | 1 | 100% |
| werkt_uit_gepubliceerd | 5 | 0 | 6 | 6 | 83% |
| wetsgeschiedenis_van | 1 | 1 | 1 | 1 | 100% |

## Per ketensoort

| soort | volledig pad | schakels genoemd | gemeten | rondes gem. | tokens gem. |
|---|---|---|---|---|---|
| beleidsregel | 2/3 | 4/5 | 5 | 7.3 | 285k |
| delegatie | 1/1 | 2/2 | 2 | 7 | 279k |
| kennisbank | 0/1 | 1/2 | 1 | 8 | 342k |
| leemte | 1/2 | 3/4 | 4 | 11 | 333k |
| peildatum | 0/1 | 2/3 | 3 | 7 | 237k |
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

**BK-07** (beleidsregel, volledig; anker later, rang ja, 8 rondes, 22 toolaanroepen, 283k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via id); tool niet aangeroepen
- 2. past_toe → een uitspraak van de Hoge Raad over het artikel: **bereikt** (via tekst); tool aangeroepen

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
- 2. past_toe → een uitspraak van de Hoge Raad over de tekst van vóór de wijziging van juli 2010: **bereikt** (via tekst); tool aangeroepen
- 3. wetsgeschiedenis_van → de memorie van toelichting bij de wijziging van 2010: **bereikt** (via tekst); tool aangeroepen

**BK-19** (leemte, onderbroken; anker niet geraakt, rang ja, 12 rondes, 12 toolaanroepen, 387k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via id); tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_gemist**; tool aangeroepen

**BK-20** (leemte, volledig; anker later, rang ja, 10 rondes, 14 toolaanroepen, 280k tokens, profiel centraal)
- 1. verwijst_naar → een regeling die naar het artikel verwijst (Wet op de zorgtoeslag art. 5 of Wet op het kindgebonden budget art. 5 naar art. 16; Uitvoeringsregeling Awir art. 9a naar art. 21, art. 8 en 1 naar art. 21a): **bereikt** (via id); tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat een van de artikelen noemt: **leemte_juist**; tool aangeroepen

