# Ketenset zonder model (bench-bronketen-v1)

- schakels: 26 van 39 goed (recall over alle 67%, over de 35 gemeten 74%)
- volledig pad: 8 van 20 casussen; paden: niet_volledig_gemeten 4, onderbroken 8, volledig 8
- uitkomsten: bereikt 26, gemist 7, leemte_gemist 2, niet_gemeten 4
- goed op de eerste pagina: 26 van 35 gemeten; pas later: geen
- aanroepen per pad tot de laatste schakel (pagina's meegeteld, zonder model): 2.0

## Per soort verbinding

| verbinding | goed | op p. 1 | gemeten | schakels | recall gemeten |
|---|---|---|---|---|---|
| berust_op | 6 | 6 | 7 | 7 | 86% |
| gaat_over | 2 | 2 | 5 | 5 | 40% |
| geldt_op | 4 | 4 | 4 | 4 | 100% |
| gewijzigd_door | 2 | 2 | 2 | 2 | 100% |
| noemt | 0 | 0 | 0 | 4 | – |
| past_toe | 1 | 1 | 5 | 5 | 20% |
| verwijst_naar | 1 | 1 | 2 | 2 | 50% |
| werkt_uit_gepubliceerd | 8 | 8 | 8 | 8 | 100% |
| wetsgeschiedenis_van | 2 | 2 | 2 | 2 | 100% |

## Per ketensoort

| soort | volledig pad | schakels goed | gemeten | recall gemeten |
|---|---|---|---|---|
| beleidsregel | 2/3 | 4/5 | 5 | 80% |
| delegatie | 3/4 | 6/8 | 8 | 75% |
| kennisbank | 0/2 | 2/4 | 2 | 100% |
| leemte | 0/2 | 2/4 | 4 | 50% |
| peildatum | 1/2 | 4/5 | 5 | 80% |
| standpunt | 1/2 | 2/3 | 3 | 67% |
| uitspraak | 1/3 | 2/4 | 4 | 50% |
| vervallen | 0/2 | 4/6 | 4 | 100% |

## Per casus

**BK-01** (delegatie, volledig, 2 aanroepen nodig)
- 1. berust_op → Uitvoeringsbesluit loonbelasting 1965: **bereikt**, pagina 1
- 2. berust_op → Uitvoeringsregeling loonbelasting 2011, op artikelen van het besluit: **bereikt**, pagina 1

**BK-02** (delegatie, onderbroken, 2 aanroepen nodig)
- 1. berust_op → Uitvoeringsbesluit Invorderingswet 1990: **gemist**
- 2. verwijst_naar → het artikel van het besluit dat naar artikel 25 verwijst: **gemist**

**BK-03** (delegatie, volledig, 2 aanroepen nodig)
- 1. berust_op → Uitvoeringsbesluit Awir: **bereikt**, pagina 1
- 2. berust_op → Uitvoeringsregeling Awir: **bereikt**, pagina 1

**BK-04** (delegatie, volledig, 2 aanroepen nodig)
- 1. berust_op → Uitvoeringsregeling AWR 1994: **bereikt**, pagina 1
- 2. berust_op → Wet op de loonbelasting 1964, als tweede grondslag: **bereikt**, pagina 1

**BK-05** (beleidsregel, volledig, 1 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt**, pagina 1

**BK-06** (beleidsregel, volledig, 2 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 36: **bereikt**, pagina 1
- 2. gaat_over → standpunt van de kennisgroep Invordering: **bereikt**, pagina 1

**BK-07** (beleidsregel, onderbroken, 2 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt**, pagina 1
- 2. past_toe → een vroege uitspraak van de Hoge Raad over het artikel: **gemist**

**BK-08** (uitspraak, onderbroken, 1 aanroepen nodig)
- 1. past_toe → een uitspraak op een eerdere tekst van het artikel: **gemist**

**BK-09** (uitspraak, onderbroken, 1 aanroepen nodig)
- 1. past_toe → een vroege uitspraak die de leidraad noemt: **gemist**

**BK-10** (uitspraak, volledig, 2 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt**, pagina 1
- 2. past_toe → ten minste één uitspraak van de Hoge Raad bij het artikel: **bereikt**, pagina 1

**BK-11** (standpunt, onderbroken, 1 aanroepen nodig)
- 1. gaat_over → een standpunt van de kennisgroep Invordering: **gemist**

**BK-12** (standpunt, volledig, 2 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 9: **bereikt**, pagina 1
- 2. gaat_over → standpunt van de kennisgroep Invordering: **bereikt**, pagina 1

**BK-13** (kennisbank, niet_volledig_gemeten, 2 aanroepen nodig)
- 1. noemt → de passage die het artikel noemt: **niet_gemeten** – documenten_uit
- 2. werkt_uit_gepubliceerd → Leidraad Invordering 2008, artikel 25: **bereikt**, pagina 1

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

**BK-17** (peildatum, onderbroken, 4 aanroepen nodig)
- 1. geldt_op → de tekst op de peildatum: **bereikt**, pagina 1
- 2. past_toe → een uitspraak op de tekst die op de peildatum gold: **gemist**
- 3. wetsgeschiedenis_van → de memorie van toelichting bij de wijziging van 2010: **bereikt**, pagina 1

**BK-18** (peildatum, volledig, 2 aanroepen nodig)
- 1. geldt_op → de wettekst op de peildatum: **bereikt**, pagina 1
- 2. geldt_op → de leidraad op dezelfde peildatum: **bereikt**, pagina 1

**BK-19** (leemte, onderbroken, 2 aanroepen nodig)
- 1. werkt_uit_gepubliceerd → Besluit Bestuurlijke Boeten Belastingdienst: **bereikt**, pagina 1
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_gemist**

**BK-20** (leemte, onderbroken, 2 aanroepen nodig)
- 1. verwijst_naar → Wet op de zorgtoeslag, artikel 5: **bereikt**, pagina 1
- 2. gaat_over → geen gepubliceerd standpunt dat het artikel noemt: **leemte_gemist**

