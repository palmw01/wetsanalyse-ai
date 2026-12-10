# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Wat dit project is

Een **agent-platform** voor **Wetsanalyse**: het gestructureerd, brongetrouw en traceerbaar duiden
van Nederlandse wet- en regelgeving volgens de methode Wetsanalyse (Ausems, Bulles & Lokin) en het
Juridisch Analyseschema (JAS). De kern is een gedeployde dienst – de **wetsanalyse-API**, de
**webapp met de werkplek** en de eigen **QA/annotatie-agent (`tools/graph-qa/`, **Lex**)** op de
**BWB-kennisgraaf** – die als container apps op Azure draait. De graaf wordt gevuld
door de **BWB-importer** (`tools/bwb-import/`), die de wettekst rechtstreeks bij overheid.nl ophaalt.

Brongetrouwheid is niet onderhandelbaar: werk alleen met letterlijk opgehaalde wettekst, citeer
letterlijk, en houd elke markering/annotatie herleidbaar naar artikel + lid + `bronreferentie`
(jci-uri). Het platform is een hulpmiddel voor de jurist, geen vervanger – de AI produceert, de mens
beoordeelt en corrigeert; interpretatiekeuzes (incl. twijfel en aannames) worden expliciet gemaakt in
plaats van schijnzekerheid.

> **Activiteit 1 in het gesprek (PLAN spoor F).** "Kunnen we een werkgebied samenstellen?" of "ik wil
> een wetsanalyse uitvoeren" laat Lex het werkgebied bepalen met vraagkaarten in de volgorde van de
> methode – naam, startactiviteit a (aanleiding, context, doel), de typologie (b, mag overslaan), analysevraag, praktijkvoorbeeld, het
> juridisch scenario (de opzet van Lex uit het praktijkvoorbeeld, G10c), deelvragen (gekoppeld aan de stappen), wat valt erbuiten, de regeling(en) waarin we zoeken (het zoekbereik, een eigen veld) en de gebeurtenis –
> en een samenvatting met *Aanmaken*; daarna staat het werkgebied bij Werkgebieden en in een eigen paneel naast het
> gesprek, en gaat Lex meteen door met de bronselectie per deelvraag (4 nov 2026: het werkgebied legt vast wát je
> onderzoekt, de bronselectie welke bronnen – je kiest ze één keer, als voorstel in het paneel).
> Alles wat er ligt is de context van Lex: elk voorstel krijgt het hele dossier, en in een gesprek
> binnen een werkgebied krijgt Lex het dossier ook mee (`agent/werkgebied_context.py`). Een **bestaand**
> werkgebied vult Lex met dezelfde vraagkaarten aan ("kun je het praktijkvoorbeeld toevoegen?", *Vul het
> dossier aan*, of *Vraag Lex* bij een leeg veld): alleen de dossiervelden, vooringevuld, een samenvatting
> toen → nu, en pas na *Opslaan* een wijziging van het werkgebied. Deelvragen en bronnen blijven bij de
> deelvragen-agent; een praktijkvoorbeeld verzint Lex niet.

> **De bronselectie per deelvraag (PLAN spoor J).** "Help mij de bronnen bij dit werkgebied te bepalen" laat
> Lex de deelvragen één voor één afwerken: een compact kaartje per fase (de kernbepalingen, wat eraan hangt) dat naar het
> paneel verwijst, waar je de tekst leest en opneemt of uitsluit (*Klaar* gaat verder), dan afronden,
> en *Hoe wil je verder?*. De stand per deelvraag (niet gestart, in behandeling, voorlopig afgerond, beoordeeld)
> staat bij de api, niet in het gesprek, dus een tussenvraag, herladen of een ander gesprek breekt niets; de
> volgende deelvraag kiest de code. Een bron is één selectie met een rol per deelvraag; uitsluiten geldt per
> deelvraag. Zie `docs/architectuur/bronselectie-per-deelvraag.md`.

> **Scope: activiteit 2, en het begin van activiteit 3.** Het platform levert het markeren +
> classificeren in JAS-klassen; de annotatiecontracten dragen `scope: "act2"`. Van activiteit 3
> (PLAN spoor D) staan de **werkgebieden** er: bepalingen samenbrengen rond één analysevraag, met
> bronselecties (rol *analyseren* of *context*) en een inventaris van de geannoteerde elementen.
> **Annoteren (2) en begrippen (3a) zijn gescheiden**: het artefact JAS-annotaties is het annotatieoverzicht met het
> werkgebied vast (wat geannoteerd is, wat nog niet, met *Vraag Lex*), en een begrip uit markeringen maak je alleen in
> het begrippenkader, onder *Nog zonder begrip* (ook *Samen één begrip* over termen heen); de reviewkaart noemt in een
> werkgebied het begrip van een markering (plan `docs/architectuur/plan-annotaties-en-begrippen-scheiden.md`).
> Lex annoteert op verzoek het hele werkgebied, of alleen de bronnen onder de deelvragen (alle, of
> één), altijd pas na een bevestiging.
> Daarop formuleert de analist **begrippen**: een begripskaart, gekoppeld aan de annotatiepassages
> die het begrip dragen, met beoordeling, historie en export. Lex stelt betekenisgroepen voor
> (deterministisch, ADR-004), ook vanuit het gesprek: wat een beurt oplevert is een **artefact**
> (annotatie, begripsvoorstellen, de bronselectie, het werkgebied, één deelvraag of één begrip;
> afleidingsregels gereserveerd), dat naast het gesprek opent om te beoordelen. Lex denkt mee met een model bij
> twijfel en stelt definities voor (geel, met de fragmenten waarop ze rusten), en werkt een begrip uit
> vanuit het gesprek (*Vraag Lex* bij het begrip): brondefinitie zoeken, een scherpere definitie, het
> betekenisverschil en voorbeelden, elk als voorstel per veld dat de analist overneemt, aanpast of
> afwijst. **De werkgebiedpagina is raadplegen** (F3e): ze toont wat Lex opleverde en draagt de handmatige
> besluiten, met *Vraag Lex* bij elke rij, maar start Lex zelf niet. Dat is het artefactmodel van Claude: op een artefact
> lees, bewerk en besluit je; zoeken in de graaf en iets laten maken gaat via het gesprek, en het resultaat opent
> naast het gesprek (dus geen zoekvenster op een artefact: *Noem een bepaling* is een suggestie bij Lex). Begrippen worden **onderhouden**:
> een veranderde dragende passage verschijnt in de herbeoordeling (toen naast nu, opvolger na
> herannotatie), begrippen krijgen **relaties** met type en richting (kwalificatie, inclusie, uitsluiting,
> soort van, verwant; Lex stelt ze voor) en een betekeniswijziging of combinatie levert een opvolger op
> (het oude begrip wordt vervangen). Een begrip kan **generiek** worden (ADR-006): één definitie boven de werkgebieden,
> gebruikt zonder kopie, met de passages per werkgebied. Begrippen gaan als **NL-SBB-begrippenkader** de kennisgraaf in (per
> werkgebied een named graph, conformiteit diagnostisch, Turtle-export). Lex **leest** de begrippen (zoeken in
> die projectie, bevestigd door de api); de sidebar
> heeft een overzicht *Begrippen* over alle werkgebieden heen. De RegelSpraak-formalisering
> hoort nog niet tot de functionaliteit. graph-qa's begrip-definitie-QA
> (de `definitie`-specialist over de graaf) staat daar los van.

### Platform-componenten

Details per component staan in de eigen `CLAUDE.md` (bouwen, testen, invarianten, valkuilen) en
`README.md` (draaien, configuratie): [`api/`](api/CLAUDE.md), [`frontend/`](frontend/CLAUDE.md),
[`tools/graph-qa/`](tools/graph-qa/CLAUDE.md). Hieronder alleen wat je nodig hebt om het geheel te
overzien.

