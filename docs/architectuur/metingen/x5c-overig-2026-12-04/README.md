# X5c, de overige voorstellen: V3, V4 en V6–V10 (4 dec 2026)

Soort: *meting* · Spoor X, stap X5c · Voorstellen V3, V4, V6, V7, V8, V9 en V10 uit
[`../../toolreview-centraal.md`](../../toolreview-centraal.md), goedgekeurd op 4 dec 2026 ("maak spoor X af"). V1 ging
niet door ([`../x5d-tools-laden-2026-12-04/`](../x5d-tools-laden-2026-12-04/README.md)), V2 is gebouwd
([`../x5c-v2-contractregel-2026-12-04/`](../x5c-v2-contractregel-2026-12-04/README.md)), V5 gaat mee met de tool
*omgeving* (X2b) en V11 alleen als X5b het nodig maakt.

Deze meting is zonder model: de omvang van de schema's (`Agent.toolschemas`, `json.dumps`) en van echte
toolresultaten tegen de graaf op acceptatie (via de MCP-proxy, dezelfde toollaag als Lex, `dispatch`). De meting van
rondes en fouten met Lex op acceptatie volgt na de uitrol (zie *Open*). Tokens geschat met 2,95 tekens per token (X5a).

## De PR's

Gestapeld, omdat elke schemawijziging `tests/data/modelverzoeken/` opnieuw vastlegt:

| PR | Voorstel | Basis |
|---|---|---|
| #2115 | V4, V10 | master |
| #2122 | V7, V9 | #2115 |
| #2124 | V6 | #2122 |
| #2128 | V8 | #2124 |
| #DOCPR | deze meting, de review en het plan | #2128 |

## V3: beknopt of uitgebreid – gaat niet door

**Vraag:** welke tools geven de grootste resultaten? Het voorstel vervalt "als geen tool gemiddeld meer dan een paar
duizend tokens per aanroep geeft".

**Gemeten** op 4 dec 2026 tegen de graaf op acceptatie, met de aanroepen uit de golden sets en de toolreview (de vier
kandidaten van de review vet), op `1e44803e`:

| Tool | Argumenten | Tekens | ≈ tokens | Rijen | Volledig |
|---|---|---|---|---|---|
| **`search_wetgeving`** | uitstel van betaling | 6.602 | 2.238 | 10 | nee |
| **`search_wetgeving`** | betalingsregeling, Leidraad | 7.633 | 2.587 | 9 | nee |
| **`search_wetgeving`** | aansprakelijk bestuurder | 5.646 | 1.914 | 10 | nee |
| **`search_wetgeving`** | invorderingsrente | 4.370 | 1.481 | 10 | nee |
| **`get_context`** | Iw 9 | 7.937 | 2.691 | 49 | nee |
| **`get_context`** | Iw 36 | 7.933 | 2.689 | 55 | nee |
| **`get_context`** | Awb 4:112 | 2.614 | 886 | 31 | ja |
| **`get_context`** | Leidraad 25.1 | 658 | 223 | 5 | ja |
| `inhoudsopgave` | Iw | 3.784 | 1.283 | 38 | ja |
| `inhoudsopgave` | Awb | 2.917 | 989 | 11 | ja |
| `inhoudsopgave` | Leidraad | 7.902 | 2.679 | 39 | nee |
| `zoek_opbouw` | invordering | 7.600 | 2.576 | 19 | nee |
| `follow_verwijzingen` | Iw 9 | 2.039 | 691 | 6 | ja |
| `zoek_definitie` | belastingschuldige | 463 | 157 | 1 | ja |
| `get_artikel` | Iw 9 | 5.905 | 2.002 | 12 | ja |
| `get_artikel` | Awb 4:112 | 1.300 | 441 | 3 | ja |
| `get_lid` | AWR 2 lid 1 | 888 | 301 | 2 | ja |
| `get_bepaling` | Leidraad 25 | 3.397 | 1.152 | 17 | ja |
| `list_regelingen` | – | 7.997 | 2.711 | 62 | nee |
| `semantic_search` | belasting te laat betaald | 1.791 | 607 | 7 | ja |
| `geldigheid` | Iw 9 | 557 | 189 | 1 | ja |
| `grondslagen` | Iw | 2.296 | 778 | 14 | ja |
| `verwijst_naar_deze` | Iw 9 | 7.903 | 2.679 | 40 | nee |
| `overzicht_onderwerp` | uitstel van betaling | 7.407 | 2.511 | 28 | ja |
| **`zoek_uitspraken`** | Iw 36 | 5.225 | 1.771 | 10 | nee |
| **`zoek_standpunten`** | Iw | 7.129 | 2.417 | 10 | nee |

