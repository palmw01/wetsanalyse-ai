# Inventaris: tijd en rang per brontype

Soort: *meting zonder code* (zie [`../README.md`](../README.md)) · 4 december 2026 · stap X4a van
[`plan-kennis-retrieval.md`](plan-kennis-retrieval.md) (§6, X4; keuze KR8) · alleen gelezen, niets gebouwd

## Kort

Voor elk brontype van Lex staat hier welke **datum** er is (en welke ontbreekt) en waar het brontype zijn **rang** draagt.
Alles komt uit de code; bij elke cel staan het bestand en het veld. Dit is de grondstof voor X4b: één veld voor de
geldigheid en één voor de rang.

Drie dingen springen eruit:

1. **De rang is nergens een veld.** Er is alleen een binaire regel ("wet" tegenover "alles naast de wet"), in tekst en in
   twee plekken in code. De vier niveaus van §3.4 van het plan bestaan niet in de data.
2. **Tijd heeft vijf vormen.** Een toestand met begin en einde (wet), een tekststand tegenover de graaf (uitspraak,
   standpunt), een losse documentdatum (kamerstuk, bekendmaking), `geldig_tot` (kennisbank) en een uploaddatum (eigen
   document). Er is geen gedeeld veld, en de peildatum bereikt maar twee tools.
3. **Drie brontypen hebben geen geldigheid en kunnen die ook niet krijgen** (§ *Wat dit betekent voor X4b*).

## 1. Wat er nu is

### 1.1 Waar de tijd zit

De peildatum zelf is een veld van het werkgebied (`api/app/db.py`, tabel `werkgebieden`, kolom `peildatum`, `String(10)`,
leeg mag; contract in `api/app/werkgebied_contracts.py`, `_peildatum`). `tools/graph-qa/agent/werkgebied_context.py`
zet hem als regel "Peildatum: …" in de context, en `agent/agent.py` (`_werkgebied_stand`, state-sleutel
`werkgebied_peildatum`) geeft hem door aan de vaste lijstroute. **Een tool krijgt hem alleen als het model hem als
argument meegeeft.** Alleen `wetgeving_tools.py` en `rechtspraak_tools.py` hebben een argument `peildatum`; de graaftools
(`get_artikel`, `get_lid`, `get_context`, `search_wetgeving`) hebben er geen en geven altijd de toestand in de graaf.

### 1.2 Per brontype

