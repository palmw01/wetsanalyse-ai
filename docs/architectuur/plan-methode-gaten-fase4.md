# Bouwplan fase 4: de werkvolgorde van de methode en de regels

Dit is de uitwerking van [`plan-methode-gaten.md`](plan-methode-gaten.md), §4 fase 4. Fase 4 bestaat uit drie delen:

- **G11.** De werkvolgorde begint bij de eerste stap van het happy scenario, en er komt een workflow *werk dit diagram uit*.
- **Spoor V, R3–R5.** Dit volgt het bouwplan in [`plan-afleidingsregels-in-lex.md`](plan-afleidingsregels-in-lex.md)
  §13 en [ADR-018 bijlage A](adr-018-bijlage-agentische-laag.md). Besloten in V6.
- **G8.** Aanleiding, doel en typologie worden een keuze, met een advies over de minimale activiteiten. Besloten in V4.

Er wordt gemeten waar Lex anders gaat werken. Dat geldt voor de regels-agent (bijlage A §7) en voor de regie (G11, met
de regie-meting van 8 nov 2026 als nulpunt). Beslisvraag B1 over Termijnen (§7) is beslist: optie A (eigenaar, 8 dec 2026).

## 1. Wat er al ligt

Uit de verkenning van `origin/master` (8 dec 2026):

- **R3 is grotendeels gebouwd.**
  - De regelkaart toont de open punten per regel en geval, met de besluitroute van de jurist (`RegelInhoud.tsx`,
    `OpenPunten.tsx`, gebouwd in fase 1).
  - `regel_store.poort` neemt ze mee: alleen de stand `open` blokkeert.
  - Wat ontbreekt, is de keuzekaart in het gesprek (ADR-016 §A4). Lex kan een open punt nog niet als kaart voorleggen.
- **R4.** Het script `importeer_regels_termijnen.py` en de tests ervan liggen er. Het script vraagt een werkgebied met de naam
  *Termijnen*, en begrippen en markeringen met vaste id's. Dat werkgebied bestaat niet meer op acceptatie: het was
  proefdata. Er is ook geen route om een werkgebied te importeren.
- **R5.** Nog niet gebouwd. Er is geen `agents/regels.py`, geen `werkvoortgang` en geen schrijfroute voor regels in
  `agent_toegang`. Wel liggen er al:
  - `regelskelet.gaten`, uit de skill (`regelgaten.json`), met een drifttest;
  - `regel_store.regel_gaten` en `dragen_gaten`.
- **G11.** De regisseur (`agent/regie/regisseur.py`, ADR-012) werkt per deelvraag. Hij kent de opdrachten `bronnen` en
  `annoteren`, en verwijst voor begrippen naar *Stel begrippen voor*. Scenario, stap en regels kent hij niet. De koppeling
  tussen stap en deelvraag (2c) ligt er (`werkgebied_deelvraag_koppelingen` met soort `stap`), en graph-qa mag de
  scenario's al lezen.
- **G8.** De intake kent keuzelijsten voor aanleiding (9) en doel (8) (`werkgebied_intake.py`), maar slaat ze plat tot
  tekst. De api bewaart alleen tekst. Er is geen typologie en geen advies.

## 2. De delen en hun volgorde

```
4a  R3-rest: keuzekaart voor open punten in het gesprek        (graph-qa + werkplek; geen meting)
4b  R5: werkvoortgang + regels-agent zonder model              (api + graph-qa; meting R5)
4c  R4: Termijnen als referentie                               (wacht op B1)
4d  G11: regie langs het scenario + "werk dit diagram uit"      (graph-qa; meting regie)   na 4b
4e  G8: aanleiding, doel, typologie + advies; de regie volgt    (api + intake + werkplek; lichte meting intake)
         het advies                                              api-deel los; regiedeel na 4d
```

- **4a, 4b en het api-deel van 4e kunnen naast elkaar.** Ze raken verschillende bestanden:
  - 4a: de kaartsoorten en `ThreadRij`;
  - 4b: `werkvoortgang`, `agents/regels.py` en de registers;
  - 4e: de werkgebiedcontracten en de intake.
