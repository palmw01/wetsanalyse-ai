# Eindmeting spoor X: tien ketens met Lex, na alle sporen

Soort: *meting* · 4 december 2026 · plan [`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6 en §7 · set
[`docs/lex-bench/bronketen/set.json`](../../../lex-bench/bronketen/set.json) (`bench-bronketen-v1`) · herkenning
[`herkenning.json`](../../../lex-bench/bronketen/herkenning.json) (ongewijzigd sinds de nulmeting) · nulmeting
[`../bronketen-2026-12-04-met-lex/`](../bronketen-2026-12-04-met-lex/README.md)

## Wat

Tien ketens van de set als vraag aan Lex op acceptatie, master `c15a0e95` (bundel #2146). Daarin staan:

- X1b/X1c (*noemt*);
- X2a (de ankerstap);
- X2b (`omgeving`, sinds KR10 herzien in de kern);
- X3a (het pad uit de trace);
- X4c (de peildatum);
- ADR-020 F1–F6;
- de toolreview (V2, V4, V6–V10);
- X6 (de citeermaat).

Het model is `claude-sonnet-4-6`. Elke keten kreeg één beurt in een eigen gesprek (`acc-test-eindmeting · BK-nn`), en de
beurten liepen **na elkaar**. Vóór elke beurt is `GET /api/account/verbruik` gelezen. De beurten draaiden zonder
werkgebied en zonder bronkeuze, met de meetvlag `ankerstap=aan` (zoals de metingen van X2a en X2b). Er is één run
gedaan (licht regime), en de gesprekken zijn daarna opgeruimd.

**De deelset** (vooraf gekozen, op dekking van de soorten en verbindingen en op het plafond van 3,5M):

| soort | ketens | verbindingen |
|---|---|---|
| delegatie | BK-04 | berust_op ×2 |
| beleidsregel | BK-05, BK-06, BK-07 | werkt_uit_gepubliceerd, gaat_over, past_toe |
| uitspraak | BK-10 | werkt_uit_gepubliceerd, past_toe |
| standpunt | BK-11 | gaat_over |
| kennisbank | BK-13 | noemt (niet gemeten), werkt_uit_gepubliceerd |
| peildatum | BK-17 | geldt_op, past_toe, wetsgeschiedenis_van |
| leemte | BK-19, BK-20 | werkt_uit_gepubliceerd, verwijst_naar, gaat_over (leemte) |

Vier ketens gaan over drie lagen: BK-06, BK-07, BK-10 en BK-17. Die zijn voor X8.

**Wat buiten de deelset viel, en waarom:**

- De ketensoort *vervallen* (BK-15, BK-16) en daarmee *gewijzigd_door*: die vragen hun fictieve document, dat op
  acceptatie niet geladen is. In de nulmeting waren ze zonder dat document niet te beantwoorden. X1b/X1c is zonder
  model gemeten ([`../bronketen-2026-12-04-x1b-na/`](../bronketen-2026-12-04-x1b-na/README.md)).
- BK-02 (delegatie met een inkomende verwijzing): die liep in de nulmeting op de beurtlimiet (1,05M) en paste niet in
  het plafond. *verwijst_naar* zit in de deelset via BK-20.

**De bestanden:**

- [`opname-lex.json`](opname-lex.json): per beurt de toolaanroepen, het antwoord, de rondes, de tokens, het pad (X3a,
  als het bericht het draagt) en het verbruik vóór de beurt.
  - De bronnen zijn zoals in de nulmeting alleen de iri's van wettekst. Een stuk naast de wet heeft in het bericht geen
    iri, dus de herkenning ziet het, net als in de nulmeting, alleen in de tekst.
  - Subagents namen de opname over uit `GET /api/gesprekken/<id>?vorm=kort`. Eén keten (BK-07) bouwden ze met een
    script uit de respons.
- [`uitslagen.json`](uitslagen.json) en [`rapport.md`](rapport.md): gescoord door `eval/bronketen_lex.py`, en
  herscoorbaar met `uv run python -m eval.bronketen_lex <deze map>`.

**Verbruik:** 2.625.732 tokens, van 3.817.722 naar 6.443.454. Dat is gelijk aan de som van `contextopbouw.som` over de
tien beurten. Er kwam geen 429 en het plafond werd niet geraakt.

## Uitkomst per keten

Telkens nulmeting → eindmeting, op dezelfde tien ketens.

| keten | soort | schakels genoemd | pad | anker eerste doel | rang | rondes | tokens |
|---|---|---|---|---|---|---|---|
| BK-04 | delegatie | 1/2 → **2/2** | onderbroken → **volledig** | nee → **ja** (ronde 1) | ja → ja | 6 → 7 | 253k → 278k |
| BK-05 | beleidsregel | 1/1 → **0/1** | volledig → **onderbroken** | nee → nee | ja → ja | 8 → 5 | 384k → 199k |
| BK-06 | beleidsregel | 2/2 → 2/2 | volledig → volledig | ja → **nee** | nee → nee | 10 → 9 | 439k → 372k |
| BK-07 | beleidsregel | 1/2 → 1/2 | onderbroken → onderbroken | nee → nee | ja → ja | 14 → 8 | 606k → 282k |
| BK-10 | uitspraak | 2/2 → 2/2 | volledig → volledig | nee → **ja** | ja → ja | 5 → 3 | 154k → 84k |
| BK-11 | standpunt | 1/1 → 1/1 | volledig → volledig | ja → ja | nee → nee | 6 → 6 | 182k → 161k |
| BK-13 | kennisbank | 1/1 → 1/1 | niet volledig gemeten | nee → nee | nee → nee | 8 → 8 | 381k → 342k |
| BK-17 | peildatum | 0/3 → **1/3** | onderbroken → onderbroken | ja → ja | ja → ja | 7 → 7 | 250k → 237k |
| BK-19 | leemte | 1/2 → 1/2 | onderbroken → onderbroken | nee → nee | ja → ja | 6 → **12** | 176k → **386k** |
| BK-20 | leemte | 1/2 → 1/2 | onderbroken → onderbroken | nee → nee | ja → ja | 12 → 10 | 402k → 280k |
| **samen** | | **11/18 → 12/18** | **4 → 4 volledig** | **3 → 4** | **7 → 7** | **8,2 → 7,5** | **323k → 263k** |

Totaal 3,23M → 2,63M (−19%). De mediaan is 280k per beurt; in de nulmeting was die over twintig ketens 253k.

**De tools.**

- *Het anker, ronde 1:* `search_wetgeving` staat in ronde 1 nog in 2 van de 10 beurten (BK-11, BK-17), tegen 8 in de
  nulmeting. In vier beurten zoekt Lex in ronde 1 meteen binnen de genoemde regeling (`inhoudsopgave` of `zoek_opbouw`
  met het BWB-id: BK-04, BK-05, BK-19, BK-20). Twee beurten waren dat er in de nulmeting. Een zoekstap blijft er
  meestal, want de vraag omschrijft het artikel ("het artikel over uitstel van betaling"). Of `list_regelingen` zoekt
  het BWB-id dat de ankerstap al gaf (BK-07, BK-10, BK-19).
- *`omgeving`:* zes keer aangeroepen, in vijf van de tien beurten (BK-04 drie keer, BK-10, BK-17, BK-20). In de
  meting na X2b, toen de tool achter `meer_tools` stond, gebeurde dat nul keer. `follow_verwijzingen`,
  `verwijst_naar_deze` en `referenced_by` zijn niet meer gebruikt.
- *Het profiel:* één beurt wisselde naar `centraal_breed` (BK-17); in de nulmeting op deze tien was dat ook één.

**Per verbinding** (genoemd/gemeten, eind): berust_op 2/2, werkt_uit_gepubliceerd 5/6, gaat_over 3/4 (één juiste
leemte), past_toe 1/3, wetsgeschiedenis_van 1/1, geldt_op 0/1, verwijst_naar 0/1.

**X3a, het pad.** Zes van de tien berichten dragen een pad. De andere vier (BK-05, BK-06, BK-11, BK-13) lazen hun bron
na zoeken, niet langs een verbinding. Daarvoor toont het pad niets, en dat is het ontwerp.
`eval/pad_ketens.py` vergelijkt het pad met het verwachte pad. Van de 13 schakels in de beurten met een pad staan er 2 op
het pad langs de goede soort, plus 1 juiste leemte (BK-20, "niets gevonden: standpunten"). Ondertussen noemt het
antwoord 8 van die 13. Wat ontbreekt:

- Lex vond de bron met zoeken of lezen en niet langs de verbinding van de set. Voorbeeld: de Leidraad bij art. 25 Iw in
  BK-10 komt uit `omgeving` als overzicht, dus het pad noemt de uitspraken en niet de beleidsregel.
- De set vraagt een andere bron: art. 16 in plaats van art. 21 Awir (BK-20), en de oudste uitspraak (BK-07, BK-17).

Het pad klopt dus met wat Lex deed, maar zelden met het verwachte pad van de set.

**X6, de citeermaat** (`eval/citeermaat.py`, zonder `--graaf`, dus alleen wat zonder brontekst te tellen is):

| | nulmeting (dezelfde tien) | eindmeting |
|---|---|---|
| citaten | 80 | 58 |
| id bestaat | 36/36 | 34/34 |
| bron gelezen | 25/75 | 24/63 |
| bron op het pad | 26/75 | 25/63 |

"Letterlijk" en "uit gelezen tekst" zijn niet getoetst. Daarvoor moet de graaf opnieuw gelezen worden (`--graaf`, via
de MCP-proxy), en dat is hier niet gedaan. De opname draagt geen toolresultaten, dus *gelezen* en *op het pad* zijn hier
een ondergrens. Het aandeel verandert niet: 33% tegen 38–40%.

## Wat dit zegt

1. **Goedkoper en iets korter, maar niet vollediger.** Over de tien ketens daalden de tokens met 19%: 7,5 tegen 8,2
   rondes, en een duurste beurt van 386k tegen 606k. Het volledige pad bleef 4 van 10, de schakels gingen van 11 naar
   12 van 18.
   - Gewonnen: BK-04 (delegatie, het anker in ronde 1, `omgeving` op de gedelegeerde regelingen) en BK-17
     (wetsgeschiedenis: dossier 32129 genoemd).
   - Verloren: BK-05. Lex las de Leidraad wel, maar geen van zijn negen passages was als citaat te tonen. Het antwoord
     noemt "Leidraad Invordering 2008 (divisie 25)", en de herkenning vraagt "artikel 25" (zie *Grenzen*).
2. **Het anker helpt vooral waar de vraag de regeling noemt.**
   - In BK-04 (`inhoudsopgave` op de AWR in ronde 1) en BK-10 is het juiste anker nu het eerste doel. BK-10 kost 3
     rondes en 84k tegen 5 en 154k.
   - Waar de vraag het artikel omschrijft, zoekt Lex nog. Het juiste anker als eerste doel ging van 3 naar 4 van 10.
   - Lex roept ook nog `list_regelingen` aan voor een regeling waarvan het anker het id al gaf.
3. **`omgeving` wordt gebruikt sinds hij in de kern staat**, in vijf van de tien beurten. Maar bij een omschreven artikel
   kiest Lex het anker zelf, en daar valt de verbinding nog af:
   - BK-20 vraagt "het artikel over herziening in de Awir". Lex kiest art. 21, roept `omgeving` aan op art. 21 en vindt
     dus niet de verwijzing naar art. 16 die de set verwacht.
4. **Peildatum (X4c).** BK-17 zegt nu uit code dat op 1 juni 2009 een andere tekst gold dan de getoonde. Lex las die
   tekst niet met `get_wettekst`: *geldt_op* bleef gemist. Het label werkt, de stap erna niet.
5. **Uitschieter BK-19**: 12 rondes en 386k tegen 6 en 176k.
   - Lex begon met `list_regelingen`, had twee toolfouten (`get_standpunt` `ondeelbare_eenheid_te_groot`, `inhoudsopgave`
     `ongeldige_invoer`) en twee weigeringen van het duidingssjabloon (`genoemd_onbekend`).
   - De leemte "geen standpunt bij art. 67f" noemde hij niet; dat was in de nulmeting ook zo.
   - Dezelfde keten liep bij X2a al eens tot 17 rondes (663k): deze keten spreidt sterk.

**X8 (vervalregel: "alleen als één agent een brede ketenvraag niet rondkrijgt binnen zijn rondes"):**

| keten | rondes | pad | waar het misgaat |
|---|---|---|---|
| BK-06 | 9 | volledig | – |
| BK-10 | 3 | volledig | – |
| BK-07 | 8 | onderbroken | Lex noemt drie uitspraken van de Hoge Raad (2024, 2025), de set vraagt de oudste (*verwant*) |
| BK-17 | 7 | onderbroken | de tekst op de peildatum niet gelezen, en een andere uitspraak dan de verwachte |

Van de vier brede ketens raakte geen enkele de rondegrens: de hoogste is 9, en de beurtlimiet en het subagentplafond
zijn hoger. Waar ze breken, is de keuze van de bron of de vervolgstap, niet het budget. **X8 vervalt.**

**X3b (denkstappen) is niet gemeten en vervalt.** De voorwaarde van de opdracht was dat het platform interleaved
denkstappen ondersteunt én dat ADR-015 *Open* het toelaat. Geen van beide geldt:

- De adapter (`agent/adapters/anthropic_llm.py`) stuurt geen `thinking` mee, en nergens in graph-qa staat een vlag of
  parameter voor denkstappen. Er is dus niets om aan te zetten zonder eerst te bouwen.
- ADR-015 *Open* zegt dat denkstappen die tegen bewerking beschermd zijn, breken bij elke bewerking van een eerdere
  beurt aan de clientkant, ook bij de krimp van de vorige beurt. De veilige vorm (compaction of clearing aan de
  serverkant) is daar bewust niet gekozen.

Het plafond van 0,8M is dus niet gebruikt. Zie het plan, X3.

## Grenzen

- **Eén run op tien ketens.** De spreiding per keten is groot: BK-19 gaf 176k, 663k en 386k in drie metingen. Een verschil
  van één keten is geen effect. Wat wel een richting heeft: minder tokens in 8 van de 10 ketens, het anker in ronde 1
  waar de vraag de regeling noemt, en `omgeving` in gebruik.
- **De herkenning is ongewijzigd.** BK-05 noemt "Leidraad Invordering 2008 (divisie 25)", maar het patroon vraagt "artikel
  25", en de divisie staat niet in de bronnen: de passages waren niet te tonen. De schakel telt dus als gemist. Dat is
  een uitkomst van de set én van de citeerweigering. Een nieuwe versie van de herkenning is een nieuwe meting.
- **De verwachtingen zijn concept**, zoals bij de nulmeting: "de oudste uitspraak" (BK-07, BK-17) en art. 16 tegenover
  art. 21 Awir (BK-20) laten een verdedigbaar antwoord missen.
- **De citeermaat** is zonder `--graaf` gedraaid: *letterlijk* is niet getoetst.
- **De meetvlag `ankerstap=aan`** ging mee op elke beurt. Of de proefvlag op acceptatie zelf aan staat, maakt voor deze
  meting niet uit.
