# Ketens wet → kennisbank en wet → eigen document, vóór en na X1b/X1c

Soort: *meting* · 4 december 2026 · plan [`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6, X1b en X1c · set
[`docs/lex-bench/bronketen/set.json`](../../../lex-bench/bronketen/set.json) (`bench-bronketen-v1`, ongewijzigd) · code op
branch `claude/quirky-heyrovsky-b95233`

## Wat

De nulmeting van X0b ([`bronketen-2026-12-04-zonder-model/`](../bronketen-2026-12-04-zonder-model/README.md)) mat de vier
schakels *noemt* niet: de documenttools vragen de api, en die stond uit. Deze meting meet ze, zonder model, in twee
stappen:

1. **De api** (`api/scripts/meet_noemt_ketens.py`): de fictieve stukken van BK-13 t/m BK-16, gemaakt naar de beschrijving
   in de set (`api/scripts/noemt_ketens.json`: een werkinstructie en een handleiding in de kennisbank, een notitie en een
   oude handleiding als eigen document), gaan door de echte upload, verwerking en herkenning (SQLite), met de graaf van de
   X1a-set en de status van de genoemde artikelen zoals acceptatie ze draagt (art. 27a en 42b Iw vervallen, opgevraagd op
   4 dec 2026). Het script legt vast wat de api antwoordt op elke aanroep van een documenttool uit de set, en op de
   omgekeerde vraag vanaf het anker van de casus: [`api-antwoorden.json`](api-antwoorden.json) (alleen fictieve tekst).
2. **graph-qa** (`tools/graph-qa/eval/bronketen_documenten.py`): speelt die antwoorden af door de echte documenttools, in
   twee standen. *Vóór*: de antwoorden zonder `noemt` en zonder de omgekeerde vraag (die tool bestond niet). *Na*: met X1b
   en X1c. De aanroepen van de graaf en de connectors komen uit de opname van de nulmeting (X1b raakt ze niet), zodat elke
   stand een volledige opname van de set is die `eval.bronketen` herscoort.

Tokens: 0.

## Uitkomst

| | vóór (`-voor/`) | na (deze map) |
|---|---|---|
| schakels goed | 37 van 39 | **39 van 39** |
| volledig pad | 18 van 20 | **20 van 20** |
| *noemt* | 2 van 4 | **4 van 4** |
| ketensoort *vervallen* | 0 van 2 paden | **2 van 2** |

- **Document → wet (BK-15, BK-16)**: vóór vond `zoek_in_document` de passage wel (op woorden), maar het resultaat noemde de
  bepaling alleen als tekst; geen id, dus geen schakel. Na draagt de treffer `noemt` met `urn:bwb:BWBR0004770:artikel:27a`
  en `…:42b`, met de status *vervallen* en het signaal `noemt_vervallen` (X1c).
- **Wet → kennisbank (BK-13, BK-14)**: op woorden al bereikt vóór X1b (de set geeft het model de goede zoekwoorden).

**De omgekeerde weg** (vanaf het anker, zonder zoekwoorden: `zoek_in_document` met `bepaling`), die de set niet als
aanroep draagt:

| casus | anker | vóór | na | signaal vervallen |
|---|---|---|---|---|
| BK-13 | Iw 1990 art. 25 | geen tool | bereikt (de passage noemt lid 1) | nee |
| BK-14 | AWR art. 67f | geen tool | bereikt | nee |
| BK-15 | Iw 1990 art. 27a | geen tool | bereikt | ja |
| BK-16 | Iw 1990 art. 42b | geen tool | bereikt | ja |

**Wat de herkenning miste**: "Leidraad Invordering 2008, artikel 25" (de regeling vóór het artikel) wordt de Leidraad als
regeling plus een kaal *artikel 25* zonder regeling (*onbekend*). Dezelfde misser als in X1a, aan de veilige kant: geen
verkeerde koppeling.

**Grenzen.** Een bovengrens, zoals de nulmeting: de juiste tool met de juiste argumenten. Of Lex `bepaling` gebruikt en
het vervallen-signaal als leemte noemt, meet de ketenmeting met Lex (X0b met model). De zoekmachine is die van SQLite
(`_zoek_python`); de omgekeerde vraag zoekt niet in tekst en is op Postgres dezelfde query. De vervalregel van X1
("X1b verandert niets aan de ketens") geldt dus niet: X1 blijft.
