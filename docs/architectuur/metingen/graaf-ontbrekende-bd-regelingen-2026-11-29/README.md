# Welke regelingen van de Belastingdienst ontbreken in de kennisgraaf? (29 nov 2026)

Soort: *meting* (zie [`../../../README.md`](../../../README.md)) · Code: `f26718eb` (master) · Graaf: acceptatie, repository
`inning`, gelezen op 29 nov 2026 · Tokens: 0 (geen model)

## Vraag

Welke regelingen die de Belastingdienst (met Toeslagen en Douane) uitvoert of direct nodig heeft, staan nog niet in de
BWB-kennisgraaf? En welke daarvan worden vanuit de regelingen die er al staan het vaakst aangewezen?

## Methode

1. **Wat de import kiest.** Op 29 nov 2026 stonden de regelingen in `bwbIds` in `deploy/azure/main.bicep`; de import-job
   en de graafwacht kregen die lijst als args. Per regeling haalt de importer de nieuwste toestand bij overheid.nl op, met
   de WTI-verrijking (`BWB_IMPORT_WTI=true`). Er was geen andere selectie.
2. **Wat er werkelijk staat.** SPARQL op acceptatie: elke `bwb:Regeling` in een named graph `urn:bwb:graph:BWB…`.
   Uitkomst: precies de 22 regelingen uit `bwbIds`.
