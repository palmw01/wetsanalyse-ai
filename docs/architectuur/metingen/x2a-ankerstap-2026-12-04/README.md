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
  uit de ketenset kost in de nulmeting 158–176k (BK-09, BK-19). Daarom zijn de ketens in deze ronde niet gemeten; zie *Ronde 2*.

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

## Ronde 2: twee ketens met anker (op verzoek, 4 dec)

Na de eerste ronde heb ik BK-09 en BK-19 uit de ketenset gemeten, met de ankerstap aan, één run elk. Ze zijn gescoord met
`eval/bronketen_lex.py` tegen de nulmeting ([`../bronketen-2026-12-04-met-lex/`](../bronketen-2026-12-04-met-lex/README.md)).
De gegevens staan in [`opname-lex.json`](opname-lex.json) en [`uitslagen-ketens.json`](uitslagen-ketens.json).

Van BK-09 is het bericht niet bewaard. De tekst in de opname is samengesteld uit de toelichting en de lijst met ECLI's
van het sjabloon; toolaanroepen en tokens komen uit het bericht.

| Keten | Vorm | Rondes | Aanroepen | Eerste aanroep | Juiste anker (ronde) | Pad | Tokens |
|---|---|---|---|---|---|---|---|
| BK-09 | nulmeting | 4 | 2 | `list_regelingen` | ja (2) | onderbroken | 164.401 |
| BK-09 | anker aan | **3** | **1** | `zoek_uitspraken` Leidraad | ja (**1**) | onderbroken | **115.607** |
| BK-19 | nulmeting | 6 | 10 | `search_wetgeving` + `zoek_opbouw` AWR | nee | onderbroken | 176.078 |
| BK-19 | anker aan | 17 | 23 | `search_wetgeving` + `zoek_opbouw` AWR | nee | volledig | 662.575 |

**BK-09 gedraagt zich als E03.** De vraag noemt de Leidraad Invordering 2008 bij naam. Met anker gaat Lex in ronde 1
meteen naar `zoek_uitspraken`, zonder eerst te zoeken welke regelingen er zijn. Dat scheelt een ronde en 30% van de
tokens. De schakel blijft gemist, zoals in de nulmeting: de set vraagt één bepaalde, oude uitspraak, en Lex toont de
nieuwste 14 van 206.

**BK-19 laat geen effect van het anker zien, en de run liep uit.** De vraag noemt "het boeteartikel in de AWR". Dat
artikel noemt ze niet letterlijk, dus het anker is alleen de AWR als regeling. Lex begint daarom precies als in de
nulmeting, met `search_wetgeving` en `zoek_opbouw` in de AWR.

Daarna zocht Lex elf rondes naar de wettelijke grondslag van het Besluit Bestuurlijke Boeten Belastingdienst
(`get_artikel` 67l is vervallen, drie foutresultaten), en volgde er een correctieronde. Het pad werd wel volledig: het
standpunt is bereikt en de leemte juist genoemd.

Het eindantwoord begint met procestaal uit de correctieronde: "Nu heb ik bevestigd …" en "Ik laat het nu weg". Die
hoort in het denkproces; zie *Bevindingen*.

Het anker kan in deze run niet de oorzaak zijn van de uitloop: de eerste ronde is gelijk aan die van de nulmeting, en
de uitloop zit in een zijpad dat de vraag niet stelt. Met één run per vorm is dit spreiding. Dat de beurt 3,8 keer zo
duur was, blijft wel staan.

**Het plafond is overschreden.** Voor deze ronde had ik ~400k gesteld. BK-09 kostte 116k, BK-19 663k, samen 778.182.
Een lopende beurt kan ik niet afkappen, en een beurt van 663k kwam in de nulmeting niet voor (hoogste uitschieter BK-02,
1,05M). Over beide rondes kostte de meting 1.627.988 tokens met cache: verbruik van 408.367 naar 2.036.355.

## Wat niet gemeten is

- **De andere ketens.** Alleen BK-09 en BK-19 zijn gemeten, één run elk.
- **De logregel `anker`.** `logs_zoek` heeft op deze machine geen Grafana-toegang. Dat het blok in de beurt stond, blijkt
  uit de groei van de beurtcontext en, bij E03 en BK-09, uit de eerste aanroep.
- **Spreiding.** Er is één run per vorm gedaan. Bij E03 en BK-09 is het verschil een mechanisme: een zoekronde naar de
  regeling valt weg. Bij E09 en BK-19 is het verschil ruis.
- **Begrip, stuk en bijlage als anker.** Geen van de vragen noemt die; ze zijn alleen in de suite getoetst
  (`tests/centrale_agent/test_ankerstap.py`).

## Bevindingen buiten X2a

- **BK-19: procestaal in het eindantwoord na een correctieronde.** `narratie.zonder_aanloop` haalt procestaal alleen
  boven een scheidingslijn weg. Hier stond de procestaal boven `---`, maar wel in het antwoord. Dat moet nog worden
  uitgezocht.
- **BK-19: elf rondes naar een grondslag die de vraag niet stelt.** Dit hoort bij X2b (de tool *omgeving* met de
  grondslag als soort verbinding) of bij een rondegrens voor de centrale agent, niet bij X2a.
- **BK-09: de leemte "14 aanwijzingen in een bron naast de wet klopten niet met wat er gelezen is".** Er is niets
  gelezen, alleen gezocht. De zin past niet bij een lijst gevonden stukken.

## Besluit (voorstel)

- De ankerstap blijft. Hij werkt waar het model anders eerst zoekt naar de regeling, wat volgens de nulmeting
  (X0b, eerste doel 7 van 20) de gewone gang is. Waar het model zelf al raak begint, kost hij een paar honderd tokens.
- De proefvlag `ANKERSTAP` op acceptatie aanzetten met een infra-deploy. Dat staat in de workflow en wacht op de
  eigenaar.
- Wat het anker doet, is nu vier keer gezien: één zoekronde minder als de vraag de regeling bij naam noemt en Lex anders
  eerst zoekt (E03, BK-09), en geen effect als Lex zelf al raak begint of de vraag het artikel niet letterlijk noemt (E09,
  BK-19). Een bredere meting voegt daar weinig aan toe; de dure beurten zitten in de rondes ná het anker.
- X2b (de tool *omgeving*) staat hier los van. E09 laat zien dat de rondes ná het anker de kosten maken.
