# bwb-import

ETL-pijplijn die Nederlandse wetgeving uit het **Basiswettenbestand (BWB)**
importeert in **GraphDB** (RDF/SPARQL). Welke regelingen dat zijn, staat in **`app/regelingen.txt`**: de vaste lijst, één
BWB-id per regel met de naam als commentaar (63 regelingen: het formele belastingrecht en de invordering, de heffingswetten
met hun uitvoeringsbesluiten en -regelingen, box 3, Toeslagen, Douane, en civiel recht en insolventie voor de invordering).
De importer leest die lijst altijd (`app/regelingen.py`); de BWB-id's in de args van de job (param `bwbIds` in
`deploy/azure/main.bicep`) komen er aanvullend bij, zonder dubbelen (`main.te_importeren`). De lijst reist met het image
mee, en dat is het punt: een bicep-param komt pas binnen bij een infra-deploy, een nieuwe regeling in de lijst met de
volgende uitrol van bwb-import. De graafwacht (`--alleen-bij-verlies`) peilt dezelfde vereniging, ziet een nieuwe regeling
als ontbrekend en importeert. `BWB_VASTE_LIJST=false` importeert alleen de genoemde regelingen (lokaal, de tests).
Een regeling die de importpoort niet haalt of niet te schrijven is, staat als commentaar in de lijst met de reden (bv. de Uitvoeringsbeschikking OB 1968: de PUT faalde op acceptatie). Een mislukte PUT logt de melding van GraphDB zelf (`_put_graph`), niet alleen de status.
Waarom deze regelingen, en welke nog niet: [de meting van 29 nov 2026](../../docs/architectuur/metingen/graaf-ontbrekende-bd-regelingen-2026-11-29/README.md).

**Boeken.** Een regeling met meer boeken (Rv) krijgt een `bwb:Boek` als structuurniveau, en de sleutel van wat erin staat
begint met het boek (`…#boek=Eerste#titeldeel=Eerste`): de redactie schrijft het boek niet in de jci, en anders vallen
gelijknamige titeldelen uit verschillende boeken op één IRI. Een BW-boek heeft één `<boek>`; dat is de regeling zelf.
**Geheugen.** De batch-import laat elke regeling na het schrijven los; met 22 regelingen was het piekgeheugen ~600 MB
(was ~860 MB), met de 64 van de vaste lijst 725 MB (droogloop 29 nov 2026), onder de 1 GiB van de graafwacht. Het overzicht logt de piek na verzamelen en na schrijven. Een andere regeling
importeer je met haar BWB-id, zolang ze tot een van de drie documentsoorten hieronder behoort.

## Pijplijn

> **De lezer is gedeeld.** Parser, modellen, verwijzingen, de bronmeting en de XSD's staan in `packages/bronmodel`
> (`bronmodel.bwb`, extra `bwb`), zodat de connector *Wetgeving buiten de kennisgraaf* van graph-qa een regeling met
> precies dezelfde code leest als de importer. `pyproject.toml` noemt het als path-dependency (`[tool.uv.sources]`); de image bouwt vanaf de
> projectroot. Een wijziging aan de lezer draait de suites van importer én graph-qa.

```
SRU-discovery → toestand-XML downloaden → XSD-validatie → lxml-parse → collect → GraphDB-writer
```

1. **Downloader** – ontdekt toestanden via de SRU-zoekdienst en haalt de
   nieuwste toestand-XML op (met lokale cache in `data/`).
2. **Parser** – valideert (optioneel) tegen het officiële XSD en parset de
   echte toestand-structuur naar dataclasses. Drie documentsoorten: gewone
   wetten/besluiten (`<wet-besluit>/<wettekst>` met
   hoofdstuk/afdeling/…/artikel/lid), ministeriële regelingen
   (`<regeling>/<regeling-tekst>`, zelfde bouwstenen, bv. de Uitvoeringsregeling
   Invorderingswet 1990 `BWBR0004766`) én circulaires/beleidsregels
   (`<circulaire>/<circulaire-tekst>` met een recursieve
   `<circulaire.divisie>`-boom, bv. de Leidraad Invordering 2008
   `BWBR0024096`); een divisie is tegelijk container én tekstdrager, en kan naast subdivisies
   en onderdelen ook **eigen `<artikel>`-kinderen** hebben — het XSD staat dat toe en de
   Leidraad gebruikt het (tien onder `/Circulaire.divisie22bis`, één onder
   `/Circulaire.divisie79`). Ze worden in documentvolgorde met de subdivisies meegelezen.
3. **Collect** (`app/collect.py`) – loopt het model één keer door naar een
   opslag-agnostische `Batch` (nodes/relaties/verwijzingen + telling).
4. **Writer** (`app/graphdb_writer.py`) – vertaalt de `Batch` naar RDF-triples;
   elke wet in een eigen named graph. Re-import vervangt die graaf integraal
   (RDF4J Graph Store `PUT`) → idempotent.

## Datamodel (GraphDB / RDF)

