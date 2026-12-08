# Lichte meting intake met startactiviteiten (G8, fase 4e), 8 dec 2026

De lichte meting van deel 4e uit `plan-methode-gaten-fase4.md` §8. De intake heeft een vraagkaart erbij gekregen
(*typologie*) en bewaart nu codes. Gemeten is één run.

## Opzet

- **Code:** acceptatie op `8f085c14` (bundel #2207), model `claude-sonnet-4-6`, één intake met de acceptatie-MCP.
- **Verloop:** *Kunnen we een werkgebied samenstellen?*, en daarna alle dertien kaarten op volgorde:
  - aanleiding *Een wetswijziging raakt een bestaand proces*, gekozen als optie;
  - context als vrije tekst;
  - doel: twee van de drie opties die Lex vooraf aanvinkte;
  - typologie *Een wijziging van regelgeving en haar gevolgen*;
  - een analysevraag uit de voorstellen;
  - praktijkvoorbeeld en scenario overgeslagen;
  - drie van de zes voorgestelde deelvragen;
  - *buiten* overgeslagen;
  - de Invorderingswet 1990 als regeling;
  - de gebeurtenis als vrije tekst;
  - *Aanmaken*.
- **Nagelopen:** het werkgebied, met `GET /api/werkgebieden/<id>`. Daarna is het opgeruimd.

## Uitkomst

- **De codes blijven bewaard:**
  - `aanleiding_code`: `wetswijziging`;
  - `doel_codes`: `aanpassen_geautomatiseerd`, `traceerbaar`;
  - `typologie`: `wetswijziging_impact`.

  De tekstvelden *aanleiding* en *doel* staan er ook, naast de codes.
- **Het advies volgt de tabel van M03:** `activiteiten_advies` geeft alle activiteiten (1a–6) bij de aanleiding
  *wetswijziging*, zoals in `startactiviteiten.json`. `activiteiten` is nog leeg: niemand heeft gekozen. Er zijn geen
  afwijkingen.
- **De typologie-kaart:** is overslaanbaar en zegt dat het advies alleen uit de aanleiding volgt (besluit #2205).
- **De doelkaart** vinkt vooraf drie doelen aan die bij de aanleiding passen.
- **Tokens:** ±10k voor de hele intake (vijf modelbeurten van 1,6–1,8k invoer). Dat is gelijk aan de meting van 8 dec
  (scenario-opzet). Kaarten zonder voorstel kosten niets.

## Bevindingen

1. **De samenvattingskaart toont de typologie niet.** In de samenvatting staan aanleiding en doel als tekst, maar
   geen typologie. Daardoor ziet de jurist vóór *Aanmaken* niet wat er bij de typologie wordt vastgelegd. Na het
   aanmaken staat de typologie wel in het werkgebied (`typologie` in het event `werkgebied_aanmaken`). (4e)
2. **De scenariokaart spreekt zichzelf tegen na een overgeslagen praktijkvoorbeeld.** De tekst zegt "Uit het
   praktijkvoorbeeld maak ik een eerste opzet …", terwijl de toelichting zegt dat er zonder voorbeeld geen scenario
   komt. Dit komt uit fase 2d, niet uit 4e.
3. **De gebeurteniskaart vult *dwanginvordering* voor** bij een werkgebied over betaling in termijnen, en dat past
   niet. De voorstellen komen uit de koppen van de regeling; *Invordering in eerste aanleg* staat er alleen als
   omschrijving bij *invorderingsrente*. Dit bestond al vóór 4e.

Klaar-als van de lichte meting: de intake houdt de codes vast en het advies klopt. **Gehaald.** Bevinding 1 hoort bij
4e en is klein. Bevinding 2 en 3 bestonden al vóór 4e.
