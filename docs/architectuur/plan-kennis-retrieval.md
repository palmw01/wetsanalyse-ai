# Plan: de kennis van Lex, één samenhangend geheel

Soort: *plan* (zie [`../README.md`](../README.md)) · 4 december 2026 · besloten (KR1–KR11 op 4 dec 2026, telkens het voorstel) · eerste bundel (X0a, X0b zonder model, X1a, X4a, X5a) gebouwd in bundel #2092, zie §7 *Stand* · eindmeting gedaan op 4 dec 2026, zie §7 *Eindbalans* ·
spoor X in [`../PLAN.md`](../PLAN.md)

## Kort

Lex is al een **Graph RAG**-systeem, en een goed systeem. De graaf komt deterministisch uit de BWB-XML, zonder dat een
model iets extraheert. Elke bepaling heeft een vaste identiteit (BWB-id, jci), dus het lastigste deel van Graph RAG, het
samenvoegen van entiteiten, is opgelost voordat het begint. Lex zoekt hybride (fulltext, `semantic_search`, de opbouw
van de wet), breidt uit langs de graaf (`get_context`, `follow_verwijzingen`, grondslagen, de beleidsregel bij een
artikel) en filtert deterministisch op toestand en peildatum. Daarboven ligt een laag die mensen beoordelen: annotaties,
relaties, begrippen en regels.

Wat ontbreekt, is samenhang **tussen** de lagen. De documentlaag (eigen documenten en de kennisbank, ADR-019) bestaat
uit losse stukken tekst die niet aan de graaf hangen. Tijd is per bron anders geregeld. Een vraag over meer schakels
(wet → gedelegeerde regeling → beleidsregel → uitspraak) meten we nergens als keten. En het model kiest zelf waar het
begint, ook als de code het anker al kent.

Dit plan beschrijft het eindbeeld (§3): één kennismodel met vaste identiteiten, getypeerde verbindingen, de
normhiërarchie als harde regel en één tijdsmodel. Het legt de werkwijze van Anthropic en Claude ernaast (§4), eerlijk
over wat Lex al doet. En het zet de weg erheen in tien kleine sporen (§6), elk met een meting vooraf en een regel
wanneer een stap vervalt. Het eerste spoor bouwt niets: het meet.

**Waarom een plan en geen ADR.** Dit document kiest nog niets: het legt een richting en een volgorde voor, met elf
keuzes, die de gebruiker op 4 december 2026 besliste (§8). Een ADR legt een besluit vast dat blijft staan. Zodra een spoor iets bouwt dat het
datamodel of de grenzen van Lex verandert (de koppeling van documenten aan de graaf, de normhiërarchie in het
bronmodel), krijgt dat spoor een eigen ADR. Dat volgt de vorm van fase 5: eerst het plan met de keuzes, dan per stap
het besluit.

---

## 1. Aanleiding

De gebruiker legde een tekst over **Vector RAG, Graph RAG en Hybrid RAG** naast Lex. De kern van die tekst:

- Vector RAG vindt tekst die lijkt op de vraag, maar mist verbanden en kan niet tellen of redeneren over structuur.
- Graph RAG haalt entiteiten en relaties uit tekst, vaak met een model, en kan dan over verbanden heen redeneren
  (*multi-hop*) en globale vragen beantwoorden. Het zwakke punt is de extractie: een model dat entiteiten samenvoegt of
  relaties verzint.
- Hybrid RAG combineert beide: deterministisch waar het kan, semantisch voor wat eromheen ligt.

Lex zit daar al ver in, met een voordeel dat de meeste systemen niet hebben: de structuur en de verwijzingen van de wet
komen uit de bron zelf, niet uit een model. Wat de tekst wel scherp maakt:

1. de documentlaag hangt niet aan de graaf;
2. een samenvatting uit een model is nooit een bron, alleen een hulp om te navigeren;
3. multi-hop moet je expliciet meten;
4. embeddings en reranken pas na een meting (fase 5 liet zien dat Lex parafrases zelf vindt door opnieuw te zoeken);
5. begin deterministisch in de graaf en zoek pas daarna semantisch in wat eromheen ligt.

## 2. De stand

Kort, en alleen als wegwijzer. De inhoud staat in de genoemde documenten; dit plan herhaalt niets.

### 2.1 De lagen van de kennis

| Laag | Wat er is | Identiteit | Hoe Lex erbij komt | Stand |
|---|---|---|---|---|
| **Wet** | BWB-regelingen in GraphDB uit een vaste lijst (`tools/bwb-import/app/regelingen.txt`, sinds de meting `graaf-ontbrekende-bd-regelingen-2026-11-29` ruim zestig), structuur tot onderdeel, verwijzingen uit `intref`/`extref` en de tekst (`bronmodel/bwb/references.py`), WTI (grondslagen, wetsfamilie, citeertitels) | `urn:bwb:`-IRI, jci, BWB-id (`bronmodel/vindplaats.py`) | `search_wetgeving` (fulltext), `semantic_search` (similarity-index), `zoek_opbouw`, `inhoudsopgave`, `get_artikel`/`get_lid`, `get_context` (de UNION), `follow_verwijzingen`, `grondslagen` | gebouwd; tools in `tools/graph-qa/CLAUDE.md` |
| **Wet buiten de graaf** | elke BWB-regeling en elke toestand live bij overheid.nl, met dezelfde lezer als de importer | `bwbt:<bwb>:<toestand>:…` (`wettekst_live`) | `zoek_regelingen`, `zoek_artikelen`, `get_wettekst`; de code beslist graaf of live (`_graafbesluit`) | gebouwd (ADR-013 fase 1e) |
| **Gepubliceerd beleid** | beleidsregels die in de BWB staan (zoals de Leidraad Invordering), als gewone regeling in de graaf | als wet | als wet; de bronselectie volgt de beleidsregel bij het artikel van de kern (`beleidsregel`, meting `bronselectie-2026-11-18-beleidsregel`) | gebouwd |
| **Kennisgroepstandpunten** | een index in de graaf (`urn:wa:graph:kennisgroepen`), lezen live | kenmerk (`KG:…`), brontype `standpunt` | `zoek_standpunten`, lezen per standpunt | gebouwd; 18/20 goed (`kennisgroepen-2026-11-14`) |
| **Wetsgeschiedenis en bekendmakingen** | Kamerstukken, Staatsblad en Staatscourant via SRU | `kst-…`, `stb-…`, brontypen `kamerstuk`, `bekendmaking` | de connectortools (ADR-013) | gebouwd |
| **Rechtspraak** | uitspraken met de LiDO-koppeling naar het artikel, met de tekststand van dat artikel | ECLI, brontype `uitspraak` | `zoek_uitspraken` met `peildatum` en `op_peildatum` | gebouwd (`rechtspraak-versies-2026-11-11`) |
| **Kennisbank** | beleidsstukken van de beheerder, scope `platform`, met versie, `geldig_tot` en intrekken | `doc:<id>:p<n>` of `b<n>` | `zoek_in_document` en `lijst_documenten` met `scope: kennisbank` | gebouwd (fase 5f); 5g in een andere sessie |
| **Eigen documenten** | privé (90 dagen) of gedeeld in een werkgebied | `doc:<id>:p<n>` of `b<n>` | `lijst_documenten`, `zoek_in_document`, `lees_document`, `bekijk_pagina` | gebouwd (ADR-019 fase 1–6) |
| **Annotaties** | JAS-markeringen per bronnode, beoordeeld door de jurist, geprojecteerd naar `urn:jas:graph:v2:<laag>` | laag-id, anker in codepoints, bronhash | `search_annotaties` (graaf, bevestigd door Postgres), de leesroute | gebouwd (`annotatie-bronnodes.md`) |
| **Relaties** | relaties tussen markeringen (deelactiviteit 2c), een catalogus in de skill | per drager | in de samenhangsgraaf | gebouwd (ADR-011) |
| **Begrippen** | NL-SBB-begrippen per werkgebied en generiek, geprojecteerd als begrippenkader | `urn:wa:…` | `search_begrippen` (graaf, bevestigd door de api) | gebouwd (ADR-003, ADR-006) |
| **Afleidingsregels** | een regel als eigen object, op gemarkeerde formuleringen | regel-id | de regelkaart in de keten | R1–R2 gebouwd (ADR-018) |

### 2.2 Wat al hybride is

- **Deterministisch eerst, waar de code het weet.** De routering in code vóór de centrale agent (ADR-010, ADR-016 A1):
  een genoemde bepaling gaat zonder model naar de bepalingsworkflow; een overzichtsvraag naar `overzicht_bouwen`; een
  regeling buiten de graaf wordt in code herkend (`agent/buiten_graaf.py`).
- **Globale vragen** via de opbouw van de wet (`zoek_opbouw`), niet via een samenvatting van het corpus. Dat is het
  deterministische antwoord op wat GraphRAG met *community summaries* doet.
- **Uitbreiden langs de graaf**: `get_context` (verwijzingen in en uit, op lidniveau), `follow_verwijzingen`,
  grondslagen per regeling, de afhankelijkheden in de bronselectie (`lid_verwijzing`, `beleidsregel`; meting
  `bronselectie-2026-11-18-keten`: na de keten 113 → 125 van 172).
- **Agentic search** in documenten: na 5b stap 2 zoekt Lex eerst over alle bijlagen en leest dan gericht; de parafrases
  die de api mist, vindt hij met eigen woorden (`documenten-zoeken-2026-12-03-lex-zoekt-eerst`).
- **Brongetrouwheid in code**: citaten uit de tool-trace, de letterlijke toets (`grounding`), sjablonen die de feiten
  uit code vullen (ADR-008), een id uit een modelaanroep moet uit het gesprek komen (`agent/id_herkomst.py`).
- **Normhiërarchie in tekst**: de wet is de norm, beleid is toepassing (PLAN, *Leidende principes*; ADR-019 D4; het
  omhulsel van een kennisbankstuk; het brontype `standpunt`).

### 2.3 Wat ontbreekt

| | Wat ontbreekt | Gevolg | Spoor |
|---|---|---|---|
| G1 | De documentlaag hangt niet aan de graaf. Een chunk weet niet welke bepaling hij noemt. | Geen weg van een artikel naar het beleid dat het uitwerkt; geen signaal als een document een vervallen artikel noemt. | X1 |
| G2 | Geen meting van een keten van bronnen (multi-hop) over de lagen heen. De bronselectie-eval meet de graaf, `documenten_zoeken` de api, de golden sets Lex als geheel; geen set toetst of elke schakel gevonden is. | We weten niet waar een keten breekt. | X0 |
| G3 | Het model kiest zelf zijn anker, ook als de code het al kent (buiten de vaste routes). | Extra rondes en tokens; een verkeerd begin. | X2 |
| G4 | Het afgelegde pad is niet zichtbaar als pad. Het denkproces toont rondes en resultaatregels, niet "artikel → regeling → beleid". | De jurist kan de redenering niet controleren als keten. | X3 |
| G5 | Tijd is per bron anders geregeld: de graaf heeft de nieuwste toestand, de rechtspraak een tekststand, de kennisbank `geldig_tot`, een eigen document alleen een uploaddatum. | Een antwoord kan bronnen uit verschillende rechtsstanden mengen zonder het te zeggen. | X4 |
| G6 | De normhiërarchie is een regel in de prompt en in de sjablonen, niet een eigenschap van het brontype. | Elke nieuwe bronsoort moet haar opnieuw krijgen. | X4 (rang op het brontype) |
| G7 | Citaten zijn soms trefwoorden in plaats van de dragende passage (punt 2 na A6). | Een citaat klopt letterlijk maar draagt de bewering niet. | X6, verwijst naar `plan-centrale-agent-na-a6.md` |
| G8 | Geen beoordelaar die "draagt dit citaat de bewering?" schaalbaar meet, gekalibreerd tegen mensen. | Kwaliteit van citaten blijft handwerk. | X0 |

## 3. Het eindbeeld: één kennismodel

### 3.1 Vijf regels

1. **Eén identiteitsruimte.** Elk stuk kennis heeft een vaste, herleidbare id, die code afleidt uit de bron, nooit uit
   modeltekst. De vormen bestaan al (`bronmodel.vindplaats`, `bronmodel.extern`); er komt geen tweede.
2. **Getypeerde verbindingen.** Een verbinding tussen twee stukken heeft een soort, een richting, een herkomst (wie of
   wat legde haar: de importer, een connector, code, of een mens) en een status (voorstel of beoordeeld).
3. **De normhiërarchie is hard.** Elk brontype heeft een rang. Een bron van lagere rang onderbouwt nooit wat een bron
   van hogere rang zegt. Bij tegenspraak wint de hogere rang en benoemt Lex het verschil. Dat staat in het bronmodel en
   wordt in code getoetst, niet alleen in de prompt.
4. **Eén tijdsmodel.** Elke bron draagt wanneer ze geldt (of gold). Een vraag heeft één peildatum (die van het
   werkgebied, of uit de vraag), en die geldt voor alle lagen.
5. **Vier soorten zekerheid, altijd uit elkaar.** *Bron* (letterlijk opgehaald), *beoordeeld* (een mens besliste),
   *voorstel* (de AI stelde voor) en *navigatie* (een hulp om te vinden, zoals een samenvatting of een contextzin in de
   index). Navigatie is nooit citeerbaar en nooit onderbouwing.

### 3.2 De identiteiten

| Soort | Id | Herkomst | Bestaat |
|---|---|---|---|
| Bepaling (wet, AMvB, ministeriële regeling, gepubliceerde beleidsregel) | `urn:bwb:`-IRI en jci | importer | ja |
| Bepaling buiten de graaf, of in een andere toestand | `bwbt:<bwb>:<toestand>:…` | connector | ja |
| Kamerstuk, bekendmaking | `kst-…`, `stb-…`, `stcrt-…` | connector | ja |
| Uitspraak | ECLI | connector | ja |
| Kennisgroepstandpunt | `KG:…` | importer (`--kennisgroepen`) | ja |
| Passage in een document of kennisbankstuk | `doc:<id>:p<n>` of `b<n>`, met offsets | api (ADR-019 D4) | ja |
| Markering | laag-id en anker | api | ja |
| Begrip, regel | `urn:wa:…`, regel-id | api | ja |

### 3.3 De verbindingen

