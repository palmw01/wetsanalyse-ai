# ADR-019 — Bijlage A: de stand van de techniek, en wat past bij Lex

Soort: **onderzoek** · Datum: 2026-12-01 · Hoort bij: [ADR-019](adr-019-documenten-uploaden.md)

Vraag: wat is in 2025–2026 de beste manier om een eigen document in een LLM-agent te gebruiken? En wat daarvan past bij
Lex? Lex heeft vijf eisen:

- letterlijk en herleidbaar citeren (document, pagina en offset), getoetst door onze eigen grounding;
- één tot tien documenten per gesprek;
- Nederlandse tekst;
- elk extra extern model is een extra verwerker;
- alles draait op Azure Container Apps en PostgreSQL Flexible Server 16.

Alle bronnen zijn gelezen op 1 dec 2026. **Bron** betekent: zo staat het in de genoemde bron. **Afgeleid** betekent:
onze conclusie. **Niet geverifieerd** betekent: niet in de gelezen bronnen terug te vinden.

## 1. Lezen of zoeken

**Bron.**

- [Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval) (Anthropic, 19 sep 2024).
  - Elke chunk krijgt vóór het indexeren een korte context, geschreven door een LLM.
  - Het faalpercentage bij top-20 zakt dan:
    - met contextuele embeddings: −35%;
    - met contextuele BM25 erbij: −49%;
    - met reranking erbij: −67%.
  - Een kennisbank onder ±200k tokens kan volgens dezelfde post beter helemaal in de prompt, met caching.
