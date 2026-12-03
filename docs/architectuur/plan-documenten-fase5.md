# Plan: eigen documenten, fase 5

Soort: *plan* (zie [`../README.md`](../README.md)) · 3 december 2026 · hoort bij [ADR-019](adr-019-documenten-uploaden.md)

Fase 1–4 en 6 staan op acceptatie; 4d (Docling) is na een meting niet gebouwd (zie
[`plan-documenten-fase4.md`](plan-documenten-fase4.md)). Fase 5 heeft in de ADR twee kanten die niets met elkaar te maken
hebben: **beter zoeken** (embeddings, RRF, contextual retrieval, reranken) en **delen** (scope `werkgebied`, K3, en de
kennisbank van spoor E met scope `platform`). Voor het zoeken zegt de ADR: *klaar als de eval laat zien dat recall beter is
dan alleen fulltext; anders blijft het uit.* Daarom begint fase 5 met meten, niet met bouwen.

## Volgorde

| Stap | Wat | Waarom eerst of later |
|---|---|---|
| **5a** | Een retrieval-eval op documenten, en de nulmeting met de fulltext van nu | Zonder meting weten we niet of embeddings iets toevoegen. Geen infra, geen model. |
| **5b** | `pg_trgm` naast de fulltext (D3 noemt het al) | Goedkoop: een extensie die op Azure Flexible Server standaard toegestaan is. Alleen als 5a missers toont op artikelnummers, tikfouten of samenstellingen. |
| **5c** | Embeddings, zelf gehost, met RRF | Alleen als 5a (na 5b) laat zien dat fulltext treffers mist die een embedding wél vindt. Infra: pgvector en een embedding-container. |
| **5d** | Contextual retrieval en reranken | Alleen als 5c meetbaar beter is maar nog niet goed genoeg. Elke stap apart gemeten. |
| **5e** | Delen in een werkgebied (scope `werkgebied`, K3) | Los van het zoeken; vraagt een besluit over het rapport. |
| **5f** | De kennisbank (spoor E, scope `platform`) | Na 5e: dezelfde scope-mechaniek, met een beheerder als eigenaar. |

## 5a. Retrieval-eval en nulmeting

**De set.** `tools/graph-qa/eval/golden_documenten_zoeken.jsonl`: per vraag het document, de verwachte pagina's of blokken
(de *gouden* vindplaatsen) en het soort vraag. Soorten, elk met een paar vragen:

- letterlijk (de woorden van de vraag staan in de tekst);
- parafrase (andere woorden, dezelfde betekenis: "hoe lang heb ik om bezwaar te maken" tegen "de termijn voor bezwaar");
- samenstelling en afbreking ("invorderingsrente" tegen "rente bij invordering", een afgebroken woord);
- nummer of code ("vraag 25a", "artikel 9.2");
- een tabelwaarde ("het percentage bij 3,29%");
- geen antwoord (het staat er niet in: de treffers mogen niets beweren).

**De documenten.** Alleen fictieve documenten en openbare stukken zonder persoonsgegevens (K1), lokaal en op acceptatie
dezelfde: de meetdocumenten van 4d en de twee openbare PDF's van de Belastingdienst (ON 957, Toelichting C-biljet 2023).

**De meting** draait zonder Lex: `zoek` van de api rechtstreeks, met recall@5 en recall@10 (staat een gouden vindplaats in
de eerste k treffers) en MRR, per soort. Lokaal tegen een Postgres-container met dezelfde extractie, zodat het herhaalbaar
is en niets op acceptatie raakt; één controle op acceptatie dat de getallen kloppen. Uitkomst in
`docs/architectuur/metingen/documenten-zoeken-<datum>/`.

**Klaar als:** de set staat in de repo met een test die haar vorm toetst, en de nulmeting staat in het meetlogboek.

## 5b–5d. Beter zoeken (alleen na 5a)

- **5b `pg_trgm`.** Een GIN-index met `gin_trgm_ops` op de chunktekst en `similarity()` als tweede ranglijst, samengevoegd
  met RRF. Alleen voor de soorten waarin 5a missers toont.
- **5c embeddings.** Het model, de plek en de vorm zijn een open keuze (zie onder). `document_chunks.embedding
  halfvec(1024)`, exact gezocht binnen de documenten van de gebruiker (geen ANN-index; bij hoogstens 50 documenten per
  gebruiker is een volledige scan snel genoeg). Embeddings tellen als eigen soort in het verbruiksjournaal (D7).
- **5d.** Een contextzin per chunk (alleen in de index, nooit citeerbaar) en een reranker over de top 20.

Elke stap is een eigen PR met dezelfde eval ervoor en erna. Wordt recall niet beter, dan blijft de stap uit, en dat staat
in de ADR.

## 5e. Delen in een werkgebied (K3)

Een document krijgt naast `gebruiker` de scope `werkgebied` (D1): een gebruiker met toegang tot het werkgebied koppelt
het, iedereen in dat werkgebied ziet het en Lex leest het in een gesprek binnen dat werkgebied. Wat er verandert:

- de api: `documenten.scope` en `werkgebied_id`, de rechten per scope, en de audit per werkgebied;
- graph-qa: de bijlagen van een beurt komen ook uit het werkgebied van het gesprek;
- de werkplek: een tab *Documenten* bij het werkgebied, en bij het uploaden de keuze privé of het werkgebied;
- verwijderen en opschonen (D8.2) gelden voor iedereen die het document las.

**Het rapport (ADR-009).** K3 liet open of een gedeeld document citeerbaar is in het werkgebiedrapport. Zie de keuzes.

## Keuzes

Voorstel bij elke keuze; besluit door de gebruiker.

| # | Keuze | Voorstel |
|---|---|---|
| F1 | Beginnen met 5a (meten) of meteen met 5e (delen)? | 5a eerst: het is klein en bepaalt of 5b–5d nodig zijn. 5e kan daarna, of parallel in een eigen sessie. |
| F2 | Embeddingmodel: zelf gehost (`multilingual-e5-large-instruct` of `bge-m3`, ADR-019 D3) of Azure `text-embedding-3-small` (spoor E D2, aug 2026)? | Pas kiezen na 5a. De ADR is later en strenger (geen nieuwe verwerker voor privédocumenten); spoor E ging uit van beleidsstukken zonder persoonsgegevens. Eén model voor beide corpora. |
| F3 | Is een gedeeld document citeerbaar in het werkgebiedrapport? | Ja, als eigen bijlage *Eigen documenten* met de vindplaats en de versie, nooit tussen de wettekst. |
| F4 | Kennisbank (5f) bouwen op het documentdomein, en spoor E daarmee vervangen? | Ja: spoor E wordt de scope `platform` van ADR-019; het datamodel van spoor E (eigen tabellen) vervalt. |
