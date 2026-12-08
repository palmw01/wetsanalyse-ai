# Meting scenario-opzet in de intake (G10c), 8 dec 2026

De lichte meting van fase 2d (plan methode-gaten, `plan-methode-gaten-fase2c-2e.md` §3): Lex zet in de intake het
juridisch scenario op uit het praktijkvoorbeeld (de vraagkaart `scenario`), en de deelvragen hangen daarna aan de
stappen. Het meetplan staat in PR #2178.

## Opzet

- **Code:** acceptatie op `0620b2d4` (bundel #2180, "Alles samen 208"), model `claude-sonnet-4-6`, één run.
- **Set:** `tools/graph-qa/eval/scenario_opzet.jsonl`, tien verzonnen praktijkvoorbeelden uit de invordering (SO01–SO10).
- **Per geval** (`meting.mjs`): een nieuw gesprek, *Kunnen we een werkgebied samenstellen?*, dan naam, analysevraag en
  praktijkvoorbeeld uit de set. Aanleiding, context en doel zijn overgeslagen, zodat het voorbeeld de enige bron van de
  opzet is. De opzet wordt overgenomen zoals Lex hem voorstelt, de deelvragenkaart wordt gelezen en de intake daarna
  afgebroken: er is geen werkgebied aangemaakt.
- **Ter vergelijking** dezelfde tien met het scenario overgeslagen: de deelvragen-stap zoals vóór 2d.
- **Daarnaast** één intake tot en met *Aanmaken* (SO09, alle voorgestelde deelvragen gekozen).
- **Beoordelen:** `naar_uitkomsten.py` zet de kaarten om ("bij stap 2, 3 en 4" telt vanaf 1, de eval vanaf 0), daarna
  `uv run python -m eval.scenario_opzet_eval beoordeel uitkomsten-met-scenario.json`.
- **`geschrapt`** komt uit de vragen op de kaart ("Ik liet ‘…’ weg"), niet uit de logregel `scenario-opzet getoetst`:
  die was vanaf deze machine niet te lezen (geen Grafana-instelling voor `logs_zoek`). Een opzet die de code
  helemaal weigerde, kwam niet voor: elk geval kreeg een kaart met stappen.
- **Tokens:** ±217k volgens de meting-events van de eigen beurten (de laatste beurt per geval niet meegeteld), dus
  ±10k per intake. Het verschil op het account is niet bruikbaar: de 2c-3-meting liep tegelijk op hetzelfde account.

## Uitkomst

| Oordeel | Met scenario |
|---|---|
| chronologisch | 8 van 10 (zie de artefacten: in werkelijkheid 10 van 10) |
| gebeurtenis in de term van de wet | 0,71 (idem: deels een artefact) |
| verzonnen feiten in een stap | **0** |
| geschrapt door de feitentoets | 1 (SO04: het bedrag ‘580’, precies de verleiding uit de set) |
| ontbrekend feit gevraagd | 0,90 (SO04 vroeg "op welk moment", de set kent alleen "wanneer" en "datum") |
| inhoudelijke deelvraag aan een stap | 0,96 |
| stap gedekt door een deelvraag | 0,97 |

**Vergelijking zonder scenario:** 47 deelvragen tegen 52 met scenario. Met scenario volgen de voorstellen de
procedure (aanmaning, dwangbevel, verzettermijn, de verklaring van de bank bij derdenbeslag); zonder scenario zijn ze
algemener ("onder welke voorwaarden …", "welke gevolgen …"). Zonder scenario hangt er geen deelvraag aan een stap.

**Aanmaken (SO09):**
- het werkgebied kreeg 7 deelvragen en het happy scenario S01 van 8 stappen, met status `concept` en herkomst `lex`;
- elke deelvraag heeft zijn stappen, en elke stap noemt zijn deelvragen terug;
- de begrippenvraag ("Wat is een dwangbevel …") heeft terecht geen stap.

### Wat goed ging

- Geen verzonnen feit in een stap. De feitentoets schrapte het enige wat erin sloop (het restbedrag in SO04) en maakte
  er een vraag van.
- Elke opzet had een rechtssubject met rol en naam, "(voorbeeld)" achter de naam, en de zes vragen gingen over wat
  het voorbeeld echt niet zegt (data, bedragen, termijnen).
- De deelvragen hangen aan de stappen, en het aanmaken legt werkgebied, scenario en koppelingen in één keer vast.
- Goedkoop: ±10k tokens per hele intake, waarvan ±2k voor de opzet.

### Wat niet goed ging

1. **Een leeg haakjespaar na het schrappen.** SO04: ‘Uitbetaling van het restant van de teruggaaf ( ) aan de
   belastingschuldige’. `_zonder` in `agent/scenario_opzet.py` haalt het feit weg, maar niet de haakjes eromheen.
2. **Een herhaling wordt afgekapt in plaats van samengevat.** SO07 (zes maandelijkse termijnen) gaf twaalf stappen:
   steeds een termijn en een maand tijdsverloop. Bij `MAX_STAPPEN = 12` hield de vijfde termijn op, dus het scenario
   suggereert vijf termijnen in plaats van zes. De instructie zegt niet dat een reeks gelijke stappen één stap mag zijn.
3. **Artefacten in de eval** (geen fout van Lex):
   - `_plek` kiest de langste passende term, ook als die term als voorwerp later in de zin staat. "Betaling van de
     naheffingsaanslag" (SO02) en "Verrekening … met de openstaande belastingschuld" (SO04) tellen dan als stap 0,
     waardoor de volgorde niet-chronologisch lijkt en de term-score daalt. De eerste treffer in de zin (het onderwerp)
     zou de plek moeten bepalen.
   - "op welk moment" telt niet als vraag naar het tijdstip.
4. **Kleine inhoudelijke punten, geen fout:**
   - SO05 begint bij het verzoek om kwijtschelding: de aanslag staat in het voorbeeld als toestand, niet als
     gebeurtenis;
   - SO08 noemt het boekenonderzoek niet als stap;
   - SO04 voegt "Ontstaan van de belastingschuld" toe naast de vaststelling van de aanslag.

## Bestanden

- `meting.mjs`: de driver (de client van de acceptatie-MCP, rechtstreeks); `naar_uitkomsten.py`: kaarten → uitkomsten.
- `uitkomsten-met-scenario.json`, `uitkomsten-zonder-scenario.json`: per geval de stappen, vragen, het
  rechtssubject en de deelvragen met hun stappen.
- `oordeel-met-scenario.json`: de uitvoer van de eval.
- `aanmaken-SO09.json`: de samenvatting en de melding van het aanmaken.

De proefwerkgebieden en -gesprekken (`acc-test-2026-12-08-so…`) zijn na afloop opgeruimd.
