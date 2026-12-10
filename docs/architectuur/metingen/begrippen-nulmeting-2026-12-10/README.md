# Begrippen uit markeringen – nulmeting S0 (10 dec 2026)

Soort: *meting* (nulmeting van [`plan-begrippen-uit-markeringen.md`](../../plan-begrippen-uit-markeringen.md), stap S0) ·
Omgeving: acceptatie · Werkgebied: *Termijnen* (`8902a152-3120-4209-a116-2faccfa79973`) · Datum: 10 dec 2026 (run
gestart 2026-12-09T23:05Z) · Code op acceptatie (laatste geslaagde publish per image): api `ddb4a957`, graph-qa
`e022b339`, frontend `a6d97bd7` · Keten: `begrippen_v1` (versies taal 4, signalen 5, groeperen 2, definities 3,
patronen 1, besluit 1), `nl_core_news_md-3.8.0` · Regime: licht, één run, niet herhaald.

## Wat er gemeten is

In een nieuw gesprek binnen het werkgebied één vraag aan Lex:

> Stel begrippen voor bij dit werkgebied.

De centrale agent gaf de beurt aan de begrippen-agent, taak `voorstellen` (route `begrippen:voorstellen`). Lex vroeg
daarvoor geen bevestiging. Begrippenrun `737a8b12-7f18-4612-85e2-ba7961283963`, status `klaar`, 250 formuleringen, in
ongeveer 4,3 s (taalanalyse 4,0 s, signalen 0,26 s, groeperen 0,02 s). Het antwoord van Lex:

> Ik stel **29** begrippen voor in werkgebied *Termijnen*, uit 250 passages. Bij 67 twijfelpunten laat ik de keuze aan
> jou. […] Wil je dat ik meedenk over 67 twijfelpunten en 26 begrippen zonder definitie? Dat kost tokens; bevestig als
> je dat wilt.

Het aanbod om mee te denken (bevestiging `begrippen_verdiepen`, 93 punten) is **niet** gegeven: de nulmeting meet
alleen de deterministische ronde. Er is geen voorstel aangenomen of afgewezen en niets gewijzigd.

Gelezen vóór en na: `GET <wg>/dekking`, `GET <wg>/begrippen-runs/<run>` en `GET <wg>/groepen`.

## Uitkomst

### Totaal

| | vóór | na |
|---|---:|---:|
| te verwerken | 210 | 116 |
| voorstel | 0 | 95 |
| gekoppeld | 34 | 34 |
| bij drager | 6 | 5 |
| buiten behandeling | 0 | 0 |
| **totaal** | 250 | 250 |

- **94 van de 210 te verwerken elementen (45 %) zitten nu in een voorstel.** Het 95e voorstel-element is een voorwaarde
  die al bij haar drager stond en die de keten in de groep *voorlopige aanslag* trok.
- 29 groepen met samen 117 leden; geen element in twee groepen. **22 leden waren al gekoppeld** aan een geaccordeerd
  begrip (vooral 9 afleidingsregels en 3 variabelen in de groep *termijn*): de keten groepeert ze opnieuw.
- **Groepen van één: 0** (kleinste groep: 2 leden, zoals `groeperen.py` afdwingt).
- **Twijfelvragen: 67** (64 × `Z-ANDERS`: zelfde term, geen sterk bewijs; 3 × `Z-STERK-MET-TWIJFEL`). Ze gaan vooral
  over tijdsaanduidingen (33) en rechtsobjecten (26); de meest gevraagde termen: "een voorlopige aanslag" (15), "de
  dagtekening van het aanslagbiljet" (7), "andere belastingen" (5).
- 64 relatievoorstellen, alle `hierarchie` (meest kop van een samenstelling).
- **Groen / geel: 5 / 24.** Met een voorgestelde definitie: 3 van 29 (belastingschuldige, ontvanger, belastingaanslag).
  10 groepen lijken op een bestaand begrip (`lijkt_op`), maar elk voorstel is een *nieuw* begrip.
- 31 formuleringen sloot de keten uit als `geen_begrip` (de 28 operatoren en enkele andere).

### Per JAS-klasse

"Groepen" telt de groepen met minstens één element van die klasse dat vóór de run te verwerken was; groen/geel is de
aandacht van die groepen.

