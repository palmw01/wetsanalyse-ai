# Ketenset met Lex na X2b: gebruikt Lex de omgevingstool?

Soort: *meting* · 4 december 2026 · plan [`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6, X2b · set
[`docs/lex-bench/bronketen/set.json`](../../../lex-bench/bronketen/set.json) · vergelijking: de nulmeting
([`../bronketen-2026-12-04-met-lex/`](../bronketen-2026-12-04-met-lex/README.md)), de X2a-meting
([`../x2a-ankerstap-2026-12-04/`](../x2a-ankerstap-2026-12-04/README.md)) en de meting zonder model langs de omgeving
([`../bronketen-2026-12-04-x2b-omgeving-soort/`](../bronketen-2026-12-04-x2b-omgeving-soort/README.md))

## Wat

Twee ketens als vraag aan Lex op acceptatie, master `2160dab9` (bundel #2137: X2b met X10 en V5, ADR-020 F4–F6 en X4c),
`claude-sonnet-4-6`, één beurt per keten in een eigen gesprek (`acc-test-x2b · BK-nn`), na elkaar, met de meetvlag
`ankerstap=aan` (zoals de X2a-meting), zonder werkgebied. Eén run (licht regime). Gekozen op wat X2b moest laten zien:
BK-20 (een inkomende verwijzing, in de nulmeting gemist) en BK-19 (beleidsregel en een leemte); BK-10 en BK-04 zijn niet
gestart, want het plafond van 700k zou erbij overschreden worden. De gesprekken zijn daarna opgeruimd.

- [`opname-lex.json`](opname-lex.json): per beurt de toolaanroepen, het antwoord, de rondes en de tokens (zoals
  `eval/bronketen_lex.uit_bericht`); ook het verbruik vóór en na elke keten.
- [`uitslagen.json`](uitslagen.json) en [`rapport.md`](rapport.md): gescoord met `eval/bronketen_lex.py`.
- Verbruik: 589.664 tokens (2.036.355 → 2.626.019), geen 429.

## Uitkomst

| keten | vorm | rondes | aanroepen | `meer_tools` / `omgeving` | pad | tokens |
|---|---|---|---|---|---|---|
| BK-20 | nulmeting | 12 | 21 | – (wel `centraal_breed`) | onderbroken (inkomende verwijzing gemist) | 402.650 |
| BK-20 | **X2b** | 9 | 18 | **nee / nee** | onderbroken (zelfde schakel gemist) | 258.727 |
| BK-19 | nulmeting | 6 | 10 | – | onderbroken | 176.078 |
| BK-19 | X2a | 17 | 23 | – | volledig | 662.575 |
| BK-19 | **X2b** | 11 | 14 | **nee / nee** | onderbroken (leemte niet genoemd) | 330.937 |

**Lex riep de omgevingstool niet aan.** Beide beurten bleven in het profiel `centraal`; `meer_tools` werd niet
aangeroepen, en `omgeving` staat volgens KR10 alleen in `centraal_breed`. Wat Lex deed, deed hij met de kerntools:
BK-20 las Awir art. 20, 21 en 21a en riep `get_context` op art. 21 aan (de set verwacht art. 16; dezelfde keuze als in de
nulmeting), BK-19 zocht standpunten bij art. 67a/e/f en las het boetebesluit met `get_regeling_info`. Het verschil in
rondes en tokens tegen de nulmeting (BK-20 lager, BK-19 hoger) komt dus niet van X2b; met één run per keten is het
spreiding.

De schakel die X2b moest oplossen, de inkomende verwijzing van BK-20 (Wet op de zorgtoeslag art. 5 naar Awir art. 16),
staat in de meting zonder model op pagina 1 van `omgeving` met de soort `verwezen_door`. Lex kwam er niet: hij koos een
ander artikel en vroeg niet om meer tools. Het anker (de ankerstap) was in beide vragen alleen de regeling, want de vraag
omschrijft het artikel ("het artikel over herziening", "het boeteartikel").

## Wat dit zegt

1. **Achter `meer_tools` wordt de tool niet gevonden.** De vervalregel van X2b ("vervalt als rondes en tokens niet dalen")
   is hier niet te toetsen op de tool zelf: ze is niet gebruikt. Wat deze meting wel laat zien: de plek (KR10) houdt haar
   buiten bereik. Bij de nulmeting wisselden drie van de twintig beurten naar `centraal_breed`.
2. **De volgende stap is een keuze** (KR10, het alternatief): `omgeving` in de kern, in de plaats van `get_context` en
   `follow_verwijzingen` (V5 zegt dat dat de kern niet groter maakt: ±1,9k tekens erin, ±2,3k eruit), en dan dezelfde
   twee ketens opnieuw. Of het een instructieregel in `centraal` waard is ("bij een vraag over wat er bij een bepaling
   hangt: `meer_tools`, dan `omgeving`"), is het andere alternatief; die kost alleen tekst, maar het voorvoegsel van elke
   vraag verandert.
3. Dit is geen besluit van deze meting: welke van de twee volgt, beslist de gebruiker (KR10 is "eerst achter
   `meer_tools`"; deze meting is de reden om het te herzien).