- **4d komt na 4b.** De regie start de regels-agent en schrijft de voortgang naar `werkvoortgang`.
- **Het deel van 4e dat de regie stuurt, komt na 4d.**
- **4c hangt aan B1.** De meting van 4b gebruikt Termijnen als ontwikkelset (bijlage A §7.1). Zonder B1 meet 4b alleen
  blind.
- **Bundels.** Elk deel is één PR. Die worden per twee à drie gebundeld, en elke bundel gaat in één uitrol naar acceptatie.

## 3. Deel 4a: de keuzekaart voor open punten (R3-rest; geen meting)

- **Een kaartsoort `keuze` in graph-qa.** Lex legt een open punt voor als kaart, met per lezing de tekst, het fragment
  en de grondslag, en een keuze voor de methode (de lijst uit de skill) met een reden.
  - **Wat de kaart oproept.** Een vaste route, zonder model: de suggestie of de `/`-actie *Kies een lezing* bij een regel
    of een open punt, en een vraag als "welke keuzes staan open bij regel R4?". Die vraag laat de ingang deterministisch
    herkennen, net als bij de lijstcommando's.
  - **Wat de kaart niet doet.** Lex kiest niets en vult geen keuze voor.
- **Het besluit gaat in de werkplek.** De kaart schrijft naar de bestaande besluitroute (`besluitOpenPunt`), met het
  userid van de jurist. Het agent-token mag die route niet, en dat blijft zo. Het besluit is dus een klik van de jurist in
  de werkplek, net als op de regelkaart.
- **Eén component.** De kaart gebruikt de onderdelen van `OpenPunten.tsx` (de besluitkaart) en `KeuzeKaart.tsx`. Er komt
  geen tweede weergave van een open punt.
- **Tests.**
  - graph-qa: de herkenning in de ingang (routeringsset), en de kaart uit een open punt;
  - werkplek: vitest en een browserscenario waarin de jurist een lezing kiest in het gesprek, en het open punt op de
    regelkaart daarna gekozen staat;
  - axe.
- **Klaar als.** Een open punt van een regel kan in het gesprek gekozen worden. De regel toont daarna de keuze, en de
  poort laat hem door.

## 4. Deel 4b: de regels-agent zonder model (R5; meting)

Dit volgt bijlage A §2.2, §4 en §5 en het bouwplan §13.2 R5. Hier staat alleen wat de bouw moet weten.

- **`werkvoortgang` in de api.** Eén generieke stand per werkgebied (besluit 7.12): soort, onderwerp, stand, wie en
  wanneer, met de standen van de bronselectie (niet gestart, in behandeling, voorlopig afgerond, beoordeeld).
  - Regels is de eerste gebruiker.
  - De bronselectie verhuist later in een eigen PR, buiten dit plan (PLAN.md, spoor V). Er komt een test die elke soort
    langs dezelfde standen laat lopen.
  - De routes komen in de rechtentabel en het routecontract. De schrijfroutes die de agent nodig heeft, komen in
    `agent_toegang.TOEGESTAAN`, met hun begrenzing.
- **`agents/regels.py`.** Een taakagent zonder profiel (besluit 7.3), in het register en in `overdracht.TAAKAGENTS`.
  Zijn taken zijn in code, zonder model:
  - `inventariseren`: de drie soorten dragers van de methode;
  - `opstellen`: een conceptregel uit het skelet, met relaties over bepalingen heen, als voorstel. Accorderen doet de
    jurist;
  - `volledigheidstoets`: de gaten uit `regelskelet.gaten` en `regel_store.regel_gaten`. Die worden gelezen, niet
    nagebouwd;
  - `uitsluiting_toetsen`: dezelfde uitvoer in meer regels, en kringen;
  - `voorbeelden`: een voorbeeldtabel met de grenzen van elke vergelijking. De waarden komen uit het waardebereik, niet
    uit een model.
- **Wat er verder bij hoort:**
  - de catalogus;
  - de `/`-commando's (`/regels` als lijstcommando, *Stel regels op* als vaste handeling);
  - de routeringsset en de golden set van de centrale agent;
  - een compact blok *regels* in `werkgebied_context` (ADR-015).
