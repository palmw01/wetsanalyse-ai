# Bouwplan fase 5: interpretatie en doorrekenen

Dit is de uitwerking van [`plan-methode-gaten.md`](plan-methode-gaten.md), §4 fase 5. Fase 5 bestaat uit drie gaten:

- **G16 stap 2.** Een beperkte evaluator rekent de voorbeelden van een regel door (besluit V5).
- **G10e met Lex.** Lex stelt per stap van een scenario de toestand en de rechtsgevolgen voor, uit de relaties.
- **G12.** Lex onderbouwt de lezingen van een open punt, en de interpretatie van een begrip, met wetsgeschiedenis en
  rechtspraak (R6b van spoor V, breder).

Er wordt gemeten waar Lex anders gaat werken: bij G10e voor het voorstel, en bij G12. De evaluator is deterministisch en
krijgt een testset (Termijnen) in plaats van een meting. Beslisvragen staan in §7.

## 1. Wat er al ligt

Uit de verkenning van `origin/master` (8 dec 2026):

- **G16.**
  - Een regel heeft gevallen met een voorwaardenboom (`alle`/`een_van`, `niet`, `geval_van`) en een uitkomst als reeks
    termen: begrip, operatorbegrip of tekst (`regel_contracts.py`).
  - Een voorbeeld is narekenbaar: `waarden` per invoerbegrip en `van_geval` (20 nov 2026).
  - `regel_store._evalueer` beslist de boom al driewaardig, maar alleen op `geval_van`. Een blad zonder verwijzing is
    *onbekend*, want de api rekent niet.
  - Een begrip heeft een waardebereik met soort (`ja_nee`, `datum`, `bedrag`, `aantal`, `duur`, `percentage`, …), en
    `past_in` toetst een waarde ertegen.
  - De validatiegevallen (stap 1) staan er (`validatiegevallen.py`).
  - Termijnen staat als ontwikkelset in `api/tests/test_regels_termijnen.py` en `tools/graph-qa/eval/regels_termijnen/`
    (fase 4c, optie A).
  - De operatoren staan in de skill alleen als taalpatronen ("verminderd met", "meer bedraagt dan", "na"). Er is nog geen
    tabel die zegt wat ze uitrekenen.
- **G10e.**
  - De stap kent `toestand_voor`, `toestand_na` en `rechtsgevolgen`, met `effect` (ontstaat, wijzigt, eindigt) en als
    grondslag een relatie `R…` van het type creëert, wijzigt of beëindigt (`scenario_contracts.RELATIETYPE`).
  - Het rechtsfeit van een stap wijst naar een markering en/of een begrip.
  - De relaties tussen markeringen (ADR-011) liggen in de lagen, ook de voorstellen van de keten.
  - Naspelen en de signalen van 3c staan er zonder Lex (fase 2e, `scenario_naspelen.py`, `scenario_controle.py`).
  - Lex kan een scenario lezen (`get_scenario`) en, via de intake, een nieuwe revisie voorstellen (herkomst `lex`,
    `scenario_opzet.py`).
- **G12.**
  - Een open punt draagt lezingen (label, omschrijving, grondslag) en `te_toetsen` (bronsoort, omschrijving, getoetst,
    uitkomst). Het besluit is van de jurist (`POST …/besluit`, niet in `agent_toegang`).
  - Een begrip draagt `interpretatiebronnen` (soort, vindplaats met vormtoets, duiding, instantie en onherroepelijk) en
    `definitie_onderbouwing`. De werkplek toont dat laatste met `DefinitieOnderbouwing.tsx`.
  - De kiesbare profielen `wetsgeschiedenis_lezen` en `rechtspraak_lezen` bestaan. Een delegatie met een plan, een
    bevestigingskaart en meer subagents ook (ADR-016 §A5, `subagent_plan`).
  - R6 (`keuzes_signaleren`, een modelstap die open punten met `te_toetsen` maakt) is niet gebouwd. R6b hing daaraan.

## 2. De delen en hun volgorde