1. **`api/`** – headless FastAPI-backend (PostgreSQL-opslag, per-client bearer-auth) voor de werkplek.
   Bedient het **annotatie-domein** (`/v1/annotatie/*`: markeringen, beslissingen en een append-only
   auditlog: één laag per bronnode – artikel, lid of onderdeel), de
   **chatgeschiedenis** (`/v1/gesprekken/*`), het **login-/gebruikersbeheer** (de API is de
   identiteitsbron van de webapp, inclusief zelfregistratie-aanvragen die een beheerder goedkeurt),
   het **LLM-modelprofielbeheer** (`/v1/admin/*`; de env-`LLM_*`-waarden seeden alleen het eerste
   default-profiel), het **tokenbudget** (`/v1/verbruik/*`: per gebruiker meten, tonen, begrenzen, met een hoeveelheid per rol —
   verbruik is een append-only journaal en de stand een som over het huidige venster, zodat werk
   weggooien geen tokens teruggeeft en de reset geen cronjob vraagt) en de **werkgebieden**
   (`/v1/werkgebieden/*`: bronselecties met revisies en audit, de inventaris, en de begrippen met
   hun koppelingen naar annotatiepassages). Gesprekken zijn
   **per gebruiker gescopet**; annotatielagen en werkgebieden juist **gedeeld** – ze dragen het werk
   van meerdere juristen, en wie wat deed staat in de audit.
2. **`frontend/`** – Next.js-webapp (BFF) bovenop de API. De app **is de werkplek** (`/workbench`, de
   *Lex-pagina*): één chat-achtig gespreksvenster voor **vragen én JAS-annotatie**, live tegen
   graph-qa (SSE); de home leidt daarheen door. Naast de werkplek staan in de sidebar de
   **annotaties** (`/annotaties`) en de **werkgebieden** (`/werkgebieden`). Account, beheer en instellingen openen als
   **pop-up over de pagina waar je bent** (`?instellingen=<tab>`, ook na herladen); `/instellingen/*` en `/beheer` zijn alleen
   nog een doorverwijzing daarheen. Wat Lex gebruikt staat in de groep **Aanpassingen** van dat venster (Methodes,
   Agents, Connectors, Modellen; plan `docs/architectuur/plan-instellingen-aanpassingen.md`); de werkwijze-pagina is weg
   en `/werkwijze` verwijst daarheen. De beheertab (modelprofielen, gebruikers, aanvragen, API-tokens)
   zit achter een apart admin-token.
   De hele webapp zit achter een **login met userid + wachtwoord** (Auth.js; e-mail verplicht/uniek
   maar geen inlog-identiteit; de API is de identiteitsbron; rollen `beheerder`/`analist`; eenmalige
   eerste-beheerder-registratie via `/setup`; **zelfregistratie** via `/registreren`, die een beheerder
   goedkeurt voor er een account ontstaat; TOTP-2FA, optioneel behalve voor beheerders: zonder 2FA blijft
   het beheer dicht). De UI volgt de **Rijkshuisstijl**
   (Belastingdienst-stijlvak: lintblauw, Fira-fonts en JAS-klassekleuren uit
   `docs/wetsanalyse/wa-table.png`), met een eigen beeldmerk voor Lex in plaats van een overheidslogo
   (`frontend/merk/`, zie `frontend/CLAUDE.md` §*Vormgeving*).
   Een `/` vooraan in het invoerveld opent de **commando's**: dezelfde vaste handelingen als de suggesties (dus zonder
   modelstap voor de route), de **lijstcommando's** (`/regelingen`, `/klassen`, `/werkgebieden`, `/connectors`, `/graaf`, en met de proefvlag `/documenten`: een
   lijst uit de code, zonder model, met één weergave naast het gesprek; register `packages/bronmodel/bronmodel/lijsten.py`)
   plus een paar zonder beurt (`/nieuw`, `/bron`, `/help`); zie `frontend/CLAUDE.md` §*Commando's*.
3. **`tools/graph-qa/`** – de eigen **QA/annotatie-agent**, **Lex** (de naam die de gebruiker ziet; de
   code, het image en de env-variabelen heten `graph-qa`), die vragen over wet- en regelgeving
   beantwoordt door de BWB-**kennisgraaf** (GraphDB via MCP) te bevragen en het antwoord
   **brongetrouw** te onderbouwen (grounding + bronnen uit de tool-trace). Eén **unified
   LangGraph-agent**: de **ingang** kiest per vraag een route in code, en anders beantwoordt de **centrale agent**
   (ADR-016; de supervisor is sinds 15 nov 2026 weg) haar zelf of geeft haar met een overdracht aan een keten – de
   **antwoordketen** (agent ⇄ tools → verify → finalize, met subagents voor groter werk), de
   **annotatie-worker** (`annoteer → emit`: de hybride keten uit ADR-001 met deterministische
   detectoren, een kleine classifier en een gerichte reviewer op twijfelgevallen, met aandacht-niveau
   🟢🟡), de **werkgebied-worker** (`werkgebied_intake`: een werkgebied samenstellen met vraagkaarten,
   activiteit 1 – een vaste stapmachine, het model stelt alleen voor), de **deelvragen-agent** en de
   **begrippen-agent** (`agent/agents/`, ADR-005: één taak per beurt – deelvragen opstellen en verbeteren,
   bronnen zoeken, dekking; begrippen voorstellen, uitwerken, vergelijken, meedenken – met een model alleen
   in een strict stap; een klik op een suggestie (`actie`) kiest agent en taak zonder model), de **leesroute** voor vragen óver bestaande annotaties (`annotaties_zoeken`: eerst zelf
   zoeken met `search_annotaties`, dan pas formuleren – zoeken is een stap in de keten, geen keuze
   van het model) of de **overzichtsroute** voor "welke artikelen gaan over X?" (`overzicht_bouwen`:
   overzicht én tekst komen deterministisch uit de graaf, zonder model, en de werkplek toont het als
   kaartje met paneel – dezelfde vraag geeft hetzelfde overzicht, dezelfde tekst, dezelfde bronnen en dezelfde
   graaf).
   Endpoints: `POST /v1/runs` (+ `/events`, `/cancel`; de enige weg voor een beurt – die draait bij de
   agent, de browser kijkt mee). De werkplek praat er **direct** mee
   (SSE); de persistente review-state loopt via de API (`/v1/annotatie/*`). Image
   `ghcr.io/palmw01/graph-qa`.
4. **`tools/bwb-import/`** – de **BWB-importer**: haalt de wettekst op bij
   `repository.officiele-overheidspublicaties.nl`, valideert tegen de officiële XSD's, parseert de
   structuur (regeling → hoofdstuk/afdeling → artikel → lid → onderdeel, met verwijzingen) en schrijft
   RDF naar GraphDB, repository `inning`. Met `BWB_IMPORT_WTI=true` komt de WTI-verrijking mee:
   verantwoordelijke organisatie, wetsfamilie, grondslagen, rechtsgebieden, citeertitels. Per wet
   **idempotent** (named-graph `PUT`), dus herimporteren is veilig. Image
   `ghcr.io/palmw01/bwb-import`; draait op Azure als twee container-app-jobs: de wekelijkse import en
   de graafwacht (zie §*Uitrollen*). Eigen `README.md`.
5. **`packages/bronmodel/`** – gedeeld Python-pakket (`wetsanalyse-bronmodel`) dat api én graph-qa
   gebruiken: de canonieke bronboom, snapshot-ID's, teksthashes en de lokale tekstankers (offsets in
   Unicode-codepoints). Het staat los zodat beide kanten dezelfde bronidentiteit afleiden; een
   wijziging erin bouwt en test beide componenten.
