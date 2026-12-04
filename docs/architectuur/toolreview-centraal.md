# Toolreview: de tools van `centraal` en `centraal_breed` (X5a)

- **Soort:** review, alleen docs. Spoor X, stap X5a uit `plan-kennis-retrieval.md` §6.
- **Datum:** 4 december 2026. **Code:** master `7e48a800` (bundel 196).
- **Lijst:** de punten uit *Writing effective tools for agents* van Anthropic, zoals `plan-kennis-retrieval.md` §4.3
  ze samenvat: weinig tools die een hele taak dekken, betekenisvolle namen met een namespace, context in het resultaat
  (namen in plaats van kale id's), een keuze tussen beknopt en uitgebreid, paginering met een zinnig standaardbudget, en
  een foutmelding die zegt wat het model nu moet doen. Daarnaast de prijs van het schema (§4.4, ADR-015) en de overlap.
- **Geen model gebruikt.** De omvang komt uit de echte schema's (`Agent.toolschemas`), de rest uit het lezen van de
  beschrijvingen en de code. Een mens kiest welke voorstellen doorgaan; elk voorstel wordt in X5c één PR met een meting.

## Kort

- Het profiel `centraal` stuurt nu **29 tools** mee, samen **≈ 10,5k tokens**. Met de proefvlag `documenten` (zoals op
  acceptatie) zijn het er 33, **≈ 12,2k**. Met alle vijf connectors aan worden het er 45, **≈ 25,7k**. Het brede profiel
  zit op ≈ 15,5k, en met alles aan op ≈ 30,8k. Het getal van 12,8k uit het plan klopt dus ongeveer voor acceptatie zonder
  connector, maar het ligt boven de grens van ±10k uit ADR-015 en het groeit snel met elke bron.
- **De graaftools zijn maar een derde van de rekening.** Zonder connector: graaftools ≈ 4,6k, de eigen tools van de
  centrale agent (overdrachten, subagent, regie) ≈ 4,5k, de twee sjablonen ≈ 1,3k. Elke connector die aangaat, kost zijn
  twee tools (0,7k–2,5k) én ≈ 2,1k extra in de sjablonen (de velden `extern` en `stukken`, plus `antwoord_extern`).
- **De tools volgen de lijst al grotendeels**: het resultaatcontract, `vervolg` en `openen`, `niet_in_graaf` met
  `alternatief`, "nul treffers is geen bewijs", en beschrijvingen die zeggen wat terugkomt. De winst zit niet in één slechte
  tool, maar in de vorm van de hele set: herhaalde tekst in elk schema, geen keuze beknopt of uitgebreid, overlap in de
  verwijzingstools en de zoektools, en een paar fouten zonder volgende stap.
- **Top 3 voor X5c:** (1) `defer_loading` met tool search meten voor de connectortools en de tools achter `meer_tools`
  (X5d); (2) de contractregel en de herhaalde parameterteksten één keer in het voorvoegsel in plaats van in elk schema;
  (3) een keuze beknopt of uitgebreid bij de tools met de grootste resultaten, na een meting van hun omvang.

## 1. Hoe er gekeken is

- **Welke tools.** Wat het model echt ziet: `Agent.toolschemas(settings, bronnen, bronstand)` voor beide profielen, dus
  de graaftools uit het profiel (`.claude/lex-agents/centraal.md`, `centraal_breed.md`), de documenttools (vlag
  `documenten`), de connectortools (per bron aan of uit), de eigen tools van de centrale agent (`agent/overdracht.py`) en
  de sjablonen (`agent/sjablonen/`). Drie standen: **kaal** (geen vlag, geen connector), **doc** (de vlag `documenten`)
  en **alles** (de vlag en alle vijf connectors). Telkens met en zonder werkgebied.
- **Tekens.** `len(json.dumps(schema, ensure_ascii=False))` per tool, zoals `verzoekopbouw.tools_tekens` het telt.
- **Tokens.** Een schatting: tekens gedeeld door **2,95**, de verhouding die de meting van de contextweergave vond voor
  tools, systeemtekst en sjablonen samen (`metingen/contextweergave-2026-11-12/`: 33.382 tekens voor 11.332 tokens). Reken
  op ±10%. Een exacte telling (de `usage` van de eerste aanroep, of de token-telling van de API) hoort bij X5d.
- **Gebruik.** Hoe vaak een tool wordt aangeroepen, komt uit de metingen die het profiel noemt (ronde 1 en 2 van A2,
  12 nov 2026): 17 van 141 aanroepen vielen buiten de kernset. Nieuwere tellingen per tool zijn er niet; X5b levert die.
- **Herhalen.** Het script staat onderaan (bijlage A). Draai het opnieuw na elke wijziging aan een toolschema.

## 2. De prijs van de schema's

| Stand | `centraal` tools | ≈ tokens | `centraal_breed` tools | ≈ tokens |
|---|---|---|---|---|
| kaal | 29 (30.857 tekens) | 10,5k | 42 (45.735) | 15,5k |
| doc (acceptatie) | 33 (35.850) | 12,2k | 46 (50.728) | 17,2k |
| alles (vijf connectors) | 45 (75.956) | 25,7k | 58 (90.834) | 30,8k |
| zonder werkgebied | −694 tekens (`regie_plan`) | −0,2k | idem | −0,2k |

De systeemtekst komt erbij: 22.077 tekens (≈ 7,5k) voor `centraal`, 23.403 (≈ 7,9k) voor `centraal_breed`. Het hele
voorvoegsel van `centraal` op acceptatie zonder connector is dus ≈ 19,7k tokens.

**Waar het in `centraal` (kaal) heen gaat:**

| Deel | Tools | ≈ tokens |
|---|---|---|
| graaftools van de kernset | 11 | 4,6k |
| eigen tools van de centrale agent | 16 | 4,5k |
| sjablonen `antwoord_begrip`, `antwoord_duiding` | 2 | 1,3k |
| documenttools (vlag) | 4 | 1,7k |
| connectortools (alle vijf) | 11 | 11,5k |
| sjablonen met een connector aan (`extern`, `stukken`, `antwoord_extern`) | +1 | +2,1k |
| de 14 graaftools achter `meer_tools` | 14 | 5,3k |

**Wat dat kost.** Een warm voorvoegsel lees je voor 0,1× per ronde; dat is weinig. De dure momenten zijn het
schrijven (2× bij de TTL van een uur): de eerste beurt, een nieuwe combinatie van connectors (≈ 36k gewogen volgens
ADR-015), en de overstap naar `centraal_breed` met `meer_tools`, die een tweede voorvoegsel schrijft. Daarnaast is
elke token in het voorvoegsel ruimte die het model in elke ronde moet doorlezen (*context rot*, §4.4). Een kleiner
schema telt dus vooral bij koude beurten, bij een wissel en bij de aandacht van het model.

## 3. Per tool

**Legenda.** ✓ goed, ~ deels, ✗ ontbreekt, – niet van toepassing. *Profiel*: K = in de kernset (`centraal` en
`centraal_breed`), B = alleen in `centraal_breed`, D = documenttool (vlag), C = connectortool (alleen als de bron
aanstaat), E = eigen tool van de centrale agent, S = sjabloon. *Tokens*: de schatting van het schema, met alles aan.
*Fout*: of een fout het model een volgende stap geeft. De algemene vorm uit `dispatch` is
`Fout bij tool 'x' [code]: <melding>`; die geeft een code maar geen volgende stap.

### 3.1 Graaftools van de kernset (K)

| Tool | ≈ tok | Naam en namespace | Beschrijving: wat terug, wanneer | Wat terugkomt | Paginering en grenzen | Fout → volgende stap | Overlap |
|---|---|---|---|---|---|---|---|
| `search_wetgeving` | 670 | ~ Engels werkwoord, geen laag | ✓ beide; noemt `veld` voor definities en namen | ✓ jci, BWB-id, citeertitel; tekst ingekort met `tekst_volledig`; ~ geen beknopte vorm | ✓ `limit` 1–50 (10), `offset`, `vervolg` | ~ een Lucene-fout komt als ruwe `graaf_fout` | `zoek_opbouw`, `semantic_search`, `overzicht_onderwerp` |
| `zoek_opbouw` | 499 | ✓ | ✓ "vóór search_wetgeving bij een overzicht" | ✓ delen met `bepalingen` of `openen` | ✓ 1–50 (25) | ~ algemeen | `overzicht_onderwerp`, route `toon_overzicht` |
| `get_artikel` | 373 | ~ Engels | ✓ met de valkuil van de onderdelen | ✓ jci per lid | ✓ per lid, nooit doorgeknipt | ✓ `niet_gevonden` met `get_bepaling`, `niet_in_graaf` met `alternatief` | `get_lid`, `get_bepaling`, `toon_bepaling` |
| `get_lid` | 396 | ~ Engels | ✓ "de juiste tool voor een definitielid" | ✓ onderdelen met eigen jci | ✓ per onderdeel | ✓ zoals `get_artikel` | `get_artikel`, `get_bepaling` |
| `get_bepaling` | 335 | ~ Engels | ✓ wanneer (decimale nummers) | ✓ subdivisies met hun begin | ✓ | ✗ "Bepaling '9.1' niet gevonden in …" zonder stap | `get_artikel` |
| `list_regelingen` | 284 | ~ Engels | ✓ "raad een BWB-id nooit" | ✓ IRI, citeertitel, afkortingen | ~ standaard 100 rijen, geen filter op naam | ~ algemeen | `graph_schema`, `zoek_regelingen` (C) |
| `get_regeling_info` | 191 | ~ Engels | ~ wat wel, wanneer niet | ✓ | – | ~ algemeen | `geldigheid` (regeling), `list_regelingen` |
| `follow_verwijzingen` | 485 | ~ Engels | ✓ "uitgaand", met artikel of nummer | ✓ doel met label, jci, citeertitel | ✓ 1–200 (50) | ~ algemeen | `get_context`, `verwijst_naar_deze` (B) |
| `get_context` | 521 | ~ "GraphRAG" is jargon | ✓ "in één call i.p.v. losse tools" | ~ rijen met `?relatie` als sleutel (`1-zelf-label` … `9-gevolgd-door`): de vorm van een query, niet per soort gegroepeerd | ✓ 1–200 (100) | ~ algemeen | `follow_verwijzingen`, `verwijst_naar_deze`, `referenced_by`, `inhoudsopgave`; de tool *omgeving* van X2b |
| `inhoudsopgave` | 418 | ✓ | ✓ | ✓ boom in documentvolgorde, `openen` | ✓ zo diep als past, `offset` | ✓ `alternatief` bij een onbekend deel | `zoek_opbouw` |
| `zoek_definitie` | 455 | ✓ | ✓ met het verschil met `resolve_begrip` | ✓ citeerbaar onderdeel met jci | ✓ 1–100 (25), `binnen` | ~ algemeen | `resolve_begrip`, `search_begrippen` (B) |

### 3.2 Graaftools achter `meer_tools` (B)

| Tool | ≈ tok | Naam en namespace | Beschrijving: wat terug, wanneer | Wat terugkomt | Paginering en grenzen | Fout → volgende stap | Overlap |
|---|---|---|---|---|---|---|---|
| `overzicht_onderwerp` | 434 | ✓ | ✓ | ✓ delen, definities, trefwoorden | ✓ | ~ algemeen | dezelfde bouw als de route `toon_overzicht` (E), en `zoek_opbouw` |
| `semantic_search` | 339 | ~ Engels | ✓ wanneer (andere woorden dan de wet) | ✗ alleen graaf-IRI en knooptype, geen label of tekst: altijd een tweede ronde om te lezen | ✓ 1–50 (10) | ✓ valt terug op `search_wetgeving` zonder index | `search_wetgeving` |
| `verwijst_naar_deze` | 491 | ✓ | ✓ met het verschil met `referenced_by` | ✓ label, jci, ankertekst | ✓ | ~ algemeen | `referenced_by`, `get_context` |
| `referenced_by` | 397 | ~ Engels; de naam zegt niet dat het om regelingen gaat | ✓ "grofmazig" | ~ alleen IRI en citeertitel | ✓ | ~ algemeen | `verwijst_naar_deze`, `get_context` |
| `grondslagen` | 521 | ✓ | ✓ "vraag het niet nog eens per artikel" | ✓ `vanuit`, `vanuit_iri` | ✓ | ~ algemeen | – |
| `geldigheid` | 664 | ✓ | ✓ verwijst naar de connectors | ✓ dossiers, Stb-id's, toestand | ✓ | ~ algemeen | `get_regeling_info` |
| `bijlagen` | 344 | ✓ | ✓ lijst of één bijlage | ✓ | ✓ | ✗ "Geen bijlage 'x' in …" zonder de lijst of de stap ernaar | – |
| `resolve_begrip` | 254 | ~ Engels, "SKOS-thesaurus" is jargon | ~ wat wel; wanneer alleen via `zoek_definitie` ("begin bij deze") | ~ IRI, label, gerelateerd | ✓ | ~ algemeen | `zoek_definitie`, `search_begrippen` |
| `graph_schema` | 241 | ~ Engels | ✓ "bij twijfel over wat er in de graaf zit" | ~ omvang, IRI-patronen én de regelingen | `offset` | ~ algemeen | `list_regelingen`; vooral nodig voor `raw_sparql` |
| `raw_sparql` | 304 | ~ Engels | ✓ "laatste redmiddel", met de eisen | ✓ rijen | ✓ streng: LIMIT ≤ 200, binnen de begroting | ✓ `limit_ontbreekt`, `alleen_select`, `resultaat_te_groot` | alle |
| `search_begrippen` | 506 | ~ `search_` naast `zoek_` | ✓ met "nul treffers is geen bewijs" | ✓ id, status, opvolger | ~ `limit` zonder uitleg of standaard, geen `offset` | ✓ `invalid_request` met melding | route `lees_begrippen`; `antwoord_begrip` zoekt zelf |
| `get_begrip` | 179 | ~ Engels | ✓ | ✓ passages met vindplaats | – | ✓ | – |
| `search_regels` | 404 | ~ `search_` | ✓ | ✓ id, status, regeltekst ingekort | ~ `limit` zonder uitleg | ✓ | route `regels_zoeken` |
| `get_regel` | 243 | ~ Engels | ✓ | ✓ dragers met vindplaats | – | ✓ | – |

### 3.3 Documenttools (D, alleen met de vlag `documenten`)

| Tool | ≈ tok | Naam en namespace | Beschrijving: wat terug, wanneer | Wat terugkomt | Paginering en grenzen | Fout → volgende stap | Overlap |
|---|---|---|---|---|---|---|---|
| `lijst_documenten` | 293 | ✓ laag in de naam | ✓ gesprek of kennisbank | ✓ id, omvang in tokens, of hij heel te lezen is | – | ✓ eigen codes | voor de scope *gesprek* staat hetzelfde al in de beurtcontext (`documenten.beurtcontext_blok`) |
| `lees_document` | 541 | ✓ | ✓ "eerst zoeken, dan gericht lezen" | ✓ `doc:`-vindplaats per pagina of blok | ✓ per aanroep en per beurt (25k/60k) | ✓ `documentbudget_op`, `pagina_te_groot` | – |
| `zoek_in_document` | 558 | ✓ | ✓ ook "zoek opnieuw met andere woorden" | ✓ `alle_termen`, `onder_kop` | ~ `limit` zonder uitleg of standaard | ✓ | – |
| `bekijk_pagina` | 297 | ✓ | ✓ wanneer en wat je niet mag (citeren) | ✓ beeld | ✓ 4 per beurt | ✓ | – |

### 3.4 Connectortools (C, alleen als de bron aanstaat)

Alle connectortools volgen hetzelfde contract (`zoekvraag`, `totaal`, `aantal` 1–25, `offset`, `inhoud` voor de koppen
van een lang stuk) en geven bij een fout een reden uit één lijst (`bron_onbereikbaar`, `bron_bezet`,
`zoekvraag_geweigerd`, `niet_gevonden`, `alleen_pdf`, `buiten_bereik`) met een zin in `REDEN_ZIN`. Dat is precies wat
de lijst vraagt. De bevindingen zitten in de omvang en de herhaling.

| Tool | ≈ tok | Naam | Beschrijving | Wat terugkomt | Bevinding |
|---|---|---|---|---|---|
| `zoek_kamerstukken` | 1.428 | `zoek_` + bron ✓ | ✓, met veel aanwijzingen voor de volgorde | ✓ id, label, soort, datum, totaal | ~ lang: een deel is antwoordregel ("noem het met zijn id …") |
| `get_kamerstuk` | 958 | `get_` naast `zoek_` | ✓ met `inhoud`, `woorden`, `tabel` | ✓ per alinea, `stuk` met versie | ~ antwoordregels herhaald uit de zoektool |
| `zoek_bekendmakingen` | 1.369 | ✓ | ✓ twee wegen | ✓ | ~ idem |
| `get_bekendmaking` | 1.053 | `get_` | ✓ `artikel`, `regeling` | ✓ `versies` | ~ idem |
| `zoek_uitspraken` | 1.809 | ✓ | ✓, de langste beschrijving van de set (3.225 tekens) | ~ veel tellingen in elk resultaat (`per_instantie`, `per_tekststand`, `tekstversies`, `koppelingen`) | ~ kandidaat voor beknopt en uitgebreid; antwoordregels herhaald |
| `get_uitspraak` | 701 | `get_` | ✓ "voor een samenvatting volstaat …" | ✓ `plek` (r.o.) | ~ antwoordregels herhaald |
| `zoek_standpunten` | 1.338 | ✓ | ✓ | ~ vier verdelingen per resultaat | ~ idem |
| `get_standpunt` | 818 | `get_` | ✓ "Vraag en Antwoord volstaan" | ✓ `tekststanden` | ~ antwoordregels herhaald |
| `zoek_regelingen` | 693 | ✓ | ✓ wanneer (naast `list_regelingen`) | ✓ `in_graaf` met de volgende tool | – |
| `zoek_artikelen` | 518 | ✓ | ✓ met GRENS | ✓ `id` voor `get_wettekst` | ✓ weigert met `in_graaf` en de graaftool |
| `get_wettekst` | 787 | `get_` | ✓ met GRENS (herhaald) | ✓ jci per lid | – |

Drie vormen van dezelfde contractregel staan naast elkaar: `RESULTAAT: JSON met …` (graaftools), `Resultaatcontract:
{…}` (acht connectortools) en `CONTRACT: …` (drie wetgeving-live-tools). Zinnen als "zeg wat de wet zelf zegt alleen op
grond van de opgehaalde bepaling", "Citeer letterlijk uit 'tekst'" en "Noem de datum en het soort uit 'stuk'" staan
elk in vier tools.

### 3.5 Eigen tools van de centrale agent (E)

| Tool | ≈ tok | Naam | Beschrijving | Invoer | Bevinding |
|---|---|---|---|---|---|
| `wijs_af` | 181 | ✓ | ✓ met wanneer niet | geen | – |
| `toon_bepaling` | 242 | ✓ `toon_` = de code toont | ✓ met wanneer niet | ✗ drie velden zonder beschrijving (de uitleg staat alleen in de toolbeschrijving) | kleine fix |
| `toon_overzicht` | 233 | ✓ | ✓ | `vraag` | de `vraag`-tekst (±200 tekens) staat in vijf tools |
| `lees_annotaties` | 238 | ~ `lees_` is hier een route, bij `lees_document` een tool | ✓ | `vraag` | idem |
| `lees_begrippen` | 237 | ~ idem | ✓ | `vraag` | idem |
| `toon_stukken` | 256 | ✓ | ✓ | `vraag` | idem |
| `annoteer` | 287 | ✓ | ✓ | `vraag` | idem |
| `subagent` | 859 | ✓ | ✓ wanneer wel en niet | `opdrachten` (profielen als enum) | de grootste eigen tool; in elke beurt |
| `laad_skill` | 126 | ✓ | ✓ | `skill` | – |
| `lees_skill` | 140 | ✓ | ✓ | ~ `sectie` zonder beschrijving | kleine fix |
| `beantwoord_kaart` | 152 | ✓ | ✓ | geen | – |
| `delegatie_stand` | 176 | ✓ | ✓ | geen | – |
| `regie_plan` | 235 | ✓ | ✓ | `opdracht` | al alleen in een werkgebied |
| `taakagent` | 584 | ✓ | ✓ maar lang (1.255 tekens) | ~ `agent` en `taak` als twee losse enums: elke taak bij elke agent mag in het schema, de code weigert een verkeerde combinatie | "in een werkgebied", maar staat in élke beurt |
| `werkgebied` | 306 | ✓ | ✓ | `taak` | moet ook zonder werkgebied (samenstellen) |
| `meer_tools` | 286 | ✓ | ✓ noemt elke tool erachter | geen | kost een ronde én een tweede voorvoegsel; vervalt met X5d |

### 3.6 Sjablonen (S)

| Sjabloon | ≈ tok kaal | ≈ tok met connector | Bevinding |
|---|---|---|---|
| `antwoord_begrip` | 634 | 1.197 | de velden `extern` en `stukken` komen erbij zodra één connector aanstaat |
| `antwoord_duiding` | 643 | 1.206 | idem |
| `antwoord_extern` | – | 989 | alleen met een connector |

De sjablonen zijn strict en zitten aan de grens van de grammatica (`tests/context/test_strict_grenzen.py`). Ze
inkorten is daarom ook ruimte winnen voor de strict schema's, niet alleen tokens.

## 4. Bevindingen over de hele set

1. **Het voorvoegsel is twee keer zo groot als de graaftools.** De discussie ging tot nu toe over welke graaftools in de
   kernset horen. De eigen tools van de centrale agent kosten evenveel (≈ 4,5k), en één connector kost met zijn
   sjabloonvelden ≈ 3–4k. Elke stap die het schema per connector of per profiel wisselt, schrijft een nieuw voorvoegsel.
2. **Dezelfde tekst staat in veel schema's.** De contractregel staat 11 keer in `centraal` en 21 keer in
   `centraal_breed` (1.936 en 3.696 tekens). Herhaalde parameterteksten (`artikel` met de dubbele punt van de Awb, `nummer`,
   `bwb_id`, `offset`, `limit`, `vraag`) zijn samen 2.005 tekens in `centraal` kaal en 8.579 in `centraal_breed` met
   alles aan. Een JSON-schema kan geen tekst delen tussen tools, dus dit kan alleen één keer in het voorvoegsel.
3. **Geen keuze beknopt of uitgebreid.** Geen enkele tool heeft een parameter voor de vorm van het resultaat. Waar het
   ertoe doet: `search_wetgeving` (tekst per treffer), `get_context` (tot 100 rijen), `inhoudsopgave`, en de zoektools van
   de connectors met hun tellingen. Hoe groot hun resultaten in echte beurten zijn, weten we nog niet per tool.
4. **Overlap in drie families.**
   - *Verwijzingen:* `get_context`, `follow_verwijzingen`, `verwijst_naar_deze` en `referenced_by`. Dat is precies wat
     de tool *omgeving* van X2b in één aanroep moet doen.
   - *Zoeken op onderwerp:* `search_wetgeving`, `zoek_opbouw`, `overzicht_onderwerp`, `semantic_search` en de route
     `toon_overzicht`. `overzicht_onderwerp` is dezelfde bouw als de route.
   - *Begrippen:* `zoek_definitie`, `resolve_begrip` en `search_begrippen`, met de route `lees_begrippen` en het
     sjabloon dat zelf zoekt.
5. **Ids zijn goed, op twee plekken na.** Bijna elk resultaat draagt jci, BWB-id, label en citeertitel, zodat het model
   kan citeren zonder te raden. Uitzonderingen: `semantic_search` (alleen een IRI) en `referenced_by` (IRI en titel).
   `get_context` geeft de vorm van een query terug in plaats van groepen per soort verbinding.
6. **Fouten zijn meestal goed; drie zonder volgende stap.** `get_bepaling` en `bijlagen` geven bij een onbekend nummer
   een kale zin, en een fout van de graaf (bijvoorbeeld een Lucene-syntaxfout in `search_wetgeving`) komt als ruwe
   `graaf_fout`. Elders staat een `alternatief` of een reden met een zin; dat is het voorbeeld.
7. **Paginering is consistent van vorm, niet van naam.** Graaftools `limit`/`offset`, connectors `aantal`/`offset`,
   documenten `van_pagina`/`tot_pagina`, begrippen en regels `limit` zonder `offset`. Vier tools hebben een `limit` zonder
   uitleg of standaard.
8. **Namen.** Engelse en Nederlandse werkwoorden door elkaar (`search_`, `zoek_`, `get_`, `lees_`, `list_`,
   `follow_`, `resolve_`), en `lees_` betekent bij `lees_annotaties` een route en bij `lees_document` een tool. De laag
   (graaf, document, bron) staat alleen bij de connectors en documenten in de naam. Dit kost geen tokens; of het
   verkeerde keuzes geeft, moet uit de transcripten blijken (X5b).
9. **Antwoordregels in toolbeschrijvingen.** De connectortools dragen regels over hoe het antwoord een bron noemt. Ze
   staan per bron twee keer (zoeken en lezen) en deels ook in BRONSOORTEN en BRONNEN IN DEZE BEURT.

**Wat al goed is en zo moet blijven:** het resultaatcontract met `volledig`, `vervolg` en `openen`; begrenzen op hele
eenheden; `niet_in_graaf` en `in_graaf` met de tool die wel past; de leemte als "ik vond er geen", nooit "bestaat niet";
`id_niet_uit_gesprek` met de zoektool; `tool_buiten_profiel` met "roep eerst meer_tools aan"; en de regel dat een tool
pas landt als zijn beschrijving zegt wat terugkomt (`test_toolverdeling.py`).

## 5. Voorstellen voor X5c, gerangschikt

Gerangschikt naar het verwachte effect op rondes en tokens per beurt. Elk voorstel wordt één PR met een meting in het
lichte regime: één run, de gerichte set (de golden set van `centraal` en, als die er is, de ketenset van X0b), en per
beurt de rondes, de tokens (ruw en gewogen) en `tools_tekens` uit `model_aanroep`. Een wijziging aan een
toolbeschrijving of een profiel is een gedragswijziging (ADR-010, §6a): ook de kwaliteit (brongetrouw, sjabloon gevuld)
mag niet dalen. Elk voorstel loopt langs de lijst van §6a.3.

### V1. `defer_loading` met tool search (X5d)

- **Wat.** De connectortools, de 14 tools achter `meer_tools` en eventueel de documenttools krijgen `defer_loading`;
  een tool-search-tool vindt ze als het model ze nodig heeft. De kernset blijft gewoon in het voorvoegsel.
- **Waarom.** Het voorvoegsel met connectors (25,7k) ligt ver boven de grens van ±10k uit ADR-015, en het wisselt nu per
  combinatie van bronnen (≈ 36k gewogen per nieuwe combinatie per uur) en bij `meer_tools`. Met uitgestelde tools kan het
  voorvoegsel per profiel gelijk blijven, en vervalt de overstap naar een tweede profiel.
- **Verwacht.** Tokens: −5k tot −15k per ronde in het voorvoegsel bij een beurt met connectors, en geen
  schrijfkosten meer bij een wissel. Rondes: +1 als een uitgestelde tool gezocht moet worden, −1 als `meer_tools`
  vervalt. Netto onbekend: daarom een meting.
- **Meten.** Dezelfde set in drie vormen: zoals nu, met uitgestelde connectortools, en met uitgestelde connector- en
  bredere tools zonder `meer_tools`. Per beurt rondes, tokens, `cache_creation` en hoe vaak een tool gezocht werd. Tel
  ook exact (de `usage` van de eerste aanroep) in plaats van met de schatting van 2,95.
- **Eerst na te gaan.** Of Azure AI Foundry `defer_loading` en tool search voor het gebruikte model aanbiedt; of het
  samengaat met strict schema's en met het cachepunt van ADR-015; en dat een bron die uit staat nooit vindbaar is (de
  bronkeuze blijft beslissen wat in de lijst staat, `toegestane_tools`).