```
5a  G16-2: de evaluator en "doorrekenen" op de regelkaart         (api + werkplek; testset Termijnen, geen meting)
5b  G10e: het stapvoorstel uit de relaties                        (api, zonder model; geen meting)
5c  G10e: Lex vult het scenario aan, met vragen bij een gat        (graph-qa + werkplek; meting)          na 5b
5d  G12-api: onderbouwing per lezing en voorstel van een           (api + werkplek; geen meting)
         interpretatiebron
5e  G12: de leesronde van Lex op te_toetsen                        (graph-qa; meting)                     na 5d
```

- **5a, 5b en 5d kunnen naast elkaar.** Ze raken verschillende bestanden:
  - 5a: `regel_rekenen.py` (nieuw), de voorbeeldroute en de regelkaart;
  - 5b: `scenario_voorstel.py` (nieuw) en de scenarioroute;
  - 5d: de contracten en de store van de open punten, en de begripvoorstellen.
- **5c komt na 5b, en 5e na 5d.**
- **Bundels.** Elk deel is één PR. Ze worden per twee à drie gebundeld, en elke bundel gaat in één uitrol naar
  acceptatie.

## 3. Deel 5a: de evaluator (G16 stap 2; geen meting)

- **Wat hij rekent (V5).**
  - De voorwaardenboom van een geval: `alle`, `een_van` en `niet`, met de bladen die nu al te beslissen zijn
    (`geval_van`).
  - Daarnaast een blad waarvan een markering een invoerbegrip met waardebereik `ja_nee` draagt. De waarde komt uit
    `waarden` van het voorbeeld. Dat is dezelfde koppeling als het gat `voorwaarde_zonder_begrip`, dus geen nieuwe.
  - De uitkomst van een geval, als die een rekenvorm heeft: invoer, operator, invoer. De operatoren zijn som ("vermeerderd
    met", "het gezamenlijke bedrag van"), min ("verminderd met"), de vergelijkingen ("meer bedraagt dan", "ten minste",
    "minder dan") en een termijn na een datum ("zes weken na").
  - Een datum, bedrag, aantal, duur of percentage leest hij volgens het waardebereik van het begrip (`past_in`). Een waarde
    die hij niet kan lezen, is *niet te rekenen*, nooit een gok.
- **Waar de operatoren vandaan komen.** Een tabel in de skill: `operatoren.json`, met per operator de
  taalpatronen en de bewerking. Ze wordt gegenereerd naar `api/app/jas_operatoren.py`, met een drifttest, zoals de
  regelgaten. Een operatorbegrip herkent de evaluator aan zijn naam of alternatieve term. Een operator die niet in de tabel
  staat, is *niet te rekenen*.
- **Wat hij oplevert.** Per voorbeeld `berekend: {stand, geval, uitkomst, stappen}`.
  - `stand` is `berekend`, `niet_te_rekenen` (met de reden) of `geen_invoer`.
  - `geval` is het geval dat geldt. Hij volgt de voorrang, net als `ander_geval_gaat_voor`.
  - `stappen` laat zien hoe hij eraan kwam, in woorden.
  - Wijkt de berekening af van de verwachte uitkomst, dan is dat een signaal `berekend_wijkt_af` op het voorbeeld. Het
    oordeel blijft van de jurist: de evaluator voorspelt alleen.
- **Waar het te zien is.** `GET …/regels/{id}/voorbeelden` en de regelkaart, bij elk voorbeeld ("Lex rekent: … (geval
  2)"). De validatiegevallen (stap 1) krijgen de kolom `berekend`. Er wordt niets opgeslagen: de berekening is afgeleid.
