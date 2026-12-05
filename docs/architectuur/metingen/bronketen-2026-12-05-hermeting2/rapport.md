# Ketenset met Lex (bench-bronketen-v2)

- schakels: 6 van 8 genoemd (recall over alle 75%, over de 8 gemeten 75%); tool uit de set aangeroepen bij 4; gemist maar een verwante bron genoemd (een andere uitspraak of een ander standpunt): 0
- volledig pad: 2 van 4 casussen; paden: onderbroken 2, volledig 2
- uitkomsten: bereikt 6, gemist 2
- juiste anker als eerste doel: 3 van 4; anker ooit geraakt: 3
- rang gerespecteerd (het anker genoemd vóór de eerste lagere laag): 4 van 4
- modelrondes: gemiddeld 8.2, mediaan 7.5, hoogstens 12
- tokens (met cache): totaal 1.301.330, gemiddeld 325k, mediaan 330k per beurt

## Per soort verbinding

| verbinding | genoemd | geraadpleegd | gemeten | schakels | recall gemeten |
|---|---|---|---|---|---|
| geldt_op | 1 | 1 | 1 | 1 | 100% |
| past_toe | 2 | 2 | 3 | 3 | 67% |
| werkt_uit_gepubliceerd | 3 | 0 | 3 | 3 | 100% |
| wetsgeschiedenis_van | 0 | 1 | 1 | 1 | 0% |

## Per ketensoort

| soort | volledig pad | schakels genoemd | gemeten | rondes gem. | tokens gem. |
|---|---|---|---|---|---|
| beleidsregel | 1/2 | 2/3 | 3 | 9 | 347k |
| peildatum | 0/1 | 2/3 | 3 | 9 | 418k |
| uitspraak | 1/1 | 2/2 | 2 | 6 | 189k |

## Per casus

**BK-05** (beleidsregel, volledig; anker juist, rang ja, 6 rondes, 8 toolaanroepen, 243k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt** (via id); tool niet aangeroepen

**BK-07** (beleidsregel, onderbroken; anker niet geraakt, rang ja, 12 rondes, 19 toolaanroepen, 451k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via id); tool niet aangeroepen
- 2. past_toe → een uitspraak van de Hoge Raad over het artikel: **gemist**; tool niet aangeroepen

**BK-10** (uitspraak, volledig; anker juist, rang ja, 6 rondes, 6 toolaanroepen, 189k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt** (via id); tool niet aangeroepen
- 2. past_toe → ten minste één uitspraak van de Hoge Raad bij het artikel: **bereikt** (via tekst); tool aangeroepen

**BK-17** (peildatum, onderbroken; anker juist, rang ja, 9 rondes, 20 toolaanroepen, 418k tokens, profiel centraal)
- 1. geldt_op → de tekst op de peildatum: **bereikt** (via tekst); tool aangeroepen
- 2. past_toe → een uitspraak van de Hoge Raad over de tekst van vóór de wijziging van juli 2010: **bereikt** (via tekst); tool aangeroepen
- 3. wetsgeschiedenis_van → de memorie van toelichting bij de wijziging van 2010: **gemist**; tool aangeroepen

