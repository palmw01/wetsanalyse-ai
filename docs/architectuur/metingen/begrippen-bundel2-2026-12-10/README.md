# Begrippen uit markeringen – meting na bundel 2 (10 dec 2026)

Soort: *meting* (S7 van [`plan-begrippen-uit-markeringen.md`](../../plan-begrippen-uit-markeringen.md), na bundel 2) ·
Omgeving: acceptatie · Werkgebied: *Termijnen* (`8902a152-3120-4209-a116-2faccfa79973`) · Datum: 10 dec 2026 (run
gestart 16:54Z) · Code op acceptatie: api en graph-qa `afee54f5` (#2265), frontend `2bafd0cd` · Keten: `begrippen_v1`
(versies taal 4, signalen 5, **groeperen 3**, **landing 1**, definities 3, patronen 1, besluit 1) · Regime: licht, één
run, niet herhaald. Nulwaarden: [`begrippen-nulmeting-2026-12-10`](../begrippen-nulmeting-2026-12-10/README.md).

## Wat er gemeten is

In een nieuw gesprek binnen het werkgebied de suggestie *Stel begrippen voor* (actie `begrippen_voorstellen`, route
`begrippen:voorstellen`, zonder model). Begrippenrun `6cab3ab6-9258-49cf-8e98-070ddc2cb9a2`, status `klaar`, 250
formuleringen, ongeveer 4,4 s (taalanalyse 4,2 s, signalen 0,13 s, groeperen 0,07 s). Het antwoord van Lex:

> Ik stel **53** begrippen voor in werkgebied *Termijnen*, uit 250 passages. Bij 45 twijfelpunten laat ik de keuze aan
> jou. […] Wil je dat ik meedenk over 45 twijfelpunten en 48 begrippen zonder definitie?

Het aanbod om mee te denken is niet gegeven; er is niets aangenomen of afgewezen. Gelezen na de run:
`GET <wg>/dekking` en `GET <wg>/groepen`.

**Anders dan bij de nulmeting:** de begrippen en afleidingsregels van Termijnen zijn tussen beide metingen verwijderd
(akkoord gebruiker), dus alle 250 elementen waren te verwerken in plaats van 210, en hergebruik van een bestaand begrip
(S3 stap 2) kon hier niet optreden.

**Ketenversiebug.** De eerste poging nam de klare run van de nulmeting over (groeperen 2, zonder landing): een klare run
van een oudere ketenversie werd niet opnieuw gerekend. Opgelost in #2265 (de ketenversie gaat mee naar de api, een
andere versie rekent opnieuw); deze meting draaide daarna.

## Uitkomst

### Totaal

| | nulmeting (van 210) | nu (van 250) |
|---|---:|---:|
| in een voorstel als lid van een groep | 94 | 126 |
| als *waarde* bij een groep | – | 20 |
| **met een landingsvoorstel** | **94 (45 %)** | **146 (58 %)** |
| zonder voorstel | 116 | 104 |

- **Doel 80 % niet gehaald: 58 %.** De dekking zelf toont 126 (50 %): de 20 waarden staan in een groep, maar de dekking
  telt ze nog als *te verwerken*. Dat is een gat in de maat (zie *Wat volgt*).
- 53 groepen (was 29), waarvan **33 groepen van één** (was 0): stap 1 werkt.
- **3 operatorgroepen** (`termijn_na` met 6 leden, `ten_hoogste`, `meer_dan`): stap 4 werkt voor de operatoren in de
  uitdrukkingstabel; "en", "of", "niet", "dan wel" en "is gesteld op" (20 van 28) hebben er geen.
- Twijfelvragen 45 (was 67), relaties 38 (was 64), groen / geel 39 / 14 (was 5 / 24). Met een voorgestelde definitie: 5.
- Dezelfde naam in meer groepen: *dagtekening* 3×, *termijn* 2×, *belasting* 2×, *maatschappij* 2×. De keten groepeert
  nog per bepaling.

### Per JAS-klasse

Landingsvoorstel = lid van een groep of waarde bij een groep.

| Klasse | Totaal | Lid | Waarde | Met voorstel | Aandeel |
|---|---:|---:|---:|---:|---:|
| Rechtssubject | 25 | 25 | 0 | 25 | 100 % |
| Rechtsobject | 54 | 37 | 0 | 37 | 69 % |
| Rechtsbetrekking | 9 | 2 | 0 | 2 | 22 % |
| Rechtsfeit | 5 | 2 | 0 | 2 | 40 % |
| Voorwaarde | 18 | 4 | 0 | 4 | 22 % |
| Afleidingsregel | 16 | 11 | 0 | 11 | 69 % |
| Variabele en variabelewaarde | 29 | 14 | 3 | 17 | 59 % |
| Parameter en parameterwaarde | 2 | 0 | 2 | 2 | 100 % |
| Operator | 28 | 8 | 0 | 8 | 29 % |
| Tijdsaanduiding | 63 | 23 | 15 | 38 | 60 % |
| Brondefinitie | 1 | 0 | 0 | 0 | 0 % |
| **Totaal** | **250** | **126** | **20** | **146** | **58 %** |

