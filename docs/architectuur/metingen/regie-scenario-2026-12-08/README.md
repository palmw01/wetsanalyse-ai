# Regie langs het scenario (fase 4d, G11), meting op acceptatie

Soort: *meting* · 8 december 2026 · Code: bundel 213 (#2212), master `d1a9166c`; vanaf `4c351759` (#2213, fase 4e) kwam
tijdens de meting de set activiteiten mee. Die staat hier op null (alles) en heeft dus geen effect. Plan:
[`plan-methode-gaten-fase4.md`](../../plan-methode-gaten-fase4.md) §6. Nulpunt: [`regie-2026-11-08`](../regie-2026-11-08/README.md).

## Opzet

1. **Intake** (`intake.mjs`, uitvoer `intake.json`): een vers werkgebied `029b45c6-f17b-4af3-835f-991d228b58d6`
   (*acc-test-2026-12-08-regie*) met een praktijkvoorbeeld. Lex stelde het scenario op (aanslag → betalingstermijn
   verstrijkt → aanmaning) en drie deelvragen bij de stappen. Alles is overgenomen. Een vierde deelvraag zonder stap is
   daarna toegevoegd via `deelvragen/samen`, om de restgroep te meten.
2. **Bronnen opnemen als jurist:** na elke bronnenronde de voorgestelde kernbepalingen opgenomen (rol *analyseren*).
3. **De regie fase voor fase** (`stap.mjs`, `lus.sh`): steeds *volgende fase* (het plan van nu) en de bevestiging
   daarvan, tot er niets meer te verdelen is. Per stap: de tekst, de bevestiging, de `regie_taak`-events, de stand uit
   `werkvoortgang` en de verbruiksdelta van het account (`01`–`33`).
4. **De routeringsset van *werk dit diagram uit*** (`diagram.mjs`, `diagram.json`): zeven zinnen, elk in een eigen
   gesprek, met art. 9 lid 1 Iw als onderwerp. `diagram-volledig.json` herhaalt de eerste zin met de hele tekst.

## Uitkomst

**Klopt de volgorde? Ja.**

- S01.1 fase 1.
- De basisformuleringen 3a, pas nadat er iets geannoteerd was.
- S01.1 3a en 3b. Fase 2 was "niets te doen": de opgenomen bronnen waren al geannoteerd, en het plan noemt dat.
- S01.2 fase 1, 2, 3a en 3b, daarna S01.3 fase 1, 2, 3a en 3b.
- De deelvraag zonder stap aan het eind: fase 1, 2, 3a en 3b.
- Daarna "niets te verdelen", met fase 4 (naspelen tot S01.3) en fase 5 (open punten) onder *Aan jou*.

**Wordt elke deelvraag één keer behandeld? Ja.** Dv1 hangt aan stap 1 en 2 en dv2 aan stap 2 en 3. Ze komen elk alleen bij
hun eerste stap. Dv3 komt bij S01.3 en dv4 in de restgroep. Elke fase gaf één deelgesprek (twee `regie_taak`-events:
start en eind). Na de laatste fase stond elk onderwerp op *voorlopig afgerond*.

**Gaat er niets verloren tegen het nulpunt? Nee, op de punten die het nulpunt mat:**

- eerst het plan, met een bevestiging;
- deelgesprekken onder het regiegesprek;
- de bundel uit de stand ("6 voorgestelde bronnen in het paneel", "1 bepaling met markeringen te beoordelen");
- hetzelfde `plan_id` bij dezelfde stand;
- geen 409 op het slot, over alle regies in één gesprek.

Wel kost de bronnenronde nu tokens; zie bevinding 1. *Stop alles* en de trace zijn, net als bij het nulpunt, niet gemeten.

**Wat kost het?** Delta van het accountverbruik per fase:

| Fase | Tokens | Schatting in het plan |
|---|---|---|
| Intake tot *Aanmaken* | 12.259 | – |
| Fase 1 met een nieuwe zoekronde (S01.1, S01.2) | 54.882 en 55.208 | 0 |
| Fase 1 op de zoekstand van eerder (S01.3, restgroep) | 0 | 0 |
| Fase 2 annoteren, 1 bepaling (S01.2, S01.3, restgroep) | 12.954, 7.832, 5.823 | 51.680, 32.317, 12.954 |
| 3a begrippen en 3b regels (alle groepen) | 0 | 0 |
| Plan maken (elke *volgende fase*) | 0 | – |

De regie samen kostte ±136,7k tokens, en met de intake ±149k. Een fase duurde 1–48 s.

**Werk dit diagram uit:**

| Zin | Verwacht | Route | Tokens |
|---|---|---|---|
| Werk dit diagram uit | wel | `diagram_uitwerken` | 0 |
| werk het diagram verder uit | wel | `diagram_uitwerken` | 0 |
| Kun je dit relatiediagram uitwerken? | wel | `diagram_uitwerken` | 0 |
| Wat laat het diagram zien? | niet | centrale agent | 36.207 |
| Werk dit werkgebied uit | niet | centrale agent | 36.153 |
| Werk het begrip termijn uit | niet | `begrippen:uitwerken` | 112.477 |
| Maak een diagram van artikel 9 | niet | centrale agent | 75.374 |

Het antwoord geeft per formulering de stand: negen formuleringen van art. 9 lid 1, elk met "nog geen begrip" en, waar
de methode een regel verwacht, "nog geen regel". Daarna volgt één volgende stap, *Stel begrippen voor (9 formuleringen)*,
met "Ik start niets zonder jou". Die past: er is nog geen begrip, en 3a gaat vóór 3b. "Nog geen begrip" klopt ook na de
regie. De begrippen-agent stelde concepten voor, en die tellen pas na accorderen.

## Bevindingen

1. **De kostentekst van fase 1 klopt niet meer.** Het plan zegt "Dat kost geen tokens: het zoeken gebeurt zonder model"
   (`regisseur.py`) en schat 0. Sinds 17 nov 2026 kiest een model de bronnen per deelvraag (`deelvraag_keuze`). Een
   nieuwe zoekronde kostte twee keer ±55k tokens. Het nulpunt (8 nov) was nog echt 0. Fix: een schatting uit het
   verbruik en een tekst die het model noemt.
2. **De schatting voor annoteren is 2–4 keer te hoog** (51.680 tegen 12.954, 32.317 tegen 7.832, 12.954 tegen 5.823). De
   kant is veilig, maar de jurist leest een prijs die hij niet betaalt. Het nulpunt zat juist te laag (een lang lid).
   Wegen naar de lengte van de bepaling blijft het verbeterpunt.
3. **Eén zoekronde zoekt voor alle deelvragen.** Het plan van S01.1 noemde één deelgesprek. De zoekstand had daarna
   kandidaten voor alle vier de deelvragen, en S01.3 en de restgroep hergebruikten die (0 tokens). S01.2 zocht wel
   opnieuw: de stand was door het opnemen verouderd. Het gedrag is redelijk, maar het plan zegt niet dat het breder
   zoekt dan de deelvragen van de stap.
4. **Het deelgesprek van fase 1 begint met een vraag naar de gebeurtenis**, omdat het veld van het werkgebied leeg was.
   Het scenario heeft wel stapgebeurtenissen. De regie liep door, maar de vraag hoort hier niet.
5. **De intake bewaarde de gekozen regeling niet.** De optie voor de Invorderingswet 1990 werd gekozen, maar
   `regelingen` bleef leeg: de optiewaarde is geen kaal BWB-id. Hersteld met een PATCH vóór de regie. Dit is een bug in
   de intake (zoekbereik).
6. **`werkvoortgang` heeft geen eigen BFF-route.** De stand is alleen te lezen in de werkgebiedsamenvatting. Voor de
   meting was dat genoeg, voor de UI misschien niet.
7. **"Werk dit werkgebied uit" met een bepaling als onderwerp gaat naar de centrale agent** (36k tokens), niet naar de
   regie. In de routeringsset is dat terecht "niet diagram". Maar een jurist die dit typt terwijl een bepaling open
   staat, verwacht de regie. Het onderwerp wint hier van de zin.
8. **De bevestiging staat op het bewaarde bericht, niet in een event.** Voor de werkplek maakt dat niet uit; voor een
   meetscript wel (`stap.mjs` leest haar uit het gesprek).

**Open punten uit het plan.** De volgende stap is een zin, geen eigen knop. Een knop vroeg de meting niet: de bevestiging
onder het regieplan was in elke ronde genoeg. Dat `GEDAAN` *voorlopig afgerond* als klaar telt, gaf geen probleem: de
regie ging verder zonder dat iemand iets beoordeelde. Dat is de bedoeling, want beoordelen is aan de jurist.

## Gegevens

- **Werkgebied:** `029b45c6-f17b-4af3-835f-991d228b58d6`, opgeruimd met voorvoegsel `acc-test-2026-12-08-regie`.
- **Bestanden:** `intake.json`; `01`–`04` (eerste klik, bronnen S01.1, basis); `05`–`33` (`-plan` en `-fase`, met
  logs); `diagram.json` en `diagram-volledig.json`. Scripts: `intake.mjs`, `stap.mjs`, `lus.sh`, `diagram.mjs`,
  `diagram-volledig.mjs`.
- **Verbruik:** de deltas zijn van het hele account. Een fase met 0 tokens laat zien dat er toen niets anders meetelde; de deltas van fase 1 en 2 kunnen een ander gebruik op het account bevatten.
