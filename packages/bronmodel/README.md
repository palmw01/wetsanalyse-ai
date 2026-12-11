# wetsanalyse-bronmodel

Gedeeld Python-pakket van de [API](../../api/README.md) en [graph-qa](../../tools/graph-qa/README.md):
de canonieke bronboom, snapshot-ID's, teksthashes, lokale tekstankers en het contract van de
antwoordsjablonen. Het staat apart zodat beide
diensten dezelfde bronidentiteit afleiden. Het pakket praat zelf niet met de graaf (de aanroeper geeft
de query-functie mee) en neemt geen modelbeslissingen.

Pakketnaam `wetsanalyse-bronmodel`, import `bronmodel`. Python ≥ 3.11; de runtime-afhankelijkheden zijn `pydantic` en
`pyyaml` (de frontmatter van een skill en een agentprofiel).

## Wat erin zit

| Module | Inhoud |
|---|---|
| `bronmodel` (`__init__.py`) | De bronboom: `bron_query`, `parse_rows`, `bouw_snapshot`, `resolve`, `subtree`. De ankers: `eigenaar`, `valideer_ankers`, `tekst_hash`. Annotatie-eenheden: `annotatie_eenheden`, `gedeelde_bepaling`, `onderdelen_om_te_kiezen`. Fouten: `BronFout`, `BronKeuze`. |
| `bronmodel.antwoord` | Het antwoord als sjabloon, het contract tussen agent, api en werkplek ([ADR-008](../../docs/architectuur/adr-008-antwoordsjablonen.md)). |
| `bronmodel.corpus` | Spans over de tekst van meer bronnodes: `CorpusMap`, `CorpusSegment`, `Span`, `SpanFout`, `SCHEIDING`. |
| `bronmodel.vindplaats` | Van graaf-IRI of jci naar de vindplaats: `vindplaats`, `Vindplaats`. |
| `bronmodel.bwb` | De lezer van de BWB-toestand-XML (parser, modellen, verwijzingen, bronmeting, XSD's; extra `bwb` met lxml), gedeeld door de importer en de connector `wetgeving_live` van graph-qa: dezelfde tekst, hash en jci. `boom` loopt door de artikelen en telt de tekst zoals de importer hem schrijft. |
| `bronmodel.extern` | Vindplaatsen buiten de wettekst (ADR-013): `externe_vindplaats`, `externe_verwijzingen`, `ExterneVindplaats`, `BRONTYPEN`. De werkplek parseert ze niet zelf: hij leest `brontype` en `link` op de bron. |
| `bronmodel.rang` | De normhiërarchie en het tijdsmodel ([ADR-020](../../docs/architectuur/adr-020-rang-en-geldigheid.md)): `Rang` (1–5), `DRAAGT`, `rang()` per brontype (met `bwb:soort` en de scope van een document), `Geldigheid` met `op(peildatum)` en `geldigheid(brontype, rij)`. De enige plek die de rang vastlegt; `BRONTYPEN` blijft de weergavevolgorde. |
| `bronmodel.taal` | Kleine gedeelde lijsten: `RANGTELWOORDEN`, `rangnummers`, `normaliseer_vraag` (de sleutel van een deelvraag) en `BRON_IRI`. De importer en de logredactie houden een eigen kopie; `tests/poort/test_gedeelde_lijsten.py` bewaakt die. |
| `bronmodel.definities` | Het geldingsbereik van een wettelijke definitie: `geldigheid_uit`, `Geldigheid`, `losse_termen`, `term_vindplaats`. |
| `bronmodel.catalogus` | De vorm van de catalogus ([ADR-014](../../docs/architectuur/adr-014-catalogus.md)): `Onderdeel`, `Herkomst`, `Stap`. |
| `bronmodel.methodesectie` | Een methodesectie in een skill lezen: `lees_sectie`. |
| `bronmodel.validatie` | De gedeelde vorm van een validatie ([ADR-016](../../docs/architectuur/adr-016-centrale-agent-en-werkplaats.md) §B2, poort 1): `Bevinding`, `ValidatieFout`, `frontmatter`. |
| `bronmodel.skill` | De validator van een methode-skill: de Agent Skills-specificatie plus de regels van Lex. `toets` geeft alle bevindingen, `valideer` gooit ze; `toets_samen` bewaakt wat uniek is over de skills heen. Een skill is een afbeelding van pad naar tekst, zodat de generator van het methodepakket en de werkplaats dezelfde toets draaien. |
| `bronmodel.werkplaats` | Het register van de soorten in de werkplaats (ADR-016 deel B): `SOORTEN`, `REGISTER`, de hash van een snapshot (`hash_van`), poort 1 per soort (`toets`), wat het register nooit bewaart (`weiger`) en het lege begin (`begin`). De api gebruikt het voor versies; graph-qa voor wat in het image zit. |
| `bronmodel.agentprofiel` | Het agentprofiel (`Agentprofiel`, ADR-016 §A2) uit `<naam>.md` (`uit_markdown`) en zijn grenzen (`Grenzen`, `toets`): een profiel kiest alleen uit wat de aanroeper aanbiedt, en krijgt nooit de tool `subagent`. Graph-qa laadt er zijn profielregister mee (`agent/profielen.py`). |
| `bronmodel.connectors` | De bronconnectors (ADR-013): één `ConnectorBeschrijving` per connector (`CONNECTORS`, `NAMEN`), de enige bron waaruit api en graph-qa hun register, toollaag en routering afleiden. |
| `bronmodel.kennisgroepen` | De lezer van de kennisgroepstandpunten van de Belastingdienst, gedeeld door de importer (`--kennisgroepen`) en de connector `kennisgroepen` van graph-qa. Alleen de standaardbibliotheek; het transport is van de aanroeper. |
| `bronmodel.regelingnamen` | De vormen waarin een tekst een regeling bij naam noemt, voor api én graph-qa. |
| `bronmodel.wetsverwijzingen` | Welke wetsverwijzingen een document van de api noemt, met de vormen uit `bwb.references` en `regelingnamen`. |
| `bronmodel.document_opschonen` | Wat er van een verwijderd eigen document in een gesprek overblijft: één regel (`schoon`, `raakt`) die de api op berichten en graph-qa op checkpoints en events toepast. |
| `bronmodel.begrip` | Wat api en graph-qa over de inhoud van een begrip gelijk moeten zien: de vindplaatsregel (`VINDPLAATSREGEL`, `eigen_toelichting`). |
| `bronmodel.lijsten` | De lijstcommando's van de werkplek (`/regelingen`, `/klassen`, …): het register `LIJSTEN` en het contract van een lijst (`Lijst`, `LijstRij`). |
| `bronmodel.modelkeuzes` | De modelkeuzes van Lex: welk werk een eigen modelprofiel kan krijgen (`KEUZES`, `SLEUTELS`: `agent:<profiel>` en `stap:<rol>`). De api bewaart de keuze, graph-qa past hem toe. |
| `bronmodel.contenttoets` | De vaste woorden van de contenttoets (oordelen, criteria, besluiten), gedeeld door graph-qa, api en werkplek (`frontend/lib/contenttoets.ts` is de spiegel). |
| `bronmodel.plugins` | De plugins van Lex (`PLUGINS`, nu `CONTENTTOETS`): een methode die je per gesprek aan of uit zet. |
| `bronmodel.padcontrole` | Padcontrole voor paden en argumenten van buiten (`veilig_pad`, `veilig_argument`), voor graph-qa, bwb-import en de losse scripts. |
| `bronmodel.logvorm` | De leesbare logvorm (`LOG_FORMAT=text`) die api en graph-qa delen, zonder log-injectie. |

## Wat je niet mag breken

Een wijziging hier raakt de identiteit van bestaande annotatielagen.

- **Offsets zijn Unicode-codepoints** binnen het exacte tekstliteral van een node. Nummers en labels
  worden niet in die tekst geplakt.
- **`snapshot_id` hasht `PLEK` niet** (`vindplaats`, `bepaling`): de plek mag veranderen zonder dat de
  bronstand verandert.
- **Geen labelopmaak in dit pakket.** Die zou de snapshot-identiteit van bestaande lagen raken; de API
  doet dat zelf.

## Wie het gebruikt

- `api/` en `tools/graph-qa/` als path-dependency. Beide images kopiëren het pakket, en daarom is de
  projectroot hun bouwcontext.
- De frontend spiegelt twee stukken in TypeScript: `vindplaatsVan` in `frontend/lib/samenhang.ts`
  (vectoren in `frontend/lib/jci-vectoren.json`, getoetst door
  `tools/graph-qa/tests/grounding/test_vindplaats.py`) en de bronhash (vectoren in
  `frontend/lib/bronHash.vectoren.json`, getoetst door `tools/graph-qa/tests/annotatieketen/test_gedeelde_laag.py`).
- De vindplaats van een eigen document (`doc:<id>`, `bronmodel.extern`) heeft vectoren in
  `vectoren/document-vectoren.json`, getoetst door `tools/graph-qa/tests/documenten/test_documenten.py` en
  `frontend/lib/documenten.test.ts`.

## Testen

Het pakket heeft geen eigen suite. De tests staan bij de afnemers: `api/tests/test_bronmodel.py`,
`api/tests/test_bronmodel_corpus.py` en de suites van api en graph-qa. Een wijziging hier laat de
poort en de pre-push-hook beide suites draaien en bouwt beide images.

Na een merge die dit pakket raakt, in een bestaande omgeving van graph-qa:

```bash
uv sync --reinstall-package wetsanalyse-bronmodel
```
