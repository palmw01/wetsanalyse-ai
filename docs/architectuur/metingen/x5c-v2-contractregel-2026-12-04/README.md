# X5c, V2: de contractregel en de gedeelde parameterteksten één keer (4 dec 2026)

Soort: *meting* · Spoor X, stap X5c · Voorstel V2 uit [`../../toolreview-centraal.md`](../../toolreview-centraal.md),
goedgekeurd op 4 dec 2026 (na X5d, dat niet doorging: [`../x5d-tools-laden-2026-12-04/`](../x5d-tools-laden-2026-12-04/README.md))

## Wat er veranderde

- **Het resultaatcontract staat één keer in `SYSTEM_PROMPT`** (`prompts.RESULTAATCONTRACT`, blok *RESULTAAT VAN EEN
  TOOL*, vóór TOOLKEUZE). Daarvóór stond dezelfde regel in drie vormen in elke graaf- en connectortool:
  `RESULTAAT: JSON met …` (21 graaftools), `Resultaatcontract: {…}` (acht connectortools) en `CONTRACT: …` (drie tools
  van wetgeving buiten de graaf). Eén vorm voor allemaal: status, volledig, aantal, resultaten, soms totaal; bij
  `volledig: false` de exacte aanroep in `vervolg`; niets aanvullen dat niet is opgehaald; `openen` op een rij.
- **De uitleg van `artikel` en `nummer`** (de dubbele punt van de Awb, een nummer met een punt bij een beleidsregel)
  staat één keer in `SYSTEM_PROMPT` (`prompts.ARGUMENTEN`, blok *ARTIKELNUMMERS*). Het schema houdt een voorbeeld van
  elke vorm: `'9', '22a' of '3:40'` en `'25.1.1'`.
- **De uitleg bij `vraag`** van de vijf overdrachten van de centrale agent (`toon_overzicht`, `lees_annotaties`,
  `lees_begrippen`, `toon_stukken`, `annoteer`) staat één keer in zijn systeemtekst (`overdracht.VRAAG_UITLEG`, alleen
  bij `centraal` en `centraal_breed`); het schema verwijst ernaar.
- **De MCP-server** geeft het contract en de artikelnummers mee in zijn `instructions`, zodat een externe agent ze ook
  kent.

Elke agent bouwt op `SYSTEM_PROMPT` (`Agent.systeemtekst`), dus elke agent die een tool met het contract krijgt, kent
het: de centrale agent, elke specialist als subagent en de ophaal-agent van de annotatie-worker.
`tests/centrale_agent/test_toolcontract_voorvoegsel.py` bewaakt beide kanten (geen schema met de regel, wel elke
systeemtekst). De methodetekst tussen de methodemarkers is niet geraakt.

Niet meegenomen: `bwb_id`, `offset` en `limit` (al kort; een kortere tekst wint per tool een paar tekens), het argument
`inhoud` van de connectorleestools (384 tekens, vijf keer, alleen met connectors aan: in het voorvoegsel kost het ook
zonder connector) en de antwoordregels in de connectortools (bevinding 9 van de review, een eigen voorstel).

## Statische meting: de omvang van het voorvoegsel

Tekens van de toolschema's (`json.dumps` van wat het model krijgt) en van de systeemtekst (`Agent.systeemtekst`), op
`d2930424` (voor) en deze PR (na), met de proefvlag `DOCUMENTEN` aan. *Kaal* = zonder connectors, *alles* = alle vijf
connectors aan. Tokens geschat met 2,95 tekens per token (de schatting van X5a).

| Profiel | Tools voor | Tools na | Systeem erbij | Netto tekens | ≈ tokens per ronde |
|---|---|---|---|---|---|
| `centraal` kaal (33 tools) | 35.850 | 32.909 | +985 | −1.956 | −0,66k |
| `centraal_breed` kaal (46) | 50.728 | 45.379 | +985 | −4.364 | −1,48k |
| `centraal` alles (45) | 75.956 | 71.583 | +985 | −3.388 | −1,15k |
| `centraal_breed` alles (58) | 90.834 | 84.053 | +985 | −5.796 | −1,96k |

De andere profielen, kaal (zonder connector):

| Profiel | Tools | Systeem | Netto tekens |
|---|---|---|---|
| `algemeen` | −4.854 | +733 | −4.121 |
| `duiding` | −4.498 | +733 | −3.765 |
| `retrieval` | −2.802 | +733 | −2.069 |
| `contenttoets` | −2.603 | +733 | −1.870 |
| `bepalingen_duiden` | −1.242 | +733 | −509 |
| `annotaties_lezen`, `begrippen_lezen` | −1.064 | +733 | −331 |
| `wetsgeschiedenis_lezen` | −778 | +733 | −45 |
| `regels_lezen` | −708 | +733 | +25 |
| `rechtspraak_lezen` | −443 | +733 | +290 |

**Lager dan de schatting van de review** (≈ 1,2k, 3k en 4,5k tokens). De review telde alle herhaalde parameterteksten
mee, ook `bwb_id`, `offset`, `limit` en `inhoud`, die hier blijven; en de systeemtekst kost ≈ 0,33k tokens in plaats van
0,2k, omdat de regel het contract van alle drie de vormen moet dragen. Twee kleine profielen worden zonder hun connector
een paar tekens groter; met hun connector aan (waarvoor ze er zijn) dalen ze ook, want elke connectortool verliest de
regel.

## Meting op acceptatie

Gedraaid op 4 dec 2026 op `641b129e` (master met V2, na de uitrol). Opzet, in het lichte regime: één run, gespreksprefix
`acc-test-x5c ·`, daarna opgeruimd (drie gesprekken).