Custom ontologie (`app/rdf_vocab.py` + T-Box in `app/ontology.py`) met twee
namespaces: resources onder `GRAPHDB_BASE_IRI` (default `urn:bwb:`),
de ontologie onder `GRAPHDB_ONTOLOGY_IRI` (default `urn:bwb-ns:`,
prefix `bwb:`).

Waarom een **URN** en geen http-IRI: een domeinnaam in het datamodel bindt de data aan wie dat
domein toevallig bezit, en verhuizen kost dan een herimport van álles. Dat een URN niet
dereferenceerbaar is, kost hier niets – elke citeerbare node krijgt een `owl:sameAs` naar
`wetten.overheid.nl`, en dát is de publieke, klikbare vindplaats.

De twee ruimtes zijn bewust **disjunct** (`urn:bwb:` naast `urn:bwb-ns:`, niet `urn:bwb:ns:`):
graph-qa herkent vindplaatsen door op de documentbasis te prefixen, dus een vocabulaire *onder* de
documentruimte zou predicaten als "bron" onder een antwoord laten verschijnen.

De vorm is `urn:bwb:{bwbId}[:{sleutel}:{waarde}]*`, bijvoorbeeld
`urn:bwb:BWBR0004770:artikel:9:lid:1`. Waarden worden percent-escaped, zodat een `:` in een
waarde niet als segmentgrens leest.

- **Klassen**: `bwb:Regeling/Hoofdstuk/Titeldeel/Afdeling/Paragraaf/Artikel/Lid/
  Onderdeel/Divisie/Bijlage` (+ abstracte `bwb:Structuurdeel`) en `bwb:Verwijzing`; elke node met een
  JuriConnect-identiteit draagt ook `bwb:Citeerbaar` (incl. `bwb:Bijlage`). Het
  documenttype staat als subklasse van `bwb:Regeling` op de top-node (`bwb:Wet`,
  `bwb:AMvB`, `bwb:KoninklijkBesluit`, `bwb:MinisterieleRegeling`,
  `bwb:Beleidsregel`, `bwb:Circulaire`; onbekende `soort` → alleen `bwb:Regeling`),
  naast de letterlijke bronwaarde in `bwb:soort`. Verder `bwb:Illustratie`
  (afbeelding, via `bwb:bevatIllustratie`), `bwb:Ondertekenaar` (ondertekenaar
  van de regeling) en `bwb:Organisatie` (verantwoordelijk ministerie uit de WTI);
  de laatste twee zijn `foaf:Agent` en krijgen een wet-overstijgende slug-IRI
  zodat dezelfde persoon/organisatie over regelingen heen samenvalt.
- **T-Box + ELI**: `app/ontology.py` schrijft een OWL/RDFS-schema (labels en
  comments `@nl`, domains/ranges) naar de named graph `BASE graph:ontologie`,
  met sub-axioma's naar **ELI** (`eli:LegalResource(Subdivision)`, `eli:has_part`,
  `eli:cites`, `eli:title`, …). De repository draait `rdfsplus-optimized`,
  dus SPARQL over `eli:`-termen werkt via inferentie. Als bestand, met versie, en met per klasse wat verplicht is:
  [`docs/ontologie/`](../../docs/ontologie/README.md) (gegenereerd; wijzig je de T-Box of de shapes, draai dan
  `tools/graph-qa/scripts/genereer_ontologie_docs.py`).
- **De vorm is formeel vastgelegd in SHACL** (`app/shapes/bwb-graaf.ttl`, getoetst door `app/shacl.py`). De T-Box
  zegt welke klassen en eigenschappen er zijn; de shapes zeggen wat een node van elke klasse moet en mag hebben:
  verplichte eigenschappen, hoe vaak, IRI of literal, datatype en taal, en naar welke klasse een `heeft…`-relatie
  binnen de eigen graph wijst. Ze zijn afgeleid van wat de importer over veertien regelingen werkelijk schrijft
  (droogloop 26 nov 2026), dus elke regel is een invariant die vandaag geldt. De importer toetst elke named graph
  vóór de PUT, per graph en zonder inferentie: een graph die afwijkt **vervangt nooit een bestaande graph**, en wordt
  tegen een lege graaf alleen geschreven met exitcode 2 (`dekking.poortbesluit`). Het overzicht toont
  `Vorm (SHACL)`. `tests/test_shacl.py` bewaakt dat elke fixture conform is en dat de shapes bijten, en
  `tests/test_ontology.py` dat de soort van elke property (object of datatype) klopt met wat de writer schrijft.
- **Canonieke identiteit**: wet- en citeerbare nodes krijgen `owl:sameAs` naar
  `https://wetten.overheid.nl/{bwb_id}` resp. de jci-resolver-URL; de
  geïmporteerde toestand staat als `bwb:toestandUrl`. Wil je sameAs-expansie
  in een query uitzetten: `FROM onto:disable-sameAs`.
