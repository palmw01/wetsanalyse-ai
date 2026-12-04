# Ketenset met Lex (bench-bronketen-v2)

- schakels: 10 van 12 genoemd (recall over alle 83%, over de 12 gemeten 83%); tool uit de set aangeroepen bij 4; gemist maar een verwante bron genoemd (een andere uitspraak of een ander standpunt): 0
- volledig pad: 4 van 6 casussen; paden: onderbroken 2, volledig 4
- uitkomsten: bereikt 8, gemist 2, leemte_juist 2
- juiste anker als eerste doel: 4 van 6; anker ooit geraakt: 5
- rang gerespecteerd (het anker genoemd vóór de eerste lagere laag): 5 van 6
- modelrondes: gemiddeld 6.8, mediaan 6.5, hoogstens 11
- tokens (met cache): totaal 1.420.284, gemiddeld 237k, mediaan 210k per beurt

## Per soort verbinding

| verbinding | genoemd | geraadpleegd | gemeten | schakels | recall gemeten |
|---|---|---|---|---|---|
| gaat_over | 2 | 2 | 2 | 2 | 100% |
| geldt_op | 0 | 0 | 1 | 1 | 0% |
| past_toe | 3 | 2 | 3 | 3 | 100% |
| verwijst_naar | 1 | 0 | 1 | 1 | 100% |
| werkt_uit_gepubliceerd | 3 | 0 | 4 | 4 | 75% |
| wetsgeschiedenis_van | 1 | 0 | 1 | 1 | 100% |

## Per ketensoort

| soort | volledig pad | schakels genoemd | gemeten | rondes gem. | tokens gem. |
|---|---|---|---|---|---|
| beleidsregel | 1/2 | 2/3 | 3 | 7.5 | 297k |
| leemte | 2/2 | 4/4 | 4 | 8 | 253k |
| peildatum | 0/1 | 2/3 | 3 | 6 | 199k |
| uitspraak | 1/1 | 2/2 | 2 | 4 | 120k |

## Per casus

**BK-05** (beleidsregel, onderbroken; anker juist, rang ja, 4 rondes, 4 toolaanroepen, 159k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **gemist**; tool niet aangeroepen

**BK-07** (beleidsregel, volledig; anker niet geraakt, rang nee, 11 rondes, 17 toolaanroepen, 436k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via tekst); tool niet aangeroepen
- 2. past_toe → een uitspraak van de Hoge Raad over het artikel: **bereikt** (via tekst); tool niet aangeroepen

**BK-10** (uitspraak, volledig; anker juist, rang ja, 4 rondes, 7 toolaanroepen, 120k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt** (via id); tool niet aangeroepen
- 2. past_toe → ten minste één uitspraak van de Hoge Raad bij het artikel: **bereikt** (via tekst); tool aangeroepen

**BK-17** (peildatum, onderbroken; anker juist, rang ja, 6 rondes, 7 toolaanroepen, 199k tokens, profiel centraal)
- 1. geldt_op → de tekst op de peildatum: **gemist**; tool niet aangeroepen
- 2. past_toe → een uitspraak van de Hoge Raad over de tekst van vóór de wijziging van juli 2010: **bereikt** (via tekst); tool aangeroepen
- 3. wetsgeschiedenis_van → de memorie van toelichting bij de wijziging van 2010: **bereikt** (via tekst); tool niet aangeroepen

**BK-19** (leemte, volledig; anker later, rang ja, 9 rondes, 15 toolaanroepen, 286k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via tekst); tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_juist**; tool aangeroepen

**BK-20** (leemte, volledig; anker juist, rang ja, 7 rondes, 16 toolaanroepen, 220k tokens, profiel centraal)
- 1. verwijst_naar → een regeling die naar het artikel verwijst (Wet op de zorgtoeslag art. 5 of Wet op het kindgebonden budget art. 5 naar art. 16; Uitvoeringsregeling Awir art. 9a naar art. 21, art. 8 en 1 naar art. 21a): **bereikt** (via id); tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat een van de artikelen noemt: **leemte_juist**; tool aangeroepen