- **Vervalt als** de meting geen daling van de gewogen tokens per beurt laat zien, of als de extra zoekronde vaker
  voorkomt dan de wissels die ze voorkomt.

### V2. De contractregel en de gedeelde parameterteksten één keer

- **Wat.** De drie vormen van de contractregel worden één regel in het voorvoegsel (de systeemtekst, naast
  BRONSOORTEN), en de lange parameterteksten (`artikel` met de dubbele punt, `nummer`, `vraag`) worden in het schema één
  korte zin, met de uitleg één keer in het voorvoegsel.
- **Verwacht.** ≈ 1,2k tokens minder in `centraal` kaal, ≈ 3k met connectors, ≈ 4,5k in `centraal_breed` met alles aan; er
  komt ≈ 0,2k systeemtekst bij. In elke ronde van elke beurt, en het meest bij een koude beurt of een wissel. Geen
  effect op rondes verwacht.
- **Risico.** De valkuil van de dubbele punt in een artikelnummer staat er niet voor niets bij elke tool. Meet dus ook
  of `get_artikel` met "3:40" nog goed gaat (een gerichte vraag over de Awb).
- **Meten.** De golden set: rondes en tokens gelijk of lager, geen `ongeldige_invoer` meer dan nu.
- **Stand (4 dec 2026).** Goedgekeurd en gebouwd: het contract en de uitleg van `artikel`/`nummer` staan in
  `SYSTEM_PROMPT`, die van `vraag` in de systeemtekst van de centrale agent. Statisch ≈ −0,66k tokens per ronde in
  `centraal` kaal, −1,15k met alle connectors, −1,48k en −1,96k in `centraal_breed`. Op acceptatie exact −550 en −1.422
  tokens in het voorvoegsel, zonder fouten (Awb 4:112 als `artikel` goed); V2 blijft. Zie
  [`metingen/x5c-v2-contractregel-2026-12-04/`](metingen/x5c-v2-contractregel-2026-12-04/README.md).

