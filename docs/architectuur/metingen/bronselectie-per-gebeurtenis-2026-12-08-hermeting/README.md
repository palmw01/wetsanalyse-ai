# Bronselectie per gebeurtenis (2c-3) – hermeting na de fix, 8 december 2026

Soort: *meting*. Code: `03e216bc` (bundel #2185, met de fix #2183) op acceptatie, zoekversie `zbcbcb20db6e1`. Eén run,
via de acceptatie-MCP. Gegevens: [`uitkomst.json`](uitkomst.json). Eerste meting:
[`bronselectie-per-gebeurtenis-2026-12-08/`](../bronselectie-per-gebeurtenis-2026-12-08/README.md).

## Vraag

De eerste meting zag de recall dalen van 18/24 naar 13/24. De oorzaak: een stapgebeurtenis verving de gebeurtenis van
het werkgebied en vond zelf bijna niets. De fix (#2183) zet de gebeurtenis van het werkgebied daarom altijd achteraan.
Is de bronselectie met koppelingen nu minstens zo goed als het nulpunt?

**Klaar als** (voorstel in #2181):
- de recall met koppelingen is minstens 18/24;
- de pool zakt niet onder het nulpunt (19 in de eerste meting);
- een stap die zelf niets vindt, valt voor haar deelvraag terug op het nulpunt.

## Opzet

Gelijk aan de eerste meting:
- **Casus.** LB-02 *Kwijtschelding voor particulieren*, met hetzelfde dossier, dezelfde vier deelvragen, hetzelfde
  zoekbereik en de gebeurtenis *kwijtschelding*.
- **Nulpunt.** De bronselectie op dat werkgebied, zonder scenario.
- **Met koppeling.** In hetzelfde werkgebied hetzelfde scenario met vier stappen:
  - S01.1 *verzoek om kwijtschelding* → deelvraag 3;
  - S01.2 *vaststellen van de betalingscapaciteit* → deelvraag 1;
  - S01.3 *vaststellen van het vermogen* → deelvraag 2;
  - S01.4 *administratief beroep tegen de afwijzing* → deelvraag 4.

  Daarna een nieuwe bronselectie. De invoer veranderde (`Id46403…` → `I8d4822…`), dus Lex zocht opnieuw.

Beide runs draaiden op de nieuwe zoekversie. De maat is dezelfde: de kandidaten per deelvraag tegen de verwachte
bepalingen van die deelvraag, exact.

## Uitkomst

| deelvraag | verwacht | nulpunt | met koppeling | uit de pool (nul → met) |
|---|---|---|---|---|
| 1. inkomen | 7 | 5 | 5 | 5 → 4 |
| 2. auto, spaargeld | 6 | 6 | 6 | 8 → 7 |
| 3. aanvragen, inning | 5 | 3 | 3 | 2 → 2 |
| 4. afwijzing | 6 | 4 | 4 | 6 → 7 |
| **samen** | **24** | **18 (0,75)** | **18 (0,75)** | **21 → 20** |

Precisie (exact): 18/31 = 0,58 zonder koppeling, 18/32 = 0,56 met koppeling.

Ter vergelijking, de eerste meting (vóór de fix): 18/24 → 13/24, precisie 0,56 → 0,42, pool 19 → 1.

- **De pool blijft.** Met koppeling kwamen 20 kandidaten uit de pool, tegen 21 in het nulpunt en 1 in de eerste meting.
  Elke kandidaat draagt `gebeurtenissen` met de stapgebeurtenis.
- **De verschillen per deelvraag liggen bij de modelstap, niet bij de pool.** In beide varianten kiest het model uit de
  kandidaten (`Zoekprofiel.model_kiest`), en het koos licht andere wetstermen:
  - Deelvraag 1: met koppeling kwamen Uitv.reg. art. 10, 13 lid 2 en 15 lid 1 erbij, en vielen Leidraad 26.2.10 en
    26.4.4 en Uitv.reg. 16 lid 2 weg. Er werd evenveel gevonden: art. 10 kwam erbij, 26.2.10 viel weg.
  - Deelvraag 2: Uitv.reg. 12 lid 5 werd art. 11.
  - Deelvraag 3: Leidraad artikel 26 kwam erbij, als ruis.
  - Deelvraag 4: Uitv.reg. 7 lid 1 werd Leidraad 26.4.7. Art. 7 lid 1 is hier niet verwacht.
- **Nog gemist met koppeling**:
  - Uitv.reg. 7 lid 1, bij deelvraag 1 en bij deelvraag 3;
  - Leidraad 26.2.10, bij deelvraag 1;
  - Leidraad 26.1.3, bij deelvraag 3;
  - Leidraad 26.1.6 en 26.1.7, bij deelvraag 4.

  Het nulpunt mist dezelfde bepalingen, op één na: daar ontbreekt Uitv.reg. art. 10 in plaats van Leidraad 26.2.10.
  Dit is de grens van de bronselectie zelf, geen effect van 2c-3.
- **Verbruik.** Het account ging van 669.912 naar 801.952 tokens (+132.040), voor beide runs samen. Het account is
  gedeeld, dus dit is een bovengrens.

## Oordeel

**De fix werkt, en 2c-3 is af.**
- De recall met koppeling is gelijk aan het nulpunt: 18/24.
- De pool blijft (20 tegen 21).
- De precisie verschilt binnen de spreiding van de modelstap: 0,56 tegen 0,58.

Een stap die zelf niets vindt, valt terug op de pool van het werkgebied. Dat bewijst de test in #2183 precies; hier zie
je het als een pool van dezelfde orde.

Winst laat deze casus niet zien. Bij LB-02 vinden de stapgebeurtenissen weinig dat de gebeurtenis *kwijtschelding*
niet al vond. Of een stap met een eigen, rijkere pool helpt, vraagt een casus waarin de stappen andere bepalingen raken
dan de gebeurtenis van het werkgebied. Dat is geen voorwaarde om 2c-3 af te ronden.

Opgeruimd: het proefwerkgebied en de twee gesprekken (`acc-test-2026-12-08-hermeting`).