- **Vindplaats vs. identiteit**: `owl:sameAs` bestaat alleen waar de bron een échte jci geeft, en
  dat is lang niet overal — bij de meting waarop dit ontwerp rust hadden van de 800 Leidraad-divisies
  er 113 een eigen `<jci>` (102/102 op het topniveau, 10/306 één laag dieper, 1/389 daaronder). Voor de rest is er `bwb:bronUrl`: de
  anker-URL op de toestandspagina, afgeleid uit het `bwb-ng-variabel-deel`-pad
  (`…/BWBR0024096/2026-07-01#Circulaire.divisie25_Circulaire.divisie25.1`). Elke citeerbare node
  krijgt hem, ook die mét jci — anders wordt zijn aanwezigheid zélf een signaal.
  **Verzin nooit een jci.** Getest tegen wetten.overheid.nl: `&artikel=19.1.8` (door de redactie
  toegekend) redirect naar het juiste anker, maar `&artikel=25.1` en `&artikel=26.1.9` landen
  zonder anker op de hele regeling. Zo'n verzonnen verwijzing ziet er geldig uit en wijst naar de
  verkeerde tekst.
- **Dekking is een cijfer, geen oordeel** (`app/dekking.py`): de import legt de `<al>`-tekens in de
  bron naast de `bwb:tekst`-literals in de graaf en toont de uitkomst in het import-overzicht.
  `tests/test_dekking.py` bewaakt hem offline op de fixtures. Ontbrekende tekst geeft anders geen
  fout, geen lege node en geen waarschuwing: hij is gewoon stil weg.
- **En het cijfer bijt, vóór de PUT** (`BWB_MIN_DEKKING`, default 0,995): de import bouwt de graph
  offline, meet hem tegen de bron (bijlagen tellen mee) en beslist dan pas of hij de bestaande named
  graph mag vervangen (`dekking.poortbesluit`). Een PUT vervangt alles, dus een controle erna kan niets
  tegenhouden. De regel is **vervang nooit door minder**:

  - een toestand zonder tekst wordt nooit geschreven (exitcode **1**);
  - onder de drempel wordt alleen geschreven als er minstens zoveel tekst komt te staan als er stond.
    Een lege graaf wordt dus gevuld: na een GraphDB-herstart is een onvolledige wet beter dan geen wet;
  - een mislukte WTI vervangt geen verrijkte graph. Op een graph zonder WTI wordt wel geschreven.

  Sloeg de poort aan, dan eindigt de import met exitcode **2** en wordt de container-app-job rood,
  net als de `vul-graaf`-workflow, die alleen `Succeeded` accepteert. De graaf gaat bij een 2 niet
  achteruit, maar hij kan achterlopen op de bron. Het overzicht en de JSON noemen de reden, en
  `tegengehouden` als de bestaande graph bleef staan. Exitcode **1** blijft voor een wet die niet
  gelezen of geschreven kon worden. De XSD-uitslag staat in het overzicht en blokkeert niet.

  Twee dingen om te kennen. **De job probeert het eerst nog een keer**: `replicaRetryLimit: 1`
  betekent dat een dip een volledige tweede import uitlokt voordat de execution `Failed` wordt.
  Bij een dip is dat verspilling, bij een tijdelijke WTI-fout juist de bedoeling. En **een
  onleesbare waarde zet de controle niet uit**: `_as_float` valt terug op de default met een
  waarschuwing, want stilzwijgend op 0 vallen door een tikfout is het ene faalgedrag dat een
  drempel niet mag hebben.

  Blijkt een dip legitiem — een regeling die nu eenmaal lager meet — verlaag dan `minDekking` in
  `deploy/azure/main.bicep`; 0 zet de dipregel uit. Dat is een bewuste, zichtbare keuze in plaats
  van een stille. De lege toestand en de WTI-regel blijven dan gelden.
- **Een bijlage is een volwaardig deel, met een eigen identiteit.** Hoofdstukken in een bijlage staan
  in de bron als `<divisie>` met een koplabel (Bijlage 2 van de Awb) en worden gewone structuurdelen.
  Een artikelnummer is alleen binnen de wettekst uniek: Bijlage 2 en 3 van de Awb hebben allebei een
  artikel 1. Daarom krijgt alles in een bijlage de wet-lokale vorm die de bijlage zelf al heeft
  (`urn:bwb:BWBR0005537:id:BWBR0005537%2FBijlage2%2FDivisie1%2FArtikel1`), met `bwb:vindplaats`
  "Bijlage 2, artikel 1". `bwb:jci` houdt de echte jci; een sleutel uit die jci zou de bijlage weglaten.
  Een jci die in een bijlage wijst, wijst daarom nooit naar een node in de wet zelf, en "artikel 16"
  zonder wetsnaam in een bijlage is geen verwijzing naar de eigen wet.
- **Onbekende structuur is een signaal, geen stilte en geen crash.** Wat de parser in een container niet
  kent, komt in `Wet.overgeslagen` en weegt in de importpoort als een dip. Een ParseError zou op een
  lege graaf de hele wet weghouden; stil overslaan is hoe Bijlage 2 verdween, en de drempel heeft
  genoeg speling om een heel artikel te verbergen.