### V3. Beknopt of uitgebreid, na een meting van de resultaten

- **Wat.** Eerst meten welke tools de grootste resultaten geven in echte beurten (de omvang per `tool_execution` en
  wat er in de historie van de beurt blijft). Daarna een parameter `weergave: kort | volledig` alleen op de tools waar
  het telt. De kandidaten nu: `search_wetgeving` (kort: label, jci en het begin van de tekst), `get_context` (kort: per
  soort verbinding een telling en de eerste paar), `zoek_uitspraken` en `zoek_standpunten` (kort: zonder de verdelingen).
- **Verwacht.** Toolresultaten tellen in elke volgende ronde van de beurt mee, dus een kleiner resultaat scheelt
  meer dan zijn eigen omvang. Hoeveel is onbekend; daarom eerst de meting zonder code (uit de logregels en de transcripten
  van X5b).
- **Vervalt als** geen tool gemiddeld meer dan een paar duizend tokens per aanroep geeft.
- **Stand (4 dec 2026).** Gemeten zonder model tegen de graaf op acceptatie (26 aanroepen uit de golden sets): geen
  resultaat boven ≈ 2,7k tokens, want elke contracttool begrenst zichzelf op `resultaat.BUDGET` (8.000 tekens) en
  pagineert. **V3 gaat niet door.** De grootste pagina's zijn `get_context` (gaat op in *omgeving*, V5) en
  `list_regelingen` (V9). Zie [`metingen/x5c-overig-2026-12-04/`](metingen/x5c-overig-2026-12-04/README.md).