| Van → naar | Soort | Wie legt haar | Status | Bestaat |
|---|---|---|---|---|
| bepaling → bepaling | verwijst naar | importer (uit de XML, met regex als terugval) | bron | ja |
| regeling → bepaling | berust op (grondslag, bevoegdheid) | importer (WTI) | bron | ja |
| beleidsregel → bepaling | werkt uit (gepubliceerd) | importer, via de verwijzing | bron | ja, als verwijzing |
| uitspraak → bepaling (met tekststand) | past toe | connector (LiDO) | bron | ja |
| kamerstuk → regeling | wetsgeschiedenis van | connector | bron | ja |
| standpunt → bepaling | gaat over | importer (index) | bron | ja |
| **passage → bepaling** | **noemt** | **code bij het verwerken (herkenning van wetsverwijzingen)** | **bron (de tekst noemt het letterlijk)** | **nee: X1** |
| **passage → bepaling** | **werkt uit** | **een mens (de beoordelaar bij opname, of de jurist); Lex stelt voor** | **beoordeeld of voorstel** | **nee: X1e, optie D van P8** |
| markering → bronnode | markeert | keten, jurist beslist | voorstel / beoordeeld | ja |
| markering → markering | relatie (ADR-011) | jurist, Lex stelt voor | voorstel / beoordeeld | ja |
| begrip → passage | gedragen door | jurist, Lex stelt voor | voorstel / beoordeeld | ja |
| regel → formulering | rust op | jurist, Lex stelt voor | voorstel / beoordeeld | ja |

Het onderscheid tussen **noemt** en **werkt uit** is de kern van dit plan. *Noemt* is een feit dat code letterlijk in de
tekst ziet ("artikel 25 van de Invorderingswet 1990"). *Werkt uit* is een juridisch oordeel. Dat laatste legt alleen een
mens vast.

### 3.4 De rang van een bron (normhiërarchie)

| Rang | Brontypen | Mag onderbouwen |
|---|---|---|
| 1. norm | wettekst uit de graaf of live (wet, AMvB, ministeriële regeling) | wat het recht is |
| 2. gepubliceerd beleid | beleidsregel in de BWB | hoe de uitvoering de norm toepast |
| 3. uitleg | uitspraak, wetsgeschiedenis (kamerstuk) | hoe de norm wordt uitgelegd; nooit wat de wet zegt (ADR-013) |
| 4. intern beleid en standpunten | kennisbank, kennisgroepstandpunt | *volgens beleid* (plan contenttoets-bronnen, P1); bindt de inspecteur, niet de rechter |
| 5. context | eigen document, contextconnector | context, nooit een vindplaats voor de norm (ADR-019 D4, ADR-013) |
| — | navigatie: samenvatting, contextzin, inhoudsopgave uit een model | niets |

Rang 2 en 3 staan niet in een strikte volgorde tegenover elkaar: een uitspraak kan beleid onjuist verklaren. De regel
is daarom smal: een bron onderbouwt alleen wat bij haar rang hoort, en tegen de norm (rang 1) wint niets. Wat de rang
in code betekent, beslist het ADR van X4.

### 3.5 Hoe Lex erdoor beweegt

1. **Ankeren** (code): wat de vraag letterlijk noemt (een bepaling, een regeling, een ECLI, een begrip, een document)
   wordt een id. Het werkgebied levert zijn bronselectie en peildatum.
2. **Uitbreiden** (code of model, langs verbindingen): verwijzingen, grondslagen, beleid dat een bepaling noemt of
   uitwerkt, uitspraken, standpunten, wetsgeschiedenis; gefilterd op de peildatum.
3. **Zoeken** (model, iteratief): fulltext en semantisch, eerst binnen wat het anker en de uitbreiding opleveren,
   daarna breder. Het model zoekt opnieuw met andere woorden als iets ontbreekt.
4. **Lezen** (model): de hele bepaling of pagina, niet de chunk (*small-to-big*, ADR-019 D3).
5. **Antwoorden** (sjabloon): de code vult feiten en citaten uit de trace; de rang en de peildatum van elke bron gaan
   mee; het pad dat Lex aflegde, is zichtbaar.

Dat is de volgorde van punt 5 uit de aanleiding: deterministisch in de graaf, daarna semantisch in wat eromheen ligt.

---

## 4. De werkwijze van Anthropic en Claude, vertaald naar Lex

Per onderwerp: wat Anthropic publiceerde, wat Lex nu doet, het oordeel (**al**, **deels**, **nieuw**, of **bewust
niet**) en wat dit plan ermee doet. De publicaties staan in §9 met hun adres.

### 4.1 Contextual retrieval

**Anthropic.** *Introducing Contextual Retrieval* (sept 2024): zet vóór elke chunk een korte zin die zegt waar hij
staat, zowel in de embedding als in de BM25-index. Dat vermindert het aantal mislukte zoekopdrachten met 35%, samen met
BM25 met 49%, en met een reranker erbij met 67%. Voor een kleine kennisbank raden ze aan het hele document in de prompt te
zetten.

**Lex.** **Deels.** Een klein document leest Lex helemaal (D3). 5g zet titel en kop in de index, zonder model
(`plan-documenten-fase5.md` §5g, andere sessie). Een contextzin uit een model (5d) staat klaar voor als de meetset van 5g
erom vraagt. In de graaf heeft elke bepaling haar context al in de structuur: de kop van regeling, hoofdstuk en
artikel.

**Dit plan.** Niets nieuws: 5g en de beslisregel daar gelden. Wel één regel uit §3.1: een contextzin is *navigatie*,
nooit citeerbaar (dat zegt D5 al). En X1 voegt een tweede, deterministische context toe: de bepalingen die een chunk
noemt.

### 4.2 Agentic search: zoeken met goede tools in plaats van een index

**Anthropic.** Claude Code gebruikt geen vectorindex maar laat het model zoeken met `grep` en `glob`, just in time,
zodat er geen index is die veroudert (*Effective context engineering*). *Building agents with the Claude Agent SDK*
raadt aan met agentic search te beginnen en semantisch zoeken pas toe te voegen als het sneller moet; semantisch zoeken
noemt de post minder nauwkeurig en minder doorzichtig.

**Lex.** **Al.** Dat is precies wat fase 5 liet zien: Lex vindt de parafrases die de api mist door zelf opnieuw te
zoeken. De graaftools zijn het `grep` van Lex: fulltext, opbouw, verwijzingen. ADR-019 D3 noemt het *agentic search
first*.

**Dit plan.** Agentic search blijft de basis. X2 geeft het model een beter beginpunt (het anker) en één tool om de
omgeving te verkennen, zodat het minder rondes nodig heeft. X0 meet of agentic search ook over meer schakels werkt.

### 4.3 Tools ontwerpen voor een agent

