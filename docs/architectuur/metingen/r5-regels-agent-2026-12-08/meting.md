# Regels-agent op de set *termijnen* (zonder model)

## Inventaris (recall per soort drager)

- afleidingsregel: recall 1.00, precisie 0.94
- rechtsbetrekking: recall 0.00, precisie 0.00; gemist e3fcddfa5e504afe8508c2927b3269b5
- tijdsaanduiding: recall –, precisie –

## Opstellen (per veld)

- soort: recall 0.67, precisie 0.50
- uitvoer: recall 1.00, precisie 0.75
- invoer: recall 0.17, precisie 0.12
- gevallen: recall 0.83, precisie 0.62
- grondslag: recall 0.67, precisie 0.50
  - wijze van uitbetaling · soort: verwacht beslisregel, gegeven rekenregel
  - bevoegdheid tot verrekening vóór het verstrijken van de betalingstermijn · soort: verwacht beslisregel, gegeven rekenregel
  - aantal termijnen · invoer: verwacht ('jaar', 'dagtekening van het aanslagbiljet', 'bedrag van de belastingaanslag'), gegeven ('dagtekening van het aanslagbiljet', 'nog maanden', 'jaar', 'er met inbegrip van de maand die in de dagtekening van het aanslagbiljet is vermeld, nog maanden van het jaar overblijven', 'het jaar')
  - vervaldag · invoer: verwacht ('dagtekening van het aanslagbiljet', 'aantal termijnen', 'wettelijke betalingstermijn', 'betalingstermijn', 'jaar'), gegeven ('dagtekening van het aanslagbiljet', 'wettelijke betalingstermijn', 'de dagtekening van het aanslagbiljet', 'een maand', 'een maand', 'een maand', 'een maand', 'een betalingstermijn van een maand', 'een maand')
  - termijnbedrag · invoer: verwacht ('bedrag van de belastingaanslag', 'aantal termijnen'), gegeven ()
  - wijze van uitbetaling · invoer: verwacht ('termijnbedrag', 'drempel voor uitbetaling in een keer'), gegeven ()
  - tijdstip van verrekening · invoer: verwacht ('vervaldag', 'dagtekening van het aanslagbiljet'), gegeven ()
  - wijze van uitbetaling · gevallen: verwacht 2, gegeven 1
  - vervaldag · grondslag: verwacht ('1d46b64dc6aa', '398711121c90', '4c84d7c175fa', '8cfe37e92e8d', 'c8429eaa55cb', 'e9f2f0428ec5'), gegeven ('398711121c90', '4c84d7c175fa', '8cfe37e92e8d', 'c8429eaa55cb', 'e9f2f0428ec5')
  - bevoegdheid tot verrekening vóór het verstrijken van de betalingstermijn · grondslag: verwacht ('e3fcddfa5e504afe8508c2927b3269b5',), gegeven ('ad5fccaba34843d9b350aa9c97499cbc',)
- als één regel gemeten (zelfde uitvoer): vervaldag, vervaldag, vervaldag

## Volledigheidstoets

- recall 1.00, precisie 1.00

## Uitsluiting

- paren: recall 0.33
- kringen: recall –

## Goed genoeg (§7.4)

- inventaris: nee
- opstellen: nee
- volledigheidstoets: ja