### V4. Een volgende stap bij elke fout

- **Wat.** `get_bepaling` geeft bij een onbekend nummer een `alternatief` (`inhoudsopgave` met `vanaf`, of `get_artikel`
  bij een heel getal); `bijlagen` noemt de bestaande bijlagen of de aanroep zonder `nummer`; een `graaf_fout` op een
  zoekterm zegt "zoek zonder Lucene-operatoren" in plaats van de ruwe melding.
- **Verwacht.** Eén ronde minder als het voorkomt. Geen effect op het voorvoegsel.
- **Meten.** Eerst tellen hoe vaak deze fouten voorkomen (de `foutcode` op `tool_execution` over een week acceptatie).
  Zijn het er bijna geen, dan alleen de kleine fix zonder meetronde.
- **Stand (4 dec 2026).** Gebouwd (#2115), als kleine fix: in de V2-meting kwam geen van deze fouten voor. Een
  Lucene-parsefout heet nu `zoekterm_ongeldig`. Zie [`metingen/x5c-overig-2026-12-04/`](metingen/x5c-overig-2026-12-04/README.md).

### V5. De verwijzingstools opgaan in *omgeving* (met X2b)

- **Wat.** Komt de tool *omgeving* (X2b) er, dan zijn `get_context`, `follow_verwijzingen`, `verwijst_naar_deze` en
  `referenced_by` kandidaten om weg te gaan of achter `meer_tools` te gaan. Tegelijk `overzicht_onderwerp` (dezelfde bouw
  als `toon_overzicht`), `resolve_begrip` en `graph_schema` uit `centraal_breed`, als het gebruik dat toelaat.
- **Verwacht.** Rondes: X2b verwacht één aanroep in plaats van vier of vijf. Tokens: in de kernset ≈ −0,5k
  (`get_context` en `follow_verwijzingen` eruit, ≈ 1k; *omgeving* erin), in het brede profiel tot −1,8k extra.
- **Meten.** De ketenset van X0b (recall per schakel, rondes, tokens) en de golden set. Pas na X2b.
- *Stand (4 dec 2026), PR #2133 op X10 en X2b:* **verborgen, niet verwijderd.** `verwijst_naar_deze` en
  `referenced_by` staan niet meer in `centraal_breed` en de beschrijving van `meer_tools`; `omgeving` legt dezelfde
  verbinding (`verwezen_door`, en `beleidsregels` apart). Ze blijven in de toollaag: `duiding`, `retrieval` en
  `contenttoets` gebruiken ze, en wetsanalyse krijgt de omgeving bewust niet (plan §6a.4); de MCP-server biedt ze ook
  aan. Roept de centrale agent ze toch aan (de identiteit noemt ze nog voor die profielen), dan wijst de weigering naar
  de soort van `omgeving` (`antwoord.buiten_profiel`). In `TOOLKEUZE` staat "omgeving als je die hebt" ervoor.
  - *Waarom deze twee:* de meting zonder model langs de omgeving
    ([`metingen/bronketen-2026-12-04-x2b-omgeving-soort/`](metingen/bronketen-2026-12-04-x2b-omgeving-soort/README.md))
    bereikt elke schakel die `verwijst_naar_deze` bereikte, en de beleidsregel 8 van 8 keer op de eerste plaats (was 5
    van 8; de Leidraad bij art. 25 Iw stond op pagina 6). `referenced_by` geeft alleen de regeling, en die draagt elke rij
    van de omgeving al.
  - *Prijs:* het voorvoegsel van `centraal_breed` (tools, instructie, identiteit) groeit met X2b alleen met 2.223 tekens
    (≈ 0,75k tokens per ronde); na V5 is dat +297 tekens tegen master (≈ 0,1k). De kern groeit met 93 tekens (de
    beschrijving van `meer_tools` en de regel in `TOOLKEUZE`).
  - *Herzien (4 dec 2026, KR10 herzien, PR #2145):* `get_context` en `follow_verwijzingen` gaan ook uit `centraal` en
    `centraal_breed`, met `omgeving` in de kern ervoor in de plaats (`omgeving.VERVANGT`); ze blijven voor wetsanalyse.
  - *Eerder:* `get_context` en `follow_verwijzingen` blijven in de kern. Ze eruit halen kan alleen met `omgeving` in de
    kern ervoor in de plaats, en dat beslist KR10 op de meting met Lex na de uitrol. `overzicht_onderwerp`,
    `resolve_begrip` en `graph_schema` hebben met de omgeving niets te maken en blijven tot de transcripten (X5b) iets
    laten zien.

### V6. `taakagent` alleen in een beurt met een werkgebied

- **Wat.** `Overdracht.werkgebied=True` voor `taakagent`, zoals `regie_plan` al heeft. De taken van de deelvragen-,
  begrippen- en annotatie-agent gaan over een werkgebied.
- **Verwacht.** ≈ 0,6k tokens minder per ronde in elke beurt zonder werkgebied. Geen nieuw voorvoegsel: met en zonder
  werkgebied verschillen ze al (door `regie_plan`).
- **Na te gaan.** Of een vraag zonder werkgebied nu ooit via `taakagent` gaat (bijvoorbeeld "stel deelvragen voor" in
  een nieuw gesprek): dan moet de weigering zeggen dat het werkgebied eerst moet, of verwijzen naar `werkgebied`.
- **Meten.** De golden set zonder werkgebied (tokens) en de werkgebiedvragen van de intake (geen verschil).
- **Stand (4 dec 2026).** Gebouwd (#2124): −1.725 tekens (≈ −0,58k tokens) per ronde zonder werkgebied. `werkgebied`
  (samenstellen) blijft in elke beurt. Zie [`metingen/x5c-overig-2026-12-04/`](metingen/x5c-overig-2026-12-04/README.md).

### V7. `semantic_search` geeft label en het begin van de tekst

- **Wat.** Per treffer het label, de jci en het begin van de tekst (de `VOORPROEF`-vorm, die geen bron is), zoals
  `search_wetgeving`.
- **Verwacht.** Eén ronde minder per gebruik. Weinig gebruikt (achter `meer_tools`), dus klein in totaal.
- **Stand (4 dec 2026).** Gebouwd (#2122). De index gaf het begin van de tekst en de jci al; wat ontbrak was de plek
  ("Lid 1" in plaats van "Artikel 6, lid 1"), het BWB-id en de citeertitel, en de beschrijving zei "geen tekst".

### V8. Antwoordregels van de connectors op één plek

- **Wat.** De regels over hoe het antwoord een bron noemt ("noem haar met haar id", "zeg wat de wet zegt alleen op grond
  van de opgehaalde bepaling", "noem de datum uit 'stuk'") uit de zoek- én leestool naar één plek per bronsoort: de
  beschrijving van de connector in BRONNEN IN DEZE BEURT. In de tool blijft alleen wat de tool doet en teruggeeft.
- **Verwacht.** ≈ 0,3–0,5k tokens per actieve connector. Minder als V1 de connectortools al uitstelt.
- **Risico.** Deze regels zijn gegroeid uit iteratierondes per connector. De vragensets per connector draaien mee.
- **Stand (4 dec 2026).** Gebouwd (#2128), naar BRONNEN IN DEZE BEURT (`bronstand.ANTWOORDREGELS_EXTERN`) en de MCP-server.
  Alle vijf connectors aan: ≈ −0,65k tokens per ronde (−2.262 tekens tools, +344 in het blok), minder dan geschat
  omdat de regels al grotendeels in `rol_in_antwoord` stonden.

### V9. `list_regelingen` met een filter op naam

- **Wat.** Een parameter `naam` (citeertitel of afkorting) en een lagere standaard (bijvoorbeeld 25), zodat "het BWB-id
  van de Awb" geen lijst van honderd regelingen kost. Of de beschrijving verwijst voor een naam naar `zoek_regelingen`
  als die aanstaat.
- **Verwacht.** Minder resultaattokens bij die vraag. Eerst meten hoe groot de standaardlijst nu is.
- **Stand (4 dec 2026).** Gebouwd (#2122): `naam` en standaard 25. De standaardlijst was 7.997 tekens (62 regelingen,
  onvolledig), nu 3.213; met `naam` één of een paar rijen.

### V10. Kleine fixes in de schema's

- Een uitleg en standaard bij `limit` in `search_begrippen`, `search_regels` en `zoek_in_document`; een `offset` bij de
  eerste twee als het resultaat onvolledig kan zijn.
- Beschrijvingen bij de drie velden van `toon_bepaling` en bij `sectie` van `lees_skill`.
- Eén vorm voor de contractregel (dat valt samen met V2).
- **Verwacht.** Minder ongeldige aanroepen; geen meetbaar effect op tokens. Eén PR, met de gewone tests.
- **Stand (4 dec 2026).** Gebouwd (#2115), zonder `offset` bij de begrippen- en regeltools (de api pagineert daar
  niet). +287 tekens schema in `centraal`, samen met V4.

### V11. Namen (alleen als X5b het nodig maakt)

- **Wat.** Eén werkwoord per handeling (`zoek_`, `lees_`), Nederlandse namen, en de laag zichtbaar.
- **Waarom laatst.** Geen effect op tokens, en een hernoeming raakt de profielen, de catalogus, `spoorbronnen`, de
  MCP-server, de evals en de vergelijkbaarheid met eerdere metingen. Alleen doen als de transcripten van X5b laten zien
  dat het model tools verwart op hun naam.

### Volgorde

V1 (X5d) eerst, want de uitkomst bepaalt hoeveel V2, V6 en V8 nog opleveren. V4 en V10 zijn klein en kunnen los. V3
wacht op de meting van de resultaten (X5b), V5 op X2b.

**Stand (4 dec 2026):** V1 ging niet door, V2 is gebouwd, V3 ging niet door na de meting, V4 en V6–V10 zijn gebouwd
(stapel #2115 → #2122 → #2124 → #2128) en na de uitrol met Lex gemeten (E03, E09, B01–B04: 0 fouten, B01 en B04 gelijk
aan V2, het brede voorvoegsel −1,0k; `metingen/x5c-overig-2026-12-04/`). V5 ging mee met X2b. Open: V11 (alleen als X5b
het vraagt).

## 6. Wat niet

- **Geen tools samenvoegen zonder meting.** `get_artikel`, `get_lid` en `get_bepaling` lijken op elkaar, maar ze lossen
  elk een eigen valkuil op (onderdelen onder een lid, decimale nummers) en de agent kiest ze goed. Eén leestool zou het
  schema iets kleiner maken en de valkuilen terugbrengen.
- **De eigen tools van de centrale agent blijven in de kernset.** Ze zijn groot, maar ze zijn de routes in code
  (ADR-016): een vraag die het model daar niet heen stuurt, kost veel meer. Alleen `taakagent` (V6) gaat naar het werkgebied.
- **De connectortools niet korter maken door regels te schrappen.** De lengte komt uit gemeten fouten; verplaatsen (V8)
  of uitstellen (V1) wel.

## Bijlage A. Het meetscript

Draai vanuit `tools/graph-qa` met `uv run python meet.py`. Het gebruikt geen model en geen graaf.

```python
import json
from types import SimpleNamespace
from agent.agentvorm import agent_voor
from agent.tools import CONNECTORS

def settings(doc=False, conn=False):
    return SimpleNamespace(documenten=doc, **{f"connector_{c}": conn for c in CONNECTORS})

for prof in ("centraal", "centraal_breed"):
    agent = agent_voor(prof)
    for stand, s, bronstand in [("kaal", settings(), None), ("doc", settings(doc=True), None),
                                ("alles", settings(doc=True, conn=True), {c: {"aan": True} for c in CONNECTORS})]:
        schemas = agent.toolschemas(s, None, bronstand, werkgebied=True)
        tekens = len(json.dumps(schemas, ensure_ascii=False))
        print(prof, stand, len(schemas), tekens, round(tekens / 2.95))
```
