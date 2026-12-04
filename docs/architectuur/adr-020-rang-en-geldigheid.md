# ADR-020 — Rang en geldigheid in het bronmodel

Status: **aangenomen (eigenaar, 4 dec 2026: de richting en het voorstel bij alle keuzes R1–R8); F1–F6 en X4c gebouwd
(F4–X4c in PR #2125, #2126, #2130 en de PR van X4c; de meting na uitrol volgt)**. Datum: 2026-12-04.

Hoort bij: [plan kennis en retrieval](plan-kennis-retrieval.md) §3.1 (regels 3 en 4), §3.4 en §6 (X4b), met de
grondstof uit [de inventaris tijd en rang](inventaris-tijd-rang.md) (X4a). Hangt samen met
[ADR-008](adr-008-antwoordsjablonen.md) (het antwoord als sjabloon), [ADR-013](adr-013-connectors-en-externe-bronnen.md)
(bronnen naast de wet), [ADR-019](adr-019-documenten-uploaden.md) (documenten en de kennisbank, D4) en
[plan contenttoets-bronnen](plan-contenttoets-bronnen.md) (P1: *volgens beleid*).

Waarom een ADR: het bronmodel (`packages/bronmodel`) is gedeeld door api en graph-qa, en dit besluit verandert wat elk
antwoordblok mag dragen. X2b (de omgevingstool) en X4c (de peildatum over alle lagen) bouwen erop.

## Context

Het plan stelt twee regels voor het hele kennismodel (§3.1):

- **De normhiërarchie is hard.** Elk brontype heeft een rang. Een bron van lagere rang onderbouwt nooit wat een bron
  van hogere rang zegt, en dat wordt in code getoetst, niet alleen in de prompt.
- **Eén tijdsmodel.** Elke bron draagt wanneer ze geldt of gold, en één peildatum geldt voor alle lagen.

De inventaris (X4a) laat zien hoe ver de code daarvan af staat:

1. **De rang is nergens een veld.** Er is één binaire regel (wet tegenover de rest), als tekst op vijf plekken: het blok
   `BRONSOORTEN` in `agent/prompts.py`, `ConnectorBeschrijving.rol_in_antwoord`, de omhulsels `OMHULSEL` en
   `OMHULSEL_KENNISBANK` in `agent/tools/document_tools.py`, en twee lijsten in de werkplek (`frontend/lib/bronnen.ts`,
   de vaste tekst bij een extern blok in `Antwoord.tsx`). Eén regel is hard, in code: `NIET_ALS_WET` in
   `agent/sjablonen/vullen.py`, samen met de weigering van een `doc:`-id in `sjablonen/__init__.py`
   (`document_in_bron`, code `document_als_wettekst`). Een nieuwe bronsoort moet de regel in alle teksten opnieuw
   krijgen (G6 van het plan).
2. **Tijd heeft vijf vormen**: een toestand met begin en einde (wet), een tekststand tegenover de graaf (uitspraak,
   standpunt), een losse documentdatum (kamerstuk, bekendmaking), `geldig_tot` (kennisbank) en een uploaddatum (eigen
   document). Er is geen gedeeld veld.
3. **De peildatum bereikt de graaftools niet.** Hij staat in het werkgebied en in de beurtcontext, maar alleen
   `get_wettekst` en de rechtspraaktools hebben een argument `peildatum`, en ook dan alleen als het model hem meegeeft.
   `get_artikel`, `get_lid`, `get_context`, `search_wetgeving` en `follow_verwijzingen` geven altijd de toestand in de
   graaf.
4. **Een kennisbankstuk heeft een einde zonder begin.** Het heeft `geldig_tot` maar geen `geldig_vanaf`; `datum` is de
   datum van het stuk. Een stuk dat op de peildatum gold maar nu is ingetrokken, vindt `zoek` niet terug.

En drie kanttekeningen bij de tabel van §3.4:

5. **Een beleidsregel is geen eigen brontype.** Een beleidsregel of circulaire in de BWB is een gewone regeling
   (`wettekst`) met `bwb:soort` *beleidsregel* of *circulaire*. Rang 2 kan dus niet uit het brontype komen.
6. **`bekendmaking` ontbreekt in §3.4.** Een Staatsblad of Staatscourant is geen uitleg, maar de officiële publicatie
   van een tekst.
7. **`eu` heeft geen connector.** Het brontype en de id-vorm (CELEX, ELI) bestaan in `bronmodel/extern.py`; geen bron
   levert iets.

## Besluit

### 1. De rang is een eigenschap van de bron, in één tabel in het bronmodel

Een nieuwe module `bronmodel/rang.py` draagt de rang. Niets anders legt hem vast.

| Rang | Naam | Wat de bron mag dragen (beweringsoort) | Brontypen |
|---|---|---|---|
| 1 | norm | `recht`: wat de wet zegt | `wettekst`, `wettekst_live` (behalve beleid, zie hieronder); `eu` gereserveerd (R8) |
| 2 | gepubliceerd beleid | `toepassing`: hoe de uitvoering de norm toepast | `wettekst` en `wettekst_live` met `bwb:soort` *beleidsregel* of *circulaire* |
| 3 | uitleg | `uitleg`: hoe de norm wordt uitgelegd of tot stand kwam | `uitspraak`, `kamerstuk`, `bekendmaking` (R1) |
| 4 | intern beleid en standpunten | `volgens_beleid` (P1 van plan contenttoets-bronnen) | `standpunt`, `document` met scope `platform` (kennisbank) |
| 5 | context | `context`: nooit een vindplaats voor de norm | `document` met scope `gebruiker` of `werkgebied` |
| — | navigatie en afgeleid | niets als onderbouwing | annotaties, begrippen, regels, samenvattingen, contextzinnen |

De vorm in code:

- `Rang` is een `IntEnum` (1–5). Navigatie en afgeleide resultaten hebben **geen** rang: `rang()` geeft `None`, en
  `None` draagt niets.
- `rang(brontype, *, soort="", scope="") -> Rang | None` is de enige afleiding. `soort` is de `bwb:soort` van de
  regeling, `scope` die van een document. Beide komen uit de rij van de tool, nooit uit de tekst van het model.
- `DRAAGT: dict[Rang, frozenset[Beweringsoort]]` zegt per rang welke soort bewering hij mag onderbouwen. De regel is
  smal, zoals §3.4 hem bedoelt: een bron draagt alleen de soort van haar eigen rang. Rang 2 en 3 staan dus niet in een
  volgorde tegenover elkaar (een uitspraak kan beleid onjuist verklaren); tegen de norm wint niets, omdat alleen rang 1
  `recht` draagt.
- `BRONTYPEN` in `bronmodel/extern.py` blijft wat hij is: de **weergavevolgorde** van de werkplek. Hij wordt niet de
  rang (de inventaris laat zien dat de volgorde daar niet op lijkt: kamerstuk staat vóór standpunt, `eu` achter
  `standpunt`). Een test toetst dat elk brontype uit `BRONTYPEN` een regel in de rangtabel heeft.

### 2. De geldigheid is één type, met drie toestanden

`bronmodel/rang.py` (of een eigen `bronmodel/geldigheid.py`, een uitwerkingskeuze) draagt ook:

```python
class Geldigheid(BaseModel):
    aard: Literal["geldt", "niet_van_toepassing", "onbekend"]
    van: str = ""     # ISO-datum; leeg bij "onbekend" of een open begin
    tot: str = ""     # ISO-datum; leeg = loopt nog (of tot de volgende import, bij de graaf)
    stand: str = ""   # de datum van het stuk, als die er is (kamerstuk, bekendmaking, uitspraak, upload)
    herkomst: str = ""  # het veld waar van/tot vandaan komen ("geldigVanaf", "tekst_vanaf", "geldig_tot", …)

    def op(self, peildatum: str) -> Literal["ja", "nee", "onbekend"]: ...
```

- **`geldt`**: de bron heeft een begin (en misschien een einde) van gelding. `op()` vergelijkt met de peildatum.
- **`niet_van_toepassing`**: de bron geldt niet, ze verklaart of publiceert. Ze heeft alleen een `stand`. Zo "verloopt"
  een memorie van toelichting niet. `op()` geeft `ja` vanaf de `stand` (het stuk bestond toen), anders `nee`.
- **`onbekend`**: er is geen datum die iets over de gelding zegt. `op()` geeft `onbekend`, en het antwoord zegt het.

Per brontype, uit velden die er al zijn (inventaris §3.2):

| Brontype | `aard` | `van` | `tot` | `stand` |
|---|---|---|---|---|
| `wettekst` (graaf) | `geldt` | `geldigVanaf` van de toestand | `geldigTot`, leeg bij de lopende toestand | — |
| `wettekst_live` | `geldt` | `tekst_vanaf` | `tekst_tot` | — |
| `uitspraak` | `niet_van_toepassing` (R5) | — | — | uitspraakdatum; de tekststand van het artikel blijft ernaast staan |
| `kamerstuk`, `bekendmaking` | `niet_van_toepassing` | — | — | `datum` |
| `standpunt` | `geldt` (R4) | `vastgesteld` | uit `status` en de gebeurtenissen (intrekking, verval) | `datum` |
| `document`, kennisbank | `geldt` als `geldig_vanaf` er is, anders `onbekend` (R3) | `geldig_vanaf` (nieuw) | `geldig_tot`, anders `ingetrokken_op` | `datum` |
| `document`, eigen | `onbekend` | — | — | uploaddatum |
| `eu` | `onbekend` tot er een connector is | — | — | — |

De afleiding staat **per brontype in code** (een functie `geldigheid(brontype, rij)`), dus een tool of connector levert
alleen de rij zoals nu. Een afgeleide datum uit de tekst van een eigen document (een model dat "per 1 januari" leest) is
geen bron en komt er niet in.

### 3. Elk antwoordblok draagt rang en geldigheid, uit code

- `Extern` (`bronmodel/antwoord.py`) krijgt `rang: int` en `geldigheid: Geldigheid`. De bestaande velden `datum`,
  `tekst_vanaf`, `tekst_tot` en `status` blijven voor oudere berichten; `geldigheid` wordt eruit gevuld.
- `Bepaling` (in het blok `Wettekst`) krijgt dezelfde twee velden. Zo is een artikel uit de Leidraad in een wettekstblok
  zichtbaar rang 2, ook als het in hetzelfde blok staat als een wetsartikel (R2).
- Een `ToetsBron` van de contenttoets krijgt `rang`, zodat een oordeel *volgens beleid* te onderscheiden is van een
  oordeel over de wet.
- De velden worden **door de code** gevuld bij het vullen van het sjabloon (`sjablonen/vullen.py`), uit de rij die de
  tool teruggaf. Het model geeft ze nooit mee; een sjabloonschema dat ze aanbiedt is een fout.
- `frontend/lib/antwoord.ts` krijgt de velden met een drift-test tegen het bronmodel, zoals `frontend/lib/jas.ts` er een
  heeft tegen de api. `frontend/lib/bronnen.ts` krijgt de rangnamen uit dezelfde bron (R7).

### 4. De sjablonen weigeren een bron die de bewering niet mag dragen

Dit is de harde regel uit §3.1, en het vervangt de twee losse weigeringen van nu door één.

- Elk blok met vindplaatsen zegt welke **beweringsoort** het draagt:

  | Blok | Draagt |
  |---|---|
  | `wettekst`, `citaten`, `verwijzingen`, de `onderbouwing` van een sjabloon | `recht` (en `toepassing` voor een bepaling van rang 2, R2) |
  | `extern` en `stukken` | `toepassing`, `uitleg` of `volgens_beleid`, naar de rang van het stuk |
  | `ToetsBron` in de contenttoets | `recht`, of `volgens_beleid` bij een oordeel met beleid als bron |

- Bij het vullen bepaalt de code per vindplaats de rang (`rang()` uit het id en de rij) en toetst ze tegen `DRAAGT`.
  Past het niet, dan weigert het sjabloon met `Onvulbaar`, code **`rang_draagt_niet`**, met een tekst die het model
  zegt waar de bron wél hoort ("een kennisbankstuk onderbouwt geen wettekst; noem het in 'extern' als beleid, of in je
  eigen tekst"). Precies zoals `document_als_wettekst` nu (R6).
- `NIET_ALS_WET` wordt **afgeleid** in plaats van opgesomd: de tools waarvan het resultaat geen rang 1 heeft (de
  afgeleide tools: geen rang; de documenttools: rang 4 of 5). De set blijft bestaan als naam, omdat `vullen.py` hem op
  drie plekken gebruikt; zijn inhoud komt uit de tabel. `document_in_bron` gaat op in de algemene toets: een `doc:`-id
  is rang 4 of 5 en draagt geen `recht`.
- Wat de toets niet ziet, blijft tekst: een bewering in de eigen woorden van Lex (`toelichting`) heeft geen vindplaats
  en geen rang. Daar blijft de prompt de regel dragen, met de tekst uit de tabel (§5).

### 5. De teksten volgen de tabel

De vijf plekken uit de inventaris krijgen hun regel uit `bronmodel/rang.py`, of worden er met een test aan gehouden:

- `BRONSOORTEN` in de prompt noemt de rangen en wat ze dragen, gegenereerd uit de tabel of getoetst tegen een zin per
  rang (`tests/connectors/test_bronprompt.py` breidt uit). Een wijziging van die tekst verandert het gedrag van Lex en
  vraagt een meting (ADR-010).
- `ConnectorBeschrijving` krijgt geen eigen rangveld: zijn `brontype` bepaalt de rang. `rol_in_antwoord` en
  `status_regel` blijven vrije tekst, met een test dat ze niet tegen de rang ingaan (een connector van rang 3 die
  "onderbouwt de wet" zegt, is rood).
- `OMHULSEL` en `OMHULSEL_KENNISBANK` noemen de rang van het stuk uit de tabel.
- De werkplek toont de rangnaam bij een blok en leidt de tekst bij een extern blok af van de rang, niet van één vaste
  zin voor alles.

### 6. De peildatum: het contract, uitgevoerd in X4c

X4b legt vast hoe de peildatum bij een tool komt; X4c bouwt het per tool.

- **De code geeft de peildatum mee, niet het model.** De beurt draagt hem al (`werkgebied_peildatum` in de state, of een
  datum die de ankerstap uit de vraag haalt, X2a). De dispatch zet hem op elke tool die tijd kent, als het model hem niet
  zelf gaf. Een peildatum die het model wél meegeeft, wint alleen als hij uit de vraag komt; dat is een uitwerkingskeuze
  voor X4c.
- **Een graaftool filtert niet, ze labelt.** De graaf heeft één toestand (KR8). Een graaftool geeft haar rij met de
  `Geldigheid` van die toestand; valt de peildatum erbuiten, dan draagt het resultaat `op_peildatum: nee` en de
  aanwijzing naar wetgeving live (bestaat). Het antwoord zegt dat de graaf de tekst vanaf een datum toont.
- **Een bron die op de peildatum niet gold, komt terug met dat label**, niet weggefilterd. Weglaten is een stilte waar de
  jurist op vertrouwt.

### 7. De kennisbank krijgt een begin van gelding

De api krijgt een kolom `geldig_vanaf` op `documenten` (`String`, leeg = onbekend, zoals `geldig_tot`), in te vullen bij
opname door de beoordelaar. Met een peildatum vindt `zoek` ook een ingetrokken versie die toen gold, met dat label; zonder
peildatum blijft het zoals nu (alleen geldende stukken). Een eigen document krijgt geen geldigheid (inventaris §3.4).

### 8. Wat niet verandert

- **Geen nieuw brontype voor de beleidsregel.** Hij blijft `wettekst`; de rang komt uit `bwb:soort`. Een eigen brontype
  zou de identiteit splitsen (dezelfde `urn:bwb:`-IRI in twee typen) en de graaftools raken.
- **De graaf blijft één toestand** (KR8).
- **Annotaties, begrippen en regels** krijgen geen rang: ze zijn geen bron maar beoordeeld of voorgesteld werk. Ze rusten
  op een passage met haar eigen rang en toestand.
- **`BRONTYPEN`** blijft de weergavevolgorde (§1).

## Gevolgen

- Eén plek voor de normhiërarchie; een nieuwe bron krijgt haar rang door haar brontype, niet door vier teksten.
- De harde regel geldt voor elk blok, niet alleen voor de wettekst. Een kennisbankstuk dat een bewering over de wet
  draagt, wordt geweigerd zoals een `doc:`-id nu.
- Een weigering kost een modelronde. Dat is nu al zo bij `document_als_wettekst`; de meting moet laten zien hoe vaak het
  gebeurt (zie *Meten*).
- De velden `rang` en `geldigheid` komen in elk bewaard antwoord. Oudere berichten hebben ze niet; de werkplek toont dan
  geen rang (geen migratie nodig: er staat geen te behouden data op Azure).
- X2b kan zijn verbindingen per rang en geldigheid teruggeven, X3a het pad met de rang per schakel, X4c de peildatum op
  één manier.
- De prompttekst `BRONSOORTEN` verandert: dat vraagt een meting (ADR-010), in de lichte vorm (één run, gerichte set).

## Overwogen en afgewezen

- **De rang alleen in de prompt, uitgebreid tot vijf niveaus.** Zo is het nu, met twee niveaus; het model kan hem negeren,
  en elke bron moet de tekst opnieuw krijgen. Regel 3 van het plan vraagt een toets in code.
- **De rang als volgorde in `BRONTYPEN`.** Een volgorde is geen regel over wat een bron draagt, en `BRONTYPEN` is een
  weergavekeuze die om andere redenen verandert.
- **Een strikte totale ordening (lager draagt nooit iets van hoger).** Dan zou een uitspraak (3) nooit iets over beleid (2)
  mogen zeggen. §3.4 zegt uitdrukkelijk dat 2 en 3 geen strikte volgorde hebben; de regel is per beweringsoort.
- **Een eigen brontype `beleidsregel`.** Zie §8.
- **Filteren op de peildatum in de graaftools.** De graaf heeft één toestand; filteren levert een lege rij waar een
  label met een verwijzing naar wetgeving live meer zegt.

## Fasering

Elke fase is een eigen PR; de eerste drie veranderen het gedrag van Lex niet.

| Fase | Wat | Waar | Toets |
|---|---|---|---|
| F1 | `Rang`, `DRAAGT`, `rang()`, `Geldigheid`, `geldigheid()` | `packages/bronmodel` | een test per rang en per brontype; elk brontype uit `BRONTYPEN` heeft een rang |
| F2 | `rang` en `geldigheid` op `Extern`, `Bepaling`, `ToetsBron`, gevuld door de code | bronmodel, `sjablonen/vullen.py`, `frontend/lib/antwoord.ts` | drift-test frontend; golden sets ongewijzigd |
| F3 | `NIET_ALS_WET` en `document_in_bron` afgeleid uit de tabel | `agent/sjablonen/` | de bestaande weigeringen blijven precies gelijk |
| F4 | de toets `rang_draagt_niet` op alle blokken | `agent/sjablonen/` | een test per rang die geweigerd wordt; kruistests en golden sets groen |
| F5 | de teksten uit de tabel (prompt, omhulsels, werkplek) | graph-qa, frontend | meting (ADR-010), licht |
| F6 | `geldig_vanaf` op de kennisbank, zoeken met peildatum | api, `document_tools.py` | api-tests; de tijdvragen uit X0b |

*Stand (4 dec 2026):*

- **F1 gebouwd:** `bronmodel/rang.py` met `Rang`, `RANGNAAM`, `DRAAGT`, `rang()`, `Geldigheid` met `op()` en
  `geldigheid()`, plus `AFGELEID` (geen rang), `is_vindplaats` (context is nooit een vindplaats) en `brontype_van_id`.
  Een document zonder bekende scope is context (de laagste rang belooft niets). Tests:
  `api/tests/test_bronrang.py` (een per rang en per brontype, elk brontype uit `BRONTYPEN` en elke
  connector heeft een rang, `eu` zonder connector).
- **F2 gebouwd:** `rang` en `geldigheid` (optioneel, None bij een ouder bericht of als de code ze niet kent) op `Extern`
  en `Bepaling`, `rang` op `ToetsBron`; `frontend/lib/antwoord.ts` (`Rang`, `Geldigheid`, `MetRang`) met een drift-test
  tegen het bronmodel. Een `extern`-blok krijgt ze bij het vullen uit het brontype en het gelezen stuk
  (`sjablonen/extern.rang_velden`). **Afwijking van §3:** een graaftool geeft per bepaling niet de `bwb:soort` en de
  toestand van haar regeling, en die in het toolresultaat zetten verandert wat het model leest. Daarom vult
  `agent/regelingstand.py` ze in `finalize_node`, vlak voor het event `antwoord`, met één SPARQL-query per antwoord (een
  uur in de cache) voor de regelingen die het toont. Een fout of een onbekende regeling laat de velden leeg. F4 kan zo
  op de rang van een bepaling niet bij het vullen toetsen; daar hoort de soort in de rij (een meting) of deze query vóór
  het vullen.
- **F3 gebouwd:** `NIET_ALS_WET` (`sjablonen/vullen.py`) is de set tools waarvan het resultaat bij geen scope `recht`
  draagt, uit `RESULTAAT_BRONTYPE` (afgeleide tools: `AFGELEID`, documenttools: `document`) en de tabel.
  `document_in_bron` weigert een id dat volgens de tabel geen vindplaats kan zijn: uit het id alleen is een document
  context (rang 5), en context is nooit een vindplaats. Beide weigeren precies wat ze vóór F3 weigerden
  (`tools/graph-qa/tests/sjablonen/test_rang_weigeringen.py` legt de oude regel ernaast); de code blijft
  `document_als_wettekst`.
- **F4 gebouwd:** `sjablonen/rangtoets.py` toetst bij elk vullen, ná `document_in_bron`, elke aangewezen vindplaats
  tegen wat haar veld draagt (`VELDEN`): `onderbouwing` en de bepalingen van `antwoord_bepaling` dragen `recht` en
  `toepassing` (R2); `extern` en `stukken` alles behalve context; een bron van de contenttoets (`bevindingen[].bron`,
  `ontbreekt[].bron`) `recht`, `toepassing` of `volgens_beleid`. Toepassing staat erbij omdat de rij van een graaftool
  de `bwb:soort` niet draagt (zie F2): een bepaling van de Leidraad is bij het vullen niet van een wetsartikel te
  onderscheiden. De rang komt uit het id, en bij een document de scope uit de trace (een resultaat van een documenttool
  met de herkomst van de kennisbank is rang 4). Afgeleid werk (`urn:jas:…`, `urn:wa:…`) heeft geen rang en draagt
  niets. Een fout is `Onvulbaar` met code `rang_draagt_niet`, alle fouten in één weigering, met per bron waar ze wél
  hoort (bij een stuk naast de wet de bestaande aanwijzing: gelezen → `extern`, niet gelezen → de leestool). Een eigen
  document in de blokken houdt de code van F3. Wat nieuw geweigerd wordt: een uitspraak, Kamerstuk, publicatie of
  standpunt in de onderbouwing (eerder een zachte weigering die wegviel als er iets anders te tonen was), afgeleid werk
  in een blok, en een eigen document of uitleg als bron van een toetsoordeel. Tests:
  `tools/graph-qa/tests/sjablonen/test_rang_draagt_niet.py`; de meting telt de weigeringen via `geweigerd_reden`.
- **F5 gebouwd:** de tabel draagt ook wat elke rang draagt in woorden (`RANGREGEL`) en welke bronnen erin vallen zonder
  connectornaam (`RANGBRONNEN`), met `rangzin(r)` en `rangtekst()`. Daaruit komen: de regel `BRONSOORTEN` in
  `SYSTEM_PROMPT` (de normhiërarchie in één alinea vóór de bestaande zinnen, in het voorvoegsel; +~640 tekens), de
  omhulsels `OMHULSEL` (context) en `OMHULSEL_KENNISBANK` (intern beleid) en de werkplek: `frontend/lib/bronnen.ts`
  (`RANGNAAM`, `RANGREGEL`, `rangZin`, met een drift-test tegen `rang.py`) en `Antwoord.tsx`, dat de rangnaam als label
  toont bij een blok `extern` en de zin eronder uit de rang afleidt (een ouder bericht zonder rang houdt de vaste zin).
  In het wettekstblok staat een label alleen bij een bepaling die geen norm is (R2: de Leidraad zichtbaar als beleid);
  een gewoon wetsartikel krijgt er geen, want dat zegt het blok al. `rol_in_antwoord` van elke connector is getoetst
  tegen zijn rang (`tests/connectors/test_bronprompt.py`: een connector van rang 3 die "onderbouwt wat de wet zegt"
  is rood). Dit verandert het gedrag van Lex: de meting na uitrol (ADR-010, licht) staat onder *Meten*.
- **F6 gebouwd:** de kolom `documenten.geldig_vanaf` (leeg = onbekend, R3), bij opname en wijziging door de beoordelaar
  in te vullen (`POST /v1/admin/kennisbank?geldig_vanaf=`, `PATCH … {geldig_vanaf, wis_geldig_vanaf}`; een einde vóór
  het begin is 422), in de kennisbankvelden en op een zoektreffer, en in *Beheer › Kennisbank* als *Geldig vanaf*.
  Zoeken met `kennisbank` en `peildatum` (`GET /v1/documenten/zoek`, `GET /v1/kennisbank`) vindt ook een ingetrokken
  versie die toen gold (`documenten_store.toen_geldig`: ingetrokken ná de peildatum en niet buiten
  `geldig_vanaf`/`geldig_tot`; zonder begin telt ze mee met het label `onbekend`), en elk stuk draagt `op_peildatum`
  uit `geldigheid("document", …)`: een stuk dat toen niet gold komt terug met `nee`, niet weggefilterd. Zonder peildatum
  is alles zoals het was. In graph-qa geeft de poort (`DocumentReadApi.peildatum`) de peildatum van de beurt mee (voor
  F6 die van het werkgebied; X4c leidt hem af), een ingetrokken versie die de api zo noemt is te lezen (`LEESBAAR`), en
  een rij met `op_peildatum` `nee`/`onbekend` of `ingetrokken` krijgt de zin `PEILDATUM` in de toelichting. Een eigen
  document krijgt geen geldigheid.
- **X4c gebouwd (§6):** `agent/peildatum.py`. De peildatum van de beurt is die de vraag noemt (een datum na "op", "per",
  "peildatum", "geldend op"; twee verschillende of een kale datum telt niet), anders die van het werkgebied.
  `execute_tool` zet hem op elke tool met een argument `peildatum` in haar schema (uit de toollaag: `get_wettekst`,
  `zoek_regelingen`, `zoek_artikelen`, `zoek_uitspraken` bij een artikel). **Uitwerkingskeuze:** bij een aanroep van het
  model wint de peildatum van de beurt van een andere die het model meegaf (dus een datum van het model wint alleen als
  hij die uit de vraag is); zonder peildatum van de beurt blijft die van het model staan; code die zelf een peildatum
  meegeeft, houdt de hare. Een graaftool labelt (`label`): noemt haar resultaat een regeling waarvan de toestand in de
  graaf op de peildatum niet gold (`regelingstand.stand`, dezelfde query en cache als F2), dan krijgt het resultaat
  `peildatum: {datum, herkomst, op_peildatum: "nee", regelingen}` en een zin met de weg naar `get_wettekst`; niets wordt
  weggefilterd, en zonder afwijking is het resultaat byte-gelijk. Het antwoord zegt het uit code: `finalize_node` zet
  onder een sjabloon met zulke wettekst een `leemte` (`met_leemte`). De kennisbank krijgt dezelfde peildatum via de
  documentpoort (F6). Tests: `tools/graph-qa/tests/centrale_agent/test_peildatum_x4c.py`.
- **De volgende stap in het label (eindmeting spoor X §4, 4 dec 2026):** in BK-17 zei het label dat er op de peildatum een
  andere tekst gold, maar las Lex die niet (*geldt_op* gemist). Het label draagt nu de concrete aanroepen
  (`peildatum.lees_toen`): per regeling de artikelen die het resultaat noemt als `get_wettekst` met bwb_id, artikel en
  peildatum (zonder artikel `zoek_artikelen` op de peildatum), hoogstens drie, en de toelichting noemt de eerste letterlijk.
  Alleen als de wetgeving buiten de kennisgraaf in de beurt aanstaat; anders zegt het label dat alleen de huidige tekst er
  is. **Waarom niet in code ophalen:** dat is een aanroep bij overheid.nl in elke graaftool, ook als de vraag die tekst niet
  nodig heeft, en een heel artikel erbij past niet in de begroting van het graafresultaat. Een klaargezette aanroep kost niets
  tot hij gebruikt wordt, zoals `vervolg` en `openen`. Meting: gebundeld, door de sessie die de eindmeting deed.
- **De bron voor de tekst van toen doet mee (hermeting spoor X, BK-17):** `lees_toen` verscheen niet, omdat de bronkeuze
  van de beurt de vraag beperkte tot de genoemde rechtspraak ("uitspraken van de Hoge Raad"); wetgeving live, de
  Kamerstukken en het Staatsblad waren `niet_nodig`. Geen instelling (straat en register boden alle vijf aan) maar een gat
  in de bronkeuze: een peildatum in de vraag (`bronkeuze.vraagt_andere_tekst`) brengt nu wetgeving live erbij, en een
  aanwijzing van een connector (`aangewezen`, met "waarom … gewijzigd" voor de Kamerstukken) die connector; geen van beide
  beperkt.

Daarna X4c (de peildatum per tool, §6) en X2b (de omgevingstool).

## Meten

**Gemeten (4 dec 2026, `2160dab9`, licht):** [`metingen/adr020-2026-12-04/`](metingen/adr020-2026-12-04/README.md). BK-17,
BK-08 en E01: `rang_draagt_niet` 0 keer, 0 extra rondes, 509k tokens. De toets ging niet af en de prompt hield de regel:
de vervalregel hieronder is op deze set vervuld, dus volgens dit ADR volstaan F1–F3. F4 kost niets zolang hij niet afgaat,
F5 ±640 tekens in het voorvoegsel. X4c werkte in BK-17 (label en leemte uit code).

**Besloten 4 dec 2026: F4 en F5 blijven, vervalregel bewust niet toegepast** (namens de eigenaar; terug te draaien). F4 is
het vangnet dat de normhiërarchie een harde regel in code maakt, zoals het plan vraagt (§3.1), en kost niets zolang hij
niet afgaat. F5 legt de rang uit aan het model voor ±160 tokens in het gecachte voorvoegsel.

Zoals het plan zegt bij X4b: de kruistests en de golden sets van de centrale agent blijven ongewijzigd groen, en er komt
een test per rang. Daarbij, voor F4 en F5: op de ketenset van X0b het aantal weigeringen `rang_draagt_niet` en de extra
rondes die ze kosten. **Vervalt als** de toets in F4 op de ketenset nooit afgaat én de prompt de regel al houdt; dan
volstaan F1–F3 (de velden, zichtbaar in de werkplek).

## Keuzes

Bij elke keuze het voorstel en het alternatief met zijn gevolg. Alle acht zijn besloten door de eigenaar op 4 december
2026, telkens het voorstel.

### R1. Welke rang krijgt een bekendmaking?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: rang 3 (uitleg), met de beweringsoort `uitleg` ("hoe en wanneer de tekst is vastgesteld"), zoals
  `rol_in_antwoord` het nu al zegt.** Gevolg: een Staatsblad onderbouwt nooit wat de wet nu zegt; daarvoor is de
  geconsolideerde tekst er.
- **Alternatief: rang 1, als officiële publicatie van de norm.** Gevolg: een wijzigingsbesluit kan een bewering over de
  wet dragen, maar het is de tekst van de wijziging, niet de geldende tekst; dat botst met *letterlijk de geldende
  bepaling*.

### R2. Mag een beleidsregel uit de BWB in een wettekstblok staan?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: ja, met `rang: 2` op de bepaling en de rangnaam in de werkplek; een bewering in de `onderbouwing` die
  alleen op rang 2 rust, mag `toepassing` dragen maar niet `recht`.** Gevolg: het gedrag van nu blijft (de Leidraad
  staat in het wettekstblok), maar zichtbaar als beleid.
- **Alternatief: een eigen blok `beleid` voor rang 2.** Gevolg: het onderscheid is in één oogopslag te zien, maar elk
  sjabloon krijgt een blok erbij en de golden sets veranderen.

### R3. Hoe krijgt een kennisbankstuk zijn begin van gelding?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: een nieuw veld `geldig_vanaf`, door de beoordelaar ingevuld bij opname; leeg = `onbekend`; `datum` is geen
  terugval.** Gevolg: eerlijk over wat niet bekend is; bestaande stukken zijn `onbekend` tot iemand ze aanvult.
- **Alternatief: `datum` als begin wanneer `geldig_vanaf` leeg is.** Gevolg: meteen bruikbaar, maar de datum van een stuk
  is niet altijd het begin van zijn gelding; dat is schijnzekerheid.

### R4. Wat is de geldigheid van een kennisgroepstandpunt?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: `geldt`, van `vastgesteld` tot de datum van intrekking of verval uit de gebeurtenissen.** Gevolg: een
  standpunt kan op een peildatum worden getoetst, net als een kennisbankstuk.
- **Alternatief: `niet_van_toepassing` met de datum als `stand`, en de status als label.** Gevolg: eenvoudiger, maar een
  ingetrokken standpunt is dan niet van een geldend te onderscheiden op een peildatum.

### R5. Wat is de geldigheid van een uitspraak?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: `niet_van_toepassing`, met de uitspraakdatum als `stand`; de tekststand van het artikel blijft ernaast
  staan.** Gevolg: een uitspraak "verloopt" niet; dat een latere uitspraak haar achterhaalt, is een oordeel van de jurist.
- **Alternatief: `geldt` vanaf de uitspraakdatum, zonder einde.** Gevolg: een peildatum vóór de uitspraak sluit haar uit,
  wat klopt; maar het suggereert een gelding die een uitspraak niet heeft.

### R6. Weigeren of verplaatsen bij een rangfout?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: weigeren (`Onvulbaar`, `rang_draagt_niet`), het model rondt opnieuw af.** Gevolg: zoals bij
  `document_als_wettekst`; kost een ronde, maar de code verzint geen plek voor een bron.
- **Alternatief: de code verplaatst de bron naar het blok dat bij haar rang hoort.** Gevolg: geen extra ronde, maar de
  tekst van het model zegt dan iets anders dan het blok laat zien.

### R7. Hoe toont de werkplek de rang?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: de rangnaam als label bij het blok ("Norm", "Gepubliceerd beleid", "Uitleg", "Intern beleid", "Context"),
  zonder getal; de groepen in de bronnenlijst blijven per brontype.** Gevolg: begrijpelijk voor de jurist; de volgorde
  van de bronnenlijst blijft `BRONTYPE_VOLGORDE`.
- **Alternatief: de bronnenlijst groeperen per rang.** Gevolg: de hiërarchie springt eruit, maar groepen als
  "Parlementaire stukken" vallen samen met andere uitleg.

### R8. Wat doet de tabel met `eu`?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: `eu` staat in de tabel met rang 1 (een verordening is norm), geldigheid `onbekend`, en een test die zegt
  dat er geen connector voor is.** Gevolg: komt er een connector, dan is de rang al besloten; tot die tijd levert niets
  een `eu`-blok.
- **Alternatief: `eu` weglaten uit de tabel tot er een connector is.** Gevolg: de tabel is alleen wat er is, maar de test
  "elk brontype uit `BRONTYPEN` heeft een rang" moet dan een uitzondering kennen.
