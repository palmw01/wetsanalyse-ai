# Retrieval-eval eigen documenten (motor: postgres)

## Vorm: vraag

- **totaal** (21 vragen): recall@5 10%, recall@10 10%, MRR 0.095
- letterlijk (5): recall@5 0%, recall@10 0%, MRR 0.0
- parafrase (5): recall@5 0%, recall@10 0%, MRR 0.0
- samenstelling (4): recall@5 50%, recall@10 50%, MRR 0.5
- nummer (4): recall@5 0%, recall@10 0%, MRR 0.0
- tabelwaarde (3): recall@5 0%, recall@10 0%, MRR 0.0
- geen antwoord (treffers die toch terugkwamen): Z22 0, Z23 0, Z24 0
- niet gevonden: Z01 (letterlijk: 'Wanneer moet het verzoek om uitstel worden ingediend?'), Z02 (letterlijk: 'Wanneer vraagt de medewerker zekerheid?'), Z03 (letterlijk: 'Wat gebeurt er als de belastingschuldige zich niet aan de voorwaarden houdt?'), Z04 (letterlijk: 'Binnen welke termijn beslist de ontvanger over kwijtschelding?'), Z05 (letterlijk: 'Hoe lang duurt een betalingsregeling?'), Z06 (parafrase: 'Hoe lang heb ik om bezwaar te maken tegen de beslissing op mijn uitstelverzoek?'), Z07 (parafrase: 'Kan ik mijn belastingschuld in termijnen afbetalen?'), Z08 (parafrase: 'Moeten alle crediteuren instemmen voordat een bedrijf kwijtschelding krijgt?'), Z09 (parafrase: 'Hoe snel hoort de aanvrager iets na het indienen van een uitstelverzoek?'), Z10 (parafrase: 'Moet de onderneming na de schuldsanering kunnen voortbestaan?'), Z11 (samenstelling: 'Is er invorderingsrente verschuldigd over de periode van uitstel?'), Z13 (samenstelling: 'Welke WOZ-waarde gebruikt de medewerker bij de controle?'), Z15 (nummer: 'Wat moet de aanvrager invullen bij vraag 25a?'), Z16 (nummer: 'Wat staat er in paragraaf 9.2 van de memo?'), Z17 (nummer: 'Op welk artikel van de Invorderingswet 1990 steunt de memo?'), Z18 (nummer: 'Vanaf welk bedrag is zekerheid nodig, EUR 20.000?'), Z19 (tabelwaarde: 'Voor welk tijdvak gold een rentepercentage van 3,29%?'), Z20 (tabelwaarde: 'Welk rentepercentage geldt vanaf 1 januari 2026?'), Z21 (tabelwaarde: 'Tot welk bedrag vraagt een betalingsregeling geen zekerheid?')

## Vorm: zoekwoorden

- **totaal** (21 vragen): recall@5 67%, recall@10 67%, MRR 0.667
- letterlijk (5): recall@5 80%, recall@10 80%, MRR 0.8
- parafrase (5): recall@5 20%, recall@10 20%, MRR 0.2
- samenstelling (4): recall@5 75%, recall@10 75%, MRR 0.75
- nummer (4): recall@5 100%, recall@10 100%, MRR 1.0
- tabelwaarde (3): recall@5 67%, recall@10 67%, MRR 0.667
- geen antwoord (treffers die toch terugkwamen): Z22 0, Z23 0, Z24 0
- niet gevonden: Z05 (letterlijk: 'betalingsregeling duur'), Z07 (parafrase: 'afbetalen termijnen'), Z08 (parafrase: 'crediteuren instemmen bedrijf'), Z09 (parafrase: 'behandeltermijn uitstelverzoek'), Z10 (parafrase: 'onderneming voortbestaan'), Z11 (samenstelling: 'invorderingsrente uitstel'), Z20 (tabelwaarde: 'rentepercentage 2026')