**Uitkomst.** Geen enkel resultaat is groter dan ≈ 2,7k tokens, en dat is geen toeval: elke contracttool begrenst
zichzelf op `resultaat.BUDGET` (8.000 tekens) en pagineert de rest met `vervolg`. De grootste resultaten zijn juist de
onvolledige pagina's (`get_context`, `verwijst_naar_deze`, `inhoudsopgave` van de Leidraad, `list_regelingen`). Een
kortere vorm zou per aanroep hoogstens ≈ 1–2k tokens schelen, en dan meestal een extra ronde kosten om de tekst alsnog
te lezen: de treffers van `search_wetgeving` dragen het begin van de tekst juist zodat het model daaruit kiest en vaak
citeert. **V3 gaat niet door.** Wat er wel uit volgt:

- `get_context` is in twee van de vier gevallen een volle, onvolledige pagina (49 en 55 rijen); dat is de tool die
  *omgeving* (X2b, V5) vervangt, en een vorm per soort verbinding hoort daar.
- `list_regelingen` gaf de grootste pagina voor de kleinste vraag; dat is V9.

## V4 en V10 (#2115)

- `get_bepaling` en `bijlagen` met een onbekend nummer, en een Lucene-parsefout in de vier zoektools, geven nu een fout
  met de volgende stap (`alternatief`, of de code `zoekterm_ongeldig` met "zoek met gewone woorden").
- V10: `limit` met uitleg en standaard in drie tools, beschrijvingen bij de velden van `toon_bepaling` en `lees_skill`.
- **Prijs:** `centraal` +287 tekens (≈ +0,1k tokens per ronde); de strict schema's van de kernset 8.184 → 8.334
  tekens (grens 9.300). Het doel is minder ongeldige aanroepen, niet minder tokens.
- **Hoe vaak het voorkomt** (de review vroeg eerst te tellen): in de 19 aanroepen van de V2-meting op acceptatie geen
  enkele van deze fouten. Ze zijn zeldzaam; daarom alleen de kleine fix zonder eigen meetronde, zoals
  de review voorstelde.

## V7 en V9 (#2122)

- **V7.** De index gaf al het begin van de tekst en de jci, maar het label was de staart van het pad ("Lid 1",
  "Onderdeel a.") en de beschrijving zei "geen tekst". Nu het label met de plek ("Artikel 6, lid 1"), het BWB-id en de
  citeertitel; de beschrijving zegt wat er terugkomt. "Belasting te laat betaald": 1.791 → 2.418 tekens (+0,2k tokens
  per aanroep), maar het model hoeft een treffer niet meer te openen om te weten in welke wet hij staat. Schema: +≈ 100
  tekens (alleen `centraal_breed`, achter `meer_tools`).
- **V9.** `list_regelingen` met `naam` en een standaard van 25: de standaardaanroep 7.997 → 3.213 tekens
  (−1,6k tokens), "awb" één rij (≈ 0,1k tokens). Schema +≈ 200 tekens in de kernset.

## V6 (#2124)

`taakagent` alleen in een beurt met een werkgebied: −1.725 tekens (≈ −0,58k tokens) per ronde in elke beurt zonder
werkgebied, in `centraal` en `centraal_breed`, kaal en met connectors. Met werkgebied geen verschil, en geen nieuw
voorvoegsel (met en zonder werkgebied verschilde het al door `regie_plan`).

## V8 (#2128)