**Anthropic.** *Writing effective tools for agents — with agents* (sept 2025): bouw weinig tools die een hele taak dekken
in plaats van één per API-aanroep; geef betekenisvolle namen en een namespace; geef context terug die het model helpt
(namen in plaats van kale id's) en laat het kiezen tussen beknopt en uitgebreid; pagineer en kap af met een zinnig
standaardbudget; laat een foutmelding zeggen wat het model nu moet doen; en verbeter tools met evals en door Claude de
transcripten te laten analyseren.

**Lex.** **Grotendeels al.** Het resultaatcontract (budget, `pagina`), `niet_in_graaf` met `alternatief`, de `leemte`
("in de graaf bij deze term", nooit "bestaat niet"), `Onvulbaar` als fout aan het model, de resultaatregel in het
denkproces, de controle per tool in `eval/retrieval_smoke.py` en `test_toolverdeling.py` (een tool zonder uitleg van wat
terugkomt landt niet). Deels: er is geen keuze beknopt/uitgebreid per tool, en geen vaste ronde waarin een model de
transcripten van de evals analyseert en tools voorstelt.

**Dit plan.** X5: een toolreview langs deze lijst, met een meting van rondes en tokens per beurt, en de analyse van de
transcripten als vaste stap na een meetronde.

### 4.4 Context engineering

**Anthropic.** *Effective context engineering for AI agents* (sept 2025): context is een eindig budget met afnemende
opbrengst (*context rot*); haal informatie *just in time* op via lichte verwijzingen (id's, paden) in plaats van alles
vooraf; voor lange taken: compaction, gestructureerde notities buiten het venster, en subagents met een schone context
die een beknopte samenvatting teruggeven.

**Lex.** **Grotendeels al.**
- Just in time: de beurtcontext noemt bijlagen en kennisbank alleen met omvang en id, nooit met inhoud (ADR-019 D3,
  5f); het bronregister bewaart wat gelezen is.
- Het venster: ADR-015 (een stabiel voorvoegsel van een uur, opruimen alleen bij de grens, de lopende beurt krimpt
  nooit).
- Subagents met een schone context: ADR-016 A3, met één rapport naar boven (A4).
- Compaction en context editing van de API: **bewust niet** (ADR-015 *Wat niet*), met redenen die blijven gelden.
- Notities: deels. Het werkgebied is een dossier dat Lex elke beurt meekrijgt (`werkgebied_context.py`), en de stand
  per deelvraag staat bij de api. Er is geen plek waar Lex zelf vastlegt wat hij al zocht en vond.

**Dit plan.** X7: een zoekspoor per deelvraag (wat gezocht, wat gevonden, wat uitgesloten), alleen als een meting
laat zien dat Lex in hetzelfde werkgebied hetzelfde opnieuw zoekt. En de meting die ADR-015 *Open* al noemt:
`defer_loading` met tool search loont boven ±10k tokens aan schema's, en het profiel `centraal` zit op 12,8k.

### 4.5 Citeren

**Anthropic.** De **Citations**-functie van de API (jan 2025) laat het model naar passages in aangeleverde documenten
verwijzen, met gegarandeerd geldige verwijzingen; *search result*-blokken doen hetzelfde voor resultaten uit een
eigen zoektool.

**Lex.** **Al, in eigen code, en bewust zonder de API-functie.** ADR-008 (*Waarom niet anders*) en ADR-019 bijlage A
§7: citations werken niet samen met de sjabloonuitvoer, en aan- of uitzetten breekt de cache. Lex doet het in code: het
model wijst aan, de code levert de letterlijke tekst uit de trace. Wat nog niet goed gaat, is de keuze van de
*dragende* passage (G7).

**Dit plan.** X6 verwijst naar PR B van `plan-centrale-agent-na-a6.md` (de woordtoets wijst aan, de lezer beslist) en
voegt de maat toe die ontbreekt: citation recall en precision (ALCE, bijlage A §8) met een gekalibreerde beoordelaar
(X0c). De vergelijkingsmeting met *search result*-blokken uit bijlage A §7 blijft staan als optie.

### 4.6 Geheugen

**Anthropic.** De **memory tool** (sept 2025) laat Claude bestanden in een geheugenmap lezen en schrijven, buiten het
contextvenster, om kennis over sessies heen te bewaren; samen met **context editing** voor lange taken. De aankondiging
noemt 39% beter op een eigen agenttaak met beide samen. Het geheugen draait aan de kant van de client: de toepassing
bepaalt waar het staat en schermt het af.

**Lex.** **Deels, en in een andere vorm.** Het geheugen van Lex is het dossier: werkgebied, deelvragen, bronselectie,
annotaties, begrippen en regels, allemaal beoordeeld en met audit. Dat is beter dan een vrij geheugen voor een jurist,
want het is zichtbaar en gedeeld. Een vrij geheugen dat het model zelf schrijft, past niet: het zou ongezien kennis
opbouwen die niet herleidbaar is.

**Dit plan.** X7: als er geheugen bijkomt, dan als artefact in de api (zichtbaar, met audit, per werkgebied), nooit
als vrij bestand van het model.

### 4.7 Evals

**Anthropic.** *Building effective agents* (dec 2024) en de documentatie over succescriteria en evaluaties: begin met
evals, met echte taken; *How we built our multi-agent research system*: begin klein (een stuk of twintig vragen), laat
een model beoordelen op een vaste rubriek (feitelijk juist, citaten juist, volledig, bronkwaliteit, toolefficiëntie),
en laat mensen de randgevallen vinden die de evals missen. *Demystifying evals for AI agents* (jan 2026) onderscheidt
beoordeling door code, door een model en door mensen, kalibreert een modelbeoordelaar tegen experts, en scheidt evals die
laten zien wat een agent kan van regressiesets die bewaken dat het zo blijft.

**Lex.** **Grotendeels al.** Meten vóór bouwen is de werkwijze (ADR-010, het meetlogboek, het lichte regime); er zijn
golden sets per route; de bronselectie-eval draait offline zonder model; Lex Bench (spoor Q) zet een blind team naast
Lex en laat een mens beslissen; de adjudicatie van de referentieset. **Nieuw**: een set voor ketens over de lagen
(G2), en een modelbeoordelaar die tegen menselijke labels is gekalibreerd (G8).

**Dit plan.** X0, als eerste spoor.

### 4.8 Multi-agent onderzoek

**Anthropic.** *How we built our multi-agent research system* (juni 2025): een hoofdagent plant en start subagents die
parallel zoeken, elk met een eigen context; de hoofdagent schaalt de inspanning met de moeilijkheid van de vraag
(één agent voor een feit, meer voor een brede vraag); het tokengebruik verklaart het grootste deel van het verschil in
kwaliteit; multi-agent kost ongeveer 15× de tokens van een gesprek en loont alleen bij waardevolle, brede taken die naast
elkaar kunnen.

**Lex.** **Deels.** ADR-016: één centrale agent met subagents in één laag, een opdracht met vaste velden, één rapport
omhoog, `REGIE_PARALLEL` 2 à 3, de regisseur van ADR-012 voor deelvragen. Wat ontbreekt: een regel voor hoeveel
inspanning een vraag waard is, en een budget per kind (punt 7 na A6: kinderen lopen tegen hun rondegrens aan, 200–300k
per kind).

**Dit plan.** X8: een onderzoeksprofiel voor brede vragen over meer lagen, alleen als X0 laat zien dat één agent de
keten niet rondkrijgt.

### 4.9 MCP als koppelvlak

**Anthropic.** Het **Model Context Protocol** (nov 2024) als open standaard om tools en gegevens aan een model te
koppelen; *Code execution with MCP* (nov 2025): bij veel tools laat het model code schrijven die de tools aanroept, zodat
tussenresultaten buiten de context blijven.

**Lex.** **Al.** De graaf via de ingebouwde MCP-server van GraphDB; `graph-qa-mcp` geeft een externe agent precies de
getypeerde tools van Lex; de acceptatie-MCP en de admin-MCP; contextconnectors als remote MCP (ADR-013). *Code
execution*: **bewust niet**: een sandbox voor modelcode is een nieuw aanvalsoppervlak, en de brongetrouwheid hoort in
onze code, niet in code die het model schrijft.

**Dit plan.** X10: de nieuwe verbindingen (X1) en de omgevingstool (X2) komen ook op `graph-qa-mcp`, zodat een externe
agent dezelfde weg heeft. Privédocumenten niet.

### 4.10 Extended thinking bij multi-hop

**Anthropic.** **Extended thinking** en **interleaved thinking** (denken tussen toolaanroepen door) helpen bij taken
met veel stappen; bij nieuwere modellen heet dat *adaptive thinking*, met een inspanningsniveau in plaats van een vast
budget. *The "think" tool* (maart 2025) liet zien dat een pauze om na te denken na een toolresultaat helpt bij lange
ketens met regels; de latere notitie erbij zegt dat extended thinking nu meestal de voorkeur heeft.

**Lex.** **Nieuw.** De antwoordlus gebruikt geen denkstappen van het model; het denkproces in de werkplek is de narratie
van de rondes. ADR-015 *Open* waarschuwt: bij een model met beschermde denkstappen breekt elke bewerking van een eerdere
beurt aan de clientkant, en dat raakt de krimp van het venster.

**Dit plan.** X3b: alleen een meting op de multi-hop-set, met en zonder. De denktekst is nooit bron en gaat niet naar
de jurist; wat de jurist ziet, is het pad uit de trace (X3a).

### 4.11 Skills en progressive disclosure

**Anthropic.** *Equipping agents for the real world with Agent Skills* (okt 2025): naam en beschrijving altijd in
context, de rest pas als het nodig is.

**Lex.** **Al** (ADR-016 A2, de methode-skills en agentprofielen, het bronpakket). Niets nieuws in dit plan.

### 4.12 Samengevat

| Onderwerp | Lex | Spoor |
|---|---|---|
| Contextual retrieval | deels (5g, zonder model) | — (5g), X1 |
| Agentic search | al | X2 maakt het beginpunt beter |
| Tools voor agents | grotendeels al | X5 |
| Context engineering | grotendeels al | X7 |
| Citeren | al, eigen code; dragende passage open | X6 |
| Geheugen | deels, als dossier | X7 |
| Evals | grotendeels al; ketens en kalibratie nieuw | X0 |
| Multi-agent onderzoek | deels | X8 |
| MCP | al; code execution bewust niet | X10 |
| Extended thinking | nieuw | X3b |
| Skills | al | — |

---

## 5. Ontwerpregels voor elk spoor

- **Meten, dan bouwen.** Elke stap heeft een meting ervoor en erna, en een regel wanneer hij vervalt. Een stap die niets
  oplevert, blijft uit, en dat staat in het meetlogboek en het spoor.
- **Deterministisch waar het kan.** Code ankert, herkent en verbindt; het model zoekt, leest en formuleert.
- **Generiek.** Een oplossing geldt voor elk brontype, niet voor één bron of één casus.
- **Geen schijnzekerheid.** *Noemt* is geen *werkt uit*; een gevonden pad is geen juridisch oordeel; een
  modelbeoordelaar is een signaal, geen poort.
- **Tokens zijn een ontwerpeis.** Elk spoor noemt zijn verwachting; een stap die meer kost, moet laten zien wat het
  oplevert. Het lichte meetregime geldt (één run, gerichte set, met akkoord en een plafond).
- **Publieke repo.** Meetsets in eigen woorden, wettekst als verwijzing, openbare stukken via bron-URL en `sha256`,
  fictieve beleidsstukken; geen readers van derden, geen omgevingsgegevens.

---

## 6. De sporen

Spoor X in `PLAN.md`, met tien deelsporen. Elk deelspoor heeft kleine stappen; elke stap is een eigen PR in een
bundel.

### X0. De meetbasis: ketens over de lagen, en een gekalibreerde beoordelaar

**Waarom.** G2 en G8. Zonder deze set kunnen X1–X8 geen winst laten zien.

- **X0a. Inventaris.** Welke sets er zijn en wat ze dekken: de bronselectie-eval, `documenten_zoeken.json`,
  `golden_documenten.jsonl`, de golden sets van de centrale agent, de vragensets van rechtspraak, wetgeving live en
  kennisgroepen, en Lex Bench. Geen nieuwe kopie: Lex Bench deel B (één set per meetas) is de plek waar de ketenset
  landt. *Meten:* niets; een tabel in dit plan. *Tokens:* 0.
- **X0b. De ketenset.** Twintig vragen, elk een keten met een verwacht pad: per schakel de verwachte bron (id) en de
  soort verbinding. Soorten:
  - wet → AMvB → ministeriële regeling (delegatie);
  - wet → gepubliceerde beleidsregel (de Leidraad bij een artikel);
  - wet → uitspraak, met de tekststand op de peildatum;
  - wet → kennisgroepstandpunt;
  - wet → kennisbankstuk (fictief, niet in de repo);
  - een document dat een vervallen of vernummerd artikel noemt;
  - een vraag met een peildatum in het verleden over twee lagen;
  - een vraag waarvan één schakel niet bestaat (Lex moet de leemte noemen).
  *Maten:* recall per schakel, een volledig pad (alle schakels gevonden), het juiste anker, de rang gerespecteerd,
  rondes en tokens. Eerst zonder model (welke schakels de tools in code bereiken), daarna met Lex op acceptatie.
  *Tokens:* zonder model 0; met Lex één run van twintig beurten, naar de kennisbankmeting 75–150k per beurt, dus
  ±2–3M met cache. Gemeten (4 dec 2026): 326k per beurt, 6,53M voor de run.
- **X0c. Een beoordelaar voor "draagt het citaat de bewering?"** Een modelbeoordelaar op een vaste rubriek (ALCE:
  recall en precision van citaten), gekalibreerd op ±50 menselijke labels volgens het adjudicatieprotocol (twee
  beoordelaars, een derde beslist). We rapporteren de overeenstemming. Onder een afgesproken grens (KR9) gebruiken we
  hem niet. Hij is nooit een poort. *Tokens:* ±2–4k per beoordeling, ±100–200k per meetronde.

**Vervalt als:** niets; dit is de basis. Wel: blijkt bij X0b zonder model dat elke schakel al bereikbaar is en Lex alle
twintig ketens rondmaakt, dan vervallen X2 en X8 en blijft X1 alleen voor het vervallen-signaal.

*Stand (4 dec 2026):* X0a en X0b zonder model zijn gebouwd. De inventaris staat in `docs/lex-bench/inventaris-evalsets.md`,
de ketenset (twintig ketens) in `docs/lex-bench/bronketen/`, het script in `tools/graph-qa/eval/bronketen.py` en de meting
in `metingen/bronketen-2026-12-04-zonder-model/`. Uitkomst: 35 van 39 schakels gevonden, elke gemeten schakel bereikbaar,
16 van 20 paden volledig, gemiddeld 3 aanroepen, 6 schakels pas na pagina 1. De vier ontbrekende schakels zijn alle *noemt*
(document → wet): daar was nog geen tool voor. De eerste helft van de vervalregel geldt dus voor de schakels die er zijn;
de nulmeting met Lex beslist over X2 en X8.

*Stand na de nulmeting met Lex (4 dec 2026):* `metingen/bronketen-2026-12-04-met-lex/`, gescoord met
`tools/graph-qa/eval/bronketen_lex.py` en `docs/lex-bench/bronketen/herkenning.json`. Lex noemt 20 van de 35 gemeten
schakels en maakt 9 van de 20 ketens rond (de tools zonder model: 35 en 16). Elke beurt begint met een zoektool, ook als
de vraag de regeling noemt; het anker is bij 7 van 20 het eerste doel en wordt meestal pas in ronde 2–3 geraakt. Lex
vindt beleidsregels en standpunten (10 van 11), maar volgt geen inkomende verwijzing (0 van 2), leest bij een peildatum
de huidige tekst en zoekt geen wetsgeschiedenis. Gemiddeld 7,8 rondes en 326k tokens per beurt, één beurt op de
beurtlimiet (BK-02, 1,05M). Voor de vervalregels: de regel hierboven geldt niet (9 van 20); **X2 vervalt niet** (het
anker kost rondes, en de gemiste verbindingen zijn wat de omgevingstool legt); **X8 is nu niet nodig** (de vijf ketens
over drie lagen breken op de keuze van de verbinding, geen ervan op de rondes) en wordt na X2 opnieuw gemeten. Grenzen:
één run, verwachtingen concept, BK-15 en BK-16 zijn zonder hun document niet te beantwoorden (een volgende versie van de
set laadt het of noemt het artikel). X0c vervalt (besluit 4 dec 2026: de eigenaar maakt de menselijke labels niet); zie KR9.

*Stand na de eindmeting (4 dec 2026):* [`metingen/bronketen-2026-12-04-eindmeting/`](metingen/bronketen-2026-12-04-eindmeting/README.md). Tien ketens met
Lex op `c15a0e95` (alle sporen uitgerold), na elkaar, tegen de nulmeting op dezelfde tien. Gemeten: schakels 11 → 12 van
18, volledig pad 4 → 4, anker als eerste doel 3 → 4, rang 7 → 7, rondes 8,2 → 7,5 en tokens 323k → 263k per beurt
(−19%), 2,63M voor de run. X0 is daarmee af: de set, het script en twee metingen met Lex. Voor een volgende ronde is een
v2 van de set nodig: het document van BK-15 en BK-16 geladen, art. 16 of 21 bij BK-20, geen "de oudste uitspraak" als
enige goede schakel, en een herkenning die "divisie 25" van de Leidraad kent (BK-05).

*Set v2 (4 dec 2026):* [`metingen/bronketen-2026-12-04-set-v2/`](metingen/bronketen-2026-12-04-set-v2/README.md). BK-07,
BK-17 en BK-20 tellen meer verdedigbare bronnen goed (elke uitspraak van de Hoge Raad over het artikel; de uitspraken van
2009 bij de peildatum; art. 16, 20, 21 of 21a Awir als anker met hun verwijzingen). v1 blijft voor de bestaande metingen;
het script kiest de versie uit de opname of met `--set`. Herscoord op v2: nulmeting 9 → 11 volledig, eindmeting 4 → 6,
hermeting 2 → 4; BK-07 en BK-20 waren in alle drie al verdedigbaar beantwoord. Nog open voor een volgende versie: BK-05
("divisie 25") en het document van BK-15 en BK-16.

### X1. Documenten aan de graaf: wetsverwijzingen herkennen

**Waarom.** G1. Dit is optie D uit `plan-contenttoets-bronnen.md` (P8), maar dan eerst de deterministische helft:
*noemt*, niet *werkt uit*.

- **X1a. Herkennen bij het verwerken.** Bij het verwerken van een document (alle scopes) herkent de api de
  wetsverwijzingen in de tekst, met de herkenning die de importer al heeft (`bronmodel/bwb/references.py` met de
  afkortingen, en de vormen van `agent/buiten_graaf.py`): "artikel 25, eerste lid, van de Invorderingswet 1990",
  "art. 9 Iw", "6:162 BW". Per verwijzing: de offsets in de pagina, de bronnode-id (`bronmodel.vindplaats`), en een
  status: *in de graaf*, *buiten de graaf* (BWB-id bekend), *vervallen* of *onbekend*. De regel staat in Postgres bij de
  chunk. Geen model. Een context-loze verwijzing ("artikel 4" zonder wet) blijft *onbekend*, tenzij de titel of de kop
  van het document de wet noemt; dan krijgt ze die wet met de status *afgeleid*.
  *Meten:* precisie en recall van de herkenning op een set met handgelabelde verwijzingen (de fictieve documenten van
  5a en de twee openbare PDF's). *Klaar als* precisie ≥ 0,95 (een verkeerde koppeling is erger dan geen). *Tokens:* 0.
- **X1b. De verwijzingen in de toolresultaten.** `zoek_in_document` en `lees_document` geven per treffer de bepalingen
  die de passage noemt (hoogstens een paar, met label). Andersom: vanaf een bepaling de passages die haar noemen, binnen
  de scopes die de gebruiker mag lezen (de omgevingstool van X2, of een veld op `get_context`; het ADR beslist).
  *Meten:* de ketens wet → kennisbank en wet → eigen document uit X0b, vóór en na. *Tokens:* een paar honderd per
  treffer extra; naar verwachting minder rondes.
- **X1c. Het signaal bij een vervallen artikel.** Noemt een passage een bepaling die vervallen of vernummerd is
  (de graaftoestand of de status van `get_wettekst`), dan zegt het toolresultaat dat, en het antwoord noemt het als
  leemte ("het document noemt art. X, dat sinds … vervallen is"). In *Beheer › Kennisbank* staat per stuk hoeveel
  verwijzingen niet meer kloppen, en na elke import van de graaf rekent de api dat opnieuw (dat voedt P7, de
  herbeoordeling). *Meten:* de ketenvraag met een vervallen artikel; een test met een fictief stuk. *Tokens:* 0 bij het
  verwerken.
- **X1d. De koppeling in de graaf.** Alleen voor scope `platform` (de kennisbank): de api projecteert *noemt* als
  verbinding in een eigen named graph, zoals de begrippen. Privé- en werkgebieddocumenten niet: GraphDB heeft geen eigen
  beveiliging (ADR-019 D3). Alleen als X1b laat zien dat de route via de api niet volstaat (bijvoorbeeld voor de
  samenhangsgraaf of de contenttoets). *Tokens:* 0.
- **X1e. *Werkt uit*, door een mens.** Bij opname in de kennisbank (plan contenttoets-bronnen T3) kan de beoordelaar de
  passages aanwijzen die een bepaling uitwerken; Lex stelt ze voor vanuit de *noemt*-verbindingen. Dat is T6 van dat
  plan, en de beslisregel daar (na de meting van T4) blijft gelden.

**Vervalt als:** X1a haalt de precisie niet (dan alleen X1c met een strengere herkenning), of X1b verandert niets aan
de ketens in X0b.

*Stand (4 dec 2026):* X1a is gebouwd. De herkenning staat in `packages/bronmodel` (één herkenning voor api en graph-qa,
`references.py` en `buiten_graaf.py` gebruiken haar), de api legt de verwijzingen per chunk vast in Postgres. Meting in
`metingen/wetsverwijzingen-2026-12-04/`: koppelprecisie 1,00 (47/47), recall 0,96, en blind 74 van 74 goed. De drempel
van 0,95 is gehaald, dus X1 vervalt niet; X1b en X1c zijn de volgende stappen.

*Stand X1b en X1c (4 dec 2026):* gebouwd, branch `claude/quirky-heyrovsky-b95233`.

- **De kleinste vorm.** *Noemt* is een veld op de bestaande toolresultaten: een treffer van `zoek_in_document` draagt
  hoogstens drie genoemde bepalingen, een pagina of blok van `lees_document` hoogstens zes, elk met id en label (en de
  status als die niet *in de graaf* is). De api zet ze erbij uit `document_verwijzingen` (per chunk, per pagina). Andersom
  is een parameter `bepaling` op `zoek_in_document` (een id uit de graaf in plaats van `vraag`), met één nieuwe api-route
  `GET /v1/documenten/noemt` in hetzelfde bereik als zoeken (de bijlagen van het gesprek, of de kennisbank; per gebruiker
  gescopet, hoogstens 20, in `agent_toegang.TOEGESTAAN`). Een deel eronder telt mee (artikel → lid). Geen nieuwe tool,
  geen veld op `get_context`: dat zou de graaftools aan de documentenvlag koppelen. De omgevingstool van X2 is daarmee
  niet besloten. Wat het kost: de parameter in het schema van `zoek_in_document` (ongeveer 60 tokens, alleen met de
  documentenvlag), en per treffer met een verwijzing ±25 tokens per genoemde bepaling. De toolbeschrijving zegt dat
  noemen geen uitwerken is.
- **X1c.** Een nieuwe status `niet_in_regeling`: de regeling staat in de graaf, het artikel niet (vernummerd of
  geschrapt); `vervallen` bleef. Een genoemde bepaling met een van die twee draagt in het resultaat haar status, het
  resultaat `signalen: ["noemt_vervallen"]` en de toelichting de opdracht het als leemte te noemen (KR4: melden, niet
  weigeren); het denkproces zegt het via `REDEN_ZIN`. *Beheer › Kennisbank* noemt per stuk hoeveel verwijzingen niet meer
  kloppen. **Herberekenen gebeurt in de bestaande bewaartaak, niet op verzoek**: elk document onthoudt tegen welke stand
  van de graaf het getoetst is (een hash over de regelingen en hun toestand-URL), en `herken_open` toetst opnieuw wat
  afwijkt. Zo klopt de telling zonder dat iemand op een knop drukt, kost het niets zolang de graaf niet verandert (de
  graafwacht zet dezelfde toestanden terug), en vraagt een zoekvraag geen extra graafvraag.
- **Brongetrouwheid.** Een id uit *noemt* mag Lex gebruiken om de bepaling te lezen (`id_herkomst`), maar het onderbouwt
  geen wettekst: de controle laat documentresultaten buiten de trace voor BWB-id's (`zonder_documenten`), zoals al gold.
- **Meting** ([`metingen/bronketen-2026-12-04-x1b-na/`](metingen/bronketen-2026-12-04-x1b-na/README.md)), zonder model,
  met de fictieve stukken door de echte verwerking: *noemt* 2 → 4 van 4, volledig pad 18 → 20 van 20; de omgekeerde weg
  (vanaf het artikel de passage, zonder zoekwoorden) bestond niet en bereikt nu alle vier, met het signaal bij art. 27a en
  42b Iw. De vervalregel ("X1b verandert niets aan de ketens") geldt niet.
- **Open**: of Lex `bepaling` kiest en het signaal als leemte noemt, meet de ketenmeting met Lex; X1d (de koppeling in de
  graaf voor de kennisbank) is niet nodig gebleken voor de ketens; X1e volgt T3/T4 van plan contenttoets-bronnen.

### X2. De vraagplanner: eerst ankeren, dan uitbreiden

**Waarom.** G3. Punt 5 uit de aanleiding.

- **X2a. Een ankerstap in code.** Vóór de eerste modelronde herkent de code wat de vraag letterlijk noemt: bepalingen
  en regelingen (de herkenning van X1a en `buiten_graaf`), een ECLI, een kenmerk, een begrip uit het werkgebied, een
  bijlage. Die id's gaan als korte regel in de beurtcontext (ná de historie, ADR-015), met hun label en toestand. Het
  model begint dan bij het anker in plaats van te zoeken. De vaste routes van ADR-010 blijven ervoor.
  *Meten:* de ketenset en de golden set van de centrale agent: het juiste anker, rondes, tokens. *Verwachting:* één
  ronde minder bij een vraag die een bepaling noemt. *Tokens:* 0 voor de stap; minder per beurt.
- **X2b. Eén tool voor de omgeving.** Een tool *omgeving* met een anker, de soorten verbinding en de peildatum: wat er aan een bepaling hangt, per soort
  verbinding uit §3.3 (verwijzingen in en uit, grondslag, beleidsregels, uitspraken, standpunten, kamerstukken,
  kennisbank- en documentpassages die haar noemen), gepagineerd, met per soort een telling en de eerste paar. Dat volgt
  *Writing effective tools*: één tool voor een keten die het model nu met vier of vijf aanroepen aflegt. De bestaande
  tools blijven; de toolreview (X5) beslist welke overbodig worden.
  *Meten:* de ketenset: recall per schakel, rondes, tokens. *Vervalt als* rondes en tokens niet dalen.
- **X2c. Semantisch binnen de omgeving.** Zoeken in documenten en de kennisbank eerst binnen de passages die het anker
  noemen, dan breed. Dat is een filter op de bestaande zoekroute, geen nieuw model. Komt 5c (embeddings) ooit terug, dan
  geldt hetzelfde. *Meten:* de verdringingsvragen van de meetset van 5g.

**Vervalt als:** X0b laat zien dat het model zijn anker al goed kiest en de rondes niet het probleem zijn.

*Stand X2a (4 dec 2026):* gebouwd in `tools/graph-qa/agent/anker.py`, aangeroepen in `supervisie._ankers` na de vaste
routes en vóór de centrale agent. Herkend worden bepalingen en regelingen (`bronmodel.wetsverwijzingen`, de toestand met
`wetsverwijzingen.toestand`, dezelfde regel als de api voor een document; daarvoor is die regel uit de api naar het
bronmodel verhuisd), een regeling buiten de graaf die `buiten_graaf.genoemd` al opzocht, een stuk bij zijn id (ECLI,
kenmerk, Kamerstuk, bekendmaking), een begrip uit de projectie van het werkgebied en een bijlage. Het blok ANKER staat in
de beurtcontext; **anders dan §6a.2** staat de zin "begin bij het anker" in de kop van het blok en niet in de instructie
van `centraal`: zo blijft het voorvoegsel byte-gelijk, ook als de vlag aan staat, en is de meting alleen het blok. Achter
de proefvlag `ANKERSTAP` (alleen acceptatie, na een infra-deploy) en de meetvlag `ChatRequest.ankerstap` (`aan`/`uit` per
beurt, door de BFF doorgegeven): de meetvlag maakt een vergelijking op dezelfde code mogelijk zonder infra-deploy. De
meting op acceptatie (4 dec, [`metingen/x2a-ankerstap-2026-12-04/`](metingen/x2a-ankerstap-2026-12-04/README.md)):
E03 met anker één ronde en 43k tokens minder (zonder anker eerst `list_regelingen`), E09 zonder effect (het model las
beide bepalingen al in ronde 1). Daarna BK-09 en BK-19 met anker: BK-09 begint in ronde 1 bij de Leidraad (3 tegen 4 rondes, 116k tegen
164k); BK-19 noemt het boeteartikel niet letterlijk, begint dus als de nulmeting, en liep daarna uit (17 rondes, 663k,
een zijpad naar de grondslag van het BBBB). Samen 1,63M met cache. Conclusie: één zoekronde minder als de vraag de
regeling bij naam noemt en Lex anders eerst zoekt; de dure beurten zitten in de rondes ná het anker (X2b). Voorstel: de
stap blijft, de proefvlag gaat op acceptatie aan.

*Kandidaten bij een omschreven bepaling (4 dec 2026, na de eindmeting §2–3).* Omschrijft de vraag een bepaling in een
genoemde regeling ("het artikel over herziening in de Awir", "het boeteartikel in de AWR"), dan zoekt de ankerstap binnen
die regeling op opschrift en tekst (`queries.bepalingen_in_regeling`, de som per artikel, zonder model) en zet de eerste
vijf als KANDIDATEN onder het anker. Een afkorting telt daar als regeling als ze op de vaste plek na de omschrijving staat.
Zonder model gemeten op de ketenset
([`metingen/anker-kandidaten-2026-12-04/`](metingen/anker-kandidaten-2026-12-04/README.md)): van de vijf vragen met zo'n
omschrijving krijgen er drie het verwachte anker als kandidaat (BK-02 en BK-05 op 1, BK-19 op 4). BK-07 mist (een
samenstelling), en voor BK-20 staan art. 21, 21a en 20 (*Herziening tegemoetkoming*) erin maar art. 16 (*Voorschot*) niet.
De meting met Lex volgt gebundeld.

*Stand X2b (4 dec 2026):* gebouwd in `tools/graph-qa/agent/tools/omgeving.py`, PR #2131. Eén tool `omgeving`
(`bwb_id`, `artikel` of `nummer`, `lid`, `soorten`, `peildatum`, `per_soort`; met één soort `limit`/`offset`) met
elf soorten verbinding: `plaats`, `verwijst_naar`, `verwezen_door`, `beleidsregels`, `grondslag`, `wijzigingen`,
`kamerstukken` uit de graaf, `uitspraken` en `standpunten` via de zoektool van hun connector, en `kennisbank` en
`documenten` via `zoek_in_document` met `bepaling` (de api van X1b, binnen de scopes van de gebruiker). Zonder soorten
per soort een telling (tot 200, daarboven `ten_minste`) en de eerste drie met `openen`; met één soort de rijen zelf,
gepagineerd, en bij een connector daarna een `vervolg` naar haar eigen tool (filters op instantie, periode, volgorde).
Elke rij draagt de rang en, met een peildatum, `op_peildatum` uit `bronmodel.rang` (ADR-020 F1); een bepaling die
vervallen is, zegt dat in de kop. **Geen tweede implementatie**: elke soort gebruikt de query of tool die de verbinding
al legt; nieuw zijn alleen `queries.verwezen_door_per_rang` (de inkomende verwijzingen gesplitst op de soort van de
regeling in de graaf: de Leidraad stond in `verwijst_naar_deze` op pagina 6) en `queries.omgeving_plaats` (de
structuurtakken van `context` zonder tekst). Een bron die uit staat, komt zonder soorten niet mee en heet met
`soorten` `uit`, nooit "niets"; een soort die mislukt, kost alleen die soort. Wetsanalyse blijft zuiver: `retrieval`,
`duiding` en de annotatieketen krijgen de tool niet (§6a.4).

- **Waar (KR10):** in `centraal_breed`, met één regel onder MEER TOOLS en in de beschrijving van `meer_tools`; `algemeen`
  heeft hem vanzelf (geen toollijst). Niet in de kern: het schema kost ±1,9k tekens (≈ 0,5k tokens) per ronde.
- **Meting zonder model** ([`metingen/bronketen-2026-12-04-x2b-omgeving-soort/`](metingen/bronketen-2026-12-04-x2b-omgeving-soort/),
  `eval/bronketen_omgeving.py`, 0 tokens): elke schakel met `omgeving` en de soort van haar verbinding in plaats van de
  losse tools. De beleidsregel bij een artikel staat 8 van 8 keer op de eerste plaats (losse tools 5 van 8: de
  Leidraad bij art. 25 Iw stond in `verwijst_naar_deze` op pagina 6); aanroepen per pad tot de laatste schakel 3,0 → 2,4,
  en 2,0 met één overzicht per schakel. Een specifieke oude uitspraak ("een vroege uitspraak van de Hoge Raad") vraagt
  de connector met filters: de omgeving geeft de telling en de nieuwste 25, en `vervolg` naar `zoek_uitspraken`. X2b
  vervalt dus niet op deze meting.
- **V5** (PR #2133, op X10): `verwijst_naar_deze` en `referenced_by` uit `centraal_breed`; ze blijven voor wetsanalyse.
  Het brede voorvoegsel is daarmee +0,1k tokens tegen master in plaats van +0,75k. Zie `toolreview-centraal.md` V5.
- **Meting met Lex** ([`metingen/bronketen-2026-12-04-x2b-met-lex/`](metingen/bronketen-2026-12-04-x2b-met-lex/README.md),
  `2160dab9`, BK-20 en BK-19, 590k): Lex riep `meer_tools` niet aan en gebruikte `omgeving` dus niet; de inkomende
  verwijzing van BK-20 bleef gemist. De vervalregel is daarmee niet op de tool zelf te toetsen. Wat de meting laat zien:
  achter `meer_tools` (KR10) wordt de tool niet gevonden.
- **KR10 herzien** (besluit gebruiker 4 dec 2026, PR #2145): `omgeving` in de kern in de plaats van `get_context` en
  `follow_verwijzingen`; in de instructie van `centraal` staat ze onder EEN BEPALING DUIDEN, en `TOOLKEUZE` noemt haar
  voor de samenhang en de verwijzingen. Daarna dezelfde twee ketens opnieuw (BK-20, BK-19), na de uitrol.
- **Eindmeting** ([`metingen/bronketen-2026-12-04-eindmeting/`](metingen/bronketen-2026-12-04-eindmeting/README.md)): met `omgeving` in de kern roept Lex de tool aan in
  vijf van de tien beurten (na X2b nul keer), en `search_wetgeving` staat in ronde 1 nog in twee van de tien (was acht).
  BK-04 begint met `inhoudsopgave` op de AWR en volgt de delegatie met `omgeving` (pad nu volledig); BK-10 kost 3 rondes
  en 84k tegen 5 en 154k. Wat niet verbeterde: bij een artikel dat de vraag omschrijft, kiest Lex het anker zelf, en
  BK-20 riep `omgeving` aan op art. 21 Awir in plaats van art. 16, zodat de inkomende verwijzing van de set gemist bleef.
  **X2a en X2b blijven** (de vervalregel van X2b, "rondes en tokens dalen niet", geldt niet: −0,7 ronde en −19% tokens
  over de tien, met spreiding per keten).

*Stand X2c (4 dec 2026): vervalt, niet gebouwd.* De meting zonder model
([`metingen/x2c-ankerfilter-2026-12-04/`](metingen/x2c-ankerfilter-2026-12-04/README.md)) liet de herkenner van X1a los
op de meetset van 5g. Geen van de vijf verdringingsvragen (K12–K16) noemt een bepaling of regeling, en geen van de twintig
fictieve kennisbankstukken noemt er een. De brochure C 2023 noemt alleen sociale wetten. Een filter op het anker doet daar
dus niets: vóór en na zijn per constructie gelijk. Van alle 70 vragen heeft alleen Z17 een anker, en die staat al op plek 1.
De verdringing komt van algemene tekst in het handboek en de brochure (parafrase), niet van een ontbrekend anker. "Eerst
de passages die het anker noemen" kan al: `zoek_in_document` met `bepaling` (X1b) en de soorten `kennisbank` en
`documenten` van `omgeving` (X2b). Opnieuw bekijken als een meetset vragen met een bepaling heeft over stukken die
bepalingen noemen, en een meting met Lex laat zien dat hij `omgeving` overslaat en breed zoekt.

### X3. Het afgelegde pad zichtbaar

**Waarom.** G4. De jurist moet de redenering als keten kunnen controleren.

- **X3a. Het pad uit de trace.** De code bouwt uit de tool-trace het pad: per stap van welke bron, langs welke
  verbinding, naar welke bron, met de rang en de toestand. Niet uit modeltekst. Het pad staat in het denkproces als een
  korte route ("art. 25 Iw → Uitvoeringsregeling art. 3 → Leidraad art. 25.1 → ECLI:…") en in de graaf-tab als
  gemarkeerde knopen. Een schakel die Lex zocht maar niet vond, staat er als leemte.
  *Meten:* een browsertest; in X0b of het pad overeenkomt met het verwachte pad. *Tokens:* 0.
  *Stand (4 dec 2026):* gebouwd, PR #2143. `agent/pad.py` bouwt in `finalize_node` het pad uit de aanroepen van de
  beurt (argumenten en resultaten uit de berichten; nooit uit modeltekst): per stap van, soort verbinding (die van
  `omgeving`; de losse verbindingstools leggen dezelfde), naar, rang en toestand, en een *leemte* bij een verbinding die
  niets gaf. Een stap telt alleen als de bron gebruikt is (gelezen, in de bronnen of doelen van het antwoord, of een
  ECLI of kenmerk letterlijk in de tekst). Het denkproces krijgt de regel "Lex · pad: … → …; niets gevonden: …", het
  event `pad` gaat via de api (`Bericht.pad`) naar de werkplek, en de graaf van een bepaling uit dat antwoord zet de
  lijnen tussen knopen op het pad in oranje, met een legenda (`GraafOpties.pad`; de omtrek van een kleine knoop viel in
  de weergave weg). Browsertest: scenario 6 van `scripts/test-samenhang.mjs`.
  *Meting zonder model* (`eval/pad_ketens.py`, 0 tokens): de opgenomen nulmeting draagt geen toolresultaten, dus daar is
  het een bovengrens: van de 35 schakels met een verbinding had een pad uit die trace er **8** kunnen tonen; bij 18 was
  de verbinding niet gelegd (Lex vond de bron met zoeken, niet langs een verbinding) en bij 9 wel gelegd maar de bron
  niet gebruikt. Het pad is dus zo goed als de verbindingen die Lex volgt; dat is wat X2b moest verbeteren. Een opname
  na de uitrol draagt `pad` (`bronketen_lex.uit_bericht`) en scoort echt: de bron op het pad langs de goede soort.
  *Gemeten in de eindmeting* ([`metingen/bronketen-2026-12-04-eindmeting/`](metingen/bronketen-2026-12-04-eindmeting/README.md)): zes van de tien berichten dragen een pad; de
  andere vier lazen hun bron na zoeken en volgden geen verbinding. Van de 13 schakels in de beurten met een pad staan er 2
  op het pad langs de verwachte soort, plus één juiste leemte, terwijl het antwoord er 8 noemt. Het pad toont wat Lex
  deed, en dat is meestal zoeken en lezen, niet de verbinding van de set. X3a blijft (0 tokens, de jurist ziet de route).
- **X3b. Denkstappen van het model bij ketens.** Een meting op de ketenset, met en zonder (interleaved) denkstappen, op
  het model dat Lex gebruikt en als het platform dat ondersteunt. De denktekst gaat niet naar de jurist en is nooit
  bron. Eerst de vraag uit ADR-015 *Open*: hoe het venster dan krimpt zonder de denkstappen te breken.
  *Vervalt als* het volledige pad niet beter wordt, of de kosten meer stijgen dan het oplevert (KR6).
  *Tokens:* naar verwachting +20–50% per beurt op een ketenvraag; te meten.
  *Stand (4 dec 2026): vervalt, niet gemeten.* De voorwaarde was dat het platform interleaved denkstappen ondersteunt en
  dat ADR-015 *Open* het toelaat. Geen van beide: de adapter (`agent/adapters/anthropic_llm.py`) stuurt geen `thinking`
  en graph-qa heeft er geen vlag voor, en ADR-015 *Open* zegt dat beschermde denkstappen breken bij elke bewerking van een
  eerdere beurt aan de clientkant (ook de krimp van de vorige beurt), terwijl de veilige vorm (compaction aan de
  serverkant) bewust niet gekozen is. Bovendien breken de ketens in de eindmeting op de keuze van bron en vervolgstap, niet
  op het redeneren tussen twee aanroepen. Opnieuw bekijken als de antwoordlus naar een model met denkstappen gaat; dan
  eerst ADR-015 *Open*, dan deze meting.

### X4. Tijd, versie en rang over alle bronnen

**Waarom.** G5 en G6.

- **X4a. Inventaris.** Per brontype: welke datum er is (toestand, tekststand, uitspraakdatum, `geldig_tot`, datum van
  een kamerstuk, uploaddatum) en wat ontbreekt. *Tokens:* 0.
- **X4b. Eén veld voor geldigheid en één voor rang.** Elk brontype in het bronmodel krijgt de rang uit §3.4 en een
  geldigheid (van, tot, of onbekend). De sjablonen weigeren een bron van een rang die de bewering niet mag dragen, zoals
  ze nu een `doc:`-id weigeren in een wettekstblok. Een eigen ADR (het bronmodel is gedeeld door api en graph-qa).
  *Meten:* de kruistests en de golden sets ongewijzigd groen; een nieuwe test per rang.
- **X4c. De peildatum over alle lagen.** De peildatum van het werkgebied of uit de vraag geldt voor elke tool die
  tijd kent; een bron die op de peildatum niet gold, komt terug met dat label, en het antwoord zegt het. Een peildatum
  buiten de graaftoestand blijft naar wetgeving live gaan (bestaat).
  *Meten:* de tijdvragen uit X0b. *Tokens:* klein.
- *Stand (4 dec 2026):* X4a staat in `inventaris-tijd-rang.md`. De drie grootste lacunes:
  de peildatum bereikt de graaftools niet; een kennisbankstuk heeft `geldig_tot` maar geen begin van de gelding; de rang
  is tekst op vijf plekken, met één harde regel in code (`NIET_ALS_WET`). Kanttekening bij §3.4: een beleidsregel is geen
  eigen brontype maar een `wettekst` met `bwb:soort`, `bekendmaking` ontbreekt in de tabel, en `eu` heeft geen connector.
- *Stand X4b (4 dec 2026):* het ADR staat, aangenomen, in [`adr-020-rang-en-geldigheid.md`](adr-020-rang-en-geldigheid.md):
  één tabel `bronmodel/rang.py` met de rang per brontype (rang 2 uit `bwb:soort`, de bekendmaking voorlopig rang 3, `eu`
  gereserveerd), per rang de soort bewering die hij mag dragen, één type `Geldigheid` (geldt, niet van toepassing,
  onbekend), rang en geldigheid op elk blok uit code, en de weigering `rang_draagt_niet` die `NIET_ALS_WET` en de
  `doc:`-weigering opneemt. De lacunes uit X4a krijgen elk een plek: de peildatum geeft de code mee (§6, gebouwd in X4c),
  de kennisbank krijgt `geldig_vanaf` (§7), de rangteksten volgen de tabel (§5). Fasering F1–F6; de keuzes
  R1–R8 zijn op 4 dec 2026 besloten, telkens het voorstel.
- *Stand X4b-bouw (4 dec 2026):* F1 gebouwd: `bronmodel/rang.py` (rang, `DRAAGT`, geldigheid); F2: rang en
  geldigheid op `Extern`, `Bepaling` en `ToetsBron` uit code (de bepalingen via één graafquery in `finalize`, zie
  ADR-020 *Stand*); F3: `NIET_ALS_WET` en de `doc:`-weigering afgeleid uit de tabel, met dezelfde
  uitkomst. Geen gedrag van Lex verandert.
- *Stand F4 (4 dec 2026):* de toets `rang_draagt_niet` staat op alle blokken (`sjablonen/rangtoets.py`, zie ADR-020
  *Stand*); een uitspraak, Kamerstuk of standpunt in de onderbouwing en afgeleid werk in een blok weigert de code nu
  hard. De meting na uitrol (samen met F5) telt de weigeringen en de rondes die ze kosten.
- *Stand F5 (4 dec 2026):* de teksten volgen de tabel: `BRONSOORTEN` in de prompt noemt de vijf rangen met wat ze
  dragen (uit `bronmodel.rang.rangtekst`), de omhulsels van de documenttools noemen de rang van het stuk, en de werkplek
  toont de rangnaam als label (R7). De lichte meting op acceptatie volgt na uitrol, op verzoek.
- *Stand F6 (4 dec 2026):* de kennisbank heeft `geldig_vanaf` (door de beoordelaar, leeg = onbekend), en zoeken met een
  peildatum vindt ook een ingetrokken versie die toen gold, met `op_peildatum` op elk stuk (ADR-020 *Stand*).
- *Stand X4c (4 dec 2026):* gebouwd (`agent/peildatum.py`, ADR-020 *Stand*): de peildatum uit de vraag, anders die van
  het werkgebied, gaat door de code op elke tool die tijd kent; een graaftool labelt tekst die op de peildatum niet gold
  (`op_peildatum: nee`, met de weg naar `get_wettekst`), en het antwoord zegt het in een leemte uit code. Een peildatum
  buiten de graaftoestand gaat zoals voorheen naar wetgeving live. Na de eindmeting (§4: in BK-17 las Lex de tekst van toen niet) draagt het label de
  concrete aanroep (`peildatum.lees_toen`: `get_wettekst` met bwb_id, artikel en peildatum), als wetgeving live aanstaat.
- *Meting F4/F5/X4c (4 dec 2026, `2160dab9`):* BK-17, BK-08 en E01 op acceptatie, 509k tokens: `rang_draagt_niet` 0 keer,
  geen extra rondes; X4c gaf in BK-17 het label en de leemte uit code. De vervalregel van ADR-020 is op deze set vervuld.
  **Besloten 4 dec 2026: F4 en F5 blijven, vervalregel bewust niet toegepast** (F4 als vangnet voor de harde regel van
  §3.1, kost niets zolang hij niet afgaat; F5 ±160 tokens in het gecachte voorvoegsel). Zie
  [`metingen/adr020-2026-12-04/`](metingen/adr020-2026-12-04/README.md).
- **X4d. Meer toestanden in de graaf.** Niet in dit plan (KR8): wetgeving live dekt eerdere en latere toestanden al.

### X5. Toolreview volgens *Writing effective tools*

- **X5a.** Alle tools van `centraal` en `centraal_breed` langs de lijst van §4.3: namen en namespace, wat terugkomt,
  beknopt of uitgebreid, paginering, foutmeldingen met een volgende stap. Een tabel met bevindingen, geen code.
- **X5b.** Na elke meetronde van X0: de transcripten laten analyseren door een model (in een Claude Code-sessie, niet
  in Lex), met voorstellen per tool. Een mens kiest.
- **X5c.** Per gekozen verbetering een PR met de meting van rondes en tokens.
- **X5d.** De meting uit ADR-015 *Open*: `defer_loading` met tool search, nu het profiel `centraal` 12,8k tokens aan
  schema's heeft.

*Stand (4 dec 2026):* X5a staat in `toolreview-centraal.md`, met elf voorstellen voor X5c.
De schema's kosten zonder connectors ≈ 10,5k tokens (`centraal`, 29 tools) en ≈ 15,5k (`centraal_breed`, 42), met alle
connectors aan ≈ 25,7k en ≈ 30,8k; elke connector kost ≈ 3–4k. De top drie: `defer_loading` met tool search meten (X5d),
de contractregel en herhaalde parameterteksten één keer in het voorvoegsel (≈ 1,2–4,5k per ronde), en beknopt of
uitgebreid bij de grootste resultaten. Een mens kiest welke doorgaan.

*X5d gemeten (4 dec 2026):* de meetvlag `tools_laden` (#2094, herstel #2095) laadt de tools achter `meer_tools` met een
verwijzing in plaats van met het brede profiel. Op de brede set (B01–B04, één run per vorm op acceptatie) kost een beurt
gewogen ≈ 112k met de verwijzing tegen ≈ 143k met het profiel; zonder de koude schrijfbeurt van het brede voorvoegsel
(≈ 49k, één keer per uur) is het profiel ≈ 97k. Laden kost ≈ 7k per beurt, dus het omslagpunt ligt bij zes à zeven beurten
met `meer_tools` per uur. Geen duidelijke winst: **voorstel 1 (V1) gaat niet door**; de vlag blijft uit. De meting staat in
`metingen/x5d-tools-laden-2026-12-04/` (#2096). De volgende kandidaat is voorstel 2, de contractregel en de herhaalde
parameterteksten één keer in het voorvoegsel.

*X5c, V2 gebouwd (4 dec 2026):* de contractregel (drie vormen, 11 keer in `centraal`, 21 in `centraal_breed`) en de
uitleg van `artikel`/`nummer` staan één keer in `SYSTEM_PROMPT`, die van `vraag` in de systeemtekst van de centrale
agent; de schema's houden een voorbeeld. Statisch ≈ −0,66k tokens per ronde in `centraal` kaal en −1,15k met alle
connectors, −1,48k en −1,96k in `centraal_breed`: lager dan de schatting, want `bwb_id`, `offset`, `limit` en `inhoud`
bleven. Op acceptatie (E09 met Awb 4:112, B01, B04; 408k) exact −550 tokens in het voorvoegsel van `centraal` en
−1.422 in `centraal_breed`, geen fout in 19 aanroepen, B01 en B04 elk een ronde minder: **V2 blijft**. Zie
`metingen/x5c-v2-contractregel-2026-12-04/`.

*X5c, de overige voorstellen (4 dec 2026):* V3 gaat niet door: tegen de graaf op acceptatie gaf geen aanroep meer dan
≈ 2,7k tokens, want elke contracttool begrenst zich op de begroting van 8.000 tekens en pagineert. Gebouwd, in een stapel
(#2115 → #2122 → #2124 → #2128): V4 (een volgende stap bij een onbekend nummer en een Lucene-fout), V10 (uitleg bij
`limit` en bij de velden van `toon_bepaling` en `lees_skill`), V7 (`semantic_search` met de plek, het BWB-id en de
citeertitel), V9 (`list_regelingen` met `naam`, standaard 25: 7.997 → 3.213 tekens), V6 (`taakagent` alleen met een
werkgebied: −0,58k tokens per ronde zonder) en V8 (de antwoordregels van de connectors één keer in BRONNEN IN DEZE BEURT:
≈ −0,65k met alle connectors). Statisch per ronde in `centraal`: zonder werkgebied −1.244 tekens, met alle connectors
−3.162, met werkgebied kaal +481. Met Lex op acceptatie na de uitrol (bundel #2137, E03, E09, B01–B04, 682k tokens): 0
fouten in 22 aanroepen, B01 en B04 gelijk aan V2 (4 rondes, 94k en 81k), E09 7 tegen 9 rondes; het voorvoegsel van
`centraal_breed` −1,0k, van `centraal` −0,16k (saldo met X2b en ADR-020 in dezelfde bundel). `list_regelingen` met `naam`
in vijf van de zes beurten, elke keer 4 rijen. Geen voorstel gaat terug. V5 gaat mee met X2b, V11 alleen als X5b het vraagt.
Zie `metingen/x5c-overig-2026-12-04/`.

**Vervalt als:** de review niets vindt dat rondes of tokens raakt. *Tokens:* de analyse ±0,5M per ronde, buiten Lex.

### X6. Citeren: de dragende passage

Niet nieuw: PR B van `plan-centrale-agent-na-a6.md` (de woordtoets wijst aan, de lezer beslist). Dit plan voegt alleen
de maat toe: citation recall en precision met de beoordelaar van X0c, op de ketenset en de bestaande sets. *X0c vervalt
(4 dec 2026), dus die maat ook:* X6 meet alleen wat zonder oordeel te tellen is (het citaat is letterlijk de brontekst, het
id bestaat, de bron hoort bij het pad van X3a), en de lezer beoordeelt de rest. De
vergelijking met *search result*-blokken uit ADR-019 bijlage A §7 blijft een optie, niet in de volgorde.

*Stand X6 (4 dec 2026):* PR B stond al op master (`143352fe`). De maat is gebouwd: `eval/citeermaat.py`, zonder model.
Ze toetst:
- letterlijk tegen de brontekst van de vindplaats, en apart of het citaat uit gelezen tekst komt;
- of elk id bestaat;
- of een bron gelezen is of op het pad ligt.

Het pad is de eigen variant: gelezen, of bereikt langs een verbinding. Het pad van X3a telt de bronnen van het antwoord
als gebruikt, en is daarom geen onafhankelijke toets.

Op zes opnames (31 beurten, 156 citaten, 0 tokens):
- letterlijk 81/81 en id bestaat 231/231;
- één citaat kwam uit een zoektreffer in plaats van uit gelezen tekst;
- vier bronnen lagen buiten het pad (BK-11: alleen gevonden, nooit gelezen).

Open: de lezer op de gerichte set met het model (onder 100k, met akkoord), en filters in de bronketenopname (71 van de
140 citaten daar niet te toetsen). Zie `metingen/x6-citeermaat-2026-12-04/`.

*In de eindmeting* ([`metingen/bronketen-2026-12-04-eindmeting/`](metingen/bronketen-2026-12-04-eindmeting/README.md), zonder `--graaf`): id bestaat 34/34 (nulmeting op
dezelfde tien 36/36); bron gelezen of op het pad 25/63 tegen 26/75. De opname draagt geen toolresultaten, dus dat is een
ondergrens, en *letterlijk* is niet getoetst.

### X7. Context en geheugen

- **X7a. Meten of Lex in een werkgebied hetzelfde opnieuw zoekt**, over gesprekken heen (uit de `tool_execution`-events).
  *Tokens:* 0.
- **X7b. Alleen als dat zo is:** een zoekspoor per deelvraag in de api (wat gezocht, wat gevonden, wat uitgesloten en
  waarom), zichtbaar in het paneel van de bronselectie, en in de werkgebiedcontext als korte regel. Een artefact met
  audit, geen vrij geheugen van het model. *Tokens:* een paar honderd per beurt in een werkgebied.

*X7a gemeten (4 dec 2026), X7b vervalt.* Acceptatie heeft geen werkgebied en de testaccounts geen gesprek in een
werkgebied: er is niets om op te meten. Het event bewaart de zoekterm van de graafzoektools niet, dus alleen het lezen is
te vergelijken. Als ijkpunt de 104 losse gesprekken van het analistaccount: 15% van de vergelijkbare aanroepen komt in een
ander gesprek terug, en dat is vrijwel alleen een bepaling opnieuw lezen op een herhaalde meetvraag (3 zoekaanroepen).
Het dossier met de bronselectie per deelvraag gaat al elke beurt mee. Opnieuw meten kan met `eval/zoekherhaling.py` als
er werk in werkgebieden is; zie `metingen/zoekherhaling-2026-12-04/`.

### X8. Een onderzoeksprofiel voor brede vragen

**Alleen als X0b laat zien** dat één agent een brede ketenvraag niet rondkrijgt binnen zijn rondes.

- **X8a.** Een regel in de instructie van `centraal` voor de inspanning: een vraag over één bepaling of één schakel doet
  hij zelf; een keten over drie of meer lagen mag hij verdelen, per laag een kind (wet, rechtspraak en wetsgeschiedenis,
  beleid), elk met een eigen budget (punt 7 na A6, `budget` per profiel).
- **X8b.** Een profiel `onderzoek` met de omgevingstool (X2b) en een rapport dat per schakel de bron en de verbinding
  noemt, zodat X3a het pad kan tekenen.
  *Meten:* de brede vragen uit X0b, één agent tegen het profiel: volledig pad, citaten, tokens. *Vervalt als* de winst
  de kosten niet draagt (KR7). *Tokens:* naar Anthropic en onze eigen meting 3–15× een gewone beurt; kinderen nu 200–300k.

*Stand (4 dec 2026): vervalt, niet gebouwd.* De vervalregel vraagt een brede keten die één agent niet rondkrijgt binnen
zijn rondes. In de eindmeting ([`metingen/bronketen-2026-12-04-eindmeting/`](metingen/bronketen-2026-12-04-eindmeting/README.md)) haalde geen van de vier ketens over drie
lagen de rondegrens: BK-06 9 rondes en volledig, BK-10 3 en volledig, BK-07 8 en BK-17 7, beide onderbroken op de keuze
van de bron (een andere uitspraak dan de oudste, de tekst op de peildatum niet gelezen). Dat lost een onderzoeksprofiel
met meer budget niet op; het zou 3–15× kosten voor dezelfde keuzes. Opnieuw bekijken als een meting een brede keten op
de beurtlimiet of het subagentplafond laat eindigen.

### X9. Embeddings, contextzinnen en reranken

Niet in dit plan: de beslisregel van 5g geldt. Eén aanvulling: komt 5c terug, dan zoekt het eerst binnen de omgeving
van het anker (X2c), en een contextzin is *navigatie* (§3.1).

### X10. MCP

De omgevingstool en de *noemt*-verbindingen voor de kennisbank op `graph-qa-mcp`, zodat een externe agent (Lex Bench,
Claude Code) dezelfde weg heeft als Lex. Privé- en werkgebieddocumenten niet. *Tokens:* 0.

*Stand X10 (4 dec 2026):* gebouwd, PR #2132 (op X2b). `omgeving` staat vanzelf op `graph-qa-mcp` (de server biedt
`toegestane_tools(None, …)` aan, met het contract als `outputSchema`). `dispatch_mcp` geeft alleen die tool een
documentpoort zonder gesprek, met de actor uit de serverconfiguratie (`ANNOTATIE_READ_USER_ID`): de soort `kennisbank`
(de passages in de geldende stukken die een bepaling noemen, scope `platform`) werkt als de straat de documenten
aanbiedt, de soort `documenten` niet (geen gesprek, dus geen bijlagen), en de documenttools zelf biedt de server
niet aan. De andere richting (de bepalingen die een passage noemt) reist mee in de resultaten van de documenttools; die
blijven van Lex. `tests/mcp_server/test_mcp_server.py`.

### Wat verder bij een toptoepassing hoort

Meestal al aanwezig; hier alleen wat dit plan raakt:

- **Regressie zonder model in de poort.** De ketenset zonder model (X0b) en de herkenning (X1a) als kruistest, zodat
  een wijziging aan de importer of het bronmodel die een schakel breekt, rood wordt.
  *Gebouwd (4 dec 2026):* `tools/graph-qa/tests/evals/test_bronketen_kruis.py`. De importer zet zijn eigen
  XML-fixtures om in RDF (zonder HTTP), rdflib voert de echte queries uit, en `eval.bronketen` legt acht schakels van
  vijf ketens (berust op, verwijst naar in en uit, werkt uit, gewijzigd door); daarnaast koppelt X1a 34 verwijzingen uit
  de fixtures aan dezelfde bronnode als de importer. Zonder netwerk, in `kruistests.sh` (hij leest buiten graph-qa) en in
  de snelle poort, ook bij een wijziging aan alleen de importer. Een mutatie van de verwijzingspredicaten in de importer
  of van de vindplaats in X1a maakt hem rood.
- **Zicht in productie.** Per beurt het aantal schakels, leemtes en de rang van de bronnen als logveld, en een paneel in
  Grafana (`docs/observability.md`).
  *Gebouwd (4 dec 2026):* het veld `keten` op `beurt_meting` en het `meting`-event (`tools/graph-qa/agent/ketenmeting.py`):
  schakels en leemtes uit de `tool_execution`-events (per verbinding uit §3.3; een connectortool alleen met een doel; nog
  zonder *noemt*, want het event draagt het argument `bepaling` niet), leemteblokken van het antwoord, en per rang het
  aantal bronnen in de antwoordblokken, uit het veld `rang` dat ADR-020 F2 op de blokken zet (geen eigen tabel; vóór F2
  blijft het leeg). Het paneel *Ketens per beurtsoort* staat in `deploy/azure/grafana/dashboard-keten.json` en komt pas
  op Grafana met de infra-actie `grafana`. Dit is geen pad (X3a): het telt, het tekent niet.
- **Actualiteit.** Na elke import van de graaf de verwijzingen in de kennisbank opnieuw tegen de graaf (X1c); de
  graafwacht dekt de graaf zelf al.
  *Bevestigd (4 dec 2026):* dat doet de api al sinds X1c. Elk document onthoudt de graafstand waartegen het getoetst
  is (`documenten.verwijzingen_graaf`, een hash over de regelingen en hun `toestandUrl`), en de bewaartaak
  (`document_verwijzingen.herken_open` in `documenten_store.lus`) toetst opnieuw als die afwijkt; een herimport van
  dezelfde toestanden door de graafwacht verandert niets. Nieuw is alleen de kruistest op de schakel ertussen
  (`tools/graph-qa/tests/evals/test_x1c_graafstand_kruis.py`): de query van de api op de RDF die de importer echt
  schrijft, vindt elke regeling met citeertitel en toestand, en een nieuwe toestand geeft een andere stand.
- **Prompt injection in documenten.** Blijft getoetst (`golden_documenten.jsonl`, D02); een verwijzing in een document
  wordt nooit een instructie.

---

## 6a. De agentische laag: tools, profielen en afstemming

Een nieuwe verbinding of tool helpt pas als de juiste agent haar krijgt, weet wanneer hij haar gebruikt, en als elk
register dat ervan afhangt meebeweegt. Deze sectie legt per spoor vast wat er in de agentische laag verandert. De
regels van ADR-010 en ADR-016 gelden: routes in code vóór het model, één agentvorm met profielen
(`.claude/lex-agents/<naam>.md`, gegenereerd naar `agent/agentprofielen.py`), en een wijziging aan een instructie of een
toolbeschrijving is een gedragswijziging die een meting vraagt.

### 6a.1 Wat er nu staat, en waar het knelt

| Profiel | Rol | Tools en bronnen nu | Wat knelt voor dit plan |
|---|---|---|---|
| `centraal` | de open laag, elke vraag zonder vaste route | elf graaftools (12,8k tokens), de documenttools achter de vlag `documenten`, vijf connectors via de bronkeuze, `meer_tools` naar `centraal_breed` | geen tool die de omgeving van een bepaling in één keer geeft; `semantic_search`, `geldigheid` en `grondslagen` alleen na `meer_tools`; de kennisbank alleen via de documenttools, en niet vanaf een bepaling |
| `centraal_breed` | dezelfde agent met alle graaftools | 25 graaftools plus de documenttools | breed, en duur per ronde; de weg terug naar de kern bestaat niet |
| `contenttoets` | de toets van content tegen de bron | graaftools; geen documenttools, geen connectors | de kennisbank is nog geen bron (P1 besloten, bouw in T4 van plan contenttoets-bronnen) |
| `bepalingen_duiden`, `rechtspraak_lezen`, `wetsgeschiedenis_lezen` | taakprofielen voor subagents, met eigen budget | elk de leesweg van één laag | er is geen taakprofiel voor de beleidslaag (kennisbank en beleidsregel naast elkaar bij een bepaling) |
| `algemeen` | breed profiel voor een subagent zonder taakprofiel | graaftools en alle connectors, 8 rondes, 300k | kinderen lopen tegen de rondegrens aan (punt 7 na A6) |
| `retrieval`, de annotatieketen, de JAS-tools | wetsanalyse: de bepaling vinden en annoteren | alleen wettekst | **blijft zo**: wetsanalyse annoteert alleen wettekst, en de methodes zijn gescheiden (`test_methodes_gescheiden.py`). Documenten en de kennisbank komen hier niet in |
| `annotaties_lezen`, `begrippen_lezen`, `regels_lezen` | de leesroutes op beoordeeld werk | eigen leestools | geen; de omgevingstool kan ze later noemen als soort verbinding |
| bronselectie (`bronnen_vinden`, `bronnen_run`, de deelvragen-agent) | bronnen per deelvraag, in code | alleen de graaf | de kennisbank en de *noemt*-verbindingen spelen geen rol; of ze dat moeten, is een methodevraag (KR11) |

### 6a.2 Per spoor: welk profiel, welke tool, welke instructie

| Spoor | Profiel | Wat verandert | Meting (licht regime) |
|---|---|---|---|
| X1b | `centraal`, `centraal_breed`, `contenttoets` (na T4), het nieuwe beleidsprofiel | `zoek_in_document` en `lees_document` geven per treffer de genoemde bepalingen; de toolbeschrijving zegt dat en dat *noemt* geen *werkt uit* is | de ketens wet → document uit X0b; het verzoek zonder documenten byte-gelijk |
| X1c | idem | het resultaat draagt het signaal *vervallen*, met een zin in `REDEN_ZIN` voor het denkproces; het sjabloon zet het als leemte | de ketenvraag met een vervallen artikel |
| X2a | geen profiel: code vóór de modelronde | het anker als regel in de beurtcontext (ná de historie, ADR-015); de instructie van `centraal` krijgt één zin: begin bij het anker als dat er staat | ketenset en golden set centraal: anker, rondes, tokens; het voorvoegsel blijft gelijk |
| X2b | `centraal` (kern of breed: KR10), `algemeen`, de taakprofielen | de tool *omgeving*; in de instructie de volgorde: eerst de omgeving van het anker, dan pas zoeken | ketenset: recall per schakel, rondes, tokens; en de prijs van het schema in elke ronde |
| X2c (vervalt) | idem | de documentzoektool kan beperken tot passages die het anker noemen | de verdringingsvragen van 5g: geen anker, dus geen effect (zie *Stand X2c*) |
| X3a | geen profiel: code uit de trace | het pad in het denkproces en de graaf-tab | browsertest |
| X3b | `centraal`, alleen bij een ketenvraag | denkstappen aan, als het platform en het model dat bieden | ketenset met en zonder |
| X4b, X4c | elk profiel dat bronnen naast de wet leest | rang en geldigheid op elk resultaat; de regel BRONSOORTEN in de identiteit (`prompts.py`) verwijst naar de rang in plaats van hem te beschrijven | de golden sets ongewijzigd; een test per rang |
| X5 | alle profielen | per tool de bevindingen van de review: beschrijving, beknopt of uitgebreid, foutmelding met volgende stap | rondes en tokens per beurt |
| X6 | `centraal`, de taakprofielen | PR B na A6 | citation recall en precision (X0c) |
| X7b | — (vervallen na X7a, 4 dec 2026) | — | X7a |
| X8 | nieuw `onderzoek`, en `beleid_lezen` (KR11) | taakprofielen met eigen budget; de regel voor de inspanning in de instructie van `centraal` | de brede vragen uit X0b, één agent tegen verdeeld |
| X10 | de MCP-server | dezelfde tools via `anthropic_schemas`, zonder privédocumenten | `test_toolverdeling.py` en de MCP-test |

### 6a.3 Wat elke nieuwe tool of verbinding langs moet

Een tool landt pas als hij overal klopt. De registers bestaan al en bewaken zichzelf; dit plan voegt er geen toe. Per
nieuwe tool of veld:

1. **Profiel**: de tool staat in het profiel dat haar gebruikt (`.claude/lex-agents/`), het generatiescript draait, en het
   bronpakket verandert mee (`genereer_agentprofielen.py`, `bronpakket.json`).
2. **Toewijzing en uitleg**: `tests/centrale_agent/test_toolverdeling.py` (toegewezen, de beschrijving zegt wat terugkomt) en
   een controle in `eval/retrieval_smoke.py` tegen de echte graaf.
3. **Toegang**: elke nieuwe api-route die graph-qa aanroept staat in `api/app/agent_toegang.TOEGESTAAN` en is begrensd.
4. **Vlag en bronkeuze**: wat achter een proefvlag staat, gaat via `toegestane_tools`; een connector via de bronkeuze
   (`agent/bronkeuze.py`), zodat een uitgeschakelde bron nooit wordt aangeboden en een aanroep `connector_uit` geeft.
5. **Bronmodel en sjablonen**: een nieuw brontype of veld (rang, geldigheid, *noemt*) staat in `packages/bronmodel`, met de
   spiegel in de werkplek (`frontend/lib/antwoord.ts`) en de drift-test; het sjabloon weigert wat de rang niet draagt.
6. **Brongetrouwheid**: de nieuwe bronsoort gaat door dezelfde grounding en `id_herkomst`, of ze komt er niet in.
7. **Methodegrens**: de catalogus zegt of de tool van wetsanalyse is of neutraal (`catalogus.VAN_WETSANALYSE`,
   `tests/methode/test_methodegrenzen.py`); documenten en de kennisbank zijn neutraal en nooit een invoer van de
   annotatieketen.
8. **Context en cache**: elke tool in een profiel staat in het voorvoegsel van elke ronde. De meting noemt de prijs van
   het schema; een tool die zelden nodig is, hoort achter `meer_tools` of in een taakprofiel (ADR-015, ADR-016 A1).
9. **De contextweergave**: een nieuw blok in de beurtcontext (het anker, het zoekspoor) krijgt een categorie in
   `agent/contextdelen.py`, zodat `/context` het laat zien.
10. **De snelle poort**: een nieuwe registertest staat in de lijst van zijn onderdeel in `scripts/snelle_poort.sh`.

### 6a.4 Afstemming tussen de agents

- **Eén taakverdeling, in code.** De ankerstap (X2a) draait na de routes van ADR-010 en vóór de centrale agent; een
  vaste route die het anker al gebruikt (de bepalingsworkflow, `bron_lezen`) blijft voorgaan. Er komt geen tweede
  herkenning naast `buiten_graaf` en `references.py`: X1a en X2a gebruiken dezelfde.
- **Subagents krijgen het anker mee.** De opdracht van een subagent (ADR-016 A3) noemt het onderwerp al als id; de
  omgevingstool maakt dat een beginpunt. Het rapport (A4) noemt per schakel de bron en de verbinding, zodat X3a ook het
  pad van een kind kan tekenen.
- **De regisseur en de bronselectie blijven code.** Werk per deelvraag gaat met `regie_plan` (ADR-012), niet met
  subagents; de omgevingstool is daar een bron van kandidaten, geen nieuwe weg.
- **De contenttoets volgt het plan contenttoets-bronnen.** T4 geeft het profiel de kennisbank; X1 voegt alleen het
  *noemt*-veld toe aan wat die tools al teruggeven. Dezelfde normhiërarchie, hetzelfde label *volgens beleid*.
- **Wetsanalyse blijft zuiver.** De annotatieketen, `retrieval` en de JAS-tools krijgen geen documenttools, geen
  kennisbank en geen omgevingstool met documentpassages.
- **Instructies zijn één bron.** Wat het model over de kennislagen moet weten (rang, peildatum, *noemt* tegenover *werkt
  uit*), staat één keer: in de identiteit (`prompts.py`) of in de toolbeschrijving, niet in elk profiel opnieuw. Een
  profiel noemt alleen zijn eigen leesweg.
- **De werkplaats** (ADR-016 deel B): een nieuw profiel (`onderzoek`, `beleid_lezen`) kan als concept op acceptatie
  beproefd worden voor het in het image komt, met dezelfde meting.

## 7. Volgorde en afhankelijkheden

| Stap | Hangt af van | Kan tegelijk met |
|---|---|---|
| X0a, X0b zonder model | — | X1a, X4a, X5a |
| X1a herkennen | — | X0, X4a, X5a |
| X4a inventaris | — | alles |
| X5a toolreview | — | alles |
| X0b met Lex (nulmeting) | X0b-set | — |
| X0c beoordelaar | X0b-set, menselijke labels | X1b |
| X1b, X1c | X1a | X4b |
| X2a ankerstap | X1a (de herkenning), X0b nulmeting | X4b |
| X4b rang en geldigheid (ADR) | X4a | X1b |
| X2b omgevingstool (gebouwd) | X1b, X4b | X5c |
| X3a pad | X2b (de verbindingen hebben een soort) | X4c |
| X4c peildatum overal | X4b | X3a |
| X6 | PR B na A6, X0c | — |
| X7 | X0b met Lex (de events) | — |
| ~~X3b denkstappen~~ (vervalt) | X3a, X0b | X8 |
| ~~X8~~ (vervalt) | X2b, X0b laat een tekort zien | X3b |
| X1d, X1e | X1b; T3/T4 van plan contenttoets-bronnen | — |
| X10 (gebouwd) | X2b | — |
| Agentische laag (§6a) | elk spoor dat een tool of veld toevoegt | — |

**Eerste bundel (besloten, KR1):** X0a, X0b zonder model, X1a en X4a. Geen tokens, geen infra, geen gedrag van Lex dat
verandert. Daarna de nulmeting met Lex, en pas dan bouwen.

**Stand (4 dec 2026).** De eerste bundel is gebouwd, met X5a erbij: PR #2088 (X4a), #2089 (X5a), #2090 (X0a, X0b) en
#2091 (X1a), samen in bundel #2092. Wat nu volgt:

- ~~de nulmeting met Lex op de ketenset (X0b met model)~~: gedaan (zie X0): X2 gaat door, X8 wacht op de meting na X2;
- ~~de eindmeting~~: gedaan op `c15a0e95` (zie X0, *Stand na de eindmeting*, en de *Eindbalans* hieronder): X3b en X8
  vervallen;
- ~~X1b en X1c~~: gebouwd en gemeten (zie X1, *Stand X1b en X1c*); *noemt* 4 van 4;
- X4b: het ADR voor rang en geldigheid is aangenomen (ADR-020, R1–R8 besloten op 4 dec 2026); F1–F3 staan op master,
  F4–F6 en X4c staan op master (bundel #2137) en zijn licht gemeten: de toets ging niet af, de vervalregel is op die set
  vervuld, maar F4 en F5 blijven (besloten 4 dec 2026, zie X4, *Meting F4/F5/X4c*);
- ~~de keuze welke voorstellen van de toolreview doorgaan (X5c)~~: V2, V4 en V6–V10 gebouwd en met Lex gemeten, V1 en V3
  niet (zie X5);
- ~~X0c, de beoordelaar~~: vervalt (4 dec 2026, geen menselijke labels); X6 meet zonder modelbeoordelaar (zie X6).
- X2a, de ankerstap: gebouwd en op acceptatie gemeten op E03, E09, BK-09 en BK-19 (zie X2, *Stand X2a*): één ronde minder als het model anders de regeling zoekt (E03, BK-09), anders geen effect (E09, BK-19); de uitloop na het anker is voor X2b. Na de eindmeting: kandidaten bij een omschreven bepaling in een genoemde regeling (zonder model 3 van 5 met het verwachte anker); de meting met Lex volgt gebundeld.
- X2b, de omgevingstool: gebouwd met X10 (MCP) en V5 (de verwijzingstools uit het brede profiel), drie gestapelde PR's
  (zie X2, *Stand X2b*); zonder model staat de beleidsregel 8 van 8 keer bovenaan. Met KR10 herzien in de kern, en in
  de eindmeting gebruikt in vijf van de tien beurten.
- X2c, het ankerfilter in de documentzoektool: vervalt (zie X2, *Stand X2c*). Geen verdringingsvraag van 5g heeft een
  anker, en geen kennisbankstuk noemt een bepaling. Wat het filter zou geven, geven X1b en `omgeving` al.

**Eindbalans (4 dec 2026).** De stand per spoor:

| Spoor | Stand |
|---|---|
| X0 | af: de set, `eval/bronketen.py` en `eval/bronketen_lex.py`, de nulmeting en de eindmeting; X0c vervalt (KR9) |
| X1 | X1a, X1b, X1c gebouwd en zonder model gemeten (*noemt* 4 van 4); X1d niet nodig gebleken; X1e wacht op T3/T4 van plan contenttoets-bronnen |
| X2 | X2a en X2b gebouwd, blijven; X2c vervalt |
| X3 | X3a gebouwd, blijft; X3b vervalt (geen denkstappen in de adapter, ADR-015 *Open*) |
| X4 | X4a inventaris, X4b als ADR-020 F1–F6 gebouwd, X4c gebouwd; X4d niet in dit plan (KR8) |
| X5 | X5a review; V2, V4, V6–V10 gebouwd en gemeten; V1 (X5d) en V3 niet; V5 met X2b |
| X6 | de citeermaat zonder beoordelaar gebouwd; open: de lezer op de gerichte set met het model |
| X7 | X7a gemeten, X7b vervalt |
| X8 | vervalt: geen brede keten raakte haar rondegrens |
| X9 | niet in dit plan (5g) |
| X10 | gebouwd (`omgeving` op `graph-qa-mcp`) |

*Wat beter werd* (eindmeting tegen de nulmeting op dezelfde tien ketens, één run; [`metingen/bronketen-2026-12-04-eindmeting/`](metingen/bronketen-2026-12-04-eindmeting/README.md)):
- de kosten: 263k tegen 323k per beurt (−19%), 7,5 tegen 8,2 rondes, de duurste beurt 386k tegen 606k;
- het begin: `search_wetgeving` in ronde 1 in 2 van de 10 beurten (was 8), en in vier beurten zoekt Lex in ronde 1 al
  binnen de genoemde regeling; BK-10 3 rondes en 84k tegen 5 en 154k;
- de verbindingen: `omgeving` in vijf van de tien beurten; BK-04 volgt de delegatie en is nu volledig;
- de tijd en de rang: de peildatum geeft een label en een leemte uit code (BK-17), de rangtoets ging niet af, en elk id
  in een antwoord bestaat;
- zichtbaar: het pad uit de trace staat in zes van de tien antwoorden.

*Wat niet beter werd:*
- de volledigheid: 4 van 10 paden volledig, als in de nulmeting; schakels 12 tegen 11 van 18;
- het anker bij een omschreven artikel: Lex zoekt nog, en kiest soms een ander artikel (BK-20: art. 21 voor art. 16);
- de vervolgstap: bij een peildatum leest Lex de oude tekst niet (BK-17), wetsgeschiedenis noemt hij zonder te lezen, en
  een specifieke uitspraak vindt hij niet als er nieuwere zijn (BK-07);
- citeren uit de Leidraad: in BK-05 waren negen passages niet te tonen;
- de spreiding: dezelfde keten kost 176k, 663k of 386k (BK-19).

*Kosten van het traject in metingen met Lex:* de nulmeting 6,53M (twintig beurten parallel), de metingen van X2a (1,63M),
X2b (0,59M), X5c (0,41M en 0,68M) en ADR-020 (0,51M), de eindmeting 2,63M (tien beurten na elkaar) en de hermeting
1,44M (zes beurten) en hermeting 2 1,46M (vier beurten): samen ≈ 15,9M. De metingen zonder model kostten niets.

*Wat een volgende ronde nodig heeft:* een v2 van de set (zie X0) en drie of meer runs per keten, want één run zegt per
keten weinig. Inhoudelijk ligt de winst nu in de vervolgstap na het anker: de tekst op de peildatum lezen, een omschreven
artikel kiezen, en een specifieke uitspraak met de filters van de connector zoeken. Dat zijn kandidaten voor X5b (de
transcripten van deze meting) en geen nieuwe tool.

*Hermeting na de vijf verbeterpunten (4 dec 2026, `c20a752f`, bundel #2152;* [`metingen/bronketen-2026-12-04-hermeting/`](metingen/bronketen-2026-12-04-hermeting/README.md)*):* zes ketens
(BK-05, -07, -10, -17, -19, -20) opnieuw, één per verbeterpunt. Over die zes, nul → eind → her: anker als eerste doel
1 → 2 → 3, schakels 6 → 6 → 7 van 12, rondes 8,7 → 7,5 → 6,8 en tokens 329k → 245k → 237k per beurt. Per verbeterpunt:
- de toolfouten (#2151): opgelost; BK-19 had 0 fouten en is voor het eerst volledig (de leemte genoemd);
- `list_regelingen` na het anker (#2151): BK-07 roept het niet meer aan; BK-10 nog wel, maar die vraag noemt geen
  regeling;
- de kandidaten bij een omschreven artikel (#2149): komen (BK-20 las Awir 20, 21 en 21a en riep op alle drie
  `omgeving` aan), maar art. 16, dat de set verwacht, zat er niet bij;
- de tekst van toen (#2148): niet aangeboden; het label in BK-17 had geen `lees_toen`, de vorm als de wetgeving buiten
  de graaf in de beurt niet aanstaat, en ook Kamerstukken en Staatsblad deden niet mee. De vervolgvraag is de bronstand
  van die beurt (bronkeuze of straat);
- de Leidraad citeerbaar (#2150): niet geraakt; in BK-05 las Lex de Leidraad deze keer niet.

*Hermeting 2 op set v2 (5 dec 2026, `ff004040`, bundel #2158 met ronde 3;* [`metingen/bronketen-2026-12-05-hermeting2/`](metingen/bronketen-2026-12-05-hermeting2/README.md)*):* BK-05, BK-17, BK-07
en BK-10; BK-20 en BK-19 niet, want het plafond van 1,5M was na vier beurten op (1,46M, waarvan 154k een subagent in
BK-10). Per fix:
- de wetgeving buiten de graaf in de beurt: werkt; in BK-17 deed `wetgeving_live` mee, las Lex drie keer `get_wettekst`
  en is *geldt_op* voor het eerst bereikt; *wetsgeschiedenis* ging nu mis (een ander dossier gelezen, kst-30322);
- de beleidsregel bij het anker lezen: werkt; BK-05 las de Leidraad (vier keer `get_bepaling`) en is weer volledig;
- weigeringen en rondes: geen winst; BK-07 had nog een sjabloonweigering en een toolfout, 12 rondes, en noemde alleen
  conclusies van het Parket (op v2 gemist); BK-10 startte een subagent voor de subdivisies van de Leidraad.

Over deze vier ketens, op v2 (nul → eind → her → her 2): schakels 6/8 in alle vier, volledig 3 → 2 → 2 → 2, anker
1 → 2 → 3 → 3, tokens 348k → 200k → 228k → 325k per beurt. De fixes laten Lex lezen wat hij eerder oversloeg, en dat
kost rondes; de volledigheid schuift tussen schakels, binnen de spreiding van één run.

*Na de hermeting (4 dec 2026): het beleid bij het anker.* In BK-05 las Lex art. 25 Iw en schreef dat de Leidraad
"apart kan worden opgezocht", zonder haar te lezen. Generiek opgelost, zonder promptregel: bij een geankerde bepaling
zet de ankerstap de gepubliceerde beleidsregels die ernaar verwijzen in een eigen groep, met de leestool en haar
argumenten (`anker.beleid`, `omgeving.lezen_van`); `omgeving` zet de soort `beleidsregels` bovenaan en elke rij draagt
`lezen`. Schrijft het antwoord toch dat een bron apart op te zoeken is terwijl de beurt haar leesaanroep al had, dan is
dat een bewering voor de correctieronde (`agent/uitstel.py`). Tests zonder model; de meting met Lex volgt gebundeld.

## 7a. Kosten in tokens, samengevat

| Spoor | Bij het verwerken | Per beurt | Meting |
|---|---|---|---|
| X0 | — | — | ±6,5M per run van de twintig ketens (gemeten 4 dec: 326k per beurt; de schatting was 2–3M); de eindmeting op tien ketens 2,63M (263k per beurt); beoordelaar vervalt |
| X1 | 0 (geen model) | + een paar honderd per treffer; minder rondes verwacht | binnen X0 |
| X2 | — | 0 voor de ankerstap; verwacht −1 ronde bij een genoemde bepaling | binnen X0 |
| X3a | — | 0 | browsertest |
| X3b | — | vervalt (niet gemeten) | — |
| X4 | 0 | klein | binnen X0 |
| X5 | — | doel: minder | analyse ±0,5M buiten Lex |
| X7 | — | een paar honderd in een werkgebied | 0 (events) |
| X8 | — | vervalt | — |
| X10 | — | 0 | — |

## 7b. Grenzen

- **Brongetrouwheid.** Elk citaat letterlijk uit een opgehaalde bron; elke verbinding herleidbaar naar wie of wat haar
  legde; *noemt* is code, *werkt uit* is een mens. Een samenvatting of contextzin is nooit een bron. De AI stelt voor,
  de mens beslist.
- **Normhiërarchie.** Tegen de norm wint niets; een lagere rang onderbouwt nooit een hogere.
- **Privacy.** Privé- en werkgebieddocumenten komen niet in de graaf; de herkenning slaat alleen verwijzingen op, geen
  inhoud buiten de chunk.
- **Publieke repo.** Geen werk van derden (geen BRM-readers, geen boek), geen omgevingsgegevens, fictieve
  kennisbankstukken, openbare stukken via bron-URL en `sha256`.
- **Kosten.** Elke stap noemt zijn verwachting; een duurdere stap moet in de meting laten zien wat hij oplevert.
- **De graaf blijft reproduceerbaar uit overheid.nl** (P8, optie C niet). Wat de api projecteert, zet hij zelf terug.

---

## 8. Keuzes

Bij elke keuze het voorstel en het alternatief met zijn gevolg. Alle elf zijn besloten door de gebruiker op 4 december
2026, telkens het voorstel.

### KR1. Welk spoor eerst?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: X0 en X1a samen, in één bundel**, met X4a en X5a ernaast. Gevolg: geen tokens en geen gedrag dat
  verandert; daarna weten we waar ketens breken, en X1a levert meteen iets bruikbaars (welke documenten naar welke
  bepaling wijzen).
- **Alternatief: alleen X0.** Gevolg: zuiverder volgens *meten, dan bouwen*, maar de nulmeting van de ketens wet →
  document kan dan alleen tonen dat ze ontbreken, wat we al weten.
- **Alternatief: X2 (de ankerstap) eerst.** Gevolg: het meeste effect op elke vraag, maar zonder ketenset is de winst
  niet te zien.

### KR2. Waar staan de herkende verwijzingen?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: herkennen voor alle scopes, opslaan in Postgres bij de chunk; in de graaf alleen voor de kennisbank, en
  pas na de meting van X1b (X1d).** Gevolg: past bij ADR-019 D3 (privédocumenten niet in GraphDB) en bij P8 (optie D na
  een meting).
- **Alternatief: alles in de graaf.** Gevolg: één zoekweg, maar privétekst-afgeleide gegevens in een graaf zonder eigen
  beveiliging. Niet verenigbaar met ADR-019.
- **Alternatief: alleen de kennisbank.** Gevolg: minder werk, maar het vervallen-signaal en de keten wet → eigen
  document vallen weg voor de jurist die zelf een stuk uploadt.

### KR3. Wie legt *werkt uit*?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: alleen een mens; Lex stelt voor vanuit *noemt*.** Gevolg: geen schijnzekerheid; *werkt uit* groeit
  langzaam, met de opname in de kennisbank.
- **Alternatief: Lex legt het zelf, als voorstel dat zichtbaar is maar niet beoordeeld.** Gevolg: sneller een dichte
  graaf, maar een modeloordeel tussen de bronverbindingen; dat vraagt een eigen status en een eigen opmaak overal.

### KR4. Wat doet Lex bij een verwijzing naar een vervallen artikel?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: melden, niet weigeren.** Het toolresultaat en het antwoord zeggen het als leemte; de beheerder ziet het
  per stuk. Gevolg: de passage blijft bruikbaar als context; de jurist weet dat ze verouderd kan zijn.
- **Alternatief: niet citeren.** Gevolg: veiliger, maar beleid dat op een vernummerd artikel steunt, verdwijnt uit beeld
  terwijl het nog geldt.
- **Alternatief: alleen bij de beheerder.** Gevolg: geen ruis in het antwoord, maar de jurist ziet het niet.

### KR5. Ankeren: in code of door het model?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: in code (X2a), uitbreiden door het model met één omgevingstool (X2b).** Gevolg: zelfde vraag, zelfde
  anker, zonder tokens; het model houdt de vrijheid om verder te zoeken.
- **Alternatief: een planner als aparte modelstap.** Gevolg: flexibeler bij vage vragen, maar een extra ronde per
  beurt en een nieuw voorvoegsel.
- **Alternatief: alleen een regel in de instructie.** Gevolg: goedkoopst te bouwen, maar het model kiest het anker nog
  steeds zelf en dat is wat we willen verbeteren.

### KR6. Denkstappen van het model

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: alleen meten (X3b), op de ketenset; aan voor ketenvragen als het volledige pad duidelijk beter wordt.**
  Gevolg: kosten alleen waar ze iets opleveren; het venster van ADR-015 moet eerst een veilige vorm krijgen.
- **Alternatief: overal aan.** Gevolg: hogere kosten op elke vraag, en de krimp van het venster breekt (ADR-015).
- **Alternatief: niet.** Gevolg: geen kosten; het zichtbare pad (X3a) blijft wel.

### KR7. Multi-agent onderzoek

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: pas na X2b en alleen als X0b een tekort laat zien (X8).** Gevolg: geen 3–15× kosten zonder bewijs.
- **Alternatief: nu een onderzoeksprofiel.** Gevolg: sneller ervaring, maar zonder ketenset geen maat voor de winst.
- **Alternatief: niet.** Gevolg: brede vragen blijven bij één agent met `meer_tools`.

### KR8. Meer toestanden in de graaf?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: nee; een peildatum buiten de graaftoestand gaat naar wetgeving live (bestaat).** Gevolg: de graaf blijft
  klein en reproduceerbaar.
- **Alternatief: historische toestanden importeren.** Gevolg: tijdreizen met alle graaftools en de verbindingen, maar
  een graaf die per toestand groeit (het geheugen van GraphDB is nu de grens), en een importer en queries die met
  toestanden moeten rekenen.

### KR9. De modelbeoordelaar

**Besloten (4 dec 2026): het voorstel**, maar **vervallen** op 4 dec 2026: de eigenaar maakt de ±50 menselijke labels
niet, dus er komt geen gekalibreerde beoordelaar en geen modelbeoordelaar zonder kalibratie. X6 en X8 meten zonder.

- **Voorstel: alleen voor "draagt het citaat de bewering", gekalibreerd op ±50 menselijke labels; in gebruik vanaf een
  overeenstemming die de gebruiker vaststelt (voorstel: Cohens kappa ≥ 0,7); nooit een poort.** Gevolg: citaatkwaliteit
  schaalbaar te meten, met een eerlijk getal over hoe betrouwbaar dat is.
- **Alternatief: alleen menselijke beoordeling.** Gevolg: betrouwbaar, maar traag; X6 en X8 zijn dan nauwelijks te
  meten.
- **Alternatief: een beoordelaar zonder kalibratie.** Gevolg: snel, maar een getal zonder grond; dat is schijnzekerheid.

### KR10. De omgevingstool: in de kern of achter `meer_tools`?

**Besloten (4 dec 2026): het voorstel. Herzien (4 dec 2026, besluit gebruiker): in de kern**, in de plaats van
`get_context` en `follow_verwijzingen`. Reden: in de meting met Lex na X2b
([`metingen/bronketen-2026-12-04-x2b-met-lex/`](metingen/bronketen-2026-12-04-x2b-met-lex/README.md)) riep Lex
`meer_tools` niet aan, en dus de omgeving niet. De omgeving legt dezelfde verbindingen als de twee tools die eruit gaan
(soorten `plaats`, `verwijst_naar`, `verwezen_door`), dus het voorvoegsel wordt niet groter (kern −142 tekens, breed
−2.428); de twee blijven voor de profielen van wetsanalyse. PR #2145.

- **Voorstel: eerst achter `meer_tools` (in `centraal_breed`) en in de taakprofielen; naar de kern als de ketenset laat
  zien dat ze vaker nodig is dan een extra ronde kost.** Gevolg: het voorvoegsel van elke gewone vraag blijft 12,8k; de
  regel uit ADR-016 A1 (gekozen op gebruik) blijft gelden.
- **Alternatief: meteen in de kern.** Gevolg: geen extra ronde bij een ketenvraag, maar het schema kost in elke ronde
  van elke vraag, en een tool in de kern vervangt dan liefst een of twee die ze overbodig maakt (X5).

### KR11. Een taakprofiel voor de beleidslaag, en de kennisbank in de bronselectie?

**Besloten (4 dec 2026): het voorstel.**

- **Voorstel: een taakprofiel `beleid_lezen` (de beleidsregel uit de graaf en de kennisbankstukken bij een bepaling,
  naast elkaar, met de rang en de geldigheid), alleen als X8 het nodig maakt. De bronselectie per deelvraag blijft bij de
  graaf; een kennisbankstuk kan er hoogstens als context bij staan, en dat is een methodevraag voor de jurist.**
  Gevolg: de methode (bronselectie = bepalingen) blijft zuiver; beleid komt in het gesprek, niet in de selectie.
- **Alternatief: de kennisbank als bron in de bronselectie, met de rol *context*.** Gevolg: een vollediger dossier,
  maar een bronselectie die geen bepalingen meer is, en de methode-skill moet mee (een meting, ADR-010).
- **Alternatief: geen eigen profiel.** Gevolg: `algemeen` doet het werk, met zijn bekende rondegrens.

---

## 9. Publicaties van Anthropic

Opgezocht en geopend op 4 december 2026. Oudere adressen op anthropic.com/news en docs.claude.com sturen nu door naar
claude.com/blog en platform.claude.com; hieronder staat het adres waar je uitkomt. De samenvattingen zijn in eigen
woorden.

| Publicatie | Datum | Adres | Gebruikt in |
|---|---|---|---|
| Introducing Contextual Retrieval | sept 2024 | https://www.anthropic.com/news/contextual-retrieval | §4.1 |
| Building agents with the Claude Agent SDK | sept 2025 | https://claude.com/blog/building-agents-with-the-claude-agent-sdk | §4.2 |
| Writing effective tools for agents — with agents | sept 2025 | https://www.anthropic.com/engineering/writing-tools-for-agents | §4.3, X2b, X5 |
| Effective context engineering for AI agents | sept 2025 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | §4.2, §4.4, X7 |
| Introducing Citations on the Anthropic API | jan 2025 | https://claude.com/blog/introducing-citations-api | §4.5 |
| Citations (documentatie) | — | https://platform.claude.com/docs/en/build-with-claude/citations | §4.5 |
| Search results (documentatie) | — | https://platform.claude.com/docs/en/build-with-claude/search-results | §4.5, X6 |
| Managing context on the Claude Developer Platform (memory tool en context editing) | sept 2025 | https://claude.com/blog/context-management | §4.6 |
| Memory tool (documentatie) | — | https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool | §4.6 |
| Building effective agents | dec 2024 | https://www.anthropic.com/engineering/building-effective-agents | §4.7 |
| Demystifying evals for AI agents | jan 2026 | https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents | §4.7, X0 |
| Define success criteria en build evaluations (documentatie) | — | https://platform.claude.com/docs/en/test-and-evaluate/define-success | §4.7, X0c |
| How we built our multi-agent research system | juni 2025 | https://www.anthropic.com/engineering/multi-agent-research-system | §4.7, §4.8, X8 |
| Introducing the Model Context Protocol | nov 2024 | https://www.anthropic.com/news/model-context-protocol | §4.9 |
| Model Context Protocol, specificatie | — | https://modelcontextprotocol.io/specification/latest | §4.9 |
| Code execution with MCP: building more efficient agents | nov 2025 | https://www.anthropic.com/engineering/code-execution-with-mcp | §4.9 |
| Extended thinking (documentatie, met interleaved en adaptive thinking) | — | https://platform.claude.com/docs/en/build-with-claude/extended-thinking | §4.10, X3b |
| The "think" tool | mrt 2025 | https://www.anthropic.com/engineering/claude-think-tool | §4.10 |
| Equipping agents for the real world with Agent Skills | okt 2025 | https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills | §4.11 |
| Prompt caching with Claude | aug 2024 | https://claude.com/blog/prompt-caching | §4.1, ADR-015 |

Twee kanttekeningen uit het opzoeken:

- De onderbouwing dat Claude Code met `grep` en `glob` zoekt in plaats van met een index, staat in *Effective context
  engineering* (just-in-time ophalen, zonder verouderde index), niet in de pagina met best practices van Claude Code.
- Bij denkstappen is een vast denkbudget inmiddels de oude vorm; nieuwere modellen gebruiken *adaptive thinking* met
  een inspanningsniveau, en denken dan vanzelf tussen toolaanroepen door. De notitie bij *The "think" tool* zegt dat
  extended thinking nu meestal de voorkeur heeft. X3b meet dus adaptive thinking, als het model van Lex en het platform
  het bieden.
