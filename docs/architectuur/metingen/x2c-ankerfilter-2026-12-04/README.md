# X2c ankerfilter – meting zonder model (4 dec 2026)

Soort: *meting* · Spoor X, X2c (plan [`../../plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6 X2) ·
uitkomst: **X2c vervalt, niet gebouwd**

## Wat

Het voorstel was een filter op de bestaande zoekroute (`documenten_store.zoek`, `zoek_in_document`): wie in documenten of de
kennisbank zoekt, krijgt eerst de passages die het anker van de vraag noemen (de *noemt*-verbindingen van X1a/X1b en het
anker van X2a), en daarna de rest. Er komt geen nieuw model bij. Volgens het plan meet je dat met de verdringingsvragen
uit de meetset van 5g (`api/scripts/documenten_zoeken.json`, `meet_documenten_zoeken.py`). Recall@5 en MRR mogen elders
niet dalen.

Vóór het bouwen is nagegaan op welke vragen het filter iets kan doen. Dat moet aan twee voorwaarden voldoen:

1. de vraag noemt een anker (een bepaling of regeling die `bronmodel.wetsverwijzingen.herken` vindt);
2. in het zoekbereik staan passages die dat anker noemen (*noemt*, dezelfde herkenner bij het verwerken).

Is aan één van de twee niet voldaan, dan doet het filter niets en is de uitslag gelijk aan nu.

**Methode.** `bronmodel.wetsverwijzingen.herken` op de tekst van elk document in de set, en op de vraag en de zoekwoorden van
alle 70 vragen. De namen zijn die van de inningsregelingen (Iw 1990, AWR, Leidraad Invordering 2008, Awb, Fw, Wet Vpb
1969), met de afkortingen van de importer. De twee openbare brochures (ON 957 en de Toelichting aangifte C 2023) zijn
gelezen uit de cache van het meetscript, na `pdftotext`, met dezelfde sha256 als in de set. Tokens: 0. Code: master
`2160dab9`.

## Uitkomst

| | herkende verwijzingen |
|---|---|
| 20 fictieve kennisbankstukken (`documenten_zoeken_kennisbank/*.md`) | **0** |
| ON 957 (eigen en kennisbank) | 0 |
| Toelichting aangifte C 2023 (eigen en kennisbank) | 28, alleen regelingen buiten de inning (Zorgverzekeringswet 12×, Wajong, Participatiewet …), geen artikel |
| werkinstructie, nieuwsbrief (eigen) | 0 |
| memo (eigen) | 2: art. 26 Iw 1990 en de Leidraad Invordering 2008 |

| Vragen | met een anker |
|---|---|
| verdringing (K12–K16) | **0 van 5** |
| alle 70 | 1: Z17 (soort *nummer*, eigen corpus), "Op welk artikel van de Invorderingswet 1990 steunt de memo?" |

**Op de verdringingsvragen doet het filter niets.** Geen van de vijf noemt een bepaling of een regeling, en geen
kennisbankstuk noemt er een. De uitslag vóór en na is dus per constructie gelijk: recall@5 en MRR van 5g stap 3
([`../documenten-zoeken-2026-12-04-idf/`](../documenten-zoeken-2026-12-04-idf/README.md)) blijven staan.

**Elders ook niet.** De enige vraag met een anker is Z17. Die staat in beide vormen al op plek 1 (memo p. 3), dus een
filter kan daar niets winnen en niets verliezen.

**Waar de verdringing vandaan komt.** Het doelstuk wordt verdrongen door algemene tekst in het handboek
(`kb_handboek`) en de brochure C 2023 (K12: handboek p. 12 en 6; K14 zoekwoorden: handboek p. 18 en 17; K15 zoekwoorden:
C 2023 p. 27). Die passages delen woorden met de vraag, en de vraag zegt het in andere woorden dan het doelstuk
(parafrase, zie de restmissers van 5g). Geen van beide noemt een bepaling. Een anker had daar niets uitgemaakt.

## Wat er al is

Het eerste deel van X2c staat er al, door X1b en X2b:

- `zoek_in_document` met `bepaling` geeft de passages die een bepaling noemen (X1b);
- `omgeving` heeft de soorten `kennisbank` en `documenten`: per anker de passages die het noemen, met een telling. De
  toolbeschrijving zegt "bij een ANKER begin je bij dat anker" (X2b).

"Eerst binnen het anker, dan breed" kan het model dus al in twee aanroepen doen. Het filter in `zoek` zou dat in één
rangschikking samenvoegen. Op de meetset van 5g is daar geen geval voor.

## Besluit

- X2c vervalt. Vastgelegd, niet gebouwd. Dat volgt de afspraak in de opdracht: vervalt als het niets oplevert.
- Opnieuw bekijken als er een meetset komt met vragen die een bepaling noemen, over stukken die bepalingen noemen. Dat
  zijn stukken van het soort van de fictieve ketenstukken van X1b
  ([`../bronketen-2026-12-04-x1b-na/`](../bronketen-2026-12-04-x1b-na/README.md)), maar dan met concurrerende passages
  die dezelfde woorden gebruiken. Ook pas na een meting met Lex waarin hij `omgeving` (soort `kennisbank`) overslaat en
  breed zoekt. Zonder zo'n meting is het een tweede weg naar wat `omgeving` al geeft.
- Het tekort dat de verdringingsvragen laten zien, is parafrase. Dat is het terrein van 5c (embeddings), en daar blijft
  de beslisregel van 5g gelden (X9).
