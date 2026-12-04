# Zoekt Lex in een werkgebied hetzelfde opnieuw? (X7a)

Soort: *meting* · 4 december 2026 · code `1e44803e` · 0 tokens

Plan kennis en retrieval, X7a: meet uit de `tool_execution`-events of Lex in een werkgebied hetzelfde opnieuw zoekt,
over gesprekken heen. X7b (een zoekspoor per deelvraag in de api) komt er alleen als dat zo is.

## Hoe

- `haal.mjs` haalt via de BFF van acceptatie de gesprekken van de testaccounts op (analist, test-analist), met per bericht
  alleen de `tool_executions` (fase `end`): tool, doel, filters, status. Geen tekst.
- `tools/graph-qa/eval/zoekherhaling.py` telt per groep (een werkgebied; als ijkpunt een account): aanroepen,
  *vergelijkbaar* en *niet te vergelijken*, herhaald in hetzelfde gesprek (een latere beurt) en herhaald over gesprekken.
  Twee aanroepen zijn hetzelfde bij dezelfde tool, hetzelfde doel en dezelfde filters, zonder bladeren. Een aanroep is
  *niet te vergelijken* als de tool een argument heeft dat het event niet bewaart (uit het schema afgeleid), of als hij
  geen doel en geen filter met inhoud draagt.

## Uitkomst

**1. Er is op acceptatie niets te meten.** Acceptatie heeft vandaag geen enkel werkgebied (`GET /api/werkgebieden` geeft
een lege lijst) en de testaccounts hebben geen gesprek in een werkgebied (`uitslag-werkgebied.json` is leeg). De
werkgebieden van de eerdere acceptatieruns zijn opgeruimd; gesprekken van andere gebruikers zijn per gebruiker gescopet
en bewust niet te lezen. Productie lezen we niet.

**2. De events kunnen de vraag maar half beantwoorden.** Het `tool_execution`-event bewaart van een aanroep alleen het
doel (`bron_iri`, `bwb_id`, `artikel`, `lid`, `id`) en de filters uit `tool_execution.FILTERS`. De zoekterm van de
graafzoektools staat er niet in (`query` van `search_wetgeving` en `semantic_search`, `onderwerp` van `zoek_opbouw`,
`term` van `zoek_definitie` en `resolve_begrip`), en het document van de documenttools ook niet. Juist het *zoeken* is
dus niet te vergelijken; het *lezen* van een bepaling wel.

**3. IJkpunt: de losse gesprekken van het analistaccount** (`uitslag-account.json`, 104 gesprekken, vooral meetsets die
bewust dezelfde vragen opnieuw stellen):

| account | gesprekken (met aanroepen) | aanroepen | vergelijkbaar | niet te vergelijken | herhaald zelfde gesprek | herhaald over gesprekken |
|---|---|---|---|---|---|---|
| analist | 104 (95) | 994 | 706 | 288 (29%) | 113 | 105 (15%) |
| test-analist | 4 (3) | 21 | 5 | 16 | 2 | 0 |

Wat over gesprekken terugkomt, is lezen, geen zoeken: `get_bepaling` 39, `get_artikel` 18, `get_lid` 11, de
annotatieweergave en -dekking 22, `get_bronnode` 7; zoeken met een vergelijkbare vraag 3 (`zoek_regelingen` 2,
`zoek_kamerstukken` 1). Dat zijn de bepalingen van de meetsets die opnieuw gevraagd worden: een herhaling door de
vraagsteller, niet door Lex. Een bepaling opnieuw lezen kost één goedkope graafaanroep en levert de actuele tekst.

## Besluit

**X7b vervalt.** Er is geen meting die laat zien dat Lex in een werkgebied hetzelfde opnieuw zoekt: op acceptatie is
er geen werkgebied, en in de gesprekken die er wel zijn is wat terugkomt het lezen van dezelfde bepaling op een herhaalde
vraag. Het werkgebied geeft Lex bovendien al elke beurt het dossier met de bronselectie per deelvraag mee
(`agent/werkgebied_context.py`): wat gekozen en uitgesloten is, staat daar al, beoordeeld en met audit. Een tweede
spoor ernaast zou dat dupliceren zonder bewezen winst.

**Opnieuw meten**, als er werk in werkgebieden is (een acceptatieronde of een E2E-run): `haal.mjs` zonder `ALLE`, dan
`uv run python -m eval.zoekherhaling gesprekken.json`. Wil die meting ook het zoeken zien, dan moet eerst de zoekterm
in het event (een veld naast `filters`, alleen voor de meting, zonder het denkproces te veranderen); dat is een kleine
wijziging in `tool_execution.execute_tool` die hier niet gebouwd is, omdat er nu geen werkgebied is om haar op te meten.

## Bestanden

- `haal.mjs`: het ophaalscript (de uitvoer, met gespreks-id's, staat niet in de repo);
- `uitslag-account.json`, `uitslag-werkgebied.json`: de uitvoer van `eval.zoekherhaling --json` (alleen tellingen, tools
  en id's uit de graaf).
