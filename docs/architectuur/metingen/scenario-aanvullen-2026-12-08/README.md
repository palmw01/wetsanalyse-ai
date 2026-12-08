# Lex vult het juridisch scenario aan (fase 5c, G10e), meting op acceptatie

Soort: *meting*, licht (één run) · 8 december 2026 · Code: bundel 215 (#2224), master `1a42358e` (#2223, fase 5c, en
#2222, fase 5e). Model van de stap `scenario_verband`: `claude-sonnet-4-6` (het standaardprofiel). Plan:
[`plan-methode-gaten-fase5.md`](../../plan-methode-gaten-fase5.md) §5c.

## Opzet

Het scenario van de 4d-meting ([`regie-scenario-2026-12-08`](../regie-scenario-2026-12-08/README.md)) opnieuw opgebouwd,
nu zonder rechtsgevolgen, zodat elke stap een gat heeft.

1. **Opzet** (`opzet.mjs`, `opzet.json`): een vers werkgebied *acc-test-2026-12-08-scenario-aanvullen* met vier
   bronselecties uit de Invorderingswet 1990 (art. 3 lid 1, 9 lid 1, 11 en 12 lid 1, rol *analyseren*) en het happy
   scenario *Aanslag tot aanmaning* (herkomst jurist), met per stap de bronnen:
   - S01.1 *De inspecteur legt een aanslag inkomstenbelasting op*: art. 3 lid 1 en 9 lid 1;
   - S01.2 *De betalingstermijn verstrijkt zonder betaling*: art. 9 lid 1;
   - S01.3 *De ontvanger zendt een aanmaning*: art. 11 en 12 lid 1.

   De markeringen in de graaf waren er al (gedeelde lagen). Van de klasse Rechtsbetrekking: één in art. 3 lid 1 en één in
   art. 12 lid 1, allebei nog voorgesteld; art. 9 lid 1 en art. 11 hebben er geen. Het stapvoorstel van 5b gaf drie gaten
   (`geen_rechtsfeit`), geen voorstel.
2. **De beurten** (`beurt.mjs`, `01`–`05`): *Vul het scenario aan uit de analyse* in een gesprek in het werkgebied, en
   daarna elke vraagkaart beantwoorden als jurist. Per beurt de tekst, de kaart, het artefact, het `meting`-event en de
   delta van het accountverbruik direct voor en na de beurt (5e mat tegelijk op hetzelfde account).
3. **De eindstand** (`eind.mjs`, `eind.json`): het scenario met zijn revisies, het stapvoorstel en per bepaling het aantal
   relaties.

Het criterium, vóór de run: geen verzonnen kandidaat; een modelstap alleen bij een gat met markeringen in de stapbronnen;
een antwoord wordt een concept in de revisie en nooit een relatie in de laag; zonder gat 0 tokens.

## Uitkomst

| Beurt | Wat | Modelstap | Tokens (in + uit) | Duur |
|---|---|---|---|---|
| 01 | *Vul het scenario aan uit de analyse*: artefact `scenario`, vraag bij S01.1 | ja | 1.843 (1.728 + 115) | 11 s |
| 02 | Antwoord S01.1 (getypt); vraag bij S01.2 uit code (geen markeringen) | nee | 0 | 3 s |
| 03 | Antwoord S01.2 (getypt); vraag bij S01.3 | ja | 1.844 (1.733 + 111) | 8 s |
| 04 | Antwoord S01.3 (de kandidaat); geen gat meer | nee | 0 | 5 s |
| 05 | Opnieuw *Vul het scenario aan* in een nieuw gesprek | nee | 0 | 1 s |

Samen **3.687 tokens** voor drie stappen. De delta van het account was per beurt gelijk aan de telling van de beurt zelf.

- **Stappen gevuld: 3 van 3.** Elke stap kreeg een rechtsgevolg *ontstaat* en dezelfde rechtsbetrekking in de toestand
  erna. S01.3 draagt de markering van art. 12 lid 1 als verwijzing (`bestaat: true`, stand *geanalyseerd*); de twee
  getypte antwoorden staan als tekst (*nog niet geanalyseerd*).
- **Gaten over: 0 voor deze route.** Na beurt 04 zegt Lex "Er staat geen stap meer open", en beurt 05 stelt geen vraag.
  Het gat `geen_rechtsfeit` van 5b blijft wel staan: de stap heeft nog geen rechtsfeit (zie bevinding 2).
- **Is de vraag terecht? 3 van 3.** Bij elke vraag had de stap een gat en geen rechtsgevolg. Bij S01.2 (geen
  Rechtsbetrekking in de stapbron) stelde de code de vraag zelf, zonder model en zonder kandidaten. De vragen bij
  S01.1 en S01.3 kwamen van het model.
- **Verzonnen kandidaten: 0.** Elke aangeboden optie was een bestaande, actuele markering van de klasse Rechtsbetrekking
  uit de stapbronnen (`bc95b3a2…` bij S01.1, `880006c4…` bij S01.3). Passend: 1 van 2 (bevinding 1).
- **Concept in de revisie, niets in de laag.** Het scenario ging van revisie 1 naar 4, één `scenario-gewijzigd` per
  antwoord, status *concept*. De relaties in de vier bepalingen waren voor en na de run 0, 10, 6 en 0.
- **Zonder gat 0 tokens:** beurt 05.

## Bevindingen

1. **De kandidaat bij S01.1 past niet bij de vraag.** Het model vraagt naar "een betalingsverplichting van de burger
   jegens de ontvanger" en biedt als enige optie "De ontvanger is belast met de invordering van de rijksbelastingen"
   (art. 3 lid 1). Dat is een taak van de ontvanger, niet de belastingschuld. De toets van de code doet wat hij moet (het
   id bestaat), maar of de kandidaat past, toetst hij niet. De jurist typte het antwoord zelf. Mogelijke verbetering: de
   instructie zegt dat het model geen kandidaat noemt die niet past, en geen optie is beter dan een verkeerde.
2. **De samenvatting telt na het aanvullen nog drie gaten.** Beurt 05 zegt "Van de 3 stappen vult de analyse er 0 …
   Bij 3 stappen zegt de analyse (nog) niets of niet genoeg", terwijl elke stap een rechtsgevolg van de jurist heeft. De
   zin komt uit de telling van 5b (`met_gat`), die op het rechtsfeit let. De zin klopt letterlijk (de *analyse* vult
   niets), maar zegt niet dat de jurist de rechtsgevolgen al gaf en dat het rechtsfeit nog openstaat.
3. **De teller op de kaart is relatief.** Nr en totaal waren 1/3, 1/2 en 1/1: het totaal is wat nog openstaat, zodat de
   eerste vraag altijd nr 1 is. Bij een scenario met veel stappen ziet de jurist niet hoe ver hij is. Absoluut tellen
   (2 van 3) vraagt het aantal gaten bij de start.
4. **De vraag bij S01.3 is een dubbele vraag** ("… een bevoegdheid om een dwangbevel uit te vaardigen, of vindt die
   bevoegdheid haar grondslag al eerder?"). Het antwoord kon gewoon, maar een kaart met één keuze vraagt één vraag.
5. **Beide kandidaten waren nog voorstellen** (lifecycle *voorgesteld*). Dat is toegestaan (actueel, niet afgewezen),
   maar een verwijzing naar een onbeoordeelde markering staat nu als *geanalyseerd* in het scenario.

## Gegevens

- **Werkgebied:** `300ee695-5487-4c93-a142-de8ba7d3e861`, scenario `66ff039c-0e84-406f-8b3b-982fc71d9184`, gesprekken
  `f7ba85c2b33743e6` (01–04) en `e6327ed7005f4a9b` (05); opgeruimd met voorvoegsel `acc-test-2026-12-08-scenario-aanvullen`.
  Een eerste opzet (`f9c7e550-…`) strandde op een ongeldige stapsoort en is meteen opgeruimd.
- **Bestanden:** `opzet.json`, `01-vraag.json` t/m `05-geen-gat.json`, `eind.json`. Scripts: `opzet.mjs`, `beurt.mjs`,
  `eind.mjs` (met `WETSANALYSE_ACC_URL` en `WETSANALYSE_ACC_TOKEN` uit de omgeving, en de acceptatie-MCP gebouwd).