| Brontype (`bronmodel.extern.BRONTYPEN`) | Welke datum er is | Waar (bestand, veld) | Wat ontbreekt |
|---|---|---|---|
| **`wettekst`**: de graaf (wet, AMvB, ministeriële regeling, beleidsregel, circulaire) | Eén toestand per regeling: begin en einde van de toestand, de toestand-URL. Per tekstdeel: inwerkingtreding, terugwerkende kracht, wijzigingsbron, effect, redactionele status (`vervallen`). Per regeling ook ondertekenings- en uitgiftedatum. | `tools/bwb-import/app/ontology.py` (`geldigVanaf`, `geldigTot`, `toestandUrl`, `inwerking`, `terugwerkendTot`, `status`, `ondertekeningsdatum`, `uitgiftedatum`); `agent/graph/queries.py` (regeling rond r. 532–534 en 778–793, tekstdeel in de query van `geldigheid` rond r. 1246–1268) | **Eén toestand**: de nieuwste (KR8: geen historie in de graaf). Geen filter op een peildatum in de graaftools. `geldigTot` komt uit de einddatum van de zoekdienst (`bwb-import/app/downloader.py`, `geldigheidsperiode_einddatum`) en is leeg bij de lopende toestand; de toestand loopt dan tot de volgende import. Een vervallen artikel blijft staan met `bwb:status "vervallen"` en valt weg via `VERVALLEN_UIT` (`queries.py` r. 543), maar zonder vervaldatum. |
| **`wettekst_live`**: BWB buiten de graaf, elke toestand | De toestand zelf (begin, einde, `OPEN_EIND`), op de peildatum gekozen met `kies_toestand`. Metadata `tekst_vanaf`, `tekst_tot`, `op_peildatum`, `inwerking`, `gewijzigd`, `status`. | `agent/adapters/sru_bwb.py` (`Toestand`, `kies_toestand`); `agent/tools/wetgeving_tools.py` (`_peildatum`, `_per_regeling`, argument `peildatum`); `bronmodel/connectors.py` (`WETGEVING_LIVE.metadata`, `standaard_datum="gewijzigd"`) | Niets wezenlijks: dit is de enige bron die de peildatum echt volgt. De id draagt de toestand (`bwbt:<bwb>:<toestand>:…`, `bronmodel/extern.py`). |
| **Beleidsregel in de BWB** (een regeling met `bwb:soort "beleidsregel"` of `circulaire`) | Als de graaf: dezelfde toestand en tekstdeelvelden. | `tools/bwb-import/app/graphdb_writer.py` (`_SOORT_KLASSE`); `queries.py` (`soort_van_regelingen`) | Geen eigen brontype: in `BRONTYPEN` staat hij onder `wettekst`. Een beleidsregel is dus alleen aan zijn `bwb:soort` te herkennen. |
| **`uitspraak`** | Uitspraakdatum; de **tekststand** van het artikel waaraan LiDO koppelde (`tekst_vanaf`, `tekst_tot`) en of die gold op de peildatum (`op_peildatum`). | `agent/adapters/lido_rechtspraak.py` (`heeftUitspraakdatum`, `begindatum`, `_toestanden`); `agent/tools/rechtspraak_tools.py` (`tekststand`: huidige tekst, eerdere tekst, onbekend; argumenten `peildatum`, `vanaf`, `tot`); `bronmodel/connectors.py` (`RECHTSPRAAK.metadata`) | Geen einde van de gelding van de uitspraak zelf (een uitspraak kan achterhaald zijn door een latere). LiDO loopt achter op de wet: `dekking: "ten minste"`. De tekststand is `onbekend` als de koppeling geen versie kent. |
| **`kamerstuk`** | Documentdatum (`dt.date`), publicatiedatum, `gewijzigd`, vergaderjaar. | `bronmodel/connectors.py` (`KAMERSTUKKEN.metadata`: `datum`, `gepubliceerd`, `gewijzigd`, `jaar`, `status`); `standaard_datum="datum"` | Geen tekststand en dus geen `op_peildatum`: de connector weet niet bij welke versie van een artikel het stuk hoort. Geen einde: een memorie van toelichting geldt niet, ze verklaart. Vanaf het vergaderjaar 1994-1995 (`grenzen`). |
| **`bekendmaking`** (Staatsblad, Staatscourant) | Datum, publicatie, ondertekening, `inwerking` (uit de graaf, via de koppeling), `gewijzigd`. | `bronmodel/connectors.py` (`BEKENDMAKINGEN.metadata`); `agent/tools/bekendmaking_tools.py` (`KOPPELING`: laatste wijziging, inwerkingtreding) | Geen tekststand en geen `op_peildatum`. De inwerkingdatum bestaat alleen bij een besluit dat aan een bepaling in de graaf hangt. |
| **`standpunt`** (kennisgroep Belastingdienst) | Datum, vastgesteld, gepubliceerd, gewijzigd, **status** (geldend, ingetrokken, vervallen) en gebeurtenissen met datum; per genoemd artikel de **tekststand** tegenover de datum van het standpunt. | `agent/tools/kennisgroep_tools.py` (`tekststanden`, rond r. 156–202); `bronmodel/connectors.py` (`KENNISGROEPEN.metadata`, `status_regel`); `bronmodel/antwoord.py` (`Extern.status`, `vervangen_door`) | Geen `geldig_tot` als veld: het einde zit in `status` en in de gebeurtenissen. Geen `op_peildatum`: de tekststand vergelijkt met de datum van het standpunt, niet met de peildatum van het werkgebied. |
| **`eu`** | Geen. | `extern.py` kent de id-vorm (`CELEX:`, ELI) en het brontype; in `CONNECTORS` staat **geen** connector voor `eu`. | Alles: er is geen bron die iets levert. |
| **`document`**, scope `platform` (kennisbank) | Versie, datum van het stuk, `geldig_tot`, soort (`beleid`, `handleiding`, `overig`), ingetrokken op/door, vervangt. Daarnaast `geupload_op` en `bijgewerkt_op`. Een nieuwe versie trekt de vorige in, in één transactie. | `api/app/db.py` (tabel `documenten`: `versie`, `datum`, `geldig_tot`, alle `String`, leeg = onbepaald); `api/app/kennisbank.py` (`Soort`, `WIJZIGBAAR`); `api/app/documenten_store.py` (`INGETROKKEN`, `_vervang_versie`; treffer draagt `kennisbank: {versie, datum, geldig_tot}`) | `geldig_tot` is een einde zonder begin: er is geen `geldig_vanaf`. `datum` is de datum van het stuk, niet het begin van de gelding. Een nieuwe versie laat de vorige bestaan als *ingetrokken*, maar met de intrekdatum (`ingetrokken_op`) als enige einde. De peildatum filtert niet: een stuk dat op de peildatum gold maar nu is ingetrokken, komt niet terug (`zoek` vindt ingetrokken versies niet). |
| **`document`**, scope `gebruiker` of `werkgebied` (eigen document) | Alleen uploaddatum, laatst gebruikt en `verloopt_op` (de bewaartermijn van 90 dagen, `REGELS["bewaardagen"]`). | `api/app/db.py` (`geupload_op`, `bijgewerkt_op`, `laatst_gebruikt_op`, `verloopt_op`); `documenten_store.py` r. 63 | Geen documentdatum, geen versie, geen geldigheid. De uploaddatum zegt niets over de gelding van de inhoud. |
| **Annotatie, relatie** (afgeleid, geen bron) | De bronhash en het snapshot-id waarop de markering rust; de snapshot verandert nooit. | `api/app/annotatie_v2_store.py` (snapshot-id is de hash van zijn inhoud); `bronmodel` (bronreferentie per snapshot) | Geen peildatum: een markering hoort bij de toestand die toen in de graaf stond, niet bij een gekozen datum. |
| **Begrip, regel** (afgeleid, geen bron) | Aanmaak- en wijzigingsdatum, beoordelingshistorie, opvolger. | `api/app/begrip_*.py`, `api/app/regel_store.py` | Geen geldigheid van het begrip zelf. Valt buiten de rang (zie 1.3), maar een begrip rust op een passage met haar eigen toestand. |