| Klasse | Te verwerken vóór | Nu in een voorstel | Groepen | Groen / geel |
|---|---:|---:|---:|---|
| Rechtssubject | 25 | 16 | 2 | 1 / 1 |
| Rechtsobject | 54 | 28 | 12 | 3 / 9 |
| Rechtsbetrekking | 8 | 1 | 1 | 1 / 0 |
| Rechtsfeit | 5 | 2 | 2 | 1 / 1 |
| Voorwaarde | 12 | 3 | 3 | 1 / 2 |
| Afleidingsregel | 1 | 0 | 0 | – |
| Variabele en variabelewaarde | 20 | 4 | 4 | 0 / 4 |
| Parameter en parameterwaarde | 1 | 0 | 0 | – |
| Operator | 28 | 0 | 0 | – |
| Tijdsaanduiding | 55 | 40 | 14 | 0 / 14 |
| Brondefinitie | 1 | 0 | 0 | – |
| **Totaal** | **210** | **94** | 29 | 5 / 24 |

Wat blijft liggen (116): alle 28 operatoren; 9 rechtssubjecten die maar één keer voorkomen (de inspecteur, de
belastingplichtige, de Staat, een fiscale eenheid, de houder …); 26 rechtsobjecten (o.a. "de aanslag", "de voorlopige
aanslagen", "de belastingschuld", "de vennootschapsbelasting"); 16 variabelen en waarden ("een positief bedrag", "een
negatief bedrag", "telkens een maand", "het jaartal"); 9 voorwaarden; 7 rechtsbetrekkingen en 3 rechtsfeiten (hele
zinnen); 15 tijdsaanduidingen; de brondefinitie (voorlopige teruggaaf) en de parameterwaarde "één".

### Steekproef: 15 groepen, oordeel als wetsanalist

Beoordeeld volgens `references/begrippen.md` (een gelijk woord bewijst geen gelijke betekenis; een waarde of duur is geen
eigen begrip maar landt bij het begrip waar ze bij hoort, V1; een voorwaarde krijgt geen begrip; eerst hergebruik van
een bestaand begrip).

| # | Groep (aandacht, leden) | Oordeel | Reden |
|---|---|---|---|
| 1 | belastingschuldige (geel, 12) | aanpassen | 10 × "(de/die) belastingschuldige" in art. 24 lid 1 klopt, en de definitie uit art. 2 lid 1 onderdeel k is de goede. Maar de voorwaarde "wanneer op een aan de belastingschuldige uit te betalen bedrag beslag is gelegd" en het rechtsobject "een aan de belastingschuldige uit te betalen bedrag" bevatten het woord en zijn het begrip niet: eruit. |
| 2 | ontvanger (groen, 6) | ongewijzigd | Zes keer "de ontvanger" in art. 24 lid 1, met de wettelijke definitie. |
| 3 | aanslagbiljet (groen, 2) | ongewijzigd | Art. 9 lid 1 en art. 24 lid 1, zelfde betekenis. Definitie volgt later. |
| 4 | rijksbelasting (groen, 2) | ongewijzigd | "rijksbelastingen" in art. 24 lid 1 onder a en b. |
| 5 | belastingaanslag (groen, 4) | aanpassen | Drie rechtsobjecten met de definitie uit de wet kloppen; de voorwaarde "indien het betreft belastingaanslagen als bedoeld in artikel 9, vijfde en zevende lid" is geen formulering van het begrip maar een voorwaarde bij haar drager. |
| 6 | voorlopige aanslag (geel, 7) | aanpassen | Vier keer "(een/de) voorlopige aanslag" klopt. "Een voorlopige conserverende aanslag" is een ander begrip (de wet noemt het apart in de opsomming van de belastingaanslag); de voorwaarde en het hele rechtsfeit uit art. 9 lid 7 horen er niet in. |
| 7 | termijn (geel, 18) | fout | Mengt vier betekenissen: het aantal termijnen ("zoveel gelijke termijnen …", een variabele), de afzonderlijke termijn ("de eerste termijn", "de volgende termijnen"), de betalingstermijn van art. 9 ("de termijn, bedoeld in artikel 9" in art. 24 lid 2) en afleidingsregels die al aan "bepalen van het aantal termijnen" e.d. gekoppeld zijn (12 van de 18 leden waren al gekoppeld). |
| 8 | maand (geel, 5; Leidraad 9.5) | fout | "een maand" / "één maand" is een duur: een waarde bij de betalingstermijn, geen eigen begrip (V1). |
| 9 | maand (geel, 3; art. 9 lid 6) | fout | Mengt een duur ("een maand", in "telkens een maand later") met de kalendermaand van de dagtekening ("de maand"). Geen van beide is het begrip "maand". |
| 10 | week (geel, 4) | fout | Vier keer "zes weken": de waarde van de betalingstermijn (art. 9 lid 1), geen begrip "week". |
| 11 | dag (geel, 3) | fout | "een andere dag", "de dag" en "de laatste dag van de kalendermaand" zijn drie verschillende dingen; voor de laatste bestaat al een begrip. |
| 12 | dagtekening (geel, 5; Leidraad 9.5) | aanpassen | Alle leden zijn de dagtekening van het aanslagbiljet; dat begrip bestaat al. Hergebruik in plaats van een nieuw begrip "dagtekening" (en `lijkt_op` vond het hier niet, omdat de term zonder "van het aanslagbiljet" staat). |
| 13 | dagtekening (geel, 2; art. 9 lid 6) | aanpassen | Idem: hergebruik "dagtekening van het aanslagbiljet" (hier wel als `lijkt_op` genoemd, toch een nieuw begrip voorgesteld). |
| 14 | betalingstermijn (geel, 7) | aanpassen | Het begrip "betalingstermijn" bestaat al: hergebruik. "van zes weken" en "van een maand" zijn de waarden van die termijn (V1), geen leden met dezelfde betekenis. |
| 15 | afwijking (groen, 3) | fout | Drie hele zinnen die beginnen met "In afwijking van …" (rechtsfeit, afleidingsregel, rechtsbetrekking). "Afwijking" is geen begrip; het is een uitzonderingsrelatie. Groen is hier misleidend. |

