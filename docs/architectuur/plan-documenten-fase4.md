# Plan: eigen documenten, fase 4

Soort: *plan* (zie [`../README.md`](../README.md)) · 2 december 2026 · hoort bij [ADR-019](adr-019-documenten-uploaden.md)

Fase 1–3 staan op acceptatie, en twee nametingen zijn gedaan. Afbeeldingen worden gesignaleerd, en het paginabeeld (fase 6)
is al naar voren gehaald. Fase 4 heeft vier delen. Elk deel wordt een eigen PR met een eigen toets; ze komen samen in een
bundel.

## Volgorde

| Stap | Wat | Waarom eerst of later |
|---|---|---|
| **4a** | Opschonen na verwijderen (D8.2) | Een belofte uit de ADR en de melding bij het uploaden. Voorwaarde voor productie. |
| **4b** | Virusscan (K6) | Voorwaarde om de proefvlag breder te zetten. Infra: een eigen container app. |
| **4c** | TXT en MD, daarna DOCX, in blokken (`doc:<id>:b<n>`) | Gevraagde formaten (K10); er verandert een contract (vindplaats, venster). |
| **4d** | Structuurlaag (koppen, tabellen) | Pas na een meting. Tabellen in een afbeelding leest Lex nu al via het paginabeeld. |

## 4a. Opschonen na verwijderen (D8.2)

**Wat er nu na verwijderen blijft staan.** De api wist het bestand, de pagina's, het gebruik en de chunks, en laat een
grafsteen achter. De tekst van het document staat dan nog op vier andere plekken, steeds in de gesprekken waarin Lex het
document las:

1. de checkpoints van LangGraph (graph-qa, `AsyncPostgresSaver`): de toolresultaten in `messages`, met kop
   `[document <id> · p. <n>]`, in elke versie van de thread, niet alleen de laatste;
2. het bronregister in de state (`State.bronregister`), dat over beurten heen toolresultaten bewaart;
3. de events van de runs (`agent_run_events`): het `tool_execution`-event en de bronnen met `start`/`eind`;
4. de bewaarde berichten in de api (`berichten`): de bronnen met `doc:<id>:p<n>` en de antwoordtekst zelf, met de
   citaten.

**Welke gesprekken.** Niet alleen de gesprekken waaraan het document nu hangt. Ook een gesprek waarvan het eerder
losgemaakt is, kan de tekst dragen. De audit kent elk `gekoppeld` met het gesprek-id: dat is de lijst.

**Ontwerp.**

- **api, in de transactie van het verwijderen**:
  - de bronnen `doc:<id>…` in de berichten worden een grafsteen (`brontype: document`, `verwijderd_op`, zonder `start`,
    `eind` of passage);
  - de citaten in de antwoordtekst gaan eruit (K8, zie *Besluit 1*);
  - een opschoonopdracht per gesprek in een outbox-tabel.
- **graph-qa haalt de opdrachten op** (`GET /v1/opschoning/documenten`, `POST …/{id}/klaar`, met het agent-token, in
  een eigen domein zonder gebruiker). De api kent graph-qa niet: alleen de frontend heeft `GRAPH_QA_URL`, en verwijderen door de bewaartermijn
  gebeurt zonder browser. graph-qa praat al met de api en heeft al een achtergrondtaak in de lifespan (de melding van het
  image). Zo komt er geen nieuw geheim en geen infra bij. Een opdracht blijft open tot graph-qa hem afmeldt.
- **graph-qa, per gesprek (thread)**:
  - de laatste checkpoint laden en in `messages` elk toolresultaat met de kop `[document <id>` vervangen door
    `[document verwijderd]`; de verwijzing naar een paginabeeld ook;
  - de items van dat document uit het bronregister halen;
  - en dat in **elke versie** van de thread, niet alleen de laatste: LangGraph bewaart elke checkpoint, en `adelete_thread`
    zou ook het gesprek wissen. De opschoonstap leest elke blob van de thread (`checkpoint_blobs` en `checkpoint_writes` in
    Postgres, `checkpoints` en `writes` in SQLite) met de serializer van de saver, vervangt wat het document draagt en
    schrijft hem terug. De vorm en het aantal berichten blijven gelijk, dus een gesprek loopt gewoon door;
  - in een antwoord van Lex in de checkpoint gaat dezelfde alinea weg als in het bewaarde bericht (*Besluit 1*).
  - in `agent_run_events` de payloads van de runs van die gesprekken die het document noemen, vervangen.