- **Tekst ná een opsomming is een eigen node.** De bron zet een `<al>` achter een `<lijst>` in
  hetzelfde element (art. 6 lid 2 c Uitvoeringsregeling Awir, art. 24 lid 1 IW 1990, en bij de
  Leidraad vaak). Zo'n reeks alinea's wordt een ongenummerde `bwb:Onderdeel` met
  `bwb:label "Slottekst"`, tussen de onderdelen van zijn houder (`Onderdeel.slottekst`,
  `_parse_onderdelen` in `bronmodel/bwb/parser.py`); lijst en tekst mogen afwisselen. `bwb:tekst` van de houder
  is alleen wat vóór de eerste lijst staat. Een `<al>` heeft geen jci, dus de IRI is wet-lokaal
  (`…:id:…%2FSlottekst1`) en de node is niet citeerbaar; zijn `bwb:vindplaats` is die van zijn ouder.
  De volgorde staat in `bwb:volgtOp` (alleen tussen onderdelen van een houder met een slottekst, zodat
  de rest van de regeling haar snapshot-id houdt) en `bwb:volgnummer`: de plek in het document, op elke
  bronnode (structuurdeel, artikel, lid, onderdeel, divisie, bijlage). `bronmodel` sorteert erop, want een nummer
  zegt het niet: in de AWR staat hoofdstuk IVbis vóór IVA, en "aa." volgt op "z.".
- **Predicaten**: `bwb:heeftHoofdstuk/…/heeftArtikel/heeftLid/heeftOnderdeel/
  heeftDivisie/heeftBijlage`, `bwb:bevatIllustratie`, `bwb:ondertekendDoor`,
  `bwb:volgtOp`, `bwb:verwijstNaar`, `bwb:heeftVerwijzing`, `bwb:inBepaling`; properties als
  `bwb:nummer/tekst/jci/refKey/labelId/voetnoot/definieertBegrip/aanhef/considerans/
  terugwerkendTot/…` (illustratie: `naam/formaat/breedte/hoogte/alt`; ondertekenaar:
  `functie/naam/voornaam/achternaam/plaats`). Datums zijn `xsd:date`, tekst `@nl`.
- **Brondata per tekstdeel** (artikel, divisie, bijlage; uit het eigen `meta-data/brondata`):
  naast `bwb:bron` en `bwb:inwerking` (uit de attributen) ook `bwb:dossier` (meerwaardig: het
  Kamerdossier van de wet die de tekst zijn huidige inhoud gaf, plus dat van een `<juncto>`),
  `bwb:inwerkingtredingsbron` (de Stb van het inwerkingtredingsbesluit) en `bwb:opmerking`
  (redactioneel, vaak over overgangsrecht). Art. 9 Iw → dossier 35910. Een ministeriële regeling of
  beleidsregel heeft geen Kamerdossier; dat veld blijft dan leeg.
- **WTI-relaties** (met `BWB_IMPORT_WTI`): naast de bestaande verrijking
  (citeertitels, rechtsgebieden als `skos:Concept`, `bwb:heeftGrondslag`) ook
  `bwb:uitgegevenDoor` (→ `bwb:Organisatie` uit `owms:kern/overheid:authority`),
  `bwb:inFamilie` (verwante regelingen uit de wetsfamilie) en per artikel/
  structuurdeel `bwb:grondslagVoor`/`bwb:bevoegdheidVoor`/`bwb:verwijzingDoor`
  (→ de gerelateerde `bwb:Regeling`; gekoppeld via de WTI-`label-id`).
