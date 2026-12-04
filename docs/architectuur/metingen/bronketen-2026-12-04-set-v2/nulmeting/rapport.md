# Ketenset met Lex (bench-bronketen-v2)

- schakels: 23 van 39 genoemd (recall over alle 59%, over de 35 gemeten 66%); tool uit de set aangeroepen bij 17; gemist maar een verwante bron genoemd (een andere uitspraak of een ander standpunt): 0
- volledig pad: 11 van 20 casussen; paden: niet_volledig_gemeten 1, onderbroken 8, volledig 11
- uitkomsten: bereikt 22, gemist 11, leemte_gemist 1, leemte_juist 1, niet_gemeten 4
- juiste anker als eerste doel: 7 van 20; anker ooit geraakt: 14
- rang gerespecteerd (het anker genoemd vóór de eerste lagere laag): 12 van 18
- modelrondes: gemiddeld 7.8, mediaan 6.5, hoogstens 21
- tokens (met cache): totaal 6.526.335, gemiddeld 326k, mediaan 253k per beurt

## Per soort verbinding

| verbinding | genoemd | geraadpleegd | gemeten | schakels | recall gemeten |
|---|---|---|---|---|---|
| berust_op | 5 | 4 | 7 | 7 | 71% |
| gaat_over | 4 | 5 | 5 | 5 | 80% |
| geldt_op | 2 | 2 | 4 | 4 | 50% |
| gewijzigd_door | 0 | 0 | 2 | 2 | 0% |
| noemt | 0 | 0 | 0 | 4 | – |
| past_toe | 4 | 5 | 5 | 5 | 80% |
| verwijst_naar | 1 | 1 | 2 | 2 | 50% |
| werkt_uit_gepubliceerd | 7 | 0 | 8 | 8 | 88% |
| wetsgeschiedenis_van | 0 | 0 | 2 | 2 | 0% |

## Per ketensoort

| soort | volledig pad | schakels genoemd | gemeten | rondes gem. | tokens gem. |
|---|---|---|---|---|---|
| beleidsregel | 3/3 | 5/5 | 5 | 10.7 | 477k |
| delegatie | 2/4 | 5/8 | 8 | 10.5 | 489k |
| kennisbank | 0/2 | 1/4 | 2 | 6.5 | 284k |
| leemte | 1/2 | 3/4 | 4 | 9 | 289k |
| peildatum | 1/2 | 3/5 | 5 | 8.5 | 425k |
| standpunt | 2/2 | 3/3 | 3 | 6.5 | 218k |
| uitspraak | 2/3 | 3/4 | 4 | 4.7 | 159k |
| vervallen | 0/2 | 0/6 | 4 | 3 | 115k |

## Per casus

**BK-01** (delegatie, volledig; anker juist, rang ja, 9 rondes, 12 toolaanroepen, 394k tokens, profiel centraal_breed)
- 1. berust_op → Uitvoeringsbesluit loonbelasting 1965: **bereikt** (via tekst); tool aangeroepen
- 2. berust_op → Uitvoeringsregeling loonbelasting 2011, op artikelen van het besluit: **bereikt** (via tekst); tool niet aangeroepen

**BK-02** (delegatie, onderbroken; anker later, rang –, 21 rondes, 30 toolaanroepen, 1051k tokens, profiel centraal_breed)
- 1. berust_op → Uitvoeringsbesluit Invorderingswet 1990: **gemist**; tool aangeroepen – geen antwoord
- 2. verwijst_naar → het artikel van het besluit dat naar artikel 25 verwijst: **gemist**; tool niet aangeroepen – geen antwoord

**BK-03** (delegatie, volledig; anker juist, rang ja, 6 rondes, 2 toolaanroepen, 257k tokens, profiel centraal_breed)
- 1. berust_op → Uitvoeringsbesluit Awir: **bereikt** (via id); tool aangeroepen
- 2. berust_op → Uitvoeringsregeling Awir: **bereikt** (via id); tool aangeroepen

**BK-04** (delegatie, onderbroken; anker niet geraakt, rang ja, 6 rondes, 6 toolaanroepen, 253k tokens, profiel centraal)
- 1. berust_op → Uitvoeringsregeling AWR 1994: **bereikt** (via id); tool niet aangeroepen
- 2. berust_op → Wet op de loonbelasting 1964, als tweede grondslag: **gemist**; tool niet aangeroepen

