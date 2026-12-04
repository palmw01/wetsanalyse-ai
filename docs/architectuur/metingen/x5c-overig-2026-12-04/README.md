# X5c, de overige voorstellen: V3, V4 en V6–V10 (4 dec 2026)

Soort: *meting* · Spoor X, stap X5c · Voorstellen V3, V4, V6, V7, V8, V9 en V10 uit
[`../../toolreview-centraal.md`](../../toolreview-centraal.md), goedgekeurd op 4 dec 2026 ("maak spoor X af"). V1 ging
niet door ([`../x5d-tools-laden-2026-12-04/`](../x5d-tools-laden-2026-12-04/README.md)), V2 is gebouwd
([`../x5c-v2-contractregel-2026-12-04/`](../x5c-v2-contractregel-2026-12-04/README.md)), V5 gaat mee met de tool
*omgeving* (X2b) en V11 alleen als X5b het nodig maakt.

Deze meting is zonder model: de omvang van de schema's (`Agent.toolschemas`, `json.dumps`) en van echte
toolresultaten tegen de graaf op acceptatie (via de MCP-proxy, dezelfde toollaag als Lex, `dispatch`). De meting van
rondes en fouten met Lex op acceptatie staat onder *Met Lex op acceptatie, na de uitrol*. Tokens geschat met 2,95 tekens per token (X5a).

## De PR's

Gestapeld, omdat elke schemawijziging `tests/data/modelverzoeken/` opnieuw vastlegt:

| PR | Voorstel | Basis |
|---|---|---|
| #2115 | V4, V10 | master |
| #2122 | V7, V9 | #2115 |
| #2124 | V6 | #2122 |
| #2128 | V8 | #2124 |
| #2129 | deze meting, de review en het plan | #2128 |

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

## Met Lex op acceptatie, na de uitrol

Na bundel #2137 (`2160dab9`, uitrol van alle vier de images groen, rooktest `GET /api/health?keten=1` ok): dezelfde
gerichte set als V2 (E03, E09, B01–B04), voorvoegsel `acc-test-x5c-overig · `, één run, beurten na elkaar, zonder
werkgebied en zonder bron naast de wet (de bronstand van elke beurt: alle connectors uit voor het gesprek). Plafond van
de opdracht 700k tokens. Ruw: [`ruw-run1.jsonl`](ruw-run1.jsonl) (E03, E09) en [`ruw-breed-run1.jsonl`](ruw-breed-run1.jsonl)
(B01–B04), met de hele tekst en alle events.

**De tokens** komen uit het `meting`-event van elke beurt (invoer + uitvoer + cache lezen + cache schrijven). De teller
van het account loopt mee, maar het account is gedeeld: tijdens B02 telde hij 336k voor een beurt van 95k, en tijdens E09
33k meer dan de beurt. De meting zelf: **682.419 tokens** (account vooraf 2.626.019, na B04 3.582.517). Geen 429.

| | E03 | E09 | B01 | B02 | B03 | B04 |
|---|---|---|---|---|---|---|
| Vraag | waar verwijst Iw 24 naar | Iw 11 tegen Awb 4:112 | geldigheid Iw 28 | wat berust op de Iw | wat verwijst naar Iw 22bis | opbouw hoofdstuk IV |
| Modelrondes | 6 | 7 | 4 | 4 | 4 | 4 |
| Toolaanroepen (fout) | 5 (0) | 8 (0) | 2 (0) | 2 (0) | 2 (0) | 3 (0) |
| Profielen | centraal | centraal | centraal → breed | centraal → breed | centraal → breed | centraal |
| Eerste ronde (exact) | 19.399 | 19.417 | 19.403 | 19.402 | 19.394 | 19.407 |
| Cache lezen | 123.129 | 150.370 | 67.673 | 90.412 | 85.590 | 77.834 |
| Cache schrijven | 32.585 | 8.470 | 26.220 | 3.425 | 3.226 | 2.209 |
| Uitvoer | 5.352 | 3.592 | 610 | 767 | 405 | 509 |
| Tokens (meting) | 161.074 | 162.441 | 94.509 | 94.610 | 89.227 | 80.558 |
| Oordeel van de controle | onbepaald | gegrond | onbepaald | onbepaald | onbepaald | onbepaald |