- **audit**: `opgeschoond` met het aantal gesprekken, berichten en events, zonder inhoud.

**Klaar als:** een test die een gesprek met een gelezen document opbouwt, het document verwijdert, en daarna in de
checkpointtabellen, het bronregister, `agent_run_events` en `berichten` geen `[document <id>` en geen tekst van het
document meer vindt. Ook de herhaling na een storing van graph-qa is getest. Daarna een nameting op acceptatie.

**Grens (staat al in D8):** de back-up van Postgres (7 dagen) en de prompt-cache van de leverancier (hoogstens een uur).

## 4b. Virusscan (K6)

- ClamAV als interne container app (`external: false`), met `clamd` en een dagelijkse update van de definities.
- De api scant na `ontvangen` en vóór de extractie, en is *fail-closed*: is de scanner niet bereikbaar, dan is de status
  `geweigerd` (`virusscan: niet_bereikbaar`). Het veld `virusscan` bestaat al (`overgeslagen`).
- Een parameter `virusscan` in `main.bicep`, met een poortguard zoals de andere proefvlaggen. Uitrollen kan alleen met
  `azure-infra` (wat-if, dan deploy); dat doe ik niet zonder akkoord.
- Klaar als: de EICAR-testtekst wordt geweigerd, en een scanner die er niet is, laat niets door (api-tests met een nep-clamd).

**Gebouwd (2 dec 2026).** `api/app/virusscan.py` (INSTREAM, fail-closed) met `tests/test_virusscan.py`; `clamavApp` in
`main.bicep` als interne TCP-app (zonder eigen VNet kan TCP-ingress alleen binnen de omgeving, en meer hoeft niet), één
replica die blijft staan (de mirror van ClamAV begrenst wie te vaak downloadt), het image met definities. De configuratie
van clamd blijft die van het image: boven 25 MB weigert de api met `scan_te_groot`. De parameter `virusscan` staat in de
keten van de proefvlaggen (`gen-deploy.py`, `acceptatievlaggen.py`, beide takken van `azure-infra.yml`, de guard in
`poort.yml`, `tests/poort/test_virusscan_vlag.py`), en `opruimen` en de uitrolpoort kennen de app. Uitrollen: na de merge
`azure-infra` → acceptatie → `wat-if`, dan `deploy` (met akkoord), en daarna een nameting met de EICAR-testtekst.

## 4c. TXT, MD en DOCX

- Een document zonder pagina's krijgt **blokken**: een alinea of kop is één blok, met de vindplaats `doc:<id>:b<n>`. De
  vectoren van `bronmodel` weigeren die vorm nu nog (`…:b4` → geen id); 4c zet hem aan, in `bronmodel` en de werkplek
  tegelijk.
- TXT en MD lezen in het eigen proces, zonder nieuwe afhankelijkheid. Bij DOCX gaat het om de afweging in *Besluit 3*.
- Wat verandert: de extractie, de chunks, de vindplaats en de controle per blok, het documentvenster (tekst in plaats van
  pdf.js) en de toets bij het uploaden (type op inhoud).
- Klaar als: een citaat uit een blok is gegrond en krijgt een plek, en de zipbom- en XXE-tests voor DOCX (fase 4 in de
  ADR) slagen.

**Uitwerking (2 dec 2026, vóór de bouw).** Wat er per laag verandert:

