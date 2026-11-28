# Welke regelingen van de Belastingdienst ontbreken in de kennisgraaf? (29 nov 2026)

Soort: *meting* (zie [`../../../README.md`](../../../README.md)) · Code: `f26718eb` (master) · Graaf: acceptatie, repository
`inning`, gelezen op 29 nov 2026 · Tokens: 0 (geen model)

## Vraag

Welke regelingen die de Belastingdienst (met Toeslagen en Douane) uitvoert of direct nodig heeft, staan nog niet in de
BWB-kennisgraaf? En welke daarvan worden vanuit de regelingen die er al staan het vaakst aangewezen?

## Methode

1. **Wat de import kiest.** De regelingen staan in `bwbIds` in `deploy/azure/main.bicep`; de import-job en de graafwacht
   krijgen dezelfde lijst. Per regeling haalt de importer de nieuwste toestand bij overheid.nl op, met de WTI-verrijking
   (`BWB_IMPORT_WTI=true`). Er is geen andere selectie: een regeling die niet in de lijst staat, komt niet in de graaf.
2. **Wat er werkelijk staat.** SPARQL op acceptatie: elke `bwb:Regeling` in een named graph `urn:bwb:graph:BWB…`.
   Uitkomst: precies de 22 regelingen uit `bwbIds`.