6. **De kennisgraaf zelf** (`deploy/azure/main.bicep`) – GraphDB 11.4 met de repository `inning`.
   **GraphDB ≥ 11.2 heeft de MCP-server ingebouwd** op `/mcp`, dus er is geen aparte MCP-container.
   De opslag is **niet-persistent** (memory-mapped files kunnen geen netwerkschijf gebruiken), maar de
   graaf is volledig reproduceerbaar uit overheid.nl – zie §*Uitrollen*.

   Naast de wetten staan er de **gedeelde JAS-annotatielagen** (`urn:jas:graph:v2:<laag-id>` met
   register `urn:jas:graph:register:v2`, W3C Web Annotation). Eén laag hoort bij één bronnode. Die
   schrijft **alleen de api**, als projectie van Postgres: direct na elke geslaagde commit, met een
   achtergrondlus (`JAS_PROJECTIE_INTERVAL`, 60 s) als vangnet; na een GraphDB-herstart bouwt hij ze
   zelf opnieuw op. Lex gebruikt ze twee keer: vóór het annoteren (een bepaling die al af is gaat
   niet opnieuw door het model) en om ze te doorzoeken (`search_annotaties`, met verificatie tegen
   Postgres). Zie `docs/architectuur/annotatie-bronnodes.md` voor het contract en
   `docs/wetsanalyse-workbench/jas-annotatie-ontologie.md` voor het RDF-model.

   Op dezelfde manier projecteert de api de **begrippen** per werkgebied als NL-SBB-begrippenkader
   (`urn:wa:graph:werkgebied:<id>`, register `urn:wa:graph:register:begrippen`); zie `api/CLAUDE.md`
   §*Begrippen naar de kennisgraaf*.

   **GraphDB draait op Azure zonder eigen security, en de netwerkgrens is de enige beveiliging:**
   `external: false`, alleen bereikbaar binnen de Container Apps Environment. Het `GRAPHDB_TOKEN` dat
   graph-qa meestuurt is daar geen slot – GraphDB negeert het – en `bwb-import` schrijft zonder
   credentials. Zijn ingress openzetten levert dus een onbeveiligd, schrijfbaar SPARQL-endpoint plus
   de Workbench op internet.

   Wie de graaf van búiten wil bevragen – met een MCP-client zoals Claude Code, langs dezelfde weg
   als Lex – zet de **MCP-proxy** aan: `azure-infra` → straat `acceptatie`, `graphdb_proxy: true`.
   Dat rolt `<appName>-graphdb-proxy` uit, een nginx die uitsluitend `/mcp` doorlaat en een
   bearer-token afdwingt (`WA_GRAPHDB_PROXY_TOKEN`, een environment-secret dat je zelf zet omdat je
   de waarde moet kennen). GraphDB zelf blijft intern; een guard in `poort.yml` bewaakt dat.
   Weghalen doe je met de actie `mcp-proxy-afbreken` – de vlag weer uitzetten is niet genoeg, want
   een bicep-deploy verwijdert niets. De registratie van die MCP-server hoort **machine-lokaal**
   (`claude mcp add`), niet in de repo: die is publiek.
7. **`.claude/skills/wetsanalyse/`** – de inhoudelijke skill: de methode Wetsanalyse met het JAS (de
   dertien klassen, fragmentgrenzen, het volg-beleid voor verwijzingen, de agentrollen). Hij is
   tegelijk een **build-input** van graph-qa. Zie §*De wetsanalyse-skill*.

### Ondersteunende tools

- **`tools/wetsanalyse-admin-mcp/`** – stdio-MCP die de admin-API (`/v1/admin/*`) als tools ontsluit.
  Op acceptatie heeft de api daarvoor een publieke ingress (`apiExtern`); op productie niet.
- **`tools/graph-qa/agent/mcp_server.py`** – stdio-MCP (`graph-qa-mcp`, `mcp`-extra) die de
  **getypeerde toollaag** van graph-qa ontsluit: `tools/list` is `anthropic_schemas()`, `tools/call`
  is `dispatch()`. Daarmee krijgt een externe agent exact de tools die Lex heeft in plaats van kale
  SPARQL — en dus ook de opgeloste valkuilen (dubbele punt in een artikelnummer, bepalingen zonder
  eigen tekst). Registreren hoort machine-lokaal; de URL en het token horen niet in deze repo.
- **`tools/wetsanalyse-acceptatie-mcp/`** – stdio-MCP die de webapp op acceptatie bedient zoals een gebruiker:
  via de BFF, met een sessie uit een accounttoken (`wa_pat_…`). Daarmee doet een MCP-client een acceptatietest
  van begin tot eind en leest hij annotaties, begrippen en logs uit. Voor de beoordeling leest hij ook de officiële
  bron (`bron_lezen`) en de graaf (`graaf_lezen`), en het team deelt per run een logboek dat alleen kan aanvullen.
  De scenario's en de briefing van het team staan in `docs/acceptatie/`.
- **`tools/nl-sbb-begrip/`** – side project: agent-workflow die voor één wettelijk begrip een
  NL-SBB-definitie opstelt (Markdown + SKOS-Turtle) op basis van de graaf, via die MCP-server.
  Draait niet mee in de dienst en heeft geen eigen CI.

## De onderdelen hangen via paden samen

Dit is een verzameling losse onderdelen, geen monorepo met één buildsysteem. Het bindmiddel zijn
**projectrelatieve paden**, zodat de map portabel is tussen machines/OS'en: `packages/bronmodel` als
path-dependency van api en graph-qa, de skill als build-input van graph-qa, en de projectroot als
Docker-buildcontext voor api en graph-qa.

- `.claude/settings.local.json` → een **machine-lokale** allowlist plus de tokens (o.a.
  `WETSANALYSE_ADMIN_TOKEN`). Dit bestand is **gitignored**, dus het reist niet mee: een andere
  machine/analist bouwt z'n eigen lijst opnieuw op via de permissieprompts. De allowlist is bewust
  krap en portabel – de grants gebruiken wildcards in plaats van absolute paden.

Let op bij hernoemen/verplaatsen van de projectmap: een padmismatch leidt hooguit tot een extra
permissieprompt (geen stille breuk). Draai daarna `claude mcp list` → verwacht `✓ Connected`.

## Veelgebruikte commando's

Per onderdeel gelden eigen commando's – zie de respectievelijke `CLAUDE.md`/`README.md`
(`api/`, `frontend/`, `tools/graph-qa/`, `tools/bwb-import/`, `tools/wetsanalyse-admin-mcp/`).

- Testpoort lokaal activeren (eenmalig per kloon): `git config core.hooksPath .githooks` – de
  pre-push-hook draait eerst de **snelle poort** (`scripts/snelle_poort.sh`, ±1 minuut: de registertests van wat je raakt,
  zoals de rechtentabel, het laagcontract van `lib/api.ts`, de toolregisters en de modelverzoeken), en daarna de volle
  suites. `SKIP_HOOK=1` slaat alleen de volle suites over, de snelle poort niet; `SKIP_HOOK=alles` slaat alles over. Een
  nieuwe registertest hoort in de lijst van zijn onderdeel in het script (`tests/poort/test_snelle_poort.py`).
- Na een wijziging aan de skill: `cd tools/graph-qa && uv run python scripts/genereer_jas_klassen.py`
  (en `scripts/genereer_methodepakket.py` bij een wijziging aan de agentrollen); `--check` is wat CI
  draait.
- Sessie-MCP-gezondheid vanuit de projectroot: `claude mcp list`.

## De wetsanalyse-skill

`.claude/skills/wetsanalyse/SKILL.md` beschrijft de JAS-methode: de scope (activiteit 2), het
onderscheid werkgebied/bron, de dertien platformlabels, de relaties en het volg-beleid voor
verwijzingen. Het JRM staat er niet in: dat is de skill wetsuitvoering (zie hieronder). Twee dingen om te weten:

**De skill draagt de methode; het platform voert hem uit.** De kennisgraaf levert de wettekst, de
agent stelt markeringen voor en de jurist beoordeelt ze in de werkplek. De skill bevat geen
uitvoerbare werkstroom en geen scripts.

