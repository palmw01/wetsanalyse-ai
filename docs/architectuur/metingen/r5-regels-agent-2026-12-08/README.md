# Meting regels-agent zonder model (R5, fase 4b), 8 dec 2026

De meting van deel 4b uit `plan-methode-gaten-fase4.md` §4, volgens ADR-018 bijlage A §7.1 en §7.4.

## Opzet

- **Code:** master op `8f085c14` (bundel #2207 met 4b en 4c). Zonder model, dus nul tokens en te herhalen.
- **Set:** `tools/graph-qa/eval/regelsets/termijnen.json`, de bevroren ontwikkelset van fase 4c (B1 = A).
- **Draaien:**

  ```bash
  cd tools/graph-qa
  uv run python -m eval.regels_meting eval/regelsets/termijnen.json --naar <map>
  ```

- **Uitkomst:** `meting.md` en `meting.json` in deze map. Ze worden niet achteraf gewijzigd.

## Uitkomst

| Taak | Gemeten | Drempel (§7.4) | Gehaald |
|---|---|---|---|
| `inventariseren` | afleidingsregel recall 1,00 (precisie 0,94); rechtsbetrekking recall 0,00 (één drager, gemist); tijdsaanduiding geen in de set | ≥ 0,9 per soort | nee |
| `opstellen` | recall per veld: soort 0,67, uitvoer 1,00, invoer 0,17, gevallen 0,83, grondslag 0,67 | ≥ 0,9 per veld | nee |
| `volledigheidstoets` | recall 1,00, precisie 1,00 | recall 1,0, precisie ≥ 0,8 | **ja** |
| `uitsluiting_toetsen` | paren recall 0,33; geen kring in de set | (geen eigen drempel; §7.1) | – |

## Wat ontbreekt, per taak

1. **`inventariseren`: rechtsbetrekking.** De enige verwachte rechtsbetrekking (art. 24 lid 2 IW 1990, "De verrekening
   is ook mogelijk") komt niet in de inventaris. Bij dezelfde zin staat een afleidingsregel die wel gevonden wordt.
   `opstellen` neemt daardoor de afleidingsregel als grondslag van *bevoegdheid tot verrekening* in plaats van de
   rechtsbetrekking.
2. **`opstellen`: invoer (0,17).** Dit is de grootste afwijking. De kern neemt als invoer de letterlijke tekst van de
   gemarkeerde formuleringen ("nog maanden", "een maand", "de dagtekening van het aanslagbiljet") en niet de begrippen.
   Hij ontdubbelt niet ("een maand" vijf keer) en normaliseert lidwoorden niet. Bij drie regels (*termijnbedrag*,
   *wijze van uitbetaling*, *tijdstip van verrekening*) vindt hij geen invoer, terwijl het team er twee verwacht.
3. **`opstellen`: soort (0,67).** Twee beslisregels (*wijze van uitbetaling*, *bevoegdheid tot verrekening*) worden
   als rekenregel opgesteld.
4. **`opstellen`: gevallen en grondslag.** *Wijze van uitbetaling* krijgt 1 geval in plaats van 2. Bij *vervaldag*
   mist één grondslag-markering, en de grondslag van *bevoegdheid tot verrekening* volgt uit punt 1.
5. **`uitsluiting_toetsen` (0,33).** Bij de 12 paren die niet kloppen geeft de kern "niet vast te stellen": uit de
   tekst van de voorwaarden kan code niet afleiden of lid 5, 6 en 7 van art. 9 elkaar uitsluiten. Dat is bewust, geen
   fout in de meting: het meetscript koppelt alle 18 verwachte paren (nagegaan door sessie 4b en 4c). Hier zit de
   grens van een stap zonder model, en daarvoor is R6 bedoeld.

## Gevolg

- Volgens §7.4 blijft een taak die de drempel niet haalt uit, tot ze hem wel haalt. Op acceptatie staan
  `inventariseren`, `opstellen` en `uitsluiting_toetsen` nu nog aan. Alleen `volledigheidstoets` haalt de drempel.
- De **blinde meting** (§7.1: WA TRM H1 en een onbekend werkgebied met een reken- en een beslisregel) is niet
  gedraaid. Op de ontwikkelset worden de drempels nog niet gehaald, dus een blinde run zegt nu niets extra's, en het
  opbouwen van een blinde set kost modeltokens. Die meting volgt zodra de ontwikkelset de drempels haalt.
