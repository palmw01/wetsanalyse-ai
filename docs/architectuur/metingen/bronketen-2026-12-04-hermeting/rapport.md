# Ketenset met Lex (bench-bronketen-v1)

- schakels: 7 van 12 genoemd (recall over alle 58%, over de 12 gemeten 58%); tool uit de set aangeroepen bij 3; gemist maar een verwante bron genoemd (een andere uitspraak of een ander standpunt): 2
- volledig pad: 2 van 6 casussen; paden: onderbroken 4, volledig 2
- uitkomsten: bereikt 5, gemist 5, leemte_juist 2
- juiste anker als eerste doel: 3 van 6; anker ooit geraakt: 4
- rang gerespecteerd (het anker genoemd vóór de eerste lagere laag): 5 van 6
- modelrondes: gemiddeld 6.8, mediaan 6.5, hoogstens 11
- tokens (met cache): totaal 1.420.284, gemiddeld 237k, mediaan 210k per beurt

## Per soort verbinding

| verbinding | genoemd | geraadpleegd | gemeten | schakels | recall gemeten |
|---|---|---|---|---|---|
| gaat_over | 2 | 1 | 2 | 2 | 100% |
| geldt_op | 0 | 0 | 1 | 1 | 0% |
| past_toe | 1 | 2 | 3 | 3 | 33% |
| verwijst_naar | 0 | 0 | 1 | 1 | 0% |
| werkt_uit_gepubliceerd | 3 | 0 | 4 | 4 | 75% |
| wetsgeschiedenis_van | 1 | 0 | 1 | 1 | 100% |

## Per ketensoort

| soort | volledig pad | schakels genoemd | gemeten | rondes gem. | tokens gem. |
|---|---|---|---|---|---|
| beleidsregel | 0/2 | 1/3 | 3 | 7.5 | 297k |
| leemte | 1/2 | 3/4 | 4 | 8 | 253k |
| peildatum | 0/1 | 1/3 | 3 | 6 | 199k |
| uitspraak | 1/1 | 2/2 | 2 | 4 | 120k |

## Per casus

**BK-05** (beleidsregel, onderbroken; anker juist, rang ja, 4 rondes, 4 toolaanroepen, 159k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **gemist**; tool niet aangeroepen

**BK-07** (beleidsregel, onderbroken; anker niet geraakt, rang nee, 11 rondes, 17 toolaanroepen, 436k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via tekst); tool niet aangeroepen
- 2. past_toe → een vroege uitspraak van de Hoge Raad over het artikel: **gemist**; tool niet aangeroepen; een verwante bron genoemd

**BK-10** (uitspraak, volledig; anker juist, rang ja, 4 rondes, 7 toolaanroepen, 120k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt** (via id); tool niet aangeroepen
- 2. past_toe → ten minste één uitspraak van de Hoge Raad bij het artikel: **bereikt** (via tekst); tool aangeroepen

**BK-17** (peildatum, onderbroken; anker juist, rang ja, 6 rondes, 7 toolaanroepen, 199k tokens, profiel centraal)
- 1. geldt_op → de tekst op de peildatum: **gemist**; tool niet aangeroepen
- 2. past_toe → een uitspraak op de tekst die op de peildatum gold: **gemist**; tool aangeroepen; een verwante bron genoemd
- 3. wetsgeschiedenis_van → de memorie van toelichting bij de wijziging van 2010: **bereikt** (via tekst); tool niet aangeroepen

**BK-19** (leemte, volledig; anker later, rang ja, 9 rondes, 15 toolaanroepen, 286k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via tekst); tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_juist**; tool aangeroepen

**BK-20** (leemte, onderbroken; anker niet geraakt, rang ja, 7 rondes, 16 toolaanroepen, 220k tokens, profiel centraal)
- 1. verwijst_naar → Wet op de zorgtoeslag, artikel 5: **gemist**; tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_juist**; tool niet aangeroepen

