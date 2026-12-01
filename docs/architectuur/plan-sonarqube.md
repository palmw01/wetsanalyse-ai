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

## Regels

- **Een fix is generiek.** Eén mechanisme voor een groep, geen uitzondering per bestand.
- **Accepteren in Sonar mag alleen met reden**, vastgelegd in de PR. Het geldt alleen waar de bevinding aantoonbaar
  niet van toepassing is, bijvoorbeeld een bind op `0.0.0.0` in een container achter de ingress. Een besluit dat de
  inrichting raakt, legt de hoofdsessie eerst voor aan de gebruiker.
- **Geen gedragswijziging zonder test die het oude gedrag vastlegt.**
- **Meet na elke fase opnieuw** via de publieke API:
  `https://sonarcloud.io/api/issues/search?componentKeys=palmw01_wetsanalyse-ai&resolved=false&facets=rules`.