- **IRI-schema (ref_key)**: wet = `BASE{bwb_id}`; dieper afgeleid van de jci
  (`Vocab.by_ref_key` in `app/rdf_vocab.py`): `BASE{bwb}:artikel:{nr}`,
  `…:artikel:2:lid:1:o:a` (onderdelen), `…:hoofdstuk:I:afdeling:1` (structuurdelen).
  Niet-citeerbare nodes krijgen `BASE{bwb}:id:{xml-id}`. Een `verwijstNaar` wijst naar exact
  dezelfde IRI (open-world: geen stub-nodes; de doel-IRI krijgt inhoud zodra
  die wet volgt). Verwijzingen naar hele hoofdstukken/titeldelen/afdelingen/
  wetten blijven dus behouden.

  **Een structuurdeel draagt het volledige pad in zijn sleutel**
  (`{bwb}#hoofdstuk=VI#afdeling=1`, `jci_node_ref_key` in `bronmodel/bwb/references.py`), en dat is geen
  netheid. Met alleen het laatste jci-segment landt élke "Afdeling 1" van een regeling op dezelfde
  node, met titels en artikelen van verschillende afdelingen op één hoop: bij de Invorderingswet
  zijn zowel *Aansprakelijkheid* (hoofdstuk VI) als *Verhaalsrechten* (hoofdstuk IV) `afdeling:1`.

  Een verwijzing schrijft dat pad vaak niet mee (ongeveer de helft van de afdelingsverwijzingen).
  Daarom **verzamelt de batch-import eerst alle wetten en schrijft hij pas daarna**
  (`run_imports` in `app/main.py`): uit alle verzamelde wetten samen komt één `structuurindex` —
  padloze sleutel → volledige ref_key, en alleen als dat nummer binnen die regeling ondubbelzinnig
  is — waarmee `koppel_structuurverwijzingen` (`app/collect.py`) de doelen met een exacte lookup
  rechtzet.

  Is het nummer dubbelzinnig, dan beslist de **ankertekst** als die het pad noemt: "afdeling 2 van titel 1 van
  Boek 3" wijst in Boek 3 BW precies één afdeling 2 aan (ook met rangtelwoorden, "titel 5.3" en "hoofdstuk VIIIA").
  Blijft er niet precies één kandidaat over, dan blijft de verwijzing open. En noemt de jci het boek
  (`&boek=Vierde`, Rv), dan staat dat in de sleutel, zoals bij de nodes van een regeling met boeken; kent de
  doelregeling geen boeken, dan valt het weer weg.

  **Een opsomming deelt haar kwalificatie.** De bron tagt elk lid van "afdeling 2 of 3 van titel 18 van Boek 1"
  apart, en alleen het laatste anker noemt de titel; in "hoofdstuk V, afdelingen 2 en 4, van de AWR" noemt juist het
  eerste het hoofdstuk. Opeenvolgende verwijzingen naar dezelfde regeling en structuursoort die in de tekst alleen
  door een scheidingsteken (", ", " en ", " of ", " tot en met ") van elkaar staan, lenen daarom elkaars hogere
  segmenten (`_opsommingscontext`); het eigen nummer van een ander lid telt niet mee.

  **Een bepaling zonder jci is bereikbaar onder haar nummer.** Divisies van de Leidraad hebben vaak geen jci en dus
  een `id:`-sleutel, terwijl de tekst ze "artikel 25.1.4" noemt. De `structuurindex` houdt daarom per regeling bij
  welk artikel- of divisienummer (buiten de bijlagen) precies één bepaling draagt; een verwijzing naar
  `…#artikel=25.1.4` die zelf geen node is, komt daar uit. Is het nummer dubbel, dan blijft ze open. De IRI van de
  divisie zelf verandert niet, want daar hangen annotaties aan.

  Die volgorde is het hele punt. Los je een verwijzing op tijdens de import van de *citerende* wet,
  dan kan dat per definitie niet voor een doel in een ándere wet: die is dan nog niet gezien, en de
  verwijzing landt op een lege node. Een run met één wet heeft precies die grens.

  Is het nummer binnen de doelwet niet ondubbelzinnig, dan blijft de verwijzing een open stub; bij
  een écht ambigue verwijzing is dat eerlijker dan een gok. Hetzelfde geldt voor een doel in een wet
  die niet in de run zit: open-world, de IRI krijgt inhoud zodra die wet volgt.

  Artikel-, lid- en onderdeelsleutels zijn ongemoeid: die zijn binnen een regeling al uniek, en daar
  hangen de annotaties aan.
- **Het fallback-label van een verwijsdoel staat op `bwb:doelLabel`**, niet op `rdfs:label`. Elke
  wet zit in een eigen named graph, dus een fallback op `rdfs:label` komt náást het échte label te
  staan zodra de doelwet óók wordt geïmporteerd — en dan verdubbelt elke query die een label
  ophaalt haar rijen. Lezers gebruiken `COALESCE(rdfs:label, bwb:doelLabel)`.
- **Verwijzingen** met eigenschappen: een `bwb:Verwijzing`-tussenresource
  (`bwb:naar/soort/doc/doelLid/doelSoort/doelPad/ankerTekst/verwijzingId`)
  naast de directe `bwb:verwijstNaar`-edge. Ongetagde tekstverwijzingen
  ("artikel 3:2 Awb") worden gedetecteerd via `bronmodel/bwb/afkortingen.py` en
  gemarkeerd met `bwb:soort "tekstueel"` + `bwb:betrouwbaarheid "laag"`,
  zodat een chatbot erop kan filteren (uit te zetten met
  `BWB_DETECT_TEKSTUELE_REFS=false`).
  **Een artikel van een andere regeling is geen eigen artikel.** De detector neemt een treffer alleen als artikel
  van de eigen regeling als er na de aanwijzing geen andere regeling volgt. "van die richtlijn" of "van die wet"
  (een eerder genoemde regeling), "van richtlijn (EU) 2017/1132" (een soortnaam zonder lidwoord), "sub g) van het
  Verdrag", ", Benelux-verdrag" en "artikel 6A van de Wet loonbelasting BES" vallen weg, want ze verwijzen naar een
  regeling die we niet kennen. "van boek 2 van het Burgerlijk Wetboek" en, binnen het BW, "van Boek 1" kiezen het
  BW-boek. Een bekende afkorting achter een opsomming ("de artikelen 2:149 en 2:259 BW") geldt ook voor het eerste
  nummer.
  **Een verwijzing volgt haar hele tekst.** De `doc` stopt in de BWB altijd bij het artikel; lid en
  onderdeel staan alleen in de ankertekst ("artikel 25, derde lid"). `deeldoelen` (`bronmodel/bwb/references.py`)
  leest die tekst, en `koppel_deelverwijzingen` (`app/collect.py`) laat `bwb:verwijstNaar` uitkomen op
  elk genoemd lid of onderdeel dat in de run bestaat, met terugval van onderdeel op lid op artikel.
  Het artikel is ook de uitkomst voor een wet buiten de run en voor tekst die niet eenduidig is
  ("artikelen 3 en 4, eerste lid"); `bwb:doelLid` bewaart dan het genoemde lid. Een
  run met één wet kent alleen die wet, dus de batch-import levert de fijnste koppeling. Ongetagde
  tekstverwijzingen blijven op artikelniveau. Wie inkomende verwijzingen van een artikel wil, loopt
  mee over `(bwb:heeftLid|bwb:heeftOnderdeel)*`.