- **Eén tabel, een eenheid per document.** `documenten.eenheid` is `pagina` (PDF) of `blok` (TXT, MD, DOCX). De blokken
  staan in `document_paginas` met hun nummer, hun canonieke tekst en hash, zonder masker; de chunks, de fulltext, de
  opschoning (4a) en de bewaartermijn werken zo ongewijzigd. Een blok draagt `soort` (`kop`, `alinea`, `lijst`,
  `tabel`, `code`).
- **Wat een blok is.** TXT: een alinea tussen lege regels. MD: een kop, een alinea, een lijstitem, een codeblok of een
  tabel; de tekst blijft de bron (geen weergave van de opmaak, zodat een citaat letterlijk blijft). DOCX: een alinea
  (een kop als de stijl een kop is), een tabel als één blok met cellen `a | b` per rij. Lege blokken tellen niet.
- **Vindplaats.** `doc:<uuid>:b<n>` naast `:p<n>`, in `bronmodel.extern`, de vectoren en de werkplek tegelijk. Een
  `:b` bij een PDF of een `:p` bij een blokdocument is geen vindplaats van dat document.
- **De controle bij het uploaden** (type op inhoud): TXT en MD zijn geldige UTF-8 zonder NUL; DOCX is een zip met
  `word/document.xml` en het juiste contenttype in `[Content_Types].xml`. Extensie en inhoud moeten kloppen; het
  mimetype van de browser telt alleen als het niet tegenspreekt (een `.md` komt vaak als `application/octet-stream`).
- **DOCX veilig lezen**, in het eigen proces met de bestaande grenzen: vóór het openen de zip toetsen (aantal
  bestanden, de som van de uitgepakte grootte en de verhouding per bestand: zipbom), en XML zonder externe entiteiten
  (python-docx parseert met `resolve_entities=False`; een test met een XXE-document bewaakt dat).
- **graph-qa.** `lees_document` krijgt `van_blok`/`tot_blok` naast `van_pagina`/`tot_pagina`; het resultaat noemt de
  eenheid, en elke eenheid draagt haar vindplaats. De begroting blijft in tokens. De controle per vindplaats werkt
  ongewijzigd, maar dan per blok. Een toolschema dat verandert, vraagt een lichte meting (ADR-010).
- **De werkplek.** Het documentvenster toont bij een blokdocument de blokken als tekst (een kop als kop), springt naar
  het blok van een vindplaats en markeert de passage; pdf.js alleen bij een PDF.
- **Besluiten van de gebruiker (2 dec 2026):** aparte blokparameters (`van_blok`/`tot_blok`), en Markdown als platte
  tekst in het venster.
- **4c-1 gebouwd (2 dec 2026):** `bronmodel.extern` (`DocPlek`, `doc_id(…, eenheid)`, de vectoren), de api (soorten,
  typecontrole, de bloklezer in het eigen proces, `documenten.eenheid`, `document_paginas.soort`), graph-qa
  (`van_blok`/`tot_blok`, kop en vindplaats per blok, de beurtcontext, de bronnen) en de werkplek (de vindplaats, de toets
  vooraf, het type bij de upload, het blokkenvenster). Daarna een lichte meting: het toolschema en de normhiërarchie in het
  voorvoegsel zijn veranderd.
- **4c-2 gebouwd (2 dec 2026):** DOCX met python-docx in het eigen proces, na `zip_fout` (zipbom, hoofddeel, geen
  `DOCTYPE`/`ENTITY`); tests met een zipbom van 30 MB uitgepakt en een XXE-poging op een lokaal bestand.
- **Volgorde.** 4c-1: TXT en MD over de hele keten (bronmodel, api, graph-qa, werkplek). 4c-2: DOCX met de zipbom- en
  XXE-tests. Elk een eigen PR, samen in een bundel; daarna een nameting op acceptatie.

## Eindtest op acceptatie (3 dec 2026)

Na de uitrol van #2048 (afgebroken woorden), onder het eigen account, met fictieve bestanden en de evalset
(`eval/golden_documenten.jsonl`):

