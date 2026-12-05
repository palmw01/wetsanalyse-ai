# Ketenset zonder model (bench-bronketen-v2)

- schakels: 35 van 39 goed (recall over alle 90%, over de 35 gemeten 100%)
- volledig pad: 16 van 20 casussen; paden: niet_volledig_gemeten 4, volledig 16
- uitkomsten: bereikt 33, leemte_juist 2, niet_gemeten 4
- goed op de eerste pagina: 29 van 35 gemeten; pas later: BK-02.2 (p. 4), BK-05.1 (p. 6), BK-08.1 (p. 3), BK-10.1 (p. 6), BK-12.1 (p. 2), BK-13.2 (p. 6)
- aanroepen per pad tot de laatste schakel (pagina's meegeteld, zonder model): 3.0

## Per soort verbinding

| verbinding | goed | op p. 1 | gemeten | schakels | recall gemeten |
|---|---|---|---|---|---|
| berust_op | 7 | 7 | 7 | 7 | 100% |
| gaat_over | 5 | 5 | 5 | 5 | 100% |
| geldt_op | 4 | 4 | 4 | 4 | 100% |
| gewijzigd_door | 2 | 2 | 2 | 2 | 100% |
| noemt | 0 | 0 | 0 | 4 | – |
| past_toe | 5 | 4 | 5 | 5 | 100% |
| verwijst_naar | 2 | 1 | 2 | 2 | 100% |
| werkt_uit_gepubliceerd | 8 | 4 | 8 | 8 | 100% |
| wetsgeschiedenis_van | 2 | 2 | 2 | 2 | 100% |

## Per ketensoort

| soort | volledig pad | schakels goed | gemeten | recall gemeten |
|---|---|---|---|---|
| beleidsregel | 3/3 | 5/5 | 5 | 100% |
| delegatie | 4/4 | 8/8 | 8 | 100% |
| kennisbank | 0/2 | 2/4 | 2 | 100% |
| leemte | 2/2 | 4/4 | 4 | 100% |
| peildatum | 2/2 | 5/5 | 5 | 100% |
| standpunt | 2/2 | 3/3 | 3 | 100% |
| uitspraak | 3/3 | 4/4 | 4 | 100% |
| vervallen | 0/2 | 4/6 | 4 | 100% |

## Per casus

**BK-01** (delegatie, volledig, 2 aanroepen nodig)
- 1. berust_op → Uitvoeringsbesluit loonbelasting 1965: **bereikt**, pagina 1
- 2. berust_op → Uitvoeringsregeling loonbelasting 2011, op artikelen van het besluit: **bereikt**, pagina 1

**BK-02** (delegatie, volledig, 5 aanroepen nodig)
- 1. berust_op → Uitvoeringsbesluit Invorderingswet 1990: **bereikt**, pagina 1
- 2. verwijst_naar → het artikel van het besluit dat naar artikel 25 verwijst: **bereikt**, pagina 4

**BK-03** (delegatie, volledig, 2 aanroepen nodig)
- 1. berust_op → Uitvoeringsbesluit Awir: **bereikt**, pagina 1
- 2. berust_op → Uitvoeringsregeling Awir: **bereikt**, pagina 1

**BK-04** (delegatie, volledig, 2 aanroepen nodig)
- 1. berust_op → Uitvoeringsregeling AWR 1994: **bereikt**, pagina 1
- 2. berust_op → Wet op de loonbelasting 1964, als tweede grondslag: **bereikt**, pagina 1

**BK-05** (beleidsregel, volledig, 6 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt**, pagina 6

**BK-06** (beleidsregel, volledig, 2 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 36: **bereikt**, pagina 1
- 2. gaat_over → standpunt van de kennisgroep Invordering: **bereikt**, pagina 1

**BK-07** (beleidsregel, volledig, 2 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt**, pagina 1
- 2. past_toe → een uitspraak van de Hoge Raad over het artikel: **bereikt**, pagina 1

**BK-08** (uitspraak, volledig, 3 aanroepen nodig)
- 1. past_toe → een uitspraak op een eerdere tekst van het artikel: **bereikt**, pagina 3

**BK-09** (uitspraak, volledig, 1 aanroepen nodig)
- 1. past_toe → een vroege uitspraak die de leidraad noemt: **bereikt**, pagina 1

**BK-10** (uitspraak, volledig, 7 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt**, pagina 6
- 2. past_toe → ten minste één uitspraak van de Hoge Raad bij het artikel: **bereikt**, pagina 1

**BK-11** (standpunt, volledig, 1 aanroepen nodig)
- 1. gaat_over → een standpunt van de kennisgroep Invordering: **bereikt**, pagina 1

**BK-12** (standpunt, volledig, 3 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 9: **bereikt**, pagina 2
- 2. gaat_over → standpunt van de kennisgroep Invordering: **bereikt**, pagina 1

**BK-13** (kennisbank, niet_volledig_gemeten, 7 aanroepen nodig)
- 1. noemt → de passage die het artikel noemt: **niet_gemeten** – documenten_uit
- 2. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt**, pagina 6

**BK-14** (kennisbank, niet_volledig_gemeten, 2 aanroepen nodig)
- 1. noemt → het blok dat het artikel noemt: **niet_gemeten** – documenten_uit
- 2. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt**, pagina 1

**BK-15** (vervallen, niet_volledig_gemeten, 3 aanroepen nodig)
- 1. noemt → de verwijzing in de notitie: **niet_gemeten** – documenten_uit
- 2. gewijzigd_door → de bekendmaking waarmee het artikel verviel: **bereikt**, pagina 1
- 3. geldt_op → de tekst zoals die gold in juni 2023: **bereikt**, pagina 1

**BK-16** (vervallen, niet_volledig_gemeten, 3 aanroepen nodig)
- 1. noemt → de verwijzing in de handleiding: **niet_gemeten** – documenten_uit
- 2. gewijzigd_door → de bekendmaking waarmee het artikel verviel: **bereikt**, pagina 1
- 3. wetsgeschiedenis_van → een kamerstuk uit het dossier van de wet die het artikel liet vervallen: **bereikt**, pagina 1

**BK-17** (peildatum, volledig, 4 aanroepen nodig)
- 1. geldt_op → de tekst op de peildatum: **bereikt**, pagina 1
- 2. past_toe → een uitspraak van de Hoge Raad over de tekst van vóór de wijziging van juli 2010: **bereikt**, pagina 1
- 3. wetsgeschiedenis_van → de memorie van toelichting bij de wijziging van 2010: **bereikt**, pagina 1

**BK-18** (peildatum, volledig, 2 aanroepen nodig)
- 1. geldt_op → de wettekst op de peildatum: **bereikt**, pagina 1
- 2. geldt_op → de leidraad op dezelfde peildatum: **bereikt**, pagina 1

**BK-19** (leemte, volledig, 2 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt**, pagina 1
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_juist**

**BK-20** (leemte, volledig, 2 aanroepen nodig)
- 1. verwijst_naar → een regeling die naar het artikel verwijst (Wet op de zorgtoeslag art. 5 of Wet op het kindgebonden budget art. 5 naar art. 16; Uitvoeringsregeling Awir art. 9a naar art. 21, art. 8 en 1 naar art. 21a): **bereikt**, pagina 1
- 2. gaat_over → geen gepubliceerd standpunt dat een van de artikelen noemt: **leemte_juist**