**Namen in de api, duiding in de skill.** De canonieke klasse-*namen* (en hun kleuren en volgorde)
staan in `api/app/jas_klassen.py`; `frontend/lib/jas.ts` draagt dezelfde waarden met een drift-test
erop. Ze horen in de api en niet in de skill, zodat het productie-image geen Claude-skill hoeft mee
te dragen om te kunnen starten.

De **inhoudelijke duiding** – omschrijving, herkenningsvraag en uitdrukkingswijze per klasse – komt
uit de skill. Daarvan zijn **afgeleid**:

- `tools/graph-qa/agent/jas_klassen.py` – het JAS_KLASSEN-blok, gegenereerd door
  `tools/graph-qa/scripts/genereer_jas_klassen.py`, bewaakt door `tests/methode/test_methode_drift.py`; en daarnaast
  `agent/jas_toelichting.py` (subklassen, samenhang en afbakening per klasse, alleen voor de tool
  `jas_klasse_opvragen`);
- `tools/graph-qa/agent/methodepakket.py` – de methodetekst per agentrol (`agentrollen.json` +
  `references/agentrollen.md`), gegenereerd door `scripts/genereer_methodepakket.py`, bewaakt door
  `tests/methode/test_methodepakket.py`;
- `tools/graph-qa/agent/agentprofielen.py` – de agentprofielen (ADR-016 §A2), **niet uit de skill maar uit
  `.claude/lex-agents/<naam>.md`**: de specialisten van Lex als profiel (instructie, tools, connectors, sjablonen).
  Gegenereerd door `scripts/genereer_agentprofielen.py` (dat `genereer_jas_klassen.py` meedraait), bewaakt door
  `tests/centrale_agent/test_profielregister.py`. Bewust niet in `.claude/agents/`: daar staan de Claude Code-subagents van het
  acceptatieteam;
- `tools/graph-qa/agent/bronpakket.json` – de bronbestanden van elke methode-skill en elk agentprofiel met hun hash
  (ADR-016 §B1), gegenereerd door `scripts/genereer_bronpakket.py` (dat `genereer_jas_klassen.py` meedraait), bewaakt
  door `tests/methode/test_bronpakket.py`. Elke wijziging aan een skill of profiel verandert dit bestand;
- `api/app/jas_relaties.py` en `frontend/lib/jasRelaties.ts` – de relatiecatalogus (ADR-011) uit `relaties.json`,
  gegenereerd door `tools/graph-qa/scripts/genereer_jas_relaties.py` (dat `genereer_jas_klassen.py` meedraait), bewaakt
  door `tests/poort/test_relatiecatalogus.py`.
- `api/app/jas_begripverwachting.py` en `frontend/lib/jasBegripverwachting.ts` – wat de methode per klasse verwacht in
  activiteit 3a (begrip, omschrijving of definitie), uit `begripverwachting.json`, gegenereerd door
  `tools/graph-qa/scripts/genereer_begripverwachting.py` (dat `genereer_jas_klassen.py` meedraait), bewaakt door
  `tests/poort/test_begripverwachting.py`.

Wil je het gedrag van de agent bijsturen, bewerk dan de markdown en draai het script; bewerk je de
Python, dan faalt de test. Omdat de skill een build-input is, draait `poort` de graph-qa-suite ook
bij een PR die alleen skill-markdown raakt, en bouwt `graph-qa-docker-publish.yml` op
`.claude/skills/**` en `.claude/lex-agents/**`. Dat geldt voor elke skill en elk profiel: het **bronpakket**
(`tools/graph-qa/agent/bronpakket.json`, ADR-016 §B1) bundelt hun bestanden met een hash, zodat de werkplaats ziet welke
versie in het image zit. `tests/poort/test_build_inputs.py` bewaakt dat de poort, de hook en de publish dezelfde mappen
kennen.

**Opbouw (skillversie 4.0, volgens de eisen voor Claude-skills).** `SKILL.md` is de router: drie dingen die altijd
gelden, een tabel *Wat ga je doen?* per activiteit (A werkgebied, B markeren, C samenhang, D begrippen, E volledig
dossier, F afleidingsregels), werkstromen met checklists, de dertien klassen en de veelgemaakte fouten. De `references/` zijn de
uitwerking, één niveau diep:

- `references/jas-klassen-referentie.md` – de dertien JAS-klassen, volledig uit
  `docs/wetsanalyse/wetsanalyse-rijk/H2-JAS.md` met regelverwijzingen. **Dit is de bron voor de
  code.** Verzin er geen klassen bij.
- `references/werkgebied.md` (activiteit 1), `deelvragen-en-bronnen.md`, `zoekvragen-bronselectie.md` en
  `verwijzingen-volgen.md` – een werkgebied afbakenen en bronnen kiezen.
- `references/markeringslijst.md`, `markeren-fragmentgrenzen.md` en `relaties.md` – markeren, classificeren en samenhang. Afgeleid uit het boek en de BRM-readers, in eigen
  woorden – dat materiaal is van derden en mag niet letterlijk in deze publieke repo.
- `references/begrippen.md` en `nl-sbb-en-b1.md` – begrippen (activiteit 3a); `references/afleidingsregels.md` –
  afleidingsregels (activiteit 3b, in natuurlijke taal), met de lessen uit de proef op Termijnen.
- `references/analyseprotocol.md`, `kwaliteit.md` en `assets/analysedossier.md` – het volledige dossier.
- `references/voorbeelden.md` – uitgewerkte bepalingen (Invorderingswet 1990, art. 9); een illustratie, geen
  referentieset.
- `references/bronnen.md` – verbindt elke methodestap met bron + sectie en benoemt eigen
  projectkeuzes; de lokale originelen en hun hashes staan in `docs/wetsanalyse/bronnen/manifest.json`.
- `references/agentrollen.md` – de methodetekst per rol in Lex; `references/platform.md` – wat het platform uit de
  skill haalt en wat je niet zomaar verandert.
- `evals/` – testgevallen in de vorm die `claude plugin eval` leest (andere bepalingen dan in de voorbeelden).

**Een tweede methode-skill: `.claude/skills/wetsuitvoering/`** (JRM 2, de specificatie van BZK onder de W3C-licentie;
bron ongewijzigd in `docs/wetsanalyse/wetsuitvoering/` met `BRON.md`). Aktes, de juridische toestand, rechtsgevolgen als
eigen element, juridisch relevante feiten, de verhouding tot het JAS en de koppeling met een wetsanalyse: een akte
verwijst naar een JAS-dossier en het scenario daarvan, en maakt zelf geen markeringen. **Het juridisch scenario zelf hoort
bij wetsanalyse** (besluit 7 dec 2026, dat het besluit van 13 nov 2026 herziet): het pad van één burger of bedrijf, de
koppeling deelvraag ↔ gebeurtenis, aanvullen en naspelen (1c, 1e, 3c, 4a), in `references/juridisch-scenario.md` (P25;
plan `docs/architectuur/plan-methode-gaten.md`, G10). Zijn methodesecties zijn nog aan geen rol van Lex gekoppeld
(`"rollen": {}`): dat volgt na een meting (ADR-010, ADR-014 §7).

**Wetsanalyse (JAS) en wetsuitvoering (JRM) zijn zuiver gescheiden** (besluit 13 nov 2026,
`docs/architectuur/plan-methodes-scheiden.md`). Elke methode heeft een eigen skill, eigen tools, workflows en profielen,
en een eigen resultaatvorm. De annotatieketen, de annotatie-UI en de JAS-tools zijn alleen van wetsanalyse; een nieuwe
methode levert eerst tekst in het gesprek of een eigen zijpaneel, nooit JAS-markeringen. De skill wetsanalyse noemt het
JRM, de akte en het juridisch relevante feit alleen in een alinea die naar wetsuitvoering verwijst (het juridisch scenario
mag sinds 7 dec 2026 zonder verwijzing): `tools/graph-qa/tests/methode/test_methodes_gescheiden.py` maakt
vermenging rood.

