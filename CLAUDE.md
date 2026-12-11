# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Wat dit project is

**Lex** is een agent-platform voor **Wetsanalyse**: het gestructureerd, brongetrouw en traceerbaar duiden van
Nederlandse wet- en regelgeving volgens de methode Wetsanalyse (Ausems, Bulles & Lokin) en het Juridisch
Analyseschema (JAS). Het draait als container apps op Azure: de **webapp met de werkplek**, de **wetsanalyse-api**
en de agent **Lex** (`tools/graph-qa/`) op de **BWB-kennisgraaf**, die de **BWB-importer** (`tools/bwb-import/`)
rechtstreeks uit overheid.nl vult.

Drie dingen gelden altijd, in elk onderdeel:

- **Brongetrouwheid is niet onderhandelbaar.** Werk alleen met letterlijk opgehaalde wettekst, citeer letterlijk,
  en houd elke markering, annotatie, begrip en regel herleidbaar naar artikel + lid + `bronreferentie` (jci-uri).
- **De AI produceert, de mens beoordeelt.** Lex stelt voor; de jurist accordeert, corrigeert of wijst af, en dat
  landt in een audit. Interpretatiekeuzes, twijfel en aannames worden expliciet gemaakt (geel, open punten), niet
  weggepoetst.
- **Code beslist, het model formuleert.** Routes, volgordes, offsets, ankers, bronnenlijsten, grounding en
  overzichten komen uit code; een model kiest een label, stelt iets voor of formuleert, en alleen in een
  afgebakende stap (ADR-001, ADR-010, ADR-016).

### Wat Lex kan (stand 12 dec 2026)

