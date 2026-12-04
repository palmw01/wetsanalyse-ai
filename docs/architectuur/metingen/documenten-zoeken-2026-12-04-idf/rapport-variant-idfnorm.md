# Retrieval-eval eigen documenten (motor: postgres)

## Corpus: eigen

### Vorm: vraag

- **totaal** (32 vragen): recall@5 91%, recall@10 91%, MRR 0.73
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 0.726
- parafrase (8): recall@5 75%, recall@10 75%, MRR 0.494
- samenstelling (6): recall@5 83%, recall@10 83%, MRR 0.75
- nummer (6): recall@5 100%, recall@10 100%, MRR 0.917
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 0.867
- geen antwoord (treffers die toch terugkwamen): Z22 10, Z23 10, Z24 10, P12 10
- niet gevonden: Z07 (parafrase: 'Kan ik mijn belastingschuld in termijnen afbetalen?'), Z13 (samenstelling: 'Welke WOZ-waarde gebruikt de medewerker bij de controle?'), P09 (parafrase: 'Mag ik de kosten van een verhuizing voor mijn werk aftrekken?')

### Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 91%, recall@10 94%, MRR 0.796
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 0.905
- parafrase (8): recall@5 75%, recall@10 75%, MRR 0.379
- samenstelling (6): recall@5 83%, recall@10 100%, MRR 0.85
- nummer (6): recall@5 100%, recall@10 100%, MRR 1.0
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 1.0
- geen antwoord (treffers die toch terugkwamen): Z22 3, Z23 7, Z24 10, P12 1
- niet gevonden: Z07 (parafrase: 'afbetalen termijnen'), Z09 (parafrase: 'behandeltermijn uitstelverzoek')

## Corpus: kennisbank

### Vorm: vraag

- **totaal** (32 vragen): recall@5 88%, recall@10 97%, MRR 0.715
- letterlijk (3): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (3): recall@5 100%, recall@10 100%, MRR 0.667
- nummer (8): recall@5 88%, recall@10 100%, MRR 0.604
- tabelwaarde (2): recall@5 100%, recall@10 100%, MRR 1.0
- context (5): recall@5 80%, recall@10 100%, MRR 0.722
- verdringing (5): recall@5 60%, recall@10 80%, MRR 0.422
- zeldzaam (6): recall@5 100%, recall@10 100%, MRR 0.889
- geen antwoord (treffers die toch terugkwamen): K33 10, K34 10
- niet gevonden: K12 (verdringing: 'Kan ik een betalingsregeling digitaal aanvragen?')

### Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 88%, recall@10 94%, MRR 0.614
- letterlijk (3): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (3): recall@5 100%, recall@10 100%, MRR 0.611
- nummer (8): recall@5 88%, recall@10 100%, MRR 0.576
- tabelwaarde (2): recall@5 100%, recall@10 100%, MRR 0.6
- context (5): recall@5 100%, recall@10 100%, MRR 0.3
- verdringing (5): recall@5 40%, recall@10 60%, MRR 0.433
- zeldzaam (6): recall@5 100%, recall@10 100%, MRR 0.889
- geen antwoord (treffers die toch terugkwamen): K33 0, K34 10
- niet gevonden: K12 (verdringing: 'betalingsregeling digitaal aanvragen'), K14 (verdringing: 'termijn beslissing verzoek kwijtschelding')

