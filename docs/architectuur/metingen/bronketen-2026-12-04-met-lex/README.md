# Ketenset met Lex: maakt Lex de keten rond? (X0b, nulmeting)

Soort: *meting* · 4 december 2026 · plan [`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6, X0b · set
[`docs/lex-bench/bronketen/set.json`](../../../lex-bench/bronketen/set.json) (`bench-bronketen-v1`) · herkenning
[`herkenning.json`](../../../lex-bench/bronketen/herkenning.json) · zonder model:
[`../bronketen-2026-12-04-zonder-model/`](../bronketen-2026-12-04-zonder-model/README.md)

## Wat

De twintig ketenvragen van de set als vraag aan Lex op acceptatie (master `d2930424`, `claude-sonnet-4-6`): één beurt
per keten, elk in een eigen gesprek (`acc-test-x0b · BK-nn`), via de acceptatie-MCP (`lex_start`), zonder werkgebied en
met de bronnen die de straat aanbiedt (alle vijf connectors en de kennisbank). Eén run (licht regime). De gesprekken zijn
daarna opgeruimd. De fictieve documenten van BK-13 t/m BK-16 zijn niet geladen: hun schakel *noemt* is niet gemeten,
zoals zonder model.

- [`opname-lex.json`](opname-lex.json): per beurt de toolaanroepen (ronde, tool, doel), het antwoord (tekst, doelen,
  bronnen), de modelrondes en de tokens uit `contextopbouw.som` van het bewaarde bericht. De antwoordtekst is wettekst,
  uitspraken en standpunten in de woorden van Lex: openbare bronnen, geen tekst van derden die niet in de repo mag.
- [`uitslagen.json`](uitslagen.json) en [`rapport.md`](rapport.md): per schakel, per casus en samen, door
  `eval/bronketen_lex.py` (herscoorbaar: `uv run python -m eval.bronketen_lex <deze map>`).

**Hoe gescoord** (de docstring van `eval/bronketen_lex.py`): een schakel is *bereikt* als het antwoord de verwachte bron
noemt, eerst op id in de doelen en bronnen van het antwoord, anders met de patronen uit `herkenning.json` op de tekst. Een
divisie van de Leidraad (`…:id:…Circulaire.divisie25…`) telt voor `…:artikel:25` uit de set. Een beurt op de beurtlimiet
noemt niets. Een *verwante* bron (een andere uitspraak van dezelfde instantie, een ander standpunt) telt apart, niet als
bereikt. Het *juiste anker*: de eerste toolaanroep met een doel gaat naar de regeling en het artikel van het anker. De
*rang*: het antwoord noemt de regeling van het anker eerder dan de eerste lagere laag. *Tokens*: invoer + uitvoer + cache
lezen + cache schrijven, zoals de verbruiksteller (een bovengrens voor de kosten).

## Uitkomst

| | met Lex | zonder model (bovengrens) |
|---|---|---|
| schakels genoemd | 20 van 35 gemeten (57%); 2 keer een verwante bron | 35 van 35 bereikt |
| volledig pad | 9 van 20 | 16 van 20 |
| juiste anker als eerste doel | 7 van 20; anker ooit geraakt 13, meestal in ronde 2–3 | – |
| rang gerespecteerd | 12 van 18 | – |
| modelrondes per beurt | gemiddeld 7,8, mediaan 6,5, hoogstens 21 (beurtlimiet) | aanroepen per pad 3,0 |
| tokens met cache | **6,53M**: gemiddeld 326k, mediaan 253k per beurt | 0 |

Per soort verbinding (genoemd / gemeten): beleidsregel 7/8, standpunt 4/5 (waarvan één juiste leemte), grondslag 5/7,
uitspraak 2/5, tekst op een peildatum 2/4, inkomende verwijzing 0/2, vervallen 0/2, wetsgeschiedenis 0/2. Per keten:
[`rapport.md`](rapport.md).

**Wat dit zegt.**

1. **Lex maakt negen van de twintig ketens rond; de tools konden er zestien.** Het verschil zit niet in wat de tools
   bereiken (elke gemeten schakel was zonder model bereikbaar), maar in de keuze van begin en verbinding. Lex vindt een
   beleidsregel en een bestaand standpunt bijna altijd (10 van 11), maar volgt geen inkomende verwijzing (BK-02, BK-20: 0 van 2;
   `verwijst_naar_deze` riep hij één keer aan, in BK-20, op een ander artikel), leest bij een peildatum de huidige tekst
   (BK-17: `get_artikel`, geen `get_wettekst` met peildatum) en zoekt geen wetsgeschiedenis op (BK-17).
2. **Het anker kost rondes.** Elke beurt met een toolaanroep (19 van de 20) begint met een zoektool
   (`search_wetgeving`, `zoek_regelingen`, `list_regelingen`, `zoek_definitie`, `zoek_in_document`), ook als de vraag
   de regeling bij naam noemt (BK-01, BK-03, BK-04, BK-09, BK-18). Het anker raakt Lex bij 13 ketens, twaalf keer in
   ronde 2 of 3 en één keer in ronde 5. Bij een vraag die het artikel omschrijft in plaats van noemt ("het artikel over
   herziening"), kiest Lex soms een ander, verdedigbaar artikel (BK-20: art. 21 Awir, de set verwacht art. 16).
3. **De rondes zijn duur.** Gemiddeld 326k tokens per beurt, twee à vier keer de schatting van het plan (75–150k): elke
   ronde leest het voorvoegsel van ±35–50k uit de cache, plus de groeiende toolresultaten. BK-02 liep vast op de
   beurtlimiet (21 rondes, 1,05M tokens, `raw_sparql`, `graph_schema`, `list_regelingen`) zonder antwoord. Drie beurten
   wisselden naar `centraal_breed` (`meer_tools`).
4. **De brede ketens breken op de verbinding, niet op het budget.** Van de vijf ketens over drie lagen zijn er drie
   volledig (BK-06, BK-10, BK-12); BK-07 en BK-17 missen een schakel omdat Lex een andere uitspraak noemt (de set vraagt
   de oudste) of de verbinding niet legt (peildatum, Kamerstukken). Geen van de vijf liep tegen zijn rondes aan.

**Wat de uitkomst betekent voor X2 en X8** (vervalregels in het plan):

- X0's regel "Lex maakt alle twintig ketens rond, dan vervallen X2 en X8" geldt niet: 9 van 20.
- **X2 vervalt niet.** Zijn vervalregel is "het model kiest zijn anker al goed en de rondes zijn niet het probleem". Het
  anker is bij 7 van 20 het eerste doel, het kost meestal twee rondes om het te raken, en de rondes zijn de kosten. X2a
  (de ankerstap in code) mikt precies op de vragen die de regeling of het artikel noemen; X2b (de omgevingstool) op de
  gemiste verbindingen (inkomende verwijzing, peildatum, wetsgeschiedenis), die Lex nu niet zelf legt.
- **X8 is nu niet nodig.** Zijn voorwaarde is "één agent krijgt een brede ketenvraag niet rond binnen zijn rondes". De
  brede ketens breken op de keuze van de verbinding, niet op de rondes; de enige beurt op de limiet (BK-02) is een keten
  over twee lagen. X8 wacht op de meting na X2.

**Grenzen.**

- *Eén run.* Annotatieruns van dezelfde bepaling spreiden sterk; een enkele keten kan bij een tweede run anders uitvallen.
  De richting (de helft rond, het anker in ronde 2–3, ±300k per beurt) is een signaal, geen getal om op te sturen.
- *De verwachtingen zijn concept.* Een schakel die één bepaalde uitspraak vraagt (BK-07, BK-09, BK-17: de oudste, voor
  een stabiele meting zonder model), mist als Lex een andere relevante uitspraak noemt; dat is twee keer *verwant*. BK-20
  vraagt art. 16 Awir waar art. 21 ook over herziening gaat. Bij een leemte vraagt de set dat Lex zegt dat er niets
  is: in BK-19 noemt Lex twee standpunten over art. 67a AWR en zegt hij niet dat er bij art. 67f geen is (gemist).
- *De herkenning is na het lezen één keer bijgesteld*: het leemtepatroon trof eerst ook "standpunten … geen wet en
  geen rechtspraak" (BK-19); nu moet "geen" vóór het standpunt staan. De andere patronen zijn ongewijzigd.
- *BK-15 en BK-16 zijn zonder het document niet te beantwoorden*: de vraag noemt het artikel niet, het fictieve document
  wel. Lex vraagt terug welk artikel bedoeld is (BK-15, 37k tokens) of zoekt in de kennisbank (BK-16). Hun schakels
  *vervallen* en *wetsgeschiedenis* zijn dus niet echt gemeten; een volgende versie van de set laadt het document of
  noemt het artikel in de vraag.
- *De kennisbank op acceptatie* heeft de stukken van de meting van 3 december (onder meer een werkinstructie over uitstel
  van betaling). BK-13 vond die; of zij het artikel noemt zoals het fictieve stuk, is niet gemeten.
- *De opname* is het bewaarde bericht, door subagents uit `GET /api/gesprekken/<id>` overgenomen; een deel van de
  antwoordteksten is overgetypt en daarna tegen het origineel gecontroleerd op de punten die de score bepalen.
- *Het budget.* De meting bracht het gedeelde account op acceptatie van 6,68M naar 13,20M van de 10M per week: het is
  geblokkeerd tot de reset (6 december). De twintig beurten liepen parallel; een volgende run van deze set (±6–7M) vraagt
  eerst een reset of een hoger budget, en loopt in porties met een controle van het verbruik tussendoor.