- **De fase 3b in de regie** wacht op 4d. In 4b start de agent alleen vanuit het gesprek of de suggestie.
- **De meting (bijlage A §7.1 en §7.4), licht, één run:**
  - `inventariseren`: recall per soort drager;
  - `opstellen`: de velden (soort, uitvoer, invoer op volgorde, aantal gevallen, grondslag), met recall en precisie per
    veld;
  - `volledigheidstoets`: tegen de gaten van de regelspecialist;
  - `uitsluiting_toetsen`: met een kring als testgeval.

  De set hangt aan B1. Met Termijnen eerst die als ontwikkelset en daarna blind. Zonder Termijnen alleen blind, op een
  werkgebied met een reken- en een beslisregel dat de agent niet kent (bijlage A §7.1). De drempels staan in §7.4.
- **Klaar als.** De meting haalt de drempels. Of hij haalt ze niet, en dan staat er per taak wat ontbreekt, en blijft die
  taak uit tot ze wel gehaald worden.

## 5. Deel 4c: Termijnen als referentie (R4; B1 = A)

B1 is A (§7). Dit deel doet het volgende:

- **Termijnen wordt opnieuw opgebouwd op acceptatie.** Met dezelfde bronnen als in de proef van november, door Lex
  geannoteerd en door de agent-jurist beoordeeld.
- **Het importscript zoekt anders.** Het lost begrippen en markeringen op naar bepaling, tekst en klasse, in plaats van
  naar een vast id. Het blijft stoppen bij nul of meer treffers en verzint niets.
- **Daarna wordt het bevroren als testset in de repo.** Dat zijn de markeringen en relaties van de bepalingen, plus R1–R8
  met de keuzes en open punten. De meting van 4b draait daarop zonder tokens en is te herhalen.
- **De keuzes en beleidspunten van Termijnen moeten zonder vrije tekst in het object passen.** Dat is de klaar-als van R3.

Het opnieuw opbouwen kost modeltokens voor het annoteren, met een plafond van ±1,5M. Ook de wijziging op acceptatie vraagt
een akkoord op het moment van uitvoeren (bouwplan §13.2 R4).

## 6. Deel 4d: de regie langs het scenario (G11; meting)

- **De volgorde in de regisseur.** De regie werkt niet meer alleen per deelvraag:
  1. eerst de **basisformuleringen**: de rechtssubjecten en rechtsobjecten die in het hele werkgebied terugkomen, uit de
     inventaris;
  2. dan de stappen van het **happy scenario** op volgorde, elk met de deelvragen en bronnen die eraan hangen (2c);
  3. dan de **varianten**.

  Is er geen scenario, of hangen deelvragen aan geen enkele stap, dan blijft de volgorde per deelvraag; de controle van 1e
  meldt dat. `Plan` en `Taak` krijgen `stap` als ordening. De opdrachten worden uitgebreid met `begrippen` en `regels`,
  voor de regels-agent uit 4b.
- **De fasen.** `FASEN_TEKST` volgt de methode: 1 bronnen, 2 annoteren, 3a begrippen, 3b regels, 4 naspelen, 5 open
  punten. Per stap haalt de regie de formuleringen door 3–5 voordat ze de volgende stap pakt (M03 p. 11–12).
  - **Wat de regie start.** Alleen bronnen en annoteren starten runs, zoals nu. Begrippen en regels starten de taakagent.
  - **Wat de jurist doet.** Naspelen en de open punten blijven bij de jurist: de regie wijst ze aan en start niets.
  - **De poort.** Tussen de fasen blijft de jurist de poort (ADR-012).
- **De workflow *werk dit diagram uit*.** Een vaste workflow, zonder model en zonder nieuwe agent:
  - voor elke formulering in het diagram van een bepaling: de stand van het begrip, de regel, het voorbeeld en het open
    punt, uit de toets van 3c en de herleiding van 3b;
  - daarna de volgende stap als suggestie. De jurist kiest, en de suggestie start de begrippen- of de regels-agent.
  - Hij staat in de catalogus, als `/`-actie, en als *Vraag Lex* op het diagram.
- **De meting.** De regie-meting van 8 nov 2026 is het nulpunt. Daarna één run op een werkgebied met een scenario van
  drie stappen:
  - klopt de volgorde?
  - wordt elke deelvraag één keer behandeld?
  - gaat er niets verloren tegen het nulpunt?
  - wat kost het (delta van het verbruik)?

  Plus de routeringsset voor *werk dit diagram uit*.
- **Klaar als.** "Werk dit werkgebied uit" volgt op acceptatie de stappen van het happy scenario, en *werk dit diagram uit*
  toont per formulering de stand en een volgende stap.