**Uitslag: 3 ongewijzigd (20 %), 6 aanpassen (40 %), 6 fout (40 %).** Van de 5 groene groepen in de steekproef zijn er 3
ongewijzigd over te nemen, 1 aan te passen en 1 fout.

### Tokens

| | |
|---|---:|
| verbruik vóór (account) | 3.153.610 |
| verbruik na | 3.191.245 |
| **verbruik van de run** | **37.635** |

Eén modelaanroep (Sonnet 4.6, de centrale agent die de beurt doorgeeft: 37.556 cache-schrijven, 3 invoer, 76 uitvoer).
De keten zelf gebruikt geen model. Ruim binnen het plafond van 500k.

## Hoe dit te lezen

- **Dekking 45 %, en wat landt is voor een groot deel niet over te nemen.** Tegen het doel van het plan (elk element
  een landingsvoorstel, ≥ 80 % ongewijzigd over te nemen) staat nu: 45 % van de elementen met een voorstel, en daarvan
  in de steekproef 20 % ongewijzigd. Grofweg 9 % van de te verwerken elementen landt dus goed in één ronde.
- **De keten groepeert per bepaling.** Dezelfde term in verschillende bepalingen wordt een eigen groep plus een
  twijfelvraag (`Z-ANDERS`): "maand" in vier groepen, "dagtekening" in drie, "termijn", "jaar" en "belasting" in twee.
  Dat verklaart het grootste deel van de 67 vragen. De jurist voegt dan zelf samen of splitst, wat de ronde juist
  moest overnemen.
- **Groeperen op het kernwoord trekt zinsvormen mee.** Voorwaarden, rechtsfeiten en afleidingsregels die het woord
  bevatten belanden in de groep van dat woord (belastingschuldige, voorlopige aanslag, termijn, afwijking). Een
  voorwaarde hoort bij haar drager, niet in een begrip.
- **Duren en waarden worden begrippen** (maand, week, dag), terwijl de methode ze als waarde bij de termijn of variabele
  laat landen. Er is nog geen landing *waarde* (S1).
- **Hergebruik ontbreekt.** 10 groepen lijken op een bestaand begrip, maar elk voorstel is een nieuw begrip; bovendien
  groepeert de keten 22 elementen die al aan een geaccordeerd begrip hangen.
- **Wat de keten niet aanraakt:** operatoren (generiek begrip ontbreekt), enkelvoudige formuleringen (geen groep van
  één, dus geen landing), hele zinnen (rechtsbetrekking, rechtsfeit).
- **Groen is geen betrouwbaar signaal**: 2 van de 5 groene groepen in de steekproef vragen aanpassing of zijn fout.

Dit bevestigt de diagnose in §2 van het plan (B4–B7 nooit gebouwd, geen landing voor waarden en operatoren, de eenheid
is het element) en geeft de nulwaarden voor S7.
