# Plan: wat van de methode Wetsanalyse nog ontbreekt in Lex

7 dec 2026. Status: **concept**, ter bespreking met de eigenaar. Er is niets gebouwd; dit plan legt de methode naast
wat er staat en stelt een volgorde voor. Activiteit 6 (het kennismodel: feitmodel, regelmodel, procesmodel) valt
buiten dit plan, net als buiten de skill.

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
- **Eén groot gat is een besluit, geen vergeten bouw: het juridisch scenario.** De methode gebruikt het in 1c, 1e, 3c
  en 4a; sinds 13 nov 2026 hoort het bij de skill wetsuitvoering, die aan geen rol van Lex gekoppeld is. Daardoor
  ontbreken ook het verband deelvraag ↔ gebeurtenis (1e) en de werkvolgorde vanuit de gebeurtenis (het omslagpunt van
  activiteit 1 naar 2). Dit plan stelt een lichte variant binnen wetsanalyse voor, zonder aktes en toestanden, en laat
  de keuze aan de eigenaar.
- **Afleidingsregels kun je nog niet maken in Lex.** De regel is een object, maar de UI en Lex kunnen hem alleen lezen
  en beoordelen; nieuwe regels komen via de api of een importscript. Dat is spoor V (R3–R7), dat wacht op een apart
  besluit. Dit plan herhaalt dat spoor niet, maar zet het in de volgorde.
- **Voorgestelde eerste fase (veel waarde, weinig kosten, geen meting):** één lijst open punten per werkgebied met
  invoer bij begrip en markering, een oplevering per geadresseerde (beleid, wetgever), afleidingsregels in het rapport,
  een traceerbaarheidsoverzicht, en de methodecontroles als één verzamelde toets. Alles in api en werkplek, uit data die
  er al is.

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
- **1c. Juridische scenario's opstellen vanuit de praktijkvoorbeelden.** Eerste opzet met de gebeurtenissen in vaste
  structuur. — **Ontbreekt.** Bewust bij de skill wetsuitvoering gelegd (besluit 13 nov 2026); die skill heeft
  `"rollen": {}` en `agent/methodekeuze.py` weigert een verzoek om een scenario met een vaste melding.
- **1d. Deelvragen formuleren.** — **Volledig.** Eigen tabel met status, herkomst en opvolging; de deelvragen-agent
  stelt voor en verbetert.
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
- **3c. De scenario's aanvullen met de resultaten.** — **Ontbreekt** (volgt uit 1c).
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
- **4a. Afleidingsregels toetsen met de juridische scenario's.** Per rechtsfeit begintoestand, rechtsgevolgen en nieuwe
  toestand. — **Ontbreekt** (volgt uit 1c; dit is in het platform het domein van wetsuitvoering).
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

