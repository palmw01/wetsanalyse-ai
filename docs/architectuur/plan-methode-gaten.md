# Plan: wat van de methode Wetsanalyse nog ontbreekt in Lex

7 dec 2026. Status: **concept**, ter bespreking met de eigenaar. Er is niets gebouwd; dit plan legt de methode naast
wat er staat en stelt een volgorde voor. Activiteit 6 (het kennismodel: feitmodel, regelmodel, procesmodel) valt
buiten dit plan, net als buiten de skill.

**Stand 12 dec 2026:** fase 1–5 zijn gebouwd en op acceptatie, 7–8 dec 2026: fase 1 en 2a–2c-1 (#2173), 2c-2 tot en
met 2e (#2180), fase 3 (#2190, #2191), fase 4 (#2203, #2207, #2212, #2213) en fase 5 (#2220, #2224), met de metingen
van 5c en 5e (#2225, #2226). Daarna de fixrondes voor 5c en 5e (#2232, #2241, #2243, #2245, #2249) met hun nametingen.
Open volgens §4 *Later of in een ander spoor*: G9, G14 en G15.

> **Over het materiaal.** Het boek (M01), de Handleiding (M02) en de Leidraad (M03) zijn van derden en staan niet in
> deze repo. Dit plan beschrijft ze in eigen woorden, met een vindplaats (hoofdstuk, paragraaf, deelactiviteit of
> pagina). De codes M01–M16 en P01–P24 zijn die van het bronregister van de skill
> (`.claude/skills/wetsanalyse/references/bronnen.md`).

## Samenvatting

- **Lex dekt de kern van activiteit 1 tot en met 3 goed.** Het werkgebied met vraagkaarten, de bronselectie per
  deelvraag langs de zoekvragen, markeren en classificeren, de relaties met het diagram per centrale formulering en de
  sluitendheid, begrippen in NL-SBB met voorbeelden als stelling, waardebereik en klasse, de regel als object met
  gevallen, dragers en een voorbeeldtabel met oordeel, en het open punt met lezingen en een besluit: het staat er, met
  poort, revisies en de jurist als beslisser.
- **De gaten zitten vooral na het maken: in het samenbrengen, valideren en opleveren.** Er is geen overzicht van alle
  open punten van een werkgebied, geen oplevering van interpretaties aan het beleid of de wetgever (activiteit 5), geen
  traceerbaarheidsoverzicht van resultaat naar bron (deelactiviteit 3d), geen hoofdstuk afleidingsregels in het
  rapport, en de controles van de methode (elk begrip een voorbeeld, bij elke variabele het object) zijn signalen die
  niemand verzamelt.
- **Het grootste gat is het juridisch scenario, en daarover is nu besloten.** De methode gebruikt het in 1c, 1e, 3c en
  4a. Op 13 nov 2026 is het bij de skill wetsuitvoering gelegd, die aan geen rol van Lex gekoppeld is. Daardoor
  ontbreken ook het verband deelvraag ↔ gebeurtenis (1e) en de werkvolgorde vanuit de gebeurtenis (het omslagpunt van
  activiteit 1 naar 2). **Besluit van de eigenaar (7 dec 2026): dat besluit wordt herzien. Het juridisch scenario hoort
  bij de methode Wetsanalyse, zoals het boek en de Handleiding het voorschrijven.** §3 *Het juridisch scenario* werkt
  uit wat dat betekent (G10a–G10e); de akte en de JRM-classificaties blijven bij wetsuitvoering.
- **Afleidingsregels kun je nog niet maken in Lex.** De regel is een object, maar de UI en Lex kunnen hem alleen lezen
  en beoordelen; nieuwe regels komen via de api of een importscript. Dat is spoor V (R3–R7), dat wacht op een apart
  besluit. Dit plan herhaalt dat spoor niet, maar zet het in de volgorde.
- **Voorgestelde eerste fase (veel waarde, weinig kosten, geen meting):** één lijst open punten per werkgebied met
  invoer bij begrip en markering, een oplevering per geadresseerde (beleid, wetgever), afleidingsregels in het rapport,
  synoniemen als signaal voor de wetgever en de goedgekeurde voorbeelden gebundeld. Alles in api en werkplek, uit data
  die er al is. Het juridisch scenario is fase 2: eerst de skill en de grens met wetsuitvoering, dan het object, de
  koppelingen van 1e en 1g en de intake.

## 1. Wat ik heb gelezen en hoe ik oordeel

**De methode.** De skill `wetsanalyse` (`SKILL.md` en alle `references/`, vooral `bronnen.md`, `werkgebied.md`,
`analyseprotocol.md`, `afleidingsregels.md`, `begrippen.md`, `relaties.md` en `kwaliteit.md`); de Leidraad (M03,
hoofdstuk 2 en de tabellen van hoofdstuk 3 en 4, p. 5–22); de Handleiding (M02, §3.3–3.8); het boek (M01, h.3 de zes
stappen en h.5 §5.5); de Rijksspecificatie (M04, H1–H3).

**Lex.** `CLAUDE.md` (root, api, frontend, graph-qa), `docs/PLAN.md` (open sporen), ADR-001, 004, 005, 011, 012, 016 en
018 met `plan-afleidingsregels-in-lex.md` en `plan-methodes-scheiden.md`. Elk oordeel hieronder is in de code
nagekeken: de contracten en routes in `api/app/`, de agents in `tools/graph-qa/agent/`, de componenten in
`frontend/components/` en `frontend/lib/`. Een plan of beschrijving telt niet als bewijs.

**Oordelen.**
- **volledig**: de methode vraagt het en Lex doet het, met de jurist als beslisser;
- **deels**: er staat iets, en er staat bij wat mist;
- **ontbreekt**: er is geen vastlegging, route of UI.

## 2. De methode, stap voor stap, naast Lex

De Leidraad kent vier startactiviteiten en zes hoofdactiviteiten met deelactiviteiten (M03 §2.1–2.4). Het boek noemt
de hoofdactiviteiten stappen (M01 h.3). De Handleiding werkt ze uit en voegt controles toe (M02 §3.3–3.7). Per stap:
wat de methode vraagt, waar het staat, en het oordeel.

### Startactiviteiten (M03 §2.2, analyseresultaten 1–3 op p. 17)

- **a. Aanleiding, context en doel beschrijven.** Met een vaste lijst aanleidingen en doelen, context vrij. —
  **Deels.** De vraagkaarten van de werkgebied-intake kennen de vaste lijsten (`AANLEIDINGEN` en `DOELEN` in
  `tools/graph-qa/agent/werkgebied_intake.py`), maar de api bewaart alleen platte tekst
  (`api/app/werkgebied_contracts.py`, `WerkgebiedInvoer`). Wat er gekozen is, is daarna niet meer te lezen of te
  gebruiken.
- **b. Projecttypologie benoemen.** Welk soort traject het is; stuurt de keuze van activiteiten en team (M03 §2.2 b en
  hoofdstuk 3). — **Ontbreekt.** Alleen uitlegtekst (`frontend/lib/wetsanalyseUitleg.ts`). P13 sloot b–d bewust uit.
- **c. De hoofd- en deelactiviteiten kiezen.** De minimale set bij aanleiding en doel, met een reden voor meer (M03 §2.2
  c en de tabel van hoofdstuk 3). — **Ontbreekt.** Lex kent per werkgebied geen gekozen set; "werk dit werkgebied
  uit" (ADR-012) loopt altijd dezelfde fasen.
- **d. Het multidisciplinaire team samenstellen.** Disciplines met hun taak, en de personen erbij (M03 §2.2 d). —
  **Ontbreekt** op het werkgebied. Een veld `discipline` bestaat alleen op regels en open punten
  (`api/app/regel_contracts.py`).

### Activiteit 1: het werkgebied bepalen (M02 §3.3, M03 §2.4, analyseresultaten 1–7)

- **1a. De hoofdvraag of hoofdtaak formuleren.** — **Volledig.** Het veld analysevraag, met de vraagkaart.
- **1b. Minstens één gangbaar praktijkvoorbeeld, meer gaat van gangbaar naar zeldzaam.** — **Deels.** Eén tekstveld
  `praktijkvoorbeeld`; geen lijst, geen volgorde. Lex verzint er terecht geen.
- **1c. Juridische scenario's opstellen vanuit de praktijkvoorbeelden.** Het praktijkvoorbeeld in een vaste structuur:
  één pad van één burger of bedrijf, de juridisch relevante gebeurtenissen in chronologische volgorde, te beginnen met
  het meest rechttoe-rechtaan geval, het *happy scenario* (M02 §3.3.2 c, met het voorbeeld Zorgtoeslag in §3.3.4). —
  **Ontbreekt.** Op 13 nov 2026 bij de skill wetsuitvoering gelegd; die skill heeft `"rollen": {}` en
  `agent/methodekeuze.py` weigert een verzoek om een scenario met een vaste melding. Dat besluit is op 7 dec 2026
  herzien (zie §3, G10).
- **1d. Deelvragen formuleren.** Met twee soorten (direct voor de hoofdvraag, of indirect over het begrippenkader) en
  een indeling naar onderwerp, voor de volgorde en de verdeling van het werk (M02 §3.3.2 d). — **Grotendeels volledig.**
  Eigen tabel met status, herkomst en opvolging; de deelvragen-agent stelt voor en verbetert. De soort en het onderwerp
  hebben geen veld (G17).
- **1e. Deelvragen verbinden met de gebeurtenissen.** Met de controle dat elke deelvraag minstens één gebeurtenis heeft
  en andersom (M03 p. 18, resultaat 5). — **Ontbreekt.** Er is één veld `gebeurtenis` per werkgebied, dat alleen als
  zoekterm werkt (`agent/zoekvragen.py`). Geen gebeurtenis per deelvraag en geen controle.
- **Wat erbuiten valt en het zoekbereik.** Projectvelden van de skill (P13), geen deelactiviteit van de Leidraad. —
  **Volledig** (`afbakening`, `regelingen`).
- **1f. De relevante wet- en regelgeving en beleidsregels verzamelen.** Primaire juridische bronnen, ook
  uitvoeringsbeleid (M03 p. 11; M02 §3.3.2 f). — **Deels.** De bronselectie langs de vier zoekvragen (M14, P17) werkt
  goed voor wat in de BWB staat; een bron in de selectie moet een BWB-urn zijn (`api/app/bronselectie_contracts.py`).
  Uitvoeringsbeleid buiten de BWB (een beleidsregel in de Staatscourant, een intern document via ADR-019 of de
  kennisbank) kan Lex lezen en citeren, maar niet als bron selecteren of als grondslag van een regel gebruiken.
- **1g. Deelvragen en gebeurtenissen verbinden met de bronnen.** Met een inschatting van omvang en afbakening. —
  **Deels.** Deelvraag ↔ bron is gebouwd, met de dekkingscontrole (`GET …/deelvragen/dekking`). Gebeurtenis ↔ bron
  ontbreekt, omdat er geen gebeurtenissen als object zijn.
- **Omslagpunt van 1 naar 2.** Begin bij de eerste gebeurtenis van het meest gangbare scenario, en neem meteen de
  formuleringen die over het hele scenario gaan (de basis van het begrippenkader) mee (M03 p. 11; M02 §3.3.3). —
  **Ontbreekt.** De regie (ADR-012) werkt per deelvraag, niet vanuit een gebeurtenis; er is geen stap "eerst de
  basisformuleringen".

### Activiteit 2: de juridische structuur zichtbaar maken (M02 §3.4, M03 §2.4, analyseresultaten 8–10)

- **2a. Afbakenen door te markeren.** — **Volledig.** De annotatieketen (ADR-001) stelt voor; de jurist markeert zelf,
  wijzigt de grens, verwijdert (`api/app/annotatie_v2.py`, `NodeAnnotatiePaneel.tsx`).
- **2b. Een klasse geven.** Met toelichting; overlap mag bij een andere functie. — **Volledig.** Klasse, subtype,
  toelichting, alternatieven, aandacht, review en audit; export in JSON, CSV, PDF en TriG.
- **2c. Een diagram per centrale klasse.** Met alleen formuleringen die aan een centrale klasse hangen (M03 p. 12;
  M02 p. 33–35). — **Volledig per bepaling.** Diagram per centrale formulering, sluitendheid met gaten en losse
  markeringen, het gat als open punt (`api/app/diagram.py`, `GET /sluitendheid`). Een diagram dat begint bij een
  gebeurtenis uit het werkgebied, over bepalingen heen, bestaat niet; zie het omslagpunt.
- **Normeenheden en grammaticale ontleding vastleggen.** Werkstroom B stap 2 en analyseprotocol §2 (P02, een
  projectkeuze; de Handleiding noemt het als hulpmiddel bij de interpretatie, M02 §3.5.3). — **Deels, en terecht.** De
  keten ontleedt intern (UD-parse in `jas_pipeline/relaties.py`) en de rol `duiding` krijgt de instructie, maar er is
  geen vastlegging per normeenheid. Ik stel niet voor die te bouwen (§3, G15).

### Iteratie van activiteit 2 naar 3–5 per diagram (M03 p. 11–12)

Per geclassificeerde formulering uit een diagram: activiteit 3 (begrip, zo nodig regel, voorbeelden, eigenschappen),
4 (valideren) en 5 (interpretaties duiden), en dan de volgende gebeurtenis. — **Deels.** Elke stap bestaat los, en de
begrippendekking per element (`begrip_onderhoud_store`) laat zien wat nog geen begrip heeft. Een werkstroom "werk dit
diagram uit", die de formuleringen van één diagram door 3, 4 en 5 haalt, bestaat niet.

### Activiteit 3: de betekenis vaststellen (M02 §3.5, M03 §2.4, analyseresultaten 11–18)

- **3a. Begrippen: naam, definitie, voorbeelden als stelling, kenmerken en relaties.** — **Grotendeels volledig.**
  `api/app/begrip_contracts.py`: naam, alternatieve termen, definitie met herkomst, uitleg in B1, toelichting,
  voorbeelden met oordeel wel/niet/onzeker en toelichting, waardebereik, geldigheid, klasse uit de passages met een
  eigen keuze en reden, relaties met type en richting, status, revisies. Wat mist:
  - een **soort percentage** in het waardebereik (M01 h.3 stap 3a noemt het);
  - een eigenschap **"is kenmerk van"** op het begrip: nu alleen een signaal als de annotatierelatie `kenmerk`
    ontbreekt (`begrip_store.eenduidigheid`);
  - **interpretatiebronnen** bij een begrip (M03 resultaat 22 en 12; M02 §3.5.4): een uitspraak of passage uit de
    wetsgeschiedenis die de definitie draagt. Er is geen veld; `definitie_onderbouwing` is een alleen-lezen weergave van
    het voorstel van Lex;
  - de status **gevalideerd** naast geaccordeerd (M01 h.3 stap 3a): nu één stand.
- **Andere kennisbronnen als tabel** (M03 resultaat 11: potentieel uitvoeringsbeleid uit de praktijk). — **Ontbreekt**
  als verzameling; zie 1f en activiteit 5.
- **Synoniemen en inconsistente termen signaleren aan de wetgever** (M02 §3.5.2 a, bij het begrip). — **Deels.** De
  begrippenketen brengt formuleringen met één betekenis samen, en er is een signaal bij een homoniem. Een open punt voor
  de wetgever ontstaat niet vanzelf.
- **3b. Afleidingsregels.** — **Deels.** De regel is een object (ADR-018, R1–R2): soort, regelbegrip, invoer, gevallen
  met een voorwaardenboom, dragers, parameterwaarden, afgeleide regeltekst, gaten uit `regelgaten.json`, poort en
  accorderen. Maar: geen route in de werkplek om een regel te maken of te wijzigen (`frontend/lib/api.ts` heeft alleen
  lezen en beoordelen), en Lex leest alleen (`agent/tools/regel_tools.py`, `agent_toegang.py`). Dat is spoor V, R3–R7.
- **3c. De scenario's aanvullen met de resultaten.** Een rechtsbetrekking of rechtsfeit dat in activiteit 2 en 3 een
  begrip kreeg, kan het scenario wijzigen of een nieuwe variant vragen (M02 §3.5.2 c; M03 resultaat 16). —
  **Ontbreekt** (volgt uit 1c).
- **3d. Begrippen en regels relateren aan de bronnen.** Eén overzicht van alle resultaten met hun relaties, voor
  uitlegbaarheid en rechtmatigheid (M03 resultaat 17). — **Deels.** De herleiding staat per object (koppelingen bij een
  begrip, dragers bij een regel, `hangt_aan` en grondslag bij een open punt). Een overzicht over het werkgebied, resultaat
  naar bron, bestaat niet.
- **Interpretatie en jurisprudentie** (M01 h.3 stap 3 c–d; M02 §3.5.3–3.5.4). — **Deels.** Het open punt draagt de
  lezingen, de interpretatiemethode en de te toetsen bronnen (wetsgeschiedenis, jurisprudentie). De connectors
  Kamerstukken en Rechtspraak en de subagents `wetsgeschiedenis_lezen` en `rechtspraak_lezen` werken in het gesprek.
  Wat ontbreekt: Lex vult `te_toetsen` niet uit die bronnen (R6b), en de weging van jurisprudentie uit M02 §3.5.4
  (incidenteel of bestendig, welke instantie, definitief of niet) heeft geen plek.

### Activiteit 4: valideren (M01 h.3 stap 4; M02 §3.6; M03 resultaten 19–20)

- **Review door de disciplines.** Al tijdens de analyse, met opmerkingen die het team bespreekt (M01 h.3 stap 4). —
  **Deels.** Beoordelen met reden en audit voor markeringen, begrippen, dragers, voorbeelden en open punten; commentaar op
  een markering. Geen discipline per beoordelaar en geen gebundelde reviewronde.
- **Valideren met concrete voorbeelden bij een begrip.** — **Volledig.** Voorbeelden als stelling met oordeel en
  toelichting.
- **4a. Afleidingsregels toetsen met de juridische scenario's.** Per rechtsfeit de juridische begintoestand, het
  rechtsfeit, de rechtsgevolgen en de toestand erna, vanuit één persoon; het team speelt de praktijksituatie na met de
  analyseresultaten als spelregels (M02 §3.6.2 a; M01 h.3 stap 4 b, met het voorbeeld van de vliegbelasting). —
  **Ontbreekt** (volgt uit 1c).
- **4b. Voorbeeldreeksen.** Invoer en uitvoer met waarden, inclusief onbekend en een geval dat niet kan; per kolom: kan
  dit, en is de uitkomst juridisch juist. — **Deels.** De voorbeeldtabel bij een regel staat er (`RegelVoorbeeld`: waarden
  per invoerbegrip, verwachte uitkomst, oordeel open/juist/onjuist/kan niet, wie en waarom). De api **rekent niet**: hij
  toetst alleen of een voorbeeld bij het gekozen geval past (`regel_store.toets_voorbeeld`). En de waarden worden niet
  getoetst tegen het waardebereik van het begrip, wat de skill wel zegt (`begrippen.md`, *Het waardebereik*).
- **Validatiegevallen als verzameling.** Goedgekeurde voorbeelden als testgevallen voor de bouw (M02 §3.6.2 b; M03
  resultaat 24). — **Ontbreekt.** De voorbeelden hangen per regel en per begrip.
- **De controles van de methode** (M02 §3.6.1):
  - bij elke gebeurtenis en rechtsbetrekking in een scenario een bron, bij elk rechtsfeit een rechtsgevolg —
    **ontbreekt** (geen scenario);
  - bij elke variabele: van welk object is zij een kenmerk — **deels**, een signaal per begrip;
  - elk begrip een definitie en minstens één voorbeeld — **deels**: de definitie is een poort, het voorbeeld een signaal.
  De signalen staan per begrip; niemand ziet ze bij elkaar.
- **De kwaliteitsrubriek** (`references/kwaliteit.md`, P09). — **Ontbreekt** in de code. Ze is ook geen deel van het
  methodepakket, dus Lex kent haar niet.

### Activiteit 5: ontbrekend uitvoeringsbeleid signaleren (M01 h.3 stap 5 en h.5 §5.5.3; M02 §3.7; M03 resultaat 21)

- **Interpretaties en nadere invullingen vastleggen.** — **Volledig als object.** Het open punt met de vier soorten,
  lezingen, besluit, motivering, methode en geadresseerde (`api/app/open_punt_contracts.py`). Lex mag er een aanmaken,
  niet besluiten.
- **Ze opleveren aan de beleidsverantwoordelijken.** Een overzicht van alle interpretaties en invullingen, als opmaat
  naar beleidsregels (M03 resultaat 21; M02 §3.7.4). — **Deels.** De api heeft een lijst per werkgebied met filters
  (`GET …/open-punten?status&soort`), en het rapport heeft hoofdstuk 7 *Open punten*. Maar de werkplek roept de lijst
  alleen per regel aan (`OpenPunten.tsx`), een open punt bij een begrip of markering is in de UI niet in te voeren, en er
  is geen oplevering per geadresseerde.
- **De vorm noemen: beleidsregel of intern document; een werkinstructie is geen beleid** (M01 h.5 §5.5.3, P22). —
  **Ontbreekt.** De geadresseerde is beleid of wetgever, de vorm wordt niet vastgelegd.
- **Verborgen beleid in bestaande IT of documentatie** (M02 §3.7.3; M03 tabel bij de aanleiding "IT vernieuwen"). —
  **Deels.** De skill zegt het, en een open punt kan het dragen; er is geen ingang om een bestaand systeem of document als
  vindplaats van een keuze aan te wijzen, behalve een vrij "stuk".
- **Terugkoppeling aan de wetgever** (M01 h.5 §5.5.4, een ontwikkelpunt, geen stap). — **Deels.** Alleen
  `geadresseerde = wetgever` met status gesignaleerd.

### Het dossier als geheel

- **Werkgebiedrapport** (ADR-009). — **Deels.** PDF en Markdown met werkgebied, deelvragen en bronnen, analyse per
  bepaling, begrippen en open punten, met bijlagen. **Afleidingsregels ontbreken**; ze gaan alleen los als Markdown.
- **Het analysedossier van de skill** (`assets/analysedossier.md`, normeenheden N, interpretaties I). — **Deels**; het
  rapport is de vorm die Lex levert, het sjabloon is voor wie de skill in Claude gebruikt.

## 3. De gaten uitgewerkt

Elk gat met een code G1–G17. Moeilijkheid: **S** (dagen, één component, bestaande data), **M** (één tot twee weken,
api en werkplek of een nieuwe taak), **L** (meer dan twee weken, een nieuw object met agent, of een open ontwerp).
"Meting" volgt ADR-010 en het lichte regime: een wijziging van de methodetekst tussen de markers of van een modelstap
vraagt een meting; een deterministische wijziging in api of werkplek niet.

### G1. Eén lijst open punten per werkgebied (activiteit 5)

- **Wat de methode vraagt.** Alle interpretaties en invullingen bij elkaar, zodat het team en het beleid ze zien
  (M03 resultaat 21; M02 §3.7).
- **Waar in Lex.** Een artefact `open-punten` naast *Afleidingsregels* in `ARTEFACT_SOORTEN`
  (`frontend/lib/werkgebiedPaden.ts`), op de bestaande route `GET …/open-punten` met filters op soort, stand,
  geadresseerde en waar het aan hangt. Het artefact is lezen, bewerken en besluiten: kiezen van een lezing gebeurt hier,
  met dezelfde besluitroute als op de regelkaart. Invoer van een open punt ook bij een begrip en bij een markering
  (de api kent die `hangt_aan` al). Generieke componenten: `Lijst`, `StatusLabel`, de besluitkaart van `OpenPunten.tsx`.
  *Vraag Lex* per rij voor onderbouwing; niets start Lex vanaf het artefact.
- **Afhankelijk van.** Niets nieuws in de api.
- **Moeilijkheid.** S. **Waarde.** Hoog: activiteit 5 wordt zichtbaar, en de jurist ziet wat nog open is voor hij
  oplevert.
- **Meting.** Nee.

### G2. Oplevering per geadresseerde, met de vorm (activiteit 5, stap 7)

- **Wat de methode vraagt.** Interpretaties en invullingen ter oplevering aan de beleidsverantwoordelijken, met de
  vorm die het beleid nodig heeft (beleidsregel of intern document; M01 h.5 §5.5.3). Bevindingen voor de wetgever (M01
  h.5 §5.5.4; M02 §3.5.2 a bij synoniemen).
- **Waar in Lex.** Een veld `vorm` op het besluit van een open punt (`beleidsregel`, `intern_document`, leeg), alleen
  bij soort ontbrekend uitvoeringsbeleid; de werkinstructie is uitdrukkelijk geen keuze. Een export van G1 per
  geadresseerde (Markdown als lijst, PDF via de rapportzetter): per punt de norm met vindplaats, de lezingen met
  grondslag, de gekozen lezing en wie koos, de gevraagde vorm. Hergebruik `werkgebied_rapport` hoofdstuk 7 als bron.
- **Afhankelijk van.** G1.
- **Moeilijkheid.** S. **Waarde.** Hoog: dit is het product van activiteit 5, en het eerste wat een opdrachtgever
  doorstuurt.
- **Meting.** Nee. De skill noemt de vorm al (`afleidingsregels.md`, *Wat open blijft*), buiten de markers.

### G3. Afleidingsregels in het rapport

- **Wat de methode vraagt.** Het dossier draagt de regels (M03 resultaat 15 en 17).
- **Waar in Lex.** Een hoofdstuk *Afleidingsregels* in `api/app/werkgebied_rapport.py`, na de begrippen: per regel de
  regeltekst, de gevallen, de dragers met vindplaats, de voorbeeldtabel met oordelen, de gaten en de open punten. Schema
  van het rapportdocument omhoog. Dit is het rapportdeel van R7 in spoor V; het kan los.
- **Afhankelijk van.** Niets; R1 ligt er.
- **Moeilijkheid.** S. **Waarde.** Middel-hoog: zonder dit is het rapport onvolledig zodra een team regels heeft.
- **Meting.** Nee.

### G4. Traceerbaarheidsoverzicht (deelactiviteit 3d)

- **Wat de methode vraagt.** Elk begrip en elke regel herleid tot de primaire bronnen, in één overzicht (M03 resultaat
  17; M02 §3.5.2 d).
- **Waar in Lex.** Een leesweergave per werkgebied, afgeleid in de api uit wat er is: begrip → koppelingen → markering
  → bronnode (jci-uri); regel → dragers → markering; open punt → `hangt_aan` en grondslag. Per resultaat de stand en de
  rol van de bron (analyseren of context, met het gat `rust_op_contextbron`). Een resultaat zonder bron staat bovenaan.
  Als tab van het artefact *Analysedossier* en als CSV-export. Geen nieuw opgeslagen object.
- **Afhankelijk van.** Niets.
- **Moeilijkheid.** M (de afleiding raakt drie stores, plus een vormtest in `tests/poort/`). **Waarde.** Hoog voor
  rechtmatigheid en uitlegbaarheid, het kernargument van de methode.
- **Meting.** Nee.

### G5. De methodecontroles als één toets (activiteit 4)

- **Wat de methode vraagt.** De controles van M02 §3.6.1 en de kwaliteitsrubriek (P09).
- **Waar in Lex.** Een deterministische werkgebiedtoets in de api (`werkgebied_toets.py`), opgebouwd uit wat er al
  per object is: begrip zonder voorbeeld, variabele zonder object, begrip zonder bron om te analyseren, regel zonder
  beoordeeld voorbeeld, regel met gaten, voorbeeld waarvan een waarde buiten het waardebereik valt, open punt zonder
  besluit, diagram niet sluitend, deelvraag zonder bron. Per rubriekaspect: voldoende, tekort, niet beoordeelbaar of niet
  van toepassing, met de onderliggende items. Een tab *Toets* op het analysedossier en een paragraaf in de verantwoording
  van het rapport. Wat een model nodig heeft (interpretatie onderbouwd? grammatica juist?) staat als "niet beoordeelbaar
  door de code" en blijft bij de jurist.
- **Afhankelijk van.** G4 voor de bronnenkant; kan zonder beginnen.
- **Moeilijkheid.** M. **Waarde.** Hoog: één blik op "is dit af", en de basis voor fase 2.
- **Meting.** Nee. "Minstens één voorbeeld" is een signaal, geen poort bij accorderen (besluit V2).

### G6. Begripskenmerken die de methode noemt (3a)

- **Wat de methode vraagt.** Soort percentage; eigenschap van welk object; interpretatiebronnen bij een begrip; de
  status gevalideerd (M01 h.3 stap 3a; M02 §3.5.2 a; M03 resultaten 12, 14 en 22).
- **Waar in Lex.** `api/app/begrip_contracts.py`: `percentage` in `WaardeSoort`; een optioneel veld `kenmerk_van`
  (verwijzing naar een ander begrip, gevuld uit de relatie `kenmerk` als die er is, anders door de jurist); een lijst
  `interpretatiebronnen` met soort (wetsgeschiedenis, jurisprudentie, beleid, literatuur), vindplaats (Kamerstuk, ECLI,
  stuk-id), een korte duiding in eigen woorden en, bij jurisprudentie, instantie en of de uitspraak definitief is
  (M02 §3.5.4). De projectie naar NL-SBB neemt de bronnen als `dct:source` mee (ADR-003 toetsen). De begripskaart krijgt
  de velden in `BegripKenmerken.tsx`. Gevalideerd komt als eigen status naast geaccordeerd (besluit V3).
- **Afhankelijk van.** Niets. **Moeilijkheid.** S–M (contract, migratie in `reconcile_schema`, projectie, kaart).
- **Waarde.** Middel: dichter bij resultaat 22, en de basis voor G12.
- **Meting.** Nee voor de velden. Laat de begrippen-agent ze vullen, dan is dat een modelstap met een lichte meting.

### G7. Meer praktijkvoorbeelden, van gangbaar naar zeldzaam (1b)

- **Wat de methode vraagt.** Minstens één gangbaar voorbeeld; meer scherpt de analyse, in volgorde van voorkomen (M02
  §3.3.2 b; M03 p. 10).
- **Waar in Lex.** Praktijkvoorbeelden als lijst op het werkgebied (tekst, volgorde, "meest gangbaar" als vlag op de
  eerste), met het huidige veld als eerste rij. De intake-stapmachine blijft één vraagkaart; *Vul het dossier aan* krijgt
  "nog een voorbeeld". Lex verzint er nog steeds geen. De voorbeelden worden zichtbaar in het rapport; elk scenario (G10b)
  komt uit één voorbeeld, het happy scenario uit het meest gangbare.
- **Afhankelijk van.** Niets. **Moeilijkheid.** S–M.
- **Waarde.** Hoog, omdat het scenario erop rust (fase 2).
- **Meting.** Licht: de vraagkaart verandert, het model niet (één run van de intake-set).

### G8. Aanleiding en doel als keuze in de api, met projecttypologie en activiteitenset (startactiviteiten a–c)

- **Wat de methode vraagt.** De aanleiding en het doel uit een vaste lijst, de projecttypologie, en daaruit de minimale
  set activiteiten (M03 §2.2 a–c en de tabel van hoofdstuk 3).
- **Waar in Lex.** De api bewaart de code van de gekozen aanleiding en het gekozen doel naast de tekst (nu plat
  geslagen in `werkgebied_intake.py`). Een veld `typologie` met de lijst van M03 in eigen woorden. Een **advies in code**:
  bij aanleiding en typologie de minimale activiteiten volgens de tabel van M03 hoofdstuk 3, als voorstel op de
  werkgebiedpagina, dat de jurist overneemt of aanpast met een reden. De gekozen set stuurt "werk dit werkgebied uit"
  (ADR-012): een fase die niet gekozen is, wordt overgeslagen of gemeld.
- **Afhankelijk van.** Niets voor de velden; het sturen van de regie hangt aan ADR-012.
- **Moeilijkheid.** M. **Waarde.** Middel: Lex past de diepgang aan het doel aan, zoals de Leidraad beoogt. P13 sloot
  dit bewust uit; besluit V4 laat typologie en activiteitenset nu toe.
- **Meting.** Licht als de intake een vraagkaart erbij krijgt; nee voor de velden alleen.

### G9. Het team bij een werkgebied (startactiviteit d)

- **Wat de methode vraagt.** Disciplines met hun taak, gekoppeld aan personen (M03 §2.2 d, resultaat 3).
- **Waar in Lex.** Leden van een werkgebied met een discipline uit een vaste lijst; de beoordeling van een begrip, regel
  of open punt neemt de discipline van de beoordelaar mee (het veld bestaat al op regels en open punten). Werkgebieden zijn
  gedeeld; dit voegt alleen wie-doet-wat toe, geen rechten.
- **Afhankelijk van.** Niets. **Moeilijkheid.** S–M. **Waarde.** Laag tot middel voor een tool die vooral één jurist
  bedient; hoger als teams Lex gaan gebruiken. Lage prioriteit.
- **Meting.** Nee.

### G10. Het juridisch scenario in de methode Wetsanalyse (1c, 1e, 1g, 3c, 4a)

**Besluit van de eigenaar (7 dec 2026).** Het juridisch scenario hoort bij de methode Wetsanalyse, zoals het boek (M01
h.3 stap 4 b) en de Handleiding (M02 §3.3.2 c en e, §3.3.3, §3.5.2 c, §3.6.2 a) het voorschrijven. Dit herziet besluit
1 van deel 2 van [`plan-methodes-scheiden.md`](plan-methodes-scheiden.md) ("het scenario blijft bij wetsuitvoering"). Het
is het *alternatief* dat dat plan zelf al noemde, en iets ruimer: niet alleen de gebeurtenissen op volgorde, maar ook de
toestand en de rechtsgevolgen per rechtsfeit die 4a vraagt.

**De grens met wetsuitvoering blijft scherp, maar ligt elders.**
- **Bij wetsanalyse:** het scenario zoals boek en Handleiding het beschrijven. Eén pad van één burger of bedrijf; de
  gebeurtenissen in chronologische volgorde; per rechtsfeit de juridische toestand ervoor (de rechtsbetrekkingen die
  gelden), de rechtsgevolgen (welke rechtsbetrekking ontstaat, wijzigt of eindigt) en de toestand erna. Alles in de
  klassen van het JAS: een toestand is een verzameling rechtsbetrekkingen, een overgang is een rechtsfeit, en een
  rechtsgevolg is het verband creëert, wijzigt of beëindigt dat de relatiecatalogus al kent (ADR-011). Het rechtsgevolg
  wordt dus geen eigen element of klasse; het blijft een beschrijving van een overgang, met de relatie als grondslag.
- **Bij wetsuitvoering (JRM 2):** de akte als eigen vorm, het rechtsgevolg en het juridisch relevante feit als eigen
  element, en de stap naar feittypen en een gegevensmodel. Die skill blijft ongekoppeld tot er een eigen besluit en
  meting is; als hij gekoppeld wordt, leest hij het scenario van wetsanalyse en voegt hij er de akte aan toe, in plaats
  van een tweede scenario te bouwen.

Het werk valt in vijf delen. G10a gaat vóór de rest; G10b–G10e kunnen daarna in de volgorde hieronder.

#### G10a. De skill, de grens en de routering (docs en code; met meting)

- **Wat de methode vraagt.** Dat Lex het scenario als stap van de methode kent en uitvoert.
- **Wat er moet veranderen.**
  - De skill wetsanalyse: een nieuwe reference `references/juridisch-scenario.md` (in eigen woorden, met vindplaats):
    wat een scenario is, het happy scenario en de varianten van gangbaar naar zeldzaam, de vaste structuur per stap, de
    koppeling met deelvragen (1e, met de controle in beide richtingen) en met bronnen (1g), het omslagpunt naar
    activiteit 2, aanvullen in 3c en naspelen in 4a. In `SKILL.md` een werkstroom bij A (opstellen) en bij E of een
    eigen werkstroom (naspelen), en de zinnen die het scenario nu naar wetsuitvoering sturen aangepast (§C, *Grenzen*,
    de `description`). `werkgebied.md` *Praktijkvoorbeelden, en waar het scenario blijft* en `analyseprotocol.md` §5
    volgen. In het bronregister: P08 en P13 herzien (P13 haalde 1c en 1e weg), een nieuwe P-regel voor het scenario,
    en een regel in *Historie*.
  - De skill wetsuitvoering: de grens aangepast; JP06 verwijst naar het scenario van wetsanalyse.
  - `tools/graph-qa/tests/methode/test_methodes_gescheiden.py`: het verbod op "juridisch(e) scenario" vervalt; "akte",
    "JRM" en "juridisch relevant feit" blijven verboden. De test op S- en G-identiteiten in het dossier wordt herzien
    (het scenario krijgt een identiteit; een rechtsgevolg niet).
  - `agent/methodekeuze.py`: "juridisch scenario" wijst niet langer naar wetsuitvoering; "met aktes" en "JRM" wel. Een
    verzoek om een scenario gaat naar de route van G10c.
  - `CLAUDE.md` (root) en `docs/PLAN.md`: de zinnen over de scheiding bijgewerkt.
- **Methodetekst.** Krijgt een rol (de intake, de regie of de centrale agent) een methodesectie over het scenario, dan
  is dat een wijziging tussen de markers en verhoogt `methode_versie` naar 3.1. Dat vraagt een meting (ADR-010, P19).
- **Moeilijkheid.** M (veel plekken, weinig code). **Waarde.** Voorwaarde voor de rest.
- **Meting.** Ja, licht: de routering (een scenarioverzoek start niet meer de weigering) en, als er een sectie bijkomt,
  de geraakte rollen met de vorige stand als nulpunt.

#### G10b. Het scenario als object (api en werkplek; geen meting)

- **Waar in Lex.** Een object `scenario` per werkgebied, naast de deelvragen, gedeeld zoals het werkgebied, met
  revisies en audit (zoals `begrip_revisies`):
  - naam, het praktijkvoorbeeld waaruit het komt (G7), of het het happy scenario is, en een volgorde onder de varianten;
  - het rechtssubject vanuit wie het geschreven is, als rol (bijvoorbeeld "de aanvrager"), met een verzonnen naam die
    als voorbeeld herkenbaar is;
  - **stappen** in chronologische volgorde, elk met: de gebeurtenis in de term van de wet, het moment (datum of
    relatief, zoals "na afloop van het tijdvak"), de soort (handeling, gebeurtenis, tijdsverloop), en zodra ze er zijn
    de markering of het begrip van het rechtsfeit;
  - per stap een **toestand vóór** en **na**: een lijst rechtsbetrekkingen, elk als verwijzing naar een begrip of
    markering, of als vrije tekst met de stand *nog niet geanalyseerd*;
  - per stap de **rechtsgevolgen**: welke rechtsbetrekking ontstaat, wijzigt of eindigt; met een relatie uit de
    catalogus als grondslag zodra die er is;
  - per stap en per rechtsbetrekking de **bronnen** (een bronselectie of een markering), en **buiten het werkgebied** als
    expliciete keuze met reden (M02 §3.3.4: gebeurtenissen die geen deelvraag dragen kunnen erbuiten vallen).

  In de werkplek een artefact `scenario's` (in `ARTEFACT_SOORTEN`) en een pagina per scenario: een tijdlijn met per stap
  de toestand ervoor en erna en de overgang, gebouwd uit de generieke componenten (sectiekaart, `Lijst`, `StatusLabel`,
  `VersieKiezer`, `ExportKnop`). Het artefact is lezen, bewerken en besluiten; maken gaat via het gesprek. In het
  rapport (ADR-009) een hoofdstuk *Juridische scenario's* na de deelvragen.
- **Afhankelijk van.** G10a voor de woorden, niet voor de code. G7 voor meer praktijkvoorbeelden.
- **Moeilijkheid.** L (nieuw object met revisies, routes, BFF, artefact, rapport, tests in `tests/poort/`).
- **Waarde.** Hoog: de kapstok die de methode voor analyse en validatie gebruikt (M02 §3.6.1).
- **Meting.** Nee.

#### G10c. Lex stelt het scenario op vanuit het praktijkvoorbeeld (1c; graph-qa; met meting)

- **Waar in Lex.** Een taak van de werkgebied-intake (de vaste stapmachine van activiteit 1) en van *Vul het dossier
  aan*: na het praktijkvoorbeeld een vraagkaart *scenario*. Het model doet één strikte stap: het praktijkvoorbeeld
  omzetten in stappen (gebeurtenis in de term van de wet, moment, soort), alleen met wat het voorbeeld zegt; wat
  ontbreekt wordt een vraag, geen aanname. De toestanden en rechtsgevolgen vult Lex bij het opstellen nog niet: die
  volgen pas uit activiteit 2 en 3 (G10e). De jurist ziet het voorstel naast het gesprek en neemt over, past aan of wijst
  af. Lex verzint geen praktijkvoorbeeld en geen variant; een variant vraagt hij aan de jurist ("wat gebeurt er als …").
- **De volgorde van de vraagkaarten.** De Handleiding staat beide toe: eerst voorbeeld en scenario, dan deelvragen, of
  omgekeerd (M02 §3.3.2; M03 p. 10). De intake doet nu deelvragen eerst; besluit V1: voortaan het scenario eerst.
- **Afhankelijk van.** G10a en G10b.
- **Moeilijkheid.** M. **Waarde.** Hoog: het omzetten is werk dat een jurist graag laat voorbereiden.
- **Meting.** Ja: een nieuwe modelstap in de intake, één run op een gerichte set (praktijkvoorbeelden van bestaande
  werkgebieden, met het scenario van de jurist als referentie).

#### G10d. Deelvragen, gebeurtenissen en bronnen verbinden (1e, 1g; api, werkplek en bronselectie)

- **Waar in Lex.** Een koppeling stap ↔ deelvraag (veel op veel), in te stellen op het scenario en op de deelvraag. De
  controle van 1e in beide richtingen, deterministisch: een deelvraag zonder stap (buiten het werkgebied, of een
  scenario erbij nodig) en een stap zonder deelvraag (een deelvraag erbij, of de stap buiten het werkgebied). De
  dekking per deelvraag (`GET …/deelvragen/dekking`) wordt een dekking deelvraag ↔ gebeurtenis ↔ bron (1g). De
  bronselectie (P17, de zoekvragen a–d) zoekt per deelvraag vanuit de gebeurtenissen van die deelvraag in plaats van
  vanuit de ene gebeurtenis van het werkgebied; het veld `gebeurtenis` op het werkgebied wordt de eerste stap van het
  happy scenario (migratie).
- **Afhankelijk van.** G10b. **Moeilijkheid.** M. **Waarde.** Hoog: dit is wat de Handleiding de scherpe afbakening
  noemt.
- **Meting.** Ja, licht, voor de bronselectie (de zoekvraag verandert); de koppeling en de controle zelf niet. Gebruik de
  bronselectieset van Lex Bench (spoor Q) als die er is.

#### G10e. Aanvullen en naspelen (3c, 4a; api en werkplek, later Lex)

- **3c, aanvullen.** Als een markering van een rechtsbetrekking of rechtsfeit een begrip krijgt dat in geen stap van
  een scenario voorkomt, of een stap verwijst naar een begrip dat vervangen is, geeft de api een signaal op het
  scenario ("komt dit in het scenario, of is een variant nodig?"). De jurist beslist; Lex vult niets stil aan.
- **4a, naspelen.** Op de scenariopagina een modus *naspelen*: per stap de toestand vóór, het rechtsfeit, de
  rechtsgevolgen en de toestand na, met daarnaast de geaccordeerde begrippen en regels die bij die stap horen (via de
  bronnen en markeringen van de stap). Per stap een oordeel van de jurist (klopt, klopt niet, onduidelijk) met een
  reden; een "klopt niet" wordt een open punt (G1) aan de stap. De afleidingsregels rekenen hier niet zelf; dat komt
  met G16 stap 2.
- **De controles van M02 §3.6.1** komen in de toets van G5: bij elke gebeurtenis die een rechtsfeit is en bij elke
  rechtsbetrekking minstens één bron; bij elk rechtsfeit minstens één rechtsgevolg.
- **Later, met een meting:** Lex stelt per stap de toestand en de rechtsgevolgen voor uit de relaties creëert, wijzigt en
  beëindigt van de geanalyseerde markeringen (deterministisch waar de relaties er zijn; een model alleen om een
  ontbrekend verband als vraag te formuleren).
- **Afhankelijk van.** G10b; voor de signalen ook de begrippen- en relatiedata die er zijn.
- **Moeilijkheid.** M voor 3c en het naspelen zonder Lex; L met het voorstel van Lex.
- **Waarde.** Hoog: dit is de validatie die het boek en de Handleiding het zwaarst laten wegen.
- **Meting.** Nee zonder Lex; ja voor het voorstel.

### G11. Werkvolgorde vanuit de gebeurtenis, en "werk dit diagram uit" (omslagpunt 1→2, iteratie 2→5)

- **Wat de methode vraagt.** Begin bij de eerste gebeurtenis van het gangbare scenario, neem de basisformuleringen van
  het hele scenario meteen mee, en haal per diagram elke formulering door activiteit 3, 4 en 5 voor je de volgende
  gebeurtenis pakt (M03 p. 11–12; M02 §3.3.3).
- **Waar in Lex.** In de regie (ADR-012, een regisseur in code): een volgorde langs de stappen van het happy scenario
  (G10b), met per stap de deelvragen en bronnen die eraan hangen (G10d), daarna de varianten; en een vaste eerste stap "basisformuleringen" (de rechtssubjecten en rechtsobjecten die in het hele
  werkgebied terugkomen, uit de inventaris). Daarnaast een vaste workflow *werk dit diagram uit*: voor elke formulering
  in een diagram de stand van begrip, regel, voorbeeld en open punt, en de volgende stap als suggestie; de jurist kiest.
  Geen nieuwe agent: de begrippen-agent en (na spoor V) de regels-agent doen het werk.
- **Afhankelijk van.** G10, en voor regels spoor V (R5).
- **Moeilijkheid.** L. **Waarde.** Hoog voor grotere werkgebieden: het voorkomt het "wilde weg" waar de Leidraad voor
  waarschuwt.
- **Meting.** Ja: een routeringswijziging van de regie, met de regie-meting als nulpunt.

### G12. Lex onderbouwt lezingen en begrippen met wetsgeschiedenis en rechtspraak (3c–d van stap 3)

- **Wat de methode vraagt.** Interpretatie met de bekende methoden, met de wetsgeschiedenis en jurisprudentie als
  interpretatiebron, en jurisprudentie gewogen naar instantie en bestendigheid (M01 h.3 stap 3 c–d; M02 §3.5.3–3.5.4).
- **Waar in Lex.** R6b van spoor V, breder gemaakt: een plan uit code op `te_toetsen` van een open punt (of een
  begrip), met de subagents `wetsgeschiedenis_lezen` en `rechtspraak_lezen`, een bevestigingskaart, en het rapport per
  lezing in de vorm van `DefinitieOnderbouwing`. Wat gevonden is, landt als interpretatiebron (G6), met instantie en
  stand van de uitspraak. Lex kiest geen lezing.
- **Afhankelijk van.** G6, en R6 van spoor V of een eigen ingang via het open punt.
- **Moeilijkheid.** L. **Waarde.** Hoog voor de jurist: dit is het zoekwerk dat de methode als tijdrovend noemt (M01 h.5
  §5.5.2).
- **Meting.** Ja: nieuwe modelstappen; terecht en onderbouwd, en de kosten als delta van het verbruik.

### G13. Synoniemen en inconsistente termen als signaal voor de wetgever (3a)

- **Wat de methode vraagt.** Formuleringen met één betekenis delen een begrip; een verschil of inconsistentie gaat naar
  de wetgeving (M02 §3.5.2 a).
- **Waar in Lex.** Als de begrippenketen twee of meer verschillende formuleringen onder één begrip brengt, of de jurist
  dat doet bij combineren, stelt de api een open punt voor (soort interpretatiekeuze, geadresseerde wetgever) met de
  formuleringen en hun vindplaats. Deterministisch; de jurist accepteert of wijst af.
- **Afhankelijk van.** G1 en G2 om het te zien en op te leveren.
- **Moeilijkheid.** S. **Waarde.** Middel.
- **Meting.** Nee (de keten verandert niet, alleen wat er na het samenvoegen gebeurt).

### G14. Uitvoeringsbeleid buiten de BWB als bron (1f, activiteit 5)

- **Wat de methode vraagt.** Beleidsregels en intern uitvoeringsbeleid horen bij de primaire bronnen; verborgen
  beleid in documentatie of code wordt zichtbaar (M03 p. 3 en 11; M02 §3.7.3–3.7.5).
- **Waar in Lex.** Een bronselectie die naast een BWB-urn ook een document (ADR-019) of een kennisbankstuk kan dragen,
  met dezelfde rollen en de rang uit ADR-020, zodat een regel met brontype beleid een echte grondslag heeft. Een
  vindplaats "bestaand systeem of document" op een open punt (verborgen beleid). Dit raakt spoor X (documenten aan de
  graaf) en spoor W (beleid als bron van de toets); bouw het daar, niet apart.
- **Afhankelijk van.** Spoor X; markeren in een document vraagt de annotatieketen buiten de BWB, en dat is een eigen
  besluit.
- **Moeilijkheid.** L. **Waarde.** Hoog voor de aanleiding "IT vernieuwen", waar de Leidraad activiteit 5 als minimale
  inzet noemt.
- **Meting.** Ja, als de bronselectie of de keten verandert.

### G15. Grammaticale ontleding vastleggen (werkstroom B stap 2)

- **Wat de methode vraagt.** Herformuleren naar de gangbare volgorde helpt bij grammaticale interpretatie (M02 §3.5.3);
  de normeenheid als vastlegging is een projectkeuze van de skill (P02).
- **Voorstel.** **Niet bouwen.** De keten ontleedt al intern, en de Handleiding vraagt geen product. Wel: toon de
  herformulering die Lex in een duiding geeft naast de markeringen als hulp, zonder opslag. Pas de skill aan als de
  eigenaar dit zo beslist (buiten de markers).
- **Moeilijkheid.** S voor de weergave. **Waarde.** Laag.

### G16. Regels doorrekenen en validatiegevallen bundelen (4b)

- **Wat de methode vraagt.** Voorbeeldreeksen die de regel doorrekenen en laten zien welke uitkomsten niet kunnen; de
  goedgekeurde reeksen als testgevallen (M01 h.3 stap 4 a; M02 §3.6.2 b; M03 resultaat 20 en 24).
- **Waar in Lex.** In twee stappen:
  1. **Validatiegevallen bundelen (S).** Een leesweergave over het werkgebied: alle beoordeelde voorbeelden van regels
     (juist, onjuist, kan niet) en begrippen, met export als JSON en CSV, zodat een bouwteam ze als testgevallen
     overneemt. Plus de waardetoets tegen het waardebereik (zie G5).
  2. **Doorrekenen (L).** Een evaluator in de api voor de voorwaardenboom van een beslisregel (ja/nee-invoer, alle of één
     van, ontkenning, verwijzing naar een geval) en voor de operatoren die de regeltekst al kent (som, min, vergelijking,
     termijn na een datum). Hij voorspelt de uitkomst; de jurist oordeelt. Een regel die hij niet kan lezen, blijft
     handwerk.
- **Afhankelijk van.** Stap 2 vraagt een vaste regeltaal: dicht bij het regelmodel van activiteit 6. Besluit V5: een beperkte evaluator, geen RegelSpraak.
- **Waarde.** Stap 1 middel, stap 2 hoog maar duur.
- **Meting.** Nee (deterministisch); wel een testset met de regels van Termijnen.

### G17. Soort en onderwerp van een deelvraag (1d)

- **Wat de methode vraagt.** Deelvragen die direct aan de hoofdvraag bijdragen, en deelvragen over het begrippenkader
  eromheen; ingedeeld naar onderwerp, om te clusteren, de volgorde te bepalen en het werk te verdelen (M02 §3.3.2 d).
- **Waar in Lex.** Twee velden op `werkgebied_deelvragen`: `soort` (direct, begrippenkader) en `onderwerp` (vrij, met de
  bestaande onderwerpen als keuze). De deelvragen-agent stelt de soort voor in zijn bestaande stap; de regie (ADR-012)
  kan op onderwerp groeperen.
- **Afhankelijk van.** Niets. **Moeilijkheid.** S. **Waarde.** Middel.
- **Meting.** Licht, alleen als de deelvragen-agent de soort voorstelt.

### Wat al gepland is en hier niet opnieuw staat

- **Regels maken en voorstellen** (3b): spoor V, R3–R7 (`plan-afleidingsregels-in-lex.md` §13). Zonder R5 maakt een
  jurist in de werkplek geen regel. Dit plan zet R3 en R5 in fase 3.
- **Juridische validatie van de keten** (spoor A, V7) en **Lex Bench** (spoor Q): metingen van de kwaliteit, geen
  methodestap.

## 4. Volgorde in fasen

Eerst wat veel oplevert en weinig kost, zonder meting. Dan het juridisch scenario, dat de eigenaar als methodestap
heeft teruggezet en waar de werkvolgorde van de methode aan hangt. Daarna wat het gedrag van Lex verder verandert.

### Fase 1: samenbrengen en opleveren (S, geen meting; api en werkplek)

- G1 één lijst open punten per werkgebied, met invoer bij begrip en markering;
- G2 oplevering per geadresseerde, met de vorm;
- G3 afleidingsregels in het rapport;
- G13 synoniemen als signaal voor de wetgever;
- G16 stap 1: validatiegevallen bundelen.

Klaar als: een werkgebied als Termijnen levert een rapport met regels, een lijst voor het beleid en een lijst voor de
wetgever, en een export van de goedgekeurde voorbeelden. Eén bundel van drie à vier PR's, één keer uitrollen.

### Fase 2: het juridisch scenario (M–L, met meting waar Lex verandert)

Kan naast fase 1 beginnen: de bestanden overlappen niet.

- **2a.** G10a: de skill, de grens met wetsuitvoering, de test op vermenging en de routering. Eerst, als eigen PR, met
  de lichte meting van de routering.
- **2b.** G10b en G7: het scenario als object met de praktijkvoorbeelden als lijst; artefact, pagina en rapport.
- **2c.** G10d en G17: deelvragen, stappen en bronnen verbonden, met de controle van 1e; de soort en het onderwerp van
  een deelvraag. De bronselectie per deelvraag vanuit haar gebeurtenissen, met een lichte meting.
- **2d.** G10c: Lex zet het praktijkvoorbeeld om in een eerste opzet, in de intake en bij *Vul het dossier aan*, met
  meting.
- **2e.** G10e zonder Lex: de signalen van 3c en het naspelen van 4a met het oordeel van de jurist.

Het bouwplan voor 2c–2e staat in [`plan-methode-gaten-fase2c-2e.md`](plan-methode-gaten-fase2c-2e.md).

Klaar als: een werkgebied heeft een happy scenario en minstens één variant, elke deelvraag hangt aan een stap en
andersom (of staat gemotiveerd buiten het werkgebied), en de jurist kan een scenario met de geaccordeerde begrippen
naspelen.

### Fase 3: herleiden en toetsen (M, geen meting)

- G4 traceerbaarheidsoverzicht, met het scenario als ingang (stap → begrip → markering → bron);
- G5 de methodecontroles als één toets, met die van het scenario (M02 §3.6.1);
- G6 begripskenmerken (percentage, kenmerk van, interpretatiebronnen, zo nodig gevalideerd).

Klaar als: het analysedossier zegt per rubriekaspect wat af is, en elk resultaat is in één overzicht tot een bron te
herleiden.

Het bouwplan staat in [`plan-methode-gaten-fase3.md`](plan-methode-gaten-fase3.md).

### Fase 4: de werkvolgorde van de methode en de regels (L, met meting)

- G11 de werkvolgorde vanuit de eerste stap van het happy scenario, en *werk dit diagram uit*;
- spoor V: R3 open punten op de regel, R4 Termijnen als bestand, R5 de regels-agent zonder model, met *regel maken en
  bewerken* in de werkplek. Besloten in V6 (7 dec 2026);
- G8 aanleiding, doel en typologie als keuze, met het advies over de activiteiten (besluit V4).

Het bouwplan staat in [`plan-methode-gaten-fase4.md`](plan-methode-gaten-fase4.md), met één beslisvraag (B1, Termijnen).

### Fase 5: interpretatie en doorrekenen (L, met meting)

- G12 lezingen onderbouwen met wetsgeschiedenis en rechtspraak (R6b, breder);
- G10e met Lex: toestand en rechtsgevolgen per stap voorstellen uit de relaties;
- G16 stap 2: doorrekenen (besluit V5: beperkt).

Het bouwplan staat in [`plan-methode-gaten-fase5.md`](plan-methode-gaten-fase5.md), met twee beslisvragen (B1 de ingang
van G12 zonder R6, B2 de operatoren als tabel in de skill).

**Stand (8 dec 2026):** alle vijf delen gebouwd en op acceptatie (bundels 214 en 215). 5c en 5e zijn gemeten
([`scenario-aanvullen-2026-12-08`](metingen/scenario-aanvullen-2026-12-08/README.md),
[`leesronde-2026-12-08`](metingen/leesronde-2026-12-08/README.md)); de bevindingen staan open voor een fixronde.

### Later of in een ander spoor

- G14 uitvoeringsbeleid als bron: met spoor X en W;
- G9 het team: zodra meer juristen samen in één werkgebied werken;
- G15 grammaticale ontleding: alleen de weergave, of niets;
- de skill wetsuitvoering aan een rol koppelen: leest dan het scenario van wetsanalyse en voegt de akte toe.

## 5. Besluiten van de eigenaar

**Besloten (7 dec 2026).** Het juridisch scenario hoort bij de methode Wetsanalyse, zoals boek en Handleiding het
voorschrijven (G10). Dit herziet besluit 1 van deel 2 van `plan-methodes-scheiden.md`. De akte, het rechtsgevolg als
eigen element en het juridisch relevante feit blijven bij wetsuitvoering.

**Ook besloten (7 dec 2026), telkens het voorstel:**
- **V1. De volgorde in de intake: het scenario eerst.** De intake vraagt het praktijkvoorbeeld vóór de deelvragen, het
  scenario volgt direct daarna, en de deelvragen-agent gebruikt de stappen als die er zijn. Wie de deelvragen al heeft,
  slaat het scenario over en koppelt later; de controle van 1e meldt het dan. Geldt voor G10c (fase 2d).
- **V2. "Minstens één voorbeeld" is een signaal, geen poort.** Accorderen van een begrip blijft mogelijk; de
  werkgebiedtoets (G5) meldt het als tekort.
- **V3. Gevalideerd komt naast geaccordeerd.** Geaccordeerd: de jurist is akkoord. Gevalideerd: daarna bevestigd door
  het naspelen van een scenario (G10e) of door een review van een andere discipline. Een eigen status op het begrip
  (G6), met wie en waarmee gevalideerd.
- **V4. Startactiviteiten b en c erin, het team later.** De projecttypologie en het advies over de minimale activiteiten
  (G8) komen in fase 4; het team (G9) pas als meer juristen samen in één werkgebied werken. P13 wordt daarop herzien.
- **V5. Een beperkte evaluator.** Alleen de voorwaardenboom van een beslisregel en de operatoren die de regeltekst al
  kent (som, min, vergelijking, termijn na een datum); de rest blijft handwerk. Geen RegelSpraak en geen regelmodel van
  activiteit 6. Geldt voor G16 stap 2 (fase 5).
- **V6. Spoor V start in fase 4.** R3–R5 (open punten op de regel, Termijnen als bestand, regels maken en bewerken in
  de werkplek met de regels-agent) samen met G11.
- **V7. Beleid buiten de BWB is een bron, geen markeerobject.** Een document of kennisbankstuk kan in de bronselectie en
  als grondslag van een regel of open punt, met de rang uit ADR-020. Markeren in het JAS blijft alleen voor de BWB.
  Gebouwd samen met spoor X en W (G14).

## 6. Wat dit plan niet doet

- Het verandert de skill niet. Waar een gat tot een wijziging van de skill leidt (G7, G10, G15), gebeurt dat in de bundel
  die het bouwt; G10a is die bundel voor het scenario. Een wijziging tussen de methodemarkers krijgt een meting.
- Het telt geen uren. De maat S/M/L volgt uit hoeveel componenten een gat raakt en of er een model of meting bij komt.
- Het beoordeelt de kwaliteit van wat er staat niet: dat doen spoor A en Q.