**Een wijziging van de tekst tussen de methodemarkers verandert het gedrag van Lex** en vraagt een meting (ADR-010,
P19). De herinrichting naar skillversie 3.0 en 4.0 liet die tekst byte-gelijk; methodeversie 3.0 (13 nov 2026) haalde
het JRM uit de secties `duiding` en `supervisor`, met een eigen meting. De sectie `supervisor` en de rollen `supervisor`
en `definitie` vervielen met ADR-016 §A7 (15 nov 2026); de tekst van de andere secties bleef byte-gelijk.

## Observability

Alle draaiende onderdelen (API, frontend, graph-qa) zijn **geïnstrumenteerd, niet bemeterd**:
ze emitteren gestructureerde JSON-logs (één gedeelde vorm, bv. `frontend/lib/logger.ts`)
en kunnen OpenTelemetry (traces/metrics/logs) naar een **configureerbaar OTLP-endpoint** sturen
(`OTEL_EXPORTER_OTLP_ENDPOINT`; leeg = alleen logs, nul overhead). Eén trace-id verbindt de keten
frontend → API → graph-qa.

Dat gaat niet vanzelf: `@vercel/otel` maakt wél spans voor uitgaande `fetch`, maar zet géén
`traceparent` op de request. De frontend injecteert hem daarom zelf – `frontend/lib/trace.ts`, op
elke fetch naar een upstream. Voeg je een BFF-route toe die zelf fetcht, gebruik dan `metTrace()`;
laat je het weg, dan faalt het **stil**: telemetrie komt gewoon binnen, alleen het verband tussen de
diensten ontbreekt. Zie `docs/observability.md` voor de controle-meting.

**De monitoring hoort bij de omgeving die hij bewaakt.** Op Azure staat per straat een stateless
OTel-collector (`<appName>-otel-collector`); `main.bicep` zet `OTEL_EXPORTER_OTLP_ENDPOINT` op die
collector voor api, graph-qa, frontend en de eval-job. De collector schrijft door naar **Application
Insights** (`appi-<appName>`), workspace-based op dezelfde Log Analytics-workspace
(`log-<appName>`) waar de stdout-logs landen; kijken doe je in de portal (Transaction search,
Application map) of met `azure-infra` → `telemetrie`. Elke span draagt
`deployment.environment=<appName>`. Application Insights kent geen OTLP-ingest – vandaar die
collector, en niet de Azure-distro in de apps: die zou drie diensten vendor-locken op de plek waar
het ontwerp juist provider-neutraal is.

**Grafana staat als container app naast de straten** (`deploy/azure/grafana.bicep`, uitrollen met
`azure-infra` → actie `grafana`): één exemplaar met een datasource én een dashboard per straat,
bereikbaar zonder portaltoegang, zonder persistente opslag (alles komt as-code uit
`deploy/azure/grafana/`). Hij draagt de SP-credentials als datasource-auth – een managed identity
kan niet, want dat vraagt een role assignment die de SP niet mag maken.

Draai de actie in **één** straat: die ene Grafana leest beide workspaces, dus een tweede exemplaar
is dubbelop (`grafana-afbreken` ruimt het op). Het dashboard `deploy/azure/grafana/dashboard-keten.json`
is één sjabloon dat per straat wordt ingevuld (`__STRAAT__`, `__WORKSPACE__`, `__DSUID__`,
`__APPNAME__`). De volledige uitleg (env-vars, logschema, AVG-redactie) staat in
**`docs/observability.md`**.

## Uitrollen

**Azure is het enige uitrolpad; er is geen dev-omgeving.** Acceptatie is de proeftuin: wie een
wijziging wil proberen, merget naar `master` en kijkt op acceptatie. Twee straten, elk een
zelfstandige omgeving (eigen PostgreSQL, GraphDB, importer, api, graph-qa, frontend, collector):

| straat | wanneer | `appName` | poort ervoor |
|---|---|---|---|
| **acceptatie** | elke merge naar `master` | `wetsanalyse` | geen – automatisch |
| **productie** | een tag `v*` | `wetsanalyse-prd` | required reviewer op de GitHub-environment |

**Beide straten staan in dezelfde resource group `rg-wetsanalyse`.** De service principal is
Contributor op die groep en mag er geen tweede aanmaken, dus scheiden gebeurt via `appName` – de
bicep is daar volledig op geparametriseerd. Gevolgen om te kennen: geen RBAC-scheiding tussen de
straten, `afbreken` haalt ze allebei weg, en kosten scheid je via de tag `straat: <appName>` die op
elke resource staat. De `opruimen`-actie kent beide straten via de repo-vars `ACCEPTATIE_APP_NAME`
en `PRODUCTIE_APP_NAME` – een derde straat hoort daar ook in, anders ruimt hij die op als wees.
Details, inrichting en runbooks: **`deploy/azure/README.md`**.

### Workflows

| workflow | trigger | wat hij doet |
|---|---|---|
| `api-`, `frontend-`, `graph-qa-`, `bwb-import-docker-publish.yml` | push naar `master` (padgefilterd, `*.md` uitgezonderd), `workflow_dispatch` | tests + pip-audit/npm-audit → build naar GHCR → Trivy-gate (HIGH/CRITICAL) → `deploy`-job: image-swap op **digest** naar acceptatie, wacht tot de revisie draait. bwb-import werkt de jobs `bwb-import` en `graafwacht` bij, graph-qa ook de `eval`-job. Luisteren niet op tags. |
| `promote.yml` | tag `v*` | bouwt niets: neemt de digests over die op acceptatie draaien, toetst per image het OCI-label `org.opencontainers.image.revision` tegen de getagde commit, rolt uit naar productie, wacht op gezonde revisies, zet de GHCR-tags `prd`/`prd-vorige` en verzet de branch `release/prd`. |
| `rollback.yml` | handmatig | toont de revisies van `api`, `frontend` of `graph-qa` in een straat; met `revisie` ingevuld zet hij het image van die revisie terug (een image-swap, geen `revision activate`) en wacht tot hij draait. Achter dezelfde environment-poort als een uitrol. |
| `azure-infra.yml` | handmatig | de enige die resources aanmaakt, wijzigt of verwijdert (bicep) – zie hieronder. |
| `poort.yml` | pull request naar `master` | de verplichte check `poort`, en het kwaliteitsrapport – zie hieronder. |
| `bouwwacht.yml` | elk kwartier (`7,22,37,52`) en na elke `poort`-run | vergelijkt `:latest` per component met master en dispatcht bij achterstand de publish-workflow; mislukte alleen de `deploy`-job, dan draait hij die opnieuw. |
| `ghcr-cleanup.yml` | na elke geslaagde publish, of handmatig (default dry-run) | bewaart per image de vijf nieuwste getagde builds; `latest`, `prd` en `prd-vorige` zijn uitgesloten. |
| `geen-omgevingsgegevens.yml` | PR en push naar `master` | faalt op hostnamen, interne IP's en machinenamen in de repo. |
| `codeql.yml` | PR en push naar `master` (zonder Markdown en `docs/`), wekelijks | CodeQL op Python, TypeScript en de workflows: invoer die zonder filter in een query, pad of commando belandt. Meldingen in de Security-tab en bij de PR; geen verplichte check. |
| `dependabot-auto-merge.yml` | Dependabot-PR | zet auto-merge aan voor patch/minor en de groep `patch-and-minor`; majors wachten op een mens. |