Alles begint in één gesprek in de werkplek; wat een beurt oplevert is een **artefact** (annotatie, werkgebied,
deelvraag, bronselectie, begrip(pen), regel(s), scenario('s), regie) dat naast het gesprek opent. De
werkgebiedpagina is **raadplegen**: lezen, bewerken en besluiten; zoeken en laten maken gaat via het gesprek.

| Methode-activiteit | Wat er staat | Waar de uitleg staat |
|---|---|---|
| Vragen over wetgeving | Antwoorden uit de graaf met grounding en sjablonen (ADR-008), overzichten, leesroutes | `docs/componenten/graph-qa.md` |
| 1 – werkgebied | Vraagkaarten (naam, startactiviteit, analysevraag, praktijkvoorbeeld, juridisch scenario, deelvragen, afbakening, zoekbereik, gebeurtenis) en aanvullen van een bestaand werkgebied | `docs/componenten/graph-qa.md` §*Lex stelt een werkgebied samen* |
| Bronselectie | Per deelvraag, stand bij de api (spoor J) | `docs/architectuur/bronselectie-per-deelvraag.md` |
| 2 – markeren en classificeren | De hybride annotatieketen in dertien JAS-klassen (ADR-001), één laag per bronnode; relaties tussen markeringen deels (ADR-011) | `docs/architectuur/annotatieketen.md`, `annotatie-bronnodes.md` |
| 3a – begrippen | Begripskaarten op annotatiepassages, voorstellen, relaties, opvolging, generieke begrippen (ADR-006), NL-SBB-projectie | `docs/componenten/api.md` §*Begrippen* |
| 3b – afleidingsregels | De regel als eigen object (ADR-018) met dragers, afgeleide regeltekst, poort, rekenen en open punten; Lex inventariseert en toetst, het opstellen is een proef | `docs/componenten/api.md` §*Afleidingsregels* |
| 1c/4a – scenario en controle | Juridische scenario's, herleiding, werkgebiedtoets, validatiegevallen | `docs/componenten/api.md` |
| Daarnaast | Regie over deelgesprekken (ADR-012), subagents (ADR-016), bronconnectors (ADR-013), en als proefvlag op acceptatie: eigen documenten en kennisbank (ADR-019), contenttoets, werkplaats | de ADR's in `docs/architectuur/` |

**Niet gebouwd:** de RegelSpraak-formalisering. Wat nog open staat, staat in `docs/PLAN.md` (tabel *Open sporen*).
De annotatiecontracten dragen `scope: "act2"`. Wetsanalyse (JAS) en wetsuitvoering (JRM) zijn **zuiver gescheiden**
(besluit 13 nov 2026; zie §*De methode-skills*).

## De onderdelen

Per onderdeel staat de werkinstructie in de eigen `CLAUDE.md`, draaien en configuratie in de `README.md`, en hoe
elk domein, elke keten en elk scherm werkt in `docs/componenten/`. Hieronder alleen wat je nodig hebt om het geheel
te overzien.

1. **`api/`** – headless FastAPI-backend met PostgreSQL en per-client bearer-auth; de **bron van waarheid** voor
   alles wat bewaard wordt: annotaties (`/v1/annotatie/*`, één laag per bronnode, append-only audit), gesprekken,
   login en gebruikers (de api is de identiteitsbron van de webapp), modelprofielen en modelkeuzes, tokenbudget,
   werkgebieden met deelvragen, bronselectie, begrippen, regels, open punten en scenario's, delegaties, documenten
   en de werkplaats. Gesprekken zijn **per gebruiker**; annotatielagen en werkgebieden zijn **gedeeld**, met wie
   wat deed in de audit. De api **projecteert** annotaties, begrippen en regels naar de kennisgraaf.
   → [`api/CLAUDE.md`](api/CLAUDE.md), [`docs/componenten/api.md`](docs/componenten/api.md)
2. **`frontend/`** – Next.js-webapp als BFF: de browser praat alleen met de eigen origin, tokens blijven
   server-side. De app **is de werkplek** (`/workbench`, de *Lex-pagina*); daarnaast annotaties, werkgebieden,
   begrippen en afleidingsregels in de sidebar, en een instellingenvenster als pop-up (`?instellingen=<tab>`, met de
   groep Aanpassingen: methodes, agents, connectors, modellen). Login met userid + wachtwoord (Auth.js), rollen
   `beheerder`/`analist`, `/setup` voor de eerste beheerder, zelfregistratie met goedkeuring, TOTP-2FA (verplicht
   voor beheer). Rijkshuisstijl met een eigen beeldmerk voor Lex. Een `/` in het invoerveld opent de commando's.
   → [`frontend/CLAUDE.md`](frontend/CLAUDE.md), [`docs/componenten/frontend.md`](docs/componenten/frontend.md)
3. **`tools/graph-qa/`** – de agent **Lex** (code, image en env-vars heten `graph-qa`): één LangGraph-graaf. De
   **ingang** kiest per beurt een route in code (klikken, vraagkaarten, overzichten, leesroutes, lijsten,
   commando's); anders beantwoordt de **centrale agent** (ADR-016; de supervisor is sinds 15 nov 2026 weg) de vraag
   zelf, met een getypeerde toollaag op de graaf, of draagt hij haar over aan een keten: de annotatieketen, de
   werkgebied-intake, de bronselectie, de taakagents (deelvragen, begrippen, annotatie, regels), subagents of een
   regie. Elk antwoord gaat door grounding. Eén provider: Anthropic via Azure AI Foundry. Een beurt start alleen via
   `POST /v1/runs` en draait bij de server; de browser kijkt mee (SSE).
   → [`tools/graph-qa/CLAUDE.md`](tools/graph-qa/CLAUDE.md), [`docs/componenten/graph-qa.md`](docs/componenten/graph-qa.md)
4. **`tools/bwb-import/`** – haalt de wettekst bij de BWB-repository van overheid.nl, valideert tegen de XSD's,
   parseert de structuur en schrijft RDF naar GraphDB (repository `inning`), per wet **idempotent** (named-graph
   `PUT`). Draait op Azure als twee jobs: de wekelijkse import en de graafwacht. → [`README`](tools/bwb-import/README.md)
5. **`packages/bronmodel/`** – gedeeld Python-pakket (`wetsanalyse-bronmodel`) voor api én graph-qa: bronboom,
   snapshot-ID's, teksthashes, tekstankers (offsets in Unicode-codepoints) en de registers die beide kanten delen
   (connectors, lijsten, modelkeuzes, plugins, rang). Een wijziging erin bouwt en test beide.
   → [`README`](packages/bronmodel/README.md)
6. **De kennisgraaf** – GraphDB 11.4 (`deploy/azure/main.bicep`) met de **ingebouwde MCP-server** op `/mcp`; Lex
   bevraagt hem daarmee. Naast de wetten staan er de **JAS-annotatielagen** (`urn:jas:graph:v2:<laag-id>`, W3C Web
   Annotation) en de **begrippen** per werkgebied als NL-SBB (`urn:wa:graph:werkgebied:<id>`); die schrijft
   **alleen de api**, als projectie van Postgres, en hij bouwt ze na een GraphDB-herstart zelf terug. De opslag is
   **niet-persistent** maar reproduceerbaar uit overheid.nl. Het RDF-model staat in `docs/ontologie/` (gegenereerd).
7. **De methode-skills** (`.claude/skills/`) en de **agentprofielen** (`.claude/lex-agents/`) – build-input van
   graph-qa; zie §*De methode-skills*.

**Beveiligingsgrens van de graaf.** GraphDB draait zonder eigen security: `external: false` is de enige
beveiliging (een guard in `poort.yml` bewaakt het). Wie de graaf van buiten wil bevragen, zet op acceptatie de
**MCP-proxy** aan (`azure-infra` → `graphdb_proxy: true`: een nginx die alleen `/mcp` doorlaat met een
bearer-token); weghalen gaat met de actie `mcp-proxy-afbreken`. Zie `deploy/azure/README.md` §*Beveiliging*.

### Ondersteunende tools

- **`tools/wetsanalyse-admin-mcp/`** – stdio-MCP die de admin-API (`/v1/admin/*`) als tools ontsluit. Op acceptatie
  heeft de api daarvoor een publieke ingress (`apiExtern`); op productie niet.
- **`tools/graph-qa/agent/mcp_server.py`** – stdio-MCP (`graph-qa-mcp`, `mcp`-extra) met de **getypeerde toollaag**
  van Lex (`tools/list` = `anthropic_schemas()`, `tools/call` = `dispatch()`), zodat een externe agent dezelfde
  tools krijgt in plaats van kale SPARQL.
- **`tools/wetsanalyse-acceptatie-mcp/`** – stdio-MCP die de webapp op acceptatie bedient zoals een gebruiker (via
  de BFF, met een accounttoken `wa_pat_…`), voor de acceptatietests met de Claude Code-subagents in
  `.claude/agents/`; scenario's en briefing in `docs/acceptatie/`.
- **`tools/lex-bench/`** en `docs/lex-bench/` – de benchmark van Lex tegen een teamverwachting (plan-lex-bench).
- **`tools/nl-sbb-begrip/`** – side project zonder CI: één NL-SBB-definitie als losse bestanden.

MCP-registraties, URL's en tokens horen **machine-lokaal** (`claude mcp add`, `.claude/settings.local.json`, beide
gitignored), nooit in de repo: die is publiek.

## Werkafspraken

- **De onderdelen hangen via projectrelatieve paden samen**, geen monorepo-build: `packages/bronmodel` is een
  path-dependency van api en graph-qa, de skills zijn build-input van graph-qa, en de projectroot is de
  Docker-buildcontext van api en graph-qa. Na hernoemen of verplaatsen van de projectmap: `claude mcp list`.
- **De repo is publiek.** Geen hostnamen, interne IP's, machinenamen, tokens of materiaal van derden
  (`geen-omgevingsgegevens.yml` faalt erop). Het boek *Wetsanalyse*, de BRM-readers en de RegelSpraak-PDF's zijn
  lokaal-only; de `.gitignore`-regels staan op de **vorm** (`docs/**/*.pdf`, `docs/**/*.pages.md`,
  `docs/**/wetsanalyse-boek.md`). Controleer na een wijziging aan die regels met `git check-ignore -v <pad>`.
- **Er is geen dev-omgeving.** Acceptatie is de proeftuin: mergen naar `master` rolt daarheen uit.
- **Documentatie hoort bij de wijziging.** Een harde regel die niet gebroken mag worden, gaat in de `CLAUDE.md` van
  het onderdeel; hoe een feature werkt in `docs/componenten/<onderdeel>.md`; draaien en configuratie in de
  `README.md`; een besluit in een ADR; de stand van een spoor in `docs/PLAN.md`. Meetbestanden in
  `docs/architectuur/metingen/` zijn bewijs en wijzig je achteraf niet.

## Veelgebruikte commando's

Per onderdeel gelden eigen commando's – zie de `CLAUDE.md`/`README.md` van `api/`, `frontend/`, `tools/graph-qa/`,
`tools/bwb-import/` en de MCP-tools.

- Testpoort lokaal activeren (eenmalig per kloon): `git config core.hooksPath .githooks`. De pre-push-hook draait
  eerst de **snelle poort** (`scripts/snelle_poort.sh`, ±1 minuut: de registertests van wat je raakt), dan
  `scripts/sonar_lokaal.py` als melding, en dan de volle suites van wat je raakt. `SKIP_HOOK=1` slaat alleen de volle suites over,
  `SKIP_HOOK=alles` alles, `SKIP_SONAR=1` de Sonar-meting. Een nieuwe registertest hoort in de lijst van zijn
  onderdeel in het script (`tests/poort/test_snelle_poort.py`).
- De kruistests (contracten tussen de onderdelen, alleen stdlib): `scripts/kruistests.sh`.
- Na een wijziging aan een skill of agentprofiel: `cd tools/graph-qa && uv run python scripts/genereer_jas_klassen.py`
  (`--check` is wat CI draait; zie §*De methode-skills*).
- Het kwaliteitsrapport lokaal: `uv run scripts/kwaliteit.py`; de dekking op nieuwe code zoals Sonar hem meet:
  `uv run scripts/sonar_lokaal.py`.
- Na een wijziging aan de T-Box, een shape of een vocabulaire: `tools/graph-qa/scripts/genereer_ontologie_docs.py`
  (en de versie in `docs/ontologie/versies.json` met een regel in `CHANGELOG.md`).
- Sessie-MCP-gezondheid vanuit de projectroot: `claude mcp list`.

## De methode-skills

Drie skills in `.claude/skills/`:

- **`wetsanalyse/`** (skillversie 4.2, methodeversie 3.1) – de methode met het JAS: werkgebied, bronselectie, de
  dertien klassen, fragmentgrenzen, relaties, het volg-beleid voor verwijzingen, begrippen (NL-SBB), afleidingsregels
  (3b), het juridisch scenario en het analysedossier. `SKILL.md` is de router (een tabel *Wat ga je doen?* per
  activiteit A–F); de uitwerking staat één niveau diep in `references/`.
  `references/jas-klassen-referentie.md` is de bron voor de code en volgt `docs/wetsanalyse/wetsanalyse-rijk/H2-JAS.md`
  met regelverwijzingen – verzin er geen klassen bij. Materiaal uit het boek en de BRM-readers staat er alleen in
  eigen woorden in.
- **`wetsuitvoering/`** – het Juridisch Referentiemodel (JRM 2, BZK, W3C-licentie; bron in
  `docs/wetsanalyse/wetsuitvoering/`): aktes, rechtsgevolgen, juridisch relevante feiten. Nog aan geen rol van Lex
  gekoppeld (`"rollen": {}`), tot er een meting is (ADR-010, ADR-014 §7).
- **`contenttoets/`** – een content toetsen tegen de bron; de plugin achter de proefvlag `contenttoets`.

**Wetsanalyse en wetsuitvoering zijn zuiver gescheiden** (`docs/architectuur/plan-methodes-scheiden.md`): eigen
skill, tools, workflows, profielen en resultaatvorm. De annotatieketen, de annotatie-UI en de JAS-tools zijn alleen
van wetsanalyse; een nieuwe methode levert nooit JAS-markeringen. Het juridisch scenario hoort bij wetsanalyse
(besluit 7 dec 2026). `tools/graph-qa/tests/methode/test_methodes_gescheiden.py` maakt vermenging rood.

**De skill draagt de methode, het platform voert hem uit.** De skill bevat geen uitvoerbare werkstroom. De
klasse-*namen*, kleuren en volgorde staan in `api/app/jas_klassen.py` (met `frontend/lib/jas.ts` en een drift-test),
zodat het productie-image geen skill hoeft te dragen. De inhoudelijke duiding komt uit de skill, en daaruit zijn
**gegenereerd** (één aanroep: `scripts/genereer_jas_klassen.py`, dat de andere generatoren meedraait; bewerk de
markdown/JSON, nooit de Python – dan faalt de test):

| Gegenereerd | Bron | Generator |
|---|---|---|
| `tools/graph-qa/agent/jas_klassen.py`, `jas_toelichting.py` | de klassenreferentie | `genereer_jas_klassen.py` |
| `tools/graph-qa/agent/methodepakket.py` | `agentrollen.json` + `references/agentrollen.md` | `genereer_methodepakket.py` |
| `tools/graph-qa/agent/agentprofielen.py` | `.claude/lex-agents/<naam>.md` (de profielen van Lex; `.claude/agents/` is van het acceptatieteam) | `genereer_agentprofielen.py` |
| `tools/graph-qa/agent/bronpakket.json` | elke skill en elk profiel, met hash (ADR-016 §B1) | `genereer_bronpakket.py` |
| `api/app/jas_relaties.py`, `frontend/lib/jasRelaties.ts` | `relaties.json` (ADR-011) | `genereer_jas_relaties.py` |
| `api/app/jas_begripverwachting.py`, `frontend/lib/jasBegripverwachting.ts` | `begripverwachting.json` | `genereer_begripverwachting.py` |
| `api/app/jas_regelgaten.py` | `regelgaten.json` (ADR-018) | `genereer_regelgaten.py` |
| `api/app/jas_operatoren.py`, `tools/graph-qa/agent/jas_operatoren.py` | `operatoren.json` | `genereer_operatoren.py` |
| `api/app/jas_startactiviteiten.py`, `tools/graph-qa/agent/jas_startactiviteiten.py`, `frontend/lib/jasStartactiviteiten.ts` | `references/startactiviteiten.json` | `genereer_startactiviteiten.py` |

Omdat de skills build-input zijn, draait `poort` de graph-qa-suite ook bij een PR die alleen skill-markdown raakt,
en bouwt `graph-qa-docker-publish.yml` op `.claude/skills/**` en `.claude/lex-agents/**`
(`tests/poort/test_build_inputs.py` bewaakt dat poort, hook en publish dezelfde mappen kennen).

**Een wijziging van de tekst tussen de methodemarkers verandert het gedrag van Lex** en vraagt een meting (ADR-010,
P19); de herinrichtingen van de skill lieten die tekst byte-gelijk.

## Uitrollen en de poort

Twee straten op Azure Container Apps, in één resource group, gescheiden door `appName`:

| straat | wanneer | `appName` | poort ervoor |
|---|---|---|---|
| **acceptatie** | elke merge naar `master` | `wetsanalyse` | geen – automatisch |
| **productie** | een tag `v*` | `wetsanalyse-prd` | required reviewer op de GitHub-environment |

Wat je bij een wijziging moet weten; de volledige beschrijving van alle workflows, de guards van de poort, het
kwaliteitsrapport en de infra staat in **[`docs/ontwikkelstraat.md`](docs/ontwikkelstraat.md)**, de runbooks in
**[`deploy/azure/README.md`](deploy/azure/README.md)**.

- **De verplichte check is `poort`** (`poort.yml`, zonder `paths`-filter). Hij draait parallel per onderdeel, met één
  aggregaatjob `poort`; **een nieuwe job hoort in de `needs` van `poort`** (`tests/poort/test_poort_parallel.py`).
  Hij draait alleen de suites die de PR raakt (`*.md` telt niet mee, behalve onder `.claude/skills/` en
  `.claude/lex-agents/`; `packages/bronmodel/` triggert api én graph-qa), plus altijd `scripts/kruistests.sh`.
- **SonarQube Cloud is een poort**: ≥ 80% dekking op nieuwe code. Meet het vóór de push met
  `uv run scripts/sonar_lokaal.py`.
- **Het kwaliteitsrapport** (ruff, dekking, mypy, shellcheck, hadolint, knip, axe) houdt niets tegen, maar **wat
  nieuw is in je eigen wijziging ruim je op**. Ophalen: zie `docs/ontwikkelstraat.md` §*Het kwaliteitsrapport*.
- **Een nieuwe proefvlag** staat default uit in de bicep en alleen op acceptatie aan, in `azure-infra.yml` achter de
  ene conditie die `scripts/acceptatievlaggen.py` (job `guards` van `poort.yml`) herkent; zet hem in `VLAGGEN`.
- **Productie krijgt het geteste artefact**: `promote.yml` bouwt niets en neemt de digests over die op acceptatie
  draaien; voor een release moeten alle vier de images van de getagde commit zijn.
- **Geen workflow-job die op `merged == true` wacht** (onderdrukt na een `GITHUB_TOKEN`-merge; `bouwwacht.yml` meet
  daarom de toestand). Publish-workflows houden `concurrency` met `cancel-in-progress: false`.
- **Een app in `rollback.yml`** vraagt `maxInactiveRevisions: 5` in `main.bicep`. Elke uitrol wacht via één
  composite action (`.github/actions/wacht-op-revisie`) op een gezonde revisie en een rooktest; geen eigen kopie van
  die lus.
- **Infra blijft handmatig** (`azure-infra.yml`, default `wat-if`). De applicatie-secrets roteren niet bij een
  infra-deploy (`llm-config-secret` is de Fernet-sleutel voor API-keys en 2FA-secrets). Zonder
  `GRAPHDB_LICENSE_B64` komt de graaf read-only op.

## Observability

API, frontend en graph-qa emitteren gestructureerde JSON-logs en sturen OpenTelemetry naar een configureerbaar
OTLP-endpoint (`OTEL_EXPORTER_OTLP_ENDPOINT`; leeg = alleen logs). Op Azure gaat dat via een collector per straat naar
Application Insights; Grafana leest beide straten. Eén trace-id verbindt frontend → api → graph-qa, maar **dat gaat
niet vanzelf**: `@vercel/otel` zet geen `traceparent`, dus de frontend injecteert hem zelf (`frontend/lib/trace.ts`).
**Een BFF-route die zelf fetcht, gebruikt `metTrace()`**; vergeet je het, dan faalt het stil. Een nieuwe placeholder in
het Grafana-dashboard vul je in beide `replace()`-ketens van `deploy/azure/grafana.bicep` in. Alles verder: [`docs/observability.md`](docs/observability.md).

## Documentatie

[`docs/README.md`](docs/README.md) is de **wegwijzer**: welk document bron van derden is, welke specificatie met de
code meebeweegt, welk plan mag verouderen, en de lijst ADR's met hun stand. De belangrijkste:

- `docs/componenten/` – hoe elk domein van de api, elke keten van Lex en elk scherm van de frontend werkt.
- `docs/ontwikkelstraat.md` – workflows, de poort, het kwaliteitsrapport, infra.
- `docs/architectuur/adr-*.md` – de besluiten. Lees vóór je eraan werkt: ADR-001 (de annotatieketen; welke kennis in
  regels en tests hoort in plaats van in prompts), ADR-010 en ADR-016 (de agentarchitectuur en de centrale agent),
  ADR-018 (afleidingsregels), ADR-020 (rang en geldigheid in het bronmodel).
- `docs/architectuur/annotatie-bronnodes.md` en `annotatieketen.md` – het contract van de annotatielagen en hoe de
  keten nu werkt; `bronselectie-per-deelvraag.md`.
- `docs/architectuur/metingen/README.md` – het meetlogboek: welke meting bij welke code hoort.
- `docs/PLAN.md` – het **enige plan**: de sporen met hun stand en de open keuzes. Lees spoor E vóór je aan retrieval
  of grounding werkt.
- `docs/wetsanalyse/` – het bronmateriaal van de methode (`wetsanalyse-rijk/H2-JAS.md` is de gezaghebbende
  klassenindeling) en de referentiesets.
- `docs/ontologie/` – de gegenereerde referentie van de ontologieën in de graaf.
- `docs/observability.md`, `docs/schrijfrichtlijn-lex.md` (de toon van Lex; zijn identiteit staat in
  `tools/graph-qa/agent/prompts.py`), `docs/acceptatie/` (de acceptatietests).
