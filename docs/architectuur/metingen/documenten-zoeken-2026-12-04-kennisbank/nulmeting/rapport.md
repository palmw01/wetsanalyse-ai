# Retrieval-eval eigen documenten (motor: postgres)

## Corpus: eigen

### Vorm: vraag

- **totaal** (32 vragen): recall@5 81%, recall@10 88%, MRR 0.678
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 0.738
- parafrase (8): recall@5 50%, recall@10 62%, MRR 0.393
- samenstelling (6): recall@5 83%, recall@10 83%, MRR 0.75
- nummer (6): recall@5 83%, recall@10 100%, MRR 0.854
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 0.75
- geen antwoord (treffers die toch terugkwamen): Z22 10, Z23 10, Z24 10, P12 10
- niet gevonden: Z07 (parafrase: 'Kan ik mijn belastingschuld in termijnen afbetalen?'), Z09 (parafrase: 'Hoe snel hoort de aanvrager iets na het indienen van een uitstelverzoek?'), Z10 (parafrase: 'Moet de onderneming na de schuldsanering kunnen voortbestaan?'), Z13 (samenstelling: 'Welke WOZ-waarde gebruikt de medewerker bij de controle?')

### Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 88%, recall@10 88%, MRR 0.797
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (8): recall@5 62%, recall@10 62%, MRR 0.438
- samenstelling (6): recall@5 83%, recall@10 83%, MRR 0.75
- nummer (6): recall@5 100%, recall@10 100%, MRR 1.0
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 0.9
- geen antwoord (treffers die toch terugkwamen): Z22 3, Z23 7, Z24 10, P12 1
- niet gevonden: Z07 (parafrase: 'afbetalen termijnen'), Z09 (parafrase: 'behandeltermijn uitstelverzoek'), Z10 (parafrase: 'onderneming voortbestaan'), Z13 (samenstelling: 'WOZ-waarde')

## Corpus: kennisbank

### Vorm: vraag

- **totaal** (32 vragen): recall@5 66%, recall@10 72%, MRR 0.452
- letterlijk (3): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (3): recall@5 100%, recall@10 100%, MRR 0.483
- nummer (8): recall@5 62%, recall@10 75%, MRR 0.458
- tabelwaarde (2): recall@5 100%, recall@10 100%, MRR 0.417
- context (5): recall@5 20%, recall@10 20%, MRR 0.04
- verdringing (5): recall@5 60%, recall@10 60%, MRR 0.34
- zeldzaam (6): recall@5 67%, recall@10 83%, MRR 0.602
- geen antwoord (treffers die toch terugkwamen): K33 10, K34 10
- niet gevonden: K07 (context: 'Hoe lang heeft een ondernemer na de aanmaning om uitstel van betaling te vragen?'), K08 (context: 'Binnen welke termijn moet een particulier uitstel van betaling aanvragen?'), K09 (context: 'Hoe lang duurt het uitstel van betaling voor een ondernemer?'), K10 (context: 'Hoe snel moet een bestuurder betalingsonmacht melden?'), K12 (verdringing: 'Kan ik een betalingsregeling digitaal aanvragen?'), K13 (verdringing: 'Aan welke eisen moet een bankgarantie voldoen?'), K20 (nummer: 'Welk percentage invorderingsrente noemt CIR-2026-03 voor het tweede halfjaar?'), K21 (nummer: 'Hoe lang duurt het uitstel volgens BR-UV-2026-01?'), K26 (zeldzaam: 'Wat staat er op het exploot?')

### Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 59%, recall@10 69%, MRR 0.467
- letterlijk (3): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (3): recall@5 67%, recall@10 100%, MRR 0.208
- nummer (8): recall@5 62%, recall@10 75%, MRR 0.438
- tabelwaarde (2): recall@5 50%, recall@10 50%, MRR 0.5
- context (5): recall@5 20%, recall@10 20%, MRR 0.04
- verdringing (5): recall@5 20%, recall@10 40%, MRR 0.222
- zeldzaam (6): recall@5 100%, recall@10 100%, MRR 0.917
- geen antwoord (treffers die toch terugkwamen): K33 0, K34 10
- niet gevonden: K07 (context: 'termijn verzoek uitstel ondernemer'), K08 (context: 'termijn verzoek uitstel particulier'), K09 (context: 'duur uitstel ondernemer'), K11 (context: 'invordering overlijden wachttijd'), K12 (verdringing: 'betalingsregeling digitaal aanvragen'), K13 (verdringing: 'eisen bankgarantie'), K14 (verdringing: 'termijn beslissing verzoek kwijtschelding'), K20 (nummer: 'CIR-2026-03 percentage'), K21 (nummer: 'BR-UV-2026-01 duur'), K31 (tabelwaarde: 'kosten aanmaning')

