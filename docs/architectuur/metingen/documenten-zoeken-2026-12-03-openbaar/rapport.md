# Retrieval-eval eigen documenten (motor: postgres)

## Vorm: vraag

- **totaal** (32 vragen): recall@5 16%, recall@10 16%, MRR 0.156
- letterlijk (7): recall@5 0%, recall@10 0%, MRR 0.0
- parafrase (8): recall@5 0%, recall@10 0%, MRR 0.0
- samenstelling (6): recall@5 33%, recall@10 33%, MRR 0.333
- nummer (6): recall@5 17%, recall@10 17%, MRR 0.167
- tabelwaarde (5): recall@5 40%, recall@10 40%, MRR 0.4
- geen antwoord (treffers die toch terugkwamen): Z22 0, Z23 0, Z24 0, P12 0
- niet gevonden: Z01 (letterlijk: 'Wanneer moet het verzoek om uitstel worden ingediend?'), Z02 (letterlijk: 'Wanneer vraagt de medewerker zekerheid?'), Z03 (letterlijk: 'Wat gebeurt er als de belastingschuldige zich niet aan de voorwaarden houdt?'), Z04 (letterlijk: 'Binnen welke termijn beslist de ontvanger over kwijtschelding?'), Z05 (letterlijk: 'Hoe lang duurt een betalingsregeling?'), Z06 (parafrase: 'Hoe lang heb ik om bezwaar te maken tegen de beslissing op mijn uitstelverzoek?'), Z07 (parafrase: 'Kan ik mijn belastingschuld in termijnen afbetalen?'), Z08 (parafrase: 'Moeten alle crediteuren instemmen voordat een bedrijf kwijtschelding krijgt?'), Z09 (parafrase: 'Hoe snel hoort de aanvrager iets na het indienen van een uitstelverzoek?'), Z10 (parafrase: 'Moet de onderneming na de schuldsanering kunnen voortbestaan?'), Z11 (samenstelling: 'Is er invorderingsrente verschuldigd over de periode van uitstel?'), Z13 (samenstelling: 'Welke WOZ-waarde gebruikt de medewerker bij de controle?'), Z15 (nummer: 'Wat moet de aanvrager invullen bij vraag 25a?'), Z16 (nummer: 'Wat staat er in paragraaf 9.2 van de memo?'), Z17 (nummer: 'Op welk artikel van de Invorderingswet 1990 steunt de memo?'), Z18 (nummer: 'Vanaf welk bedrag is zekerheid nodig, EUR 20.000?'), Z19 (tabelwaarde: 'Voor welk tijdvak gold een rentepercentage van 3,29%?'), Z20 (tabelwaarde: 'Welk rentepercentage geldt vanaf 1 januari 2026?'), Z21 (tabelwaarde: 'Tot welk bedrag vraagt een betalingsregeling geen zekerheid?'), P01 (letterlijk: 'Wanneer krijgt een onderneming geen kwijtschelding omdat het aan haarzelf ligt?'), P02 (parafrase: 'Hoe lang duurt het voordat de Belastingdienst op een verzoek om kwijtschelding beslist?'), P03 (samenstelling: 'Waarom geeft de Belastingdienst ondernemers maar zelden kwijtschelding?'), P04 (nummer: 'Wat is het nummer van de BelastingTelefoon?'), P05 (parafrase: 'Hoeveel moet de Belastingdienst bij een saneringsakkoord minstens krijgen vergeleken met de andere schuldeisers?'), P09 (parafrase: 'Mag ik de kosten van een verhuizing voor mijn werk aftrekken?'), P10 (letterlijk: 'Welke landcode vul ik in als mijn land niet in de lijst staat?'), P11 (samenstelling: 'Tot welk inkomen mag ik de specifieke zorgkosten verhogen?')

## Vorm: zoekwoorden

- **totaal** (32 vragen): recall@5 59%, recall@10 59%, MRR 0.562
- letterlijk (7): recall@5 86%, recall@10 86%, MRR 0.857
- parafrase (8): recall@5 12%, recall@10 12%, MRR 0.125
- samenstelling (6): recall@5 33%, recall@10 33%, MRR 0.25
- nummer (6): recall@5 100%, recall@10 100%, MRR 1.0
- tabelwaarde (5): recall@5 80%, recall@10 80%, MRR 0.7
- geen antwoord (treffers die toch terugkwamen): Z22 0, Z23 0, Z24 0, P12 0
- niet gevonden: Z05 (letterlijk: 'betalingsregeling duur'), Z07 (parafrase: 'afbetalen termijnen'), Z08 (parafrase: 'crediteuren instemmen bedrijf'), Z09 (parafrase: 'behandeltermijn uitstelverzoek'), Z10 (parafrase: 'onderneming voortbestaan'), Z11 (samenstelling: 'invorderingsrente uitstel'), Z13 (samenstelling: 'WOZ-waarde'), Z20 (tabelwaarde: 'rentepercentage 2026'), P02 (parafrase: 'beslistermijn verzoek kwijtschelding'), P03 (samenstelling: 'concurrentie bevoordelen ondernemers kwijtschelding'), P05 (parafrase: 'saneringsakkoord aandeel Belastingdienst andere schuldeisers'), P09 (parafrase: 'verhuizing zakelijk aftrekken'), P11 (samenstelling: 'verhoging zorgkosten inkomen')

