# Observability – logging, traces & metrics

Dit project is **geïnstrumenteerd, niet bemeterd**: elke component emitteert gestructureerde logs én
kan OpenTelemetry (traces/metrics/logs) naar een **configureerbaar OTLP-endpoint** sturen. Zonder
endpoint draait alles ongewijzigd met alléén gestructureerde JSON-logging (nul overhead, geen
gedragsverandering).

**De monitoring hoort bij de omgeving die hij bewaakt.** Sinds de dev-omgeving is opgeheven
(27 aug 2026) is dat er nog één:

| omgeving | verzamelpunt | waar kijk je |
|---|---|---|
| **acceptatie / productie** (Azure) | een stateless OTel-collector per straat → **Application Insights**, workspace-based op de Log Analytics van die straat | de Azure-portal (end-to-end transacties, Application Map, KQL) of Grafana |

**De keten deelt één trace-id** – frontend → api → PostgreSQL onder dezelfde `OperationId`,
geverifieerd op acceptatie (26 aug 2026). Dat gaat niet vanzelf: `@vercel/otel` maakt wél spans voor
uitgaande `fetch`, maar zet géén `traceparent` op de request. De BFF injecteert hem daarom zelf
(`frontend/lib/trace.ts`, op elke fetch naar een upstream — de BFF-routes én `lib/server.ts`).

Controleer het na een wijziging aan de BFF-routes, want het faalt stil: je ziet gewoon telemetrie,
alleen elke dienst in zijn eigen trace. Zo doe je dat: stuur een request met een eigen `traceparent`-header en kijk of alle diensten
onder dat trace-id verschijnen.

```
curl -H "traceparent: 00-<32 hex>-<16 hex>-01" https://<frontend>/api/health
```

```kusto
union AppRequests, AppDependencies
| where OperationId == "<32 hex>"
| project TimeGenerated, AppRoleName, Name, Id, ParentId
```

Geslaagd = de api verschijnt in die lijst met een `ParentId` die naar een frontend-span wijst.
Zo is het op 26 aug 2026 op beide straten vastgesteld; in productie kwam er zelfs een trace langs die
frontend, api én graph-qa omspande.

`NEXT_OTEL_FETCH_DISABLED=1` staat op de frontend. Dat was een eerdere poging tot een fix en loste
niets op; het klopt nu pas echt, want er ís een eigen fetch-instrumentatie (`metTrace()`).

**Grafana draait op Azure** (`deploy/azure/grafana.bicep`, uitrollen met `azure-infra` → actie
`grafana`): één exemplaar met een datasource per straat, en per straat een dashboard in de map
*Wetsanalyse*. Elke span draagt daarnaast `deployment.environment=<appName>`, zodat acceptatie en
productie ook binnen één workspace te scheiden zijn. De dashboards staan als
sjabloon in `deploy/azure/grafana/` en worden per straat ingevuld. Draai de `grafana`-actie in **één**
straat: dat ene exemplaar leest beide workspaces.

## Wat is geïnstrumenteerd

| Component | Logging | Traces | Metrics |
|-----------|---------|--------|---------|
| **API** (`api/`, FastAPI) | JSON-`dictConfig`, request-id-middleware, access-log | FastAPI-requests, DB | http-server-latency, request-count/foutrate (auto) |
| **Frontend** (`frontend/`, Next.js) | server-side JSON naar stdout in de BFF-lagen | `@vercel/otel`: route handlers + uitgaande `fetch` (traceparent) | request-count/latency (auto) |
| **graph-qa** (`tools/graph-qa/`) | gestructureerde JSON-logs | `/v1/runs` (de weg van de werkplek) + GraphDB-MCP-calls | http-server-latency (auto) |

