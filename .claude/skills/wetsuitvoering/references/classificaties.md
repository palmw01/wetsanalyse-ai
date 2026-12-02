# JRM-classificaties en het Juridisch Analyseschema

Grondslag: [bronnen](bronnen.md) — J01 H1, H3, H4, H5 en samenvatting, J02 §3.2.3 en §3.2.4, J03 h.4, JP03, JP05, JP09.

Het JRM 2 ordent de classificaties anders dan het JAS. Deze tabel zegt hoe ze zich verhouden, en waar je ze in Lex
vastlegt. De dertien JAS-klassen blijven het annotatiecontract (zie de skill wetsanalyse).

## Hoofd- en ondersteunende classificaties

| JRM 2 | Soort in JRM | In het JAS (dertien labels) | Waar vastleggen in Lex |
|---|---|---|---|
| Rechtssubject | hoofd | Rechtssubject | markering |
| Rechtsbetrekking | hoofd | Rechtsbetrekking | markering |
| Rechtsfeit | hoofd | Rechtsfeit | markering |
| **Rechtsgevolg** | hoofd (nieuw) | zat in Rechtsfeit | samenhang en scenario (akte), niet als label |
| Afleidingsregel | hoofd | Afleidingsregel | markering |
| **Juridisch relevant feit** | hoofd (nieuw) | — | dossier: feittype, gekoppeld aan markeringen |
| Voorwaarde | ondersteunend (bij subject, betrekking, feit, afleidingsregel) | Voorwaarde | markering |
| Rechtsobject | ondersteunend (bij betrekking en feit) | Rechtsobject | markering |
| Variabele | ondersteunend (bij juridisch relevant feit) | Variabele en variabelewaarde | markering |
| Parameter | ondersteunend (bij juridisch relevant feit) | Parameter en parameterwaarde | markering |
| **Waarde** | vervangt parameter- en variabelewaarde | de helft *waarde* van de paren | markering (het paarlabel), toelichting zegt *waarde* |

Delegatieverlening en delegatie-invulling komen volgens de specificatie in een volgende publicatie aan de orde. Tot
dan blijft de JAS-klasse *Delegatiebevoegdheid en delegatie-invulling* van toepassing. Tijdsaanduiding,
plaatsaanduiding, operator en brondefinitie werkt de specificatie niet apart uit; ook die blijven uit het JAS.

## Hoofd en ondersteunend

De zes hoofdclassificaties beschrijf je elk op zichzelf, maar ze hangen samen. Ze zijn ook de bouwblokken van de
aktes van een scenario. De ondersteunende classificaties hangen aan een hoofdclassificatie: een voorwaarde zonder
subject, betrekking, feit of afleidingsregel waarop zij werkt, is onvolledig.

## Soorten rechtsbetrekkingen: JAS en JRM delen anders in

De twee bronnen verdelen de rechtsbetrekking niet hetzelfde. Zeg welke indeling je gebruikt.

- **Het JAS** (het boek Wetsanalyse) kent vier soorten: aanspraak tegenover verplichting, bevoegdheid tegenover
  gehoudenheid, immuniteit tegenover geen bevoegdheid, en vrijheid tegenover geen aanspraak.
- **De werkversie van het JRM** (J02 §3.2.3) kent er drie: aanspraak tegenover verplichting, verlof tegenover geen
  aanspraak, en bevoegdheid tegenover gehoudenheid. Zij noemt de twee kanten de voordeel- en de nadeelkant, en wijst
  per soort aan welke partij handelt.
- **De specificatie van BZK** (J01) werkt de soorten niet uit.

Het verlof van het JRM komt overeen met de vrijheid van het JAS. De immuniteit heeft in de werkversie geen eigen
soort. Laat een immuniteit die de wetsanalyse onderbouwd heeft vastgesteld, daarom staan, en noteer in het scenario
dat de werkversie haar niet kent (JP05).

## Soorten rechtsfeiten: het JRM kent er een vijfde

- **Het JAS** (het boek Wetsanalyse, h.4) kent vier soorten rechtsfeit: de rechtshandeling, de feitelijke handeling
  met rechtsgevolg, de gebeurtenis met rechtsgevolg en het tijdsverloop met rechtsgevolg.
- **De specificatie van BZK** (J01, samenvatting) meldt dat er een vijfde soort is ontdekt en nu bij het JRM hoort,
  maar noemt haar niet.
- **De werkversie van het JRM** (J02 §3.2.4) noemt er vijf. De soort die het JAS niet kent, is de **overtreding met
  rechtsgevolg**: een handeling van een rechtssubject die een verplichting schendt, waarbij niet uitmaakt wat de
  handelende beoogde (te hard rijden blijft een overtreding). De werkversie zegt dat deze soort uit redeneren volgt,
  terwijl de andere vier in de analyse van wetgeving zijn aangetroffen.

Noem in een scenario de soort van elk rechtsfeit, en zeg welke indeling je volgt. Een overtreding met rechtsgevolg
blijft in de markering een Rechtsfeit (er komt geen label bij). Welke van de vier JAS-soorten de wetsanalyse eraan
geeft, beslist de jurist daar; de koppeling tussen de twee indelingen is een eigen uitwerking, geen bron (JP09).

## Wat je níét doet

- Rechtsgevolg of juridisch relevant feit als nieuwe JAS-klasse op een markering zetten. In Lex zijn dat geen labels;
  een annotatie met zo'n klasse wordt geweigerd.
- Een rechtsgevolg als afleidingsregel markeren omdat er geen eigen label is. De JAS-klasse volgt uit haar eigen
  omschrijving; het rechtsgevolg leg je vast in de akte.
- Een immuniteit of onbevoegdheid weglaten omdat het JRM die niet uitwerkt: het JAS-boek kent ze wel.
