# Plan: de bevindingen van SonarQube Cloud oplossen

Soort: *plan* · 26 november 2026 · prioriteit 1 (besluit gebruiker 26 nov 2026)

SonarQube Cloud analyseert de repo: organisatie `palmw01`, project `palmw01_wetsanalyse-ai`, plan OSS. Dat gebeurt bij
elke push naar master en bij elke PR. Wat broncode is, wat test is en wat erbuiten valt, staat in
`sonar-project.properties`.

**Analyse vanuit CI (1 dec 2026).** De automatische analyse van SonarQube Cloud kan geen dekking of externe rapporten
inlezen. Daarom draait de scanner in CI: de job `sonar` in `poort.yml`, na alle testjobs. `scripts/sonar_dekking.py`
zet hun meting om (paden vanaf de projectroot) en levert:

- **testdekking** van api, graph-qa en bwb-import (Cobertura; `bronmodel` meet mee bij de onderdelen die hem
  gebruiken), de frontend (vitest) en de acceptatie-MCP (`node --test`, LCOV);
- **testresultaten** van pytest (junit, alleen zichtbaar op master);
- **externe bevindingen**: ruff met `ruff.toml`, ESLint van de frontend, en een Trivy-scan van de repo (kwetsbare
  dependencies in de lockfiles en secrets, HIGH en CRITICAL) als SARIF;
- de **projectversie** uit de laatste tag `v*`, zodat "nieuwe code" op master telt sinds de vorige release.
- de **scripts in de projectroot** (`scripts/`) krijgen dekking uit de kruistests (`KRUIS_DEKKING`), die `tests/poort`
  draaien.

De scanner analyseert de hele repo (*new analysis scope*): `sonar.sources` en `sonar.tests` hebben geen effect meer, en
hij deelt de repo op in modules, één per `pyproject.toml`. De reikwijdte staat daarom in `sonar.exclusions`, en de
rapporten gaan absoluut mee als scannerargumenten (`sonar-dekking/scanner.args`): een relatief pad leest Sonar per
module.

Op een PR meet de poort alleen de suites die de PR raakt, en dat is precies de nieuwe code waarop de gate toetst. Op
een push naar master draait de poort alle suites. Twee dingen staan buiten de repo: in SonarQube Cloud staat
*Automatic Analysis* uit (Administration → Analysis Method), en de repo heeft het secret `SONAR_TOKEN`. Zonder token
slaat de scan zich over (een fork, of Dependabot). De admin-MCP heeft nog geen tests en dus geen dekking.

## Nulmeting (26 nov 2026, vóór de configuratie)

397 open issues: 193 security, 197 reliability, 60 maintainability. Eén issue kan meer dan één kwaliteit raken.
Daarvan zijn 14 blockers. De grootste groepen:

| regel | aantal | wat |
|---|---|---|
| `pythonsecurity:S8707` | 83 | path injection, vooral CLI-scripts met een pad uit `argv` |
| `python:S8786`, `typescript:S8786` | 72 | regexen met niet-lineaire backtracking (ReDoS) |
| `githubactions`/`docker` S8541, S8544, S6505, S8543 | ±60 | installatie zonder gepinde hashes of met install-scripts |
| `typescript:S6848`, `Web:S6845`, S9379, S6853 | ±30 | toegankelijkheid van de werkplek |
| `azureresourcemanager:S6378`, S6382 | 16 | managed identity, clientcertificaten |

`docs/architectuur/metingen/` valt bewust buiten de analyse. Die scripts zijn bewijs en worden achteraf niet
gewijzigd.

## Fasen

Elke fase is een eigen PR, of een kleine stapel, door de volledige poort: suites, kruistests en browserregressie. De
hoofdsessie bundelt en volgt de uitrol naar acceptatie.