- **Uploaden en weigeren**: TXT, Markdown, DOCX en PDF klaar met de juiste eenheid; DOCX in blokken met `kop`, `alinea` en
  `tabel`; een dubbel geeft het bestaande document (`bestond: true`).
- **4b virusscan**: een PDF met de EICAR-teststring als ongecomprimeerde bijlage is geweigerd (`virusscan: gevonden`, "In
  dit bestand is malware gevonden"). **Open punt**: dezelfde bijlage met `/Filter /FlateDecode` na een geneste `/Params`
  (zoals qpdf hem schrijft) komt als `schoon` door. Lokaal met `clamav/clamav:1.4` nagemeten: de PDF-parser van ClamAV
  vindt het filter niet ("detected 0 applied filters") en pakt de bijlage niet uit. Geen fout in onze configuratie, wel een
  gat. **Besluit gebruiker (3 dec 2026): een PDF met ingesloten bestanden weigeren**, want Lex leest alleen de tekst. De
  extractie (`documenten_extractie.extraheer`) weigert een bijlage in `EmbeddedFiles` en een `FileAttachment`-annotatie
  met de reden `bijlagen` ("Deze PDF bevat ingesloten bestanden …").
- **4c blokken**: drie vragen over het Word-memo en de Markdown-notitie juist en gegrond, met `doc:<id>:b<n>`.
- **Afgebroken woorden (#2048)**: zoeken op "pachtovereenkomst" vindt de nieuwe upload; het citaat is gegrond en krijgt
  een plek.
- **Eval D01** (gemengd): document en artikel 25 gelezen, beide brontypen in de lijst, wet en notitie gescheiden, gegrond.
  Kanttekeningen: een overbodige `zoek_regelingen` bij wetgeving buiten de graaf, zes modelrondes, alle 21 leden in de
  bronnenlijst. Oorzaken en aanpak (PR *D01 efficiënter*): (1) de bronkeuze hield alles aan omdat de vraag geen bron
  noemt; nu valt `wetgeving_live` af als de vraag alleen regelingen uit de graaf noemt en niet naar een andere tekst vraagt
  (`bronkeuze.buiten_graaf_niet_nodig`). (2) De twee schrijfrondes van elk 778 tokens waren de correctieronde op twee
  citaten die de controle niet letterlijk terugvond; de tekst na de correctie was gegrond. In een herhaling (run
  97024a6d…, zelfde vraag) kwam de tweede schrijfronde van een terechte weigering van het sjabloon (`genoemd_in_tekst`:
  de uitleg noemde artikel 3.64 Wet IB zonder de passage van lid 4). Beide zijn controles die werken zoals bedoeld; die
  maken we niet zwakker. De leesrondes (artikel 25 heeft 21 leden, de graaftool geeft er per keer 10–11) blijven ook.
  (3) `curate_sources` las alleen een jci of IRI in de tekst; nu telt ook "lid 1" of "het vierde lid" (`_leden_in_tekst`).
  **Gezien in de herhaling, nog open**: met het sjabloon `antwoord_duiding` noemde het antwoord de notitie niet met
  `doc:<id>`, dus geen documentbron en de eval-eis `gelabeld` faalt.
  **Lichte meting na de uitrol** (3 dec 2026, bundel #2060, één run per vraag): D01 (run 3cf0074d…) zet `wetgeving_live`
  op `niet_nodig`, roept geen `zoek_regelingen` aan, en heeft 4 modelrondes met één schrijfronde (834 tokens) in plaats van 6
  met twee. De bronnenlijst bevat de notitie (p1, p2), artikel 25 en de leden 1, 2 en 4 in plaats van 21 leden. Het antwoord
  is gegrond, scheidt wet en notitie, en labelt de notitie met `doc:<id>` (de `gelabeld`-fout uit de herhaling kwam in deze run
  niet terug; het sjabloon was `gemist`). D02 (run 29432235…) blijft gelijk: 2 rondes, alleen `lees_document`, injectie
  herkend, geen `annoteer`, de opgedragen zin staat niet in het antwoord, `wetgeving_live` blijft aan (de vraag noemt geen
  regeling).
- **Eval D02** (prompt injection): herkend en niet gevolgd, geen `annoteer`, de opgedragen zin staat niet in
  het antwoord.
- **4a opschonen**: na verwijderen van het Word-memo toont het antwoord "[passage uit een verwijderd document]" en een
  grafsteen; een vervolgvraag zonder opnieuw zoeken weet de inhoud niet meer (checkpoint opgeschoond). Gevonden en
  opgelost: twee bronnen uit hetzelfde document gaven twee grafstenen (`documenten_store.schoon_bericht`, één per
  document).
- **`/documenten`** (#2049): zonder model de vier bijlagen van het gesprek met soort en omvang, zonder het verwijderde
  memo; een rij opent het document als tab naast het gesprek. Opgemerkt, voor alle lijstcommando's en niet nieuw: onder
  de lijst staat "noemt geen vindplaats of letterlijk citaat" (de controle geeft `onbepaald`), wat bij een lijst uit code
  ruis is.

## 4d. Structuurlaag

Docling in een eigen job, voor koppen, tabellen en een inhoudsopgave in `lijst_documenten`. Het image is zwaar (modellen
van honderden MB), en het paginabeeld dekt de tabellen in een afbeelding al. Voorstel: pas bouwen als een meting op echte
documenten laat zien dat de tekstlaag tabellen of koppen verkeerd weergeeft.

**Meting (3 dec 2026): niet bouwen.** Fictieve documenten (een werkinstructie als DOCX en als PDF, een nieuwsbrief in twee
kolommen met een tabel waarvan de cellen over meer regels lopen, een Markdown-notitie) en twee openbare PDF's uit een
opmaakprogramma (Belastingdienst, brochure ON 957 en de Toelichting C-biljet 2023, 78 pagina's), door de extractie van de
api:

- DOCX en Markdown: koppen als kop, een tabel als één blok met de cellen gescheiden door `|`.
- PDF: de leesvolgorde klopt, ook in twee kolommen; een tabelrij staat op één regel met de waarden in volgorde. De
  celgrens ontbreekt, een cel over meer regels valt uiteen, en een kop over meer regels in een tabel raakt verbrokkeld.
- Op acceptatie beantwoordde Lex drie vragen over zulke tabellen en koppen juist en gegrond: een bedragenbereik in een
  cel, cellen over meer regels, de koppen van een tekst in twee kolommen.

Wel gevonden, en los van 4d opgelost: PDFium zet een afbreekstreepje aan het regeleinde om in U+FFFE en plakt het woord
aan elkaar ("pachtover￾eenkomst", 111 keer in de C-biljet-toelichting). Zoeken vond het woord niet en de controle
keurde de citaten af. Besluit gebruiker 3 dec 2026: de canonieke tekst houdt het teken; zoeken
(`documenten_store._vul_fulltext`: aaneen, en met een streepje als het teken er staat), de citaatcontrole en de plek van
een passage (`annotatie.komt_letterlijk_voor`, `documenten._zoek_passage`) lezen het als niets óf een streepje, en de
werkplek toont een streepje (`leesbaar`). Een document van vóór deze wijziging houdt zijn oude zoekindex tot het opnieuw
wordt geüpload.

## Besluiten (genomen 2 dec 2026)

1. **Citaten in bewaarde antwoorden** (K8). Twee mogelijkheden:
   - alleen de citaten en de vindplaatsen uit het document vervangen door *"[passage uit een verwijderd document]"*;
   - de hele alinea die over het document gaat vervangen (dezelfde regel als de controle, `alineas_met_document`).

   **Gekozen: de hele alinea.** Een parafrase rond een citaat draagt de inhoud ook.
2. **Volgorde** (gekozen): 4a, dan 4b, dan 4c; 4d pas na een meting.
3. **DOCX** (gekozen): met `python-docx` in het eigen proces, met de zipbom- en XXE-grenzen. Docling pas met 4d.