De antwoordregels van de connectors (`_UITLEG` in Kamerstukken, Staatsblad en Rechtspraak, `_BELEID` bij de
kennisgroepen, "Citeer letterlijk uit 'tekst'" en "Noem de datum … uit 'stuk'" in de vier leestools) stonden in de zoek-
én de leestool. Wat ze zeiden, staat al in BRONSOORTEN (`SYSTEM_PROMPT`: een bron naast de wet onderbouwt nooit wat de
wet zegt) en per bron in BRONNEN IN DEZE BEURT (`rol_in_antwoord`, "Noem een stuk met zijn id"). Wat overbleef, staat
nu één keer in dat blok (`bronstand.ANTWOORDREGELS_EXTERN`, 344 tekens, alleen als er een bron aanstaat) en in de
`instructions` van de MCP-server.

| Stand | Tools voor | Tools na | Blok erbij | Netto |
|---|---|---|---|---|
| `centraal`, alle vijf connectors | 72.511 | 70.249 | +344 | −1.918 tekens (≈ −0,65k tokens) |
| `centraal_breed`, alle vijf | 85.204 | 82.942 | +344 | −1.918 |

(Gemeten met werkgebied; zonder is het verschil gelijk.)

Per connector ≈ 0,1–0,2k tokens: minder dan de ≈ 0,3–0,5k van de review, omdat de regels al grotendeels in
`rol_in_antwoord` stonden en daar blijven. Het blok staat in de beurtcontext (na de historie), de tools in het
voorvoegsel.

## Samen

Voor een beurt in `centraal` op acceptatie (proefvlag `documenten` aan), per ronde, statisch:

| Beurt | Voor (`1e44803e`) | Na de stapel | Verschil |
|---|---|---|---|
| zonder werkgebied, zonder connector | 32.662 | 31.418 | −1.244 tekens (≈ −0,4k tokens) |
| met werkgebied, zonder connector | 33.356 | 33.837 | +481 (≈ +0,16k) |
| zonder werkgebied, alle connectors | 71.336 | 67.830 + 344 | −3.162 (≈ −1,1k) |
| met werkgebied, alle connectors | 72.030 | 70.249 + 344 | −1.437 (≈ −0,5k) |

In `centraal_breed`: met werkgebied kaal 45.826 → 46.530 (+704), met alle connectors 84.500 → 82.942 + 344 (−1.214).

Bij een beurt met werkgebied komen V4/V10 en V9 er netto iets bij; het effect daar zit in minder rondes (V7, V9 en de
foutmeldingen), niet in het voorvoegsel.

## Open: de meting met Lex op acceptatie

Na de uitrol van de stapel, op verzoek: dezelfde gerichte set als V2 (E03, E09, B01–B04, voorvoegsel
`acc-test-x5c-overig · `), één run, beurten na elkaar, plafond 1M tokens voor de hele meting, het verbruik vooraf en
tussendoor lezen, stoppen bij een 429. Per beurt rondes, tokens (ruw en gewogen), fouten (`foutcode` op
`tool_execution`), en of `semantic_search` en `list_regelingen` minder vervolgaanroepen geven. Ter vergelijking: de
V2-meting (E09 233k, B01 94k, B04 81k aan de teller).

```bash
node eval/centrale_agent_meting.mjs run 1 --commit <sha> --uit ../../docs/architectuur/metingen/x5c-overig-2026-12-04 --voorvoegsel "acc-test-x5c-overig · " E03 E09
```

```bash
node eval/centrale_agent_meting.mjs run 1 --set golden_centrale_agent_breed.jsonl --commit <sha> --uit ../../docs/architectuur/metingen/x5c-overig-2026-12-04 --voorvoegsel "acc-test-x5c-overig · " B01 B02 B03 B04
```

## Herhalen

Het meetscript van V3 (de omvang van echte resultaten) staat in `omvang.py` in deze map; het leest de URL en het token
van de MCP-proxy uit de lokale MCP-registratie (`graphdb` in `~/.claude.json`), nooit uit de repo.