- **Stand (8 dec 2026): gebouwd en gemeten** ([`metingen/regie-scenario-2026-12-08`](metingen/regie-scenario-2026-12-08/README.md)): de volgorde
  en één keer per deelvraag kloppen; open uit de meting zijn de kostentekst van fase 1 (het zoeken gebruikt een model) en
  de te hoge schatting voor annoteren.
  - De volgorde staat in `tools/graph-qa/agent/regie/werkvolgorde.py`; de regisseur kiest er de volgende fase mee
    (`plan_volgorde`, actie `regie_uitwerken`). De stand staat in `werkvoortgang`, soort `regie`.
  - Gemaakte keuzes:
    - de basis doet alleen 3a, en pas als er iets geannoteerd is;
    - begrippen en regels van een stap wachten op een annotatie bij die stap;
    - een fase zonder werk slaat de regie over, met een melding en zonder iets te schrijven;
    - `regie_bronnen` en `regie_annoteren` blijven per deelvraag, zodat het nulpunt vergelijkbaar blijft.
  - *Werk dit diagram uit* staat in `tools/graph-qa/agent/diagram_uitwerken.py`, met de routeringsset in
    `tests/routes/test_diagram_uitwerken.py`.
  - Open: de volgende stap is een zin met de naam van de suggestie, geen eigen knop onder het antwoord. Een knop uit een
    antwoord van code bestaat in de werkplek nog niet; die kan volgen als de meting erom vraagt.

## 7. Beslisvraag B1: Termijnen

**Besloten (eigenaar, 8 dec 2026): optie A**, opnieuw opbouwen en bevriezen. Dat akkoord dekt ook de wijziging op
acceptatie.

R4 en de meting van R5 gaan uit van het werkgebied Termijnen van november. Dat bestaat niet meer op acceptatie, en het
script verwijst naar id's die niet terugkomen. Er zijn drie opties:

- **A. Opnieuw opbouwen en bevriezen** (aanbevolen).
  - Wat het is: Termijnen opnieuw op acceptatie met Lex en de agent-jurist, het script laten zoeken op bepaling en
    tekst, en het geheel daarna als testset in de repo.
  - Wat het oplevert: de referentie uit het plan blijft, en de meting van R5 wordt herhaalbaar en kost daarna niets.
  - Wat het kost: ±1,5M tokens eenmalig, en een dag doorlooptijd. De gaten van "het skelet vóór het herstel" zijn niet
    exact terug te halen. De volledigheidstoets meet daarom tegen de gaten die de regelspecialist in het logboek
    beschreef, op het nieuwe skelet.
- **B. Alleen een bevroren testset uit de tekst van het verslag.**
  - Wat het is: R1–R8 met hun dragers met de hand als fixture, zonder acceptatie.
  - Wat het kost: geen tokens, maar de markeringen zijn dan niet die van de keten. Het meet de agent op een ideaal skelet
    en niet op wat Lex echt aanlevert.
- **C. Termijnen laten vallen.**
  - Wat het is: R5 alleen blind meten op een nieuw werkgebied. R4 vervalt, en het script en zijn tests gaan eruit.
  - Wat het kost: dit is het goedkoopst, maar er is geen ontwikkelset meer. Een tekort is lastiger te duiden.

De beslisvragen V1–V7 zijn genomen. V4 (typologie en advies) en V6 (spoor V in fase 4) bepalen deze fase, en vragen niets
nieuws.

## 8. Deel 4e: aanleiding, doel en typologie (G8; lichte meting van de intake)

- **De lijsten komen uit de skill.**
  - Het bestand is `.claude/skills/wetsanalyse/references/startactiviteiten.json`, in eigen woorden. Het bevat de
    aanleidingen, de doelen, de projecttypologie (M03 §2.2) en de tabel met minimale activiteiten per aanleiding en
    typologie (M03 h. 3).
  - Er hoort een generator bij naar de api (`jas_startactiviteiten.py`) en de werkplek, met een drifttest, zoals bij
    `regelgaten`.
  - Geen letterlijke tekst van derden: de repo is publiek.
