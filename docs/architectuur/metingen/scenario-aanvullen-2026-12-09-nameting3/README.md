# Derde nameting: Lex vult het scenario aan (fase 5c), na fixronde 3

9 december 2026, acceptatie, commit `d15caf8f` (#2243: de code sorteert de kandidaten voor). De publish van graph-qa op
die commit was geslaagd vóór de run. Licht regime: één run, met dezelfde opzet als
[de tweede nameting](../scenario-aanvullen-2026-12-09-nameting2/README.md) in een vers werkgebied
(`acc-test-2026-12-09-scenario-aanvullen-nameting3`).

## Opzet

Via de BFF, zoals `opzet.mjs` van 8 dec:

- vier bronselecties uit de Invorderingswet 1990 (art. 3 lid 1, 9 lid 1, 11 en 12 lid 1, rol *analyseren*);
- het happy scenario *Aanslag tot aanmaning* met drie stappen, zonder rechtsgevolgen. Het stapvoorstel gaf drie gaten
  (`geen_rechtsfeit`).

De markeringen stonden er al (gedeelde lagen), net als in de vorige metingen. Van de klasse Rechtsbetrekking:

- art. 3 lid 1: `bc95b3a2cdd2` "De ontvanger is belast met de invordering van de rijksbelastingen", *voorgesteld*;
- art. 12 lid 1: `880006c438e4` "De invordering van de belastingaanslag kan geschieden bij een door de ontvanger uit te
  vaardigen dwangbevel.", *voorgesteld*;
- art. 9 lid 1 (9 markeringen, alle beoordeeld) en art. 11 (14, alle voorgesteld): geen Rechtsbetrekking.

De kaarten zijn beantwoord zoals de werkplek dat doet: `intake_actie` met `stap` (`sc_gat`). Er werd geen optie
aangeboden, dus alle antwoorden zijn getypt.

| Beurt | Modelstap | Tokens (in + uit) | Kaart |
|---|---|---|---|
| 01 *Vul het scenario aan uit de analyse* | ja | 2.227 (2.130 + 97) | S01.1, 1/3, geen opties |
| 02 antwoord S01.1 | nee | 0 | S01.2, 2/3, uit code, geen opties |
| 03 antwoord S01.2 | ja | 2.246 (2.132 + 114) | S01.3, 3/3, geen opties |
| 04 antwoord S01.3 | nee | 0 | geen stap meer open |
| 05 opnieuw, in een nieuw gesprek | nee | 0 | geen |

In totaal **4.473 tokens**. De delta van het accountverbruik (4.473) is gelijk aan de som van de `meting`-events.
Op 8 dec was het 3.687, bij de eerste nameting 4.089 en bij de tweede 4.318.

## Oordeel

- **A. Een passende kandidaat wordt aangeboden: niet opgelost.** Bij S01.3 was de lijst van de code precies één
  kandidaat: de dwangbevel-markering `880006c438e4`. Die markering is nog een voorstel. Volgens de nieuwe code is ze dus
  niet *sterk*, want `sterk` vraagt een beoordeelde markering. Daarom zette de code haar niet zelf op de kaart, en ging
  de keuze naar het model (een modelstap van 2.246 tokens). Het model liet `kandidaten` leeg, ook met een lijst van één
  id in een enum. Na de fixes is dat 0 van 6 modelstappen met een aangeboden kandidaat.
  - Dat het nieuwe schema draaide, blijkt uit de `tools_hash`. Die verschilt tussen de twee modelstappen (`76a5ab4d…`
    en `6c542d1b…`) bij een gelijke lengte (641 tekens): de enum bevat per stap een ander id van 12 tekens.
- **Een niet-passende kandidaat wordt niet aangeboden: blijft opgelost.** Bij S01.1 stond alleen de taakbepaling van
  art. 3 lid 1 op de lijst. Ook die is een voorstel, dus niet sterk, en het model liet haar terecht weg. Uit de vorm valt
  af te leiden dat de lijst bij S01.1 die ene kandidaat bevatte, maar de stapmeldingen en logs zijn niet gelezen (Grafana
  is niet ingesteld in deze MCP).
- **De oude punten blijven opgelost:**
  - na het aanvullen telt de samenvatting geen gaten meer, met 0 tokens. Beurt 05 zegt dat bij 3 stappen de
    rechtsgevolgen er staan, door de jurist gegeven, en dat de analyse daar nog het rechtsfeit of de relatie mist;
  - de teller is absoluut: 1/3, 2/3 en 3/3;
  - elke kaart stelt één vraag. De kaart bij S01.3 noemt wel twee voorbeelden na "bijvoorbeeld", maar met één vraagteken;
  - een antwoord wordt een concept in de revisie: het scenario ging van revisie 1 naar 4, alle drie de rechtsgevolgen
    als tekst (*nog niet geanalyseerd*).
- **Het voorbehoud bij een voorstel (`voorstel: true`) is niet getoetst langs de weg van de jurist.** Er was niets te
  kiezen.
- **Tokens:** 2.227 en 2.246 voor de twee modelstappen, de rest 0. Het totaal van 4.473 blijft ruim onder het plafond
  van 50k.

## Wat dit betekent

De voorsortering werkt zoals ze gebouwd is, maar ze lost A in deze opzet niet op. De drempel voor *sterk* (beoordeeld)
sluit precies de markeringen uit die hier bestaan: alle Rechtsbetrekkingen in de stapbronnen zijn nog een voorstel. Zo
belandt de keuze weer bij het model, en dat blijft ook met een lijst van één passende kandidaat een lege lijst kiezen.

Er zijn twee kanten om dit op te lossen, en beide zijn een ontwerpkeuze:

- **De drempel.** Een voorstel in een eigen bron van de stap mag sterk zijn als het het enige is, met het voorbehoud
  op de kaart (`voorstel: true`, "markering nog een voorstel"). Dat voorbehoud bestaat al.
- **De instructie.** "Een verkeerde optie is erger dan geen optie" weegt kennelijk zwaarder dan de voorgesorteerde
  lijst. Een meting van de instructie vraagt een gerichte eval met een paar runs per geval.

Een tweede run in deze opzet voegt niets toe zolang art. 12 lid 1 niet beoordeeld is. Het pad *code zet de sterke
kandidaat op de kaart* is pas te zien als `880006c438e4` beoordeeld is of als de drempel verandert.

## Gegevens

- **Werkgebied:** `68b4af7a-6bd1-4191-aaf1-d3fa92b17970`, scenario `c14efaee-1c34-41b9-9083-6eebcc29d906` (revisie 4).
- **Gesprekken:** `7f063688940a4348` (01–04) en `813447139e69493a` (05).
- **Runs:**
  - 01: `20efa441769e4630a1a4e2e01bb9dfdb`
  - 02: `b04b08cc2b004cd38491ebffce105e78`
  - 03: `37729b2630e947269a476ff59d9ef805`
  - 04: `6da253b399e24991b9cd256bd00ae805`
  - 05: `46056236a17249cb93fdb5b2774a6d3c`
- Niet opgeruimd (voorvoegsel `acc-test-2026-12-09-scenario-aanvullen-nameting3`).