Drie logregels van graph-qa die bij een storing het eerst iets zeggen: **`api-schrijffout`** (met
`http_status` en, sinds 22 sep 2026, `api_reden` – de korte servertekst van de api, nooit de body),
**`leesroute: antwoord begrensd`** (het vangnet verving het modelantwoord omdat er geen bruikbaar
zoekresultaat was) en **`hergebruik_gemist`** (de graaf liep achter op de api). De beurt zelf legt
daarnaast per tool-aanroep een `tool_execution`-event in de SSE vast – start en einde, met filters,
status, aantal en duur. Dat is een uitvoeringsspoor voor de jurist in de werkplek, geen logkanaal:
het gaat naar de browser en naar het chatbericht, niet naar Log Analytics.

**`beurt_meting`** is één regel per beurt (`agent/beurtmeting.py`), ook bij fout, stop of afbreken: `route`,
`uitkomst`, `duur_ms`, `eerste_tekst_ms` (eerste `reason` of `token`), `toolaanroepen`, `modelrondes`, `invoer`,
`uitvoer`, `cache_lees`, `cache_schrijf`, `model` en `sjabloon` (wat er met de antwoordsjablonen gebeurde: het
herhaalverzoek, aangenomen tekst, weigeringen per redencode en gevulde sjablonen; `beurtmeting.tel_sjabloon`) en
`keten` (plan kennis en retrieval, `agent/ketenmeting.py`: `schakels` en `leemtes`, de aanroepen die een verbinding
volgden met en zonder resultaat, per verbinding in `per_verbinding`; `leemteblokken` van het antwoord; en `rang`, het
aantal bronnen per rang van ADR-020 in de antwoordblokken, `"1"` norm tot `"5"` context). Geen inhoud. `keten` voedt het
paneel *Ketens per beurtsoort: schakels, leemtes en rang*. Hij voedt de panelen *Wachttijd per beurtsoort* en
*Tokens en cachetreffer per beurtsoort*, gesplitst op `subagent` (ADR-016; dat veld en `ouder_run_id` komen van
graph-qa). Het veld `agentvorm` is sinds §A7 altijd `centraal`, dus de panelen splitsen er niet meer op. Het paneel *Delegatie* telt per dag
de kinderen per uitkomst (`subagent_afloop`), het verbruik van een beurt met haar kinderen (`beurt_meting` met
`ouder_run_id`) en de geweigerde
toolaanroepen (`tool buiten profiel`, `tool na subagent geweigerd`). Bedragen staan er niet bij: prijzen staan nergens in de repo, en de
boekhouding blijft het verbruiksjournaal van de api. De batchruns van `begrippen_verdieping` zijn geen beurt en
vallen erbuiten. Welke stap traag was, staat in de spans `graph_qa.node.<naam>`. Dezelfde cijfers gaan als
`meting`-event vlak vóór `done` naar wie de run volgt, met daarbij per modelaanroep `invoer`, `uitvoer`,
`cache_lees`, `cache_schrijf` en `ms`, en de opbouw van het verzoek (`agent/verzoekopbouw.py`): `tools_tekens`,
`tools_aantal`, `tools_hash`, `system_stabiel_tekens`, `system_hash`, `system_variabel_tekens`, `historie_tekens`,
`beurt_tekens` en `berichten`. Dat zijn tellingen en vingerafdrukken van twaalf tekens, geen inhoud. De logregel
`model_aanroep` draagt dezelfde velden. Zo is één beurt te meten zonder toegang tot Application Insights, bijvoorbeeld
met de acceptatie-MCP (`lex_wacht` geeft het event door). Weigert de provider een aanroep, dan staat er
`model_aanroep_fout` (warning) met dezelfde opbouw, de soort fout, de status en `provider_soort`/`provider_melding`: het
begin van de melding van de provider (hoogstens 240 tekens). Die beschrijft het verzoek ("prompt is too long …",
"Schema is too complex …"), niet de inhoud; zo is een te lange vraag van een te groot schema te onderscheiden.

**De contextopbouw** (plan `architectuur/plan-contextweergave.md`). Elke modelaanroep draagt naast de velden hierboven:

- `rol`: wie de aanroep deed (`llm_stap.Rol`), ook in `Verbruiksmeter.aanroepen` en dus in het `meting`-event;
- `samenstelling`: het verzoek over de categorieën van `agent/contextdelen.py`, in JSON-tekens (systeem, methode,
  graaftools, connectortools, sjablonen, beurtcontext, opdracht, historie, beurt, toolresultaten, overig);
