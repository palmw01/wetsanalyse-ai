# Retrieval-eval eigen documenten (motor: postgres)

## Corpus: eigen

### Vorm: vraag

- **totaal** (32 vragen): recall@5 88%, recall@10 94%, MRR 0.747
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 0.821
- parafrase (8): recall@5 62%, recall@10 88%, MRR 0.499
- samenstelling (6): recall@5 83%, recall@10 83%, MRR 0.722
- nummer (6): recall@5 100%, recall@10 100%, MRR 0.917
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 0.867
- geen antwoord (treffers die toch terugkwamen): Z22 10, Z23 10, Z24 10, P12 10
- niet gevonden: Z07 (parafrase: 'Kan ik mijn belastingschuld in termijnen afbetalen?'), Z13 (samenstelling: 'Welke WOZ-waarde gebruikt de medewerker bij de controle?')

### Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 91%, recall@10 94%, MRR 0.822
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (8): recall@5 75%, recall@10 75%, MRR 0.4
- samenstelling (6): recall@5 83%, recall@10 100%, MRR 0.85
- nummer (6): recall@5 100%, recall@10 100%, MRR 1.0
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 1.0
- geen antwoord (treffers die toch terugkwamen): Z22 3, Z23 7, Z24 10, P12 1
- niet gevonden: Z07 (parafrase: 'afbetalen termijnen'), Z09 (parafrase: 'behandeltermijn uitstelverzoek')

## Corpus: kennisbank

### Vorm: vraag

- **totaal** (32 vragen): recall@5 91%, recall@10 97%, MRR 0.701
- letterlijk (3): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (3): recall@5 100%, recall@10 100%, MRR 1.0
- nummer (8): recall@5 100%, recall@10 100%, MRR 0.608
- tabelwaarde (2): recall@5 100%, recall@10 100%, MRR 0.75
- context (5): recall@5 80%, recall@10 100%, MRR 0.556
- verdringing (5): recall@5 60%, recall@10 80%, MRR 0.522
- zeldzaam (6): recall@5 100%, recall@10 100%, MRR 0.778
- geen antwoord (treffers die toch terugkwamen): K33 10, K34 10
- niet gevonden: K12 (verdringing: 'Kan ik een betalingsregeling digitaal aanvragen?')

### Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 84%, recall@10 91%, MRR 0.628
- letterlijk (3): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (3): recall@5 100%, recall@10 100%, MRR 0.833
- nummer (8): recall@5 88%, recall@10 100%, MRR 0.576
- tabelwaarde (2): recall@5 50%, recall@10 50%, MRR 0.5
- context (5): recall@5 100%, recall@10 100%, MRR 0.3
- verdringing (5): recall@5 40%, recall@10 60%, MRR 0.433
- zeldzaam (6): recall@5 100%, recall@10 100%, MRR 0.889
- geen antwoord (treffers die toch terugkwamen): K33 0, K34 10
- niet gevonden: K12 (verdringing: 'betalingsregeling digitaal aanvragen'), K14 (verdringing: 'termijn beslissing verzoek kwijtschelding'), K31 (tabelwaarde: 'kosten aanmaning')

