# Diagram 2c sluitend – eindmeting (1 december 2026)

Soort: *meting* · Code: `2bf7e536` (keten relaties v19, na #1973–#1985) · Omgeving: acceptatie

## Wat er gemeten is

Hoe sluitend het diagram van deelactiviteit 2c is na een annotatie: per bepaling het aantal **gaten** (een verband dat de
methode altijd verwacht en dat ontbreekt, zonder open punt `gat_in_de_annotatie` en zonder afgeleid begrip), **losse**
markeringen (die aan geen centrale klasse hangen) en **verbonden** markeringen. Maat: `GET /api/annotatie/v2/sluitendheid`
(#1979). Tien bepalingen, elk één keer opnieuw geannoteerd met de keten van deze code, in een `acc-test-`-gesprek.

Nulpunt: dezelfde tien met keten v15 (na #1976/#1977), gemeten met dezelfde maat.

## Uitkomst

Per bepaling: gaten / los / verbonden van het aantal markeringen.

| bepaling | v15 (nulpunt) | v19 |
|---|---|---|
| Invorderingswet 1990, art. 9 lid 1 | 1/0/9 van 9 | 1/0/9 van 9 |
| Invorderingswet 1990, art. 9 lid 5 | 10/10/23 van 33 | 9/10/24 van 34 |
| Invorderingswet 1990, art. 9 lid 6 | 5/6/12 van 18 | 5/6/12 van 18 |
| Invorderingswet 1990, art. 9 lid 7 | 6/8/13 van 21 | 4/5/14 van 19 |
| Invorderingswet 1990, art. 22bis lid 3 | 2/7/2 van 9 | 0/5/4 van 9 |
| AWR, art. 10 lid 3 | 4/1/4 van 5 | 4/1/4 van 5 |
| AWR, art. 25 lid 4 | 3/0/8 van 8 | 2/1/8 van 9 |
| AWR, art. 45 | 0/6/0 van 6 | 2/2/4 van 6 |
| AWR, art. 50 lid 4 | 2/3/2 van 5 | 1/0/5 van 5 |
| AWR, art. 67 lid 3 | 1/1/3 van 4 | 1/1/3 van 4 |
| **totaal** | **34/42/76 van 118 (64%)** | **29/31/87 van 118 (74%)** |

Eén run per bepaling: een deel van het verschil komt uit de spreiding van de classificatie (lid 5 en 7 kregen een andere
samenstelling, AWR 45 is nu een rechtsbetrekking). Tokens: niet apart geteld.

## De 29 gaten naar soort

- **Alleen de jurist (12)**: creëert, wijzigt of beëindigt een rechtsbetrekking die elders staat (5), en een partij die
  niet in de tekst staat (7). Een impliciete partij legt alleen de jurist vast (ADR-011).
- **Via begrippen (4)**: een uitvoer zonder eigen formulering, te sluiten met een afgeleid begrip (M01 §2.2.2, #1984).
- **Door een model of rijkere regel te vullen (13)**: een relatie tussen markeringen die er al zijn – tijd 3, kenmerk 3,
  invoer of wat een voorwaarde toetst 4, waarde 1, voorwerp 1, drager van een voorwaarde 1.

Het kenmerk van "zoveel gelijke termijnen" (lid 6) legt v18 bewust niet: het rechtsfeit heeft twee voorwerpen die niet
nevengeschikt zijn, en bij twijfel doet de keten niets.

De 31 losse markeringen zijn vooral tijdsaanduidingen en variabelen zonder drager in lid 5–7, operatoren tussen
naamwoordgroepen (lid 5) en specialisatie-objecten ("de inkomstenbelasting"). AWR 50 lid 4 heeft er geen meer
(`betrokken_object`, #1985).

## Besluit (1 december 2026)

**Geen modelronde voor de resterende relaties, nu niet** (besluit gebruiker). Een modelstap na de deterministische regels
kan hooguit 13 van de 29 gaten vullen, kost bij elke annotatie een extra modelaanroep en zou achter een proefvlag moeten.
De andere 16 kan geen model sluiten: 12 zijn aan de jurist, 4 sluiten via een afgeleid begrip. Eerst sluiten juristen de
gaten in de werkplek; daarna kan een nieuwe meting laten zien of de 13 relaties vaak genoeg terugkomen om een modelronde
te rechtvaardigen.
