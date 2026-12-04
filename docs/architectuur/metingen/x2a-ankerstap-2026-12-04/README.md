# X2a ankerstap – meting op acceptatie (4 dec 2026)

Soort: *meting* · Spoor X, X2a (plan [`../../plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6 X2)

## Wat

De ankerstap (`tools/graph-qa/agent/anker.py`) met de meetvlag `ChatRequest.ankerstap` aan en uit, op dezelfde code. De
meetvlag gaat voor de straatvlag `ANKERSTAP`, dus het maakt niet uit of de infra-deploy daarvoor al gedraaid had.

- **Code:** master `0a1d236b` (bundel #2109), op acceptatie uitgerold, rooktest groen.
- **Model:** `claude-sonnet-4-6`, profiel `centraal` `2e5dcee65bed`, voorvoegsel `tools_hash 61b232da1218` /
  `system_hash e86efca3c59f` in alle vier beurten. Met de vlag aan bleef het voorvoegsel dus gelijk.
- **Vragen:** E03 en E09 uit de golden set van de centrale agent (`tools/graph-qa/eval/golden_centrale_agent.jsonl`). Beide
  noemen een bepaling met haar regeling.
- **Opzet:** één beurt per gesprek (`acc-test-x2a · …`), na elkaar, één run per vorm. Daarna zijn de gesprekken
  opgeruimd. Gegevens staan in [`opname.json`](opname.json).
- **Plafond:** 1M tokens. Het verbruik ging van 408.367 naar 1.258.173, dus 849.806 voor deze vier beurten. Een keten
  uit de ketenset kost in de nulmeting 158–176k (BK-09, BK-19). Daarom zijn de ketens **niet** gemeten.

## Uitkomst

| Vraag | Anker | Rondes | Toolaanroepen | Eerste doel | Tokens (som) | Oordeel | Goed-criterium |
|---|---|---|---|---|---|---|---|
| E03 | aan | **3** | 4 | ronde 1: `get_artikel` Iw 24 | **115.166** | gegrond | ja |
| E03 | uit | 4 | 5 | ronde 1: `list_regelingen`, Iw 24 pas in ronde 2 | 158.302 | gegrond | ja |
| E09 | aan | 8 | 11 | ronde 1: Iw 11 en Awb 4:112 | 311.841 | gegrond | ja |
| E09 | uit | 7 | 8 | ronde 1: Iw 11 en Awb 4:112 | 264.497 | gegrond | ja |

**E03 gedraagt zich zoals verwacht.** Zonder anker zoekt Lex eerst welke regelingen er zijn (`list_regelingen`, 62
treffers en er is meer). Met anker leest hij in ronde 1 meteen artikel 24 en volgt hij de verwijzingen. Dat scheelt één
ronde, één aanroep en 43k tokens (−27%). Het antwoord noemt in beide vormen alle verwijzingen uit het goed-criterium:
Faillissementswet, Vpb, Awb 4:93 en art. 9.

De som telt cache lezen en schrijven samen. De koude cache van E03-aan (de eerste beurt van de meting) verandert de som
dus niet, wel de gewogen prijs.

**E09 laat geen effect zien.** Ook zonder anker begint Lex met beide bepalingen in ronde 1. De vraag noemt ze met
volledige namen, en Lex vond beide BWB-id's zonder zoekstap. De rondes daarna zijn in beide vormen uitweiding: hoe de Iw en de
Awb zich tot elkaar verhouden (art. 2 en 3 Iw, 4:117 Awb, art. 12 Iw). Het verschil (8 tegen 7 rondes, +47k tokens)
past bij de spreiding van één run, en het anker zegt over die uitweiding niets. Beide antwoorden halen het
goed-criterium (twee weken na dagtekening tegenover de dag na toezending, en 4:112 lid 2) en zijn gegrond.

**Wat het blok kost.** Het deel *beurtcontext* van de laatste ronde was met anker 476 groter bij E03 (3333 tegen 2857)
en 162 bij E09 (2970 tegen 2808). Dat staat in elke ronde, ná het cachepunt, en is klein naast een ronde die wegvalt
(~33–40k).

## Wat niet gemeten is

- **De ketenset.** Het plafond van 1M was na vier beurten op. De ketens die een regeling bij naam noemen, zijn het
  logische vervolg. In de nulmeting begonnen die met zoeken (BK-09: eerst `list_regelingen`, BK-19: eerst
  `search_wetgeving`), net als E03. Twee ketens kosten samen ~350k.
- **De logregel `anker`.** `logs_zoek` heeft op deze machine geen Grafana-toegang. Dat het blok in de beurt stond, blijkt
  uit twee dingen: de groei van de beurtcontext en, bij E03, de eerste aanroep.
- **Spreiding.** Er is één run per vorm gedaan. Het verschil bij E03 (een hele ronde die het model zonder anker nodig had
  om de regeling te vinden) is een mechanisme. Het verschil bij E09 is ruis.
- **Begrip, stuk en bijlage als anker.** Geen van beide vragen noemt die; ze zijn alleen in de suite getoetst
  (`tests/centrale_agent/test_ankerstap.py`).

## Besluit (voorstel)

- De ankerstap blijft. Hij werkt waar het model anders eerst zoekt naar de regeling, wat volgens de nulmeting
  (X0b, eerste doel 7 van 20) de gewone gang is. Waar het model zelf al raak begint, kost hij een paar honderd tokens.
- De proefvlag `ANKERSTAP` op acceptatie aanzetten met een infra-deploy. Dat staat in de workflow en wacht op de
  eigenaar.
- Het vervolg is BK-09 en BK-19 met de ankerstap aan, tegen de nulmeting, binnen een nieuw plafond van ~400k.
- X2b (de tool *omgeving*) staat hier los van. E09 laat zien dat de rondes ná het anker de kosten maken.
