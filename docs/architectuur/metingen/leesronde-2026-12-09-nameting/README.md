# Nameting: de leesronde van Lex (fase 5e), na de fixronde

9 december 2026, acceptatie, commit `859bf6ff` (bundel #2232, fixes uit #2228). Licht regime: één run, dezelfde opzet als
[de meting van 8 dec](../leesronde-2026-12-08/README.md):

- werkgebied Termijnen, open punt K1 (art. 72 Mijnbouwwet), met twee open toetsen: wetsgeschiedenis en rechtspraak;
- een nieuw gesprek;
- plafond 450k tokens.

## Verloop

| Stap | Route | Tokens |
|---|---|---|
| Plan (`lezingen_onderbouwen`) | `leesronde`, uit code, twee taken | 0 |
| *Start de subagents* | `subagent_vervolg`, 100 s | 316.240 voor beide kinderen samen (wetsgeschiedenis ±198k, rechtspraak ±118k) |
| *Nee, rond af met wat er is* | geen model | 0 |

Op 8 dec kostte dezelfde ronde 404.889 tokens. *Ja, lees verder* is niet gekozen: met ±30k context per ronde had dat het
plafond overschreden.

Beide kinderen eindigden weer als `niet_gelukt`:

- **Wetsgeschiedenis:** stopte op de rondegrens, met aanbod. Het kind las par. 7.8 van kst-26219-3, maar niet de
  artikelsgewijze toelichting bij art. 72.
- **Rechtspraak:** vond in LiDO 0 uitspraken bij art. 72. Van de 176 bij de Mijnbouwwet ging er geen over dit punt.

Vastgelegd is één onderbouwing van de soort wetsgeschiedenis (kst-26219-3), bij het punt. Lex koos niets en vinkte niets
af.

## De vijf bevindingen van 8 dec

1. **De passage plakte alinea's aan elkaar: niet te toetsen.** Het kind citeerde vier aaneengesloten alinea's (par. 7.8),
   dus er hoorde geen sprong in. De passage is letterlijk gelijk aan wat de connector gaf. Het geval mét een sprong deed
   zich niet voor. De nummering van de connector (`nr`) wijkt af van de `<al>`-index die het toetsscript van 8 dec telde.
2. **De duiding begon midden in een zin: opgelost.** De duiding is nu een hele zin, die begint bij de memorie van
   toelichting.
3. **Het aanbod *Zal ik verder lezen?* viel weg: opgelost.** Na de tekst over wat is vastgelegd volgt de vraagkaart met
   *Ja, lees verder* en *Nee, rond af met wat er is*.
4. **De vorm van de toewijzing bij `niet_gelukt`: niet opgelost.**
   - De aanwijzing staat in de opdracht van het kind.
   - Toch schreef het vrije tekst: geen regel die met het id van het stuk begint, en nergens "geen lezing".
   - De bron landde via de terugval bij het punt. Dat is hier inhoudelijk juist, maar niet doordat het kind de vorm volgde.
   - Een aanwijzing in de opdracht is dus niet genoeg; het rapportsjabloon of de code moet de vorm afdwingen.
5. **Komma's werden punten op de startkaart: opgelost.** Alleen het getal draagt punten.

## Nieuwe bevindingen

- **Dezelfde bron staat twee keer bij het punt.** De onderbouwing van 8 dec (met de foute duiding en de geplakte
  passage) en die van vandaag staan er beide. `per_lezing` ontdubbelt alleen binnen één ronde. Een herhaalde leesronde
  stapelt dus, en de oude, foute onderbouwing blijft staan.
- **Bij *Nee, rond af* rondt het kind niet af.** Er draait geen model, het kind blijft `niet_gelukt` en het krijgt geen
  kans om zijn rapport alsnog in de vorm van de toewijzing te schrijven.
- **De grounding van het kind is ongegrond.** Zijn citaat van art. 72 bevat een weglatingsteken en telt daardoor als niet
  letterlijk.
- **Al bekend:** binnen 8 rondes vindt het kind de toelichting bij art. 72 niet. Het bladert de inhoudsopgave van 631
  alinea's door.