- **Idempotentie**: elke wet in named graph `BASE graph:{bwb_id}` (bij de default `urn:bwb:graph:BWBR…`); `PUT` vervangt.

Stabiele sleutels komen uit het XML-attribuut `bwb-ng-variabel-deel`
(bv. `BWBR0004770/HoofdstukI/Artikel1`), zodat herimports idempotent zijn. De
ref_key is afgeleid uit de canonieke jci-verwijzing – daardoor ontstaan
cross-wet links vanzelf zodra de doelwet ook is geïmporteerd.

Verander je het IRI-schema, dan is er geen migratiestap nodig: de import vervangt elke named graph
integraal en draait na elke deploy en wekelijks. Tot die herimport meet
`tools/graph-qa/eval/retrieval_smoke.py` nog de oude toestand. Let op: de annotatielagen van de api
hangen aan artikel-, lid- en onderdeel-IRI's; die mogen niet zomaar verschuiven.

## Full-text search (Lucene)

De writer waarborgt idempotent een GraphDB Lucene-connector `bwb_tekst`
(DutchAnalyzer, talen `nl` + ongetagd) over alle tekstvelden
(`tekst/titel/citeertitel/opschrift/aanhef/considerans/voetnoot/
definieertBegrip/rdfs:label`). Voorbeeldquery voor een chatbot:

```sparql
PREFIX luc: <http://www.ontotext.com/connectors/lucene#>
PREFIX inst: <http://www.ontotext.com/connectors/lucene/instance#>
PREFIX bwb: <urn:bwb-ns:>
SELECT ?node ?score ?tekst WHERE {
  [] a inst:bwb_tekst ;
     luc:query "rijksbelastingen AND invordering" ;
     luc:entities ?node .
  ?node luc:score ?score .
  OPTIONAL { ?node bwb:tekst ?tekst }
}
ORDER BY DESC(?score)
```

`luc:query` volgt de Lucene-syntax: `AND`/`OR`/`NOT`, `"exacte frase"`,
`wildcard*` en veldzoeken als `titel:invordering` (zonder veldprefix zoek je
in alle velden). graph-qa's `search_wetgeving`-tool gebruikt deze index voor
alle tekstuele zoekvragen.

## Similarity-index (`bwb_similarity`)

Na het schrijven waarborgt de batch-import ook de native GraphDB text-similarity-index
`bwb_similarity` (`ensure_similarity_index`) over alle `bwb:tekst`-literals binnen de eigen
IRI-ruimte. graph-qa's `semantic_search` gebruikt hem (env `SIMILARITY_INDEX=bwb_similarity` op
graph-qa); zonder index valt die tool terug op `search_wetgeving`.

Twee regels:

- **Hij wordt pas ná het schrijven aangemaakt**, niet in `prepare()`. Een similarity-index is een
  momentopname die bij het aanmaken wordt getraind; over een lege graaf gebouwd vindt hij nooit
  iets. De Lucene-connector loopt daarentegen live mee.
- **Een bestaande index wordt niet herbouwd.** Een mislukte aanmaak is nooit fataal voor de
  import; hij logt een waarschuwing. Achtergrond: `tools/graph-qa/docs/embeddings-runbook.md`.

GraphDB bewaart de index niet over een herstart heen (de opslag op Azure is niet-persistent); de
eerstvolgende import, via de graafwacht, bouwt hem opnieuw.

## WTI-verrijking (optioneel)

Met `BWB_IMPORT_WTI=true` wordt per wet ook de wetstechnische informatie
geladen: officiële citeertitels en afkortingen (`bwb:afkorting`,
`bwb:alternatieveTitel`), eerstverantwoordelijk ministerie, rechtsgebieden en
overheidsdomeinen als `skos:Concept`en (`dcterms:subject`, hiërarchie via
`skos:broader`) en grondslag-relaties (`bwb:heeftGrondslag` ⊑ `eli:based_on`).
Een mislukte WTI-download laat de wet gewoon lezen, maar is poortwerk: een verrijkte graph wordt niet
vervangen door een onverrijkte, en de import eindigt met exitcode 2. Het eerstverantwoordelijke ministerie staat
ook als TOOI-URI op `bwb:eerstverantwoordelijkeOrganisatie` (met `rdfs:label`), via de snapshot
`app/tooi_ministeries.json` (CC0, met bron en datum; ook historische namen). Een onbekende naam blijft
alleen tekst en wordt gelogd (`app/tooi.py`).