- `cache_schrijf_1u`: het deel van `cache_schrijf` dat een uur blijft (`usage.cache_creation`). Bij een koud begin is dat
  het voorvoegsel; ontbreekt het veld, dan meldde de provider het object niet;
- `profiel_id`, `profiel_versie`: het profiel waarmee de agent draaide (ADR-016).

Het `meting`-event draagt daarnaast **`contextopbouw`**, en hetzelfde object staat op het bewaarde bericht
(`Bericht.contextopbouw`). Het staat niet in de logregel `beurt_meting`.

- `versie`, `run_id`, `ouder_run_id`, `profiel_id`, `profiel_versie`;
- `agenten`: per rol met een toollus `rol`, `model`, `venster`, `laatste` (`delen` per categorie, `totaal`, `voorvoegsel`
  met `exact`, `cache`), `begin` (`totaal`, `cache`, `tools_hash`, `system_hash`), `historiegrens` en `venster_beurten`;
- `verbruik`: per rol `aanroepen`, `invoer`, `cache_lees`, `cache_schrijf`, `uitvoer`, `duur`;
- `som`: de vier tellers van de beurt, gelijk aan wat naar `/v1/verbruik` gaat;
- `aanroepen`: per aanroep het totaal, de cachecijfers, de duur en de twee vingerafdrukken, hoogstens zestig.

Alleen tellingen en vingerafdrukken, geen inhoud. **Geen veld heet `token`**: de redactie (`GEHEIME_VELDEN`) laat een
veld met precies die naam weg. `api GET /v1/gesprekken/{id}/contextopbouw` geeft de contextopbouw van de
deelgesprekken. Een beurt zonder model heeft geen `contextopbouw`.

**`venster`** (zelfde logger `graph_qa.beurt`, E6-C1) is één regel per beurt uit `agent_node`, bij de eerste
modelronde: wat `_trim_messages` van de historie overliet (`berichten.venster_telling`). Velden: `run_id`,
`chat_session_id`, `historie_tekens`, `venster_tekens`, `beurten_historie` en `beurten_venster` (vragen van de
jurist, zonder correctieberichten), `ingekort` (tool-resultaten met de krimpnoot) en `register_items`. Geen inhoud.
Een beurt waarin `beurten_venster < beurten_historie` verloor hele beurten; vallen die bij minder dan 5% van de
beurten weg, dan blijft `MAX_HISTORY_CHARS` op 40k. In een keten van twee antwoord-workers komt de regel per worker.

De **GraphDB-kennisgraaf en de externe diensten** (overheid.nl-bronnen, de LLM-provider) draaien buiten
deze repo en zijn niet geïnstrumenteerd; ze verschijnen in de traces als virtuele peer-node (zie de
service-graph-connector) i.p.v. als eigen span.

## Correlatie

Eén **trace-id** verbindt de keten: `frontend → API → PostgreSQL` en `frontend → graph-qa` (`/v1/runs`, SSE). OTel propageert automatisch via de W3C-`traceparent`-header op
uitgaande `fetch`/httpx-calls. Elke logregel draagt `trace_id`/`span_id` zodra er een span actief is,
plus (in de API) een `request_id` per inkomend verzoek (`X-Request-Id`, gegenereerd of overgenomen en
in de response geëchood).

## Logschema

Alle loggers delen dezelfde vorm (bv. `frontend/lib/logger.ts`):

```json
{"ts":"2026-07-16T14:37:23.698Z","niveau":"info","categorie":"functioneel",
 "bericht":"...","trace_id":"…","span_id":"…","<vrije velden>":"…"}
```

- `niveau`: `debug|info|warn|error` (drempel via `LOG_LEVEL`).
- `categorie`: `functioneel` (verkeer) · `audit` (wie deed wat) · `security` (auth/abuse).
- **AVG/dataminimalisatie**: tokens, secrets en verzoek-/antwoordinhoud (chatInput, prompts) worden
  **nooit** gelogd – alleen metadata (status, duur, lengtes, ids, paden). Geheime veldnamen worden
  defensief geredacteerd.