### 1.3 Waar de rang nu zit

De rang van §3.4 heeft in de code geen eigen veld. Wat er is, per plek:

| Plek | Wat het zegt | Hoe hard | Bestand en veld |
|---|---|---|---|
| **De systeemprompt** | "Een bron naast de wet onderbouwt nooit wat de wet zegt." Eén binaire regel: wet tegenover de rest. Geen volgorde tussen beleid, uitleg, standpunt en document. | Tekst; het model kan hem negeren. | `tools/graph-qa/agent/prompts.py`, blok `BRONSOORTEN`; bewaakt door `tests/connectors/test_bronprompt.py` (zoekt alleen de zin) |
| **Per connector** | Eén zin per connector wat de bron in een antwoord mag: `rol_in_antwoord`. Vrije tekst, zonder rang of gewicht. | Tekst in het antwoordschema (sjabloonveldbeschrijving) | `bronmodel/connectors.py`, `ConnectorBeschrijving.rol_in_antwoord` |
| **Een vaste regel boven het blok** | "Beleid van de Belastingdienst, bindend voor de inspecteur; geen wet en geen rechtspraak. Stand op {datum}." | Uit de code, niet uit het model, maar **alleen** voor `kennisgroepen` | `ConnectorBeschrijving.status_regel` (leeg bij de andere vier) |
| **Het antwoordblok `extern`** | `brontype` (een string), `soort_stuk`, `status_regel`, `status`. Geen rang, geen soort-rang, geen gewicht. | Geen: alleen een label | `bronmodel/antwoord.py`, klasse `Extern`; `sjablonen/extern.py` (veldbeschrijving: "onderbouwt nooit wat de wet zegt") |
| **Het sjabloon weigert** | Een document of afgeleid resultaat telt nooit als wettekst: een `doc:`-id of een jci in een document bepaalt geen wettekstblok. | **Hard, in code** (de enige harde rangregel) | `tools/graph-qa/agent/sjablonen/vullen.py`, `NIET_ALS_WET = AFGELEIDE_TOOL_NAMEN \| DOCUMENT_TOOL_NAMEN` |
| **Het omhulsel van een document** | Eigen document: "geen wettekst … gaat niet boven de wet". Kennisbank: "De wet is de norm; beleid is toepassing. Spreekt het de wet tegen, … de wet wint." | Tekst in het toolresultaat | `agent/tools/document_tools.py`, `OMHULSEL`, `OMHULSEL_KENNISBANK` |
| **De soort van een kennisbankstuk** | `beleid`, `handleiding` of `overig`. Dit is een soort, geen rang. | Een veld, maar het stuurt niets | `api/app/kennisbank.py` (`Soort`); `api/app/documenten_store.py` r. 192 (`soort`) |
| **De soort van een regeling in de graaf** | `bwb:soort` (wet, AMvB, KB, ministeriële regeling, beleidsregel, circulaire) en de subklasse. Hieruit is rang 1 tegenover rang 2 af te leiden. | Een veld in de graaf; geen code gebruikt het voor een rang | `bwb-import/app/graphdb_writer.py` (`_SOORT_KLASSE`); `queries.py` (`soort_van_regelingen`) |
| **De werkplek** | Een volgorde van groepen in de bronnenlijst (niet een rang: `wettekst` ontbreekt erin), een tekstje "geen wettekst: het onderbouwt een uitleg, niet wat de wet zegt" bij elk extern blok, en de groepsnaam "Kennisgroepstandpunten (beleid)". | Weergave; geen drift-test tegen het bronmodel | `frontend/lib/bronnen.ts` (`BRONTYPE_NAAM`, `BRONTYPE_VOLGORDE`); `frontend/components/antwoord/Antwoord.tsx` (rond r. 206); `frontend/lib/antwoord.ts` (type van `extern`) |
| **`BRONTYPEN`** | De volgorde "waarin de werkplek ze toont": wettekst, wettekst_live, kamerstuk, bekendmaking, uitspraak, standpunt, eu, document. Dit lijkt op een rang maar is het niet: kamerstuk staat vóór standpunt en document, en `eu` staat achter `standpunt`. | Een tupel zonder betekenis voor het gedrag | `bronmodel/extern.py`, `BRONTYPEN` |