| fase | wat | risico voor Lex | hoe het veilig blijft |
|---|---|---|---|
| **F0** | configuratie: `.github` en `tools/graph-qa/eval` erin, metingen eruit; dit plan | geen | – |
| **F1** | blockers en echte beveiliging: XSS in de begrippenexport, script-injectie in `rollback.yml`, CORS-volgorde, invariante returns, oneindige testlus, test zonder assert | laag | per fix een test die het lek eerst aantoont |
| **F2** | supply chain: `pip`/`npm` met hashes en zonder install-scripts, in workflows en Dockerfiles | laag (raakt de images) | build, Trivy-poort en uitrolpoort op acceptatie |
| **F3** | path injection: één gedeelde padcontrole in plaats van 83 losse fixes | laag | tests op de helper en op elk script dat hem gebruikt |
| **F4** | regexen (ReDoS) in onder meer de detectoren, de verwijzingsherkenning en de citaatcontrole | **hoog** | eerst karakteriseringstests op echte wettekst, dan herschrijven; daarna de annotatie-eval en een lichte meting op acceptatie (ADR-010) |
| **F5** | UI-toegankelijkheid en kleine reliability-issues | middel (UI) | browsertests en screenshots |
| **F6** | Azure-bicep: managed identity en clientcertificaten | – | **geparkeerd** (besluit gebruiker 26 nov 2026): de Azure-inrichting blijft ongewijzigd, want de gebruiker kan er zelf niet bij. De bevindingen blijven open en tellen niet mee voor F7 |
| **F7** | de quality gate als verplichte check in `poort` | – | **gedaan** (1 dec 2026, besluit gebruiker): de job `sonar` wacht op een PR op de gate (`sonar.qualitygate.wait`) en `poort` wacht op `sonar`. Op master is de gate een meting: daar telt "nieuwe code" sinds de vorige release, en de eerste scan (1 dec) gaf 73,8% dekking op een week werk van vóór de meting. De gate toetst nieuwe code, dus het ene open issue van daarvoor houdt niets tegen. De gate blijft *Sonar way*, met ≥ 80% dekking op nieuwe code (besluit gebruiker 1 dec 2026); de browserregressie telt niet mee voor dekking, dus een wijziging aan de UI krijgt een vitest-test |

## Fase 2: de kwaliteit omhoog (vanaf 1 dec 2026)

Prioriteit 1 (besluit gebruiker 1 dec 2026: "dit moet beter"). De eerste volledige scan van master liet de rest zien
die de automatische analyse niet kon meten.

### Stand (1 dec 2026, master `f2be50b9`)

| meting | stand | doel |
|---|---|---|
| quality gate master | rood: 73,8% dekking op nieuwe code (< 80%) | groen |
| dekking | **71,1%** (17.490 van 82.708 regels ongedekt) | **≥ 85%** |
| open issues | **52** | **0**, op aantoonbaar niet-toepasselijke na (met reden) |
| duplicatie | 0,2% | < 3% (gehaald) |

**Waar de ongedekte regels zitten.** Meer dan de helft zit in één map:

| map | dekking | ongedekt | waarom |
|---|---|---|---|
| `frontend/components` | 0,9% | **10.361** | de componenten (213 `.tsx`) draaien alleen in de browserregressie (51 Playwright-scripts), en die meet geen dekking. vitest test alleen `*.test.ts` in de node-omgeving |
| `tools/graph-qa/eval` | 65,6% | 2.520 | meetharnas; deels eenmalige meetscripts |
| `tools/graph-qa/agent` | 94,6% | 1.586 | – |
| `api/app` | 95,1% | 921 | – |
| `frontend/lib` | 87,5% | 593 | – |
| `tools/graph-qa/scripts` | 75,8% | 295 | generatoren |
| `tools/wetsanalyse-acceptatie-mcp` | 84,8% | 229 | – |
| `scripts` | 65,9% | 198 | poortgereedschap |