### De klik zelf: `bericht: "UI-actie"`

De logs volgden alles vanaf de BFF, maar niet wat eraan voorafging – en juist daar zat een klacht die
niet te onderzoeken was: *"ik klik verwijderen en er gebeurt niets."* Een klik die nooit een request
werd, of een call die nog liep toen de gebruiker het opgaf, laat in `proxy()` geen spoor achter.

De browser meldt daarom zelf, via `frontend/lib/uiSpoor.ts` → `POST /api/ui-spoor`: `ui_actie` (uit
een **gesloten lijst** – een vrije naam zou hier gebruikersinhoud binnenlaten), `ui_uitkomst`
(`gestart` bij de klik, daarna `gelukt`/`mislukt`/`afgebroken`), `duur_ms` en `http_status`. Een
`gestart` zonder vervolgregel is het signaal waar het om begonnen was. Er gaat géén identiteit mee de
log in: het gaat erom *dat* een handeling bleef hangen, niet bij wie. De route weigert alles wat niet
in dat vormpje past en houdt een rem van 60 meldingen per gebruiker per minuut.

Het paneel *Handelingen die blijven hangen* in `dashboard-keten.json` zet ze naast elkaar; de
BFF-regels `Gesprek verwijderen` en `Gesprek verwijderen: agent-geheugen` dragen per stap een
`duur_ms`, zodat een trage stap aanwijsbaar is in plaats van vermoed.

### De crash in de browser: `bericht: "Browserfout"`

Een fout in de browser bereikte geen log. `lib/uiSpoor.ts` meldt hem nu via dezelfde route (`/api/ui-spoor`), uit de error
boundaries en uit `BrowserFouten` (`error`, `unhandledrejection`). De regel draagt alleen `fout_plek`, `fout_naam` en
`fout_digest`: geen melding en geen stack, want daar kan tekst van de gebruiker in staan. Een `AbortError` telt niet mee, en
zonder sessie wordt er niets gelogd. Het paneel heet *Browserfouten*.

## Aanzetten

