# Zoeken in de kennisbank: meetset en nulmeting (ADR-019 fase 5, 5g stap 1)

Soort: *meting* · 4 december 2026 · plan [`plan-documenten-fase5.md`](../../plan-documenten-fase5.md) §5g · vergelijkt met
de [meting van de OF-terugval](../documenten-zoeken-2026-12-03-of-terugval/README.md)

## Wat

De set van 5a (`api/scripts/documenten_zoeken.json`) kreeg een kennisbankdeel: 21 zelfgemaakte, fictieve beleidsstukken in
Markdown (`api/scripts/documenten_zoeken_kennisbank/`) en de twee openbare PDF's van 5a, alle als stuk in de kennisbank
(scope `platform`). De stukken delen veel woorden (ontvanger, uitstel, kwijtschelding, betalingsregeling); één groot
handboek herhaalt ze in elke paragraaf, en de 78 pagina's van de Toelichting C 2023 staan ernaast. Van de openbare stukken
staan alleen de bron-URL en de sha256 in de repo.

34 vragen (K01–K34), elk in twee vormen, waarvan 32 met een vindplaats. Naast de soorten van 5a vier nieuwe:

- **context**: het onderwerp staat in de titel of de kop, niet in de passage ("Termijn voor het verzoek" boven "binnen
  vier weken na de dagtekening van de aanmaning");
- **verdringing**: de passage staat in een klein stuk, en het handboek of de toelichting noemt dezelfde woorden vaker;
- **zeldzaam**: een woord dat maar in één stuk staat (kostennorm, exploot, bodembeslag, boedelnotaris, Wsnp);
- **nummer**: codes en kenmerken (IV-112, B-17, MB-36, CIR-2026-03, BR-UV-2026-01, 2010/24/EU, PR-08, ON 957), soms
  alleen in de titel of in een ander blok dan de passage.

De meting draait `documenten_store.zoek(…, kennisbank=True)` met limiet 10, lokaal tegen `postgres:16-alpine`, op de code
van master (`c49eb2dd`, met de OF-terugval van 5b). De Markdown-stukken gaan door de echte upload en extractie: elk blok
(kop, alinea, lijst, tabel) is een eenheid, dus een chunk is hier hoogstens één alinea. Tokens: 0.

- [`nulmeting/uitslagen.json`](nulmeting/uitslagen.json) en [`nulmeting/rapport.md`](nulmeting/rapport.md).

## Uitkomst

| recall@5 (recall@10), MRR | vraag als zin | zoekwoorden |
|---|---|---|
| eigen documenten (5a-set, ter controle) | 84% (88%), 0,68 | 88% (88%), 0,78 |
| **kennisbank** | **66% (72%), 0,45** | **59% (69%), 0,47** |

Per soort in de kennisbank, recall@5 vraag / zoekwoorden:

| soort | n | vraag | zoekwoorden |
|---|---|---|---|
| letterlijk | 3 | 3/3 | 3/3 |
| parafrase | 3 | 3/3 | 2/3 |
| nummer | 8 | 5/8 | 5/8 |
| tabelwaarde | 2 | 2/2 | 1/2 |
| **context** | 5 | **1/5** | **1/5** |
| **verdringing** | 5 | 3/5 | **1/5** |
| zeldzaam | 6 | 4/6 | 6/6 |

**Herhaalbaarheid.** Drie keer gedraaid: de kennisbank gaf 66%/66%/66% en 59%–62% recall@5, recall@10 69%–75%. Bij een
gelijke score beslist `c.document_id`, en dat is een willekeurige uuid; het verschil is één vraag.

## Wat het zegt

- **Context is het grootste gat.** Vier van de vijf contextvragen vinden niets in de top 10. De passage "binnen vier weken
  na de dagtekening van de aanmaning" mist "uitstel" en "ondernemer": die staan in de titel en de kop. In plaats daarvan
  komt het handboek boven, dat die woorden in elke alinea heeft (K07–K09). Ook K31 ("kosten aanmaning") mist met
  zoekwoorden: "kosten" staat alleen in de titel van het Kostenbesluit.
- **Verdringing door het handboek.** K12 ("betalingsregeling digitaal aanvragen") vindt de verouderde zin van het
  handboek ("Digitaal aanvragen is nog niet mogelijk") en niet de nieuwsbrief, waar het woord "betalingsregeling" alleen
  in de kop staat. K13 ("eisen bankgarantie") en K14 idem. K15 ("WOZ-waarde woning") staat met zoekwoorden op plek 9,
  achter de toelichting.
- **Codes vindt de fulltext als ze in de passage staan.** IV-112, B-17, MB-36, 2010/24/EU en PR-08 staan in de top 3. Het
  mist ze als de code alleen in de titel staat of in een ander blok dan het antwoord (CIR-2026-03 in de titel boven de
  tabel, BR-UV-2026-01 in de kenmerkregel, ON 957 op het omslag: plek 6).
- **Zeldzame woorden** vindt hij met zoekwoorden altijd (6/6). Als zin mist "exploot" (K26): de toelichting heeft meer
  chunks met "staat" en "op".
- **Geen antwoord**: als zin komen er tien treffers terug zonder `alle_termen`, zoals sinds 5b.

Dit is de grondslag voor stap 2 (titel en kop in de index): de context- en verdringingsvragen zijn precies wat die stap
moet oplossen, en de nummervragen met de code in de titel ook.

## Kanttekeningen

- De vragen en stukken zijn zelf opgesteld en klein in aantal (één vraag is 3 procentpunt, per soort 20–33).
- De stukken zijn kort en de blokken klein; in een echte kennisbank zijn alinea's langer en PDF's talrijker, en een PDF
  heeft (nog) geen koppen.
