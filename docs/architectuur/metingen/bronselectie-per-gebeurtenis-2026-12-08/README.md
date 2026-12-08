# Bronselectie per gebeurtenis (2c-3) – lichte meting, 8 december 2026

Soort: *meting*. Code: `0620b2d4` (bundel #2180, met #2175) op acceptatie. Eén run, via de acceptatie-MCP.
Gegevens: [`uitkomst.json`](uitkomst.json).

## Vraag

Zoekt de bronselectie beter als elke deelvraag vertrekt vanuit de gebeurtenis van haar eigen stap (2c-3,
`bronnen_vinden.gebeurtenissen_van`) in plaats van vanuit de ene gebeurtenis van het werkgebied? Daarnaast: stelt de
deelvragen-agent de juiste soort voor (`direct` of `begrippenkader`)?

## Opzet

- **Casus**: LB-02 *Kwijtschelding voor particulieren* (`docs/wetsanalyse/referentieset-bronselectie/kwijtschelding-concept`,
  status concept). Daarin staan 24 verwachte bepalingen, verdeeld over vier deelvragen. De pilotcasussen uit het meetplan
  (LB-07 t/m LB-09) hebben nog geen verwachting; daarom deze casus.
- **Nulpunt**: een proefwerkgebied met het dossier, de deelvragen en het zoekbereik van de set, en de gebeurtenis
  *kwijtschelding*, zonder scenario. Op dezelfde code geeft dat de oude werkwijze: zonder koppeling is de invoer
  byte-gelijk.
- **Meting**: in hetzelfde werkgebied een scenario met vier stappen, elk gekoppeld aan één deelvraag. Daarna een nieuwe
  bronselectie; de invoer veranderde (`I412db…` → `I674d…`), dus Lex zocht opnieuw.

  | stap | gebeurtenis | deelvraag |
  |---|---|---|
  | S01.1 | verzoek om kwijtschelding | 3. Hoe vraagt iemand dat aan … |
  | S01.2 | vaststellen van de betalingscapaciteit | 1. Wanneer … niet genoeg inkomen … |
  | S01.3 | vaststellen van het vermogen | 2. Telt een auto of spaargeld mee … |
  | S01.4 | administratief beroep tegen de afwijzing | 4. Wat kan iemand doen als het verzoek wordt afgewezen? |

  Afwijking van het meetplan: S01.4 is geen stap van een happy scenario. Ze staat erin omdat deelvraag 4 over de
  afwijzing gaat.
- **Maat**: de kandidaten per deelvraag (de lijst van het paneel) tegen de verwachte bepalingen van díé deelvraag, exact
  (de kandidaat is de bepaling zelf).
- **Soort**: de taak `voorstellen` van de deelvragen-agent op een tweede proefwerkgebied, met de analysevraag van LB-09
  (*Achteraf alsnog belasting vragen*, gebeurtenis *navordering*) en zonder deelvragen. In het eerste werkgebied stelde
  de agent niets nieuws voor, omdat de vier deelvragen er al stonden.

## Uitkomst

| deelvraag | verwacht | nulpunt | met stappen | uit de pool (nul → met) |
|---|---|---|---|---|
| 1. inkomen | 7 | 5 | 4 | 4 → 0 |
| 2. auto, spaargeld | 6 | 6 | 4 | 7 → 0 |
| 3. aanvragen, inning | 5 | 3 | 3 | 2 → 1 |
| 4. afwijzing | 6 | 4 | 2 | 6 → 0 |
| **samen** | **24** | **18 (0,75)** | **13 (0,54)** | **19 → 1** |

Precisie (exact): 18/32 = 0,56 → 13/31 = 0,42.

- **Verloren** met stappen: Uitv.reg. art. 18, 12 lid 2 en 25 leden 1–2, 9 lid 2, en Leidraad 26.2.10 en 26.2.1.
  Daar komt bijna alles vandaan: in het nulpunt kwamen die uit de pool rond de gebeurtenis.
- **Gewonnen**: Uitv.reg. art. 10 (deelvraag 1) en art. 7 lid 1 (deelvraag 3). Er kwam ook ruis bij: Uitv.reg. 1h,
  Iw 70ba, Iw 25 lid 11, Leidraad 75.6.
- **Het bewijs per kandidaat** draagt `gebeurtenissen` met de stapgebeurtenis, zoals bedoeld; de bronselectie toonde
  geen kaart voor de gebeurtenis van het werkgebied.
- **Soort**: 6 voorstellen, 5 keer `direct` en 1 keer `begrippenkader`, bij "Wat is een navorderingsaanslag?". Alle 6
  kloppen met het oordeel (begrippenkader alleen bij "wat is …"). Kosten: 2,4k invoer en 0,3k uitvoer voor de
  voorstelstap, plus de eerste ronde van de centrale agent (35,9k cache).
- **Verbruik**: het account ging van 245.775 naar 549.640 tokens (+303.865). De meting van 2d liep tegelijk op hetzelfde
  account, dus dit is een bovengrens.

## Oorzaak

Een stapgebeurtenis vindt vrijwel niets in de pool. `zoekvragen.grondslag` zoekt een zin die **alle** zoektermen van de
gebeurtenis bevat (`tekst:(w1 AND w2 …)`) en ook een signaal draagt. Met *kwijtschelding* gaat dat goed. Met
*vaststellen van de betalingscapaciteit* of *administratief beroep tegen de afwijzing* staan de woorden niet samen in
één zin, dus de pool blijft leeg. Alleen *verzoek om kwijtschelding* gaf nog iets: art. 7 lid 1. Omdat
`gebeurtenissen_van` de gebeurtenis van het werkgebied dan helemaal vervangt, verliest de deelvraag haar pool. De model-
en woordenroute vult maar een deel aan.

Een stap beschrijft zijn gebeurtenis als handeling of proces. Dat is de vorm die een scenario vraagt, en ook de vorm die
Lex in 2d zal voorstellen. Het probleem zit dus in het mechanisme, niet in deze formulering.

## Oordeel

**Niet klaar**: de bronselectie is slechter dan het nulpunt (0,75 → 0,54). Een fix is nodig vóór 2c-3 op productie.
Voorstel, generiek: `gebeurtenissen_van` neemt de gebeurtenis van het werkgebied **altijd achteraan** mee
(stapgebeurtenissen eerst, die winnen bij gelijke stand). Zonder bruikbare stappool is de pool dan gelijk aan het
nulpunt, en een stap die wel iets vindt, voegt toe. Daarna dezelfde meting opnieuw, met deze casus en hetzelfde
scenario.

Opgeruimd: beide proefwerkgebieden en de vier gesprekken (`acc-test-2026-12-08-gebeurtenis`).

## Hermeting

Na de fix (#2183) is dezelfde meting herhaald: recall 18/24 zonder én met koppeling, pool 21 → 20. Zie
[`bronselectie-per-gebeurtenis-2026-12-08-hermeting/`](../bronselectie-per-gebeurtenis-2026-12-08-hermeting/README.md).