**Gevolg.** Elke nieuwe bronsoort moet de regel opnieuw krijgen, in drie of vier teksten tegelijk. Dat is G6 uit het plan.

## 2. Verschillen met §3.4 van het plan

Wat de tabel van §3.4 aanneemt en wat de code werkelijk heeft:

| Plan §3.4 | In de code | Gevolg voor X4b |
|---|---|---|
| Rang 2 *gepubliceerd beleid* is een eigen brontype | Het is een gewone regeling (`wettekst`) met `bwb:soort` beleidsregel of circulaire | De rang moet uit `bwb:soort` komen, niet uit het brontype. Een `wettekst`-blok krijgt dus twee mogelijke rangen. |
| Rang 3 noemt *uitspraak* en *kamerstuk* | `bekendmaking` (Staatsblad, Staatscourant) staat er niet in | Een bekendmaking is geen uitleg maar de officiële publicatie van een tekst. Het plan moet zeggen welke rang ze krijgt (naar het voorstel: rang 3, "hoe en wanneer de tekst is vastgesteld", zoals `rol_in_antwoord` het al zegt). |
| Rang 4 noemt *kennisbank* en *standpunt* naast elkaar | Een standpunt heeft een `status_regel` ("bindend voor de inspecteur"); een kennisbankstuk alleen het omhulsel | Dezelfde rang, twee manieren om hem te tonen. |
| Rang 5 noemt *eigen document* en *contextconnector* | Er is geen contextconnector in `CONNECTORS`; `eu` heeft een brontype zonder connector | Rang 5 heeft nu alleen `document` (scope `gebruiker`, `werkgebied`). |
| Rang 1 omvat "wettekst uit de graaf of live" | Eén brontype in de code (`wettekst`) en één in `BRONTYPEN` (`wettekst_live`) | Twee brontypen, één rang. Dat past, mits de rang aan het brontype hangt en niet aan een lijst die twee keer onderhouden wordt. |

## 3. Wat dit betekent voor X4b

X4b wil per brontype één veld voor de **geldigheid** (van, tot, of onbekend) en één voor de **rang**.

### 3.1 De rang

- Eén tabel in `packages/bronmodel` (de plek die api en graph-qa delen), met per brontype de rang uit §3.4 en
  voor `wettekst` een uitzondering op grond van `bwb:soort` (beleidsregel en circulaire: rang 2).
- Hij vervangt de losse teksten: `BRONSOORTEN` in de prompt, `rol_in_antwoord`, de omhulsels en de twee frontendlijsten.
  `NIET_ALS_WET` in `vullen.py` wordt de eerste regel die uit de tabel komt.
- Het blok `extern` (`bronmodel/antwoord.py`) heeft nu geen rangveld; `frontend/lib/antwoord.ts` moet het veld meekrijgen,
  met een drift-test zoals `frontend/lib/jas.ts` die tegen de api heeft.
- `BRONTYPEN` blijft een weergavevolgorde; hij mag niet de rang worden.

### 3.2 De geldigheid

