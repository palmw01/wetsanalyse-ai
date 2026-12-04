# Ketenset met Lex (bench-bronketen-v1)

- schakels: 2 van 4 genoemd (recall over alle 50%, over de 4 gemeten 50%); tool uit de set aangeroepen bij 1; gemist maar een verwante bron genoemd (een andere uitspraak of een ander standpunt): 0
- volledig pad: 0 van 2 casussen; paden: onderbroken 2
- uitkomsten: bereikt 1, gemist 1, leemte_gemist 1, leemte_juist 1
- juiste anker als eerste doel: 0 van 2; anker ooit geraakt: 1
- rang gerespecteerd (het anker genoemd vóór de eerste lagere laag): 2 van 2
- modelrondes: gemiddeld 10, mediaan 10.0, hoogstens 11
- tokens (met cache): totaal 589.664, gemiddeld 295k, mediaan 295k per beurt

## Per soort verbinding

| verbinding | genoemd | geraadpleegd | gemeten | schakels | recall gemeten |
|---|---|---|---|---|---|
| gaat_over | 1 | 1 | 2 | 2 | 50% |
| verwijst_naar | 0 | 0 | 1 | 1 | 0% |
| werkt_uit_gepubliceerd | 1 | 0 | 1 | 1 | 100% |

## Per ketensoort

| soort | volledig pad | schakels genoemd | gemeten | rondes gem. | tokens gem. |
|---|---|---|---|---|---|
| leemte | 0/2 | 2/4 | 4 | 10 | 295k |

## Per casus

**BK-19** (leemte, onderbroken; anker later, rang ja, 11 rondes, 14 toolaanroepen, 331k tokens, profiel centraal)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt** (via tekst); tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_gemist**; tool aangeroepen

**BK-20** (leemte, onderbroken; anker niet geraakt, rang ja, 9 rondes, 18 toolaanroepen, 259k tokens, profiel centraal)
- 1. verwijst_naar → Wet op de zorgtoeslag, artikel 5: **gemist**; tool niet aangeroepen
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_juist**; tool niet aangeroepen