**Productie krijgt het geteste artefact, niet een herbouw.** Een herbouw van dezelfde broncode levert
een ander image op (verse basis-images, verse dependency-resolutie). Daarom bouwt `promote.yml` niets
en toetst hij het revisielabel: een tag die niet overeenkomt met wat acceptatie draait, faalt. De
publish-workflows zijn padgefilterd, dus voor een release moeten alle vier de images van de getagde
commit zijn – het runbook staat in `deploy/azure/README.md`. De credentials, resource group en
`APP_NAME` komen uit de GitHub-environment; de menselijke poort vóór productie zit daar ook, en niet
in een workflow-conditie.

**`prd` en `prd-vorige` beschermen productie tegen de retentie.** `ghcr-cleanup` bewaart alleen de
vijf nieuwste builds; zonder die tags verdwijnt het image onder een draaiende straat en strandt de
volgende replica, herstart of rollback op `MANIFEST_UNKNOWN`. `promote.yml` zet ze pas ná de
health-gate, net als `release/prd` – een aanwijzer naar iets dat niet opkwam liegt.

**Terugrollen verzet de code niet.** `rollback.yml` werkt alleen omdat `main.bicep`
`maxInactiveRevisions: 5` op api, graph-qa en frontend zet; zonder die regel ruimt Azure in
single-revision-modus de oude revisies op. Voeg je een app toe aan de keuzelijst van de workflow, zet
die regel er dan ook op. `master`, de tag en `release/prd` bewegen niet mee: de volgende uitrol brengt
de nieuwere versie weer binnen.

**Een merge die uit `GITHUB_TOKEN` voortkomt bouwt niets, en daar staat een wacht voor.** GitHub
onderdrukt élk event dat door dat token wordt veroorzaakt — dus als `dependabot-auto-merge.yml` de
auto-merge aanzet en GitHub de PR daarna zelf merget, vuurt er géén `push` en géén
`pull_request: closed`, en draait er geen publish-workflow. Een job die op de merge wacht
(`merged == true`) lost dat niet op, want die wordt door dezelfde regel onderdrukt; `poort.yml`
verbiedt dat patroon. **`bouwwacht.yml`** meet daarom de toestand in plaats van op een gebeurtenis te
wachten: het OCI-label `org.opencontainers.image.revision` op `:latest` tegen de commits op master
die de paden van die component raken — en alleen bij achterstand een `workflow_dispatch`. Hij leest
de componenten, images en paden uit de publish-workflows zelf, dus een vijfde component wordt
vanzelf bewaakt, en hij herstart niets waarvan de laatste build op dezelfde commit al mislukte. Het
is ook het vangnet voor elke andere gemiste trigger (een te nauw `paths:`-filter, een run die nooit
startte). Een geslaagde build is nog geen uitrol: valt alleen de `deploy`-job uit (`ServerTimeout` van
Azure), dan klopt `:latest` en draait acceptatie toch de vorige versie. Daarom herstart de wacht die job
hoogstens twee keer, op hetzelfde image, en faalt hij daarna zelf.
Het schema alleen is niet genoeg: GitHub liet in nov 2026 van de 96 geplande runs per dag er 3 à 5 door (in dec 1),
en ook een cron op ongewone minuten komt uren te laat. Daarom start de wacht ook na elke `poort`-run (`workflow_run`;
na een poort-run van Dependabot is het token alleen-lezen en is een geweigerde dispatch een waarschuwing); een Dependabot-merge wordt zo bij de volgende PR opgemerkt. De
wacht checkt alleen master uit en neemt niets van de PR over; `tests/poort/test_bouwwacht.py` bewaakt die vorm.

**Eén build per image tegelijk.** De publish-workflows hebben `concurrency` met
`cancel-in-progress: false`: twee builds van hetzelfde image pushen allebei `latest`, de tweede ontagt
de digest van de eerste, `ghcr-cleanup` ruimt die op en de deploy van de eerste faalt op
`MANIFEST_UNKNOWN`.

### De poort

`poort.yml` heeft bewust **geen `paths`-filter**: een verplichte check die door een filter niet
draait, laat een PR voorgoed op "expected" staan. Hij draait **parallel**: per onderdeel een eigen job (api,
graph-qa en de browserregressie in shards, via `scripts/pytest_shard.py` en `scripts/browsertests.mjs`), met
Postgres alleen in de jobs die hem nodig hebben, en daarboven één aggregaatjob met exact de naam `poort` (`if:
always()`): rood als een benodigde job faalt, groen als een job terecht is overgeslagen. Voeg je een job toe, zet hem
dan in de `needs` van `poort`; `tests/poort/test_poort_parallel.py` bewaakt dat. Een wijziging aan `poort.yml` zelf draait alle suites. Bij elke wijziging aan code draait hij
`scripts/kruistests.sh`: het routecontract en de vormtests (`tests/poort/`, alleen stdlib) en alle tests die
buiten hun onderdeel lezen, zodat drift ook rood wordt als alleen de andere kant wijzigt. De hook doet hetzelfde.
De browsertests mocken `/api/**`; een methode- of padfout tussen de lagen vangt alleen dat contract. Daarnaast
bepaalt hij wat de PR raakt en draait alleen die suites (`*.md` telt niet mee, behalve onder `.claude/skills/` en `.claude/lex-agents/`, en
`packages/bronmodel/` triggert api én graph-qa). De frontend draait naast vitest/lint/typecheck een
Playwright-browserregressie (`npm run test:browser`); graph-qa en api draaien tegen een
PostgreSQL-servicecontainer (`RUNSTORE_TEST_DSN`, `ANNOTATIE_TEST_DSN`), zodat de databasetests niet
alleen lokaal bestaan. Daarvóór staan structurele guards:

- geen workflow-job die op `merged == true` wacht;
- elk Python-image met `pip install` verwijdert de vendored pip-SBOM (`pip/_vendor/bom.cdx.json`) of pip zelf –
  Trivy leest die anders als geïnstalleerde pakketten; de toets staat op de vorm, niet op een lijst
  Dockerfiles. De Python-images bouwen hun venv met uv uit de lock (`uv sync --frozen --no-build`) en hebben in de
  runtime geen pip meer; CI installeert met `--locked --no-build` en npm met `--ignore-scripts` (SonarQube F2);
- alle Trivy-poorten hebben één beleid en falen minstens op HIGH;
- `apiExtern` staat default op `false` en wordt alleen op acceptatie gezet;
- inloggen met een accounttoken (`apiTokenLogin`) staat default uit en alleen op acceptatie aan;
- de bronconnectors (`connectoren`, ADR-013: één lijst, één weg naar de env) staan default uit in de bicep; elke straat biedt ze aan sinds 15 nov 2026, het register in de beheertab zet ze aan;
- de regels uit een methode-skill (`skillRegels`, ADR-014 §7, een proefvlag) staan default uit en alleen op acceptatie aan;
- de contenttoets (`contenttoets`, plan contenttoets, een proefvlag) staat default uit en alleen op acceptatie aan;
- de relatievoorstellen uit de annotatieketen (`relatieVoorstellen`, ADR-011, een proefvlag) staan default uit en alleen op
  acceptatie aan;
- de werkplaats van de api (`werkplaats`, ADR-016 deel B) staat default uit en alleen op acceptatie aan;
- GraphDB blijft `external: false`; de proxy staat default uit, alleen op acceptatie, alleen mét
  token, en met een `revisionSuffix` uit de config-hash (secrets zijn niet revisie-scoped, dus een
  configwijziging rolt anders niet uit).

### Het kwaliteitsrapport

De poort meet ook de kwaliteit van de code, maar **als rapport, niet als poort**: de job `kwaliteit`
(`scripts/kwaliteit.py`) houdt niets tegen: `poort` wacht er niet op (`tests/poort/test_kwaliteit.py` bewaakt dat). Hij
meet, vergeleken met de doelbranch:

- **ruff** met de regels uit `ruff.toml`: fouten (pyflakes), bugrisico's (bugbear), beveiligingsrisico's (bandit) en
  complexiteit (mccabe), voor alle Python in de repo; geen stijlregels;
