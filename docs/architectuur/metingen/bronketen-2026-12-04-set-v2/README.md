# Ketenset v2: de metingen van 4 december herscoord

Soort: *meting* (herscoring, 0 tokens) · 4 december 2026 · plan [`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6
X0 · set [`set-v2.json`](../../../lex-bench/bronketen/set-v2.json) en
[`herkenning-v2.json`](../../../lex-bench/bronketen/herkenning-v2.json)

## Wat

Versie 2 van de ketenset herziet drie ketens. In v1 vroegen ze één bron, terwijl meer bronnen een verdedigbaar antwoord
zijn:

| keten | v1 | v2 |
|---|---|---|
| BK-07 | de oudste uitspraak van de Hoge Raad over art. 67f AWR (ECLI:NL:HR:2006:AW2093) | elke uitspraak van de Hoge Raad over het artikel |
| BK-17 | alleen ECLI:NL:HR:2001:AB1429 | ook de uitspraken van de Hoge Raad uit 2009 over art. 36 Iw (BG5848, BI3747, BK0855), de tekst die op de peildatum gold (30 dec 2008 – 3 jul 2010) |
| BK-20 | anker art. 16 Awir, verwijzing vanuit de Wet op de zorgtoeslag art. 5 | anker art. 16, 20, 21 of 21a Awir (art. 16 heet "Voorschot op tegemoetkoming"; 20, 21 en 21a hebben herziening in hun titel); verwijzing ook vanuit de Wet op het kindgebonden budget art. 5 (naar 16), de Uitvoeringsregeling Awir art. 9a (naar 21) of art. 8 en 1 (naar 21a); geen standpunt bij een van die artikelen |

De verwijzingen en de leemte bij BK-20 zijn nagezien in de graaf op acceptatie (4 december 2026):

- `verwijstNaar` naar elk van de vier artikelen, buiten de Awir;
- de index van de kennisgroepen noemt van de Awir alleen art. 3 en 31bis.

**Herscoord** met `eval/bronketen_lex.py --set v2 --uit …` en `eval.bronketen.scoor` op v2, zonder model:

- de nulmeting ([`../bronketen-2026-12-04-met-lex/`](../bronketen-2026-12-04-met-lex/README.md));
- de eindmeting ([`../bronketen-2026-12-04-eindmeting/`](../bronketen-2026-12-04-eindmeting/README.md));
- de hermeting ([`../bronketen-2026-12-04-hermeting/`](../bronketen-2026-12-04-hermeting/README.md));
- de meting zonder model ([`../bronketen-2026-12-04-zonder-model/`](../bronketen-2026-12-04-zonder-model/README.md)).

De uitslagen staan per meting in een submap (`uitslagen.json`, `rapport.md`). De meetmappen zelf blijven op v1, want een
meetmap wijzigt niet achteraf.

## Uitkomst: v1 → v2

| meting | schakels goed | volledig pad | anker eerste doel | anker ooit geraakt |
|---|---|---|---|---|
| zonder model (20 ketens) | 35/35 → 35/35 | 16 → 16 | – | – |
| nulmeting (20 ketens) | 20/35 → **23/35** | 9 → **11** | 7 → 7 | 13 → 14 |
| eindmeting (10 ketens) | 12/18 → **15/18** | 4 → **6** | 4 → 4 | 6 → 7 |
| hermeting (6 ketens) | 7/12 → **10/12** | 2 → **4** | 3 → **4** | 4 → 5 |

Per keten:

- **BK-07**: in alle drie de metingen met Lex nu volledig. Lex noemde telkens uitspraken van de Hoge Raad; in v1 telden
  die als *verwant*.
- **BK-17**: *past_toe* is in alle drie bereikt, want Lex noemde de uitspraken van 2009. *geldt_op* (de tekst op de
  peildatum gelezen) blijft in alle drie gemist, dus het pad blijft onderbroken.
- **BK-20**: in alle drie nu volledig. Lex nam art. 21 (en in de hermeting ook 20 en 21a) als anker, noemde de
  Uitvoeringsregeling Awir als regeling die ernaar verwijst (9a in de bronnen, in de hermeting ook 8 en 1), en noemde
  de leemte. In de hermeting is het anker nu het eerste doel: `get_artikel` op art. 21 in ronde 1.
- **Zonder model** verandert niets. De tools vonden de v1-bron al, en de opname zonder model kent de nieuwe ids niet,
  want ze waren in v1 geen doel. Een nieuwe meting zonder model op v2 legt ze wel vast.

**Op v2, over dezelfde ketens** (nul → eind → her):

| | nul | eind | her |
|---|---|---|---|
| de tien van de eindmeting, schakels goed | 14/18 | 15/18 | – |
| de tien van de eindmeting, volledig pad | 6 | 6 | – |
| de zes van de hermeting, schakels goed | 9/12 | 9/12 | 10/12 |
| de zes van de hermeting, volledig pad | 4 | 3 | 4 |

Wat v1 als gemist telde in BK-07 en BK-20, was in alle drie de metingen al een verdedigbaar antwoord. Het verschil tussen
de metingen blijft op v2 even klein als op v1. Wat de metingen wél onderscheidt, zijn het anker, de rondes en de tokens
(zie de eind- en hermeting).

## Wat nog in v1 en v2 staat

- **BK-05**: de herkenning vraagt "artikel 25" van de Leidraad, ook als het antwoord "divisie 25" noemt (eindmeting).
- **BK-15, BK-16**: hun fictieve document is op acceptatie niet geladen.
- **BK-17, *geldt_op***: de verwachting blijft de gelezen tekst op de peildatum. Daar is geen alternatief voor.

Die drie zijn bewust niet in v2 aangepast: de opdracht was BK-07, BK-17 en BK-20.