**De issues.** 10 Trivy-kwetsbaarheden in de admin-MCP (opgelost in palmw01/wetsanalyse-ai#1995), 38× ruff `C901`
(complexiteit > 15: 25 in `agent/`, 10 in `eval/`, 3 in scripts), 2× `F401` (ongebruikte import), 1× `F811`
(`api/app/diagram.py`) en 1× `S8786` (regex met backtracking, `jas_pipeline/relaties.py:930`).

**De gate op master.** "Nieuwe code" telt sinds de vorige versie (`v1.18.1`), dus ook de week werk van vóór de
dekkingsmeting. Op een PR toetst de gate alleen de wijziging, en daar houdt hij tegen; op master is hij sinds
palmw01/wetsanalyse-ai#1994 een meting.

### Stappen

Elke stap is een eigen PR door de volledige poort en de gate. Stappen zonder gedeelde bestanden lopen parallel, elk in
een eigen sessie.

| stap | wat | opbrengst | risico voor Lex | hoe het veilig blijft |
|---|---|---|---|---|
| **G1** | de kleine issues: `F401` ×2, `F811`; #1994 en #1995 mergen | −13 issues | geen | de suites |
| **G2** | **dekking van de browserregressie meten**: een preload (`NODE_OPTIONS=--import`) die `chromium.launch` van Playwright omhult en per pagina de V8-dekking verzamelt, omgezet met de sourcemaps van `next dev` naar LCOV van `frontend/**` (bv. `monocart-coverage-reports`), per shard bewaard en samengevoegd door `scripts/sonar_dekking.py`. De 51 testscripts veranderen niet | dekking ~71% → **~85%** (schatting: 70% van de componenten geraakt) | geen (alleen meten) | de browserregressie blijft zoals hij is; zonder de vlag meet niets |
| **G3** | de componenten die de browserregressie niet raakt (na G2 zichtbaar; nu op 0%: `admin`, `aanpassingen`, `instellingen`, `account`, `auth`, `rondleiding`): componenttests met vitest, `happy-dom` en `@testing-library/react` (staan al in de devDependencies) voor `*.test.tsx` | richting **≥ 85%** op `frontend` | laag | tests voegen alleen toe |
| **G4** | complexiteit in `tools/graph-qa/agent/` (25× `C901`) en de regex `S8786`, in kleine stapels per module (jas_pipeline, nodes, tools, beurt/kaart) | −26 issues | **hoog**: dit is het gedrag van Lex | per functie eerst een karakteriseringstest; alleen extract-function, geen gedragswijziging; bij `jas_pipeline` daarna de annotatie-eval (ADR-001, ADR-010) |
| **G5** | `tools/graph-qa/eval`, `tools/graph-qa/scripts`, `api/scripts` en `scripts/`: de complexiteit (13× `C901`) en de dekking | −13 issues, dekking eval 66% → ≥ 80% | laag (meetgereedschap) | tests op de rekenregels; de bevroren meetscripts in `docs/architectuur/metingen/` blijven buiten |
| **G6** | de gate op master groen: na G1–G5 een release `v*`, waarmee "nieuwe code" opnieuw begint; daarna houdt de gate op elke PR ≥ 80% vast | gate master groen | – | – |

**Parallel.** G2 (frontend-meting, `poort.yml`, `scripts/sonar_dekking.py`), G4 (`tools/graph-qa/agent/`) en G5
(`eval/`, scripts) raken elkaar niet. G3 volgt op G2, omdat pas dan zichtbaar is welke componenten echt ongedekt zijn.
G1 is klein en gaat eerst.

**G2 – uitkomst (1 dec 2026, PR #2001).** De preload `scripts/browserdekking.mjs` (`NODE_OPTIONS=--import`, alleen met
`BROWSERDEKKING`) meet per pagina de V8-dekking; `monocart-coverage-reports` (3.3.1, gepind) zet die met de sourcemaps
van `next dev` om naar LCOV van `frontend/**`, één `lcov-<n>.info` per shard (artefact `dekking-frontend-browser-<n>`).
`scripts/sonar_dekking.py` telt die bij de LCOV van vitest op (`LCOV_ERBIJ`, `voeg_lcov_samen`).

- **De sourcemaps van Turbopack zijn betrouwbaar**: in de proef (één test, 15.077 regelrecords in 313 bestanden) viel
  geen regel voorbij het einde van zijn bronbestand, en de treffers lagen op de juiste regels. Een geïnstrumenteerde
  build (istanbul) is niet nodig.
- **Samenvoegen**: vitest meldt elk component dat het nooit laadde met al zijn regels op 0, en telt regels anders dan
  de browsermeting. Een record zonder één geraakte regel valt daarom weg als een ander rapport hetzelfde bestand wél
  raakte; zonder die regel zakte `components` van 81% naar 70%.
- **Alleen de client-kant**: Server Components en route handlers draaien in `next dev` zelf en tellen niet mee.

| | vóór (master, 1 dec) | na (PR #2001) |
|---|---|---|
| project (Sonar) | 71,1% | **86,3%** |
| `frontend` (Sonar) | 38,2% | **79,5%** |
| `frontend/components` | 0,9% (10.361 van 10.516 ongedekt) | **80,7%** (1.895 van 9.799 ongedekt)¹ |
| `frontend/lib` | 87,5% | 94,0%¹ |

¹ Uit de LCOV van de run zelf (vitest en de vier shards samen, zoals `sonar_dekking.py` ze samenvoegt); Sonar toont
op een PR alleen de gewijzigde bestanden per map. Sonar telt iets meer regels (ook bestanden zonder enige meting), dus
`frontend` ligt daar lager dan de som hier (86,5%).

**Voor G3**: het laagst per map van `components/`: `bronnen` en `regels` (0%), `auth` (22%), `aanpassingen` (65%),
`admin` (71%), `account` (74%); in absolute regels het meest in `werkplek` (472 ongedekt) en `werkgebieden` (389).

**G5, de stand** (palmw01/wetsanalyse-ai#1999 voor `eval/`, palmw01/wetsanalyse-ai#2000 voor de scripts). `C901` is 0
in `eval/`, `tools/graph-qa/scripts/` en `api/scripts/` (was 12): extract-function, met eerst een test die het oude
gedrag vastlegt (het rapport van de invorderingsproef en de uitvoer van `bronselectie_model_meting.main` byte-gelijk).
Besluit gebruiker (1 dec 2026): negen eenmalige meetscripts in `eval/` staan in `sonar.coverage.exclusions` (ze draaien
model, graaf of overheid.nl, of starten zichzelf als worker; hun uitkomst staat in `docs/architectuur/metingen/`);
`tests/poort/test_sonar_dekkingsuitsluitingen.py` eist dat elke uitsluiting een bestaand los meetscript in `eval/` is.

| map | dekking voor (master `f2be50b9`) | na |
|---|---:|---:|
| `tools/graph-qa/eval` | 65,6% (2.520 ongedekt) | 73,9% zonder uitsluitingen (PR-analyse, 1.882 ongedekt); met de negen uitsluitingen ≈ 83% (berekend), en daarna nog `lex_bench_review` 67% → 92% |
| `tools/graph-qa/scripts` | 75,8% (295 ongedekt) | 93,3% (82 ongedekt) |
| `scripts` | 65,9% (198 ongedekt) | lokaal: `kwaliteit.py` 58% → 97%, `pytest_shard.py` 48% → 100% |

**Besluiten die nog open staan** (de hoofdsessie legt ze voor):

- G2: als de sourcemaps van `next dev` (Turbopack) de componenten niet betrouwbaar terugleggen, een geïnstrumenteerde
  build (istanbul) in de browserregressie. Dat kost CI-tijd.

## Regels

- **Een fix is generiek.** Eén mechanisme voor een groep, geen uitzondering per bestand.
- **Accepteren in Sonar mag alleen met reden**, vastgelegd in de PR. Het geldt alleen waar de bevinding aantoonbaar
  niet van toepassing is, bijvoorbeeld een bind op `0.0.0.0` in een container achter de ingress. Een besluit dat de
  inrichting raakt, legt de hoofdsessie eerst voor aan de gebruiker.
- **Geen gedragswijziging zonder test die het oude gedrag vastlegt.**
- **Meet na elke fase opnieuw** via de publieke API:
  `https://sonarcloud.io/api/issues/search?componentKeys=palmw01_wetsanalyse-ai&resolved=false&facets=rules`.
