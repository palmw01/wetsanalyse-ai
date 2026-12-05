# Hermeting 2 spoor X: vier ketens op set v2, na ronde 3

Soort: *meting* · 5 december 2026 · plan [`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §7 *Eindbalans* ·
set [`set-v2.json`](../../../lex-bench/bronketen/set-v2.json) en
[`herkenning-v2.json`](../../../lex-bench/bronketen/herkenning-v2.json) · eerder op v2:
[`../bronketen-2026-12-04-set-v2/`](../bronketen-2026-12-04-set-v2/README.md) (nul-, eind- en hermeting herscoord)

## Wat

Gerichte hermeting na bundel #2158 (`ff004040`, ronde 3 van spoor X). Die bundel bracht:

- de bronkeuze, zodat de wetgeving buiten de graaf meedoet bij een vraag met een peildatum;
- de beleidsregel bij het anker lezen;
- minder weigeringen en rondes;
- set v2.

Opzet:

- **Ketens:** BK-05, BK-17, BK-07 en BK-10, in die volgorde. BK-20 en BK-19 zijn niet gemeten (zie *Plafond*).
- **Uitvoering:** één beurt per keten, na elkaar, in een eigen gesprek (`acc-test-hermeting2 · BK-nn`), met het
  verbruik vóór elke beurt. Zonder werkgebied, met de meetvlag `ankerstap=aan`, en `claude-sonnet-4-6`.
- **Opruimen:** de gesprekken zijn daarna opgeruimd, ook het kindgesprek van een subagent.

**Bestanden:**

- [`opname-lex.json`](opname-lex.json): `set: bench-bronketen-v2`.
- [`uitslagen.json`](uitslagen.json) en [`rapport.md`](rapport.md): `eval/bronketen_lex.py`.

**Plafond.**

- Vóór de meting bleef er 2,12M over: ruim boven de 1,6M, dus alle zes de ketens waren gepland.
- Na BK-10 stond het verbruik op 1.455.081 van de 1,5M. BK-20 (eerder 220–402k) en BK-19 (176–663k) pasten niet meer,
  dus de meting stopte daar. Er kwam geen 429.
- Per beurt, uit het verbruik:

  | keten | tokens |
  |---|---|
  | BK-05 | 243.013 |
  | BK-17 | 417.863 |
  | BK-07 | 451.082 |
  | BK-10 | 343.123 |

- BK-10 telt 189.372 in de beurt zelf plus 153.751 voor een subagent `bepalingen_duiden`, die de code startte om de
  subdivisies van Leidraad art. 25 te lezen.

## Uitkomst

Alles gescoord op v2. Per cel: nulmeting → eindmeting → hermeting → hermeting 2.

| keten | schakels | pad | anker eerste doel | rondes | tokens |
|---|---|---|---|---|---|
| BK-05 | 1/1 → 0/1 → 0/1 → **1/1** | volledig → onderbroken → onderbroken → **volledig** | nee → nee → ja → ja | 8 → 5 → 4 → 6 | 384k → 199k → 158k → 243k |
| BK-17 | 1/3 → 2/3 → 2/3 → 2/3 | onderbroken ×4 | ja ×4 | 7 → 7 → 6 → 9 | 250k → 237k → 199k → 418k |
| BK-07 | 2/2 → 2/2 → 2/2 → **1/2** | volledig → volledig → volledig → **onderbroken** | nee ×4 | 14 → 8 → 11 → 12 | 606k → 282k → 435k → 451k |
| BK-10 | 2/2 ×4 | volledig ×4 | nee → ja → ja → ja | 5 → 3 → 4 → 6 | 154k → 84k → 119k → 189k (+154k subagent) |
| **samen** | **6/8 ×4** | **3 → 2 → 2 → 2** | **1 → 2 → 3 → 3** | **8,5 → 5,8 → 6,2 → 8,2** | **348k → 200k → 228k → 325k** |

Het gemiddelde in hermeting 2 is zonder de subagent van BK-10 gerekend; met die subagent is het 364k.

**Per fix:**

1. **Wetgeving buiten de graaf in de beurt (BK-17): werkt.**
   - Het bronstand-event zegt `wetgeving_live` aan, met de Kamerstukken en de Rechtspraak. Alleen de bekendmakingen en
     de kennisgroepen staan op `niet_nodig`.
   - Lex riep drie keer `get_wettekst` aan op art. 36 Iw. *geldt_op* (de tekst op de peildatum) is voor het eerst bereikt.
   - Een label met `lees_toen` kwam niet in de opname voor. Lex las de tekst van toen al uit zichzelf, in ronde 3,
     tegelijk met `zoek_uitspraken` en `zoek_kamerstukken`.
   - Nieuw gemist: *wetsgeschiedenis_van*. Lex las kst-30322-3, een ander dossier dan 32129 van de wijziging van 2010.
     Daarna zocht hij nog vier keer in de Kamerstukken, en een laatste `get_kamerstuk` werd geweigerd. Dat kostte de
     extra rondes: 9 rondes en 418k.
2. **De beleidsregel bij het anker lezen (BK-05): werkt.**
   - Na art. 25 Iw las Lex de Leidraad: vier keer `get_bepaling` op BWBR0024096. De Leidraad staat in de bronnen, en de
     keten is weer volledig.
   - De route liep nog via `list_regelingen` (ronde 3) en niet via `omgeving`.
3. **Weigeringen en rondes (BK-07, BK-10): geen winst.**
   - BK-07:
     - één sjabloonweigering (`genoemd_onbekend`) en één toolfout (`get_bepaling` 15.1 niet gevonden);
     - 12 rondes en 451k;
     - de schakel *past_toe* gemist, ook op v2: Lex las conclusies van het Parket bij de Hoge Raad (PHR 2018 en 2020) en
       noemde geen arrest van de Hoge Raad zelf.
   - BK-10:
     - volledig, net als eerder;
     - de code startte een subagent voor de subdivisies van Leidraad art. 25, wat de beurt ruim twee keer zo duur maakte.

## Wat dit zegt

- **Twee van de drie fixes doen wat ze moesten doen.**
  - Met de wetgeving buiten de graaf leest Lex de tekst op de peildatum. In vier metingen was dat nooit gebeurd.
  - Met de beleidsregel bij het anker leest Lex de Leidraad.
- **De kosten gaan omhoog.** Over deze vier ketens 325k per beurt, tegen 228k in de hermeting en 200k in de eindmeting.
  De oorzaak is extra lees- en zoekwerk: Kamerstukken in BK-17, uitspraken en BBBB in BK-07, en de subagent in BK-10.
- **Volledigheid:** over deze vier ketens 6/8 schakels in alle vier de metingen. De schakel die goed gaat, verschuift:
  - BK-05 en BK-17 *geldt_op* winnen;
  - BK-07 *past_toe* en BK-17 *wetsgeschiedenis_van* verliezen.

  Dat past bij de spreiding van één run per keten.

## Grenzen

- **Eén run per keten op vier ketens.** De spreiding is groot. BK-07 kostte in vier metingen 606k, 282k, 435k en 451k;
  BK-17 kostte 250k, 237k, 199k en 418k.
- **BK-20 en BK-19 zijn niet gemeten.** Of de kandidaten van #2149 en de toolfixes van #2151 standhouden, zegt deze
  meting niet. Daarvoor geldt de hermeting van 4 december: BK-19 0 fouten en volledig; BK-20 volledig op v2.
- **De subagent in BK-10** telt niet in `contextopbouw.som`. Het verschil met het verbruik is hem.