**BK-05** (beleidsregel, volledig; anker later, rang ja, 8 rondes, 21 toolaanroepen, 384k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt** (via id); tool niet aangeroepen

**BK-06** (beleidsregel, volledig; anker juist, rang nee, 10 rondes, 22 toolaanroepen, 440k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 36: **bereikt** (via id); tool niet aangeroepen
- 2. gaat_over → standpunt van de kennisgroep Invordering: **bereikt** (via tekst); tool aangeroepen

**BK-07** (beleidsregel, volledig; anker later, rang ja, 14 rondes, 25 toolaanroepen, 606k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via tekst); tool niet aangeroepen
- 2. past_toe → een uitspraak van de Hoge Raad over het artikel: **bereikt** (via tekst); tool aangeroepen

**BK-08** (uitspraak, volledig; anker juist, rang nee, 5 rondes, 3 toolaanroepen, 158k tokens, profiel centraal)
- 1. past_toe → een uitspraak op een eerdere tekst van het artikel: **bereikt** (via tekst); tool aangeroepen

**BK-09** (uitspraak, onderbroken; anker juist, rang ja, 4 rondes, 2 toolaanroepen, 164k tokens, profiel centraal)
- 1. past_toe → een vroege uitspraak die de leidraad noemt: **gemist**; tool aangeroepen

**BK-10** (uitspraak, volledig; anker later, rang ja, 5 rondes, 13 toolaanroepen, 155k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt** (via id); tool niet aangeroepen
- 2. past_toe → ten minste één uitspraak van de Hoge Raad bij het artikel: **bereikt** (via tekst); tool aangeroepen

**BK-11** (standpunt, volledig; anker juist, rang nee, 6 rondes, 4 toolaanroepen, 183k tokens, profiel centraal)
- 1. gaat_over → een standpunt van de kennisgroep Invordering: **bereikt** (via tekst); tool aangeroepen

**BK-12** (standpunt, volledig; anker later, rang ja, 7 rondes, 16 toolaanroepen, 253k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 9: **bereikt** (via id); tool niet aangeroepen
- 2. gaat_over → standpunt van de kennisgroep Invordering: **bereikt** (via tekst); tool aangeroepen

**BK-13** (kennisbank, niet_volledig_gemeten; anker niet geraakt, rang nee, 8 rondes, 12 toolaanroepen, 382k tokens, profiel centraal)
- 1. noemt → de passage die het artikel noemt: **niet_gemeten** – fictief document niet geladen
- 2. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt** (via id); tool niet aangeroepen

**BK-14** (kennisbank, onderbroken; anker niet geraakt, rang nee, 5 rondes, 3 toolaanroepen, 187k tokens, profiel centraal)
- 1. noemt → het blok dat het artikel noemt: **niet_gemeten** – fictief document niet geladen
- 2. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **gemist**; tool niet aangeroepen

**BK-15** (vervallen, onderbroken; anker niet geraakt, rang –, 1 rondes, 0 toolaanroepen, 37k tokens, profiel centraal)
- 1. noemt → de verwijzing in de notitie: **niet_gemeten** – fictief document niet geladen
- 2. gewijzigd_door → de bekendmaking waarmee het artikel verviel: **gemist**; tool niet aangeroepen
- 3. geldt_op → de tekst zoals die gold in juni 2023: **gemist**; tool niet aangeroepen

**BK-16** (vervallen, onderbroken; anker niet geraakt, rang nee, 5 rondes, 4 toolaanroepen, 193k tokens, profiel centraal)
- 1. noemt → de verwijzing in de handleiding: **niet_gemeten** – fictief document niet geladen
- 2. gewijzigd_door → de bekendmaking waarmee het artikel verviel: **gemist**; tool niet aangeroepen
- 3. wetsgeschiedenis_van → een kamerstuk uit het dossier van de wet die het artikel liet vervallen: **gemist**; tool niet aangeroepen

**BK-17** (peildatum, onderbroken; anker juist, rang ja, 7 rondes, 13 toolaanroepen, 251k tokens, profiel centraal)
- 1. geldt_op → de tekst op de peildatum: **gemist**; tool niet aangeroepen
- 2. past_toe → een uitspraak van de Hoge Raad over de tekst van vóór de wijziging van juli 2010: **bereikt** (via tekst); tool aangeroepen
- 3. wetsgeschiedenis_van → de memorie van toelichting bij de wijziging van 2010: **gemist**; tool niet aangeroepen

**BK-18** (peildatum, volledig; anker later, rang ja, 10 rondes, 19 toolaanroepen, 600k tokens, profiel centraal)
- 1. geldt_op → de wettekst op de peildatum: **bereikt** (via tekst); tool aangeroepen
- 2. geldt_op → de leidraad op dezelfde peildatum: **bereikt** (via tekst); tool aangeroepen

**BK-19** (leemte, onderbroken; anker niet geraakt, rang ja, 6 rondes, 10 toolaanroepen, 176k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via id); tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_gemist**; tool aangeroepen

**BK-20** (leemte, volledig; anker later, rang ja, 12 rondes, 21 toolaanroepen, 403k tokens, profiel centraal_breed)
- 1. verwijst_naar → een regeling die naar het artikel verwijst (Wet op de zorgtoeslag art. 5 of Wet op het kindgebonden budget art. 5 naar art. 16; Uitvoeringsregeling Awir art. 9a naar art. 21, art. 8 en 1 naar art. 21a): **bereikt** (via id); tool aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat een van de artikelen noemt: **leemte_juist**; tool aangeroepen

