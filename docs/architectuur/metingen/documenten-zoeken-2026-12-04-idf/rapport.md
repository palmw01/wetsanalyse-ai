# Retrieval-eval eigen documenten (motor: postgres)

## Corpus: eigen

### Vorm: vraag

- **totaal** (32 vragen): recall@5 88%, recall@10 88%, MRR 0.712
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 0.714
- parafrase (8): recall@5 62%, recall@10 62%, MRR 0.463
- samenstelling (6): recall@5 83%, recall@10 83%, MRR 0.833
- nummer (6): recall@5 100%, recall@10 100%, MRR 0.875
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 0.767
- geen antwoord (treffers die toch terugkwamen): Z22 10, Z23 10, Z24 10, P12 10
- niet gevonden: Z07 (parafrase: 'Kan ik mijn belastingschuld in termijnen afbetalen?'), Z10 (parafrase: 'Moet de onderneming na de schuldsanering kunnen voortbestaan?'), Z13 (samenstelling: 'Welke WOZ-waarde gebruikt de medewerker bij de controle?'), P09 (parafrase: 'Mag ik de kosten van een verhuizing voor mijn werk aftrekken?')

### Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 88%, recall@10 88%, MRR 0.756
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 0.886
- parafrase (8): recall@5 62%, recall@10 62%, MRR 0.375
- samenstelling (6): recall@5 83%, recall@10 83%, MRR 0.75
- nummer (6): recall@5 100%, recall@10 100%, MRR 1.0
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 0.9
- geen antwoord (treffers die toch terugkwamen): Z22 3, Z23 7, Z24 10, P12 1
- niet gevonden: Z07 (parafrase: 'afbetalen termijnen'), Z09 (parafrase: 'behandeltermijn uitstelverzoek'), Z10 (parafrase: 'onderneming voortbestaan'), Z13 (samenstelling: 'WOZ-waarde')

## Corpus: kennisbank

### Vorm: vraag

- **totaal** (32 vragen): recall@5 91%, recall@10 97%, MRR 0.771
- letterlijk (3): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (3): recall@5 100%, recall@10 100%, MRR 0.467
- nummer (8): recall@5 88%, recall@10 100%, MRR 0.802
- tabelwaarde (2): recall@5 100%, recall@10 100%, MRR 1.0
- context (5): recall@5 80%, recall@10 100%, MRR 0.729
- verdringing (5): recall@5 80%, recall@10 80%, MRR 0.44
- zeldzaam (6): recall@5 100%, recall@10 100%, MRR 1.0
- geen antwoord (treffers die toch terugkwamen): K33 10, K34 10
- niet gevonden: K12 (verdringing: 'Kan ik een betalingsregeling digitaal aanvragen?')

### Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 84%, recall@10 94%, MRR 0.688
- letterlijk (3): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (3): recall@5 67%, recall@10 100%, MRR 0.192
- nummer (8): recall@5 88%, recall@10 100%, MRR 0.737
- tabelwaarde (2): recall@5 100%, recall@10 100%, MRR 0.625
- context (5): recall@5 100%, recall@10 100%, MRR 0.733
- verdringing (5): recall@5 40%, recall@10 60%, MRR 0.325
- zeldzaam (6): recall@5 100%, recall@10 100%, MRR 1.0
- geen antwoord (treffers die toch terugkwamen): K33 0, K34 10
- niet gevonden: K12 (verdringing: 'betalingsregeling digitaal aanvragen'), K14 (verdringing: 'termijn beslissing verzoek kwijtschelding')