Elk gat met een code G1–G16. Moeilijkheid: **S** (dagen, één component, bestaande data), **M** (één tot twee weken,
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
- **Meting.** Nee. Wel een keuze voor de eigenaar: wordt "minstens één voorbeeld" een poort bij accorderen (V2).

### G6. Begripskenmerken die de methode noemt (3a)

- **Wat de methode vraagt.** Soort percentage; eigenschap van welk object; interpretatiebronnen bij een begrip; de
  status gevalideerd (M01 h.3 stap 3a; M02 §3.5.2 a; M03 resultaten 12, 14 en 22).
- **Waar in Lex.** `api/app/begrip_contracts.py`: `percentage` in `WaardeSoort`; een optioneel veld `kenmerk_van`
  (verwijzing naar een ander begrip, gevuld uit de relatie `kenmerk` als die er is, anders door de jurist); een lijst
  `interpretatiebronnen` met soort (wetsgeschiedenis, jurisprudentie, beleid, literatuur), vindplaats (Kamerstuk, ECLI,
  stuk-id), een korte duiding in eigen woorden en, bij jurisprudentie, instantie en of de uitspraak definitief is
  (M02 §3.5.4). De projectie naar NL-SBB neemt de bronnen als `dct:source` mee (ADR-003 toetsen). De begripskaart krijgt
  de velden in `BegripKenmerken.tsx`. Gevalideerd tegenover geaccordeerd: zie de open vraag V3.
- **Afhankelijk van.** Niets. **Moeilijkheid.** S–M (contract, migratie in `reconcile_schema`, projectie, kaart).
- **Waarde.** Middel: dichter bij resultaat 22, en de basis voor G12.
- **Meting.** Nee voor de velden. Laat de begrippen-agent ze vullen, dan is dat een modelstap met een lichte meting.

### G7. Meer praktijkvoorbeelden, van gangbaar naar zeldzaam (1b)

- **Wat de methode vraagt.** Minstens één gangbaar voorbeeld; meer scherpt de analyse, in volgorde van voorkomen (M02
  §3.3.2 b; M03 p. 10).
- **Waar in Lex.** Praktijkvoorbeelden als lijst op het werkgebied (tekst, volgorde, "meest gangbaar" als vlag op de
  eerste), met het huidige veld als eerste rij. De intake-stapmachine blijft één vraagkaart; *Vul het dossier aan* krijgt
  "nog een voorbeeld". Lex verzint er nog steeds geen. De voorbeelden worden zichtbaar in het rapport en later de bron
  voor G10.
- **Afhankelijk van.** Niets. **Moeilijkheid.** S–M.
- **Waarde.** Middel; groot zodra G10 er is.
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
  dit bewust uit; zie V4.
- **Meting.** Licht als de intake een vraagkaart erbij krijgt; nee voor de velden alleen.

### G9. Het team bij een werkgebied (startactiviteit d)

- **Wat de methode vraagt.** Disciplines met hun taak, gekoppeld aan personen (M03 §2.2 d, resultaat 3).
- **Waar in Lex.** Leden van een werkgebied met een discipline uit een vaste lijst; de beoordeling van een begrip, regel
  of open punt neemt de discipline van de beoordelaar mee (het veld bestaat al op regels en open punten). Werkgebieden zijn
  gedeeld; dit voegt alleen wie-doet-wat toe, geen rechten.
- **Afhankelijk van.** Niets. **Moeilijkheid.** S–M. **Waarde.** Laag tot middel voor een tool die vooral één jurist
  bedient; hoger als teams Lex gaan gebruiken. Lage prioriteit.
- **Meting.** Nee.

### G10. Gebeurtenissen per werkgebied, verbonden aan deelvragen en bronnen (1c-licht, 1e, 1g)

- **Wat de methode vraagt.** Scenario's met de juridisch relevante gebeurtenissen; deelvragen en bronnen aan die
  gebeurtenissen verbonden, met de controle "elke deelvraag een gebeurtenis en andersom" (M02 §3.3.2 c, e en g; M03
  resultaat 5 en 7).
- **Waar in Lex.** Een lichte variant binnen wetsanalyse: per werkgebied een geordende lijst **gebeurtenissen** in de
  term van de wet (vandaag één veld), elk met de praktijkvoorbeelden (G7) waarin ze voorkomen, de deelvragen die erbij
  horen en de bronnen die de bronselectie bij die gebeurtenis vond. Geen begintoestand, geen rechtsgevolgen, geen
  eindtoestand: dat blijft het scenario van wetsuitvoering. De controle uit 1e als signaal in G5. De intake vraagt nu één
  gebeurtenis; dat wordt "de gebeurtenissen in volgorde", met de eerste als vertrekpunt. De zoekvragen (P17) werken al
  vanuit een gebeurtenis en krijgen er per deelvraag één in plaats van per werkgebied.
- **Afhankelijk van.** G7 (de voorbeelden), en het besluit V1.
- **Moeilijkheid.** M–L: een nieuw object met koppelingen, de intake, de zoekvragen per deelvraag, het paneel. **Waarde.**
  Hoog: het verbindt theorie en praktijk zoals de methode bedoelt, en het is de voorwaarde voor G11.
- **Meting.** Ja, licht: de intake (één vraagkaart) en de bronselectie (de gebeurtenis per deelvraag verandert de
  zoekvraag). Gebruik de bronselectieset van Lex Bench (spoor Q) als die er is.

### G11. Werkvolgorde vanuit de gebeurtenis, en "werk dit diagram uit" (omslagpunt 1→2, iteratie 2→5)

- **Wat de methode vraagt.** Begin bij de eerste gebeurtenis van het gangbare scenario, neem de basisformuleringen van
  het hele scenario meteen mee, en haal per diagram elke formulering door activiteit 3, 4 en 5 voor je de volgende
  gebeurtenis pakt (M03 p. 11–12; M02 §3.3.3).
- **Waar in Lex.** In de regie (ADR-012, een regisseur in code): een volgorde per gebeurtenis in plaats van alleen per
  deelvraag, en een vaste eerste stap "basisformuleringen" (de rechtssubjecten en rechtsobjecten die in het hele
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
- **Afhankelijk van.** Stap 2 vraagt een vaste regeltaal: dicht bij het regelmodel van activiteit 6. Zie V5.
- **Waarde.** Stap 1 middel, stap 2 hoog maar duur.
- **Meting.** Nee (deterministisch); wel een testset met de regels van Termijnen.

### Wat al gepland is en hier niet opnieuw staat

- **Regels maken en voorstellen** (3b): spoor V, R3–R7 (`plan-afleidingsregels-in-lex.md` §13). Zonder R5 maakt een
  jurist in de werkplek geen regel. Dit plan zet R3 en R5 in fase 3.
- **Juridische validatie van de keten** (spoor A, V7) en **Lex Bench** (spoor Q): metingen van de kwaliteit, geen
  methodestap.

## 4. Volgorde in fasen

Eerst wat veel oplevert en weinig kost, zonder meting; dan wat een licht nieuw object vraagt; daarna wat het
gedrag van Lex verandert.

### Fase 1: samenbrengen en opleveren (S, geen meting; api en werkplek)

- G1 één lijst open punten per werkgebied, met invoer bij begrip en markering;
- G2 oplevering per geadresseerde, met de vorm;
- G3 afleidingsregels in het rapport;
- G13 synoniemen als signaal voor de wetgever;
- G16 stap 1: validatiegevallen bundelen.

Klaar als: een werkgebied als Termijnen levert een rapport met regels, een lijst voor het beleid en een lijst voor de
wetgever, en een export van de goedgekeurde voorbeelden. Eén bundel van drie à vier PR's, één keer uitrollen.

### Fase 2: herleiden en toetsen (M, geen meting)

- G4 traceerbaarheidsoverzicht;
- G5 de methodecontroles als één toets;
- G6 begripskenmerken (percentage, kenmerk van, interpretatiebronnen, zo nodig gevalideerd).

Klaar als: het analysedossier zegt per rubriekaspect wat af is, en elk resultaat is in één overzicht tot een bron te
herleiden.

### Fase 3: de regels in de flow (spoor V, met meting)

- R3 open punten op de regel (de UI-kant; het object ligt er), R4 Termijnen als bestand, R5 de regels-agent zonder
  model, met *regel maken en bewerken* in de werkplek. Pas na het aparte besluit dat spoor V vraagt.

### Fase 4: van praktijk naar analyse (M–L, met lichte meting)

- G7 meer praktijkvoorbeelden;
- G8 aanleiding, doel en typologie als keuze, met het advies over de activiteiten;
- G10 gebeurtenissen per werkgebied, verbonden aan deelvragen en bronnen.

Hangt aan V1 en V4.

### Fase 5: de werkvolgorde en de interpretatie (L, met meting)

- G11 werkvolgorde vanuit de gebeurtenis en *werk dit diagram uit*;
- G12 lezingen onderbouwen met wetsgeschiedenis en rechtspraak (R6b, breder);
- G16 stap 2: doorrekenen.

### Later of in een ander spoor

- G14 uitvoeringsbeleid als bron: met spoor X en W;
- G9 het team: zodra meer juristen samen in één werkgebied werken;
- G15 grammaticale ontleding: alleen de weergave, of niets.

## 5. Open vragen voor de eigenaar

- **V1. Het juridisch scenario.** De methode gebruikt het in 1c, 1e, 3c en 4a; het platform legt het bij wetsuitvoering
  (13 nov 2026), dat aan geen rol gekoppeld is. Kiezen tussen:
  - a. de lichte variant binnen wetsanalyse (G10: gebeurtenissen met volgorde, deelvragen en bronnen, zonder toestanden);
  - b. de skill wetsuitvoering aan een rol koppelen en een scenario-paneel bouwen (een eigen meting, ADR-010 en
    ADR-014 §7), met 4a als toets van de regels;
  - c. beide: eerst a, later b, waarbij b de gebeurtenissen van a overneemt.
  Mijn voorstel is c.
- **V2. Is "minstens één voorbeeld" een poort bij het accorderen van een begrip?** De Handleiding noemt het als
  controle (M02 §3.6.1); nu is het een signaal.
- **V3. Gevalideerd naast geaccordeerd?** Het boek noemt beide als status van een begrip. Is accorderen door de jurist
  genoeg, of is gevalideerd een tweede stap (bijvoorbeeld na de review door een andere discipline)?
- **V4. Startactiviteiten b–d.** P13 sloot ze bewust uit. Mogen projecttypologie en de keuze van activiteiten (G8) erin,
  en het team (G9) later?
- **V5. Doorrekenen (G16 stap 2).** Een evaluator heeft een vaste regeltaal nodig, en die schuift richting het regelmodel
  van activiteit 6. Blijft dat buiten scope, of mag het voor beslis- en eenvoudige rekenregels?
- **V6. Spoor V.** Zet fase 3 de bundels R3–R5 in gang, of wacht spoor V langer?
- **V7. Beleid als bron (G14).** Hoort het markeren van een beleidsdocument buiten de BWB bij wetsanalyse, of alleen het
  lezen en citeren ervan?

## 6. Wat dit plan niet doet

- Het verandert de skill niet. Waar een gat tot een wijziging van de skill leidt (G7, G10, G15), gebeurt dat in de bundel
  die het bouwt, buiten de methodemarkers tenzij een meting volgt.
- Het telt geen uren. De maat S/M/L volgt uit hoeveel componenten een gat raakt en of er een model of meting bij komt.
- Het beoordeelt de kwaliteit van wat er staat niet: dat doen spoor A en Q.
