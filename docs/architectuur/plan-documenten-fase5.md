# Plan: eigen documenten, fase 5

Soort: *plan* (zie [`../README.md`](../README.md)) · 3 december 2026 · hoort bij [ADR-019](adr-019-documenten-uploaden.md)

Fase 1–4 en 6 staan op acceptatie; 4d (Docling) is na een meting niet gebouwd (zie
[`plan-documenten-fase4.md`](plan-documenten-fase4.md) §*4d*). Fase 5 heeft in de ADR twee kanten die niets met elkaar
te maken hebben: **beter zoeken** (embeddings, RRF, contextual retrieval, reranken) en **delen** (scope `werkgebied`, K3,
en de kennisbank van spoor E met scope `platform`). Voor het zoeken zegt de ADR: *klaar als de eval laat zien dat recall
beter is dan alleen fulltext; anders blijft het uit.* Daarom begint fase 5 met meten, niet met bouwen.

## Wat er nu staat

- **Zoeken** (`api/app/documenten_store.py`, `zoek`, route `GET /v1/documenten/zoek`): Postgres-fulltext per chunk,
  `to_tsvector('dutch') || to_tsvector('simple')`, de vraag als `websearch_to_tsquery('dutch') ||
  websearch_to_tsquery('simple')`, gerangschikt met `ts_rank_cd`, hoogstens 50 treffers (graph-qa vraagt er standaard 10).
  Een chunk is een span van hoogstens 1.600 tekens (±400 tokens, `CHUNK_TEKENS`) in de canonieke paginatekst; de kop
  van een chunk blijft leeg (er is geen structuurlaag). Een in een PDF afgebroken woord staat sinds #2048 aaneen én met
  streepje in de index.
- **Wat ontbreekt t.o.v. de ADR.** `pg_trgm` (D3, D5) is niet gebouwd en staat niet in `azure.extensions`; er is geen
  extensie toegestaan in `main.bicep`.