- [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
  (Anthropic, 29 sep 2025).
  - Anthropic raadt retrieval *just in time* aan: de agent houdt lichte verwijzingen vast en laadt de inhoud met tools.
  - Claude Code zoekt met glob en grep in plaats van met een index, zodat er geen index veroudert.
  - Recall neemt af naarmate de context voller raakt (*context rot*).
- [Building agents with the Claude Agent SDK](https://claude.com/blog/building-agents-with-the-claude-agent-sdk)
  (29 sep 2025): begin met *agentic search*, en voeg semantisch zoeken pas toe voor snelheid of variatie. Semantisch
  zoeken is volgens de post minder nauwkeurig, lastiger te onderhouden en minder transparant.
- [Context Rot](https://www.trychroma.com/research/context-rot) (Chroma, 14 jul 2025): de prestaties dalen met de
  lengte van de invoer, sterker naarmate vraag en antwoord minder woorden delen.
  [NoLiMa](https://arxiv.org/abs/2502.05167) (ICML 2025) bevestigt dat: bij weinig woordovereenkomst zakken 11 van
  13 modellen bij 32k tokens onder de helft.
- [LaRA](https://arxiv.org/abs/2502.09977) (ICML 2025) en [Self-Route](https://arxiv.org/abs/2407.16833) (EMNLP 2024):
  er is geen silver bullet. Een sterk model doet het met lange context meestal beter, vooral bij vergelijken en
  redeneren. RAG is veel goedkoper. Per vraag kiezen haalt bijna de kwaliteit van lange context, voor minder.

**Afgeleid voor Lex.**

- Het hybride pad van ADR-019 §D3 is de stand van de techniek:
  - een klein document helemaal lezen;
  - een groot document laten doorzoeken door het model zelf.
- De drempel van 25k tokens is voorzichtig, en dat is goed: context rot pleit ervoor om **één document tegelijk** te
  lezen en niet alle tien.
- Het model herformuleert zelf in het Nederlands. Dat vangt een deel van de lexicale missers op die NoLiMa beschrijft.

## 2. Zoeken in het Nederlands

**Bron.**

- [BEIR-NL](https://arxiv.org/abs/2412.08329) (dec 2024): BM25 is in het Nederlands een sterke basis. Alleen grote dense
  modellen die voor retrieval getraind zijn, doen het beter. BM25 met een reranker komt dicht bij de beste.
- [Barata](https://arxiv.org/abs/2608.02112) (aug 2026), op MTEB-NL: BM25 plus dense met RRF geeft kleine, significante
  winst (MRR +0,004 tot +0,061). De auteur raadt dat aan als standaard voor het Nederlands.
- [Evaluating Chunking](https://www.trychroma.com/research/evaluating-chunking) (Chroma, jul 2024): de strategie
  verschuift de recall tot ±9%. Chunks van ±200 tokens zonder overlap waren consequent sterk. Grote chunks met overlap
  scoorden het slechtst op precisie.
- **Late chunking** ([arXiv 2409.04701](https://arxiv.org/abs/2409.04701)) geeft bescheiden winst. Volgens een
  samenvatting van derden is dat ±3% nDCG; dat getal is niet geverifieerd in het paper zelf.

**Afgeleid.**

- Fulltext in Postgres is een verdedigbare eerste stap. Embeddings met RRF zijn een stap vooruit, geen sprong.
- Zoek in kleine eenheden van ±200–400 tokens langs de structuur van het document (koppen, genummerde alinea's,
  pagina's). Lees daarna de hele pagina of sectie eromheen (*small-to-big*). Dat is precies `zoek_in_document` →
  `lees_document`.

## 3. Wat Azure en Postgres bieden

**Bron**
([extensieversies](https://learn.microsoft.com/en-us/azure/postgresql/extensions/concepts-extensions-versions),
10 jul 2026):

- Op PostgreSQL 16 zijn beschikbaar:
  - `vector` (pgvector **0.8.7**);
  - `pg_diskann` 0.6.6;
  - `pg_trgm`, `unaccent` en `dict_xsyn`;
  - `azure_ai`.
- **Geen enkele BM25-extensie** staat erbij: geen `pg_search` (ParadeDB), geen `pg_textsearch` en geen `vchord_bm25`.
  `pg_textsearch` bestaat alleen op Azure HorizonDB, een ander product.
- Een extensie zet je aan via de serverparameter `azure.extensions`, en daarna met `CREATE EXTENSION`
  ([how-to](https://learn.microsoft.com/en-us/azure/postgresql/extensions/how-to-allow-extensions)).
- Over pgvector ([README](https://github.com/pgvector/pgvector)):
  - HNSW kan op een lege tabel worden gebouwd;
  - `halfvec` halveert de opslag;
  - een `WHERE` op eigenaar werkt bij een benaderende index pas ná de scan, en geeft dan te weinig rijen;
  - `hnsw.iterative_scan` (sinds 0.8) lost dat op.
- Over de ingebouwde fulltext ([PostgreSQL 16](https://www.postgresql.org/docs/16/textsearch-controls.html)):
  - `ts_rank` en `ts_rank_cd` kennen geen IDF;
  - `websearch_to_tsquery` neemt invoer van de gebruiker aan zonder syntaxfouten;
  - de configuratie `dutch` (snowball) zit in de kern.
- **Azure AI Search** kost in West Europe op Basic ±$74 per maand
  ([prijzen](https://azure.microsoft.com/en-us/pricing/details/search/)).
  - Het afschermen per gebruiker is een filter dat de applicatie zelf moet afdwingen
    ([security trimming](https://learn.microsoft.com/en-us/azure/search/search-security-trimming-for-azure-search)).
  - De BM25-statistiek telt de documenten van andere gebruikers mee.
- `azure_ai` (preview) laat de **database zelf** een model aanroepen om te embedden of te herrangschikken.

**Afgeleid.**

- **Fase 1** gebruikt:
  - een gegenereerde `tsvector` met `dutch` (gestemd) en `simple` (exacte termen), met een GIN-index;
  - `websearch_to_tsquery` en `ts_rank_cd` met normalisatie;
  - `pg_trgm` voor artikelnummers, tikfouten en samenstellingen. Snowball splitst "inkomstenbelasting" niet.

  Het ontbreken van IDF weegt bij één tot tien documenten van één gebruiker weinig.
- **Vectoren in fase 5:** `halfvec(1024)` in dezelfde Postgres, met **exact zoeken binnen de documenten van de
  gebruiker of het gesprek**. Bij die omvang is dat snel en geeft het volledige recall. HNSW met
  `iterative_scan = strict_order` komt pas als het nodig is.
- **Valt af:**
  - `pg_diskann`: dat loont pas boven 1M rijen;
  - Azure AI Search: een tweede kopie van de gegevens, een tweede plek om uit te verwijderen, gedeelde statistiek en
    een eigen verwerker;
  - `azure_ai`: de database stuurt dan tekst naar een model, buiten de audit van de api.
- **Niet geverifieerd:** of de crash die een gebruiker meldde met pgvector 0.8.0 op Flexible Server
  ([Q&A](https://learn.microsoft.com/en-us/answers/questions/2284930)) met 0.8.7 nog speelt. Het geheugen van
  B1ms (2 GiB, uit het hoofd) is ook niet nagekeken. Beide horen bij de proef in fase 5.

## 4. Embeddings en rerankers voor het Nederlands

**Bron.** [MTEB-NL](https://arxiv.org/abs/2509.12340) (sep 2025, Findings ACL 2026) telt 40 Nederlandse datasets, onder
andere de juridische sets bBSARD-NL (wetsartikelen zoeken) en LegalQA-NL. Een selectie:

| model | omvang | retrieval | bBSARD-NL | LegalQA-NL | licentie |
|---|---|---|---|---|---|
| multilingual-e5-large-instruct | 560M | 61,4 | – | – | MIT |
| bge-m3 | 568M | 60,0 | 24,1 | 81,2 | MIT (niet geverifieerd) |
| multilingual-e5-large | 560M | 59,1 | 23,8 | 77,5 | MIT (niet geverifieerd) |
| e5-large-trm-nl (E5-NL) | 355M | 58,2 | 42,3 | 45,6 | MIT |
| Qwen3-Embedding-0.6B | 596M | 57,1 | 19,9 | 69,5 | Apache-2.0 |
| Qwen3-Embedding-4B | 4B | 64,2 | 38,5 | 79,2 | Apache-2.0 |

- Azure OpenAI `text-embedding-3-small/-large` en Cohere zijn niet in MTEB-NL gemeten.
  - `-large` is als *Regional Standard* beschikbaar in Sweden Central.
  - Beide zijn er als *Data Zone Standard (EU)*
    ([regio's](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability),
    3 sep 2026).
- Rerankers:
  - Cohere Rerank v4.0 is via Azure in de Data Zone EU beschikbaar;
  - `bge-reranker-v2-m3` (Apache-2.0, ±0,6B) kan zelf gehost worden;
  - de jina-modellen zijn CC-BY-NC en dus ongeschikt.
  - Een Nederlandse benchmark voor rerankers is niet gevonden.

**Afgeleid.**

- Een model van 300–600M parameters past als int8-ONNX op 2 vCPU/4 GB. Een schatting is 5–20 chunks per seconde bij
  het inlezen en 50–150 ms per zoekvraag; dat is **niet gemeten**.
- Zelf hosten in een eigen interne container app betekent **geen nieuwe verwerker**. Dat weegt hier zwaarder dan
  een paar punten MTEB.
- De kandidaten zijn `multilingual-e5-large-instruct` of `bge-m3`, beide MIT. `bge-m3` scoort het best op LegalQA-NL.
- Een hosted model (Azure OpenAI in Sweden Central) is het alternatief als zelf hosten te traag blijkt. Dat is dan
  wel een nieuwe verwerking die in het register moet.
- **Contextual retrieval** kan zonder extra verwerker: Claude is al de verwerker. Lex schrijft dan bij het inlezen per
  chunk één zin context, die alleen in de index komt. **Die zin is nooit citeerbaar** en komt niet in de paginatekst.
- **Reranken** kan met `bge-reranker-v2-m3`, zelf gehost. Een andere optie: Claude kiest in de lus zelf uit de top-20,
  wat Lex nu al doet bij de wet.

## 5. Extractie

**Bron.**

- **pypdfium2** is BSD-3/Apache-2.0 ([PyPI](https://pypi.org/project/pypdfium2/), 5.15.2, nov 2026).
  - Het is het snelst: ±4 ms per document tegen 17–23 ms voor pdfminer en pdfplumber. Dat getal komt uit een
    benchmark van de maker van een concurrerende bibliotheek
    ([pdf_oxide](https://docs.rs/crate/pdf_oxide/0.3.75)).
  - Het heeft een tekst-API per pagina (`get_text_range`), en per teken een kader (`get_charbox`).
  - De makers raden een sandbox aan voor onvertrouwde invoer.
- **Docling** ([GitHub](https://github.com/docling-project/docling), MIT, 2.155.0, 30 nov 2026; layoutmodel `heron`
  Apache-2.0):
  - leest koppen, lijsten, tabellen (TableFormer), kop- en voetteksten en voetnoten;
  - geeft per element `page_no`, `bbox` en `charspan`;
  - kan exporteren naar Markdown en JSON, en kent een chunker langs de structuur;
  - kost op een x86-CPU ±3 s per pagina zonder OCR ([technisch rapport](https://arxiv.org/html/2501.17887v1));
  - had in 2026 een reeks advisories (XXE, path traversal, RCE via YAML in docling-core), in backends buiten PDF en
    DOCX. Ze zijn opgelost vanaf 2.94.
- **Bekende CVE's in de andere bibliotheken:** pdfminer.six had een codeuitvoering via een pickle-CMap
  (CVE-2025-64512, opgelost in 20251107; een verwante melding tot 20251230), en pypdf een reeks DoS-lussen.
- **Licenties die afvallen:**
  - PyMuPDF is AGPL-3.0;
  - de gewichten van Marker vallen onder een gewijzigde OpenRAIL-M met een omzetgrens;
  - MinerU heeft een eigen licentie met een vermeldplicht.
- **VLM-parsers** zoals olmOCR (7B, GPU) schrijven de tekst opnieuw in plaats van hem te extraheren.
- **Azure Document Intelligence** verwerkt in de regio en wist invoer en uitvoer binnen 24 uur
  ([privacy](https://learn.microsoft.com/en-us/legal/cognitive-services/document-intelligence/data-privacy-security)).
  De prijs is niet geverifieerd.
- **DOCX** kent geen pagina's: paginanummers zijn velden die pas bij het weergeven worden berekend. lxml 6.1 lost
  interne entiteiten standaard op. Een XML-parser moet daarom expliciet dichtgezet worden.

**Afgeleid.**

- **Twee lagen.**
  - De **canonieke tekst** per pagina komt van pypdfium2, ongewijzigd op een gedocumenteerde NFC-normalisatie na, met
    een hash. Daartegen toetst de grounding.
  - De **structuurlaag** van Docling is afgeleid en niet gezaghebbend: koppen, tabellen als Markdown, kop- en
    voetteksten en voetnoten. Elk element wordt naar spans in de canonieke paginatekst gemapt. Wat niet matcht, wordt
    gemarkeerd en nooit overschreven.
- **Kop- en voetteksten worden een masker**, een lijst uitgesloten spans per pagina. De offsets blijven zo kloppen.
  De "schone" weergave is de canonieke tekst min het masker.
- **Docling komt niet in het api-image** (PyTorch, ruim 1 GB, niet geverifieerd voor de huidige versie). Het draait als
  eigen extractie-job of interne container app:
  - zonder netwerk;
  - met de modellen in het image;
  - alleen met de formaten PDF en DOCX aan.

  In fase 1 levert pypdfium2 alleen de canonieke tekst, met een eenvoudige heuristiek voor kop- en voetregels die op
  elke pagina terugkomen. Docling volgt in fase 4.
- **De locator voor DOCX** is een vast pad in het document, geen pagina:
  - `b17`: het 17e blok in de documentvolgorde, tabellen meegeteld;
  - binnen een tabel `t2/r3/c1/p0`;
  - voetnoten en kopteksten krijgen een eigen naamruimte (`fn5`, `hdr`);
  - daarbij komen het kopnummer en de offsets binnen het blok.

  De gezaghebbende tekst komt uit een eigen walker op python-docx, met `defusedxml`.
- **OCR, later en optioneel**, lokaal (Docling met RapidOCR of Tesseract). De tekst krijgt dan de status *OCR, niet
  letterlijk zeker*.

## 6. Visueel zoeken, grafen en samenvattingen

**Bron.**

- [ViDoRe V3](https://arxiv.org/abs/2601.08620) (ACL 2026): visuele retrievers (ColPali-familie) winnen op visueel
  rijke pagina's, maar hebben moeite met fijne lokalisatie.
- Claude kan beelden in een PDF niet citeren
  ([citations](https://platform.claude.com/docs/en/build-with-claude/citations)).
- [RAPTOR](https://arxiv.org/abs/2401.18059) (een boom van samenvattingen) en
  [GraphRAG](https://arxiv.org/abs/2404.16130) richten zich op vragen over een heel corpus van ±1M tokens.

**Afgeleid.** Niet voor Lex:

- Een visuele treffer is een paginabeeld, geen tekstspan. Dat is dus geen letterlijke vindplaats.
- Samenvattingen zijn geen letterlijke tekst. Bij een handvol documenten is een inhoudsopgave per document goedkoper.
  Die inhoudsopgave komt uit de koppen van de structuurlaag en gaat mee in `lijst_documenten`.

## 7. De citations van de API

**Bron.**

- `search_result`-blocks in een toolresultaat geven citations met gegarandeerd geldige verwijzingen naar de
  aangeleverde blokken ([search results](https://platform.claude.com/docs/en/build-with-claude/search-results)).
- Citations en structured outputs gaan niet samen.

**Afgeleid.** Het is aantrekkelijk als tweede, door de API gegarandeerde verwijzing naast onze eigen toets. Maar:

- het antwoord van Lex is een toolaanroep op een sjabloon (ADR-008), en daarin komen geen citations;
- citations aan of uit zetten breekt de cache (ADR-015).

**Voorstel:** niet in de bouw. Wel één meting in fase 2: dezelfde vragen met `search_result`-blocks en citations op het
vrije antwoordpad, en dan vergelijken hoe vaak onze toets en de citations van de API het oneens zijn. Als ze het nooit
oneens zijn, voegt het niets toe.

## 8. Meten

**Bron.**

- [ALCE](https://arxiv.org/abs/2305.14627) (EMNLP 2023) meet *citation recall* (wordt de bewering door het citaat
  gedragen?) en *citation precision* (is elk citaat nodig?).
- [RAGAS](https://arxiv.org/abs/2309.15217) meet zonder referentie.
- [ARES](https://arxiv.org/abs/2311.09476) kalibreert kleine beoordelaars met een paar honderd menselijke labels.

**Afgeleid.** De meetset voor documenten (eval-cases in graph-qa, naast `eval/golden.jsonl`) meet:

1. **Letterlijke geldigheid.** Staat het citaat op de genoemde pagina en offsets? Dat is deterministisch, dus het is
   een **poort**, geen metriek.
2. **Dragen.** Wordt de bewering door het citaat gedragen (ALCE-recall)? Een modelbeoordelaar, plus een steekproef door
   een jurist.
3. **Precisie** van de citaten.
4. **Recall@k van het zoeken**, op een kleine Nederlandse set vraag → passage uit zelfgemaakte testdocumenten.
5. **Terecht niet antwoorden.** Bij een vraag waarvan het antwoord niet in het document staat, zegt Lex dat.
6. **Een prompt injection** in een document wordt niet uitgevoerd.
7. **De normhiërarchie.** Een gemengde vraag houdt wet en document gescheiden.

Fase 5 (embeddings, rerank, contextual retrieval) gaat pas aan als (4) laat zien dat fulltext treffers mist. Elke stap
wordt apart gemeten (ablatie), zoals bij de bronselectie.

## 9. Samengevat: nu, later, niet

| | wat | waarom |
|---|---|---|
| **nu (fase 1–3)** | canonieke tekst per pagina met pypdfium2; een klein document helemaal lezen en een groot document laten doorzoeken door het model; fulltext met `dutch` + `simple` + `pg_trgm`; chunks van 200–400 tokens langs de structuur, met small-to-big naar de pagina; de eigen letterlijke toets als poort; de meetset van §8 | stand van de techniek volgens Anthropic en de literatuur; geen nieuwe verwerker; één opslag |
| **later (fase 4)** | Docling als structuurlaag in een eigen job (tabellen, koppen, masker voor kop- en voetteksten, inhoudsopgave); DOCX met een eigen walker en bloklocator | betere leesvolgorde en tabellen, zonder de canonieke tekst los te laten |
| **later (fase 5), alleen op meting** | zelf gehoste embeddings (`multilingual-e5-large-instruct` of `bge-m3`) in `halfvec(1024)`, exact per gebruiker, RRF met fulltext; contextual retrieval met Claude; reranken met `bge-reranker-v2-m3` of door Claude | de gemeten winst in het Nederlands; geen extra verwerker |
| **misschien (fase 6)** | lokale OCR met de status *niet letterlijk zeker*; Azure Document Intelligence als opt-in per upload | alleen als scans echt nodig blijken |
| **niet** | Azure AI Search, `azure_ai` in SQL, pg_diskann, ColPali/ColQwen, GraphRAG/RAPTOR, VLM-parsers, PyMuPDF, de gewichten van Marker, jina-modellen, een hosted embedding- of rerankdienst zonder meting | een tweede kopie of een extra verwerker; geen letterlijke vindplaats; een licentie die niet past; winst pas bij een veel groter corpus |
