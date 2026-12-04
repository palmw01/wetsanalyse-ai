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

- **totaal** (32 vragen): recall@5 88%, recall@10 91%, MRR 0.674
- letterlijk (3): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (3): recall@5 100%, recall@10 100%, MRR 0.467
- nummer (8): recall@5 100%, recall@10 100%, MRR 0.817
- tabelwaarde (2): recall@5 100%, recall@10 100%, MRR 0.417
- context (5): recall@5 80%, recall@10 100%, MRR 0.595
- verdringing (5): recall@5 60%, recall@10 60%, MRR 0.367
- zeldzaam (6): recall@5 83%, recall@10 83%, MRR 0.833
- geen antwoord (treffers die toch terugkwamen): K33 10, K34 10
- niet gevonden: K12 (verdringing: 'Kan ik een betalingsregeling digitaal aanvragen?'), K13 (verdringing: 'Aan welke eisen moet een bankgarantie voldoen?'), K26 (zeldzaam: 'Wat staat er op het exploot?')

### Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 84%, recall@10 91%, MRR 0.676
- letterlijk (3): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (3): recall@5 100%, recall@10 100%, MRR 0.244
- nummer (8): recall@5 88%, recall@10 100%, MRR 0.737
- tabelwaarde (2): recall@5 50%, recall@10 50%, MRR 0.5
- context (5): recall@5 100%, recall@10 100%, MRR 0.733
- verdringing (5): recall@5 40%, recall@10 60%, MRR 0.265
- zeldzaam (6): recall@5 100%, recall@10 100%, MRR 1.0
- geen antwoord (treffers die toch terugkwamen): K33 0, K34 10
- niet gevonden: K12 (verdringing: 'betalingsregeling digitaal aanvragen'), K14 (verdringing: 'termijn beslissing verzoek kwijtschelding'), K31 (tabelwaarde: 'kosten aanmaning')