- **Set:** uit `golden_centrale_agent.jsonl` E03 (verwijzingen, `get_artikel`/`get_context`) en E09 (Iw 11 tegen
  Awb 4:112: de dubbele punt), en `golden_centrale_agent_breed.jsonl` B01–B04 (het brede profiel). Voor B01–B04 is de run
  `profiel` van X5d (`cfedf46e`, zelfde dag) de vergelijking.
- **Per beurt:** rondes, tokens (ruw en gewogen), `tools_tekens` en `system_tekens` uit `model_aanroep`, en of Lex de
  tools juist gebruikt: geen `ongeldige_invoer`, `vervolg` gevolgd waar het resultaat onvolledig was, `4:112` als
  `artikel` doorgegeven.
- **Gaat terug als** rondes of fouten stijgen, of de kwaliteit (gegrond, sjabloon gevuld) daalt.

### Wat er gedraaid is

Het tokenbudget van het gedeelde acceptatie-account was die ochtend op (X0b gebruikte 6,5M) en net gereset. Met een
plafond van ±500k voor de hele meting en na elkaar gedraaid, met de stand van het account na elke vraag:

| Vraag | Teller van het account | Stand na |
|---|---|---|
| E09 (Iw 11 tegen Awb 4:112) | 233.193 | 233.193 |
| B01 (geldigheid, brede profiel) | 93.900 | 327.093 |
| B04 (opbouw hoofdstuk IV, kernset) | 81.274 | 408.367 |

E03 en B02–B03 zijn niet gedraaid: E09 kostte meer dan verwacht, en B01 en B04 hebben een basis in de run `profiel` van
X5d (`cfedf46e`, dezelfde ochtend).

### Uitkomst

| | B01 voor | B01 na | B04 voor | B04 na | E09 na |
|---|---|---|---|---|---|
| Modelrondes | 5 | 4 | 5 | 4 | 9 |
| Toolaanroepen (fout) | 3 (0) | 2 (0) | 3 (1) | 3 (0) | 14 (0) |
| Profielen | centraal → breed | centraal → breed | centraal | centraal | centraal |
| Eerste ronde, tokens (exact) | 20.116 | 19.566 | 20.120 | 19.570 | 19.580 |
| Voorvoegsel `centraal` (cachepunt) | 19.203 | 18.653 | 19.203 | 18.653 | 18.653 |
| Voorvoegsel `centraal_breed` geschreven | 25.634 | 24.212 | – | – | – |
| Cache lezen | 98.126 | 67.496 | 112.467 | 78.514 | 198.133 |
| Cache schrijven (waarvan 1 uur) | 26.786 (24.658) | 25.840 (23.236) | 6.820 (0) | 2.223 (0) | 32.446 (18.653) |
| Uitvoer | 798 | 558 | 710 | 531 | 2.603 |
| Gewogen (lezen 0,1 · schrijven 1,25 of 2 · uitvoer 5) | ≈ 65,8k | ≈ 59,3k | ≈ 23,3k | ≈ 13,3k | ≈ 87,4k |
| Teller van het account | 125.717 | 93.900 | 120.006 | 81.274 | 233.193 |
| Oordeel van de controle | onbepaald | onbepaald | onbepaald | onbepaald | gegrond |

- **Het voorvoegsel is exact −550 tokens in `centraal` en −1.422 in `centraal_breed`** (de `usage` van de provider). De
  statische schatting was −0,66k en −1,48k. Tussen `cfedf46e` en `641b129e` kwam er ook elders tekst bij (de methodetekst
  in het verzoek is 254 tekens langer), dus het deel van V2 is iets groter dan −550.
- **Lex gebruikt de tools nog goed.** Geen `ongeldige_invoer` en geen andere fout in 19 aanroepen. In E09 gingen `4:112`,
  `4:103`, `4:106` en `4:124` als `artikel` naar `get_artikel` en `get_context`; de dubbele punt gaat dus goed zonder
  de uitleg in het schema. Een onvolledig resultaat van `search_wetgeving` (`has_more`) volgde Lex niet met `vervolg`;
  dat hoefde ook niet, want de bepalingen las hij daarna gericht.
- **Rondes en kwaliteit gelijk of beter.** B01 en B04 elk één ronde minder, met dezelfde soort tools; B04 zonder de fout
  van eerst. E09 had 9 rondes; daar is geen eerdere meting van, en het antwoord citeert Iw 11, Awb 4:103 en 4:112
  letterlijk (*gegrond*, sjabloon `antwoord_duiding` gevuld).
- **Het verschil in de teller (−25 à −32%) komt vooral uit één ronde minder**, niet uit het voorvoegsel alleen: elke ronde
  leest het hele voorvoegsel opnieuw. Eén run per vraag is ruis voor het aantal rondes, alleen het voorvoegsel is een
  vaste winst.

**Conclusie:** V2 blijft. Het voorvoegsel is per ronde ≈ 0,55k (kernset) tot ≈ 1,4k tokens (breed) kleiner, en Lex
gebruikt de contracttools en de artikelnummers zonder fouten.

### Bestanden

- `ruw-run1.jsonl` (E09) en `ruw-breed-run1.jsonl` (B01, B04): de ruwe beurten met alle events.

Opnieuw draaien (vanuit `tools/graph-qa`, met de env van de acceptatie-MCP):

```bash
node eval/centrale_agent_meting.mjs run 1 --commit <sha> --uit ../../docs/architectuur/metingen/x5c-v2-contractregel-2026-12-04 --voorvoegsel "acc-test-x5c · " E09
```

```bash
node eval/centrale_agent_meting.mjs run 1 --set golden_centrale_agent_breed.jsonl --commit <sha> --uit ../../docs/architectuur/metingen/x5c-v2-contractregel-2026-12-04 --voorvoegsel "acc-test-x5c · " B01 B04
```
