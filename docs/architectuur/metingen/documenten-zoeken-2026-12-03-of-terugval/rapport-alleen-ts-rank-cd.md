# Retrieval-eval eigen documenten (motor: postgres)

## Vorm: vraag

- **totaal** (32 vragen): recall@5 69%, recall@10 81%, MRR 0.532
- letterlijk (7): recall@5 86%, recall@10 100%, MRR 0.58
- parafrase (8): recall@5 50%, recall@10 62%, MRR 0.453
- samenstelling (6): recall@5 83%, recall@10 83%, MRR 0.639
- nummer (6): recall@5 67%, recall@10 83%, MRR 0.471
- tabelwaarde (5): recall@5 60%, recall@10 80%, MRR 0.533
- geen antwoord (treffers die toch terugkwamen): Z22 10, Z23 10, Z24 10, P12 10
- niet gevonden: Z07 (parafrase: 'Kan ik mijn belastingschuld in termijnen afbetalen?'), Z09 (parafrase: 'Hoe snel hoort de aanvrager iets na het indienen van een uitstelverzoek?'), Z10 (parafrase: 'Moet de onderneming na de schuldsanering kunnen voortbestaan?'), Z13 (samenstelling: 'Welke WOZ-waarde gebruikt de medewerker bij de controle?'), Z18 (nummer: 'Vanaf welk bedrag is zekerheid nodig, EUR 20.000?'), Z21 (tabelwaarde: 'Tot welk bedrag vraagt een betalingsregeling geen zekerheid?')

## Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 88%, recall@10 88%, MRR 0.76
- letterlijk (7): recall@5 100%, recall@10 100%, MRR 1.0
- parafrase (8): recall@5 62%, recall@10 62%, MRR 0.417
- samenstelling (6): recall@5 83%, recall@10 83%, MRR 0.583
- nummer (6): recall@5 100%, recall@10 100%, MRR 1.0
- tabelwaarde (5): recall@5 100%, recall@10 100%, MRR 0.9
- geen antwoord (treffers die toch terugkwamen): Z22 3, Z23 7, Z24 10, P12 1
- niet gevonden: Z07 (parafrase: 'afbetalen termijnen'), Z09 (parafrase: 'behandeltermijn uitstelverzoek'), Z10 (parafrase: 'onderneming voortbestaan'), Z13 (samenstelling: 'WOZ-waarde')