- **Kan een regel er niet mee rekenen,** dan zegt de kaart één keer waarom ("operator *naar evenredigheid* kent de
  evaluator niet"), en blijft het handwerk.
- **Tests.** Een tabeltest per operator en een test op de boom met `niet` en voorrang. Daarnaast een testset op Termijnen:
  welke voorbeelden van R1–R8 hij kan rekenen, en dat elke berekening klopt met het oordeel `juist` van het team. Wat hij
  niet kan, staat als verwachte uitkomst in de set, zodat een verandering zichtbaar wordt.
- **Klaar als.** Op Termijnen rekent de evaluator elk voorbeeld waarvan de regel alleen bekende operatoren en
  ja/nee-voorwaarden heeft. Hij spreekt geen enkel oordeel `juist` tegen, en de kaart toont het.
- **Stand (8 dec 2026): gebouwd, PR naar master.**
  - De tabel staat in `.claude/skills/wetsanalyse/operatoren.json`, met de sectie *Narekenen met de operatoren* in
    `references/afleidingsregels.md`. De generator is `tools/graph-qa/scripts/genereer_operatoren.py` (meegedraaid door
    `genereer_jas_klassen.py`), de kopie `api/app/jas_operatoren.py`, de toets `tests/poort/test_operatoren.py`.
  - De evaluator is `api/app/regel_rekenen.py` (puur). De kaart draagt `rekenen`, `GET …/voorbeelden` per voorbeeld
    `berekend` en `berekend_wijkt_af`, de validatiegevallen de kolom `berekend`, en de regelkaart toont "Lex rekent: …".
  - Op de bevroren Termijnen-set (`tools/graph-qa/eval/regels_termijnen/`) is nog geen regel rekenbaar. Alle acht
    hebben tekst rond hun begrippen in de uitkomst ("het tijdstip dat de … na de … ligt") of een voorwaarde die niet op
    een ja/nee-invoer rust. De kaart zegt dat één keer. Er is geen tegenspraak met een oordeel `juist`.
  - R2 met een uitkomst in de vorm invoer-operator-invoer rekent beide voorbeelden van het team precies na
    (`api/tests/test_regels_termijnen.py`). Rekenen op Termijnen vraagt dus dat de regels hun uitkomst in die vorm
    vastleggen, met een operatorbegrip "na". Dat is werk voor de jurist, niet voor de evaluator.

## 4. Deel 5b: het stapvoorstel uit de relaties (G10e; zonder model, geen meting)

- **De afleiding** (`scenario_voorstel.py`, puur). Voor een stap met een rechtsfeit (een markering):
  - de relaties van het type creëert, wijzigt of beëindigt vanaf die markering geven de rechtsgevolgen (effect, de
    rechtsbetrekking als verwijzing naar haar markering, en de relatie als grondslag);
  - de toestand na is de toestand ervoor, plus wat ontstaat, min wat eindigt, met wat wijzigt vervangen;
  - de toestand vóór de eerste stap is leeg, en die van een volgende stap is de toestand na de vorige;
  - een relatie die nog een voorstel is (van de keten), gaat mee met die stand. De jurist ziet dat.
  - Een begrip bij het rechtsfeit zonder markering, of een markering zonder zulke relaties, geeft een **gat**, met de
    reden: "het rechtsfeit draagt geen relatie *creëert*".
- **De route.** `GET …/scenarios/{id}/voorstel` geeft per stap `toen` (wat er staat) en `voorstel`, met de gaten.
  Overnemen is de gewone PATCH met een nieuwe revisie. Wat de jurist al invulde, wordt nooit overschreven: een
  rechtsbetrekking die er al staat, blijft; een andere komt als verschil in beeld. Alleen lezen, dus in
  `agent_toegang.TOEGESTAAN` met de begrenzing van de scenario's.
- **In de werkplek.** De scenariopagina krijgt per stap *Voorstel uit de analyse*, met toen en nu naast elkaar, en
  *Overnemen* per stap of voor alle stappen.
- **Tests.** Afleiding op een scenario met drie stappen (ontstaat, wijzigt, eindigt), een voorstel van de keten, een gat
  en een stap die de jurist al invulde.
- **Stand (8 dec 2026): gebouwd.** `api/app/scenario_voorstel.py` (puur) en `GET …/scenarios/{id}/voorstel`
  (`scenario_store.voorstel`), in `agent_toegang.TOEGESTAAN` met graph-qa `WetsanalyseApi.scenario_voorstel` als
  aanroeper voor 5c. De vorm (stabiel voor 5c): `{scenario_id, sid, revisie, status, telling: {stappen, met_voorstel,
  met_gat, over_te_nemen}, stappen: [{stap_id, nr, gebeurtenis, toen, voorstel, overnemen, verschillen, gaten,
  over_te_nemen}]}`; `toen`, `voorstel` en `overnemen` hebben de drie velden van een stap (`toestand_voor`, `toestand_na`,
  `rechtsgevolgen`), een rechtsgevolg draagt daarnaast `relatie: {type, leesvorm, stand, herkomst}` en een
  rechtsbetrekking in de toestand `relatie_stand`; `overnemen` is per veld wat er staat, of het voorstel als het veld leeg
  is. Een gat is `{code, reden}` (codes in `scenario_voorstel.GATEN`). Een wijzigt of eindigt op iets dat niet in de
  toestand staat, is een gat; een stap buiten het werkgebied laat de toestand ongewijzigd door. In de werkplek: het blok
  *Voorstel uit de analyse* op de scenariopagina (`components/werkgebieden/ScenarioVoorstel.tsx`), met *Overnemen* per
  stap en *Alles overnemen* (de PATCH via `metVoorstel`), alleen op een voorstel van de revisie in beeld. Tests:
  `api/tests/test_scenario_voorstel.py`, `lib/scenario.test.ts`, `lib/werkgebied.test.ts`,
  `ScenarioVoorstel.dom.test.ts`.

## 5. Deel 5c: Lex vult het scenario aan (G10e met Lex; meting)

- **De ingang.** "Vul het scenario aan uit de analyse", of *Vraag Lex* op een scenario. Een route in code
  (`is_scenariovraag` breder, met de soort `aanvullen`) leest het voorstel van 5b en zet het als artefact `scenario`
  naast het gesprek, met toen en nu, zoals de aanvulling in de intake (G10c). Daar is geen model voor nodig.
- **Het model, alleen bij een gat.** Voor elke stap met een gat stelt één strikte modelstap (`Rol.SCENARIO_VERBAND`,
  methode van de rol `intake`) een **vraag** aan de jurist: welke rechtsbetrekking ontstaat hier, en welke bepaling
  draagt dat? Met hoogstens twee kandidaten uit de markeringen van de stapbronnen. De vraag komt als vraagkaart. Een
  antwoord wordt een concept in de revisie, nooit een relatie in de laag: die legt de jurist zelf vast in de annotatie.
  - De code toetst dat een kandidaat een bestaande markering van de klasse Rechtsbetrekking is.
  - Zonder gat is er geen modelstap en zijn er 0 tokens.
- **Meting** (licht, één run). Het scenario van de 4d-meting (drie stappen, aanslag tot aanmaning) met de annotaties van
  toen, opnieuw opgebouwd op acceptatie. Gemeten wordt:
  - hoeveel stappen het voorstel uit de relaties vult;
  - hoeveel gaten er overblijven, en of de vraag bij elk gat terecht is (de jurist van het team beoordeelt);
  - of een kandidaat verzonnen is (moet 0 zijn);
  - de tokens.
- **Klaar als.** Een scenario met geannoteerde stapbronnen krijgt zijn toestand en rechtsgevolgen voorgesteld, en de
  jurist neemt ze over. Elk gat krijgt een vraag, en niets wordt stil aangevuld.
- **Stand (8 dec 2026): gebouwd (#2223, bundel 215) en gemeten op acceptatie** ([`scenario-aanvullen-2026-12-08`](metingen/scenario-aanvullen-2026-12-08/README.md): 3 van 3 stappen gevuld, 0 verzonnen kandidaten, niets in de laag, 3.687 tokens; open: een kandidaat die niet past bij de vraag, en de samenvatting na het aanvullen). Fixronde #2231 (bundel 216), nagemeten op 9 dec ([`scenario-aanvullen-2026-12-09-nameting`](metingen/scenario-aanvullen-2026-12-09-nameting/README.md)): de vijf punten opgelost; open: het model biedt nu ook een passende kandidaat niet meer aan. Fixronde 2 (#2239, bundel 218, [`nameting2`](metingen/scenario-aanvullen-2026-12-09-nameting2/README.md)): nog steeds 0 van 4 modelstappen met een kandidaat; een eval of een voorsortering in code is nodig. Fixronde 3 (#2243, voorsortering in code, [`nameting3`](metingen/scenario-aanvullen-2026-12-09-nameting3/README.md)): de code zet alleen een beoordeelde markering zelf op de kaart; de passende markering is nog een voorstel en het model laat ook een lijst van één id leeg (0 van 6); open: de drempel voor *sterk* of de instructie. Fixronde 4 (#2245, relatie als drempel, [`nameting4`](metingen/scenario-aanvullen-2026-12-09-nameting4/README.md)): A opgelost; een voorstel waar een relatie creëert, wijzigt of beëindigt vanuit het rechtsfeit van de stap naar wijst, komt zonder model op de kaart. Open: de toelichting op de kaart spreekt de reden tegen, en een klik zonder `deelvraag_id` meldt "opgeslagen" zonder te schrijven. De route is een eigen node
  (`agent/nodes/scenario_aanvullen.py`, rekenkern `agent/scenario_aanvullen.py`), niet `is_scenariovraag` breder: die
  hoort bij de intake (opstellen uit het praktijkvoorbeeld), deze vraagt "uit de analyse" (`is_aanvulvraag`) of de actie
  `scenario_aanvullen` (`SCENARIO_ACTIES`, de suggestie *Vul het scenario aan uit de analyse* bij het werkgebied, en
  *Vul aan met Lex* op het voorstel van 5b als er een gat is). De route neemt niets zelf over: overnemen doet de jurist in
  het paneel van 5b. Ze vraagt bij de eerste stap met een gat, en na elk antwoord bij de volgende (`vraagkaart` met
  `modus: "scenario"`, stap `sc_gat`, `deelvraag_id` = de stap). De stapbronnen zijn de bronselecties van de stap, en
  anders die van de deelvragen die aan de stap hangen. Een keuze wordt bij de klik opnieuw getoetst tegen dat aanbod; een
  getypt antwoord wordt een rechtsbetrekking zonder verwijzing. Een 412 zegt dat iemand het scenario intussen wijzigde.
  Tests: `tools/graph-qa/tests/routes/test_scenario_aanvullen.py`, het verzoek in `tests/context/test_modelverzoeken.py`.

## 6. Delen 5d en 5e: lezingen onderbouwen (G12)

### 5d. De api en de werkplek (geen meting)

- **Onderbouwing per lezing.** `Lezing.onderbouwing: list[Interpretatiebron]` (dezelfde vorm als bij een begrip: soort,
  vindplaats met vormtoets, duiding, instantie en onherroepelijk), plus per bron een letterlijke passage en wie het vond
  (`door: lex|jurist`).
  - Een eigen route `POST …/open-punten/{punt}/onderbouwing` voegt toe. Die mag het agent-token (Lex vond het). De
    route raakt de keuze, de status en `te_toetsen` niet, en maakt geen regel concept: een onderbouwing is geen
    beslissing.
  - Afvinken van `te_toetsen` (getoetst, uitkomst) blijft de PATCH van de jurist. In de werkplek komt een knop "neem de
    vondst over als uitkomst".
- **Bij een begrip.** Een nieuwe kaartactie `interpretatie` in `begrip_voorstellen`: een voorstel voor
  `interpretatiebronnen`, dat de analist overneemt of afwijst zoals elk ander voorstel. Toevoegen, nooit vervangen.
- **De werkplek.** `OpenPunten.tsx` toont per lezing de onderbouwing met `DefinitieOnderbouwing`: per bron de passage,
  de instantie en de stand (bij rechtspraak: onherroepelijk ja/nee). De begripskaart toont het voorstel zoals de andere
  voorstellen.
- **Rapport.** Het hoofdstuk *Open punten* krijgt de onderbouwing per lezing. Het schema gaat naar v5 (additief).
- **Stand.** Gebouwd (8 dec 2026). De route voegt alleen toe en zet `door` uit het token; aanmaken en de PATCH kunnen de
  onderbouwing niet zetten of wissen. Naast de onderbouwing per lezing is er een onderbouwing bij het punt zelf, voor een
  bron die niet over één lezing gaat. Het veld van het begripvoorstel heet `interpretatie` (de kolom is 16 tekens).
  `DefinitieOnderbouwing` kreeg een tweede vorm (`bronnen`); de knop zet de vondsten van dezelfde bronsoort als uitkomst
  klaar, die de jurist aanpast en afvinkt. De vorm voor 5e staat in `api/CLAUDE.md` §*Open punten*
  (`WetsanalyseApi.onderbouw_open_punt`).

### 5e. De leesronde van Lex (graph-qa; meting)

- **Het plan uit code.** Ingang: *Onderbouw de lezingen* bij een open punt (de keuzekaart en de regelkaart), of
  "zoek de wetsgeschiedenis bij dit open punt". Per open regel van `te_toetsen` met bronsoort `wetsgeschiedenis` of
  `jurisprudentie` komt er één subagent (`wetsgeschiedenis_lezen` of `rechtspraak_lezen`), met de bepalingen uit de
  grondslag van de lezingen als vertrekpunt. Hoogstens drie per open punt (ADR-018, R6b). Een andere bronsoort (beleid,
  literatuur) valt buiten het plan; het plan zegt dat.
- **De bevestiging.** Het plan gaat via de bestaande delegatie met een bevestigingskaart (`subagent_plan`), met de
  schatting en het plafond. Zonder `te_toetsen` met die bronsoorten is er geen plan, en zegt Lex waarom.
- **Van rapport naar onderbouwing.** Per stuk dat een subagent las en citeerde, zet de code een `Interpretatiebron` met
  de passage bij de lezing waarvoor de opdracht gold (`POST …/onderbouwing`). Een stuk dat alleen gevonden is, telt
  niet. De instantie en de stand van een uitspraak komen uit de metadata van de connector, niet uit het model.
  - Over welke lezing een stuk iets zegt, schrijft de subagent in zijn rapport per bevinding (het veld bestaat). Is het
    niet te zeggen, dan hangt de bron aan het punt en niet aan een lezing.
  - Lex kiest geen lezing en vinkt niets af.
- **Begrip.** Dezelfde ronde op een begrip (*Vraag Lex* › "zoek de interpretatie"), met de dragende passages als
  vertrekpunt. Het resultaat landt als voorstel `interpretatie` (5d).
- **Meting** (licht, één run). Drie open punten van Termijnen met `te_toetsen`
  (wetsgeschiedenis en rechtspraak). Gemeten wordt:
  - of de gevonden bronnen terecht zijn: gaan ze over de bepaling en de vraag (de jurist van het team beoordeelt);
  - of elke onderbouwing een letterlijke passage uit een gelezen stuk heeft (moet 100% zijn);
  - of de toewijzing aan een lezing klopt;
  - de tokens als delta van het verbruik. Het plafond staat in de brief.
- **Klaar als.** Bij een open punt met `te_toetsen` vindt Lex na één bevestiging per lezing de stukken, met een passage.
  De jurist ziet ze naast de lezingen en beslist.
- **Stand (8 dec 2026): gebouwd (#2222, bundel 215) en gemeten op acceptatie** ([`leesronde-2026-12-08`](metingen/leesronde-2026-12-08/README.md): K1 van Termijnen, twee subagents, beide `niet_gelukt` op de rondegrens, één bron bij het punt, 401k tokens; open: de passage plakt niet-aaneengesloten alinea's aan elkaar, de duiding begint midden in een zin, het aanbod *Zal ik verder lezen?* valt weg, de vorm van de toewijzing bij `niet_gelukt`, leestekens op de startkaart). Fixronde #2228 (bundel 216), nagemeten op 9 dec ([`leesronde-2026-12-09-nameting`](metingen/leesronde-2026-12-09-nameting/README.md)): duiding, aanbod en startkaart opgelost, de passage met sprongen niet te toetsen; open: de vorm van de toewijzing bij `niet_gelukt`, dezelfde bron twee keer bij het punt, en *Nee, rond af* rondt niet af. Fixronde 2 (#2240, bundel 218, [`nameting2`](metingen/leesronde-2026-12-09-nameting2/README.md)): die drie opgelost; open: de code kiest bij de passage alinea's die niet over het punt gaan, waardoor de kern wegvalt.
  - `tools/graph-qa/agent/leesronde.py`: het plan (`plan_open_punt`, `plan_begrip`), de ingang in tekst
    (`is_leesrondevraag`), het filter op gelezen én geciteerd (`vondsten`), de toewijzing (`toewijzing`) en het vastleggen
    (`leg_vast`). De node `leesronde_plan` (`nodes/delegatie_plan.py`) maakt het plan en de bevestiging, de acties
    `lezingen_onderbouwen` en `interpretatie_zoeken` (`LEESRONDE_ACTIES`) en het onderwerp `open_punt` zijn nieuw.
  - De bevestiging is de kaart `sa_start` van meer subagents, nu ook met één taak als het plan van de leesronde is, en
    met een schatting uit code: de grens van elk profiel (300k) bij elkaar, onder het plafond.
  - Na de klik legt `subagent_vervolg` vast (`_leesronde_vast`): geen bundel van de centrale agent, want er is niets te
    kiezen. De tekst uit code noemt per lezing de vindplaatsen en wat niet vastgelegd kon worden.
  - Over welke lezing een stuk gaat: de opdracht vraagt de subagent per stuk een regel `<id> lezing <label>` of
    `geen lezing` in de bevindingen; de code leest die vorm en hangt de bron alleen bij precies één bekende lezing aan
    de lezing, anders aan het punt. De instantie komt uit `orgaan` van het gelezen stuk; de stand (onherroepelijk) kent
    de connector niet, die zet de api op `onbekend`.
  - In de werkplek staat *Onderbouw de lezingen* op elke rij van een open punt met een open toets aan wetsgeschiedenis
    of rechtspraak (de lijst, de keuzekaart en de regelkaart), en *Zoek de interpretatie* bij een begrip.
  - Het agent-token mag het open punt lezen (`GET …/open-punten/{id}`); schrijven blijft `POST …/onderbouwing` en de
    kaartrun van het begrip.
  - Tests: `tools/graph-qa/tests/werkgebied/test_leesronde.py`, de routeringsset en de vraagLex- en open-punten-tests
    in de frontend.
  - Meting (8 dec 2026, licht, [`metingen/leesronde-2026-12-08/`](metingen/leesronde-2026-12-08/README.md)): op K1 van
    Termijnen, het enige punt met zo'n toets, kost de ronde 401k tokens. De rechtspraak legt terecht niets vast. De MvT
    komt bij het punt, maar de passage plakt drie plekken uit het stuk aan elkaar, de duiding begint midden in een zin, en
    het aanbod *Zal ik verder lezen?* valt weg. Die drie zijn nog open.

## 7. Beslisvragen

- **B1. De ingang van G12 zonder R6.** *Besloten 8 dec 2026: volgens het voorstel.* R6 (`keuzes_signaleren`, een modelstap die zelf open punten met `te_toetsen`
  maakt) is niet gebouwd. G12 laat een eigen ingang via het open punt toe. Mijn voorstel: G12 neemt de open punten
  zoals ze er zijn (van de jurist, de regels-agent of de import), en R6 blijft in spoor V. Gevolg: G12 werkt alleen
  waar iemand `te_toetsen` invulde.
- **B2. De operatoren als tabel in de skill.** *Besloten 8 dec 2026: volgens het voorstel.* Mijn voorstel: `operatoren.json` in de skill wetsanalyse, bovenin
  naast `regelgaten.json`. Die tekst staat buiten de methodemarkers, dus het gedrag van Lex verandert er niet door
  (geen meting volgens ADR-010). Alternatief: de tabel alleen in de api. Dan kent de skill de bewerkingen niet.

Beide voorstellen houden de scope van V5 en de scheiding tussen de methodes (de akte en het rechtsgevolg als eigen
element blijven bij wetsuitvoering).

## 8. Wat dit plan niet doet

- Geen RegelSpraak en geen regelmodel van activiteit 6 (V5).
- Geen keuze van een lezing door Lex, en geen afvinken van `te_toetsen` door Lex.
- Geen relaties in de annotatielaag uit het scenario: die legt de jurist in de annotatie.
- G14 (uitvoeringsbeleid buiten de BWB) en G9 (het team): zie §4 *Later* van het plan.
