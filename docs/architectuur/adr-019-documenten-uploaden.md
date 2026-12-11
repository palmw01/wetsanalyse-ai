# ADR-019 — Eigen documenten uploaden en gebruiken in het gesprek

Status: **aanvaard voor acceptatie (1 dec 2026); fase 1 (api), fase 2 (graph-qa) en fase 3 (frontend) gebouwd achter de proefvlag `documenten`** · Datum: 2026-12-01 · Hoort bij: [PLAN spoor E](../PLAN.md) (kennisbank),
[ADR-007](adr-007-llm-pad-en-verwerker.md), [ADR-008](adr-008-antwoordsjablonen.md),
[ADR-013](adr-013-connectors-en-externe-bronnen.md), [ADR-015](adr-015-contextbeheer.md),
[ADR-016](adr-016-centrale-agent-en-werkplaats.md)

**Stand 12 dec 2026:** ook gebouwd, nog steeds achter de proefvlag `documenten` (alleen acceptatie): fase 6, het
paginabeeld (#2020); fase 4a opschonen na verwijderen (#2028), 4b de virusscan (#2031), 4c TXT, Markdown en DOCX
(#2034), afgerond met #2050; 4d (Docling) bleef na een meting uit. Uit fase 5: 5a de meting (#2067), 5b de OF-terugval
en Lex zoekt eerst (#2071), 5e delen in een werkgebied (#2067), 5f de kennisbank (#2077; `api/app/kennisbank.py`) en 5g
(#2086, #2087); embeddings (5c, 5d) en `pg_trgm` zijn niet gebouwd. Zie §*Stand van de bouw* en
[`plan-documenten-fase5.md`](plan-documenten-fase5.md).

Dit document legt het ontwerp en de volgorde vast. De keuzes K1–K11 zijn op 1 dec 2026 door de
gebruiker besloten, allemaal volgens het voorstel (§*Keuzes*). Fase 1 (de api) en fase 2 (graph-qa) zijn gebouwd; wat er staat en waar het
afwijkt, staat in §*Stand van de bouw*. Productie volgt zodra het op acceptatie allemaal werkt (K11); dat is een latere stap.

De stand van de techniek (retrieval, Nederlands zoeken, Azure en Postgres, extractie, meten) staat in
[bijlage A](adr-019-bijlage-onderzoek.md). Dit ADR volgt die bijlage.

## Context

Een jurist wil in Lex een eigen document gebruiken: een beleidsnotitie, een memo, een uitvoeringsinstructie, een
conceptwetsvoorstel. Eerst PDF, daarna DOCX, TXT en Markdown. Hij wil het in het gesprek slepen, er vragen over stellen
en het naast de wettekst leggen, zoals in Claude.

Lex kent nu twee soorten kennis: de BWB-kennisgraaf en de bronconnectors (ADR-013). Beide zijn openbaar en hebben een
officiële identifier. Een geüpload document heeft dat niet. Het kan persoonsgegevens of vertrouwelijke informatie
bevatten, en het is **nooit wettekst**, ook niet als het wettekst citeert.

PLAN spoor E (*Kennisbank*) ontwierp al een tweede corpus: beleidsstukken die een **beheerder** uploadt en die iedereen
leest, met pgvector en een tweede referentievorm in de grounding. Dit ADR gaat over documenten van **de gebruiker zelf**.
Beide delen dezelfde basis (§D1).

## Hoe Claude het doet

Gelezen op 1 dec 2026. **Vaststaat** betekent: zo staat het in de genoemde pagina. **Afgeleid** betekent: onze
interpretatie.

### De Claude API

Bron: [PDF support](https://platform.claude.com/docs/en/build-with-claude/pdf-support),
[Files API](https://platform.claude.com/docs/en/build-with-claude/files),
[Citations](https://platform.claude.com/docs/en/build-with-claude/citations),
[Search results](https://platform.claude.com/docs/en/build-with-claude/search-results),
[Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching),
[API and data retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention),
[Claude in Microsoft Foundry](https://platform.claude.com/docs/en/build-with-claude/claude-in-microsoft-foundry).

**Vaststaat:**

- **PDF als document-block.** Een PDF gaat mee als `{"type": "document", "source": …}`, met als bron `base64`, `url` of
  `file` (een `file_id` uit de Files API). Het document heeft optioneel een `title` en een `context`. De `context` gaat
  naar het model, maar is niet citeerbaar. Het document-block kan een `cache_control` krijgen.
- **Verwerking.** Elke pagina wordt een afbeelding, en de uit die pagina geëxtraheerde tekst gaat ernaast mee. Het model
  krijgt beide.
- **Kosten.** De tekst kost ±1.500–3.000 tokens per pagina, en elke paginabeeld hoogstens 1.568 tokens. Het gewone
  invoertarief geldt, zonder PDF-toeslag. Alles telt als invoer in het contextvenster.
- **Grenzen.** Een verzoek mag hoogstens 128 MB zijn. Het mag hoogstens 600 pagina's bevatten, of 100 bij een
  contextvenster onder 1M tokens. Een dichte PDF vult het venster eerder.
- **Andere formaten.** `.txt`, `.csv` en `.md` kunnen als `text/plain` mee. `.docx` en `.xlsx` kunnen niet in een
  document-block.
- **Files API.**
  - Uit de beta, zonder header. Hoogstens 500 MB per bestand en 1 TB per organisatie.
  - Een bestand blijft tot het verwijderd wordt of tot zijn `expires_at` (1 uur tot 90 dagen). Verwijderen is
    definitief, maar een lopende Messages-aanroep kan het nog gebruiken.
  - Bestanden horen bij de workspace, niet bij een eindgebruiker. De documentatie waarschuwt om nooit een `file_id`
    van een eindgebruiker aan te nemen.
  - De Files API **valt niet onder ZDR** en niet onder HIPAA.
- **Citations.**
  - `"citations": {"enabled": true}` gaat per document. Citeerbare en niet-citeerbare documenten mengen in één verzoek
    kan niet.
  - Een PDF geeft `page_location` (pagina's, 1-geïndexeerd), platte tekst geeft `char_location` (tekenposities) en
    *custom content* geeft `content_block_location`. Tekst en PDF worden in zinnen geknipt. Bij custom content is elk
    aangeleverd blok de kleinste eenheid.
  - `cited_text` telt niet als uitvoertokens.
  - Citations kan niet samen met *structured outputs*: dan volgt een 400.
  - Een paginabeeld is niet citeerbaar. Een scan zonder tekstlaag kan dus niet geciteerd worden.
- **Search-result-blocks.** `{"type": "search_result", "source", "title", "content": [tekstblokken], "citations"}`.
  Ze mogen in een `tool_result` staan, en citeren gebeurt met `search_result_location`. Dat is de vorm van de API voor
  RAG met bronvermelding.
- **Caching.** Een document-block in een gebruikersbeurt kan gecachet worden.
  - De minimumlengte is 512 tokens op de 5.5-modellen. Op oudere modellen is dat meer.
  - Schrijven kost 1,25× (5 min) of 2× (1 uur), lezen 0,1× (0,05× op Opus en Sonnet 5.5).
  - **Een afbeelding toevoegen of weghalen maakt de cache van de berichten ongeldig**, en een PDF-pagina is een
    afbeelding. Citations aan of uit zetten maakt systeem en berichten ongeldig.
- **Foundry.** *Hosted on Azure* ondersteunt de Files API niet: een verzoek geeft dan een 400. Een `file_id` vraagt een
  deployment *Hosted on Anthropic*.

**Afgeleid:**

- Of PDF-document-blocks en citations op *Hosted on Azure* werken, zegt geen van de gelezen pagina's. De PDF-pagina noemt
  Foundry als ondersteund en `file_id` alleen voor *Hosted on Anthropic*. Base64 lijkt dus te kunnen, maar dat moet een
  proef op acceptatie uitwijzen.

### claude.ai (Projects)

Bron: [RAG for Projects](https://support.claude.com/en/articles/11473015-retrieval-augmented-generation-rag-for-projects)
(30 okt 2026), [What are projects](https://support.claude.com/en/articles/9517075-what-are-projects).

**Vaststaat:**

- De projectkennis staat in de context zolang die past.
- Nadert de kennis de grens van het contextvenster, dan schakelt Claude op betaalde plannen naar een RAG-stand met een
  zoektool over de projectkennis. Dat geeft "tot 10×" zoveel capaciteit, zonder instellingen.
- Zakt de kennis weer onder de drempel, dan gaat Claude terug naar de context.

**Niet geverifieerd:**

- de precieze drempel;
- de grenzen per bestand en per gesprek;
- de lijst met bestandstypen;
- hoe een losse upload in een chat precies wordt verwerkt.

De gelezen helppagina's noemen dat niet.

**Afgeleid:** Claude doet het dus hybride. Een klein document ligt in de context, een grote verzameling zoekt het model op
met een tool. Dat patroon nemen we over (§D3), alleen is bij Lex de grens per document en niet per project.

## Wat ADR-007 en ADR-015 al zeggen

- **ADR-007** (concept). Er is één LLM-pad, via Azure AI Foundry (`AnthropicFoundry`, provider `azure_ai`). Vrije tekst
  gaat ongefilterd mee. Tot het besluit van FG en CISO hoort er **geen echte casusinformatie** in het gesprek.
  - Een geüpload document is precies dat risico, alleen groter: een heel bestand in plaats van één zin.
  - ADR-013 koppelt de contextconnectors (fase 2a) daarom aan het ADR-007-besluit. Voor documenten besliste de eigenaar anders (K11): productie volgt zodra het op acceptatie werkt. De melding uit D8
    blijft staan.
- **ADR-015.** Het voorvoegsel (tools en systeem) blijft een uur gecachet. Wat per beurt verandert, staat ná de historie
  in de beurtcontext. Oude beurten krimpen alleen bij de grens.
  - Een document hoort dus **niet** in de systeemprompt.
  - Een document als PDF-block in de berichten draagt paginabeelden. Komt het later in het gesprek of valt het eruit,
    dan breekt dat de cache van alle berichten.
  - De lopende beurt krimpt nooit. Een document van 300 pagina's in één beurt is dus niet in te korten.
- **ADR-008.** Een antwoord is een toolaanroep op een sjabloon. Citations van de API zitten in tekstblokken van het
  antwoord, niet in de invoer van een tool. Ze passen dus niet op dit antwoordpad. Lex heeft een eigen grounding
  (`grounding.py`, `bronregister.py`) die letterlijk toetst tegen wat de tools ophaalden.

## Besluit (voorstel)

### D1. Eén documentdomein in de api, met een scope

De api bezit de documenten, zoals spoor E D5 al voorstelde. graph-qa leest via de api en heeft geen eigen
databaseverbinding of bestandsopslag.

Eén domein `documenten` met een veld `scope`:

| scope | wie uploadt | wie leest | spoor |
|---|---|---|---|
| `gebruiker` | de gebruiker | alleen de gebruiker | dit ADR |
| `werkgebied` | wie het uploadde deelt het in een werkgebied | iedere gebruiker: een werkgebied heeft geen ledenlijst (F5, 3 dec 2026) | dit ADR, fase 5, 5e (K3) |
| `platform` | de beheerder | iedereen | spoor E (kennisbank) |

Spoor E bouwt daarmee niet zijn eigen pijplijn, maar zet de scope `platform` aan. Besluit F4 (3 dec 2026, plan fase 5
§5f) herschreef spoor E hierop. Van spoor E blijven:

- E-D6: de beheerder uploadt, iedereen leest;
- de normhiërarchie, en een eigen groep in de bronnenlijst;
- E-D8: versie, datum, `geldig_tot` en intrekken in plaats van wissen, als kolommen op `documenten`.

De eigen tabellen `kennis_*`, de `KennisPort` met drie eigen tools, `vector(1536)` en de koppeling aan `duiding` en
`algemeen` vervallen.

### D2. Wij extraheren, en het model leest onze tekst

**Het model krijgt de tekst die wij uit het bestand haalden, niet het bestand.** Die tekst staat per pagina in Postgres
met een hash, en daartegen toetst de grounding. Een PDF-document-block en de Files API zijn standaard niet het pad.
Waarom:

1. **Brongetrouwheid vraagt dat wij weten wat het model las.**
   - Bij een document-block extraheert de API zelf. Die tekst krijgen we niet terug, alleen de `cited_text` van een
     citaat.
   - De grounding van Lex toetst "staat dit letterlijk in wat er is opgehaald?". Dat kan alleen tegen tekst die wij
     hebben.
   - Met onze eigen extractie geldt één toets voor wet, connectors en documenten.
2. **Citations van de API passen niet op het antwoordpad.** Het sjabloon is een toolaanroep (ADR-008), en citations
   kunnen niet samen met structured outputs.
3. **Cache en context.** Paginabeelden kosten tot 1.568 tokens per pagina extra, en ze breken de cache van de berichten
   als ze komen of gaan (ADR-015).
4. **Het LLM-pad.**
   - De Files API werkt niet op Foundry *Hosted on Azure*.
   - Hij valt buiten ZDR.
   - Hij bewaart het bestand bij de leverancier tot het verwijderd is. Dat is een extra verwerking die ADR-007 eerst
     moet toestaan.
   - Base64 per verzoek heeft dat bezwaar niet, maar draagt de bezwaren 1–3.

**Uitzondering, later en alleen op meting** (fase 6): een paginabeeld als hulpmiddel. Het model kijkt dan naar een
tabel of figuur die de tekstlaag niet goed weergeeft. Dat beeld gaat mee als `image` of als PDF van één pagina, en
**nooit als vindplaats**: een citaat blijft de tekstlaag van die pagina.

### D3. Hybride: klein document helemaal lezen, groot document zoeken

Er komen drie tools, achter een `DocumentPort`, met het resultaatcontract (budget, `pagina`):

- `lijst_documenten`: welke documenten bij dit gesprek horen, met titel, pagina's, omvang in tokens en status;
- `lees_document(document, van_pagina, tot_pagina)`: de tekst per pagina, met de paginakop
  `[document <id> · p. <n>]`. Begrensd op een tokenbudget per aanroep;
- `zoek_in_document(vraag, document?)`: zoeken in de documenten van het gesprek, in kleine eenheden van ±200–400 tokens
  langs de structuur (koppen, genummerde alinea's, pagina's). Het geeft per treffer pagina, offset en tekst, met de kop
  van de omliggende passage. Daarna leest het model de hele pagina of sectie (*small-to-big*).

Hoe het model ze gebruikt:

- **Eén document tegelijk.** De lange-contextliteratuur (*context rot*, bijlage A §1) pleit ertegen om alle bijlagen
  tegelijk te lezen. Het model leest het document dat de vraag raakt.
- **Klein document** (onder de drempel `DOCUMENT_HEEL_LEZEN`, voorstel 25k tokens, ±10–15 pagina's): de beurtcontext
  zegt "lees het helemaal". Het model roept `lees_document` aan voor het hele document. Dat is het claude.ai-gedrag
  binnen één beurt.
- **Groot document:** het model zoekt eerst en leest dan de pagina's rond de treffers. Zo werkt claude.ai na de
  omschakeling naar RAG, en zo werkt Lex al met de wet (`search_wetgeving` → `get_artikel`).

Voor ADR-015 betekent dat:

- De tekst komt binnen als **toolresultaat**, dus in de berichten ná het voorvoegsel. Hij krimpt mee met de oude beurten.
  Het voorvoegsel verandert niet.
- De beurtcontext noemt alleen de bijlagen (id, titel, pagina's, omvang), nooit hun inhoud.
- Het `bronregister` bewaart de gelezen pagina's, zodat een vervolgvraag nog gegrond kan citeren. De grenzen
  `MAX_TEKENS` en `MAX_ITEMS` gelden ook hier.

Het resultaat gaat als gewoon tekstblok met kop terug, niet als `search_result`-block. De API-citations gebruiken we niet
(D2), en een tekstblok houdt het toolresultaat gelijk aan dat van de andere tools.

**Zoeken in fase 1: Postgres-fulltext (Nederlands), zonder embeddings.** Waarom:

- Een embeddingmodel is een nieuwe verwerker van dezelfde gevoelige tekst (ADR-007).
- Het model kan zelf herhaald zoeken met synoniemen, zoals bij `search_wetgeving`. Anthropic raadt dat ook aan
  (*agentic search first*).
- BM25 is in het Nederlands een sterke basis (BEIR-NL). Een BM25-extensie is er op Azure Flexible Server niet, de
  ingebouwde fulltext wel. Die volstaat bij één tot tien documenten van één gebruiker:
  - `dutch` (gestemd) en `simple` (exacte termen);
  - `websearch_to_tsquery` en `ts_rank_cd`;
  - `pg_trgm` voor artikelnummers, tikfouten en samenstellingen.
- Embeddings met RRF volgen in fase 5, zodra de eval laat zien dat fulltext treffers mist. Ze worden **zelf gehost**
  (`multilingual-e5-large-instruct` of `bge-m3`, MIT, in een interne container app), zodat er geen verwerker bijkomt.
  Ze staan in `halfvec(1024)` en worden exact gezocht binnen de documenten van de gebruiker (bijlage A §3–4).

De similarity-index van GraphDB (`bwb_similarity`) valt af:

- GraphDB heeft geen eigen beveiliging, de opslag is niet-persistent en de graaf is gedeeld;
- privédocumenten horen daar niet.

### D4. Brongetrouwheid: een eigen vindplaats, nooit wettekst

**Identiteit.**

- Een document krijgt bij het uploaden een `id` en een `sha256` van het bestand.
- Elke pagina krijgt de tekst zoals geëxtraheerd, haar `teksthash` (`bronmodel`) en de versie van de extractor.
- Een vindplaats is `doc:<document-id>:p<pagina>`. Een citaat draagt daarnaast offsets in Unicode-codepoints binnen
  die pagina, zoals de tekstankers van `bronmodel`.
- Bij DOCX, TXT en MD zijn er geen pagina's. Daar is de eenheid een **blok** in de documentvolgorde, tabellen
  meegeteld: `doc:<id>:b<n>`. Binnen een tabel is dat `b<n>/r<r>/c<c>`, en voetnoten en kopteksten krijgen een eigen
  naamruimte (`fn<n>`, `hdr`). Het kopnummer gaat mee als weergave, de offsets gelden binnen het blok.

**Bronmodel.**

- `packages/bronmodel` krijgt een brontype `document` naast `wettekst`, `kamerstuk` enzovoort (`extern.BRONTYPEN`).
- De herkenning gebeurt alleen op de vaste vorm `doc:` met een uuid. Het model kan zo geen document "verzinnen" dat niet
  bij het gesprek hoort.
- `dispatch` weigert een id die niet bij de gebruiker of het gesprek hoort, en de api doet dat nog een keer.

**Grounding.**

- Een citaat uit een document is alleen geldig als het letterlijk in een opgehaalde pagina staat (de trace of het
  bronregister). Voor wettekst geldt dezelfde toets.
- Een documentcitaat telt **nooit** als onderbouwing van wat de wet zegt.
- Een sjabloonblok voor wettekst (ADR-008, rijen met een `iri`) weigert een `doc:`-id.
- Citeert een document wettekst, dan zoekt Lex die tekst op in de graaf en citeert hij de graaf. Het document is dan
  hoogstens "het document noemt art. X".

**Normhiërarchie in prompt en antwoord** (zoals in spoor E):

- De wet is de norm. Een document is context of toepassing.
- Bij tegenspraak benoemt Lex het verschil, en de wettekst wint.
- In de prompt van de centrale agent komt één vaste regel. Die staat in het voorvoegsel en is dus stabiel.

**Zichtbaar in de werkplek.**

- De bronnenlijst krijgt een eigen groep **Eigen documenten**, onder *Wet- en regelgeving* en de connectorbronnen.
- Een documentcitaat heeft een eigen opmaak: een ander icoon en de bestandsnaam met pagina, niet de lintblauwe
  wettekststijl.
- Een klik opent het document in een paneel naast het gesprek. Dat paneel springt naar de pagina en markeert de passage
  op de offsets.

### D5. Opslag

Alles staat in de bestaande PostgreSQL. Er komt geen nieuwe stateful dienst. Rechten, audit en back-up lopen mee
(spoor E D1).

```
documenten          id, scope, eigenaar, werkgebied_id?, titel, bestandsnaam, mimetype, grootte, sha256,
                    paginas, tokens_geschat, status (ontvangen|controle|verwerken|klaar|geweigerd|verwijderd),
                    weigerreden?, extractor_versie, geupload_op, laatst_gebruikt_op, verloopt_op
document_bestanden  document_id, inhoud bytea                      -- het origineel, voor de viewer
document_paginas    document_id, nummer, tekst, teksthash, masker (uitgesloten spans: kop-/voetregels)
document_chunks     document_id, pagina, start, eind, kop?, tsv (generated: 'dutch' + 'simple')
                    -- fase 5: embedding halfvec(1024), context? (alleen voor de index)
document_structuur  document_id, json                               -- fase 4: afgeleide laag (Docling), niet gezaghebbend
document_gebruik    document_id, gesprek_id, gekoppeld_op            -- "in gebruik"
document_audit      append-only: geupload, geweigerd, gekoppeld, ontkoppeld, verwijderd, verlopen;
                    met actor, rol, reden, tijdstip; zonder inhoud
```

- **Het origineel staat in een aparte tabel**, zodat het lezen van pagina's de bytes niet meeneemt.
  - Bij de limieten van §D6 (20 MB, 50 per gebruiker) past dat op de Flexible Server (32 GB, `autoGrow`).
  - Groeit het gebruik, dan verhuist het origineel naar Azure Blob Storage (K5). Voor de kennisbank is de grens 200
    documenten of 2 GB (besluit 3 dec 2026, plan fase 5 §5f).
- **De paginatekst is canoniek**: daartegen toetst de grounding. Een chunk is alleen een span (pagina, start, eind) in
  die tekst, en draagt zelf geen eigen tekst die kan afwijken. Kop- en voetregels worden gemaskeerd, niet weggeknipt,
  dus de offsets blijven kloppen.
- `tsv` gebruikt `dutch` en `simple`, met een GIN-index. `pg_trgm` komt erbij.
- Een contextzin per chunk (*contextual retrieval*, fase 5) staat alleen in de index en is nooit citeerbaar.
- In fase 5 krijgt `document_chunks` een `embedding`. pgvector (0.8.7 op PG 16) is een extensie die op Azure
  Flexible Server via de serverparameter `azure.extensions` moet worden toegestaan. Dat is een bewuste migratie in
  `main.bicep`, zoals spoor E al noemt. Bij die migratie opnieuw toetsen.
- Hetzelfde `sha256` van dezelfde eigenaar levert geen tweede document op. De gebruiker krijgt het bestaande document.

### D6. Controle bij het uploaden

Het uploaden is asynchroon: `ontvangen → controle → verwerken → klaar | geweigerd`. De gebruiker ziet de status bij de
bijlage en in het overzicht.

1. **Grootte en aantal.** Dit gebeurt al in de BFF (een streamende doorgifte, geen buffer in Next.js) en opnieuw in de
   api.
   - Voorstel: 20 MB per bestand en 300 pagina's.
   - 10 bijlagen per gesprek.
   - 50 documenten of 500 MB per gebruiker.
   - Instelbaar in de beheertab; zo besloten (K4).
2. **Type op inhoud, niet op naam.** Magic bytes moeten bij de extensie en het mimetype passen. Ook gelden de volgende
   regels:
   - een versleutelde PDF wordt geweigerd;
   - een PDF zonder tekstlaag wordt geweigerd, met de uitleg *"Dit lijkt een scan; Lex leest alleen PDF's met tekst."*
     Er is geen OCR in v1 (spoor E D7);
   - DOCX is een zip-bestand. Het krijgt grenzen op het aantal entries, de uitgepakte grootte en de compressieverhouding
     (tegen een zipbom), en een XML-parser zonder externe entiteiten (`defusedxml`).
3. **Virusscan** vóór de extractie, en *fail-closed*: is de scanner niet bereikbaar, dan is de status `geweigerd`.
   Besloten (K6): ClamAV, verplicht vóór productie. Overwogen:
   - een interne ClamAV-container app (`external: false`), die de api via `clamd` aanspreekt;
   - Microsoft Defender for Storage, maar dat vraagt Blob Storage (K5).
4. **Extractie in een apart proces** met een tijd- en geheugengrens, want een PDF-parser op onvertrouwde invoer is
   aanvalsoppervlak.
   - **De canonieke tekst per pagina** komt van `pypdfium2` (BSD-3/Apache-2.0, snel, tekst per pagina en per teken een
     kader). Alleen een gedocumenteerde NFC-normalisatie, plus een hash. Kop- en voetregels die op elke pagina
     terugkomen, worden gemaskeerd.
   - **De structuurlaag** komt in fase 4 van Docling (MIT, layoutmodel Apache-2.0): koppen, tabellen als Markdown,
     voetnoten en een beter masker. Docling draait in een eigen extractie-job, niet in de api: PyTorch, ruim 1 GB.
     De job draait zonder netwerk, met de modellen in het image, alleen voor PDF en DOCX, en met docling ≥ 2.94
     vanwege de advisories van 2026. Elk element wordt naar spans in de canonieke tekst gemapt; wat niet matcht,
     wordt gemarkeerd en overschrijft niets.
   - DOCX gaat via een eigen walker op `python-docx` met `defusedxml` (de bloklocator van D4).
   - Niet: PyMuPDF (AGPL), de gewichten van Marker (OpenRAIL-M met omzetgrens) en VLM-parsers (die schrijven de tekst
     opnieuw in plaats van hem te extraheren).
   - De ruwe tekst per pagina wordt bewaard, tegen extractie-drift (spoor E).
5. **De tekst is data, geen instructie.** Een document kan een *prompt injection* bevatten. Daarom gelden dezelfde
   regels als voor de contextconnectors (ADR-013, *De vertrouwensgrens*):
   - de tekst komt alleen binnen als toolresultaat, in een omhulsel dat de herkomst noemt;
   - hij komt nooit in de systeemtekst;
   - een beurt die een document las, roept geen schrijvende tool aan zonder keuzekaart.
6. **Het origineel terugleveren.** De werkplek toont het origineel met pdf.js in een sandbox. Downloaden gaat met
   `Content-Disposition: attachment` en een vast `Content-Type`.

### D7. Tokenbudget

- Uploaden, extraheren en fulltext-zoeken kosten geen modeltokens.
- Lezen in een beurt is gewone invoer, en komt dus in het journaal en de contextmeter (ADR-015) zoals elk toolresultaat.
- Bij het uploaden ziet de gebruiker een schatting: *"±18k tokens als Lex het helemaal leest"*.
- `lees_document` is begrensd per aanroep (voorstel 25k tokens) en per beurt (voorstel 60k tokens). Een groter document
  dwingt zo het zoekpad af.
- Embeddings (fase 5) komen als eigen soort in het verbruiksjournaal.

### D8. AVG, bewaartermijn en verwijderen

**De poort.** Documenten kunnen persoonsgegevens en casusgegevens bevatten. Daarom:

- Eerst staat de functie alleen achter een proefvlag op acceptatie (D10).
- Productie volgt zodra het daar allemaal werkt (K11, besluit van de eigenaar op 1 dec 2026). Dat is een latere stap,
  en wacht niet op het ADR-007-besluit.
- Bij het uploaden staat een vaste melding, en een vinkje bij het eerste gebruik: *"Upload geen documenten met
  persoonsgegevens of vertrouwelijke casusinformatie."*

**Bewaartermijn.**

- Een document verloopt standaard **90 dagen na het laatste gebruik** (`verloopt_op`). Een dagelijkse taak in de api
  verwijdert het dan, met een audit-rij `verlopen`.
- De gebruiker ziet de vervaldatum en kan haar niet verlengen voorbij de grens die de beheerder zet (K7).

**Verwijderen is echt verwijderen**, door de gebruiker, de beheerder of de bewaartermijn. In één transactie:

1. `document_bestanden`, `document_paginas`, `document_gebruik` en (fase 5) `document_chunks` met hun embeddings gaan
   weg. In `documenten` blijft een grafsteen met status `verwijderd`, de hash en de metadata, zonder inhoud. Zo blijft
   een oud citaat verklaarbaar als *"bron verwijderd op …"*.
2. **De gesprekken.** De documenttekst staat ook in de checkpoints van LangGraph (toolresultaten in de berichten), in het
   `bronregister`, in de runstore-events en in de opgeslagen antwoorden (citaten).
   - De api en graph-qa krijgen een **opschoonstap**: elk toolresultaat met kop `[document <id> …` wordt vervangen door
     `[document verwijderd]`, en de items van dat document gaan uit het bronregister.
   - Ook de citaten in opgeslagen antwoorden gaan eruit; het antwoord toont *"bron verwijderd op …"* (K8).
   - **Gebouwd in fase 4a** (2 dec 2026, plan [`plan-documenten-fase4.md`](plan-documenten-fase4.md)): de hele alinea
     over het document gaat eruit, en graph-qa haalt de opdrachten zelf op bij de api.
   - **Nameting op acceptatie (2 dec 2026, na #2028).** Een memo met de codenaam "Zilverreiger-4711" gelezen en daarna
     verwijderd. De lus van graph-qa schoonde 25 checkpoint-rijen en 2 events op, en Lex herhaalde de codenaam niet meer.
     Maar de eerste alinea van het antwoord ("Het memo noemt de codenaam Zilverreiger-4711 …") bleef staan, in het bewaarde
     bericht en in de checkpoint: ze stond vóór de alinea met de vindplaats, en de regel liet alleen alinea's ná de
     vindplaats erven. Nu gaat ook een alinea zonder eigen vindplaats direct ervoor mee, in het opschonen
     (`bronmodel.document_opschonen`) en in de controle (`documenten.alineas_met_document`: dezelfde inleiding met
     "negen werkdagen" telde daar als onbevestigd).
3. **De cache van de leverancier.** Wij sturen geen bestand naar de Files API (D2), dus daar is niets te verwijderen. De
   prompt-cache verloopt vanzelf na hoogstens een uur (ADR-015). Dat staat zo in de uitleg aan de gebruiker.
4. **Logs en traces** bevatten geen documenttekst. Dat volgt uit de AVG-redactie in `docs/observability.md`. Een test
   bewaakt dat de nieuwe tools daar niet van afwijken.
5. **Back-ups.** De Postgres-back-up (`backupRetentionDays`, nu 7) houdt verwijderde gegevens nog zo lang vast. Dat staat
   in de privacyuitleg, en het is een vraag voor de FG (K7).

### D9. Overzicht en beheer

**Voor de gebruiker: *Mijn documenten*.** Dat is een tab in het instellingenvenster (`?instellingen=documenten`), en
een lijstcommando `/documenten`.

- Per document: titel, type, pagina's, grootte, status (*verwerken / klaar / geweigerd met reden*), *in gebruik in N
  gesprekken* met links, vervaldatum.
- Handelingen:
  - openen in het paneel;
  - koppelen aan het huidige gesprek;
  - ontkoppelen;
  - verwijderen, met een bevestiging die zegt wat er weggaat (§D8). Verwijderen kan niet ongedaan worden gemaakt.
- In het invoerveld zit een paperclip en kun je een bestand naar het gesprek slepen. Een bijlage verschijnt als chip
  met status. Een bijlage geldt vanaf de volgende beurt, zoals de bronschakelaars (ADR-013).

**Voor de beheerder: tab *Documenten* in de beheertab, achter het admin-token.**

- De beheerder ziet de **metadata** van alle documenten: eigenaar, grootte, status, gebruik, vervaldatum, en de som per
  gebruiker.
- De beheerder ziet **niet de inhoud**. Zo besloten (K9): een beheerder hoeft privédocumenten niet te
  lezen om ze te beheren.
- De beheerder kan elk document verwijderen, en alles van een gebruiker in één keer (bij vertrek). Een reden is
  verplicht.
- Het audit-overzicht is filterbaar op gebruiker en handeling.
- De beheerder stelt de limieten (D6) en de bewaartermijn (D8) in.
- API: `/v1/admin/documenten` (lijst, verwijderen, `DELETE /v1/admin/documenten?eigenaar=…`) en
  `/v1/admin/documenten/instellingen`.
- De gebruikersroutes zijn `/v1/documenten/*`, per gebruiker gescopet zoals `/v1/gesprekken/*`. Het document van een
  ander geeft een 404, geen 403.

### D10. De proefvlag

- `documenten` (bicep-parameter, env `DOCUMENTEN`) staat default uit en alleen op acceptatie aan, zoals `skillRegels`,
  `contenttoets` en `werkplaats`.
- De poort krijgt dezelfde guard.
- Staat de vlag uit, dan:
  - zijn de routes 404;
  - biedt de toollaag de drie tools niet aan;
  - zijn de paperclip en de tab weg.

## Fasering

| Fase | Wat | Klaar als |
|---|---|---|
| **0** | Besluiten K1–K11 (genomen, 1 dec 2026). Proef: werkt een base64-PDF-block op onze Foundry-deployment? Alleen om D2 te bevestigen, niet om te bouwen | de proef is gedaan; de status wordt *aanvaard voor acceptatie* |
| **1 – api** | domein `documenten` (D5), upload alleen PDF met tekstlaag, controle (D6, zonder virusscan alleen met de proefvlag en testdocumenten), extractie per pagina in een subproces, fulltext, `/v1/documenten/*`, `/v1/admin/documenten`, audit, verwijderen met grafsteen, bewaartaak | api-tests: grootte, type op inhoud, scan, versleuteld, dubbel; scope (andere gebruiker → 404); verwijderen laat geen pagina's achter; audit append-only; de vlag uit → 404 |
| **2 – graph-qa** | `DocumentPort` + adapter op de api; tools `lijst_documenten`, `lees_document` en `zoek_in_document` met resultaatcontract en budget; brontype `document` in `bronmodel` (`doc:`-vorm, jci-vectoren); `provenance` en `grounding`; de beurtcontext noemt de bijlagen; de regel over de normhiërarchie in de prompt; de tools in de profielen van de centrale agent en de antwoordketen, **niet** bij de annotatie-worker of de JAS-tools (wetsanalyse annoteert alleen wettekst) | tests: een citaat dat niet op de pagina staat is ongegrond; een `doc:`-id in een wettekstblok wordt geweigerd; een vreemd document-id wordt geweigerd; het voorvoegsel blijft gelijk met en zonder bijlage (ADR-015); eval-cases met een gemengde vraag (wet en document, gelabeld) en met een prompt injection in een document |
| **3 – frontend** | paperclip en slepen, een chip met status, *Mijn documenten*, `/documenten`, het documentpaneel (pdf.js, naar de pagina, markering op de offsets), de groep *Eigen documenten* in de bronnenlijst, de beheertab *Documenten* | vitest en browsertests (upload, weigering met reden, verwijderen met bevestiging, de bron opent op de juiste pagina); het routecontract in `tests/poort/` |
| **4** | Docling als structuurlaag in een eigen job (koppen, tabellen, masker, inhoudsopgave in `lijst_documenten`); DOCX, TXT, MD (blokken in plaats van pagina's); virusscan (K6) als voorwaarde om de proefvlag breder te zetten; opschonen van de gesprekken bij verwijderen (D8.2) | zipbom- en XXE-tests; na verwijderen staat de documenttekst nergens meer in checkpoint, bronregister of runstore (test op de kop `[document <id>`) |
| **5** | zelf gehoste embeddings (`multilingual-e5-large-instruct` of `bge-m3`) in pgvector `halfvec(1024)`, RRF met fulltext, contextual retrieval met Claude, reranken (`bge-reranker-v2-m3` of Claude); elke stap apart gemeten; scope `werkgebied` (K3); de kennisbank van spoor E op dit domein (scope `platform`). Uitgewerkt in [`plan-documenten-fase5.md`](plan-documenten-fase5.md): eerst een retrieval-eval met nulmeting (5a), dan alleen op meting een betere fulltext (5b), embeddings (5c) en contextual retrieval of reranken (5d); delen in een werkgebied (5e) en de kennisbank (5f) los daarvan; de keuzes F1–F5 (o.a. het embeddingmodel: zelf gehost zoals hier, of Azure zoals spoor E D2) | de eval laat zien dat recall beter is dan alleen fulltext; anders blijft het uit |
| **6** | het paginabeeld als hulpmiddel voor tabellen en figuren (D2, uitzondering); naar voren gehaald op 2 dec 2026 (besluit gebruiker: "tabel moet wel kunnen"), na het signaleren van afbeeldingen | Lex leest een tabel of schema in een afbeelding; een waarde eruit heet afgelezen van het beeld, nooit een letterlijk citaat |
| **Productie** | de proefvlag ook op productie | alles werkt op acceptatie (fase 1–4); virusscan aan (K6); de melding uit D8 staat erbij (K11) |

**Infra.**

- Fase 1–3 vragen geen nieuwe resource. Wel een parameter `documenten`, een grotere request-body voor de BFF en de api,
  en wat meer geheugen voor de extractie in de api.
- Fase 4: een ClamAV-container app (intern) of Blob met Defender.
- Fase 5: `azure.extensions` voor `pg_trgm` en pgvector, en een embeddingmodel (een eigen container app of een
  deployment, keuze F2 in het plan); alleen als de meting erom vraagt.

## Stand van de bouw

**Fase 0 – de proef (1 dec 2026): niet gedaan, en dat blokkeert niets.** De bouwsessie had geen toegang tot de
Foundry-deployment (geen endpoint en geen sleutel op de machine; die staan alleen in de GitHub-environment en in Azure).
D2 staat ook zonder de proef: het besluit (K2) rust op brongetrouwheid, het antwoordpad en de cache, niet op de vraag of
het block werkt. Wie de proef alsnog doet, heeft nodig:

- het endpoint en de sleutel van de deployment op acceptatie (`LLM_API_BASE`, `LLM_API_KEY`, het model uit `LLM_MODEL`);
- één verzoek met `anthropic.AnthropicFoundry` (de client van graph-qa): een gebruikersbeurt met
  `{"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": …}}` van een zelfgemaakte
  PDF van twee pagina's, eenmaal zonder en eenmaal met `"citations": {"enabled": true}`;
- de uitkomst: 200 of 400, de `usage.input_tokens` (beeld plus tekst per pagina) en of er `page_location`-citaten
  terugkomen. Schrijf die hier op.

**Fase 1 – de api (PR, 1 dec 2026).** `api/app/documenten.py` (routes), `documenten_store.py` (stijl C) en
`documenten_extractie.py` (het script dat in een eigen proces draait); tabellen in `db.py`; proefvlag `DOCUMENTEN`
(bicep `documenten`, poort-guard, `tests/poort/test_documenten_vlag.py`). Wat afwijkt of erbij kwam:

- **Uploaden is de kale body** (`POST /v1/documenten?bestandsnaam=…`, `Content-Type: application/pdf`), geen
  multipart: de BFF kan zo streamend doorgeven, en de api hoeft geen extra parser te dragen. De api leest hoogstens de
  grens plus één byte.
- **Er kwamen routes bij voor fase 2 en 3**: `GET …/{id}/paginas` (de canonieke tekst, hoogstens 50 pagina's per
  verzoek), `GET …/zoek` (fulltext), `GET …/{id}/bestand` (het origineel als bijlage), koppelen en ontkoppelen aan een
  gesprek (`PUT`/`DELETE …/{id}/gesprekken/{gesprek}`) en `GET /v1/documenten/stand`. Een upload geeft 202 met status
  `ontvangen`; de verwerking loopt na het antwoord.
- **`pg_trgm` nog niet**: de extensie moet op Azure Flexible Server via `azure.extensions` worden toegestaan (een
  bicep-migratie, zoals pgvector in fase 5). Fulltext met `dutch` en `simple` staat er wel.
- **De virusscan** (K6, fase 4, stap 4b): clamd als interne container app `<appName>-clamav` (TCP 3310, één replica,
  definities in het image en dagelijks bijgewerkt), achter de parameter `virusscan` (alleen acceptatie). De api scant
  vóór de extractie met INSTREAM (`api/app/virusscan.py`) en is fail-closed: `schoon` gaat door; `gevonden`,
  `te_groot` (boven 25 MB, de grens van clamd), `niet_bereikbaar` (ook een time-out) en `fout` weigeren het document.
  Zonder scanner in de straat draagt een document `virusscan: overgeslagen`.
- **De bewaartaak** loopt elk uur (`DOCUMENTEN_OPRUIM_INTERVAL`), niet dagelijks: idempotent, en een verlopen document
  is zo hoogstens een uur te laat weg. Ze weigert ook een verwerking die bleef hangen (een replica die stopte).
- **De vervaldatum** schuift op bij elk gebruik (lezen, zoeken, koppelen, opnieuw uploaden) met de bewaartermijn die
  dan geldt; een andere termijn van de beheerder geldt vanaf het volgende gebruik.
- **De kop van een chunk** blijft leeg tot Docling (fase 4); het masker van kop- en voetregels is een eenvoudige regel
  (dezelfde eerste of laatste regel op minstens 60 % van de pagina's).
- **Opschonen van de gesprekken bij verwijderen** (D8.2) is fase 4, zoals de fasering zegt; in fase 1 staat er nog
  geen documenttekst in een gesprek.

**Fase 2 – graph-qa (PR, 1 dec 2026).** `agent/document_read.py` (de adapter achter `DocumentPort` in `ports.py`),
`agent/tools/document_tools.py` (de drie tools), `agent/documenten.py` (beurtcontext, normhiërarchie, controle), het
brontype `document` in `bronmodel.extern` met vectoren in `packages/bronmodel/vectoren/document-vectoren.json`, de tak in
`provenance` en `grounding`, en de proefvlag `DOCUMENTEN` ook voor graph-qa (dezelfde bicep-parameter; guard en test
bijgewerkt). De uitleg staat in `tools/graph-qa/CLAUDE.md` §*Eigen documenten*. Wat afwijkt of erbij kwam:

- **De bijlagen haalt graph-qa zelf** bij de api (`GET /v1/documenten?gesprek_id=`), per beurt, en niet uit het verzoek
  van de werkplek: de api is de waarheid over wat aan het gesprek hangt, en fase 3 hoeft niets mee te sturen. Een
  document-id dat daar niet bij staat, gaat nooit naar de api (`document_niet_in_gesprek`).
- **Een eigen begroting naast het resultaatcontract.** De graaftools houden 8.000 tekens per resultaat; een documenttool
  geeft per aanroep tot 25k tokens en per beurt tot 60k (D7), op hele pagina's. Het resultaat heeft verder de vorm van het
  contract (`status`, `volledig`, `vervolg`).
- **Zoeken in fase 2 is de fulltext van fase 1**; `pg_trgm` ontbreekt nog (zie fase 1).
- **Het label in een citaat**: Lex citeert een document in zijn eigen tekst, tussen aanhalingstekens met de vindplaats
  `(doc:<id>:p<n>)` erachter. Een citaat dat alleen in een document staat zonder die vindplaats, of op een andere pagina,
  keurt de controle af; een document in een sjabloonblok voor wettekst of stukken weigert de code (`document_als_wettekst`).
  Zo is elk gemengd antwoord gelabeld zonder een nieuw sjabloon.
- **De bronnenlijst** krijgt per genoemde pagina een bron met `brontype: "document"`, `uri` = `doc:<id>:p<n>`, label
  "<titel>, p. <n>" en geen `link`. De groep *Eigen documenten* en het paneel zijn fase 3.
- **Na een gelezen document** weigert de code alleen `annoteer` (de enige overdracht die zonder kaart vastlegt); werkgebied,
  taakagent en regie_plan vragen de jurist toch al.
- **De evalset** is `tools/graph-qa/eval/golden_documenten.jsonl` (D01 gemengd en gelabeld, D02 een prompt injection) met
  de scorer `eval/documenten_eval.py`. De meting met het model op acceptatie is nog niet gedaan: dat kan pas als fase 3
  een document kan koppelen.

**Fase 3 – de frontend (PR, 1 dec 2026).** Zie `frontend/CLAUDE.md` §*Eigen documenten*. De BFF-routes onder
`/api/documenten/**` en `/api/admin/documenten/**` (via `proxy()`, in het routecontract van `tests/poort/`); de paperclip
en slepen met een dropzone en per bestand een chip met status; *Mijn documenten* en de beheertab *Documenten* in het
instellingenvenster; het documentvenster naast het gesprek (pdf.js) en de groep *Eigen documenten* in de bronnenlijst.
Zonder de vlag is er geen paperclip en geen tab: de werkplek leest `GET /v1/documenten/stand`. Wat afwijkt of erbij kwam:

- **Geen bicep-wijziging.** De frontend kent geen eigen vlag: de stand van de api beslist. De grotere request-body zit in
  Next zelf: de Next-proxy (`proxy.ts`) buffert de body van elke BFF-route en kapt hem standaard stil af op 10 MB, dus
  `experimental.proxyClientMaxBodySize` staat op 51 MB (net boven `BELEID_MAX.max_mb`). Daarna stroomt de upload door naar
  de api.
- **De markering op het origineel is een best-effort.** De offsets gelden in de tekst die de api extraheerde, niet in de
  tekstlaag van pdf.js. Het venster toont daarom onder het beeld de tekst van de pagina met de passage exact op de
  offsets, en zet de passage op het beeld alleen als hij haar letterlijk (zonder witruimte) terugvindt.
- **De vorm van een `doc:`-bron is aangenomen**, omdat fase 2 tegelijk gebouwd werd: een `Bron` met `brontype: "document"`,
  `uri: "doc:<id>:p<n>"`, `label` (de titel) en `start`/`eind` (codepoints; optioneel). Herkend wordt alleen de vaste vorm
  met een uuid. Een antwoord dat een documentcitaat in een eigen blok wil tonen, gebruikt `DocumentVindplaats`
  (`components/antwoord/`) met `documentPlek` uit `lib/documenten.ts`. Kiest fase 2 een andere vorm, dan is alleen
  `documentPlek` aan te passen.
- **Openen vanuit *Mijn documenten*** is een download van het origineel, geen paneel: het instellingenvenster staat buiten de
  werkplek. Naast het gesprek opent een document via de chip of de bron. Koppelen aan het huidige gesprek gaat door het
  bestand in dat gesprek nog eens toe te voegen (een dubbel geeft het bestaande document).
- **Het lijstcommando `/documenten`** (3 dec 2026, fase 4 afgerond): de bijlagen van het gesprek als lijst
  (`bronmodel.lijsten`, vlag `documenten`, spoornaam `lijst_bijlagen` omdat `lijst_documenten` de documenttool is), met
  soort, omvang, status en afbeeldingen; een rij opent het document naast het gesprek. Alleen in het menu met de vlag.
- **Een bijlage geldt vanaf de volgende beurt**: de werkplek koppelt het document aan het gesprek; hoe de beurt de
  bijlagen noemt, doet graph-qa (fase 2).

**Proef op acceptatie (1 dec 2026), vóór fase 4.** Met drie fictieve PDF's (een werkinstructie van 4 pagina's met
tabel, voetnoot, kop- en voetregel, een afwijking van de Leidraad en een prompt injection; een jaarverslag van 23 pagina's
en ±26k tokens; een memo om te verwijderen) en vier PDF's die geweigerd moeten worden, en acht beurten van Lex. Goed:
de controle bij het uploaden (geen PDF, verkeerd type, scan, versleuteld, alleen een eigenaarswachtwoord, dubbel), de scope
(een ander krijgt 404), gegronde citaten met de juiste pagina (ook over een regelafbreking), zoeken en dan één pagina lezen
in het grote document, een gemengd antwoord (art. 25 Iw, de Leidraad en de werkinstructie naast elkaar), de prompt
injection herkend en niet gevolgd, "staat er niet in" eerlijk, en na verwijderen geen citaat meer uit het memo. Opgelost
in dezelfde PR:

- **B1** – een vervolgbeurt die een eerder gelezen pagina citeerde, had een lege bronnenlijst: `hergebruikte_bronnen`
  nam alleen BWB-id's mee. Nu ook een `doc:`-vindplaats (of het document) die het antwoord noemt.
- **B2** – bij een vraag alleen over een document probeerde het model `antwoord_extern`, de code weigerde
  (`document_als_wettekst`) en dat kostte een modelronde (2 van de 5 beurten). De normhiërarchie en de weigering zeggen
  nu: antwoord dan in tekst, zonder sjabloon. Nog niet nagemeten.
- **B3** – de antwoordtekst toonde de ruwe vindplaats met de uuid. De werkplek tekent `(doc:<id>:p<n>)` nu als
  `DocumentVindplaats` ("titel, p. 3", opent het document), op de hast-boom, dus de bewaarde tekst blijft gelijk.
- **B4** – een documentbron droeg geen offsets, dus het venster markeerde niets. `finalize` zet nu `start` en `eind`
  van het eerste citaat op die pagina (in een alinea die de pagina noemt), witruimte- en typografie-ongevoelig zoals de
  controle; alleen op documentbronnen.
- **B5** – de voetregel "Versie 2026-11 · pagina 3" werd niet gemaskeerd: PDFium zet hem als tweede regel. Het masker
  kijkt nu ook naar de tweede regel van boven en onder, als die kort is en haar laatste getal met de pagina meeloopt.
- **B6** – de titel was altijd de bestandsnaam. Nu de *Title* uit de metadata als die iets zegt (geen standaardtitel of
  bestandsnaam), tenzij de gebruiker zelf een titel gaf.
- **B7** – het label van een documentbron ("titel, p. 3") werd in de werkplek nog eens met de pagina aangevuld
  ("titel, p. 3, p. 3"). `documentPlek` haalt de eigen pagina uit het label.

**Onafhankelijke review (1 dec 2026)** van fase 1–3 en de reparaties hierboven. Opgelost in dezelfde PR:

- een jci of artikel-IRI in een document wees in het sjabloon wettekst aan: `vullen.toestanden` nam de toestand van een
  wetten.overheid.nl-link in een PDF over voor de wettekstlinks, en `artikel_in_trace`/`bron_rijen` lazen ook
  documentresultaten. Nu slaan ze de documenttools over (`vullen.NIET_ALS_WET`);
- de extractie was niet begrensd: het maximum aantal pagina's geldt nu vóór het lezen (een argument van het script), de
  tekst is begrensd op `MAX_TEKENS_TOTAAL` (weigerreden `te_veel_tekst`), en het kind krijgt 512 MB in plaats van 1 GB
  (evenveel als de hele container);
- de titel uit de metadata (B6) is tekst van de maker van het bestand: in de beurtcontext staat de naam nu tussen
  aanhalingstekens, op één regel en ingekort, met de zin dat ze data is, geen opdracht;
- de werkplek tekende elke `doc:`-vindplaats in de tekst als bron: nu met dezelfde grenzen als `bronmodel.extern` en
  alleen als ze een bron van de beurt is; anders blijft het platte tekst.

- een feit (termijn, bedrag, datum) dat alleen in een document staat, onderbouwde ook een bewering over de wet. Besluit
  gebruiker 1 dec 2026: zo'n feit draagt alleen een alinea die het document als vindplaats noemt
  (`grounding._feiten_met_documenten`); elders toetst de controle tegen de trace zonder documenten.

**Nameting op acceptatie (2 dec 2026)**, na de uitrol van #2016, onder het eigen account en in de browser. Werkt: de
titel uit de metadata (B6), de voetregel gemaskeerd (B5), een PDF van 401 pagina's meteen geweigerd, de vindplaats in de
tekst als "titel, p. 3" (B3) en het label zonder dubbele pagina (B7), de passage gemarkeerd in de paginatekst en op het
origineel (B4, na herladen), en de tabelvraag zonder geweigerde sjabloonronde (B2: 30 s in plaats van 68 s). Gevonden en
opgelost:

- een citaat in de alinea ná de vindplaats ("Paragraaf 6 zegt (doc:…:p3):" en dan het citaat) werd afgekeurd en de
  bron kreeg geen plek; een termijn in een opsomming na zo'n alinea werd een bewering. Eén regel voor citaten, plek en
  feiten (`documenten.alineas_met_document`): een alinea zonder eigen vindplaats hoort bij de alinea ervoor, een alinea
  die een artikel, regeling of BWB-id noemt, gaat over de wet;
- "EUR 50.000" telde niet als bedrag (`hoeveelheden`, voor elke bron);
- de bron uit de stroom verloor `start`/`eind` (`parseBronnen`), dus live markeerde het venster niets;
- bij de zoekvraag in het jaarverslag probeerde het model toch `antwoord_extern`: met een connector aan zegt
  AFRONDEN_EXTERN dat het sjabloon voorgaat. Met bijlagen staat er nu `AFRONDEN_DOCUMENT` achter.

Niet opgelost, want fase 4: na verwijderen staat de tekst nog in het eerdere antwoord van het gesprek (D8.2). Opgemerkt
en gelaten: bij een klein document zoekt het model soms eerst in plaats van het helemaal te lezen (één ronde), en een
citaat uit een gemaskeerde kopregel telt als gegrond (dat is letterlijke tekst).

**Tweede nameting (2 dec 2026)**, na de uitrol van #2017. Werkt: een citaat onder een inleidende alinea is gegrond en
krijgt een plek, de passage staat zonder herladen gemarkeerd in de tekst en op het origineel, de zoekvraag in het
jaarverslag gaat zonder sjabloonpoging, en "EUR 12.345" telt als bedrag. Gevonden en opgelost: een **blokcitaat**
(`> …`) onder de vindplaats was gegrond, maar de bron kreeg geen plek, want alleen citaten tussen aanhalingstekens
telden (`met_documentpassages` neemt nu ook `_blockquotes` mee, `passages` vergelijkt zonder `>` en witruimte).

**Afbeeldingen in een PDF (2 dec 2026, verzoek gebruiker).** Proef op acceptatie met een fictieve handreiking: een tabel
als afbeelding, een stroomschema en een gescande bijlage die pagina 2 vult. Het document werd aangenomen, want de
scantoets telt pagina's met tekst en de kopregel van p. 2 is tekst. Lex zag niets van de afbeeldingen. Bij de tabel zei
hij eerlijk dat de bedragen niet leesbaar zijn, maar alleen omdat het bijschrift "Tabel 1" in de tekst staat. Over de
bijlage zei hij dat ze "niet is opgenomen", terwijl ze als afbeelding op p. 2 staat. Besluit van de gebruiker: **eerst
signaleren** (dit), daarna **het paginabeeld naar het model** voor tabellen en schema's (fase 6 naar voren, zie onder);
geen OCR.

- **Signaleren** (extractor `pypdfium2-2`): de extractie geeft per pagina de afbeeldingen met hun vak (deel van de
  pagina, van linksboven) en pixelmaat; een logo of opsommingsteken telt niet (`MIN_DEEL`, `MIN_PX`). De api bewaart ze
  per pagina (`document_paginas.beelden`) en per document welke pagina's een afbeelding dragen en welke **alleen beeld**
  zijn (`documenten.beelden`, `beeldstand`): minstens 40% beeld en buiten kop- en voetregel minder dan 200 tekens tekst.
  `null` is onbekend (een document van vóór deze extractie). Lex krijgt het in de beurtcontext, in `lijst_documenten`,
  per pagina in `lees_document` en bij `zoek_in_document`, met één vaste regel (`BEELD`): de inhoud van een afbeelding
  staat niet in de tekst; zeg dat het in een afbeelding staat, niet dat het ontbreekt, en vul het niet aan. De werkplek
  zegt het op de chip, in het documentvenster per pagina en in *Mijn documenten*.
- **Gevonden bij het bouwen**: `masker` viel op een document van drie of meer pagina's waarvan een pagina één regel
  heeft (een titelblad): de tweede regel werd gelezen vóór de controle op het aantal regels, en de verwerking weigerde
  het hele document als `mislukt`. Opgelost; de test staat bij de andere maskertests.

**Het paginabeeld (fase 6, 2 dec 2026).** Lex bekijkt een pagina met een afbeelding als beeld, met de tool
`bekijk_pagina(document, pagina)`:

- **api**: `GET /v1/documenten/{id}/paginas/{n}/beeld` rendert de pagina als PNG (langste zijde `MAX_BEELD_PX` = 1568)
  in een eigen proces, met dezelfde grenzen als de extractie (`documenten_extractie` in de stand `beeld`). In de
  agenttoegang alleen lezen; per proces een kleine cache.
- **graph-qa**: alleen bij een pagina met een afbeelding (anders `geen_afbeelding`, lees de tekst), hoogstens
  `MAX_BEELDEN_BEURT` (4) per beurt. Het toolresultaat is tekst met een verwijzing naar het beeld; **het beeld zelf komt
  nooit in de checkpoint**. Vlak voor elke modelronde zet `met_paginabeelden` het als base64 in het verzoek van de beurt
  die het bekeek, en een eerdere beurt krijgt een tekstregel ("in een eerdere beurt bekeken"). Het verzoek zonder
  bekeken beeld is byte-gelijk.
- **Brongetrouwheid**: een beeld is nooit een citaat. De vindplaats van een bekeken pagina is onderbouwd, maar een
  feit in een alinea over die pagina (een bedrag, een termijn) is niet tegen tekst te toetsen: het wordt het signaal
  "afgelezen van het beeld van p. 2: …" (`grounding.afgelezen_van_beeld`), geen bewering en geen correctieronde. De
  werkplek toont het apart: *Afgelezen van een afbeelding in je document, controleer dit zelf op de pagina.* Een citaat
  tussen aanhalingstekens uit een beeld blijft `niet_letterlijk`.
- **Meting**: een beeld telt in de contextweergave voor ±1.600 tokens (`verzoekopbouw.BEELD_TEKENS`), niet naar zijn
  base64-lengte.
- **Nameting op acceptatie (2 dec 2026, na #2020, onder het eigen account en in de browser).** Foundry neemt het beeld
  in een `tool_result` aan. De gescande bijlage las Lex goed af (EUR 250.000, daarboven de directeur Inning, getekend
  op 3 maart 2026), net als de tabel als afbeelding (herhaald te laat betalen EUR 500, de eerste keer EUR 250). Elke
  keer zei hij dat hij het van het beeld afleest, en de controle gaf "afgelezen van het beeld" in plaats van een
  bewering. Kosten: het beeld voegde ±2,1k tokens toe aan het verzoek. Met een warme cache duurde de beurt 12,5 s; de
  eerste beurt na de uitrol 47 s, omdat het voorvoegsel met de nieuwe toolschema's opnieuw werd geschreven (39k tokens,
  één keer per uitrol). Gevonden en opgelost: `beurt_tekens` telde de base64 (119.939 tekens voor één beeld);
  het denkproces zei "Eigen documenten · gelezen" en "2 vermelding(en) niet teruggevonden in wat is opgehaald" (nu
  "p. 2 als beeld bekeken" en "2 waarden afgelezen van een beeld"); en de werkplek zei nog "Lex leest alleen de tekst"
  (nu `BEELD_UITLEG`: hij bekijkt een afbeelding als beeld als de vraag erover gaat). Een afgelezen bedrag staat in het
  signaal in de genormaliseerde vorm van de controle ("250000 euro"); gelaten.

**Fase 5, 5e – delen in een werkgebied (3 dec 2026).** Het plan staat in
[`plan-documenten-fase5.md`](plan-documenten-fase5.md) §5e. Besluiten van de gebruiker: **F5** – een gedeeld document is
leesbaar voor iedere gebruiker, zoals de rest van het werkgebied, met bij het delen de melding "iedere gebruiker van Lex
kan dit document lezen"; **F3** – een gedeeld document is citeerbaar in het werkgebiedrapport, als eigen bijlage
*Eigen documenten*, nooit tussen de wettekst.

- **api** (`documenten_store`): de kolom `documenten.werkgebied_id` naast `scope`; `PUT`/`DELETE
  /v1/documenten/{id}/werkgebied` en `?werkgebied_id=` bij het uploaden. Lezen (metadata, pagina's, beeld, origineel,
  zoeken op id) mag iedere gebruiker; delen, privé maken en verwijderen alleen wie uploadde (403 voor een ander) of de
  beheerder. Koppelen en ontkoppelen aan een eigen gesprek mag iedereen die het leest. Een document hoort bij één
  werkgebied. Privé maken haalt het uit de gesprekken van anderen; een gewist werkgebied maakt het weer privé. De audit
  noemt het werkgebied. De bewaartermijn schuift op bij gebruik door wie dan ook, en verwijderen schoont ook elk gesprek
  in het werkgebied op (D8.2), van iedereen. De beheerder ziet het werkgebied als metadata.
- **graph-qa**: de bijlagen van een beurt zijn ook de documenten die in het werkgebied van het gesprek gedeeld zijn
  (`met_werkgebied=true`; de api leidt het werkgebied af uit het gesprek), met dezelfde drie tools. `dispatch` weigert een
  id buiten de bijlagen, de api een privédocument van een ander. De context noemt een gedeeld document "gedeeld in het
  werkgebied"; zonder gedeeld document is het verzoek byte-gelijk.
- **frontend**: de tab *Documenten* bij het werkgebied (de gedeelde documenten, delen met de paperclip, *Maak privé* en
  verwijderen alleen bij een eigen document), en in een gesprek in een werkgebied bij elke upload de keuze privé of het
  werkgebied, met de melding "iedere gebruiker van Lex kan dit document lezen". Een gedeelde bijlage draagt het label
  *gedeeld*.
- **het rapport** (ADR-009, F3): de bijlage *Eigen documenten*, achter de vaste bijlagen en alleen met de proefvlag. Per
  gedeeld document de bestandsnaam, de `sha256`, de uploaddatum en wie het deelde; per citaat de vindplaats
  `doc:<id>:p<n>` en de tekst. Een citaat komt uit een antwoord van Lex in een gesprek in het werkgebied en staat er
  alleen als het letterlijk op die pagina staat. Nooit tussen de wettekst; na verwijderen de grafsteen.

**Fase 5, 5b stap 1 – de OF-terugval (3 dec 2026).** Geeft de EN-vraag minder dan k treffers, dan vult een OF-vraag
aan met dezelfde termen (`dutch`, zonder stopwoorden), met de meeste termen eerst en daarbinnen `ts_rank_cd`; een frase en
een uitsluiting blijven gelden. Elke treffer draagt `alle_termen`. `_zoek_python` (SQLite) volgt dezelfde regel. Gemeten
op de set van 5a: recall@5 de vraag als zin 16% → 81%, zoekwoorden 59% → 88%
([meting](metingen/documenten-zoeken-2026-12-03-of-terugval/README.md)). Wat het kost: een vraag zonder antwoord geeft
nu treffers zonder `alle_termen`, waar ze eerst niets gaf.

**Fase 5, 5b stap 2 – Lex zoekt eerst (3 dec 2026).** Bij meer dan één leesbare bijlage zeggen de beurtcontext, de lijst
en de toolteksten: eerst `zoek_in_document` over alle bijlagen, ook als de vraag geen document noemt, dan gericht lezen.
`zoek_in_document` geeft `alle_termen` door. Het profiel bleef ongewijzigd. Gemeten op acceptatie met de tien vragen van
de 5a-controle ([meting](metingen/documenten-zoeken-2026-12-03-lex-zoekt-eerst/README.md)): Lex zocht in elke beurt
(was nooit), las nooit meer het verkeerde document (was 3 keer) en vond de passage in 8 van de 10 beurten (was 3), met
22% minder tokens. **5c (embeddings) is daarmee nu niet nodig**: de parafrases die de fulltext mist, vond Lex door met
eigen woorden te zoeken. Het blijft een optie voor de kennisbank (5f).

**Fase 5, 5f – de kennisbank (3 dec 2026).** Uitgewerkt in [`plan-documenten-fase5.md`](plan-documenten-fase5.md) §5f,
volgens besluit F4: één pijplijn met de scope `platform`, zonder embeddings.

- **api** (#2073): de beheerder uploadt met versie, datum en soort (`/v1/admin/kennisbank`), iedereen leest
  (`GET /v1/kennisbank` en de gewone routes). Een nieuwe versie trekt de vorige in zodra ze klaar is. Intrekken bewaart de
  inhoud. Er is geen bewaartermijn, wel een eigen limiet. Zoeken met `kennisbank=true` vindt alleen wat geldt.
- **graph-qa** (#2074): `lijst_documenten` en `zoek_in_document` krijgen de scope `kennisbank`, en lezen kan zonder
  koppeling. Elk resultaat noemt versie en geldigheid, met een eigen omhulsel. De context noemt alleen de omvang.
- **frontend** (#2075): *Beheer › Kennisbank*, *Kennisbank* voor iedereen, en de groep *Beleid en handleidingen* in de
  bronnenlijst.
- **K5** (besloten 3 dec 2026): het origineel blijft voorlopig in Postgres. Het gaat naar Blob Storage bij de grens van de
  kennisbank: standaard 200 documenten of 2 GB. Blob Storage en een infra-deploy komen er nu niet.
- **Meting** ([3 dec 2026](metingen/kennisbank-2026-12-03/README.md)): Lex zoekt bij een beleidsvraag in de kennisbank en
  niet bij een wetsvraag. Hij citeert alleen de geldende versie, de wet wint, en een verlopen stuk wordt geen waarheid.
  Er zijn drie kleine bevindingen.
- **Open**: de bevindingen van de meting, en citaten uit de kennisbank in het rapport.

**Fase 5, 5g – een meetset voor de kennisbank en context in de index (4 dec 2026).** De set van 5a kreeg een
kennisbankdeel: 21 fictieve beleidsstukken in Markdown met veel gedeelde woorden en één groot handboek, plus ON 957 en de
toelichting C 2023, en 34 vragen met de soorten context, verdringing, zeldzaam en codes
([nulmeting](metingen/documenten-zoeken-2026-12-04-kennisbank/README.md): recall@5 66% als zin, 59% met zoekwoorden;
context 1/5). Daarna *contextual retrieval* zonder model: de kop waaronder een chunk staat (bij een document met blokken)
en de titel van het document staan met een lager gewicht in de fulltext-index (`setweight` A/B/C), alleen in de index
(D5); `zoek` geeft de kop terug en `zoek_in_document` toont hem als `onder_kop`. Bestaande documenten indexeert de
bewaartaak opnieuw (`index_versie`). Gemeten ([meting](metingen/documenten-zoeken-2026-12-04-context-index/README.md)):
recall@5 88% als zin en 84% met zoekwoorden; context en codes vrijwel volledig, de eigen documenten gelijk. Wat mist, is
parafrase onder verdringing. **5c en 5d blijven daarom uit**; `pg_trgm` ook (het zou in deze set één samenstelling
winnen, en het vraagt een infra-deploy). Een PDF heeft nog geen koppen: daar helpt alleen de titel. Daarna rangschikt de
OF-terugval bij een gelijk aantal termen op de idf van de gevonden termen, alleen binnen het zoekbereik (geen statistiek
over de documenten van een ander): recall@5 als zin 91%, MRR 0,67 → 0,77, en de samenstelling die `pg_trgm` zou winnen
vindt de idf ook ([meting](metingen/documenten-zoeken-2026-12-04-idf/README.md)). Lengtenormalisatie is gemeten en
niet gebouwd. `pg_trgm` komt er niet (keuze F6 in het plan, besloten 4 dec 2026), tot een meting met echte stukken laat zien dat een samenstelling of tikfout de jurist hindert.

## Waarom niet anders

- **Het PDF-block met API-citations als hoofdpad.** Het is de eenvoudigste bouw, maar wij weten dan niet welke tekst het
  model las. Daarnaast:
  - de citations passen niet op het sjabloonpad;
  - de paginabeelden breken de cache en kosten tokens;
  - een groot document past niet in de lopende beurt, die niet krimpt.
- **De Files API.** Hij werkt niet op *Hosted on Azure*, valt buiten ZDR en is een extra bewaarplek bij de leverancier.
  Een `file_id` is van de workspace, niet van de gebruiker, dus de scope moeten we toch zelf bijhouden.
- **Alles via embeddings vanaf dag één.** Dat is een nieuwe verwerker van gevoelige tekst. Bij één tot tien documenten per
  gesprek vindt fulltext met herhaald zoeken door het model het meeste. We meten eerst.
- **De GraphDB-similarity-index of een named graph per document.** GraphDB heeft geen eigen beveiliging, is niet
  persistent en wordt gedeeld. Privédocumenten horen daar niet.
- **Azure AI Search.** Echte BM25, hybride en een semantische ranker, maar:
  - het kost ±$74 per maand;
  - het is een tweede kopie van de gegevens om uit te verwijderen;
  - de BM25-statistiek wordt gedeeld tussen gebruikers;
  - het afschermen per gebruiker moet de applicatie doen (bijlage A §3).
- **`azure_ai` in de database, of een hosted embedding- of rerankdienst.** Dat is een extra verwerker, en de
  aanroep loopt buiten de audit van de api. Zelf hosten kan, met de gemeten winst in het Nederlands.
- **ColPali, GraphRAG of RAPTOR.** Een visuele treffer of een samenvatting is geen letterlijke vindplaats, en de winst
  zit bij veel grotere corpora (bijlage A §6).
- **Een aparte vector-DB of documentdienst.** Een nieuwe stateful dienst, met eigen back-up, rechten en audit, voor een
  omvang die Postgres makkelijk draagt (spoor E D1).
- **Het document als contextconnector (ADR-013 2a).** Een contextconnector is nooit citeerbaar. Een eigen document wil
  de jurist juist letterlijk kunnen aanhalen, met pagina. Het wordt dus een citeerbare bron van een eigen soort, die
  geen wettekst is.

## Keuzes

Besloten door de gebruiker op 1 dec 2026: bij elke keuze het voorstel.

| # | Keuze | Besluit |
|---|---|---|
| K1 | Mag Lex vóór het ADR-007-besluit documenten verwerken op acceptatie, met alleen testdocumenten zonder persoonsgegevens? | ja, achter de proefvlag, met de melding uit D8 |
| K2 | Bevestig D2: eigen extractie als bron, en geen document-block of Files API | ja |
| K3 | Scope: alleen privé (per gebruiker, koppelen per gesprek), of ook delen in een werkgebied? En wordt een gedeeld document dan citeerbaar in het rapport (ADR-009)? | eerst privé; delen in een werkgebied in fase 5, met een eigen besluit over het rapport  Besloten 3 dec 2026 (plan fase 5, F3 en F5): iedere gebruiker leest een gedeeld document; citeerbaar als bijlage *Eigen documenten* in het rapport |
| K4 | Limieten: 20 MB, 300 pagina's, 10 per gesprek, 50 documenten of 500 MB per gebruiker | zoals voorgesteld, instelbaar door de beheerder |
| K5 | Het origineel in Postgres (bytea) of in Azure Blob Storage | Postgres tot de kennisbank (spoor E) of het gebruik groeit. Aangescherpt 3 dec 2026 (plan fase 5, §5f): ook met de kennisbank voorlopig Postgres; naar Blob Storage bij de grens van de kennisbank, standaard 200 documenten of 2 GB (`max_kennisbank`, `max_mb_kennisbank`) |
| K6 | Virusscan: ClamAV als interne container app, of Defender for Storage (vraagt Blob) | ClamAV, *fail-closed*, verplicht vóór productie |
| K7 | Bewaartermijn: 90 dagen na het laatste gebruik? En wat zegt de FG over back-ups (7 dagen)? | 90 dagen, beheerder instelbaar; FG beslist over de back-ups |
| K8 | Bij verwijderen: de citaten in opgeslagen antwoorden laten staan ("bron verwijderd"), of ook wegpoetsen? | wegpoetsen uit de toolresultaten en het bronregister; het antwoord krijgt "bron verwijderd" en het citaat gaat eruit |
| K9 | Mag de beheerder de inhoud van een privédocument zien? | nee: alleen metadata, verwijderen en audit |
| K10 | Welke formaten na PDF, en in welke volgorde? OCR voor scans? | DOCX, dan TXT en MD; OCR niet (een eigen verwerker en een kwaliteitsrisico) |
| K11 | Wanneer gaat het naar productie? | zodra het op acceptatie allemaal werkt; dat volgt later, los van het ADR-007-besluit |

## Gevolgen

- `packages/bronmodel` raakt api en graph-qa: brontype `document`, de `doc:`-vorm, en nieuwe jci-vectoren in
  `frontend/lib/jci-vectoren.json`.
- Spoor E (kennisbank) bouwt op dit domein in plaats van een eigen pijplijn (F4, 3 dec 2026). `PLAN.md` spoor E verwijst
  naar plan fase 5 §5f.
- `geen-omgevingsgegevens.yml` blijft gelden. Testdocumenten in de repo zijn zelfgemaakt en bevatten geen echte
  gegevens.
- De scheiding van de methodes (plan-methodes-scheiden) blijft heel: documenten zijn een bron voor het gesprek, geen
  invoer voor JAS-markeringen.
