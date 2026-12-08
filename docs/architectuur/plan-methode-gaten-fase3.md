# Bouwplan fase 3: herleiden en toetsen

Dit is de uitwerking van [`plan-methode-gaten.md`](plan-methode-gaten.md), §4 fase 3. Fase 3 bestaat uit drie delen:

- **3a: G6.** De begripskenmerken die de methode noemt: het percentage, *kenmerk van*, de interpretatiebronnen en de
  status *gevalideerd* (besluit V3).
- **3b: G4.** Het traceerbaarheidsoverzicht. Elk resultaat is herleid tot de primaire bron, met het scenario als ingang.
- **3c: G5.** De methodecontroles als één toets per werkgebied, langs de aspecten van de kwaliteitsrubriek.

Er is geen meting nodig. Alles is deterministisch, in de api en de werkplek, en de methodetekst tussen de markers
verandert niet. Een begrippen-agent die de nieuwe velden vult, valt buiten dit plan (zie §6).

Het plan bouwt op wat fase 1 en 2 hebben opgeleverd:

- de lijst open punten met aanhakingen, waaronder `stap` (#2167, #2176);
- het scenario met stappen, de koppeling tussen stap en deelvraag, `scenario_controle.controle` en `signalen` (2c–2e);
- de naspeling met `begrippen` (de geaccordeerde begrippen uit een naspeling waarin elke stap klopte, V3);
- de validatiegevallen met csv-export (G16 stap 1).

## 1. Klaar als

Het analysedossier zegt per aspect van de rubriek wat af is, en elk resultaat is in één overzicht tot een bron te
herleiden. Daarnaast draagt een begrip de kenmerken die de methode noemt en kan het gevalideerd worden.

## 2. Volgorde en afhankelijkheden

```
3a api + begripskaart  ───────────────┐
3b api herleiding + tabs op het dossier ┴── 3c api toets + tab Toets + rapport
```

- **3a en 3b kunnen naast elkaar.** 3a raakt `begrip_contracts.py`, `begrip_store.py`, `begrip_projectie.py`,
  `db.py` (begrippen) en `BegripKenmerken.tsx`. 3b raakt een nieuwe module, de routes van het werkgebied en
  `DetailPaginas.tsx` (het dossier). Ze delen geen bestanden; alleen `db.py` en `api.ts` raken ze allebei, op
  verschillende plekken.
- **3c komt na 3b.** De toets leest de herleiding voor zijn bronnenkant en zet een tweede tab op het dossier, in de
  tabs die 3b invoert. Na 3a komen ook de nieuwe begripskenmerken in de toets.
- **Elk deel krijgt een eigen PR.** De drie gaan samen in één bundel (`alles-samen-N`) en één uitrol naar acceptatie.

## 3. Deel 3a: begripskenmerken (G6; geen meting)

**Het contract** (`api/app/begrip_contracts.py`):

- **`percentage` in `WaardeSoort`.** Het `Waardebereik` kent dan `min` en `max` tussen 0 en 100, met optionele
  decimalen. `regel_store.past_in` krijgt de soort erbij, zodat een voorbeeld met 120% buiten het bereik valt.
- **`kenmerk_van`**, optioneel op `BegripInhoud`: de id van een ander begrip in hetzelfde werkgebied, of van een generiek
  begrip (ADR-006). Kiest de jurist niets, dan stelt de kaart een begrip voor uit de markeringrelatie *is kenmerk van*
  (`jas_relaties`): het begrip dat de markering aan de andere kant draagt. Het voorstel neemt de jurist over of wijst
  hij af. Er wordt niets stil gevuld. Een begrip dat kenmerk van zichzelf is, of een kring, weigert de api.
- **`interpretatiebronnen`**, een lijst op `BegripInhoud`. Elk item heeft:
  - `soort`: `wetsgeschiedenis`, `jurisprudentie`, `beleid` of `literatuur`;
  - `vindplaats`: vrije tekst met een vorm per soort (een Kamerstuknummer, een ECLI of een document-id uit
    `/v1/documenten`). De api toetst alleen de vorm, niet of de vindplaats bestaat;
  - `duiding`: kort, in eigen woorden;
  - bij jurisprudentie verder `instantie` en `onherroepelijk` (ja, nee of onbekend, M02 §3.5.4).

  Een ECLI moet de vorm `ECLI:NL:…` hebben. Een duiding mag niet langer zijn dan een vaste grens, zodat er geen
  overgenomen tekst in komt (brongetrouwheid: citeren gebeurt bij de markering, niet hier).

**De status *gevalideerd* (V3):**

- **Een stempel, geen nieuwe statuswaarde.** `BegripStatus` blijft concept, geaccordeerd of vervangen. Een
  geaccordeerd begrip krijgt een veld `validatie`, dat leeg is of `door`, `wanneer` en `waarmee` bevat. De werkplek,
  het rapport en de export tonen een begrip met een validatie als *gevalideerd*.
- **Waarom geen eigen statuswaarde.** In de api, graph-qa en de werkplek vergelijken ruim honderd plekken op
  `status == "geaccordeerd"`, waaronder de projectie naar de graaf. Een nieuwe waarde zou elk van die plekken een
  gevalideerd begrip laten missen. Een stempel op het geaccordeerde begrip houdt ze allemaal goed, en V3 blijft
  zichtbaar als eigen stand.
- **`Validatie(Revisie)`.** Een nieuwe handeling naast `Accordering`. `waarmee` is een van twee:
  - `naspeling` met de id van een afgeronde naspeling waarin elke stap klopte en waarvan `begrippen` dit begrip noemt;
  - `review` met de discipline van de beoordelaar en een korte toelichting.
- **Valideren gaat met de hand.** De begripskaart toont "kan gevalideerd worden: nagespeeld in scenario X (datum)"
  zodra een naspeling het begrip noemt. Lex en de code valideren niets vanzelf.
- **Een nieuwe revisie wist de validatie**, net als de accordering. De historie neemt het valideren op als revisie, en
  het staat ook in de audit.

**De opslag.** De nieuwe velden van de inhoud landen in de JSON-inhoud van de begriprevisie, zoals de andere velden. De
validatie staat naast de accordering op het begrip, met een additieve kolom via `reconcile_schema`. Er komt geen nieuwe
tabel.

**De projectie (NL-SBB, ADR-003)** krijgt vier toevoegingen:

- een interpretatiebron met een ECLI of een Kamerstuk wordt een extra `dct:source`, naast die per bronnode;
- `kenmerk_van` wordt `skos:related`, met een eigen subproperty in `wa-vocabulaire.ttl` (`wa:isKenmerkVan`);
- `percentage` wordt een waarde van het waardebereik in het vocabulaire;
- de validatie wordt een eigen triple (`wa:gevalideerdOp`, `wa:gevalideerdMet`) naast `wa:status geaccordeerd`.

Bij die wijziging aan het vocabulaire horen ook de ontologie-docs (`genereer_ontologie_docs.py`), een versiesprong en een
regel in de CHANGELOG.

**De export** (json, csv en ttl via `begrippen.get_export`) neemt de nieuwe velden mee. In de csv staan de
interpretatiebronnen in één kolom, als lijst.

**De werkplek.** De begripskaart en de begrippenlijst krijgen het volgende:

- `BegripKenmerken.tsx` krijgt *Kenmerk van* (een keuzelijst met het voorstel uit de relatie) en *Interpretatiebronnen*
  (een lijst met toevoegen en verwijderen). De kaart gebruikt de generieke componenten `Lijst` en `StatusLabel`; er komt
  geen nieuwe eigen weergave.
- De knop *Valideren* verschijnt bij een geaccordeerd begrip. Hij toont de keuze naspeling of review; de naspeling
  staat al geselecteerd als die er is.
- Een begrip met validatie toont het label *gevalideerd* (een eigen toon in `StatusLabel`), en de begrippenlijst kan
  erop filteren.

**Het rapport.** De begripskaart in bijlage A noemt *kenmerk van*, de interpretatiebronnen en de validatie. Het schema
van het rapport gaat van v3 naar v4. Dat doet alleen 3a; 3c voegt daarna een paragraaf toe binnen v4.

**Tests:**

- api: het contract (de vorm van ECLI en Kamerstuk, geen kring bij *kenmerk van*), valideren (zonder accorderen
  geweigerd, via naspeling alleen met een geldige naspeling), een revisie wist de validatie, een gevalideerd begrip
  blijft in de projectie en in de inventaris, de projectie (`dct:source`, `wa:isKenmerkVan`, de validatie), de export,
  de rechtentabel en het rapportschema;
- werkplek: vitest op de kaart, het laagcontract van `api.ts`, een browserscenario *valideren na naspelen* en axe;
- ontologie: `genereer_ontologie_docs.py --check`.

**Klaar als.** Een begrip uit Termijnen heeft op acceptatie een interpretatiebron met ECLI. Het is kenmerk van een ander
begrip, is gevalideerd na een naspeling, en staat zo in het rapport en in de Turtle-export.

## 4. Deel 3b: het traceerbaarheidsoverzicht (G4; geen meting)

**De afleiding.** Er komt een nieuwe module `api/app/werkgebied_herleiding.py` met `herleiding(werkgebied_id) -> Herleiding`.
Er komt geen opgeslagen object: de module leest wat er is. Per resultaat geeft ze één rij met de bronketen:

| resultaat | keten |
|---|---|
| begrip | koppelingen (`begrip_koppelingen`, rol) → markering → bronnode (`annotatie_v2_store.bronreferentie`, jci-uri) |
| regel | dragers (`regel_dragers`, rol, geval) → markering → bronnode |
| open punt | aanhakingen (`hangt_aan`) → hun eigen keten; plus de grondslag van de gekozen lezing |
| scenariostap | rechtsfeit (`markering_id`, `begrip_id`), `bronnen` (bronselectie of markering), de verwijzingen in de toestanden → markering of begrip → bronnode |

Per rij geeft de module verder:

- de stand van het resultaat;
- de rol van elke bron in de bronselectie (*analyseren* of *context*, uit de bronselectie van het werkgebied);
- een vlag `zonder_bron` als de keten nergens bij een bronnode eindigt;
- het gat `rust_op_contextbron` als alleen een contextbron het resultaat draagt. Dat is dezelfde regel als in
  `regel_store.regel_gaten`, en de module leest die functie in plaats van hem na te bouwen.

**Batches.** De bronreferenties gaan in één batch (`annotatie_v2_store.bronreferenties(conn, paren)`), niet per rij. Zo
blijft een werkgebied met honderden koppelingen één handvol queries.

**Het scenario als ingang.** `Herleiding` heeft twee weergaven op dezelfde rijen:

- **per soort resultaat**: begrippen, regels, open punten;
- **per scenario**: stap → begrippen en regels van die stap → markering → bron.

Voor de tweede weergave hergebruikt de module de selectie die de naspeelmodus al maakt: de begrippen en regels van een
stap via de verwijzingen, de markeringen van de bronnen en de dragers. Die selectie gaat daarvoor naar één functie in
`scenario_naspelen`, die beide gebruiken.

**De route.** `GET /v1/werkgebieden/{id}/herleiding?ingang=soort|scenario&formaat=json|csv`. De csv heeft één regel per
schakel: resultaat, soort, schakel, element-id, jci-uri, artikel, lid, rol in de bronselectie en stand. De rechten zijn
dezelfde als bij lezen van het werkgebied.

**De werkplek.**

- **Tabs op het dossier.** Het artefact *Analysedossier* krijgt tabs, met hetzelfde patroon als `Begrippenkader`
  (`TabLinks`, en `artefactPad(..., {deel})` met `deel` verbreed naar `overzicht | herleiding | toets`). Het bestaande
  dossier wordt de tab *Overzicht*.
- **De tab *Herleiding*.** Een `Lijst` met een keuze tussen ingang soort en ingang scenario. Een rij zonder bron staat
  bovenaan met een `StatusLabel` *zonder bron*. Een rij klapt open tot de keten, en elke schakel linkt naar zijn pagina
  (begrip, regel, open punt, stap of de wettekst bij de bronnode). Daarnaast is er een knop *Exporteer als csv*.
- **Wat de tab niet doet.** Hij start Lex niet. *Vraag Lex* per rij is een suggestie in het gesprek, zoals elders op een
  artefact.
- **`api.ts`.** De functie `herleiding(id, ingang)`, met het laagcontract.

**Het rapport.** Er komt geen nieuw hoofdstuk. Het bronnenregister (bijlage) noemt al de bronnen; de herleiding is een
werkweergave en een csv. 3c neemt het aantal rijen zonder bron op in de verantwoording.

**Tests:**

- api: de afleiding per soort, de ingang scenario, `zonder_bron` bovenaan, `rust_op_contextbron`, het aantal queries
  (geen N+1), de csv, de rechtentabel en het routecontract (`tests/poort/routeboek.py`);
- een vormtest in `tests/poort/` die bewaakt dat elke soort `Aanhaking` een keten in de herleiding heeft. Komt er een
  soort bij, dan wordt de test rood;
- werkplek: vitest op de tab, het laagcontract, een browserscenario (van het dossier via *Herleiding* naar een bronnode)
  en axe.

**Klaar als.** Op acceptatie toont het dossier van Termijnen elk begrip, elke regel, elk open punt en elke stap met hun
bron. Een resultaat zonder bron staat bovenaan, en de csv opent in een spreadsheet.

## 5. Deel 3c: de werkgebiedtoets (G5; geen meting)

**De module.** Er komt een nieuwe module `api/app/werkgebied_toets.py` met `toets(werkgebied_id) -> Toets`. Ze bouwt
alleen uit bestaande functies en voegt geen nieuwe regels toe die al ergens anders staan. Per aspect van de
kwaliteitsrubriek (`references/kwaliteit.md`) geeft ze een oordeel: `voldoende`, `tekort`, `niet_beoordeelbaar` of
`niet_van_toepassing`. Bij elk oordeel staan de onderliggende items, met een link naar het object.

| aspect | wat de code toetst | bron in de code |
|---|---|---|
| Bronintegriteit | elk resultaat eindigt bij een bronnode; versie van de snapshot actueel | `werkgebied_herleiding` (`zonder_bron`), `begrip_onderhoud_store` (herbeoordeling) |
| Grammatica | niet door de code | `niet_beoordeelbaar` |
| JAS | elke bron om te analyseren is geannoteerd en beoordeeld | `annotatie_v2_store.dekking` |
| Samenhang | de diagrammen van de bepalingen sluiten, of de gaten zijn besloten | `diagram.sluitendheid` per bepaling |
| Interpretatie | elk open punt heeft een besluit; een gekozen lezing heeft een grondslag | `open_punt_store.samenvatting`, `status_van` |
| Dekking | elke deelvraag heeft een bron; geen deelvraag zonder stap en geen stap zonder deelvraag | `bronselectie._beoordelen_redenen`, `scenario_controle.controle` |
| Begrippen | begrip zonder voorbeeld, variabele zonder kenmerk, waardebereik onbekend, begrip zonder bron om te analyseren | `begrip_store.eenduidigheid`, herleiding (`rust_op_contextbron`) |
| Afleidingsregels | regel zonder beoordeeld voorbeeld, regel met gaten, voorbeeld buiten het waardebereik | `regel_store.poort`, `regel_gaten`, `_waarden_buiten_bereik` |
| Praktijkvoorbeelden | een happy scenario; elk rechtsfeit met bron en gevolg; een afgeronde naspeling op de laatste revisie; open signalen | `scenario_controle.controle` (incl. `onderbouwing`), `signalen` |
| Reviewbaarheid | open punten van soort ontbrekend uitvoeringsbeleid met een geadresseerde; besluiten met wie en wanneer | `open_punt_store.lijst` |

**Hoe de oordelen tot stand komen:**

- **`niet_van_toepassing`.** Een aspect zonder objecten in het werkgebied, bijvoorbeeld *Afleidingsregels* als er geen
  regels zijn.
- **Een voorbeeld is een signaal (V2).** "Minstens één voorbeeld" levert `tekort` op het aspect *Begrippen*, maar
  blokkeert geen accordering.
- **Wat een model nodig zou hebben, oordeelt de code niet.** Is een interpretatie goed onderbouwd, is de grammatica
  juist? Zo'n aspect is `niet_beoordeelbaar` met de zin "beoordeelt de jurist", ook als de code een deel wel kan toetsen.
  In dat geval staat het deel van de code als items eronder.
- **Gevalideerd.** Na 3a telt de toets bij *Begrippen* ook hoeveel geaccordeerde begrippen gevalideerd zijn. Dat is
  informatie, geen tekort.

**Snelheid.** De toets leest per werkgebied en roept niets per object opnieuw aan dat ook in batch kan. Het diagram per
bepaling is het duurste deel en gaat in één ronde over de bepalingen van de bronselectie. Duurt de toets op Termijnen
langer dan een paar seconden, dan cachen we hem op de revisie van het werkgebied. Synchroon rdflib in de api is een
bekende valkuil (*Api blokkeert event loop*), dus de toets draait in een thread als hij de graaf raakt.

**De route.** `GET /v1/werkgebieden/{id}/toets`, met de leesrechten van het werkgebied.

**De werkplek.** De tab *Toets* op het analysedossier is een lijst van de tien aspecten. Elk aspect heeft:

- een `StatusLabel` met het oordeel;
- een korte zin;
- de items, opengeklapt bij een tekort, met een link naar het object.

Bovenaan staat een samenvatting: "7 voldoende, 2 tekort, 1 door de jurist". De tab start Lex niet.

**Het rapport.** De bijlage *Verantwoording* krijgt een paragraaf *Toets* met het oordeel per aspect en het aantal items.
Het schema blijft v4 (zie 3a); komt 3c los van 3a uit, dan gaat het naar v4 in 3c.

**Tests:**

- api: elk aspect met een voldoende en een tekort, `niet_van_toepassing` zonder objecten, een voorbeeld als signaal en
  niet als poort, de rechtentabel, het routecontract en het rapportschema;
- een vormtest die bewaakt dat de tien aspecten van `kwaliteit.md` en die van de toets dezelfde zijn. Verandert de
  rubriek, dan wordt de test rood;
- werkplek: vitest, het laagcontract, een browserscenario en axe.

**Klaar als.** Het dossier van Termijnen zegt op acceptatie per aspect wat af is. Een "klopt niet" uit een naspeling staat
als tekort onder *Praktijkvoorbeelden* en als open punt onder *Interpretatie*.

## 6. Keuzes die dit plan maakt

- **K1.** *Gevalideerd* is een stempel (`validatie`) op een geaccordeerd begrip, geen nieuwe waarde van
  `BegripStatus`; de gebruiker ziet het als eigen status. Een revisie wist de stempel, zoals de accordering. Dit leest
  besluit V3 ("een eigen status") zo om de ruim honderd plekken die op geaccordeerd filteren niet te breken; wie een
  echte statuswaarde wil, zegt het vóór de bundel van 3a.
- **K2.** Valideren gaat met de hand, ook als een naspeling het voorstelt.
- **K3.** *Kenmerk van* is een veld op het begrip en geen nieuw begriprelatietype. De relatie *is kenmerk van* tussen
  markeringen levert alleen het voorstel.
- **K4.** De herleiding en de toets worden afgeleid en niet opgeslagen. Een cache op revisie is toegestaan, een tabel
  niet.
- **K5.** De toets volgt de tien aspecten van de rubriek in de skill; de test bewaakt dat.
- **K6.** De begrippen-agent vult de nieuwe velden nog niet. Dat is een modelstap met een eigen lichte meting, en hoort
  bij G12 (fase 5): interpretatiebronnen zoeken in wetsgeschiedenis en rechtspraak.

Wie een keuze anders wil, zegt het vóór de bundel van dat deel. Elke keuze zit op één plek in de code.

## 7. Risico's

- **De toets wordt traag.** De diagrammen per bepaling zijn het duurste deel. Zie de maatregel bij 3c: batch, thread,
  eventueel een cache. *Gemeten 8 dec 2026* (`api/tests/test_toets_prestatie.py`, seed van Termijnen-formaat ×1 en ×2,
  sqlite): de toets 89 queries bij ×1 én ×2, 0,16 en 0,24 s; de herleiding 10 queries, 0,03 en 0,04 s; de graaf twee
  keer gelezen, ook bij ×2. Eén lezing groeide mee (de genaspeelde revisie per scenario, 91 → 95 queries) en is nu een
  batch. **Geen cache nodig.** De test bewaakt het: hoogstens 2 queries extra bij ×2 en ruim onder 5 s.
- **Schijnzekerheid.** Een groene toets zou kunnen lijken op "het dossier is goed". Daarom staan Grammatica en
  Interpretatie altijd als *door de jurist*, en de samenvatting zegt dat de toets alleen telt wat de code kan zien.
- **De rubriek verschuift.** De vormtest maakt een wijziging in `kwaliteit.md` zichtbaar in de toets.
- **Twee keer dezelfde regel.** Een controle die in de toets opnieuw wordt geschreven, gaat uit de pas lopen met het
  origineel. Daarom leest de toets alleen bestaande functies; ontbreekt er een, dan komt hij in de store van het object
  en niet in de toets.