## Kennisgroepstandpunten (`--kennisgroepen`, optioneel)

Met `--kennisgroepen` ververst de import daarna ook de index van de kennisgroepstandpunten van de Belastingdienst
(`app/kennisgroepen.py`; plan `docs/architectuur/plan-connector-kennisgroepen.md`). Hij haalt alle publicaties en
nieuwsberichten op bij de openbare REST API (CC0, ~25 verzoeken, één per seconde), leest ze met de gedeelde lezer
`bronmodel.kennisgroepen` (dezelfde als de leestool van graph-qa) en schrijft één named graph `urn:wa:graph:kennisgroepen`
met een eigen vocabulaire (`urn:wa-kg-ns:`): per standpunt alle metadata, de tekst per rij, de bepalingen die het noemt
(met herkomst `link` of `tekst`), de andere bronnen en standpunten, de intrekkingen en de nieuwsberichten als gebeurtenis.

- **Idempotent**: één PUT vervangt de hele index.
- **Nooit minder**: alleen als alles binnen is (`X-WP-Total`) en de index niet meer dan 5% krimpt; anders blijft de oude
  staan en is de exitcode 2.
- **Vorm in SHACL**: `app/shapes/kennisgroepen.ttl`, afgeleid van de hele index (27 nov 2026: 1189 publicaties,
  228.102 triples), legt per soort node (publicatie, rij, wat ze noemt, nieuwsbericht) vast wat verplicht is, welk
  datatype en patroon, en welke waarden de code kan schrijven. De shapes zijn gesloten, dus een `bwb:`-term in de index
  is een vormfout. Elke verversing toetst vóór de PUT (`app/shacl.py`, ruim een halve minuut): een afwijkende index
  vervangt nooit een bestaande (de oude blijft staan, exitcode 2, de vormfouten in de uitvoer); tegen een lege graaf
  wordt hij wel geschreven, met hetzelfde signaal en exitcode 2. Het overzicht toont `Vorm (SHACL)`; zonder pyshacl
  staat daar `niet getoetst`. `tests/test_shacl.py` bewaakt dat de fixtures conform zijn, dat de shapes bijten en dat de
  poort blokkeert.
- **Los van de wet**: geen `urn:bwb:`-subject en geen `bwb:`-term, dus buiten de FTS-connector, de similarity-index en de
  provenance. Met `--alleen-bij-verlies` peilt de graafwacht de index apart; een lege index telt nooit als verlies van de
  wetgraaf, en een fout bij de index houdt de wet niet tegen.
- Op Azure alleen waar de connector `kennisgroepen` in de lijst `connectoren` staat (`main.bicep`, `kennisgroepenIndex`).

## Installatie

```bash
uv sync --extra dev     # de versies uit uv.lock; de extra `dev` is pytest, ruff en black
cp .env.example .env   # zet GRAPHDB_URL; lokaal is dat http://localhost:7200
```

> Vereist Python ≥ 3.13 (`pyproject.toml`); de container draait 3.15. De officiële XSD's
> staan in `packages/bronmodel/bronmodel/bwb/schemas/`.

## Configuratie (`.env`)

| Variabele              | Default                       | Uitleg                                        |
|------------------------|-------------------------------|-----------------------------------------------|
| `GRAPHDB_URL`          | `http://localhost:7200`       | GraphDB-basis-URL; op Azure zet `main.bicep` de interne GraphDB van de straat |
| `GRAPHDB_REPOSITORY`   | `inning`                      | Doel-repository                               |
| `GRAPHDB_USER`         | –                             | Optioneel; leeg = anoniem                     |
| `GRAPHDB_PASSWORD`     | –                             | Optioneel                                     |
| `GRAPHDB_BASE_IRI`     | `urn:bwb:`                    | IRI-namespace voor resources                  |
| `GRAPHDB_ONTOLOGY_IRI` | `urn:bwb-ns:`                 | IRI-namespace voor de ontologie               |
| `BWB_DEFAULT_ID`       | `BWBR0004770`                 | Standaardregeling, met `BWB_VASTE_LIJST=false` en zonder BWB-id |
| `BWB_VASTE_LIJST`      | `true`                        | De vaste lijst `app/regelingen.txt` altijd importeren; `false` = alleen de genoemde regelingen |
| `BWB_VALIDATE_XSD`     | `true`                        | XSD-validatie (niet-blokkerend)               |
| `BWB_DETECT_TEKSTUELE_REFS` | `true`                   | Ongetagde tekstverwijzingen detecteren        |
| `BWB_IMPORT_WTI`       | `false`                       | WTI-verrijking (titels/rechtsgebieden/grondslagen); op Azure `true` |
| `BWB_DEFINITIE_AANDUIDING` | `false`                  | Ook "… wordt aangeduid als X" en "(hierna: X)" als gedefinieerd begrip (route 4 van `ToestandParser._definities`) |
| `BWB_MIN_DEKKING`      | `0.995`                       | Ondergrens tekstdekking; eronder exitcode 2; `0` = uit |
| `BWB_DATA_DIR`         | `data/` (in de projectwortel) | Cache-map voor gedownloade XML                |
| `BWB_SCHEMAS_DIR`      | `bronmodel/bwb/schemas/` (`bronmodel.bwb.SCHEMAS`) | Map met de officiële XSD's                 |
| `BWB_SRU_URL`          | `https://zoekservice.overheid.nl/sru/Search` | SRU-zoekdienst (discovery)     |

