# Retrieval-eval eigen documenten (motor: postgres)

## Vorm: vraag

- **totaal** (32 vragen): recall@5 81%, recall@10 88%, MRR 0.678
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 0.738
- parafrase (8): recall@5 50%, recall@10 62%, MRR 0.393
- samenstelling (6): recall@5 83%, recall@10 83%, MRR 0.75
- nummer (6): recall@5 83%, recall@10 100%, MRR 0.854
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 0.75
- geen antwoord (treffers die toch terugkwamen): Z22 10, Z23 10, Z24 10, P12 10
- niet gevonden: Z07 (parafrase: 'Kan ik mijn belastingschuld in termijnen afbetalen?'), Z09 (parafrase: 'Hoe snel hoort de aanvrager iets na het indienen van een uitstelverzoek?'), Z10 (parafrase: 'Moet de onderneming na de schuldsanering kunnen voortbestaan?'), Z13 (samenstelling: 'Welke WOZ-waarde gebruikt de medewerker bij de controle?')

## Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 88%, recall@10 88%, MRR 0.773
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 0.893
- parafrase (8): recall@5 62%, recall@10 62%, MRR 0.438
- samenstelling (6): recall@5 83%, recall@10 83%, MRR 0.75
- nummer (6): recall@5 100%, recall@10 100%, MRR 1.0
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 0.9
- geen antwoord (treffers die toch terugkwamen): Z22 3, Z23 7, Z24 10, P12 1
- niet gevonden: Z07 (parafrase: 'afbetalen termijnen'), Z09 (parafrase: 'behandeltermijn uitstelverzoek'), Z10 (parafrase: 'onderneming voortbestaan'), Z13 (samenstelling: 'WOZ-waarde')

