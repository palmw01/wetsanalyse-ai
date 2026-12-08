# Nameting: Lex vult het scenario aan (fase 5c), na de fixronde

9 december 2026, acceptatie, commit `859bf6ff` (bundel #2232, fixes uit #2231). Licht regime: één run, dezelfde opzet als
[de meting van 8 dec](../scenario-aanvullen-2026-12-08/README.md).

## Opzet

Het werkgebied van 8 dec bestond niet meer. Een vers werkgebied
(`acc-test-2026-12-09-scenario-aanvullen-nameting`) is via de BFF opgebouwd zoals in `opzet.mjs` van 8 dec:

- vier bronselecties uit de Invorderingswet 1990 (art. 3 lid 1, 9 lid 1, 11 en 12 lid 1, rol *analyseren*);
- het happy scenario *Aanslag tot aanmaning* met drie stappen, zonder rechtsgevolgen.

Daarop dezelfde beurten als op 8 dec, en ten slotte nog een keer in een nieuw gesprek.

| Beurt | Modelstap | Tokens |
|---|---|---|
| 01 *Vul het scenario aan uit de analyse* | ja | 2.051 |
| 02 antwoord S01.1 (getypt) | nee | 0 |
| 03 antwoord S01.2 (getypt) | ja | 2.038 |
| 04 antwoord S01.3 (keuze van een markering) | nee | 0 |
| 05 opnieuw, in een nieuw gesprek | nee | 0 |

Totaal **4.089 tokens**: de delta van het accountverbruik is gelijk aan de som van de `meting`-events. Op 8 dec was dat
3.687. De invoer per modelstap groeide met ±220 tokens door de langere methodetekst.

## De vijf bevindingen van 8 dec

1. **Een kandidaat die niet bij de vraag past: opgelost.** Bij S01.1 biedt het model de taakbepaling uit art. 3 lid 1
   niet meer aan. Zie wel A hieronder.
2. **De samenvatting telt na het aanvullen nog gaten: opgelost.** De tweede ronde zegt dat bij 3 stappen de
   rechtsgevolgen er staan, door de jurist gegeven, en dat de analyse daar nog het dragende rechtsfeit of de relatie mist.
   Er komt geen vraagkaart en de beurt kost 0 tokens.
3. **Een relatieve teller: opgelost.** De kaarten tellen 1/3, 2/3 en 3/3 (op 8 dec 1/3, 1/2 en 1/1).
4. **Eén kaart met twee vragen: opgelost.** Alle drie de kaarten stellen één vraag.
5. **Een voorstel stond als *geanalyseerd*: opgelost in de api.** De verwijzing draagt `voorstel: true` naast
   `stand: "geanalyseerd"`, en `frontend/lib/scenario.ts` toont dat als "(markering nog een voorstel)". De schermen zijn
   niet in de browser bekeken.

## Nieuwe bevindingen

- **A. Mogelijk te streng: geen kandidaat meer, ook waar er een past.** Bij S01.3 bood het model op 8 dec de markering
  bij art. 12 lid 1 (het dwangbevel) aan, en die paste toen. Nu is `opties` leeg, terwijl de markering wel in het aanbod
  van de code zat. Er zijn 0 verzonnen kandidaten, maar ook 0 aangeboden in 2 modelstappen. Eén run is te weinig om te
  zeggen of de nieuwe instructie het aanbod structureel onderdrukt.
- **B.** Beurt 04 is kunstmatig: de keuze is rechtstreeks als `intake_actie` gestuurd, omdat de kaart haar niet aanbood.
  Dat toetst de api-kant van punt 5, niet de weg van de jurist.
- **C.** In de acceptatie-MCP geeft een `intake_actie` zonder `stap` een 422, nadat het vraagbericht al is bewaard. Dat
  is ongemak in de testopzet, geen fout van Lex.