3. **Wat alleen verwijzingsdoel is.** Elke `bwb:verwijstNaar` naar `urn:bwb:BWB…` waarvan de regeling niet in de graaf
   staat, geteld per doelregeling: het aantal verwijzingen en het aantal regelingen waar ze vandaan komen. Zo'n doel
   heeft geen `rdf:type` (de importer maakt geen stubs, open-world). Uitkomst: **3.234 verwijzingen naar 389 regelingen**
   die niet geïmporteerd zijn. Dat staat los van de *open verwijzingen binnen* de geïmporteerde regelingen (2 na #1923).
4. **De referentielijst.** 62 regelingen die de Belastingdienst uitvoert of direct nodig heeft, met het BWB-id uit de
   SRU-zoekdienst van overheid.nl (`overheidbwb.titel`, exacte titel, geldig tot 9999-12-31 tenzij anders vermeld). Geen
   id is uit het hoofd ingevuld. Voor de 120 meest aangewezen open doelen is de titel op dezelfde manier opgehaald.
5. **De selectie getoetst.** Droogloop van de importer (`python main.py --droog`, met XSD, WTI, tekstverwijzingen en de
   SHACL- en dekkingspoort) over de huidige 22 plus de 16 regelingen met prioriteit *hoog*.

## Wat er staat (22)

AWR, Invorderingswet 1990 met Uitvoeringsregeling en Leidraad Invordering 2008, Awb, Awir met Uitvoeringsregeling,
Mijnbouwwet, Wet IB 2001, Wet LB 1964, Wet Vpb 1969, Wet OB 1968, Kostenwet invordering rijksbelastingen, Successiewet
1956, Rv, Faillissementswet en BW Boek 1, 2, 3, 4, 6 en 7.

## De referentielijst tegen de graaf

*Verw.* = verwijzingen vanuit de 22 die op de regeling (of een deel ervan) uitkomen; *bronnen* = uit hoeveel van de 22
ze komen. Een uitvoeringsbesluit of -regeling verwijst naar zijn wet en zelden andersom, dus daar zegt een lage telling
weinig: hun prioriteit volgt uit de inhoud, niet uit het getal.

### Hoog: in deze PR naar `bwbIds`

| Regeling | BWB-id | Verw. | Bronnen | Waarom de BD hem nodig heeft |
|---|---|---:|---:|---|
| Zorgverzekeringswet | BWBR0018450 | 57 | 10 | De inkomensafhankelijke bijdrage Zvw wordt met de loon- en inkomstenheffing geheven en ingevorderd; de Iw, de Leidraad, de LB en de IB wijzen er het vaakst naar van alle ontbrekende BD-regelingen |
| Wet hersteloperatie toeslagen | BWBR0047436 | 40 | 3 | Toeslagen: herstel, compensatie en de kwijtschelding van schulden van gedupeerden (Iw, Awb, Uitvoeringsregeling Awir) |
| Wet financiering sociale verzekeringen | BWBR0017745 | 29 | 6 | Premieheffing volksverzekeringen en werknemersverzekeringen loopt via de BD; de Iw en de LB verwijzen ernaar |
| Wet op de huurtoeslag | BWBR0008659 | 28 | 8 | Toeslagwet onder de Awir |
| Algemene douanewet | BWBR0023746 | 23 | 4 | Douane: heffing en invordering van douanerechten en het nationale douanerecht; de Iw en de Wet OB wijzen ernaar |
| Wet kinderopvang | BWBR0017017 | 21 | 7 | Kinderopvangtoeslag (Toeslagen) |
| Wet op de zorgtoeslag | BWBR0018451 | 16 | 6 | Toeslagwet onder de Awir |
| Wet op de belasting van personenauto's en motorrijwielen 1992 | BWBR0005806 | 14 | 5 | Heffingswet (bpm) |
| Wet op het kindgebonden budget | BWBR0022751 | 14 | 6 | Toeslagwet onder de Awir |
| Wet belastingen op milieugrondslag | BWBR0007168 | 13 | 5 | Heffingswet (energiebelasting, afvalstoffen-, water-, kolen- en vliegbelasting) |
| Algemene termijnenwet | BWBR0002448 | 9 | 6 | Termijnen in AWR, Iw en Awb; klein |
| Wet op belastingen van rechtsverkeer | BWBR0002740 | 8 | 4 | Heffingswet (overdrachtsbelasting, assurantiebelasting) |
| Uitvoeringsbesluit Invorderingswet 1990 | BWBR0004772 | 7 | 1 | De AMvB onder de Iw; wet en ministeriële regeling staan er al, dit besluit ontbreekt in de invorderingskern |
| Wet op de dividendbelasting 1965 | BWBR0002515 | 6 | 3 | Heffingswet |
| Wet op de accijns | BWBR0005251 | 5 | 2 | Heffingswet (Douane) |
| Wet op de motorrijtuigenbelasting 1994 | BWBR0006324 | 3 | 1 | Heffingswet (mrb) |

### Middel: een volgende stap

| Regeling | BWB-id | Verw. | Bronnen | Waarom |
|---|---|---:|---:|---|
| Wet waardering onroerende zaken | BWBR0007119 | 30 | 3 | Uitgevoerd door gemeenten, maar de WOZ-waarde is grondslag in de IB (eigen woning, box 3) en de Successiewet |
| Wet vermindering afdracht loonbelasting en premie voor de volksverzekeringen | BWBR0007746 | 15 | 3 | Afdrachtvermindering in de LB |
| Belastingregeling voor het Koninkrijk | BWBR0002464 | 13 | 4 | Dubbele belasting binnen het Koninkrijk (AWR, Iw, IB, Vpb) |
| Wet op de internationale bijstandsverlening bij de heffing van belastingen | BWBR0003954 | 11 | 1 | Gegevensuitwisseling en invorderingsbijstand (AWR) |
| Wet bronbelasting 2021 | BWBR0042952 | 6 | 2 | Heffingswet |
| Wet minimumbelasting 2024 | BWBR0049111 | 6 | 2 | Heffingswet (Pijler 2); groot |
| Uitvoeringsregeling Algemene wet inzake rijksbelastingen 1994 | BWBR0006736 | 2 | 1 | De ministeriële regeling onder de AWR |
| Uitvoeringsregeling Belastingdienst 2003 | BWBR0014506 | 2 | 1 | Bevoegdheden en organisatie van de inspecteur en de ontvanger |
| Uitvoeringsbesluit Algemene wet inkomensafhankelijke regelingen | BWBR0018707 | 1 | 1 | De AMvB onder de Awir |
| Besluit Bestuurlijke Boeten Belastingdienst | BWBR0038145 | 0 | 0 | Beleidsregel bij de boeten in de AWR |
| Besluit Fiscaal Bestuursrecht | BWBR0048958 | 0 | 0 | Beleidsregel bij de AWR (bezwaar, ambtshalve vermindering) |
| Uitvoeringsbesluit inkomstenbelasting 2001 | BWBR0012066 | 0 | 0 | AMvB onder de IB |
| Uitvoeringsregeling inkomstenbelasting 2001 | BWBR0012031 | 0 | 0 | Ministeriële regeling onder de IB |
| Uitvoeringsbesluit loonbelasting 1965 | BWBR0002489 | 1 | 1 | AMvB onder de LB |
| Uitvoeringsregeling loonbelasting 2011 | BWBR0028236 | 0 | 0 | Ministeriële regeling onder de LB |
| Uitvoeringsbesluit omzetbelasting 1968 | BWBR0002633 | 0 | 0 | AMvB onder de OB |
| Uitvoeringsbeschikking omzetbelasting 1968 | BWBR0002634 | 0 | 0 | Ministeriële regeling onder de OB |
| Uitvoeringsbesluit vennootschapsbelasting 1971 | BWBR0002786 | 0 | 0 | AMvB onder de Vpb |
| Uitvoeringsbeschikking vennootschapsbelasting 1971 | BWBR0002784 | 0 | 0 | Ministeriële regeling onder de Vpb |
| Uitvoeringsregeling schenk- en erfbelasting | BWBR0027018 | 0 | 0 | Ministeriële regeling onder de Successiewet (de *Uitvoeringsregeling Successiewet 1956*, BWBR0003746, geldt tot 2009) |
| Algemeen douanebesluit | BWBR0024235 | 0 | 0 | AMvB onder de Algemene douanewet (het *Douanebesluit*, BWBR0007925, geldt tot 2008) |
| Algemene douaneregeling | BWBR0024291 | 0 | 0 | Ministeriële regeling onder de Algemene douanewet (de *Douaneregeling*, BWBR0008032, geldt tot 2008) |
| Besluit op de huurtoeslag | BWBR0008763 | 0 | 0 | AMvB onder de Wet op de huurtoeslag |
| Besluit kinderopvangtoeslag | BWBR0017321 | 0 | 0 | AMvB onder de Wet kinderopvang |

De uitvoeringsbesluiten en -regelingen per heffingswet horen pas in de graaf als hun wet er staat; voor IB, LB, Vpb en OB
is dat al zo, dus die zijn de eerste kandidaten van deze groep.

### Laag

| Regeling | BWB-id | Verw. | Bronnen | Waarom laag |
|---|---|---:|---:|---|
| Uitvoeringsbesluit/-regeling accijns | BWBR0005360 / BWBR0005355 | 0 | 0 | Pas zinvol na de Wet op de accijns |
| Uitvoeringsbesluit motorrijtuigenbelasting 1994 / Uitvoeringsregeling mrb 1994 | BWBR0007311 / BWBR0007308 | 0 | 0 | Idem, na de mrb |
| Uitvoeringsbesluit/-regeling bpm 1992 | BWBR0005807 / BWBR0005813 | 0 | 0 | Idem, na de bpm |
| Uitvoeringsbesluit belastingen van rechtsverkeer | BWBR0002770 | 0 | 0 | Idem |
| Uitvoeringsregeling belastingen op milieugrondslag | BWBR0007159 | 0 | 0 | Idem |
| Wet op de verbruiksbelasting van alcoholvrije dranken | BWBR0005802 | 2 | 2 | Kleine heffingswet (Douane) |
| Wet op de kansspelbelasting | BWBR0002359 | 2 | 2 | Kleine heffingswet |
| Wet bankenbelasting | BWBR0031796 | 0 | 0 | Kleine heffingswet |
| Wet vrachtwagenheffing | BWBR0047082 | 4 | 1 | Nieuw; alleen vanuit de Awb aangewezen |
| Wet belasting zware motorrijtuigen | BWBR0007678 | 0 | 0 | Volgens de BWB geldig tot 30 juni 2026 |
| Wet verhuurderheffing | BWBR0033645 | 0 | 0 | Afgeschaft |
| Sanctiewet 1977 | BWBR0003296 | 4 | 1 | Douane handhaaft, maar heft niet |
| Gerechtsdeurwaarderswet | BWBR0012197 | 3 | 2 | De belastingdeurwaarder werkt onder de Iw, niet onder deze wet |
| Wet tegemoetkomingen loondomein | BWBR0037522 | 0 | 0 | Tegemoetkomingen voor werkgevers; niet aangewezen vanuit de graaf |
| Wet rechtsherstel box 3 | BWBR0047699 | 0 | 0 | Tijdelijk |
| Wet aanpak fraude toeslagen en fiscaliteit | BWBR0034496 | 0 | 0 | Wijzigingswet; de inhoud staat in de gewijzigde wetten |
| Besluit Bestuurlijke Boeten Douane | BWBR0050041 | 0 | 0 | Beleidsregel; na de Algemene douanewet |
| Belastingregeling voor het land Nederland | BWBR0029675 | 2 | 2 | Klein |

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
| Zorgverzekeringswet | BWBR0018450 | 57 | 10 | **BD, hoog** |
| Telecommunicatiewet | BWBR0009950 | 57 | 1 | Niet BD |
| Gemeentewet | BWBR0005416 | 48 | 6 | Gemeentelijke belastingen; niet de BD |
| Wet rol werknemers bij de Europese vennootschap | BWBR0018115 | 48 | 2 | Niet BD |

Verder in de top 120 met een BD-band: Wet hersteloperatie toeslagen (40), Wet waardering onroerende zaken (30), Wfsv
(29), Wet op de huurtoeslag (28), Algemene douanewet (23), Wet kinderopvang (21), Wet op de zorgtoeslag (16), Wet
vermindering afdracht (15), bpm (14), Wet op het kindgebonden budget (14), Belastingregeling voor het Koninkrijk (13), Wet
belastingen op milieugrondslag (13), WIB (11), Algemene termijnenwet (9), Wet op belastingen van rechtsverkeer (8),
Uitvoeringsbesluit Iw 1990 (7), Wet bronbelasting 2021 (6), Wet op de dividendbelasting 1965 (6) en Wet minimumbelasting
2024 (6). De ruwe lijst staat in [`open-doelen-top120.tsv`](open-doelen-top120.tsv).

## Droogloop van de selectie

Twee droogloops over de 38 regelingen (de huidige 22 plus de zestien hieronder), lokaal, met de instellingen van de
import-job (`BWB_IMPORT_WTI`, `BWB_VALIDATE_XSD`, `BWB_DETECT_TEKSTUELE_REFS` aan, `BWB_MIN_DEKKING` 0,995).

| | Eerste droogloop (`f26718eb`) | Na de parserfix |
|---|---|---|
| Exitcode | **2**: de importpoort sloeg aan op de Algemene douanewet | **0** |
| Algemene douanewet | dekking 98,5%, er ontbreken 1.642 tekens | 100,0% |
| XSD | 38 van 38 geldig | 38 van 38 geldig |
| Vorm (SHACL) | — | 38 van 38 conform |
| Piekgeheugen (na schrijven) | 659 MB | 657 MB |
| De huidige 22 regelingen | — | Turtle byte-gelijk aan de eerste droogloop |

**De parserfix.** De bijlage van de Algemene douanewet heeft een divisie "B. Nationale regelgeving": een kop met alleen
een titel en een lijst van zestig wetten. Zo'n divisie zonder label en zonder artikelen is tekst van de bijlage
(`_is_tekstdivisie`, ingevoerd voor de "Algemene aantekening" van de Wet OB), maar de tekst van de bijlage sluit `li`
uit en `_parse_onderdelen` las alleen de lijsten die direct onder de bijlage staan. De lijst viel dus stil weg. Nu leest
`_parse_onderdelen` ook de lijsten in een tekstdivisie (`packages/bronmodel/bronmodel/bwb/parser.py`), met een test in
`tools/bwb-import/tests/test_bijlagen.py`. In de huidige 22 regelingen komt dit niet voor: hun Turtle is byte-gelijk.

**Omvang.** De zestien regelingen hebben samen 1.471 artikelen, 2.791 leden en 1,17 miljoen tekens, tegen 7.944
artikelen, 16.055 leden en 7,20 miljoen tekens voor de huidige 22: **+19% artikelen en +16% tekst**. Dat is een kleinere
stap dan die van 14 naar 22 regelingen (#1911, de BW-boeken). Het geheugen blijft onder de 1 GiB van de graafwacht
(657 MB; met 22 regelingen 598 MB volgens #1911). De droogloop uit de cache duurde lokaal 5 min 20 s (verzamelen 1 min 8
s, bouwen en meten 4 min 12 s). Op Azure heeft de graafwacht 0,5 vCPU en een `replicaTimeout` van 1800 s: de duur
van de eerste `vul-graaf` na de uitrol is het meetpunt om in de gaten te houden.

Per nieuwe regeling (droogloop na de fix):

| Regeling | Artikelen | Leden | Tekens | Dekking |
|---|---:|---:|---:|---:|
| Wet op de dividendbelasting 1965 | 29 | 95 | 60.386 | 100,0% |
| Wet op belastingen van rechtsverkeer | 64 | 104 | 57.148 | 100,0% |
| Wet BPM 1992 | 59 | 131 | 57.298 | 100,1% |
| Wet MRB 1994 | 106 | 134 | 56.569 | 101,5% |
| Wet op de accijns | 162 | 361 | 123.165 | 100,0% |
| Wet belastingen op milieugrondslag | 146 | 277 | 116.426 | 100,0% |
| Wet op de huurtoeslag | 80 | 50 | 20.002 | 100,0% |
| Wet op de zorgtoeslag | 9 | 23 | 8.210 | 100,0% |
| Wet kinderopvang | 174 | 236 | 104.067 | 100,0% |
| Wet op het kindgebonden budget | 13 | 33 | 9.336 | 100,0% |
| Wet hersteloperatie toeslagen | 109 | 304 | 155.350 | 100,0% |
| Zorgverzekeringswet | 175 | 494 | 151.213 | 100,0% |
| Wet financiering sociale verzekeringen | 183 | 255 | 132.222 | 100,0% |
| Algemene douanewet | 138 | 267 | 106.067 | 100,0% |
| Algemene termijnenwet | 8 | 7 | 1.902 | 100,0% |
| Uitvoeringsbesluit Invorderingswet 1990 | 16 | 20 | 9.363 | 100,0% |

Een dekking boven 100% (mrb, bpm) betekent dat de graaf iets meer tekst telt dan de meting in de bron; de poort ziet
dat niet als tekort. Waar het verschil zit, is niet uitgezocht.

## Kan Lex 38 regelingen aan?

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
  maar de kwaliteit van de bronselectie moet na de uitrol opnieuw gemeten worden: dezelfde tien sets van de
  bronselectie (meetlogboek, 18 nov 2026) tegen de nieuwe graaf. Met 22 regelingen was het na de keten 138 van 172.
- **De similarity-index** (`bwb_similarity`) groeit met de tekst mee (+16%) en wordt door de importer opnieuw
  opgebouwd; valt dat uit, dan degradeert `semantic_search` naar `search_wetgeving`.
- **Verwijzingen naar de nieuwe regelingen landen vanzelf.** De getelde verwijzingen zijn getagd in de bron (`extref`
  met een BWB-id) en wijzen nu al naar de IRI's die de import vult: na `vul-graaf` hebben ze een doel, zonder
  codewijziging. Ongetagde tekstverwijzingen ("artikel 2 Wet BPM 1992") herkent de detector alleen voor de afkortingen
  in `packages/bronmodel/bronmodel/bwb/afkortingen.py`, en die lijst is bewust klein (ook de Wet IB 2001 staat er niet
  in). Daar verandert deze PR niets aan.

## Keuzes

- **Hoog = wat de BD zelf heft, int of toekent, en wat de graaf al het vaakst aanwijst.** De ontbrekende formele
  heffingswetten (dividend, rechtsverkeer, bpm, mrb, accijns, milieubelastingen), de vier toeslagwetten met de Wet
  hersteloperatie toeslagen, de Algemene douanewet, de Zvw en de Wfsv (de bijdrage en de premies die met de LB en de IB
  meegaan), de Algemene termijnenwet en het Uitvoeringsbesluit Iw 1990. Zestien regelingen; daarmee staat de graaf op 38.
- **Uitvoeringsbesluiten en -regelingen in een volgende stap.** Ze zijn talrijk (twee per heffingswet), worden vanuit de
  graaf bijna niet aangewezen, en verdubbelen anders in één keer de omvang. Eerst die onder IB, LB, Vpb en OB.
- **Niet-BD-regelingen met veel verwijzingen blijven buiten** (Wft, Omgevingswet, BW Boek 8, sociale zekerheid): ze maken
  de graaf groot zonder dat de BD ze uitvoert. Een verwijzing ernaar blijft gewoon open (open-world) en de connector
  *Wetgeving buiten de kennisgraaf* leest zo'n regeling live.
- **Vervallen regelingen niet**: de Wet belasting zware motorrijtuigen (tot 30 juni 2026), de Wet verhuurderheffing, het
  Douanebesluit en de Douaneregeling (tot 2008) en de Uitvoeringsregeling Successiewet 1956 (tot 2009). Hun opvolgers staan
  in de lijst.