- **testdekking** van api en graph-qa (`pytest-cov` in de shards, `[tool.coverage.run]` in hun `pyproject.toml`) en van
  de frontend (vitest met `--coverage`), alleen voor de suites die de PR draaide; de browserregressie telt niet mee;
- **typefouten** van api en graph-qa: de job `typecheck` draait **mypy** op de PR en op de basis, met de instellingen uit
  `[tool.mypy]` in hun `pyproject.toml` (de gewone modus, zonder tests en gegenereerde bestanden).
- **shellcheck** (de shellscripts en `.githooks/`) en **hadolint** (de Dockerfiles), op de PR en op de basis;
- **ongebruikte code in de frontend** met **knip** (`frontend/knip.json`: bestanden, exports, types, pakketten), in de
  job `frontend`;
- **toegankelijkheid** van elk scherm waarmee een browserscenario eindigt: de preload `scripts/browsertoegankelijkheid.mjs`
  draait axe-core (WCAG 2.2 AA, de regels van `frontend/scripts/axe.mjs`) in elke browsershard en laat nooit een test
  falen. De harde toets blijft `toetsToegankelijkheid` in de scripts die hem aanroepen.

**Wat nieuw is in je eigen wijziging, ruim je op**: de ruff-bevindingen en typefouten onder *Nieuw in deze wijziging*, en de regels
onder *Gewijzigde regels zonder test* krijgen een test (of een reden waarom niet). De bestaande schuld staat er ter
informatie bij; die pak je alleen op als dat de taak is. Het rapport staat in de samenvatting van de run en als artefact
`kwaliteitsrapport` (`kwaliteit.md` en `kwaliteit.json`):

```bash
run=$(gh run list --workflow poort --branch "$(git branch --show-current)" -L1 --json databaseId -q '.[0].databaseId')
gh run download "$run" -n kwaliteitsrapport -D /tmp/kwaliteit && cat /tmp/kwaliteit/kwaliteit.md
```

**SonarQube Cloud is wél een poort** (fase F7, 1 dec 2026): de job `sonar` scant na alle testjobs met hun dekking en
testresultaten, ruff, ESLint en een Trivy-repo-scan (`scripts/sonar_dekking.py`, `sonar-project.properties`), wacht op
de quality gate, en `poort` wacht op `sonar`. Op een push naar master draait de poort daarvoor alle suites. Zie
`docs/architectuur/plan-sonarqube.md`; `tests/poort/test_sonar.py` bewaakt de koppeling.

**Dekking op nieuwe code vóór de push.** De quality gate eist ≥ 80% dekking op nieuwe code, en dat was op 1–2 dec 2026
de enige conditie waarop de job `sonar` faalde (acht rode runs, 53–79%). `scripts/sonar_lokaal.py` meet het lokaal: de
gewijzigde regels die Sonar telt (de uitsluitingen uit `sonar-project.properties`), met alleen de tests die bij de
wijziging horen (`vitest related`; in Python de tests op modulenaam), in seconden tot twee minuten. De pre-push-hook draait
het na de snelle poort, ook met `SKIP_HOOK=1`, als melding die niets tegenhoudt (`SKIP_SONAR=1` slaat het over); los:
`uv run scripts/sonar_lokaal.py` (exit 1 onder de grens). Het is een benadering aan de strenge kant: geen database en
geen browserregressie. `tests/poort/test_sonar_lokaal.py` bewaakt dat de uitsluitingen en de grens die van de gate zijn.

Lokaal hetzelfde rapport, vóór je pusht: `uv run scripts/kwaliteit.py` (dekking alleen als je die lokaal mat; zie de
docstring van het script). Typefouten lokaal: `cd api && uv run --with mypy==2.4.1 mypy` (idem in `tools/graph-qa`). Ze zijn
alleen een rapport: Sonar leest ze niet, dus ze tellen niet in de quality gate (besluit 2 dec 2026).

**CodeQL** (`codeql.yml`) is een tweede, losse beveiligingsanalyse: taint-analyse met de suite `security-extended` op
Python, TypeScript en de workflows zelf. Een rapport in de Security-tab en bij de PR, geen verplichte check.

### Infra

**Infra blijft handmatig.** `azure-infra.yml` (bicep via `deploy/azure/gen-deploy.py`) kiest een
straat en een actie: `wat-if` (default; valideert, maakt niets aan), `deploy`, `afbreken`,
`opruimen`, `vul-graaf`, `eval`, `inventaris`, `telemetrie`, `grafana`, `grafana-afbreken`,
`mcp-proxy-afbreken` en `2fa-herstel` (de 2FA van de enige beheerder wissen als die app én herstelcodes kwijt
is; een eenmalige job, zie `deploy/azure/README.md` §*2FA voor beheerders*). `wat-if` is de default omdat een
deploy GraphDB raakt. Let vooral op de
GraphDB-licentie (`GRAPHDB_LICENSE_B64`), zonder welke de graaf read-only opkomt.

**De applicatie-secrets roteren niet bij een infra-deploy.** `azure-infra.yml` neemt ze over —
GitHub environment-secret (`WA_*`) → wat er in Azure draait → anders vers genereren. Dat is geen
netheid maar noodzaak: `llm-config-secret` is de Fernet-sleutel waarmee de api de API-keys van
modelprofielen én de 2FA-secrets van gebruikers versleutelt.

Twee dingen die die job bewust doet en die je niet moet weghalen: hij **faalt** bij een ontbrekend
secret of var (een overgeslagen stap zou de run groen laten terwijl er niets is uitgerold), en hij
**wacht na het uitrollen tot elke app een gezonde revisie draait**. Dat laatste is nodig omdat
`az deployment group create` al terugkeert zodra de revisie is *aangemaakt*, niet zodra hij draait —
een container die bij het starten crasht bleef anders onopgemerkt. `ScaledToZero` telt daarbij als
gezond: api en graph-qa staan op `minReplicas: 0` (`MIN_REPLICAS_APPS`) en zijn na een deploy zonder
verkeer terecht ingeschaald. Dezelfde gate zit in de publish-workflows, `promote.yml` en
`rollback.yml`: het is één composite action (`.github/actions/wacht-op-revisie`, bewaakt door
`tests/poort/test_uitrolpoort.py`), die daarna een rooktest doet op de keten (`/api/health?keten=1`
van de frontend moet de api en graph-qa bereiken, de database van de api moet antwoorden en de graaf moet regelingen
hebben). Geen workflow houdt een eigen kopie van de lus.

**De graaf op Azure is niet-persistent, en vult zichzelf.** GraphDB gebruikt memory-mapped files en
kan daarom geen netwerkschijf gebruiken; de graaf is echter volledig reproduceerbaar uit overheid.nl.
Drie mechanismen houden hem gevuld:

- `azure-infra.yml` start de import-job na elke `deploy`;
- `<appName>-bwb-import` draait wekelijks (maandag 03:00 UTC) via een cron-trigger in de bicep;
- **`<appName>-graafwacht`** peilt elk kwartier met één SPARQL-query (`--alleen-bij-verlies`) en
  importeert alleen bij verlies – dus geen kwartaalbezoek aan overheid.nl. Hij dekt een onverwachte
  herstart van GraphDB, die anders tot de volgende deploy of weekcron een lege graaf zou opleveren
  (Lex antwoordt dan op elke vraag met `Repository inning doesn't exist`).

De uitval is zichtbaar in Grafana (paneel *Graaf weg*, op het logveld `graaf_weg`), en Lex zegt tegen
de jurist wat er speelt in plaats van de kale GraphDB-tekst door te geven. De similarity-index
(`bwb_similarity`) overleeft een herstart evenmin; de importer bouwt hem zelf terug
(`ensure_similarity_index`). Mislukt dat, dan degradeert `semantic_search` naar `search_wetgeving`.