Wat elke bron nu levert, en wat X4b ermee kan:

| Brontype | Van | Tot | Peildatum werkt | Opmerking |
|---|---|---|---|---|
| `wettekst` (graaf) | `geldigVanaf` | `geldigTot`, leeg bij de lopende toestand | Nee (één toestand) | KR8: geen historie. X4c moet zeggen "de graaf geldt vanaf …"; een peildatum ervoor gaat naar `wettekst_live`. Dat bestaat al voor `get_wettekst`, maar niet automatisch voor de graaftools. |
| `wettekst_live` | `tekst_vanaf` | `tekst_tot` | **Ja** | De enige die de peildatum al volgt. |
| `uitspraak` | tekststand van het artikel | `tekst_tot` | Ja (voor het artikel) | De uitspraak zelf heeft alleen een datum. |
| `standpunt` | `vastgesteld` | uit `status` en gebeurtenissen | Nee | Tekststand tegenover de datum van het standpunt, niet de peildatum. Een omzetting naar van/tot is mogelijk uit `gebeurtenissen`. |
| `kamerstuk`, `bekendmaking` | alleen `datum` | niet van toepassing | Nee | Een datum van het stuk, geen geldigheid. |
| `document`, kennisbank | `datum` (niet het begin van de gelding) | `geldig_tot` | Nee | Een `geldig_vanaf` ontbreekt; `ingetrokken_op` is het enige einde. |
| `document`, eigen | niets | niets | Nee | Zie 3.3. |

### 3.3 De lacunes

1. **De peildatum bereikt de graaftools niet.** `get_artikel`, `get_lid`, `get_context`, `search_wetgeving` en
   `follow_verwijzingen` hebben geen `peildatum`. Een vraag met een datum in het verleden krijgt een antwoord uit de
   nieuwste toestand, tenzij het model zelf een tool met `peildatum` kiest. Dit is de grootste lacune voor X4c: de code
   moet de peildatum kunnen toepassen, zonder dat het model hem meegeeft. (Het plan zegt dit bij X4c al; de inventaris
   laat zien dat het een wijziging in elk van deze tools is, niet in één.)
2. **Het kennisbankstuk heeft geen begin van de gelding.** `datum` is de datum van het stuk. Voor een vraag met een
   peildatum kan een stuk zijn ingetrokken (`ingetrokken_op`) maar op de peildatum nog gelden; `zoek_in_document` vindt
   ingetrokken versies niet. Zonder `geldig_vanaf` is "gold dit op die datum" niet te beantwoorden.
3. **De rang is een tekst op vijf plekken.** Een nieuwe bronsoort of een gewijzigde regel moet vijf teksten volgen
   (prompt, `rol_in_antwoord`, de omhulsels, twee frontendlijsten). Er is één harde regel in code (`NIET_ALS_WET`).

### 3.4 Welke bron geen datum kan krijgen

- **Het eigen document** (scope `gebruiker` of `werkgebied`). Een bestand van een gebruiker heeft alleen een uploaddatum.
  Of er een datum in de tekst staat, is niet vast te stellen zonder een model, en een afgeleide datum is geen bron. Het
  blijft rang 5 (context) met `geldigheid: onbekend`; de uploaddatum is het hoogste wat het zegt. Een peildatum kan het
  dus niet bevragen, en het antwoord moet het zeggen (X4c).
- **Het kamerstuk en de bekendmaking** hebben een datum maar geen *geldigheid*: ze verklaren of publiceren, ze gelden
  niet. `geldigheid: niet van toepassing`, met hun datum als `stand`. Dat voorkomt dat een memorie van toelichting
  "verloopt".
- **EU-recht** (`eu`) heeft geen connector en dus geen enkele datum. Eerst een connector (buiten dit plan), dan pas
  een geldigheid.

Een tweede groep krijgt een datum, maar niet met een peildatum: het **standpunt** (de datum van het standpunt is niet de
peildatum) en de **graaf** (KR8). Voor die twee volstaat een label op het resultaat ("geldt vanaf …, gold niet op de
peildatum").

## 4. Wat ik niet heb gemeten

- Geen enkele tool is aangeroepen en de graaf is niet bevraagd: dit is een leesronde van de code. Hoe vaak `geldigTot`
  gevuld is, is niet geteld.
- De annotatie- en begripslaag staan erbij omdat ze op een bron rusten, niet omdat ze een rang krijgen: ze zijn geen bron.
- De exacte regelnummers veranderen met de code; zoek op het veld of de naam.