**Tegen V2** (`641b129e`, [`../x5c-v2-contractregel-2026-12-04/`](../x5c-v2-contractregel-2026-12-04/README.md), dezelfde
vragen na V2):

| | V2 | Nu |
|---|---|---|
| Voorvoegsel `centraal` (cachepunt, exact) | 18.653 | 18.490 (−163) |
| Voorvoegsel `centraal_breed` (B01, exact) | 24.212 | 23.196 (−1.016) |
| E09: rondes, aanroepen, tokens | 9, 14, 233.193 | 7, 8, 162.441 |
| B01: rondes, aanroepen, tokens | 4, 2, 93.900 | 4, 2, 94.509 |
| B04: rondes, aanroepen, tokens | 4, 3, 81.274 | 4, 3, 80.558 |

Het voorvoegsel van `centraal` daalt minder dan de statische schatting voor een beurt zonder werkgebied (−1.244 tekens,
≈ −0,42k tokens): dezelfde bundel bracht ook de tool *omgeving* (X2b, met V5) en ADR-020 F4–F6 mee. Het verschil is
het saldo van alles op `2160dab9`, niet van X5c alleen. Bij `centraal_breed` is het saldo −1,0k.

**Per voorstel:**
- **V6** zit in het voorvoegsel hierboven: geen beurt had een werkgebied, dus `taakagent` stond nergens in.
- **V9**: `list_regelingen` met `naam` in vijf van de zes beurten (E03, B01–B04), elke keer 4 rijen en daarna meteen de
  bepaling of de verbinding; geen tweede opzoeking. In V2 zocht B01 met `search_wetgeving` (`limit` 3). Het model zoekt
  het BWB-id dus nog steeds op terwijl de vraag de regeling noemt, maar het kost nu één kleine aanroep.
- **V7**: `semantic_search` kwam in geen beurt voor; niet te beoordelen.
- **V4**: 0 fouten in 22 aanroepen, dus geen foutmelding met volgende stap gezien; zoals in V2 zijn ze zeldzaam.
- **V8**: geen connector aan, dus het blok `ANTWOORDREGELS_EXTERN` stond in geen beurt. Niet gemeten met Lex; de statische
  meting hierboven blijft de uitkomst.
- **E09** werd korter (7 tegen 9 rondes, 8 tegen 14 aanroepen), maar één run zegt bij E09 weinig: de nulmeting zag daar
  een factor 2–5 tussen runs.
- **E03** kostte 6 modelrondes voor 3 rondes met tools: het duidingssjabloon werd twee keer geweigerd
  (`antwoord_duiding:duiding.vul:genoemd_in_tekst`, een bepaling in de uitleg zonder passage) en daarna antwoordde Lex in
  tekst (`sjabloon.gemist`). Dat ligt buiten X5c; zie *Vervolg*.

**Uitkomst.** X5c doet wat de statische meting zei, zonder bijwerking: geen fout, geen extra ronde, B01 en B04 gelijk aan
V2, het brede voorvoegsel 1k kleiner. Geen voorstel gaat terug.

**Vervolg (niet in X5c).** De twee weigeringen van het duidingssjabloon bij E03 (2 van de 6 rondes) zijn het grootste
verlies in deze set; dat hoort bij het sjabloon, niet bij de tools.

```bash
node eval/centrale_agent_meting.mjs run 1 --commit 2160dab9 --uit ../../docs/architectuur/metingen/x5c-overig-2026-12-04 --voorvoegsel "acc-test-x5c-overig · " E03 E09
```

```bash
node eval/centrale_agent_meting.mjs run 1 --set golden_centrale_agent_breed.jsonl --commit 2160dab9 --uit ../../docs/architectuur/metingen/x5c-overig-2026-12-04 --voorvoegsel "acc-test-x5c-overig · " B01 B02 B03 B04
```

## Herhalen

Het meetscript van V3 (de omvang van echte resultaten) staat in `omvang.py` in deze map; het leest de URL en het token
van de MCP-proxy uit de lokale MCP-registratie (`graphdb` in `~/.claude.json`), nooit uit de repo.
