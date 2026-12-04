# Lex Bench, meetas bronketen: ketens van bronnen over de lagen

Soort: *meting* (referentie) · 4 december 2026 · stap X0b van
[`plan-kennis-retrieval.md`](../../architectuur/plan-kennis-retrieval.md) §6 · inventaris van de bestaande sets:
[`../inventaris-evalsets.md`](../inventaris-evalsets.md)

Twintig ketenvragen (`BK-01` t/m `BK-20`) in [`set.json`](set.json). Elke vraag heeft een verwacht pad: per schakel de
bron waar Lex moet uitkomen (een id in de vorm van plan §3.2), de soort verbinding (§3.3) en de aanroepen van de
getypeerde toollaag die die schakel in code leggen. De acht ketensoorten van het plan komen elk twee tot vier keer voor:
delegatie, beleidsregel, uitspraak, standpunt, kennisbank, vervallen, peildatum en leemte.

**Waarom een eigen meetas.** In [`plan-lex-bench.md`](../../architectuur/plan-lex-bench.md) §8 en §12 is `keten` de
keten van *stappen* (bronnen → annotaties → begrippen → regels). Deze set meet een keten van *bronnen* over de lagen van
de kennis. Dezelfde casusvorm (`niveau`, `gebruik`, `verwachting`, `tags`), een eigen naam.

**Verwachting: concept.** Opgesteld uit de graaf en de connectors van 4 december 2026, door niemand vastgesteld. Een
verwachte id is een feit uit de bron (een grondslag uit de WTI, een koppeling van LiDO, een standpunt uit de index), geen
juridisch oordeel; dat een uitspraak een artikel "toepast" zegt LiDO, niet wij.

**Fictieve documenten.** BK-13 en BK-14 (kennisbank) en BK-15 en BK-16 (een eigen document dat een vervallen artikel
noemt) gebruiken een fictief stuk. Dat staat niet in de repo: het veld `fictief` beschrijft wat het stuk noemt en waar.
Wie de keten met de api meet, maakt het stuk naar die beschrijving en laadt het in de kennisbank of als bijlage.

## Meten

Zonder model (de bovengrens van wat de tools in code bereiken), tegen een graaf en de connectors:

```bash
cd tools/graph-qa && uv run python -m eval.bronketen --naar <naam>
```

Dat schrijft `docs/architectuur/metingen/bronketen-<datum>-<naam>/` met `opname.json` (per aanroep en pagina alleen
welke id's uit de set erin stonden), `uitslagen.json` en `rapport.md`. Herscoren zonder graaf:
`uv run python -m eval.bronketen --herscoor <opname.json>`. De test `tools/graph-qa/tests/evals/test_bronketen.py` toetst
de vorm van de set, de scorer en dat elke bewaarde opname dezelfde uitslagen geeft.

Met Lex: dezelfde twintig vragen op acceptatie, één beurt per keten in een eigen gesprek, met de maten die zonder model
leeg blijven (het juiste anker, de rang, rondes, tokens). De beurten gaan langs de acceptatie-MCP (`lex_start`); per
beurt komt het bewaarde bericht in `opname-lex.json` (de vorm van `eval.bronketen_lex.uit_bericht`). Of het antwoord een
schakel noemt, ziet de scorer aan de id in de doelen en bronnen of aan de patronen in [`herkenning.json`](herkenning.json):

```bash
cd tools/graph-qa && uv run python -m eval.bronketen_lex docs/architectuur/metingen/bronketen-<datum>-met-lex
```

De nulmeting (4 december 2026) kostte 6,53M tokens met cache, 326k per beurt: meer dan het tokenbudget van één account
per week naast ander werk. Draai een volgende run in porties en kijk tussendoor naar het verbruik.

## Een nieuwe versie

Verandert een verwachting of een aanroep, dan is dat een nieuwe `versie` en een nieuwe meting: de test eist dat een
bewaarde opname bij de huidige set hoort.