## Gebruik

```bash
# Importeer de vaste lijst (app/regelingen.txt)
.venv/bin/python main.py

# De vaste lijst plus een andere regeling
.venv/bin/python main.py BWBR0005537

# Alleen de standaardregeling (BWB_DEFAULT_ID, de Invorderingswet 1990)
BWB_VASTE_LIJST=false .venv/bin/python main.py

# Batch: meerdere regelingen in één run (eerst alles verzamelen, dan schrijven; per wet idempotent)
.venv/bin/python main.py BWBR0004770 BWBR0005537 BWBR0024096

# Alleen importeren als er een regeling in de graaf ontbreekt (de stand van de graafwacht)
.venv/bin/python main.py BWBR0004770 BWBR0005537 --alleen-bij-verlies

# Naar een andere GraphDB
GRAPHDB_URL=http://localhost:7200 .venv/bin/python main.py BWBR0004770

# Droogloop: ophalen, XSD, parsen, bouwen, dekking en SHACL, zonder GraphDB; elke graph als Turtle naar de map
.venv/bin/python main.py BWBR0004770 BWBR0011353 --droog /tmp/droog
```

**Een nieuwe regeling toets je eerst met een droogloop**, samen met de regelingen die al in de graaf staan: dan is de
structuurindex die van de echte run, en zie je ook of verwijzingen uit de bestaande regelingen op een bepaling in de
nieuwe landen. De droogloop raakt GraphDB niet (geen `prepare`, geen peiling, geen PUT, geen similarity-index) en
rekent de importpoort tegen een lege stand, zoals bij een eerste import.

Na afloop verschijnt per wet een overzicht met tellingen per elementtype
(wetten, hoofdstukken, afdelingen, paragrafen, divisies, artikelen, leden,
onderdelen en relaties), de tekstdekking, de XSD-uitslag en wat de importpoort besloot. Exitcodes:
**0** goed, **1** een wet kon niet gelezen of geschreven worden, **2** de importpoort sloeg aan (zie
*En het cijfer bijt*).

`--alleen-bij-verlies` doet eerst één SPARQL-peiling (`GraphDbWriter.graaf_is_compleet`): staat
van elke gevraagde regeling tekst in de repository, dan stopt hij met exitcode 0
zonder overheid.nl te benaderen. Een HTTP-fout of onleesbaar antwoord in die peiling telt als "niet
compleet": een ontbrekende repository geeft een 404, en dat is precies de toestand waarvoor de peiling
bestaat.

## Tests

```bash
.venv/bin/python -m pytest -q
```

De tests draaien offline op de fixtures in `tests/fixtures/`. CI draait dezelfde suite vóór de
image-build.

## Uitrol op Azure

Het image `ghcr.io/palmw01/bwb-import` wordt door `.github/workflows/bwb-import-docker-publish.yml`
getest, gebouwd en gepusht bij een push naar `master` die `tools/bwb-import/**` raakt (Markdown
uitgezonderd), of handmatig via `workflow_dispatch`. `deploy/azure/main.bicep` rolt het uit als twee
container-app-jobs met dezelfde CLI, dezelfde lijst regelingen (param `bwbIds`) en dezelfde env
(`BWB_IMPORT_WTI=true`, `BWB_VALIDATE_XSD=true`, `BWB_DETECT_TEKSTUELE_REFS=true`,
`BWB_MIN_DEKKING` uit param `minDekking`):

| job | trigger | wat hij doet |
|---|---|---|
| `<appName>-bwb-import` | cron `0 3 * * 1` (maandag 03:00 UTC), en `azure-infra` → `deploy` of `vul-graaf` | volledige import; `replicaRetryLimit: 1` |
| `<appName>-graafwacht` | cron `*/15 * * * *` | `--alleen-bij-verlies`: één peiling, alleen bij verlies een volledige import; geen retry |

De graafwacht bestaat omdat GraphDB op Azure niet-persistent is en na een onverwachte herstart leeg
opkomt, zonder repository `inning`. Die repository maakt alleen de importer aan
(`GraphDbWriter.ensure_constraints`), dus zonder graafwacht blijft de graaf leeg tot de volgende
deploy of de weekcron. Draait de graafwacht precies terwijl de graaf wordt gevuld, dan start hij een
tweede import; dat is idempotent, alleen verspilling.

Handmatig starten: `azure-infra` → actie `vul-graaf` (start de import-job en wacht hem af), of
`az containerapp job start -n <appName>-bwb-import -g <resource-group>`. Zonder GraphDB-licentie
komt de graaf read-only op en faalt de import op het eerste schrijfverzoek; zie
`deploy/azure/README.md`.
