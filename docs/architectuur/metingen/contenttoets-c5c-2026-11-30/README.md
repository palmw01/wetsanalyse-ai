# Contenttoets C5c – de gouden set na de herstelronde van 30 november

Soort: *meting* · 30 november 2026 · plan [`../../plan-contenttoets.md`](../../plan-contenttoets.md), stap C5 ·
vorige meting [`../contenttoets-c5b-2026-11-26/`](../contenttoets-c5b-2026-11-26/README.md)

## Aanleiding

Twee echte toetsen op acceptatie (30 nov 2026, logs van graph-qa) lieten zien:

- een toets van een box 3-tekst duurde 5 minuten: 15 ophaalrondes, het rapport (1 min 46), en daarna een correctieronde van
  2 minuten met een tweede rapport;
- in beide rapporten van die toets viel een bevinding weg in de citaatcontrole.

De correctieronde kwam van de herkenning van regelingen: "Wet inkomstenbelasting 2001" las in het rapport als "Wet
inkomstenbelasting 2001⏎⏎Toelichting", een naam die de graaf niet kent. Opgelost in #1969, net als het wegvallen (de
bewering blijft staan als *niet in de bron*).

## Opzet

- **Code:** master `7c1a422a` (#1968, #1969, #1970).
- **Werkwijze:** zoals C5b. Per eval één run in een eigen gesprek (`acc-test-ct-c5c-*`, account analist), elke run
  `/contenttoets <de tekst>` met de plugin aan; de brontekst gaat niet mee.
- **Nieuw in de set:** `box3-belastingschuld-en-negatief-saldo`, tegen het Box 3-besluit (BWBR0053081), een beleidsregel
  die alleen uit paragrafen bestaat. Twee fouten, een juiste zin, een punt dat ontbreekt.
- **Model:** `claude-sonnet-4-6`, profiel `contenttoets` (versie `f233cdd10789`).
- **Beoordeling:** handmatig per grader, door de hoofdsessie. Eén run per eval (licht regime).

## Uitkomst

| eval | C5b | C5c | vals "mogelijk onjuist" | duur | rondes | uitvoer · cache lezen · cache schrijven |
|---|---|---|---|---|---|---|
| kort-uitstel-grens-en-telmoment | 5/6 | 6/6 | 0 | 91 s | 8 | 5.194 · 174.633 · 36.222 |
| reguliere-regeling-niet-in-de-bron | 4/5 | 4/5 | 0 | 57 s | 6 | 2.908 · 88.698 · 28.814 |
| standaardregeling-zonder-fouten | 4/4 | 2/4 | **1** | 50 s | 3 | 2.445 · 24.930 · 15.722 |
| toeslagschuld-bedrag-en-looptijd | 4/5 | 5/5 | 0 | 39 s | 3 | 2.064 · 27.262 · 17.451 |
| **de vier van C5b** | **17/20** | **17/20** | **1** | | | |
| box3-belastingschuld-en-negatief-saldo (nieuw) | – | 5/5 | 0 | 87 s | 11 | 4.238 · 264.758 · 29.413 |

Geen bevinding viel weg. Eén run had een correctieronde (kort uitstel: "1 citaat niet letterlijk teruggevonden"); welk
citaat, staat niet in de logs. Geen correctieronde meer om een regelingsnaam.

### Wat beter ging

- **Kort uitstel:** het dwangbevel is nu *juist* met onderdeel e (bij C5b samengenomen met voorwaarde c, als
  *onvolledig*); c en d staan onder *Ontbreekt*.
- **Toeslagschuld:** de beëindiging bij niet nakomen staat onder *Ontbreekt*.
- **Box 3-besluit:** beide fouten gevonden met het juiste citaat uit paragraaf 2.1, de termijnen *juist* met onderdeel a
  en b, de voorwaarde van voldoende banktegoeden onder *Ontbreekt*. Een beleidsregel met alleen paragrafen leest goed.

### Wat misging

1. **Vals *mogelijk onjuist* (standaardregeling).** "U kunt ons vragen dat niet te doen" kreeg J4: de bron zegt "De
   ontvanger kan op verzoek … afzien van het verrekenen". Maar de tekst zegt alleen dat de lezer het mag vragen, niet dat
   het wordt toegekend: *juist*. Opgelost in de methode (criteria, methodetekst en profiel: *vragen is geen krijgen*).
2. **"Getoetst tegen" noemde onderdelen** ("Artikel 25.5.3, onderdeel a", "Artikel 5.3, lid 3, onderdeel c") in plaats
   van regelingen. Opgelost: de naam komt uit een gelezen rij van dezelfde regeling.
3. **Het formulier** (reguliere regeling) wordt nog als bewering beoordeeld (*niet in de bron*) in plaats van onder *niet
   getoetst*. Zelfde als C5b; niet aangepakt.
4. **Ruis uit de controle (box 3).** *Ontbreekt* kreeg drie onderdelen van art. 5.3 lid 3 Wet IB 2001 (a, b, f) die niets
   met de tekst te maken hebben, en de eerste zin van paragraaf 2.1 die het rapport in andere woorden al citeert. Het
   onderscheid tussen een opsomming van voorwaarden bij één regel (25.5.3, waar onderdeel c terecht meekomt) en een
   opsomming van losse regels (5.3 lid 3) maakt de controle nog niet. Niet aangepakt: een vuistregel daarvoor raakt de
   gevallen die juist goed gaan.
5. **Een verwijzing in *Voor de redacteur* (reguliere regeling)**: "[2] Voeg toe dat …" hoort bij een punt onder
   *Ontbreekt*, niet bij bevinding 2 (het formulier). Het model nummert verkeerd; de code kan dat niet zien.

### Bijvangst

- **De graaf:** de tekst van paragraaf 2.1 van het Box 3-besluit eindigt op "… is tijdig als: Goedkeuring Toelichting".
  De importer plakt de koppen van de onderliggende delen achter de tekst van de divisie.
- **De rondegrens:** `maxTurns: 12` in het profiel geldt alleen voor een subagent; de route van de contenttoets loopt tot
  `MAX_TURNS` (20). De zware toets van 30 nov haalde die grens.

## Gesprekken

`9f272b7f2a924b17` (kort uitstel), `8943c42e9aad494a` (reguliere regeling), `09b140bae4a34475` (standaardregeling),
`774f1faf4b17436f` (toeslagschuld), `ae1567175cfb4624` (box 3), op acceptatie, account analist.