Wat blijft liggen (104): 20 operatoren zonder tabelregel; 14 voorwaarden (stap 6, bundel 3); 7 rechtsbetrekkingen, 3
rechtsfeiten en 5 afleidingsregels als hele zin (namen voor zinsvormen, S4); 17 rechtsobjecten, vooral meervouden en
varianten die geen groep van één werden ("bedragen" 3×, "een voorlopige aanslag" 4×, "de aanslag"); 25
tijdsaanduidingen ("het jaar" 5×, "de maand", "het tijdvak", "telkens een maand later") en 12 variabelen ("een negatief
bedrag" 2×, "nog maanden" 2×) waarvoor geen groep en geen anker in de bepaling is; de brondefinitie (stap 7, bundel 3).

### Steekproef: 15 groepen, oordeel als wetsanalist

Dezelfde maatstaf als de nulmeting (`references/begrippen.md`, V1). Er is geen jurist die overnam; het oordeel
*ongewijzigd* staat voor "zo over te nemen".

| # | Groep (aandacht, leden + waarden) | Oordeel | Reden |
|---|---|---|---|
| 1 | belastingschuldige (geel, 12) | aanpassen | Als bij de nulmeting: "een aan de belastingschuldige uit te betalen bedrag" (rechtsobject en voorwaarde) is het begrip niet. |
| 2 | ontvanger (groen, 6) | ongewijzigd | Zes keer "de ontvanger", zelfde betekenis. |
| 3 | aanslagbiljet (groen, 2) | ongewijzigd | Art. 9 lid 1 en art. 24 lid 1. |
| 4 | belastingaanslag (groen, 4) | aanpassen | De voorwaarde "indien het betreft belastingaanslagen als bedoeld in …" hoort bij haar drager. |
| 5 | voorlopige aanslag (geel, 7) | aanpassen | "Een voorlopige conserverende aanslag", de voorwaarde en het rechtsfeit uit art. 9 lid 7 horen er niet in. |
| 6 | termijn (geel, 18) | fout | Mengt nog steeds het aantal termijnen, de afzonderlijke termijn, de betalingstermijn van art. 9 en afleidingsregels. |
| 7 | betalingstermijn (geel, 7 + 7 w) | ongewijzigd | De waarden "zes weken" en "(één/een) maand" landen nu als waarde bij de betalingstermijn: precies V1. |
| 8 | dagtekening (geel, 3 + 4 w; art. 9 lid 5) | fout | De waarden "een maand", "telkens een maand later" en "één" zijn duren van de termijnen, niet van de dagtekening: het anker in de bepaling is het verkeerde begrip. |
| 9 | tijdvak (geel, 2 + 1 w) | fout | "Een positief bedrag" is geen waarde van het tijdvak. |
| 10 | weken dagtekening (groen, 1 + 1 w) | aanpassen | De landing klopt (een tijdstip met de waarde "zes weken"), maar de naam is twee losse kernwoorden; groen is misleidend. |
| 11 | termijn na (groen, 6; operator) | ongewijzigd | "na" en "later" als de operator `termijn_na`. |
| 12 | ten hoogste (groen, 1; operator) | ongewijzigd | Operator uit de tabel. |
| 13 | afwijking (groen, 3) | fout | Als bij de nulmeting: drie hele zinnen "In afwijking van …", een uitzonderingsrelatie en geen begrip. |
| 14 | ook mogelijk (groen, 1) | fout | Rechtsbetrekking "verrekening ook mogelijk": de naam is een bijwoordgroep, geen begrip. |
| 15 | zaak zover (groen, 1) | fout | Een fragment ("zake van rijksbelastingen … voor zover") met een onzinnige naam. |

**Uitslag: 5 ongewijzigd (33 %), 3 aanpassen (20 %), 7 fout (47 %).** Nulmeting: 20 / 40 / 40. Van de 9 groene groepen
in de steekproef zijn er 4 ongewijzigd over te nemen.

### Tokens

De route kiest de actie in code; de meting van de beurt toont geen modelaanroep (invoer 0, uitvoer 0, 0 modelrondes).
De keten zelf gebruikt geen model.

## Hoe dit te lezen

- **Meer landt, en wat landt is iets beter.** Van 45 % naar 58 % met een landingsvoorstel, en ongewijzigd over te nemen
  in de steekproef van 20 % naar 33 %. Grofweg 19 % van de elementen landt goed in één ronde (was 9 %). Het doel van
  80 % (landing én overname) is ver weg.
- **Wat werkt:** groepen van één voor rechtssubjecten (100 %), operatoren uit de tabel, en waarden bij een termijn
  waarvan het begrip in dezelfde bepaling staat (betalingstermijn).
- **Waarden zoeken het verkeerde anker.** Het anker is "het begrip in dezelfde bepaling" (stap 5); als daar de
  dagtekening of het tijdvak staat en niet de termijn, landt de duur daar. 3 van de 7 groepen met waarden in de
  steekproef zijn daardoor fout.
- **Groepen van één maken het groen onbetrouwbaarder.** 39 groene groepen, waarvan een deel een naam uit een fragment
  ("zaak zover", "ook mogelijk", "weken dagtekening"). Een groep van één is groen omdat er geen twijfel is, niet omdat
  hij klopt. De naam van een zinsvorm is S4 (bundel 3); tot dan hoort zo'n groep geel.
- **Zinsvormen trekken nog mee** (termijn, afwijking, voorlopige aanslag, belastingaanslag): de voorwaarden horen bij
  hun drager (stap 6, bundel 3).
- **Per bepaling groeperen blijft**: dagtekening 3×, termijn 2×. Hergebruik had dit hier kunnen opvangen als er
  begrippen hadden gestaan; dat is in deze meting niet getoetst.

## Wat volgt

- **De dekking telt waarden niet als voorstel** (126 in plaats van 146). Een element dat als waarde in een groep staat,
  hoort in de stand *voorstel*.
- Voor bundel 3: een waarde alleen bij een begrip van de soort tijdsaanduiding, variabele of parameter waar de duur of
  het bedrag bij past (niet bij een tijdstip zoals de dagtekening); een groep van één met een naam uit een fragment
  geel; dan stappen 6–9 en S4.
- Hergebruik en homoniembewaking meten op een werkgebied met bestaande begrippen (de blinde run van S7).