3. **Wat alleen verwijzingsdoel is.** Elke `bwb:verwijstNaar` naar `urn:bwb:BWB…` waarvan de regeling niet in de graaf
   staat, geteld per doelregeling: het aantal verwijzingen en het aantal regelingen waar ze vandaan komen. Zo'n doel
   heeft geen `rdf:type` (de importer maakt geen stubs, open-world). Uitkomst: **3.234 verwijzingen naar 389 regelingen**
   die niet geïmporteerd zijn. Dat staat los van de *open verwijzingen binnen* de geïmporteerde regelingen (2 na #1923).
4. **De referentielijst.** Regelingen die de Belastingdienst uitvoert of direct nodig heeft, met het BWB-id uit de
   SRU-zoekdienst van overheid.nl (`overheidbwb.titel`, exacte titel, geldig tot 9999-12-31 tenzij anders vermeld). Geen
   id is uit het hoofd ingevuld. Voor de 120 meest aangewezen open doelen is de titel op dezelfde manier opgehaald.
5. **De selectie getoetst.** Droogloop van de importer (`python main.py --droog`, met XSD, WTI, tekstverwijzingen en de
   SHACL- en dekkingspoort) over de hele nieuwe lijst.

## Wat er stond (22)

AWR, Invorderingswet 1990 met Uitvoeringsregeling en Leidraad Invordering 2008, Awb, Awir met Uitvoeringsregeling,
Mijnbouwwet, Wet IB 2001, Wet LB 1964, Wet Vpb 1969, Wet OB 1968, Kostenwet invordering rijksbelastingen, Successiewet
1956, Rv, Faillissementswet en BW Boek 1, 2, 3, 4, 6 en 7.

## De lijst staat nu in de importer

De importlijst staat niet meer in de bicep maar in **`tools/bwb-import/app/regelingen.txt`**, die de importer altijd
leest; de args van de job (`bwbIds`, ongewijzigd) komen er aanvullend bij, zonder dubbelen. Twee redenen: `deploy/azure`
blijft ongewijzigd, en een bicep-param komt pas binnen bij een infra-deploy. De lijst reist met het image mee. Na de uitrol
van bwb-import peilt de graafwacht (`--alleen-bij-verlies`, elk kwartier) dezelfde vereniging, ziet de nieuwe regelingen als
ontbrekend en importeert ze; `vul-graaf` doet hetzelfde meteen. `tools/bwb-import/tests/test_regelingen.py` toetst de lijst,
de vereniging en dat de graafwacht dezelfde lijst peilt als de import.

## Opgenomen: 42 regelingen erbij (22 → 64)

*Verw.* = verwijzingen vanuit de 22 die op de regeling (of een deel ervan) uitkomen; *bronnen* = uit hoeveel van de 22 ze
komen. Een uitvoeringsbesluit of -regeling verwijst naar zijn wet en zelden andersom, en een recente wet (box 3) wordt nog
door niets aangewezen. Een lage telling zegt daar dus weinig: de keuze volgt uit wat een BD-jurist actueel nodig heeft,
ook als een regeling tijdelijk is.

**Formeel belastingrecht en invordering**

| Regeling | BWB-id | Verw. | Bronnen | Waarom de BD hem nodig heeft |
|---|---|---:|---:|---|
| Uitvoeringsbesluit Invorderingswet 1990 | BWBR0004772 | 7 | 1 | De AMvB onder de Iw; wet en ministeriële regeling stonden er al |
| Uitvoeringsregeling Algemene wet inzake rijksbelastingen 1994 | BWBR0006736 | 2 | 1 | De ministeriële regeling onder de AWR |
| Uitvoeringsregeling Belastingdienst 2003 | BWBR0014506 | 2 | 1 | Bevoegdheden van inspecteur en ontvanger |
| Besluit Bestuurlijke Boeten Belastingdienst | BWBR0038145 | 0 | 0 | Beleidsregel bij de boeten in de AWR |
| Wet op de internationale bijstandsverlening bij de heffing van belastingen | BWBR0003954 | 11 | 1 | Gegevensuitwisseling en invorderingsbijstand |
| Belastingregeling voor het Koninkrijk | BWBR0002464 | 13 | 4 | Dubbele belasting binnen het Koninkrijk |
| Algemene termijnenwet | BWBR0002448 | 9 | 6 | Termijnen in AWR, Iw en Awb |

**Inkomstenbelasting, box 3 en loonheffingen**

| Regeling | BWB-id | Verw. | Bronnen | Waarom de BD hem nodig heeft |
|---|---|---:|---:|---|
| Uitvoeringsbesluit inkomstenbelasting 2001 | BWBR0012066 | 0 | 0 | AMvB onder de IB |
| Uitvoeringsregeling inkomstenbelasting 2001 | BWBR0012031 | 0 | 0 | Ministeriële regeling onder de IB |
| Wet rechtsherstel box 3 | BWBR0047699 | 0 | 0 | Box 3: het rechtsherstel na de uitspraken van de Hoge Raad; tijdelijk, maar actueel |
| Overbruggingswet box 3 | BWBR0047702 | 0 | 0 | Box 3 tot het nieuwe stelsel; tijdelijk, maar actueel |
| Wet tegenbewijsregeling box 3 | BWBR0051293 | 0 | 0 | Box 3: het tegenbewijs tegen het forfaitaire rendement |
| Box 3-besluit | BWBR0053081 | 0 | 0 | Beleidsregel bij box 3 |
| Uitvoeringsbesluit loonbelasting 1965 | BWBR0002489 | 1 | 1 | AMvB onder de LB |
| Uitvoeringsregeling loonbelasting 2011 | BWBR0028236 | 0 | 0 | Ministeriële regeling onder de LB |
| Wet financiering sociale verzekeringen | BWBR0017745 | 29 | 6 | Premies volks- en werknemersverzekeringen, geheven met de LB |
| Zorgverzekeringswet | BWBR0018450 | 57 | 10 | Inkomensafhankelijke bijdrage Zvw, geheven met LB en IB; het vaakst aangewezen |
| Wet vermindering afdracht loonbelasting en premie voor de volksverzekeringen | BWBR0007746 | 15 | 3 | Afdrachtvermindering in de LB |
| Wet tegemoetkomingen loondomein | BWBR0037522 | 0 | 0 | Tegemoetkomingen voor werkgevers in het loondomein |
| Wet waardering onroerende zaken | BWBR0007119 | 30 | 3 | De WOZ-waarde is grondslag in de IB (eigen woning, box 3) en de Successiewet |

**Winst, dividend en vermogen**

| Regeling | BWB-id | Verw. | Bronnen | Waarom de BD hem nodig heeft |
|---|---|---:|---:|---|
| Uitvoeringsbesluit vennootschapsbelasting 1971 | BWBR0002786 | 0 | 0 | AMvB onder de Vpb |
| Uitvoeringsbeschikking vennootschapsbelasting 1971 | BWBR0002784 | 0 | 0 | Ministeriële regeling onder de Vpb |
| Wet op de dividendbelasting 1965 | BWBR0002515 | 6 | 3 | Heffingswet |
| Wet bronbelasting 2021 | BWBR0042952 | 6 | 2 | Heffingswet |
| Wet minimumbelasting 2024 | BWBR0049111 | 6 | 2 | Heffingswet (Pijler 2) |
| Uitvoeringsregeling schenk- en erfbelasting | BWBR0027018 | 0 | 0 | Ministeriële regeling onder de Successiewet |
| Wet op belastingen van rechtsverkeer | BWBR0002740 | 8 | 4 | Overdrachtsbelasting en assurantiebelasting |

**Omzetbelasting, verbruik, auto en milieu**

| Regeling | BWB-id | Verw. | Bronnen | Waarom de BD hem nodig heeft |
|---|---|---:|---:|---|
| Uitvoeringsbeschikking omzetbelasting 1968 | BWBR0002634 | 0 | 0 | Ministeriële regeling onder de OB |
| Wet op de belasting van personenauto's en motorrijwielen 1992 | BWBR0005806 | 14 | 5 | Heffingswet (bpm) |
| Wet op de motorrijtuigenbelasting 1994 | BWBR0006324 | 3 | 1 | Heffingswet (mrb) |
| Wet op de accijns | BWBR0005251 | 5 | 2 | Heffingswet (Douane) |
| Wet op de verbruiksbelasting van alcoholvrije dranken | BWBR0005802 | 2 | 2 | Heffingswet (Douane) |
| Wet belastingen op milieugrondslag | BWBR0007168 | 13 | 5 | Energiebelasting, afvalstoffen-, water-, kolen- en vliegbelasting |
| Wet op de kansspelbelasting | BWBR0002359 | 2 | 2 | Heffingswet |
| Wet bankenbelasting | BWBR0031796 | 0 | 0 | Heffingswet |

**Douane**

| Regeling | BWB-id | Verw. | Bronnen | Waarom de BD hem nodig heeft |
|---|---|---:|---:|---|
| Algemene douanewet | BWBR0023746 | 23 | 4 | Heffing en invordering van douanerechten en het nationale douanerecht |

**Toeslagen**

| Regeling | BWB-id | Verw. | Bronnen | Waarom de BD hem nodig heeft |
|---|---|---:|---:|---|
| Uitvoeringsbesluit Algemene wet inkomensafhankelijke regelingen | BWBR0018707 | 1 | 1 | De AMvB onder de Awir |
| Wet op de huurtoeslag | BWBR0008659 | 28 | 8 | Toeslagwet onder de Awir |
| Wet op de zorgtoeslag | BWBR0018451 | 16 | 6 | Toeslagwet onder de Awir |
| Wet kinderopvang | BWBR0017017 | 21 | 7 | Kinderopvangtoeslag |
| Wet op het kindgebonden budget | BWBR0022751 | 14 | 6 | Toeslagwet onder de Awir |
| Wet hersteloperatie toeslagen | BWBR0047436 | 40 | 3 | Herstel, compensatie en kwijtschelding voor gedupeerden |

## Nog niet: ze halen de importpoort niet

Vier regelingen uit de referentielijst haalden in de droogloop de importpoort niet. Een poort die aanslaat geeft exitcode
2, en dan wordt de wekelijkse job rood (en de graafwacht na elke herstart). Eerst moeten de lezer of de shapes worden
aangepast; daarna kunnen ze in de lijst.

| Regeling | BWB-id | Wat de poort zag |
|---|---|---|
| Besluit Fiscaal Bestuursrecht | BWBR0048958 | `circulaire-tekst/tekst` is onbekende structuur; dekking 99,0% (541 tekens mist) |
| Uitvoeringsbesluit omzetbelasting 1968 | BWBR0002633 | dekking 98,2% (1.079 tekens mist) |
| Algemeen douanebesluit | BWBR0024235 | SHACL: een ondertekenaar zonder `naam` (2 vormfouten); dekking 100% |
| Algemene douaneregeling | BWBR0024291 | `bijlage/divisie` overgeslagen; dekking 102,3% |

## Bewust niet

| Regeling | BWB-id | Waarom niet |
|---|---|---|
| Uitvoeringsbesluit/-regeling accijns, mrb, bpm, BRV, Wbm | BWBR0005360, BWBR0005355, BWBR0007311, BWBR0007308, BWBR0005807, BWBR0005813, BWBR0002770, BWBR0007159 | Een volgende stap: hun wetten staan er nu, en ze worden nergens aangewezen |
| Besluit kinderopvangtoeslag, Besluit op de huurtoeslag | BWBR0017321, BWBR0008763 | Idem, onder de toeslagwetten |
| Besluit Bestuurlijke Boeten Douane | BWBR0050041 | Idem, na de Algemene douanewet |
| Belastingregeling voor het land Nederland | BWBR0029675 | Klein, twee verwijzingen |
| Wet belasting zware motorrijtuigen | BWBR0007678 | Volgens de BWB geldig tot 30 juni 2026 |
| Wet verhuurderheffing | BWBR0033645 | Afgeschaft |
| Wet vrachtwagenheffing | BWBR0047082 | Nieuw; alleen vanuit de Awb aangewezen |
| Sanctiewet 1977 | BWBR0003296 | Douane handhaaft, maar heft niet |
| Gerechtsdeurwaarderswet | BWBR0012197 | De belastingdeurwaarder werkt onder de Iw |
| Wet aanpak fraude toeslagen en fiscaliteit | BWBR0034496 | Wijzigingswet; de inhoud staat in de gewijzigde wetten |
| Uitvoeringsregeling Successiewet 1956, Douanebesluit, Douaneregeling | BWBR0003746, BWBR0007925, BWBR0008032 | Vervallen; hun opvolgers staan in de lijst |

## De meest aangewezen open doelen (niet BD-specifiek)

De 389 ontbrekende doelregelingen zijn voor het grootste deel geen BD-regelingen: ze worden aangewezen vanuit het BW,
Rv, de Faillissementswet en de Awb. De top tien:

| Regeling | BWB-id | Verw. | Bronnen | Oordeel |
|---|---|---:|---:|---|
| Wet op het financieel toezicht | BWBR0020368 | 341 | 14 | Niet BD; zeer groot (geheugen) |
| Omgevingswet | BWBR0037885 | 99 | 4 | Niet BD |
| Burgerlijk Wetboek Boek 8 | BWBR0005034 | 92 | 5 | Bewust weggelaten in #1911 (groot) |
| Wet werk en bijstand (Participatiewet) | BWBR0015703 | 83 | 9 | Niet BD (gemeenten) |
| Algemene Ouderdomswet | BWBR0002221 | 74 | 7 | SVB; de BD heft alleen de premie, via de Wfsv |
| Pensioenwet | BWBR0020809 | 59 | 9 | Niet BD; raakt de LB indirect |
| Zorgverzekeringswet | BWBR0018450 | 57 | 10 | **BD: opgenomen** |
| Telecommunicatiewet | BWBR0009950 | 57 | 1 | Niet BD |
| Gemeentewet | BWBR0005416 | 48 | 6 | Gemeentelijke belastingen; niet de BD |
| Wet rol werknemers bij de Europese vennootschap | BWBR0018115 | 48 | 2 | Niet BD |

Verder in de top 120 met een BD-band, nu allemaal opgenomen: Wet hersteloperatie toeslagen (40), Wet waardering onroerende zaken (30), Wfsv
(29), Wet op de huurtoeslag (28), Algemene douanewet (23), Wet kinderopvang (21), Wet op de zorgtoeslag (16), Wet
vermindering afdracht (15), bpm (14), Wet op het kindgebonden budget (14), Belastingregeling voor het Koninkrijk (13), Wet
belastingen op milieugrondslag (13), WIB (11), Algemene termijnenwet (9), Wet op belastingen van rechtsverkeer (8),
Uitvoeringsbesluit Iw 1990 (7), Wet bronbelasting 2021 (6), Wet op de dividendbelasting 1965 (6) en Wet minimumbelasting
2024 (6). De ruwe lijst staat in [`open-doelen-top120.tsv`](open-doelen-top120.tsv).

## Droogloop van de lijst

Lokaal, met de instellingen van de import-job (`BWB_IMPORT_WTI`, `BWB_VALIDATE_XSD`, `BWB_DETECT_TEKSTUELE_REFS` aan,
`BWB_MIN_DEKKING` 0,995), zonder args: de vaste lijst.

| | 38 (eerste versie van deze PR) | 68 (met de vier hierboven) | **64 (de lijst)** |
|---|---|---|---|
| Exitcode | 0 (na de parserfix) | 2: de poort op vier regelingen | **0** |
| XSD | 38 van 38 geldig | | **64 van 64 geldig** |
| Vorm (SHACL) | 38 van 38 conform | 2 vormfouten (Algemeen douanebesluit) | **64 van 64 conform** |
| Piekgeheugen na schrijven | 657 MB | 752 MB | **725 MB** |
| Duur (uit de cache) | 5 min 20 s | 3 min 54 s | **3 min 39 s** |

**Omvang.** De 42 nieuwe regelingen hebben samen 2.574 artikelen, 4.847 leden en 2,45 miljoen tekens, tegen 7.944
artikelen, 16.055 leden en 7,20 miljoen tekens voor de huidige 22: **+32% artikelen en +34% tekst**. Het geheugen blijft
onder de 1 GiB van de graafwacht (725 MB). Op Azure heeft de graafwacht 0,5 vCPU en een `replicaTimeout` van 1800 s, de
import-job 1 vCPU en 3600 s: de duur van de eerste import na de uitrol is het meetpunt om in de gaten te houden.

**De parserfix.** De eerste droogloop eindigde met exitcode 2: de Algemene douanewet kwam op 98,5%. De bijlage heeft een
divisie "B. Nationale regelgeving", een kop met alleen een titel en een lijst van zestig wetten. Zo'n divisie zonder label
en zonder artikelen is tekst van de bijlage (`_is_tekstdivisie`), maar de tekst van de bijlage sluit `li` uit en
`_parse_onderdelen` las alleen de lijsten direct onder de bijlage. Nu leest `_parse_onderdelen` ook de lijsten in een
tekstdivisie (`packages/bronmodel/bronmodel/bwb/parser.py`, test in `tools/bwb-import/tests/test_bijlagen.py`). In de 22
die er stonden, kwam dit niet voor: hun Turtle bleef byte-gelijk.

## Lex en een regeling buiten de graaf

Acceptatie, 28 nov 2026: op "wat kun je vinden over box 3" antwoordde Lex dat de Wet rechtsherstel box 3 en de
Overbruggingswet box 3 niet in de kennisgraaf staan, "ik kan die regelingen hier niet opzoeken of citeren", terwijl
*Wetgeving buiten de kennisgraaf* (`wetgeving_live`) aanstond. Het verloop:

1. De vraag noemt geen regeling, dus de herkenning vóór het model (`supervisie._buiten_graaf`, die de vraag leest) gaf
   niets, en het plan kreeg geen REGELINGEN BUITEN DE KENNISGRAAF.
2. Het eerste antwoord noemde de twee wetten uit eigen kennis. De controle zag ze als regeling die nergens vandaan komt
   (`beweringen`), en de correctie zei: "haal het op met de tools en noem de bron, of laat het weg".
3. Het model zocht met `search_wetgeving` en `list_regelingen` in de graaf, vond ze niet, en schreef dat het ze niet kon
   opzoeken. `zoek_regelingen` of `get_wettekst` riep het niet aan.

Het profiel (`centraal` noemt `wetgeving_live`) en de toolbeschrijving waren niet de oorzaak: de correctie wees niet naar
de connector. De fix is generiek:

- **De correctie zoekt de regeling zelf op** (`antwoord._regelingen_buiten_graaf`): noemt de controle een regeling als
  bewering en staat de connector aan, dan draait de code dezelfde herkenning op het antwoord en geeft het BWB-id en de
  leestool mee (`buiten_graaf.plan_regel`); een naam die het Basiswettenbestand niet kent, moet weg. Met de connector uit
  gaat er niets naar overheid.nl.
- **Een titel die de vorm te kort knipt** ("Overbruggingswet" uit "de Overbruggingswet box 3") vindt de regeling waarvan
  de hele titel in de tekst staat, als dat er precies één is (`buiten_graaf.genoemd`). En een leesteken achter een naam
  ("de Wet tegenbewijsregeling box 3.") hoort niet bij de titel (`_kandidaten`).

Tests in `tools/graph-qa/tests/connectors/test_wetgeving_live_routes.py`, tegen opnames van de SRU van overheid.nl. Na de
import staan de box 3-wetten in de graaf; de fix geldt voor elke regeling die er niet in staat.

## Kan Lex 64 regelingen aan?

Gekeken naar wat in graph-qa meegroeit met het aantal regelingen:

- **Geen vaste lijst in een prompt.** Geen prompt en geen toolschema noemt de regelingen. Het lijstcommando `/regelingen`
  (`agent/lijsten.py`, `queries.regelingen_overzicht`) heeft LIMIT 201, en `list_regelingen` pagineert (hoogstens 200).
  De namen in de bronnenlijst (`agent/regelingnamen.py`) komen per beurt uit één query over alleen de genoemde id's.
- **Elke zoektool is begrensd en pagineert** (`agent/graph/queries.py`: zoeken hoogstens 50 per pagina, verwijzingen en
  context hoogstens 200). Een beurt krijgt dus niet meer tokens doordat de graaf groter is.
- **De bronselectie is begrensd** op 120 kandidaten per deelvraag en 200 per werkgebied (`agent/deelvraag_keuze.py`),
  en een werkgebied zoekt binnen zijn eigen zoekbereik.
- **Wat wel kan verschuiven is de rangschikking.** Bij een algemene zoekterm ("termijn", "aanslag", "toeslag") komen er
  meer kandidaten uit andere regelingen, zodat een kernbepaling lager in een begrensde lijst kan zakken. Dat breekt niets,
  maar de kwaliteit van de bronselectie moet na de import opnieuw gemeten worden: dezelfde tien sets van de bronselectie
  (meetlogboek, 18 nov 2026) tegen de nieuwe graaf. Met 22 regelingen was het na de keten 138 van 172.
- **De similarity-index** (`bwb_similarity`) groeit met de tekst mee (+34%) en wordt door de importer opnieuw
  opgebouwd; valt dat uit, dan degradeert `semantic_search` naar `search_wetgeving`.
- **Verwijzingen naar de nieuwe regelingen landen vanzelf.** De getelde verwijzingen zijn getagd in de bron (`extref`
  met een BWB-id) en wijzen nu al naar de IRI's die de import vult. Ongetagde tekstverwijzingen ("artikel 2 Wet BPM 1992")
  herkent de detector alleen voor de afkortingen in `packages/bronmodel/bronmodel/bwb/afkortingen.py`, en die lijst is
  bewust klein (ook de Wet IB 2001 staat er niet in). Daar verandert deze PR niets aan.
