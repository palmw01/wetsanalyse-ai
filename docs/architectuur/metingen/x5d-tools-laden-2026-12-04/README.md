# X5d: tools laden met een verwijzing of met een tweede profiel (4 dec 2026)

Soort: *meting* · Spoor X, stap X5d · Voorstel V1 uit [`../../toolreview-centraal.md`](../../toolreview-centraal.md)

## Wat er gemeten is

De centrale agent heeft een kernset tools. De tools die alleen in `centraal_breed` staan, komen er op twee manieren bij:

- **`profiel`** (de vorm van nu): `meer_tools` stapt over naar het profiel `centraal_breed`. Dat profiel heeft een
  eigen voorvoegsel, met 14 tools meer (≈ 50k tekens aan tools tegen 35k).
- **`verwijzing`** (de meetvlag `tools_laden`, #2094 en #2095): die 14 tools gaan uitgesteld mee
  (`defer_loading`, buiten het voorvoegsel). `meer_tools` laadt ze met `tool_reference`-blokken in zijn toolresultaat,
  en de aanwijzingen MEER TOOLS staan als tekst ernaast. Het profiel en het voorvoegsel blijven gelijk.

De set is `golden_centrale_agent_breed.jsonl` (B01–B04, vragen waarvoor de brede tools nodig zijn). Er is één beurt per
vraag gedraaid, één run per vorm, na elkaar, op acceptatie (Foundry, `claude-sonnet-4-6`). Dat is het lichte
meetregime: het verschil per vraag is ruis, alleen een groot verschil telt.

## Het verloop

| Run | Code | Uitkomst |
|---|---|---|
| verwijzing run 1 | `287c6235` (#2094) | B01: 400 van de provider in de ronde na `meer_tools` |
| verwijzing run 2 | `4eed803c` | hetzelfde |
| verwijzing run 3 | `cfedf46e` (#2095) | B01 klaar: `geldigheid` (uitgesteld) geladen en uitgevoerd |
| profiel run 1 en verwijzing run 4 | `cfedf46e` | de meting hieronder |

De 400 kwam door een tekstblok **in** het toolresultaat naast de `tool_reference`-blokken. Foundry neemt een
toolresultaat met alleen verwijzingen aan. De tekst staat sinds #2095 als eigen blok in hetzelfde bericht.

## Uitkomst

| | profiel | verwijzing |
|---|---|---|
| Beurten klaar | 4/4 | 4/4 |
| Modelrondes | 21 | 21 |
| Cache lezen | 486.735 | 525.988 |
| Cache schrijven, 1 uur | 24.658 | 0 |
| Cache schrijven, 5 min | 19.078 | 27.247 |
| Uitvoer | 4.308 | 5.137 |
| Gewogen (lezen 0,1 · schrijven 1,25 of 2 · uitvoer 5) | ≈ 143k | ≈ 112k |
| Zonder het koude voorvoegsel van `centraal_breed` | ≈ 97k | ≈ 112k |
| Teller van het account (ruw, met cache) | 534.814 | 558.413 |
| Wandtijd | 129 s | 115 s |

Wat erachter zit:

- **Het voorvoegsel van `centraal_breed` schrijven kost ≈ 24,7k tokens met een uur TTL** (≈ 49k gewogen). In de vorm
  `profiel` gebeurt dat één keer per uur, bij de eerste vraag die de brede tools nodig heeft (hier B01). Daarna lezen
  B02 en B03 het uit de cache.
- **Laden met een verwijzing kost ≈ 5,8k tokens met 5 minuten TTL** (≈ 7k gewogen), bij elke beurt die `meer_tools`
  aanroept (B02, B03). De geladen schema's komen in de berichten, na het cachepunt van het voorvoegsel.
- **Het voorvoegsel van `centraal` blijft in de vorm `verwijzing` hetzelfde**: 35.156 tekens tools, 32 schema's en 14
  uitgesteld, dezelfde `tools_hash` in elke ronde, en uit de cache gelezen.
- **Na het laden leest elke ronde méér**: 526k tegen 487k cache lezen. De geladen schema's tellen per ronde mee, net als
  in het brede profiel.
- **Het gedrag verschilt niet merkbaar.** Dezelfde tools in dezelfde volgorde, op B01 na (verwijzing: `list_regelingen`
  en `get_artikel` erbij). B03 heeft in beide vormen twee fouten op `get_regeling_info`, en B04 heeft de brede tools in
  geen van beide vormen nodig. Het oordeel van de controle is gelijk, behalve bij B02 (`gegrond` tegen `onbepaald`).

## Wat het betekent

**Geen duidelijke winst, wel een omslagpunt.** De vorm `verwijzing` ruilt één koude schrijfbeurt van ≈ 49k gewogen per
uur voor ≈ 7k gewogen per beurt die de brede tools gebruikt. Bij hoogstens zes à zeven van die beurten per uur is
`verwijzing` goedkoper, daarboven `profiel`. Het voorvoegsel is per straat gedeeld, dus "per uur" geldt voor alle
gebruikers samen.

Het voordeel dat V1 beloofde (één voorvoegsel, geen tweede profiel) klopt technisch. De besparing hangt af van hoe vaak
`meer_tools` echt nodig is, en dat weten we niet uit deze set (B01–B04 vragen er allemaal om, behalve B04). Een
vervolg zou dat in het verbruik van acceptatie tellen (`model_aanroep` met `profiel_id: centraal_breed` per uur).

De vlag blijft een meetvlag. De werkplek stuurt hem niet, en zonder vlag is elk verzoek byte-gelijk aan eerst.

## Bestanden

- `ruw-breed-verwijzing-run1.jsonl`, `run2.jsonl`: de 400 (vóór #2095).
- `ruw-breed-verwijzing-run3.jsonl`: de proef met B01 na #2095.
- `ruw-breed-profiel-run1.jsonl`, `ruw-breed-verwijzing-run4.jsonl`: de meting.

Opnieuw draaien (vanuit `tools/graph-qa`, met de env van de acceptatie-MCP):

```bash
node eval/centrale_agent_meting.mjs run 1 --set golden_centrale_agent_breed.jsonl --commit <sha> --uit ../../docs/architectuur/metingen/x5d-tools-laden-2026-12-04 --vorm profiel
```

```bash
node eval/centrale_agent_meting.mjs run 4 --set golden_centrale_agent_breed.jsonl --commit <sha> --uit ../../docs/architectuur/metingen/x5d-tools-laden-2026-12-04 --vorm verwijzing --extra '{"tools_laden":"verwijzing"}'
```