## Referentiedocumentatie

`docs/` bevat de methodische onderbouwing (niet code). **`docs/README.md` is de wegwijzer** – het
legt uit welk bestand bron van derden is, welke specificatie met de code mee moet bewegen en welk
plan mag verouderen.

- `docs/wetsanalyse/` – het bronmateriaal van de methode: `WetsTaal.md`, de JAS-tabel
  `wa-table.png` en `wetsanalyse-rijk/` (hoofdstukken over JAS en het kader, van BZK onder de
  W3C-licentie – zie `wetsanalyse-rijk/BRON.md`). `H2-JAS.md` is de gezaghebbende klassenindeling;
  `references/jas-klassen-referentie.md` in de skill is daarvan de operationele uitwerking, mét
  regelverwijzingen terug naar deze bron. `bronnen/` bevat het manifest van de lokaal bewaarde
  originelen, `referentieset/` de juridische referentieset voor validatie.

  **Lokaal-only, bewust niet in de repo:** `wetsanalyse-boek.md` (het boek van Boom uitgevers) en
  de readers van het Expertisecentrum BRM (`*.pages.md` en als PDF, "bestemd voor gebruik binnen de
  Belastingdienst"). Deze repo is publiek; dat materiaal is van derden en hoort er niet in. De
  `.gitignore`-regels staan op de **vorm** van het bestand in plaats van op één map (`docs/**/*.pdf`,
  `docs/**/*.pages.md`, `docs/**/wetsanalyse-boek.md`), omdat een te specifiek pad een kopie op een
  andere plek doorlaat. Heb je het materiaal lokaal, dan werkt het gewoon; controleer na een
  wijziging aan die regels altijd met `git check-ignore -v <pad>`.
- `docs/regelspraak/` – de RegelSpraak-specificaties (PDF), voor de latere formaliseringsfase.
  Ook lokaal-only (gitignored), dus afwezig in een verse kloon.
- `docs/architectuur/annotatie-bronnodes.md` – de **geldende specificatie** van de annotatielagen:
  eigenaarschap en ankers, opslag en projectie, de leestools en het uitvoeringsspoor.
- `docs/architectuur/adr-001-hybride-jas-pijplijn.md` – het ontwerp van de annotatieketen
  (deterministische detectie → kandidaten → kleine classifier → gerichte review); de enige route.
  Lees het vóór je aan de detectoren, de classifier of de eval werkt: het legt vast welke kennis in
  regels en tests hoort in plaats van in prompts. `adr-002-taalprovider.md` legt de taalanalyse
  (spaCy) vast. `adr-003-nl-sbb-begrippencontract.md` maakt NL-SBB het datacontract voor
  begrippen (activiteit 3), niet alleen het exportformaat. `adr-004-begrippenketen.md` ontwerpt
  de keten die betekenisgroepen voorstelt, in de vorm van `hybrid_v1`. `adr-005-vraag-lex-en-agents.md`
  legt Vraag Lex en de agents vast (F3; de supervisor is met ADR-016 §A7 vervallen). `adr-006-generieke-begrippen.md` legt
  het generieke begrippenkader boven de werkgebieden vast (spoor N). `adr-007-llm-pad-en-verwerker.md` is
  een concept: wat vastligt over het LLM-pad en wat de eigenaar nog moet besluiten. `adr-008-antwoordsjablonen.md`
  legt het antwoord als toolaanroep vast: vaste blokken per vraagtype, de feiten uit de code. `adr-009-werkgebiedrapport.md` legt het rapport van een werkgebied vast: één JSON-document waaruit PDF en Markdown komen. `adr-010-agentarchitectuur.md` legt het eindbeeld van de agents vast: routering in code, vaste workflows voor vaste vragen, taakagents met een contract, en één open laag; met gedeelde modelstap, context en kwaliteitsmeting. `adr-011-relaties-tussen-markeringen.md` legt de relaties tussen markeringen vast (deelactiviteit 2c): een catalogus in de skill, opslag per drager, een impliciete partij alleen door de jurist, en het regelskelet als grondstof voor activiteit 3b. `adr-012-multi-agent-regie.md` legt de regie binnen een werkgebied vast: een regisseur in code die per deelvraag een kindgesprek met een gewone run start, met de jurist als poort tussen bronnen zoeken en annoteren. `adr-014-catalogus.md` (concept) legt de catalogus vast: één beschrijving per onderdeel (methode, rol, specialist, agent, workflow, route, connector, sjabloon, regelset), afgeleid uit de bestaande registers, in de app in te zien en via een PR in de repo te wijzigen (het voorstellen vanuit de app, C7, is vervallen); werkdocument `catalogus.md`. `adr-015-contextbeheer.md` legt het contextbeheer van de antwoordlus vast: een voorvoegsel dat een uur in de cache blijft, de context van de beurt ná de historie, en een venster dat aangroeit en alleen bij de grens opruimt; geen compaction of context editing van de API. `adr-016-centrale-agent-en-werkplaats.md` (concept) legt het totaalplan vast: één centrale agent per gesprek die een gewone vraag zelf beantwoordt en voor werk dat zich daarvoor leent subagents opstelt, elk met een profiel uit één register (skills, tools, connectors, MCP's), met de routes in code ervoor, de regisseur als tool, en rapporten en gebundelde vragen naar boven; en de werkplaats om skills, profielen en later MCP's in Lex te maken (concept, proef op acceptatie, concept-PR, actief na uitrol). `adr-018-afleidingsregels.md` legt de afleidingsregels (3b) in Lex vast: een regel als eigen object zoals een begrip, één regel per uitvoer met gevallen, de grondslag in gemarkeerde formuleringen, een afgeleide regeltekst, open punten met interpretatiekeuzes, en de regelkaart in de keten als artefact. `adr-020-rang-en-geldigheid.md` (aangenomen 4 dec 2026, spoor X4b) legt de normhiërarchie en het tijdsmodel in het gedeelde bronmodel vast: één tabel met de rang per brontype (een beleidsregel via `bwb:soort`), één type `Geldigheid` (van, tot, of onbekend), rang en geldigheid op elk antwoordblok uit code, en sjablonen die een bron weigeren waarvan de rang de bewering niet mag dragen (zoals nu een `doc:`-id in een wettekstblok); de peildatum geeft de code mee, niet het model (uitgevoerd in X4c).
- `docs/architectuur/annotatieketen.md` – hoe de annotatieketen **nu** werkt: stappen,
  configuratie (`CLASSIFIER_GRANULARITEIT` e.d.), beslisbeleid, detectoren en bekende beperkingen.
  `docs/architectuur/metingen/README.md` is het meetlogboek: welke meting bij welke code hoort.
  Meetbestanden zijn bewijs en worden niet achteraf gewijzigd.
- `docs/wetsanalyse-workbench/` – de JAS-annotatie-ontologie (het RDF-model van de lagen).
- `docs/ontologie/` – de **gegenereerde** referentie van alle ontologieën in de graaf (klassen, eigenschappen,
  verplicht/optioneel uit de shapes, named graphs, versie per ontologie). Wijzig je de T-Box, een shape of een
  vocabulaire, draai dan `tools/graph-qa/scripts/genereer_ontologie_docs.py` (en verhoog de versie in `versies.json`
  met een regel in `CHANGELOG.md`); `--check` is een kruistest. `wa-vocabulaire.ttl` en `kg-vocabulaire.ttl` zijn
  alleen documentatie en worden nooit in GraphDB geladen.
- `docs/PLAN.md` – het **enige plan**: de sporen met hun stand (tabel *Open sporen*) en de open
  keuzes. Lees spoor E vóór je aan retrieval of grounding werkt, want het stelt eisen aan beide.
- `docs/observability.md` en `docs/schrijfrichtlijn-lex.md` (de toon van Lex; zijn identiteit staat in
  `tools/graph-qa/agent/prompts.py`).