- **Een eigenschap die de meting moet laten zien.** `websearch_to_tsquery` maakt van de woorden een **EN**: een chunk komt
  alleen terug als elk woord (na stopwoorden en stemming) erin staat. De tool zegt het model "de woorden waarop je zoekt",
  dus met drie of vier zoekwoorden valt een passage af zodra één woord er anders staat ("termijn" tegen "binnen zes
  weken"). Het model kan opnieuw zoeken met minder of andere woorden, en doet dat ook. De testvorm zonder Postgres
  (`_zoek_python`, SQLite) telt juist hoe vaak de termen voorkomen, dus een **OF**: de tests zien deze eigenschap niet.
- **De evalset** `tools/graph-qa/eval/golden_documenten.jsonl` heeft twee rijen (D01 gemengd, D02 prompt injection) en
  toetst Lex als geheel: tools, brontypen, labels, injectie. Er is geen eval op het zoeken zelf.
- **De meetdocumenten van 4d** staan niet in de repo: fictieve bestanden (werkinstructie als DOCX en PDF, nieuwsbrief in
  twee kolommen, Markdown-notitie) en twee openbare PDF's van de Belastingdienst (ON 957, Toelichting C-biljet 2023).

## Volgorde

| Stap | Wat | Wanneer |
|---|---|---|
| **5a** | Een retrieval-eval op documenten, en de nulmeting met de fulltext van nu | Eerst. Geen infra, geen model, geen tokens. |
| **5b** | De fulltext verbeteren zonder nieuw model: een OF-terugval en `pg_trgm` | Alleen voor de soorten vragen waarin 5a missers toont. |
| **5c** | Embeddings met RRF | Alleen als 5a, na 5b, laat zien dat fulltext treffers mist die een embedding wél vindt. Infra: pgvector, en een model (F2). |
| **5d** | Contextual retrieval en reranken | Alleen als 5c meetbaar beter is maar nog niet goed genoeg. Elke stap apart gemeten. |
| **5e** | Delen in een werkgebied (scope `werkgebied`, K3) | Los van het zoeken; vraagt F3 en F5. |
| **5f** | De kennisbank (spoor E, scope `platform`) | Na 5e: dezelfde scope-mechaniek, met de beheerder als eigenaar; F4 besloten. Gebouwd (#2073–#2076, 3 dec 2026), zonder embeddings. |
| **5g** | Context in de index (titel en kop, zonder model) en een meetset voor de kennisbank | Na 5f, vóór 5c en 5d: goedkoop, geen infra en geen tokens. De meetset beslist of 5c en 5d terugkomen. |

Elke bouwstap is een eigen PR met dezelfde eval ervoor en erna. Wordt recall niet beter, dan blijft de stap uit, en dat
staat in de ADR (§*Stand van de bouw*).

## 5a. Retrieval-eval en nulmeting

**Stand (3 dec 2026): af.** Set, script, test en de nulmeting op Postgres staan er; zie
[`metingen/documenten-zoeken-2026-12-03/`](metingen/documenten-zoeken-2026-12-03/README.md). Zoekwoorden recall@5 67%
(parafrase 1/5), de vraag als zin 10%. Daarna kwamen de twee openbare PDF's erbij, en de Lex-controle op acceptatie; zie
[`metingen/documenten-zoeken-2026-12-03-openbaar/`](metingen/documenten-zoeken-2026-12-03-openbaar/README.md).
Zoekwoorden recall@5 59%, de vraag als zin 16%. Een groot document verdringt een treffer uit een ander document buiten de
top 10. In tien beurten riep Lex `zoek_in_document` nul keer aan. Hij las het hele document dat op titel het meest
beloofde, en dat was drie keer het verkeerde. Twee afwijkingen van het plan hieronder:

- `GET /v1/documenten/zoek` is van buiten niet te bereiken: de BFF heeft er geen route voor. De controle op acceptatie
  liep dus via Lex.
- Op acceptatie staan alleen de vier kleine documenten. Elk staat er als PDF met hun geëxtraheerde tekst; de
  toelichting staat er niet op. De CSP laat alleen een upload toe waarvan de bytes in het script staan.

**De set.** `api/scripts/documenten_zoeken.json` (bij het meetscript, want het meet de api; de Lex-eval
`golden_documenten.jsonl` staat los), met de documenten als tekst per pagina. Per vraag: het document, de zoekvraag, de verwachte
vindplaatsen (pagina of blok, met een stukje letterlijke tekst dat in de treffer moet staan, zodat een andere chunkgrens
de rij niet breekt) en de soort. Per soort een paar rijen, en bij elke rij twee vormen van de vraag: **de vraag van de
jurist** in gewone taal, en **de zoekwoorden die het model stuurt** (twee tot vier woorden). Zo meet de set de EN-eigenschap
hierboven apart. Soorten:

- letterlijk: de woorden van de vraag staan in de tekst;
- parafrase: andere woorden, dezelfde betekenis ("hoe lang heb ik om bezwaar te maken" tegen "binnen zes weken na de
  dagtekening");
- samenstelling en afbreking ("invorderingsrente" tegen "rente bij invordering", een afgebroken woord);
- nummer of code ("vraag 25a", "artikel 9.2", "ON 957");
- een tabelwaarde ("het percentage van 3,29%");
- geen antwoord: het staat er niet in. Telt niet in recall; de meting legt vast wat er toch terugkomt.

**De documenten.** Alleen fictieve documenten en openbare stukken zonder persoonsgegevens (K1). De fictieve documenten
van 4d staan niet in de repo; de set heeft daarom drie eigen fictieve documenten als tekst (een werkinstructie, een
nieuwsbrief, een memo; zelfgemaakt, `geen-omgevingsgegevens.yml` blijft gelden). De twee openbare PDF's komen
**niet** in de repo: de set noemt hun bron-URL en `sha256`, zoals `docs/wetsanalyse/bronnen/manifest.json`, en de meting
haalt ze op en toetst de hash. Zo gaat er geen werk van derden in de publieke repo, en meten we wel op echte opmaak.

**De meting** draait zonder Lex: `documenten_store.zoek` rechtstreeks, lokaal tegen een Postgres-container (de tekst uit
de set direct in de store, de PDF's door de echte extractie), zodat het herhaalbaar is en niets op acceptatie raakt.
Maten per soort en per vorm van de vraag: recall@5 en recall@10 (staat een verwachte vindplaats in de eerste k treffers)
en MRR. Daarna één controle op acceptatie met dezelfde documenten. Gepland was via `GET /v1/documenten/zoek` (de
acceptatie-MCP). Die route heeft geen BFF, dus de controle ging via Lex (zie *Stand*).

**En met Lex, licht** (ADR-010, licht regime): alleen voor de soorten waarin de api-meting missers toont, één run per
vraag via de acceptatie-MCP. Vindt het model de passage toch door opnieuw te zoeken (*agentic search*, D3), dan is de
misser op api-niveau geen misser voor de jurist, en dat weegt mee bij 5b–5c. Tokens: een paar beurten, in het
meetlogboek.

**Klaar als:** de set staat in de repo met een test die haar vorm toetst (`api/tests/test_documenten_zoeken_meting.py`),
het meetscript staat in `api/scripts/meet_documenten_zoeken.py`, en de nulmeting staat in `docs/architectuur/metingen/documenten-zoeken-<datum>/` met een regel in
het meetlogboek.

## 5b–5d. Beter zoeken (alleen na 5a)

**Wat 5a voor 5b zegt (3 dec 2026).** De OF-terugval is nodig, maar alleen hij lost de missers van de Lex-controle niet
op. Lokaal mist de EN één op de drie zoekvragen met zoekwoorden en vrijwel elke vraag als zin, en bij een groot document
zoekt Lex. Maar met meer kleine bijlagen kiest Lex een document op titel en leest het helemaal; drie van de tien beurten
lazen het verkeerde. Daarom twee stappen in 5b, elk gemeten:

1. de OF-terugval (code in de api, geen model, geen infra);
2. bij meer dan één bijlage eerst `zoek_in_document` over alle bijlagen, en dan lezen wat het vond. Dat is een wijziging
   in de tooltekst of het profiel, dus een meting (ADR-010). Zonder stap 1 zou zo'n zoekvraag als zin weer bijna niets
   vinden.

- **5b. Fulltext beter, zonder model.**
  **Stand (3 dec 2026): de OF-terugval is gebouwd en gemeten**
  ([`metingen/documenten-zoeken-2026-12-03-of-terugval/`](metingen/documenten-zoeken-2026-12-03-of-terugval/README.md)):
  recall@5 de vraag als zin 16% → 81%, zoekwoorden 59% → 88%. Binnen de aanvulling gaat het aantal termen vóór
  `ts_rank_cd` (alleen `ts_rank_cd`: 69% als zin). Een vraag zonder antwoord geeft nu treffers; die dragen
  `alle_termen: false`. Stap 2 (Lex zoekt eerst) volgt.
  - *OF-terugval*: geeft de EN-vraag minder dan k treffers, dan vult een OF-vraag (dezelfde termen met `|`) aan, gerangschikt
    met `ts_rank_cd`. Geen extensie, geen nieuwe verwerker. De SQLite-vorm wordt dan gelijk aan Postgres.
  - *`pg_trgm`*: een GIN-index met `gin_trgm_ops` op de chunktekst en `word_similarity()` als tweede ranglijst, samengevoegd
    met RRF; voor nummers, tikfouten en samenstellingen. Vraagt `azure.extensions` in `main.bicep` (een infra-deploy) en
    een guard in de poort dat alleen de bedoelde extensies aan staan.
  - Elk alleen voor de soorten waarin 5a missers toont; de OF-terugval eerst, want die raakt geen infra.
  **Stap 2 gebouwd en gemeten (3 dec 2026):** bij meer dan één leesbare bijlage zeggen de beurtcontext, de lijst en de
  toolteksten van `zoek_in_document` en `lees_document`: eerst zoeken over alle bijlagen, ook als de vraag geen document
  noemt, dan gericht lezen, niet op titel kiezen. Op acceptatie, met dezelfde tien vragen
  ([`metingen/documenten-zoeken-2026-12-03-lex-zoekt-eerst/`](metingen/documenten-zoeken-2026-12-03-lex-zoekt-eerst/README.md)):
  `zoek_in_document` 10/10 (was 0), het verkeerde document 0 keer (was 3), de passage gevonden 8/10 (was 3), tokens −22%.
  De twee missers antwoorden juist uit de regeling zonder het document te citeren. **Daarmee is 5c nu niet nodig**: de
  parafrases die de api mist (Z07, Z09, Z10) vond Lex door met eigen woorden te zoeken. 5c komt pas terug bij de
  kennisbank (5f) of als een meting met een groot document laat zien dat de rangschikking de jurist hindert (Z13).
- **5c. Embeddings.** Welk model en waar is keuze F2. Vast staat: `document_chunks.embedding halfvec(1024)` (beide
  kandidaten in F2 kunnen 1024 dimensies leveren), exact gezocht binnen de documenten van de gebruiker (geen ANN-index; bij
  hoogstens 50 documenten per gebruiker is een volledige scan snel genoeg), RRF met de fulltext. pgvector via
  `azure.extensions`, een bewuste migratie (D5). Embeddings worden berekend bij het verwerken, in de achtergrondtaak; een
  ander model betekent alles opnieuw berekenen. Verwijderen (D8) neemt de embeddings mee, want ze staan in
  `document_chunks`. Het verbruik (D7): bij een gehost model een eigen soort in het journaal; bij een eigen container
  kost het geen tokens, wel rekentijd, en die meten we.
- **5d. Contextual retrieval en reranken.** Een contextzin per chunk (alleen in de index, nooit citeerbaar, D5) en een
  reranker over de top 20. De contextzin kost modeltokens bij het uploaden (het document in de cache, per chunk een korte
  vraag), op naam van wie uploadt. Elk apart gemeten.

## 5e. Delen in een werkgebied (K3)

Een document krijgt naast `gebruiker` de scope `werkgebied` (D1): een gebruiker koppelt het aan een werkgebied, en Lex
leest het in een gesprek binnen dat werkgebied.

**Let op: een werkgebied heeft geen ledenlijst.** Werkgebieden zijn gedeeld; elke gebruiker van Lex ziet en opent elk
werkgebied (`werkgebied_store.lijst`, wie wat deed staat in de audit). "Iedereen in dat werkgebied" (D1) is nu dus
**iedere gebruiker**. Dat maakt een gedeeld document in de praktijk een document voor het hele platform, met de
privacyvraag van K1 en D8 erbij. Zie F5.

Wat er verandert:

- de api: `documenten.scope` en `werkgebied_id` (de kolommen staan in D5 al), de rechten per scope (lezen; koppelen en
  ontkoppelen; verwijderen door wie uploadde en door de beheerder), en de audit met het werkgebied;
- graph-qa: de bijlagen van een beurt komen ook uit het werkgebied van het gesprek (`werkgebied_context`), met dezelfde
  drie tools; `dispatch` en de api weigeren een document buiten gebruiker of werkgebied;
- de werkplek: een tab *Documenten* bij het werkgebied, en bij het uploaden de keuze privé of het werkgebied;
- de bewaartermijn (D8): 90 dagen na het laatste gebruik door wie dan ook in het werkgebied;
- verwijderen en opschonen (D8.2) gelden voor de gesprekken van iedereen die het document las; de opschoonlus van 4a werkt
  al per document, niet per gebruiker;
- de beheerder ziet ook hier alleen metadata (K9).

**Het rapport (ADR-009).** K3 liet open of een gedeeld document citeerbaar is in het werkgebiedrapport. Zie F3.

## 5f. De kennisbank (spoor E)

Spoor E wordt de scope `platform` van ADR-019 (D1: "Spoor E bouwt daarmee niet zijn eigen pijplijn"). Besluit F4 (3 dec
2026) zegt wat er van spoor E overblijft. Ten opzichte van 5e komt erbij:

- de beheerder uploadt en iedereen leest;
- een versie en datum per document;
- intrekken in plaats van wissen (spoor E D8);
- geen bewaartermijn van 90 dagen.

**Embeddings blijven uit.** De meting van 5b liet zien dat 5c nu niet nodig is. Een meting met de kennisbank op acceptatie
beslist of dat verandert (zie *Wat open blijft*).

### Bouwplan (3 dec 2026)

Vier gestapelde PR's, in deze volgorde, alles achter de proefvlag `documenten`:

1. **api** (#2073), stijl D in `app/kennisbank.py`, het gedeelde werk in `documenten_store`:
   - scope `platform`. De eigenaar is `@kennisbank`, geen gebruiker, dus langs de eigen routes wijzigt of verwijdert niemand
     een stuk (403 `kennisbank`). `_leesbaar` laat `werkgebied` en `platform` door;
   - de kolommen `versie`, `datum`, `geldig_tot`, `soort`, `vervangt`, `geupload_door`, `ingetrokken_op`,
     `ingetrokken_door` en `intrekreden` op `documenten`, via `reconcile_schema`;
   - de routes `POST/GET /v1/admin/kennisbank`, `PATCH …/{id}` en `POST …/{id}/intrekken` (admin-token plus een beheerder
     met 2FA), en `GET /v1/kennisbank` voor iedereen;
   - een nieuwe versie (`vervangt`) trekt de vorige in zodra ze `klaar` is, in de transactie van `_leg_vast`;
   - de status `ingetrokken`: de inhoud blijft te lezen, maar zoeken en koppelen laten het stuk weg;
   - geen bewaartermijn, en een eigen limiet (`max_kennisbank` 200, `max_mb_kennisbank` 2000);
   - zoeken met `kennisbank=true` vindt alleen geldende stukken, met versie, datum en geldigheid op de treffer;
   - echt verwijderen blijft de beheerroute. Het opschonen neemt dan ook de gesprekken mee die `doc:<id>` noemen.
2. **graph-qa** (#2074). Geen `KennisPort` en geen eigen tools:
   - `lijst_documenten` en `zoek_in_document` krijgen `scope: gesprek | kennisbank`;
   - `lees_document` en `bekijk_pagina` lezen een geldend stuk ook zonder koppeling;
   - een stuk heeft een eigen herkomst en een eigen omhulsel (beleid is toepassing, de wet wint), met `niet_meer_geldig`;
   - de beurtcontext noemt alleen de omvang per soort, nooit titels. Zonder stukken is het verzoek byte-gelijk;
   - de normhiërarchie noemt de kennisbank;
   - een bron draagt `kennisbank: true` en de versie in het label;
   - `agent_toegang`: `GET /v1/kennisbank`.
3. **frontend** (#2075):
   - *Beheer › Kennisbank*: toevoegen, nieuwe versie, wijzigen, intrekken met een reden;
   - *Kennisbank* voor iedereen: de geldende stukken met versie en geldigheid, en het origineel;
   - in de bronnenlijst de groep *Beleid en handleidingen*, boven *Eigen documenten*;
   - de BFF-routes `app/api/kennisbank` en `app/api/admin/kennisbank/**`.
4. **docs** (deze): dit plan, ADR-019 (D1, *Stand van de bouw*) en spoor E in `PLAN.md` als korte verwijzing.

### De opslag van het origineel (K5)

**Besloten (3 dec 2026): de originelen blijven voorlopig in Postgres; naar Blob Storage bij de grens van de kennisbank.**

- De grens is de limiet in het beleid: standaard **200 documenten of 2 GB** (`max_kennisbank`, `max_mb_kennisbank` = 2000).
  De beheerder kan haar verhogen, tot 1000 stukken of 10.000 MB.
- Bij ±100 stukken van ~1 MB is dat ±100 MB, op een server van 32 GB met `autoGrow`.
- Blob Storage en een infra-deploy komen er nu niet. Raakt de kennisbank de grens, dan volgt een eigen bicep-PR. Die vraagt:
  - een storage account;
  - een sleutel als secret, want een managed identity vraagt een role assignment die de SP niet mag maken;
  - een verwijderpad (D8) dat ook de blob meeneemt.

### Wat open blijft

- **Het gedrag van Lex: gemeten op 3 dec 2026** ([meting](metingen/kennisbank-2026-12-03/README.md)).
  - Bij een beleidsvraag zoekt Lex met `scope: kennisbank` (3/3), bij een wetsvraag niet.
  - Hij citeert alleen de geldende versie.
  - De wet wint, en een verlopen stuk wordt geen waarheid.
  - Kosten: 75k–151k per beurt.
  - Drie bevindingen: het documentvenster zegt "Eigen document"; Markdown heet "pagina's"; in een gemengd antwoord staat
    het stuk niet in de bronnen.
- **Het rapport (ADR-009)**: een citaat uit de kennisbank staat nog niet in de bijlage *Eigen documenten*. F3 ging over
  gedeelde documenten.
- **Embeddings (5c)**: komt alleen terug als een meting met een volle kennisbank laat zien dat de fulltext de jurist
  hindert.

## 5g. Context in de index en een meetset voor de kennisbank

**Stand (4 dec 2026): stap 1 af.** De meetset en de nulmeting staan er; zie
[`metingen/documenten-zoeken-2026-12-04-kennisbank/`](metingen/documenten-zoeken-2026-12-04-kennisbank/README.md). In de
kennisbank recall@5 66% met de vraag als zin en 59% met zoekwoorden. Context vindt 1/5, verdringing met zoekwoorden 1/5;
codes in de passage staan in de top 3, een code die alleen in de titel staat mist. Zeldzame woorden 6/6.

**Stand (4 dec 2026): stap 2 gebouwd** (branch `claude/kennisbank-context-index`). De kop per chunk komt uit de blokken
(`documenten_store.koppen`), titel en kop staan met gewicht B en C in de `tsv`, `zoek` geeft `kop` terug en
`zoek_in_document` toont hem als `onder_kop`. Bestaande documenten indexeert de bewaartaak eenmalig opnieuw
(`documenten.index_versie`, `herindexeer`). Gemeten
([`metingen/documenten-zoeken-2026-12-04-context-index/`](metingen/documenten-zoeken-2026-12-04-context-index/README.md)):
in de kennisbank recall@5 66% → 88% als zin en 59% → 84% met zoekwoorden; context 5/5 met zoekwoorden, codes 8/8 als zin;
de eigen documenten blijven gelijk. Wat mist is verdringing door parafrase (K12–K14), één zeldzaam woord als zin (K26)
en een samenstelling (K31). Volgens de beslisregel: die parafrases vindt Lex door opnieuw te zoeken; 5c en 5d blijven uit
tot een meting met echte stukken laat zien dat de jurist erdoor gehinderd wordt. Lengtenormalisatie (+1 vraag), een
IDF-gewicht en `pg_trgm` (alleen K31; een infra-deploy) staan in de meting beschreven en zijn niet gebouwd. Open: de lichte
meting met Lex op acceptatie na de uitrol, want de toolbeschrijving noemt `onder_kop`.

**Stand (4 dec 2026): stap 3 gebouwd** (branch `claude/kennisbank-rangschikking`): de drie opties van stap 2 uitgewerkt.
In de OF-terugval komt tussen het aantal termen en `ts_rank_cd` de idf van de gevonden termen, geteld binnen het
zoekbereik ([meting](metingen/documenten-zoeken-2026-12-04-idf/README.md)): kennisbank recall@5 als zin 88% → 91%
(recall@10 97%), MRR 0,67 → 0,77; K26 en K31 opgelost; de eigen documenten gelijk. Lengtenormalisatie is gemeten en niet
gebouwd (de MRR van de kennisbank zakt). `pg_trgm` heeft in de set geen winst meer en wordt niet gebouwd (keuze **F6**, besloten 4 dec 2026).

Gepland op 4 dec 2026, na een vergelijking met de gangbare RAG-pijplijn (chunking, embeddings, BM25, reranken,
contextual retrieval). De meeste stappen hebben we al of zijn bewust uitgesteld:

- *klein document helemaal lezen* is D3;
- *exacte woorden* is de fulltext met de OF-terugval;
- *toegangsrechten* zijn de scopes;
- *actualiteit* zijn versie, `geldig_tot` en intrekken;
- *reranken* doet Lex zelf: hij leest de treffers en kiest daarna wat hij leest.

Twee dingen ontbreken nog, en die zijn goedkoop.

### 1. Context in de index, zonder model

**Waarom.** Een chunk weet nu niet waar hij staat. `document_chunks.kop` is altijd leeg (er is geen structuurlaag; 4d is
niet gebouwd). Een passage als "De termijn is zes weken" mist zo het onderwerp dat in de kop of de titel staat. De
metingen wijzen dezelfde kant op:

- de missers zijn parafrase (Z07, Z09, Z10) en verdringing door een groot document (Z13, "WOZ-waarde");
- in 5a koos Lex op titel en las hij drie keer het verkeerde document.

Nummers en codes vindt de fulltext al (zoekwoorden 6/6). Een tweede ranglijst op zeldzame woorden of `pg_trgm` is daarom
niet de eerste stap.

**Wat.** Dit is *contextual retrieval* zonder modelaanroep:

- **de kop per chunk** (`document_chunks.kop`): bij een document met blokken (DOCX, MD, TXT; 4c) de dichtstbijzijnde kop
  ervoor, uit `document_paginas.soort`. Bij een PDF blijft hij leeg tot er een structuurlaag is;
- **titel en kop in de index**: de `tsv` van een chunk krijgt de titel van het document en de kop erbij, met een lager
  gewicht (`setweight`, B of C, tegen A voor de tekst zelf). Ze staan alleen in de index en zijn nooit citeerbaar (D5).
  De paginatekst blijft canoniek, en de offsets veranderen niet;
- **de kop op de treffer**: `zoek_in_document` geeft `kop` terug, zoals D3 al beloofde. Lex ziet dan in welk deel een
  treffer staat zonder de pagina te lezen;
- **opnieuw indexeren**: een eenmalige herberekening van `tsv` en `kop` voor bestaande documenten. Dat is een
  achtergrondtaak in de api, idempotent, zonder nieuwe extractie.

**Wat het kost.** Geen model, geen tokens, geen infra. In het verzoek aan Lex komt per treffer een korte kop bij.

### 2. Een meetset voor de kennisbank

**Waarom.** De set van 5a heeft een paar kleine bijlagen. De kennisbank wordt ±100 beleidsstukken naast elkaar, met veel
gedeelde woorden ("ontvanger", "uitstel", "belastingschuldige"). Daar telt de rangschikking zwaarder. `ts_rank_cd` weegt
een zeldzaam woord niet zwaarder dan een gewoon woord, BM25 wel. Of dat de jurist hindert, weten we pas met een set die
op de kennisbank lijkt.

**Wat.**
- `api/scripts/documenten_zoeken.json` krijgt een kennisbankdeel. Dat zijn een stuk of twintig fictieve of openbare
  beleidsstukken van dezelfde soort, met overlappende woorden, onder K1 (geen persoonsgegevens; openbare stukken via
  bron-URL en `sha256`, niet in de repo).
- Vragen per soort zoals in 5a, plus een nieuwe soort **verdringing**: de passage staat in een klein stuk, en een groot
  stuk noemt dezelfde woorden vaker.
- De meting draait `zoek(…, kennisbank=True)` lokaal op Postgres, met recall@5, recall@10 en MRR per soort, vóór en na
  stap 1.

### Volgorde en beslisregel

1. De meetset en de nulmeting.
2. Context in de index (één PR met een migratie van `tsv` en `kop`), en dezelfde meting erna.
3. Een lichte meting met Lex op acceptatie (ADR-010), alleen als de tooltekst verandert. De kop op de treffer is een
   veld, geen tekst; de toolbeschrijving noemt hem wel.

**Beslisregel.** Missen er na stap 2 nog parafrases of verdringingen die de jurist hinderen (Lex vindt ze ook niet door
opnieuw te zoeken), dan komt 5c terug, eerst voor de kennisbank. Daarna pas 5d: contextzinnen met een model, alleen voor de
kennisbank. De beheerder uploadt daar weinig en de stukken veranderen zelden, dus het blijft een eenmalige kost. Is recall
goed genoeg, dan blijven 5c en 5d uit, en dat staat dan in de ADR.

## Keuzes

Bij elke keuze het voorstel en het alternatief met zijn gevolg; besluit door de gebruiker. F1–F5 zijn besloten op 3 december 2026, F6 op 4 december 2026, telkens het voorstel.

### F1. Welke stap eerst?

**Besloten (3 dec 2026): 5a, eerst meten.**

- **Voorstel: 5a (meten).** Klein (een set, een script, een nulmeting; geen infra, geen tokens behalve de lichte
  Lex-controle) en het bepaalt of 5b–5d nodig zijn. 5e kan erna, of tegelijk in een eigen sessie: het raakt andere code.
- **Alternatief: 5e (delen) eerst.** Gevolg: zichtbaar voor de gebruiker, maar het vraagt eerst een besluit over F3 en
  F5, en het zoeken blijft ongemeten. Wordt delen de hoofdzaak, dan is dit de logische volgorde.
- **Alternatief: 5b (OF-terugval) meteen.** Gevolg: een kleine wijziging die waarschijnlijk helpt, maar zonder nulmeting
  weten we niet hoeveel, en de ADR vraagt een meting vóór elke zoekstap.

### F2. Het embeddingmodel (pas nodig bij 5c)

**Besloten (3 dec 2026): zelf gehost, `bge-m3`, maar alleen als 5c nodig blijkt.**

ADR-019 D3 (dec 2026) kiest **zelf gehost** (`multilingual-e5-large-instruct` of `bge-m3`, MIT, een interne container app),
zodat er geen verwerker bijkomt. Spoor E D2 (aug 2026) koos Azure **`text-embedding-3-small`**, voor beleidsstukken zonder
persoonsgegevens. Die twee spreken elkaar tegen zodra beide corpora in één tabel staan.

- **Voorstel: zelf gehost, `bge-m3`**, één model voor alle scopes. Gevolg: geen nieuwe verwerker voor privédocumenten
  (D3, ADR-007), de tekst verlaat de omgeving niet, één index. Kosten: een container app van ±2 GB model, op CPU
  (indexeren van een document van 78 pagina's duurt naar schatting minuten in de achtergrond; een zoekvraag rond 0,1–0,5 s,
  te meten), een koude start als hij op nul schaalt, en een image om te onderhouden (Trivy-poort). `bge-m3` boven `e5`:
  langere invoer (8k tokens) en het best op de juridische set LegalQA-NL (MTEB-NL, bijlage A §4), met de licentie nog
  te verifiëren; de meting van 5c beslist definitief.
- **Alternatief: Azure `text-embedding-3-small`** (met `dimensions: 1024`, zodat de kolom gelijk blijft). Gevolg: geen
  container, weinig kosten, snel; de kwaliteit in het Nederlands is niet gemeten (niet in MTEB-NL, bijlage A §4), dus
  5c moet haar zelf meten; en de documenttekst gaat naar een tweede Azure-dienst. Of dat onder het
  ADR-007-besluit valt (dezelfde verwerker als het LLM-pad of een nieuwe verwerking), is een vraag voor de eigenaar en de
  FG, en zolang dat open is alleen voor scope `platform` (spoor E: geen persoonsgegevens). Dat betekent twee modellen en
  twee indexen zodra privédocumenten ook embeddings krijgen.
- **Alternatief: geen embeddings.** Als 5a en 5b laten zien dat fulltext met herhaald zoeken door het model genoeg vindt,
  vervalt 5c–5d; ADR-019 fase 5 houdt dan alleen het delen.

### F3. Is een gedeeld document citeerbaar in het werkgebiedrapport (ADR-009)?

**Besloten (3 dec 2026): ja, als eigen bijlage *Eigen documenten* in het werkgebiedrapport.**

- **Voorstel: ja, als eigen bijlage *Eigen documenten*** met per citaat de vindplaats (`doc:<id>:p<n>`), de bestandsnaam,
  de `sha256` en de datum van upload; nooit tussen de wettekst (D4). Gevolg: het rapport is volledig over waarop de
  analyse rust; wie het rapport leest, ziet tekst uit het document, ook buiten Lex. Na verwijderen toont het rapport de
  grafsteen ("bron verwijderd op …"), zoals het antwoord (K8).
- **Alternatief: alleen een verwijzing** (titel, vindplaats, hash), zonder de geciteerde tekst. Gevolg: het rapport
  draagt geen documentinhoud naar buiten, maar een lezer kan het citaat niet controleren zonder Lex.
- **Alternatief: niet in het rapport.** Gevolg: het eenvoudigst, maar het rapport zwijgt over een bron die de analyse
  mede droeg.

### F4. De kennisbank (5f): wat blijft er van spoor E over?

**Besloten (3 dec 2026): spoor E herschrijven op ADR-019, met één pijplijn en scope `platform`.**

ADR-019 D1 zegt al dat spoor E de scope `platform` wordt en dat zijn besluiten D1–D8 blijven. Een paar daarvan botsen
met het documentdomein.

- **Voorstel: spoor E herschrijven op ADR-019.** Blijft: de beheerder uploadt, iedereen leest (E-D6); de normhiërarchie
  en een eigen groep in de bronnenlijst; versie, datum, `geldig_tot` en intrekken in plaats van wissen (E-D8), als
  kolommen op `documenten`. Vervalt: de eigen tabellen `kennis_*`, de `KennisPort` en de drie eigen tools (de tools van
  D3 krijgen de scope), `vector(1536)` (het model volgt F2), en de koppeling aan de specialisten `duiding`/`algemeen`
  (die bestaan sinds ADR-016 niet meer). Gevolg: één pijplijn, één grounding, één opschoonpad; PLAN.md spoor E wordt een
  korte verwijzing naar dit plan.
- **Alternatief: spoor E laten staan als eigen ontwerp.** Gevolg: twee pijplijnen voor bijna hetzelfde werk, en D1 van
  ADR-019 moet terug.

### F5. Wie ziet een document dat in een werkgebied is gedeeld?

**Besloten (3 dec 2026): iedere gebruiker mag lezen, met een melding bij het delen.**

Nieuw t.o.v. de eerste versie van dit plan: een werkgebied heeft geen ledenlijst (5e).

- **Voorstel: iedere gebruiker, zoals bij de rest van het werkgebied**, met bij het delen een eigen melding ("iedere
  gebruiker van Lex kan dit document lezen") naast die van D8. Gevolg: klein te bouwen en eerlijk over wat delen is;
  maar een gedeeld document is dan in de praktijk een platformdocument, geüpload door een analist in plaats van de
  beheerder.
- **Alternatief: eerst leden per werkgebied.** Gevolg: delen betekent echt "met dit team"; maar het is een nieuw
  rechtenmodel voor álle werkgebieden (annotaties, begrippen, bronselecties), dus een eigen spoor vóór 5e.
- **Alternatief: geen scope `werkgebied`**, alleen privé en (5f) platform. Gevolg: K3 vervalt; een jurist die een stuk wil
  delen, vraagt de beheerder het in de kennisbank te zetten.

### F6. `pg_trgm` voor de kennisbank (5g)?

**Besloten (4 dec 2026): het voorstel, niet bouwen.** `pg_trgm` vindt een deel van een woord (een samenstelling als "Kostenbesluit" op "kosten", een
tikfout, een code met een ander streepje). Na 5g stap 3 wint het in de meetset niets meer: de enige vraag die het zou
winnen (K31) vindt de idf al, en codes vindt de fulltext (nummer 7/8 en 8/8 in de top 10;
[meting](metingen/documenten-zoeken-2026-12-04-idf/README.md)).

- **Voorstel: niet bouwen**, tot een meting met echte stukken uit de kennisbank een samenstelling of tikfout laat zien
  die de jurist hindert (Lex vindt haar ook niet door opnieuw te zoeken). Gevolg: geen infra-deploy en geen tweede index.
- **Alternatief: nu bouwen.** Wat het vraagt:
  - een infra-deploy (`azure-infra`, eerst `wat-if`): de extensie `PG_TRGM` in de serverparameter `azure.extensions` van de
    Flexible Server in `deploy/azure/main.bicep`, en een guard in `poort.yml` dat de lijst alleen die extensie toestaat;
  - `CREATE EXTENSION IF NOT EXISTS pg_trgm` in de start van de api (`reconcile_schema`), met een terugval als de extensie
    er niet is (SQLite, een straat zonder de parameter);
  - een GIN-index met `gin_trgm_ops` op de tekst die je zoekt: de chunktekst staat niet in een kolom (alleen offsets, D5),
    dus een eigen kolom met tekst, kop en titel (een expressie-index kan niet: de tekst komt uit een join). Dat is ±de grootte van de
    paginatekst erbij;
  - een tweede ranglijst (`similarity`/`word_similarity` boven een drempel) die met de fulltext wordt samengevoegd (RRF),
    alleen in de OF-terugval;
  - dezelfde meting ervoor en erna, en een regel in de ADR.
  Gevolg: een infra-deploy die GraphDB niet raakt maar wel de database; meer opslag; en in deze set geen gemeten winst.