- **De api** bewaart naast de tekst:
  - `aanleiding_code`;
  - `doel_codes` (een lijst);
  - `typologie`;
  - `activiteiten`: de gekozen set, met per afwijking van het advies een reden.

  De migratie is additief. Een oud werkgebied heeft lege codes en blijft werken.
- **De intake** houdt de code vast in plaats van haar plat te slaan (`aanleiding_tekst`, `als_antwoorden`). Er komt één
  vraagkaart *typologie* bij, met *Sla over*. Dat is een vraagkaart erbij, dus een lichte meting: één run van de
  intake-set.
- **Het advies in code.** Uit aanleiding en typologie volgt de minimale set activiteiten volgens de tabel. Die staat als
  voorstel op de werkgebiedpagina. De jurist neemt hem over of past hem aan met een reden. Lex beslist niet.
- **De regie volgt de set** (na 4d). Een fase die niet gekozen is, slaat de regie over, en ze meldt dat. Het rapport
  noemt de set in de verantwoording.
- **Tests.**
  - api: de contracten en de migratie;
  - graph-qa: de intake houdt de codes vast, en de regie slaat over;
  - de drifttest;
  - werkplek: vitest, een browserscenario en axe.
- **Klaar als.** Een nieuw werkgebied draagt aanleiding, doel en typologie als keuze. Het advies staat op de pagina, en
  "werk dit werkgebied uit" slaat een fase over die de jurist niet koos.

**Besloten (eigenaar, 8 dec 2026), na de bouw van 4e (#2201):**

- **Het advies volgt de tabel van M03 hoofdstuk 3.** Dat geldt ook bij de twee aanleidingen waar de Leidraad niet eenduidig
  is: *bestaande IT vernieuwen met dezelfde uitkomsten* (de tabel) en *bestaande IT vernieuwen rechtstreeks op de wet*
  (heel activiteit 2). Het open punt blijft zichtbaar bij het advies, en de jurist kan afwijken met een reden.
- **De typologie stelt het advies niet bij.** Alleen de aanleiding bepaalt het. De typologie wordt vastgelegd en staat in
  het rapport.

**Stand (8 dec 2026): de regie volgt de set.**

- De mapping van regiefase naar activiteit staat op één plek: `ACTIVITEITEN_VAN_FASE` in
  `tools/graph-qa/agent/regie/werkvolgorde.py` (1 → 1f/1g, 2 → 2a–2c, 3a, 3b, 4 → 4a, 5). Een fase staat in de set als
  minstens één van haar activiteiten erin staat.
- De set is de keuze van de jurist; zonder keuze het advies bij de aanleiding; zonder aanleiding doet de regie alles, zoals
  vóór 4e. Een fase buiten de set slaat de regie over, met één melding die zegt waar je de set aanpast; naspelen en de open
  punten noemt ze dan ook niet bij *Aan jou*.
- Het rapport zegt in de verantwoording welke set geldt (`Startactiviteiten.geldt`: gekozen, advies of alles), met
  "Geldende set: advies, niet gekozen." als niemand koos, en dat de regie van Lex die set volgt.

## 9. Keuzes die dit plan maakt

- **K1.** Het besluit over een open punt blijft een klik van de jurist. De keuzekaart in het gesprek schrijft met het
  userid, nooit met het agent-token.
- **K2.** De regels-agent werkt in 4b zonder model. De modelstappen (R6) en de subagents (R6b) horen bij fase 5 en komen
  na de meting van R5.
- **K3.** De migratie van de bronselectie naar `werkvoortgang` hoort niet in dit plan, en krijgt een eigen PR.
- **K4.** *Werk dit diagram uit* is een workflow, geen agent.
- **K5.** De lijsten van G8 staan in de skill, met een generator. Ze komen niet uit de intake-code.

Wie een keuze anders wil, zegt het vóór de bundel van dat deel.

## 10. Risico's

- **De regie wordt complexer.** Een volgorde per stap kan deelvragen dubbel behandelen. De meting telt dat, en de
  terugval per deelvraag blijft.
- **Een conceptregel zonder model is matig.** Dat hangt aan het skelet (lessenbundel 3). Haalt een taak de drempel niet,
  dan blijft hij uit, en meldt de agent het gat in plaats van een regel.
- **Termijnen kost tokens** (B1, A). Er is een plafond, en het verbruik wordt tussendoor gelezen. Het account is gedeeld
  met andere metingen.
