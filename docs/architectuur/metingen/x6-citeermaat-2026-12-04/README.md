# X6, de citeermaat zonder beoordelaar (4 dec 2026)

Soort: *meting* · Spoor X, stap X6 ([`../../plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6 X6) · Zonder
model: 0 tokens.

X6 heeft twee delen. Het eerste is PR B van [`../../plan-centrale-agent-na-a6.md`](../../plan-centrale-agent-na-a6.md):
de woordtoets wijst aan, de lezer beslist. Dat staat al op master (`143352fe`): `stukcontrole.niet_dragen`,
`vervalt_op_lezer`, de gerichte set `tests/data/stukcontrole_set.json` en `eval/stukcontrole_set.py`. Hier is daar niets
aan gebouwd. Het tweede deel is de maat. X0c, de modelbeoordelaar, vervalt (4 dec 2026). Daarom telt X6 alleen wat
zonder oordeel te tellen is, en de lezer beoordeelt de rest. Dat deel is nieuw: `tools/graph-qa/eval/citeermaat.py`.

## De maat

Per beurt van een opgenomen run:

| Maat | Wat | Getoetst tegen |
|---|---|---|
| **letterlijk** | het citaat staat letterlijk in de bron | een citaatblok tegen de brontekst van zijn eigen vindplaats, uit de graaf; een aanhaling in de tekst (vijf woorden of meer) tegen wat de beurt las |
| **uit gelezen tekst** | het citaat staat in wat de beurt zelf las | de leesaanroepen van de beurt, opnieuw uitgevoerd |
| **id bestaat** | elk id dat het antwoord aanwijst, bestaat | een BWB-id of graaf-IRI: `ASK` in de graaf; een stuk naast de wet: als de beurt het las, anders niet te toetsen |
| **gelezen** | een bron uit de bronnenlijst (of een vindplaats van een citaat) is gelezen | de rijen met eigen tekst in een leesresultaat, en de opbouw uit `inhoudsopgave`/`geldigheid`/`get_regeling_info` |
| **op het pad** | die bron ligt op het pad van de trace | gelezen, of bereikt langs een verbinding (`get_context`, `grondslagen`, `follow_verwijzingen`, `verwijst_naar_deze`, `omgeving`), of het anker van een verbinding |

Een bepaling boven of onder iets dat op het pad ligt, telt mee: een lid onder een gelezen artikel, en de regeling boven
een gelezen artikel. Een regeling als geheel op het pad dekt haar artikelen niet.

**De trace staat niet in een opname.** Een opname bewaart per aanroep alleen `doel` en `filters`. Het script voert de
leesaanroepen en verbindingen daarom opnieuw uit tegen de graaf op acceptatie, via de MCP-proxy uit de lokale
registratie (zoals `../x5c-overig-2026-12-04/omvang.py`). Dat is de graaf van nu, niet die van de run.

Wat niet te herhalen is, telt als `niet_herhaald`:
- een zoekterm (die staat niet in het event);
- `nummer` bij `get_bepaling`;
- een offset in de Lex-opnames van de bronketen (die bewaren geen filters).

In zo'n beurt is een citaat of bron die niet gevonden wordt **niet te toetsen** (`None`), niet fout. Ze kan in de
aanroep staan die ontbreekt.

**Het pad is de eenvoudige eigen variant.** X3a, het pad uit de trace, is nog wip op `claude/x3a-pad` en staat niet op
master. Ook als het er is, is het geen onafhankelijke toets voor deze maat. X3a telt een stap als de bron waar ze
naartoe leidt *gebruikt* is, en daarbij tellen de bronnen van het antwoord mee (`pad._gebruikt`). Een bron uit de
bronnenlijst ligt daar dus per definitie op het pad. Deze maat houdt daarom haar eigen pad: gelezen, of bereikt langs
een verbinding. Als X3a er is, kan de maat per stap van X3a tellen of de bron gelezen is.

## Gemeten

Zes opnames met de hele tekst en de aanroepen, 31 beurten:
- de golden sets van de centrale agent: V2 (`641b129e`) en X5c na de uitrol (`2160dab9`, PR #2141);
- de ketenset met Lex (X0b, `d2930424`, Lex Bench deel B);
- de ankerstap (X2a).

Oudere nulmetingen, zoals M0 en de rondes van de centrale agent, bewaarden alleen de scores, zonder tekst en events.
Die zijn niet te herscoren. Graaf op acceptatie, 4 dec 2026 17:00 UTC. Per beurt en per citaat: [`maat.json`](maat.json).
Daarin is de tekst van een citaat dat klopt ingekort.

Per opname: ja / getoetst, met tussen haakjes het aantal dat niet te toetsen was.

| Opname | Beurten | Citaten | Letterlijk | Uit gelezen tekst | Id bestaat | Gelezen | Op het pad | Niet herhaald |
|---|---|---|---|---|---|---|---|---|
| V2, E09 | 1 | 6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 0 |
| V2, B01 B04 | 2 | 0 | – | – | 6/6 | 5/5 | 5/5 | 0 |
| X5c, E03 E09 | 2 | 6 | 6/6 | **5/6** | 9/9 | 8/9 | 9/9 | 0 |
| X5c, B01–B04 | 4 | 0 | – | – | 27/27 | **5/27** | 27/27 | 0 |
| Ketenset met Lex | 20 | 140 | 69/69 (71) | 69/69 (71) | 146/146 (42) | 56/71 (57) | **69/73** (55) | 78 |
| Ankerstap | 2 | 4 | – (4) | – (4) | 37/37 (14) | 13/13 (23) | 36/36 | 3 |
| **Samen** | 31 | 156 | **81/81** (75) | **80/81** (75) | **231/231** (56) | 93/131 (80) | **152/156** (55) | 81 |

## Wat het zegt

- **Geen enkel getoetst citaat is onjuist** (81/81), en geen enkel getoetst id bestaat niet (231/231). Dat klopt met het
  ontwerp: een citaatblok komt uit code (`duiding`, `extern`), en `verify` toetst elke aanhaling. De maat bevestigt het
  van buitenaf, op de tekst die de jurist zag.
- **Een citaat uit een zoektreffer** (X5c, E09): het blok citeert Iw 12 lid 2 letterlijk, maar de beurt las dat lid
  niet. De tekst kwam uit het begin van een treffer van `search_wetgeving`. Dat mag (de rij draagt een iri bij haar
  tekst), en het citaat klopt. Toch is het het enige van de 81 dat niet uit gelezen tekst komt.
- **Bronnen die alleen bereikt zijn** (X5c, B02 en B03): 22 van de 27 bronnen zijn niet gelezen, maar liggen op het pad.
  B02 (wat berust op de Iw) en B03 (wat verwijst naar Iw 22bis) antwoorden met de lijst van `grondslagen` en `omgeving`.
  Bij zo'n vraag is dat juist: de verbinding is het antwoord.
- **Vier bronnen buiten het pad** (ketenset, BK-11): Iw 70ba, 70ca, afdeling IV.3 en Leidraad 25, gevonden met
  `search_wetgeving` en `zoek_opbouw` en nooit gelezen. De controle zei *onbepaald*. Dit is wat de maat moet vinden:
  een bronnenlijst die meer belooft dan de beurt las.
- **De Lex-opnames van de ketenset zijn maar half te toetsen.** De helft van de citaten (71 van 140) is niet te toetsen,
  omdat `eval/bronketen_lex.uit_bericht` geen filters bewaart: geen offset, geen `nummer`. Pagina 2 van een uitspraak
  of een Leidraad-divisie kan het script zo niet herhalen. De opnames van `centrale_agent_meting.mjs` bewaren de filters
  wel (0 niet herhaald).

## Vervolg

- **De lezer op de gerichte set (PR B, meting).** `python -m eval.stukcontrole_set` is nooit met het model gedraaid.
  Het gaat om twaalf aanroepen van 3–5k tokens, dus onder 100k, en het vraagt akkoord. Drempel: geen vals
  `spreekt_tegen` op de juiste samenvattingen, en minstens 3 van de 4 omgedraaide beweringen gevonden.
- **De bronketenopname met filters**, zodat de maat ook die opnames heel kan toetsen. Dat is een regel in `uit_bericht`.
- **Als X3a op master staat:** per stap van het pad tellen of de bron gelezen is.

## Herhalen

Vanuit `tools/graph-qa`, met de MCP-proxy lokaal geregistreerd als `graphdb`:

```bash
uv run python eval/citeermaat.py <map>/ruw-run1.jsonl <map>/ruw-breed-run1.jsonl <map>/opname-lex.json --uit maat.json --graaf
```

Zonder `--graaf` telt het script alleen wat uit de events volgt: het pad uit de doelen van de leesaanroepen, en de ids
tegen dat pad.