Zet in elke stack (of `.env`) het endpoint van je OTel-Collector; laat 'm leeg om OTel uit te houden.

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318   # leeg = uit (alleen JSON-logs)
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf                # API/graph-qa; frontend gebruikt @vercel/otel
OTEL_SERVICE_NAME=wetsanalyse-api                        # per component (op Azure in main.bicep)
OTEL_RESOURCE_ATTRIBUTES=deployment.environment=productie
LOG_LEVEL=info
LOG_FORMAT=json                                          # API: 'text' is prettiger lokaal
```

De env-vars staan in de `.env.example`'s en (voor Azure) in `main.bicep` (`collectorEndpoint`). In de **API-image** is de `otel`-extra meegebouwd
(`uv sync --extra otel`); lokaal draai je met `uv sync --extra otel`.

## Grafana

Grafana draait als container app naast de straten (`deploy/azure/grafana.bicep`), uit te rollen met
`azure-infra` → actie `grafana`. Draai die in **één** straat: dat exemplaar leest beide workspaces via
een datasource per straat, en krijgt per straat een dashboard in de map *Wetsanalyse*. Alles komt
as-code uit `deploy/azure/grafana/`; er is geen persistente opslag, dus wijzig dashboards daar en niet
in de UI.

Het dashboard is één sjabloon (`dashboard-keten.json`) met placeholders die de bicep per straat
invult: `__STRAAT__`, `__SLUG__`, `__DSUID__`, `__WORKSPACE__` en `__APPNAME__`. Voeg je een
placeholder toe, vul hem dan in **beide** `replace()`-ketens (`dashAcc` en `dashPrd`) – anders staat
de letterlijke tekst in de query van één straat.

## Waarom een collector, en waarom Grafana zo draait

Application Insights kent geen OTLP-ingest; vandaar de stateless OTel-collector per straat
(`<appName>-otel-collector`), en niet de Azure-distro in de apps: die zou drie diensten vendor-locken op de plek
waar het ontwerp juist provider-neutraal is. Elke span draagt `deployment.environment=<appName>`.

Grafana (`deploy/azure/grafana.bicep`, actie `grafana` van `azure-infra`) is één exemplaar met een datasource en
een dashboard per straat, zonder persistente opslag: alles komt as-code uit `deploy/azure/grafana/`. Hij draagt de
SP-credentials als datasource-auth; een managed identity kan niet, want dat vraagt een role assignment die de SP niet
mag maken. Draai de actie in **één** straat: die ene Grafana leest beide workspaces (`grafana-afbreken` ruimt een
tweede op).

## Waarom het endpoint env-config is (en niet in /beheer)

Het OTLP-endpoint is **boot-tijd-infraconfiguratie** via env/compose, niet iets uit het
`/beheer`-scherm. Reden: OpenTelemetry initialiseert **één keer bij processtart** en de
SDK-providers/exporters zijn *set-once* – ze kunnen niet live herpoint worden. Bovendien draaien de
drie services in **aparte containers** met hun eigen env (niet de API-database waar `/beheer` naar
schrijft). Een `/beheer`-veld zou dus alleen de API raken én pas ná herstart werken; env houden is
eerlijker en eenduidiger.

## Verifiëren

- **No-op-gating**: start zonder endpoint → alles draait, alleen JSON-logs.
- **Trace-correlatie**: de werkplek loopt frontend → graph-qa (`/v1/runs`, SSE); login/beheer loopt
  frontend → API → PostgreSQL – één trace deelt de `trace_id`.
- **Geen lek**: `grep` de logoutput op `bearer`/`secret`/de chat-`secret`-waarde → leeg.

### Waar de telemetrie landt, en hoe je hem bevraagt

Alles komt via de collector in **Application Insights** terecht, workspace-based op de Log Analytics
van die straat. Je bevraagt hem met KQL, in de portal of via `azure-infra` → actie `telemetrie`
(read-only; het `query`-veld accepteert een eigen KQL-query, en dat is de manier om een dashboardquery
te toetsen zonder portaltoegang).

De tabellen: `AppRequests` (inkomende requests), `AppDependencies` (uitgaande calls), `AppTraces`
(logregels) en `AppExceptions`. Diensten onderscheid je via **`AppRoleName`** – `wetsanalyse-api`,
`wetsanalyse-frontend`, `wetsanalyse-graph-qa`. Alle drie dragen hetzelfde prefix, zodat één filter de
hele keten vangt; dat was niet altijd zo, want graph-qa heette tot 27 aug 2026 kaal `graph-qa` en viel
daardoor stil buiten ketenbrede queries. Elke span draagt daarnaast
`deployment.environment=<appName>`.

Drie valkuilen, alle drie een keer ingelopen:

- **De console-logs staan in `ContainerAppConsoleLogs_CL`**, met de kolommen `ContainerAppName_s` en
  `Log_s`. De tabel zónder `_CL` bestaat óók en is **altijd leeg** – een query daarop geeft netjes nul
  rijen in plaats van een fout, en is dus niet te onderscheiden van "er is niets aan de hand".
- **`Success == false` is niet hetzelfde als 5xx.** Application Insights rekent ook 4xx als
  niet-succesvol, dus een golf 401's presenteert zich als serverstoring. Wil je echte serverfouten,
  filter dan op `toint(ResultCode) >= 500`.
- **Health-probes domineren het volume.** Container Apps pollt `/health`, `/ready` en `/api/health`
  onophoudelijk; dat was ~95% van alle requests, waardoor beide straten op vrijwel hetzelfde getal
  uitkwamen en het echte verkeer erin verdronk. De dashboardqueries filteren ze daarom expliciet weg.

### Wat je in de errorlog aantreft, en wat het betekent

Gemeten op 27 aug 2026 over 24 uur, beide straten: **geen enkele echte applicatiefout**. Wat er wél
staat, staat er structureel – herken het voordat je gaat zoeken.

**Verreweg het meeste is OTLP-export, niet je applicatie.** Regels als `Failed to export span/logs/
metrics batch – HTTPConnectionPool(host='…-otel-collector', port=80): Connection refused` waren 353
van de 355 meldingen op acceptatie en 52 van de 56 op productie. Ze komen in **bursts rond een
deploy** (305 in het uur van de eerste uitrol, daarna 18, 20, 4) en zijn ertussenin afwezig.

Dat tijdstip is de aanwijzing: bij een deploy wordt de collector zélf opnieuw uitgerold, en tijdens
die wissel verliezen de draaiende apps kortstondig hun exportdoel. Het is nadrukkelijk **niet**
scale-to-zero – de collector staat bewust op `minReplicas: 1` (zie `main.bicep`, met de motivering
dat een exporter het na één poging opgeeft). Die verklaring stond hier eerst wél, en was fout.

Dat patroon is het signaal, niet het niveau. De SDK buffert en probeert opnieuw, dus je verliest
hooguit de eerste seconden telemetrie na een deploy. **Een burst na een uitrol is normaal; een
continue stroom is dat niet** – dán is de collector echt weg en is je observability stuk. Ze landen
als `error` omdat de OTel-SDK dat niveau kiest; dat is bewust zo gelaten, want een `warn` zou het
onderscheid tussen burst en stroom net zo min maken.

**`Run-proxy: actieve run niet op te halen`** (frontend, een enkele keer per dag) is een koude start
van graph-qa tegen de 10-secondentimeout van `frontend/app/api/annotatie/run/route.ts`. De gebruiker
merkt er niets van: de route geeft bewust géén `null` terug – dat zou "er loopt niets" betekenen,
een uitspraak die je hier niet kunt doen – en de client leest het als "onbekend" en zwijgt. Die
timeout niet verhogen: dan wacht de gebruiker een halve minuut op hetzelfde antwoord.

Zoek je dus een echte fout, sluit deze twee uit:

```kql
ContainerAppConsoleLogs_CL
| where TimeGenerated > ago(24h)
| extend j = parse_json(Log_s)
| extend niveau = tolower(tostring(j.niveau))
| where niveau in ('error', 'warn')
| where not(Log_s has_any ('otel-collector', 'exporting', 'export'))
| project TimeGenerated, ContainerAppName_s, niveau, bericht = tostring(j.bericht)
| order by TimeGenerated desc
```

Let op de vorm van dat filter: `has` matcht op **termen**, dus `'export'` vangt `exporting` niet —
vandaar dat beide in de lijst staan. Precies daarop liep de eerste versie van deze query mis.

> **graph-qa is meestal onzichtbaar, en dat klopt.** Hij draait met `minReplicas: 0`
> (`deploy/azure/main.bicep`), dus buiten gebruik zijn er nul replica's: geen liveness-probes, geen
> requests, geen telemetrie. Een leeg paneel betekent hier "er wordt niet gewerkt", niet "de meting is
> stuk" – in een etmaal zijn 9 à 16 requests normaal. De eerste vraag na stilte bevat bovendien een
> koude start; die telt mee in de p95, naast de LLM-tijd van de run zelf.

> **Houdbaarheid: de attributen zijn de pre-1.0 OTel-conventie.** `http_target`/`http_status_code`
> heten in de stabiele HTTP-semconv `http_route` en `http_response_status_code`, en de
> server-duurmetriek gaat van milliseconden naar `http.server.request.duration` in **seconden**. Bij
> een SDK- of collector-upgrade die de nieuwe conventie aanzet, verandert dus wat er binnenkomt – loop
> bij zo'n upgrade de queries in `deploy/azure/grafana/` na. Wie de overgang geleidelijk wil doen, kan
> tijdelijk `OTEL_SEMCONV_STABILITY_OPT_IN=http/dup` zetten: dan emitteert de SDK beide namen naast
> elkaar.
