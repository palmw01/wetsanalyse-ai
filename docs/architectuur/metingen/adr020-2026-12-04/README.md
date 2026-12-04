# ADR-020 F4/F5 en X4c op acceptatie: weigeringen, rondes, tokens (lichte meting)

Soort: *meting* · 4 december 2026 · [ADR-020](../../adr-020-rang-en-geldigheid.md) *Meten* · plan
[`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6, X4c · master `2160dab9` (bundel #2137: F4–F6, X4c)

## Wat

Licht regime (ADR-010, één run, gerichte set): de tijd- en rangvragen uit de ketenset van X0b
([`set.json`](../../../lex-bench/bronketen/set.json)) en één vraag uit de golden set van de centrale agent, elk in een eigen
gesprek (`acc-test-adr020 · …`) via de acceptatie-MCP, zonder werkgebied, met de bronnen die de straat aanbiedt. Na elkaar,
het verbruik vooraf en tussendoor gelezen (`GET /api/account/verbruik`), plafond 700k. De gesprekken zijn daarna opgeruimd.

| Vraag | Waarom | Route | Modelrondes | Tokens met cache | `rang_draagt_niet` | Andere weigering | Grounding |
|---|---|---|---|---|---|---|---|
| BK-17 (peildatum 1 juni 2009, uitspraken, wetsgeschiedenis) | X4c (peildatum uit de vraag), F4 (uitspraken naast de wet) | centraal + 1 subagent (`wetsgeschiedenis_lezen`) | 7 (+3 kind) | 241.381 + 32.698 = 274.079 | 0 | 1 × `genoemd_onbekend` | gegrond |
| BK-08 (HR-uitspraken bij de tekst van vóór juli 2010) | F4/F5 (uitleg naast de wet, rang 3), tijd als tekststand | centraal | 8 | 234.262 | 0 | 0 (`antwoord_extern` 2 × gevuld, 1 × omgezet) | onbepaald (alleen een lijst stukken) |
| E01 (golden set: tekst van art. 22 lid 3 Iw) | regressie, rang en geldigheid op het blok | bepalingsroute (code) | 1 | 943 | 0 | 0 | gegrond |
| **Samen** | | | 16 (+3) | **509.284** | **0** | 1 | |

Ter vergelijking, de nulmeting X0b (`d2930424`, vóór F4/F5/X4c): BK-17 250.625 tokens / 7 rondes, BK-08 157.912 / 5.
BK-08 kostte nu drie rondes meer (een `list_regelingen`, `zoek_opbouw` en twee `search_wetgeving` vóór `zoek_uitspraken`):
de vraag noemt geen datum met *op* of *per*, dus X4c deed daar niets; de extra rondes zitten in het zoeken naar het anker
(zoals X0b al liet zien), niet in een weigering. Eén run, dus spreiding is niet van verschil te scheiden.

Het account steeg in dezelfde tijd met 1.191.703: het is gedeeld met andere sessies. Het verbruik hierboven is dat van de
beurten zelf (`contextopbouw.som` van ouder en kind).

## Wat het zegt

1. **De toets `rang_draagt_niet` ging niet af** (0 in 3 beurten, 0 extra rondes). Lex zette de uitspraken in beide
   ketenvragen in `extern` (rang 3, *uitleg*) en de wet in de onderbouwing; `keten.rang` in de meting telt in BK-17 drie
   blokken van rang 3. De prompt houdt de regel dus al op deze vragen.
2. **De vervalregel van ADR-020 is op deze set vervuld**: de toets gaat nooit af én de prompt houdt de regel. Volgens de
   ADR volstaan dan F1–F3. F4 kost niets zolang hij niet afgaat (geen ronde, geen token); F5 kost ±640 tekens in het
   voorvoegsel (in de cache). **Besloten 4 dec 2026: F4 en F5 blijven, vervalregel bewust niet toegepast** (ADR-020
   *Meten*): F4 als vangnet voor de harde regel, F5 als uitleg aan het model.
3. **X4c werkt zoals bedoeld.** In BK-17 noemde de vraag de peildatum (`op 1 juni 2009`); het label van de graaftool
   bereikte het model ("de kennisgraaf heeft alleen de huidige tekst (geldig vanaf 1 oktober 2026)"), de drie uitspraken
   dragen `op_peildatum: true` met de tekststand van toen, en `finalize_node` zette er de leemte onder: "Op de peildatum
   2009-06-01 (die de vraag noemt) gold een andere tekst dan hierboven staat (BWBR0004770: de getoonde tekst geldt vanaf
   2026-10-01)."
4. **Bevinding, opgelost in dezelfde PR:** de leemte stond in de blokken, niet in de tekst van het antwoord (het
   `token`-event: wat de werkplek kopieert en bewaart). `finalize_node` maakt de tekst nu opnieuw uit de blokken als ze de
   vaste Markdown was (`tests/centrale_agent/test_peildatum_x4c.py`).
5. Niet gemeten binnen het plafond: E08 en E09 uit de golden set (eerder 190–380k per beurt) en de andere tijd- en
   rangvragen (BK-05, BK-06, BK-13, BK-14, BK-18).
