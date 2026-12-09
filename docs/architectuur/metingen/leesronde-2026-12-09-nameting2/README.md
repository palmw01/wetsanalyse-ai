# Tweede nameting: de leesronde van Lex (fase 5e), na fixronde 2

9 december 2026, acceptatie, commit `9c252398` (bundel #2241, fix uit #2240). Licht regime: één run op K1 van
Termijnen, in een nieuw gesprek, met *Nee, rond af met wat er is* bij het aanbod.

## Verloop

- Het plan komt uit code (0 tokens).
- *Start de subagents* duurde 127 s. Beide kinderen eindigden `niet_gelukt`, met een aanbod.
- *Nee, rond af* kostte 0 tokens.
- **Tokens: 496.787**, boven het plafond van 450k. Het kind wetsgeschiedenis gebruikte ±259k, het kind rechtspraak ±231k
  en de toewijzingsstap 1,8k. Ter vergelijking: 316k bij de eerste nameting en 405k op 8 dec. Twee kinderen met elk een
  eigen plafond van 300k kunnen samen boven het plafond van de meting uitkomen.

## Oordeel

1. **Toewijzing bij `niet_gelukt`: opgelost.** Het kind volgde de vorm weer niet. De strikte stap draaide wel
   (`leesronde_toewijzing`, 1.748 tokens in en 55 uit) en zette kst-26219-3 bij het punt, niet bij een lezing. Dat is
   inhoudelijk juist: de MvT zwijgt over A, B en C. Of het model expliciet "geen" koos, is zonder logs niet te zien.
2. **Geen stapeling: opgelost.** Vóór de run stonden er twee onderbouwingen van kst-26219-3 bij het punt (revisie 4),
   erna één (revisie 5). De audit noemt beide oude als vervangen.
3. ***Nee, rond af* rondt af: opgelost.** Lex antwoordt met de vaste tekst, zonder modelronde, en het punt blijft op
   revisie 5.
4. **De fixes van ronde 1 blijven werken:** de duiding is een hele zin, het aanbod verschijnt en op de startkaart zijn de
   komma's komma's. Een sprong tussen niet-aaneengesloten alinea's staat nu als " … " in de passage; daarmee is de
   bevinding van 8 dec toetsbaar en opgelost.

## Nieuwe bevindingen

- **Het vervangen gooit hier een betere passage weg.**
  - De code koos extra alinea's bij de passage (104, 117, 138 en 275, over vergunningen en boringen), want "de aangewezen
    passages dragen de samenvatting niet".
  - Daardoor valt de tekst van par. 7.8 (296–300), waar het kind over schreef, weg door de grens van 4.000 tekens.
  - De vervangen onderbouwing droeg precies die tekst. De duiding noemt alinea's 296–300, maar de passage toont vooral
    andere.
- Het verbruik loopt op: beide kinderen zitten dicht bij hun eigen plafond.
- De aanbodkaart toont alleen het aanbod van het kind rechtspraak, terwijl beide kinderen een aanbod hadden.
- Al bekend: het kind vindt de artikelsgewijze toelichting bij art. 72 niet, en LiDO kent er geen uitspraken bij.
