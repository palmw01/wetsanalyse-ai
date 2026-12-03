# Nulmeting: zoeken in eigen documenten (ADR-019 fase 5a)

Soort: *meting* · 3 december 2026 · plan [`plan-documenten-fase5.md`](../../plan-documenten-fase5.md) §5a

## Wat

`documenten_store.zoek` (de fulltext van nu: `websearch_to_tsquery` in `dutch` en `simple`, `ts_rank_cd`), zonder Lex
en zonder model, op de zoekcode van master `c8001646`. De set is `api/scripts/documenten_zoeken.json`: drie fictieve
documenten (een werkinstructie, een nieuwsbrief, een memo; 10 pagina's), 21 vragen met een verwachte vindplaats en 3
zonder antwoord. Elke vraag in twee vormen: **vraag** zoals de jurist hem stelt, en **zoekwoorden** zoals het model
`zoek_in_document` aanroept. Een vraag raakt als een treffer op de verwachte pagina staat en de verwachte tekst bevat.

Gedraaid met `api/scripts/meet_documenten_zoeken.py --dsn …` tegen een lokale `postgres:16-alpine` (Azure draait PG 16),
in een eigen schema. Tokens: 0. De ruwe uitslagen staan in [`uitslagen.json`](uitslagen.json), het verslag in
[`rapport.md`](rapport.md).

## Uitkomst

| | recall@5 | recall@10 | MRR |
|---|---|---|---|
| vraag (21) | 10% | 10% | 0,10 |
| zoekwoorden (21) | 67% | 67% | 0,67 |

Per soort, zoekwoorden: letterlijk 4/5, parafrase 1/5, samenstelling 3/4, nummer 4/4, tabelwaarde 2/3. De vraag van de
jurist vond alleen Z12 en Z14 (een zin met één inhoudswoord dat er letterlijk staat). Bij de drie vragen zonder antwoord
kwam er niets terug, in beide vormen.

## Wat het zegt

- **De vraag als zin vindt bijna niets.** `websearch_to_tsquery` maakt van alle woorden een EN, en `simple` haalt geen
  stopwoorden weg: "Wanneer moet het verzoek om uitstel worden ingediend?" vraagt een chunk met al die woorden. Dat is
  geen probleem zolang het model zoekwoorden stuurt (de tooltekst vraagt dat), maar elk extra woord kost recall.
- **Met zoekwoorden missen de parafrases** (Z07 afbetalen/betalingsregeling, Z08 crediteuren/schuldeisers, Z09
  behandeltermijn/vier weken, Z10 voortbestaan/levensvatbaar): andere woorden, dezelfde betekenis. Dat kan fulltext niet;
  het model kan het alleen door opnieuw te zoeken met andere woorden.
- **De stemming van `dutch` sluit niet altijd aan**: "rentepercentage" wordt `rentepercentag`, maar "Rentepercentages" in
  de tekst blijft `rentepercentages` (Z20); "duur" wordt `dur`, "duurt" blijft `duurt` (Z05). Eén woord dat niet past,
  laat de hele EN vallen.
- **Een samenstelling tegen een omschrijving** mist (Z11: "invorderingsrente" tegen "rente bij invordering"); een
  afgebroken woord (Z12, Z13) vindt de index sinds #2048 wel.
- **Nummers en codes** (vraag 25a, 9.2, artikel 26, EUR 20.000) vindt de fulltext altijd.

## Gevolg voor 5b–5d

De grootste winst zonder model zit in de EN: een OF-terugval (5b) zou Z05, Z20 en de vraag-vorm grotendeels
terughalen. Voor de parafrases helpt alleen herhaald zoeken door het model, of embeddings (5c). Of het model de missers
zelf opvangt, meet de lichte Lex-controle van §5a; die is nog niet gedaan, net als de controle op acceptatie en de twee
openbare PDF's (die vragen een download).

## Kanttekeningen

- Kleine set (21 vragen, 10 pagina's): één vraag is ±5 procentpunt. De ranking is weinig op de proef gesteld; bijna elke
  treffer is de enige.
- De documenten staan als tekst per pagina in de store (`_leg_vast`), zonder PDF-extractie; de chunks en de index zijn
  die van de api zelf.
- Op SQLite (de testvorm) telt `_zoek_python` de termen als een OF; daar is de vraag-vorm 95%/100%. Die getallen zeggen
  niets over acceptatie.
