# Bouwplan fase 2c–2e: het scenario verbonden, opgesteld en nagespeeld

Uitwerking van [`plan-methode-gaten.md`](plan-methode-gaten.md), §4 fase 2, voor de delen die na 2a (G10a, #2166) en
2b (G10b en G7: #2168 → #2170 → #2171) komen:

- **2c:** G10d en G17. Deelvragen, stappen en bronnen verbonden, met de controle van 1e, en de soort en het onderwerp
  van een deelvraag.
- **2d:** G10c. Lex zet een praktijkvoorbeeld om in een eerste opzet van het scenario.
- **2e:** G10e, nog zonder Lex. De signalen van 3c en het naspelen van 4a.

Dit volgt de besluiten V1 (het scenario vóór de deelvragen), V2 (een voorbeeld is een signaal, geen poort) en V3
(gevalideerd als eigen status). Het bouwt op wat fase 2b oplevert, en niet op iets wat nog moet komen:

- het object `scenario` met stappen, waarbij elke stap een vast id heeft (`st-…`, `scenario_store`);
- revisies, accorderen en de volgorde;
- het artefact `scenario's`, de pagina per scenario en het hoofdstuk in het rapport;
- de leestool `get_scenario`.

Bij 2e komen daar de open punten van fase 1 bij (#2167).

## 1. Volgorde en afhankelijkheden

```
2c-1 api ──┬── 2c-2 werkplek
           ├── 2c-3 graph-qa (bronselectie per gebeurtenis; licht gemeten)
           ├── 2d   graph-qa + api-contract intake (gemeten)
           └── 2e   api + werkplek (geen meting; vraagt ook #2167)
```

- **2c-1 gaat eerst.** De koppeling tussen stap en deelvraag is wat 2c-3, 2d en 2e lezen.
- **Daarna kunnen 2d en 2e naast elkaar.** 2d raakt de intake: `tools/graph-qa/agent/werkgebied_intake.py`,
  `nodes/werkgebied.py`, het `IntakeStap`-contract en de vraagkaart in de werkplek. 2e raakt `scenario_*` in de api en
  `ScenarioPagina` in de werkplek. Ze delen geen bestanden.
- **2c-2 en 2e raken allebei de scenariopagina.** Dus na elkaar, niet naast elkaar. 2c-3 raakt `bronnen_vinden.py` en
  `deelvraag_zoeken.py`; daar komen 2d en 2e niet aan.
- **Elk deel is een bundel** (zie de geheugenregel *PR's bundelen*): één PR-stapel en één uitrol naar acceptatie. Het
  mergen doet de eigenaar.

## 2. Fase 2c: deelvragen, stappen en bronnen verbonden (G10d, G17)

### 2c-1. Api: koppeling, controle van 1e, dekking, soort en onderwerp (geen meting)

**Wat de methode vraagt.**
- Elke deelvraag hoort bij een of meer gebeurtenissen uit een scenario, en elke gebeurtenis bij een of meer
  deelvragen. Een deelvraag of gebeurtenis zonder tegenhanger staat gemotiveerd buiten het werkgebied (M02 §3.3.2 e,
  §3.3.4).
- Deelvragen zijn ingedeeld naar soort en onderwerp (M02 §3.3.2 d).

**De koppeling stap ↔ deelvraag.** Die gebruikt de bestaande koppeltabel `werkgebied_deelvraag_koppelingen`, met
`soort = "stap"` en `doel_id = <stap-id>`. Er komt geen tweede mechanisme naast het koppelen van bronnen en begrippen
(*Generieke componenten*).

- **Waarom dat kan.** Een stap-id is `st-` plus tien hex-tekens. Elke stap krijgt bij het aanmaken een nieuw id, ook
  binnen een werkgebied, dus het id is uniek. `doel_id` (64 tekens) past.
- **Valkuil: wat als geldig telt.** `werkgebied_deelvragen.lijst_in`, `haal` en `_vervang` toetsen nu `soort == "bron"`
  en anders de begrippen. Een `stap` zou daar als ongeldig begrip wegvallen. Maak van die toets één functie
  (`_geldig(soort, doel_id, …)`) met de stappen erbij, uit de actieve scenario's van het werkgebied. Een stap van een
  verwijderd scenario, of een stap die uit een scenario verdween, is niet meer geldig. Dat werkt zoals bij een bron
  die niet meer in de selectie staat.
- **Een vervangen deelvraag** neemt haar stappen mee naar de opvolger. Dat volgt vanzelf uit `_vervang`, zodra de toets
  `stap` kent.

**Koppelen kan van twee kanten.**
- Op de deelvraag: `PUT /v1/werkgebieden/{id}/deelvragen/{dv}` krijgt `stappen: [stap_id]`, naast de bestaande velden.
- Op het scenario: `POST /v1/werkgebieden/{id}/scenarios/{sid}/stappen/{stap}/deelvragen` met de lijst
  deelvraag-ids.
- Beide schrijven in dezelfde tabel, met audit. De inhoud van het scenario verandert niet, dus de revisie en de status
  van het scenario ook niet. Dat is dezelfde regel als bij de volgorde (`Volgorde`).

**De controle van 1e.** `GET /v1/werkgebieden/{id}/scenarios/controle` is deterministisch en geeft drie lijsten:
- `deelvragen_zonder_stap`: actieve deelvragen zonder geldige stap, zonder `buiten_scenario`;
- `stappen_zonder_deelvraag`: stappen van actieve scenario's zonder deelvraag en zonder `buiten_werkgebied`;
- `scenarios_zonder_happy`: een werkgebied met scenario's maar zonder happy scenario.

De werkplek en de toets van G5 (fase 3) lezen dezelfde functie (`scenario_controle.controle(werkgebied)`). Er komt geen
tweede telling.

**Een gemotiveerde uitzondering.** Een stap kent `buiten_werkgebied` al (fase 2b). Een deelvraag krijgt het veld
`buiten_scenario`: tekst, leeg is geen uitzondering. Daarmee zegt de jurist dat deze deelvraag geen gebeurtenis nodig
heeft. Een voorbeeld is een vraag over het begrippenkader, zoals "wat is een belastingschuld?". Een deelvraag van de soort
`begrippenkader` valt daarom standaard niet onder `deelvragen_zonder_stap`. Ze verschijnt er alleen in als de jurist haar
toch aan een stap koppelt en die stap verdwijnt.

**De dekking.** `GET …/deelvragen/dekking` krijgt per deelvraag `stappen`: het aantal geldige stappen en per stap of er
een bron bij is (`Stap.bronnen` of een bronkoppeling van de deelvraag). Zo wordt het een dekking deelvraag ↔
gebeurtenis ↔ bron (1g). De bestaande velden blijven gelijk.

**G17: soort en onderwerp.**
- Twee kolommen op `werkgebied_deelvragen`, via `reconcile_schema` (er is geen te behouden data op Azure, dus geen
  datamigratie):
  - `soort`: `direct` of `begrippenkader`, standaard `direct`;
  - `onderwerp`: vrije tekst, hoogstens 100 tekens.
- In `DeelvraagWijziging`, in het samen opslaan (`DeelvragenSamen`) en in het voorstel (`DeelvraagVoorstellen`, met
  herkomst).
- `GET …/deelvragen/onderwerpen` geeft de onderwerpen die er al zijn, als keuze. Dat volgt hetzelfde patroon als de
  thema's.

**Het rapport** (ADR-009, `werkgebied-rapport-v2.schema.json`):
- het hoofdstuk *Juridische scenario's* noemt per stap de deelvragen;
- het hoofdstuk *Deelvragen* noemt de soort, het onderwerp en de stappen, gegroepeerd op onderwerp als er onderwerpen
  zijn;
- de controle van 1e staat erin als lijst *Afbakening*.

**Tests en registers.**
- `api/tests/test_scenarios.py`: koppelen van twee kanten, een verdwenen stap, opvolging.
- `api/tests/test_deelvragen_*`: soort, onderwerp, dekking.
- `test_rechtentabel.py`: de nieuwe routes.
- Het laagcontract van `lib/api.ts`: de nieuwe routes en velden.
- `tests/poort/`: de kruistest van het rapportschema.
- De snelle poort kent deze registers al.

### 2c-2. Werkplek: koppelen, de controle en de indeling (geen meting)

**Op de scenariopagina.**
- Per stap een regel *Deelvragen* met een `Lijst` en een keuze uit de actieve deelvragen. Er komt geen nieuw
  component.
- Boven de stappen een signaalblok uit de controle van 1e, met per signaal de knop die het oplost: koppelen, *buiten
  het werkgebied* met een reden, of *scenario toevoegen*.
- Het blok staat er alleen als er iets te melden is.

**Bij de deelvragen.**
- Per deelvraag haar stappen, met een link naar de stap op de scenariopagina.
- De velden soort en onderwerp, met de bestaande onderwerpen als keuze.
- Een groepering op onderwerp als er onderwerpen zijn.
- Een deelvraag zonder stap krijgt het `StatusLabel` *zonder gebeurtenis*, en de actie *buiten het scenario* met een
  reden.

**De werkgebiedsamenvatting** noemt de stand van 1e in één regel, met een link naar de controle.

**Raadplegen, geen Lex starten (F3e).** *Vraag Lex* bij een signaal is een suggestie in het gesprek, zoals elders.

**Tests.**
- vitest op `lib/scenario.ts` en `lib/werkgebied.ts`: koppelen en groeperen.
- Een browserscenario: een stap koppelen en het signaal zien verdwijnen.
- axe op het signaalblok.

### 2c-3. Graph-qa: de bronselectie per deelvraag vanuit haar gebeurtenissen (lichte meting)

**Wat er verandert.**
- `bronnen_vinden` neemt per deelvraag de gebeurtenissen van haar gekoppelde stappen (`Stap.gebeurtenis`) als
  vertrekpunt van de zoekvragen a–d. Nu is dat de ene `dossier.gebeurtenis` van het werkgebied.
- De terugval is in deze volgorde:
  1. de gebeurtenissen van de stappen van de deelvraag;
  2. `werkgebied.gebeurtenis`, zoals nu;
  3. zonder gebeurtenis, zoals nu.
- `pool(...)` wordt per gebeurtenis gebouwd en per werkgebied gecachet op de gebeurtenis. Twee deelvragen met dezelfde
  gebeurtenis delen zo de pool.

**Het veld `werkgebied.gebeurtenis` blijft.** De intake, *Vul het dossier aan* en de terugval gebruiken het. Zodra er
een happy scenario met stappen is, toont de werkplek de eerste stap als suggestie voor dat veld. Overschrijven gebeurt
niet stil. Het plan noemde een migratie; die is niet nodig (geen te behouden data), en een tweede bron voor hetzelfde
veld maken we niet.

**Het dossier voor Lex** (`werkgebied_context.py`) noemt per deelvraag haar gebeurtenissen (`S01.2 …`) en haar soort.
Zonder koppelingen is het dossier byte-gelijk. Dat bewaakt `tests/context/test_modelverzoeken.py`.

**De deelvragen-agent** stelt in zijn bestaande strikte stap ook de `soort` voor. Dat is een veld in het schema van het
voorstel. Het verzoek verandert, dus de opnames in `test_modelverzoeken.py` moeten opnieuw.

**Meting (licht, één run).**
- *Bronselectie:* de bronselectieset van Lex Bench (spoor Q, `docs/lex-bench/bronselectie/`), met master vóór 2c-3
  als nulpunt. De set heeft per casus één gebeurtenis. Voeg per casus een happy scenario met de gekoppelde stappen toe
  als vaste invoer. Daarmee meet je het effect van per deelvraag tegenover per werkgebied, en niet van het scenario
  zelf.
- *Deelvragen-agent:* de soort, op de deelvragenset van F3, één run.
- *Waar het staat:* `docs/architectuur/metingen/bronselectie-per-gebeurtenis-<datum>/`.
- *Het budget:* het plafond staat in de brief, zie *Tokenbudget acc*.

**Zo gebouwd (7 dec 2026), met drie afwijkingen.**
- *De gebeurtenissen komen in de invoer van de bronnenrun, niet uit een tweede leesronde.* De api zet ze per deelvraag
  in de werkgebieddata (`deelvragen[].gebeurtenissen`: stap, nr, gebeurtenis) en in de invoer
  (`bronnen_run_store._gebeurtenissen`, alleen als er een is). Zo is een nieuwe koppeling een nieuwe invoer en zoekt
  Lex opnieuw; las graph-qa de stappen zelf, dan bleef de oude uitkomst staan tot de selectie of het dossier
  veranderde. Er is dus geen nieuwe api-aanroep van de agent, en `agent_toegang` verandert niet.
- *De soort is een veld in het voorstel van de deelvragen-agent, maar die stap is niet strict.* Ze was het al niet (het
  schema begrenst aantal en lengte). De intake gebruikt dezelfde functie; die houdt haar verzoek byte-gelijk
  (`vraag_model` zonder soort, `vraag_model_met_soort` voor de agent), want de intake is van 2d.
- *De bronselectie vraagt niet naar de gebeurtenis van het werkgebied* als elke actieve deelvraag al een gebeurtenis
  uit een stap heeft. De methode `grondslag` (zoekvraag a op werkgebiedniveau) blijft op `werkgebied.gebeurtenis`.
- *Na de meting (8 dec 2026) staat de gebeurtenis van het werkgebied altijd achteraan* in plaats van alleen als
  terugval. De meting (`metingen/bronselectie-per-gebeurtenis-2026-12-08/`) zag de recall dalen van 18/24 naar 13/24:
  de gebeurtenis van een stap is een handeling, de grondslag zoekt met alle woorden samen, en de pool liep terug van 19
  naar 1 kandidaat. Nu levert een stap waarvan de pool leeg is precies de pool van het werkgebied, en bij gelijke stand
  telt de eerste gebeurtenis met een kandidaat (`Pools.vertrek`). De grondslag is niet ruimer gemaakt, want dat kan niet
  zonder ruis of een regel per geval. Hermeting na de uitrol (`metingen/bronselectie-per-gebeurtenis-2026-12-08-hermeting/`):
  recall 18/24 zonder én met koppeling, pool 21 → 20. 2c-3 is af.

**Klaar als.**
- Elke deelvraag van een testwerkgebied hangt aan een stap, of staat gemotiveerd erbuiten.
- De controle is leeg.
- De bronselectie is niet slechter dan het nulpunt; bij een daling meten we de oorzaak voordat iets landt.

## 3. Fase 2d: Lex stelt het scenario op vanuit het praktijkvoorbeeld (G10c, met meting)

**Stand (8 dec 2026): gebouwd, de meting volgt na de uitrol.** Afwijkingen van dit plan:
- de meetset (`eval/scenario_opzet.jsonl`) bestaat uit tien verzonnen praktijkvoorbeelden uit het belastingdomein met een
  referentie in eigen woorden, niet uit werkgebieden op acceptatie; de beoordeling is `eval/scenario_opzet_eval.py`;
- de feitentoets haalt naast het feit ook zijn munt- of procentteken en een voorzetsel dat erbij hoorde weg ("binnen zes
  weken" gaat helemaal), en een moment met een verzonnen feit gaat in zijn geheel;
- wat er bij een variant anders is, schrijft de jurist op het kaartje; het gaat als `tekst` van de intake-actie mee.
- na de meting van 8 dec 2026 (`metingen/scenario-opzet-2026-12-08/`): de feitentoets laat geen leeg haakjespaar staan,
  en een reeks gelijke stappen wordt één stap met het aantal ("(6 keer)") in plaats van bij `MAX_STAPPEN` afgekapt; in de
  eval bepaalt het onderwerp de plek van een stap (de eerste term als heel woord), en "op welk moment" telt als vraag naar
  het tijdstip.

**De intake krijgt een stap `scenario`** (besluit V1), na `praktijkvoorbeeld` en vóór `deelvragen`:
- `STAPPEN`, `KAARTSTAPPEN` en `MODEL_STAPPEN` in `werkgebied_intake.py`;
- `IntakeStap` en `IntakeActie.stap` in de api;
- de vraagkaart in de werkplek;
- de kruistest api ↔ graph-qa ↔ frontend dekt alle drie;
- `tests/routes/test_graafopbouw.py` verandert niet, want het blijft één node `werkgebied_intake`.

**De modelstap.** Eén strikte tool, `scenario_opzet`, langs `llm_stap.vraag_tool` en met een eigen `Rol`. Hij geeft:

```json
{"stappen": [{"gebeurtenis": "...", "moment": "...", "soort": "handeling|gebeurtenis|tijdsverloop"}],
 "rechtssubject": {"rol": "...", "naam": "..."},
 "vragen": ["..."]}
```

Alleen dat. De toestanden en de rechtsgevolgen vult Lex nog niet (G10e, fase 5).

**Wat de code toetst.** Een geval dat niet verzonnen mag zijn, controleert de code, niet het model:
- Elk feit in een stap moet in het praktijkvoorbeeld staan: een datum, een bedrag, een termijn of een getal. Dat is
  dezelfde vorm als de toets op beweringen.
- Een feit dat er niet in staat, haalt de code uit de stap en wordt een vraag ("Wanneer …?").
- Een reeks gelijke stappen vat de code samen tot één stap met het aantal; een stap zonder gebeurtenis, of daarna nog meer
  dan `MAX_STAPPEN`, weigert de code.
- De naam van het rechtssubject is altijd verzonnen en herkenbaar als voorbeeld, zoals de skill vraagt.

**Op de kaart.**
- De stappen in volgorde, te bewerken met `VolgordeInvoer` (uit 2b).
- De vragen van Lex erboven.
- *Overnemen*, *Aanpassen* en *Sla over*. Wie overslaat, doet eerst de deelvragen; de controle van 1e meldt het
  later.

**De deelvragen-stap** krijgt de stappen als invoer als ze er zijn. Het model stelt dan deelvragen voor met per
deelvraag de stappen waaraan ze hangt (`stappen: [index]`). Die worden bij *Aanmaken* koppelingen (2c-1). Dit
verandert het verzoek van de deelvragen-stap, dus het wordt gemeten.

**Aanmaken.**
- Het werkgebied wordt aangemaakt zoals nu.
- Daarna maakt de code het happy scenario aan (`POST …/scenarios`, herkomst `lex`, status `concept`), en dan de
  koppelingen.
- Het is idempotent op het intake-id: bij een herhaling komt er geen tweede scenario.
- Mislukt het scenario, dan zegt de samenvatting dat. Het werkgebied blijft staan, het scenario is één klik op *Vraag
  Lex*.

**Vul het dossier aan.**
- De stap `scenario` geldt ook voor een bestaand werkgebied zonder happy scenario.
- Een tweede praktijkvoorbeeld (G7) levert een variant op. Lex vraagt dan wat er anders gaat
  (`ScenarioInhoud.afwijking`) en verzint geen variant.
- Een scenario dat al bestaat, wordt een nieuwe revisie, met een samenvatting die de oude en de nieuwe versie naast
  elkaar zet. Dat is hetzelfde patroon als bij de dossiervelden.

**Routering.**
- Binnen een werkgebied gaat "stel het juridisch scenario op …" via een route in code naar deze taak: dezelfde stap van
  *Vul het dossier aan*, zonder model voor de route.
- Buiten een werkgebied blijft het de centrale agent, met de methode uit de skill: tekst in het gesprek, geen object.
- De rij `methode-wa-scenario` in de twee routeringssets krijgt de nieuwe verwachting. De rij in de werkgebiedcontext
  komt erbij.

**Methodetekst.**
- De rol van de intake krijgt een methodesectie met de kern van `references/juridisch-scenario.md` (1c), tussen
  markers.
- Dat is een wijziging tussen de markers, dus `methode_versie` gaat naar 3.1, met deze meting als bewijs (ADR-010,
  P19).
- `genereer_jas_klassen.py` en `genereer_methodepakket.py` opnieuw draaien.

**Meting.**
- *De set:* een gerichte set van ongeveer tien praktijkvoorbeelden. Neem ze uit bestaande werkgebieden op acceptatie
  (Termijnen en uitstel van betaling) en uit de evals van de skill. Als referentie dient het scenario van een jurist,
  dat vooraf vastligt in `tools/graph-qa/eval/scenario_opzet.jsonl`.
- *Eén run* (*Meten licht houden*).
- *De oordelen:*
  - de volgorde is chronologisch;
  - een gebeurtenis staat in de term van de wet;
  - er is geen verzonnen feit (0 toegestaan; de code moet het afvangen);
  - een ontbrekend feit wordt een vraag.
- *Ook gemeten:* de deelvragen-stap met stappen als invoer, tegen de vorige stand.
- *Waar het staat:* `docs/architectuur/metingen/scenario-opzet-<datum>/`.

**Klaar als.**
- Een nieuwe intake op acceptatie levert een werkgebied met een happy scenario in concept en deelvragen die aan de
  stappen hangen.
- Een verzonnen feit is in de meting nul keer doorgekomen.

## 4. Fase 2e: aanvullen en naspelen, zonder Lex (G10e; geen meting)

**3c, de signalen.** Ze komen uit een deterministische functie op het scenario, `scenario_controle.signalen(werkgebied,
scenario)`, en worden getoond op de pagina en in de lijst. Er zijn drie soorten:
1. **Begrip zonder stap.** Een begrip in het werkgebied waarvan een dragende passage een markering van klasse
   *rechtsbetrekking* of *rechtsfeit* is, maar dat in geen stap voorkomt. Een stap noemt het in een rechtsfeit, een
   toestand of een rechtsgevolg. De vraag aan de jurist: "Hoort hier een stap bij, of een variant?"
2. **Vervangen begrip.** Een stap verwijst naar een begrip dat vervangen is. Het signaal noemt de opvolger.
3. **Rechtsfeit zonder bron.** Een stap met een rechtsfeit, maar zonder bron (`Stap.bronnen` leeg, en geen bron op de
   markering).

Bij elk signaal beslist de jurist: aanpassen, of *hoort er niet in* met een reden. Dat besluit staat in een eigen tabel,
`scenario_signaalbesluiten` (scenario, sleutel van het signaal, reden, door, wanneer). Een signaal met een besluit
verdwijnt, tot de sleutel verandert. De sleutel is soort plus het id van het begrip of de stap. Lex vult niets stil aan.

**4a, naspelen.**
- **De opslag.** Een tabel `scenario_naspelingen`: id, scenario, de revisie van het scenario, door, begonnen en
  afgerond. Daarnaast per stap een oordeel (`klopt`, `klopt_niet` of `onduidelijk`) met een reden.
- **De pagina.** Een modus *naspelen* op de scenariopagina. Per stap staan de toestand vóór, het rechtsfeit, de
  rechtsgevolgen en de toestand na. Daarnaast de geaccordeerde begrippen en regels van die stap:
  - via de verwijzingen in de stap;
  - via de markeringen van haar bronnen;
  - regels via hun dragers;
  - per item met de status.
- **Klopt niet.** Een `klopt_niet` maakt een open punt (G1, #2167) aan de stap. De `Aanhaking` krijgt daarvoor
  `stap`, en het open punt noemt scenario en stap. Een `onduidelijk` zonder reden kan niet.
- **Afgerond.** Een naspeling is afgerond als elke stap een oordeel heeft. Het scenario toont "nagespeeld op revisie N
  (datum): n klopt, m klopt niet".
- **Opnieuw naspelen.** Wijzigt het scenario daarna, dan toont het signaal *opnieuw naspelen*.
- **Geen rekenen.** De afleidingsregels rekenen hier niet zelf; dat komt met G16 stap 2 (fase 5).

**V3, gevalideerd.** De status *gevalideerd* op een begrip is G6 (fase 3). 2e legt alleen vast welke begrippen in een
naspeling voorkwamen waarin alle stappen klopten (`naspeling.begrippen`). G6 leest dat daarna, en dit plan zet die
status nog niet.

**De controles van M02 §3.6.1** komen in `scenario_controle.controle`:
- elke stap met een rechtsfeit heeft een bron;
- elke rechtsbetrekking in een toestand heeft een bron;
- elk rechtsfeit heeft een rechtsgevolg.

Ze staan in de lijst van 2c-1, zodat de toets van G5 (fase 3) ze alleen hoeft op te nemen.

**Het rapport** krijgt per scenario de laatste naspeling en de open signalen.

**Tests.**
- api: signalen, besluiten, een naspeling met een open punt, opnieuw naspelen na een revisie, en de rechtentabel.
- werkplek: vitest op de modus naspelen, een browserscenario dat een naspeling van begin tot eind doorloopt, en axe.

**Klaar als.** De jurist kan op acceptatie een scenario van Termijnen naspelen met de geaccordeerde begrippen. Een
"klopt niet" staat daarna in de lijst open punten, met scenario en stap.

## 5. Keuzes die dit plan maakt (geen open vragen)

- **K1.** De koppeling stap ↔ deelvraag gebruikt de bestaande koppeltabel, met de soort `stap`. Er komt geen eigen
  tabel.
- **K2.** `werkgebied.gebeurtenis` blijft als terugval en als veld van de intake, en wordt niet weggemigreerd.
- **K3.** In 2d zet Lex alleen de stappen (gebeurtenis, moment, soort) en het rechtssubject. Toestanden en
  rechtsgevolgen komen pas in fase 5.
- **K4.** Een naspeling hoort bij één revisie. Na een wijziging is ze een historisch feit met het signaal *opnieuw
  naspelen*, en wordt ze niet ongeldig gemaakt.
- **K5.** Een deelvraag van de soort `begrippenkader` hoeft geen gebeurtenis te hebben.

Wie het anders wil, zegt het vóór de bundel van dat deel. Elke keuze zit op één plek in de code.

## 6. Risico's

- **Bronselectie.** Zoeken per gebeurtenis kan de bronselectie slechter maken: een smalle gebeurtenis vindt minder dan
  de brede van het werkgebied. Daarom eerst de meting van 2c-3 en de terugval naar het werkgebied, en geen land zonder
  nulpunt.
- **Verzonnen feiten in 2d.** De toets op feiten vangt getallen en datums, maar geen verzonnen handeling ("de
  ontvanger belt"). De meting telt die apart. Komen ze voor, dan wordt een gebeurtenis zonder steun in het voorbeeld
  een vraag. Dat is een woordtoets, zoals `toelichting_zonder_steun`.
- **De intake wordt langer.** Er komt één kaart bij. *Sla over* houdt de korte weg open.
- **Volgorde.** 2c-2 en 2e raken dezelfde pagina; zie §1.
