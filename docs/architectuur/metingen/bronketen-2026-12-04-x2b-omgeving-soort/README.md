# Ketenset zonder model langs de omgevingstool (X2b)

Soort: *meting* · 4 december 2026 · plan [`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6, X2b · set
[`docs/lex-bench/bronketen/set.json`](../../../lex-bench/bronketen/set.json) (`bench-bronketen-v1`) · vergelijking:
[`../bronketen-2026-12-04-zonder-model/`](../bronketen-2026-12-04-zonder-model/README.md) (dezelfde set met de losse
tools)

## Wat

Dezelfde twintig ketens als de nulmeting zonder model, maar elke schakel die een verbinding van een bepaling legt
(`grondslagen`, `verwijst_naar_deze`, `get_context`, `zoek_uitspraken`, `zoek_standpunten`, `geldigheid`) gaat via één
aanroep van `omgeving` op dezelfde bepaling (`eval/bronketen_omgeving.py`). Twee vormen:

- **soort** (deze map): `omgeving` met de soort die bij de verbinding van de schakel hoort (`beleidsregels` bij *werkt
  uit*, `grondslag` bij *berust op*, …), gepagineerd: de lijst die het model krijgt als het de soort kiest;
- **overzicht** ([`../bronketen-2026-12-04-x2b-omgeving-overzicht/`](../bronketen-2026-12-04-x2b-omgeving-overzicht/)):
  `omgeving` zonder soorten, één aanroep, per soort de eerste drie: wat het model in één ronde ziet.

Wat niet vervangen wordt, blijft: een tekst op een peildatum (`get_wettekst`), een Kamerstuk binnen een dossier
(`zoek_kamerstukken`), zoeken in een document op woorden. Lokaal, tegen de graaf op acceptatie (via de MCP-proxy) en de
connectors bij hun bron, branch `claude/x2b-omgeving`. Zonder api: *noemt* is niet gemeten, zoals in de nulmeting.
Tokens: 0. Herscoren: `opname.json` draagt `"omgeving": "soort"`, en `tests/evals/test_bronketen.py` scoort de
omgezette set.

## Uitkomst

| | losse tools (nulmeting) | `omgeving`, soort | `omgeving`, overzicht (1 aanroep) |
|---|---|---|---|
| schakels goed (van 39) | 35 | 31 | 26 |
| goed op de eerste pagina (van 35 gemeten) | 29 | 29 | 26 |
| volledig pad (van 20) | 16 | 12 | 8 |
| aanroepen per pad tot de laatste schakel | 3,0 | 2,4 | 2,0 |
| beleidsregel (*werkt uit*) op pagina 1 | 5 van 8 | **8 van 8** | **8 van 8** |
| uitspraak (*past toe*) | 5 van 5 | 1 van 5 | 1 van 5 |

**Wat dit zegt.**

1. **De beleidsregel bij een artikel staat nu meteen bovenaan.** In de nulmeting stond de Leidraad bij art. 25 Iw in
   `verwijst_naar_deze` op pagina 6 (BK-05, BK-10, BK-13) en bij art. 9 op pagina 2: de inkomende verwijzingen staan op
   IRI-volgorde, en een model bladert zelden zo ver. `omgeving` splitst ze in de graaf op de soort van de regeling
   (`queries.verwezen_door_per_rang`): de beleidsregels staan apart, met hun rang, en in het overzicht van één aanroep
   alle acht op de eerste plaats. Dat raakt de tekorten uit de nulmeting met Lex: het anker kostte rondes, en een
   inkomende verwijzing volgde Lex nooit (0 van 2); die staat nu als soort (`verwezen_door`) in hetzelfde overzicht.
2. **Minder aanroepen per pad** (3,0 → 2,4, en 2,0 met alleen het overzicht): één aanroep levert de soorten die er
   anders vier of vijf kosten.
3. **Een specifieke uitspraak vraagt de connector met filters.** De set zoekt "een vroege uitspraak van de Hoge Raad":
   `zoek_uitspraken` met `instantie`, `volgorde: oudste` of `tekststand`. `omgeving` geeft de telling (art. 25 Iw: 225)
   en de nieuwste 25; de rest volgt via `vervolg` naar `zoek_uitspraken`, waar die filters staan. Dat is bewust: de
   omgeving zegt wát er hangt, de connector zoekt erin. Met Lex hoort dat in twee rondes te gaan (de omgeving, dan de
   connector met filters), niet in één.
4. **In het overzicht tellen een leemte en een vierde standpunt niet.** De scorer telt een leemte alleen als het
   resultaat leeg is, en het overzicht is nooit leeg (BK-19, BK-20: daar staat `standpunten` met telling 0, wat juist is).
   Een standpunt dat niet bij de eerste drie staat, vraagt de soort zelf (BK-06). In de vorm *soort* zijn beide goed.
5. **Delegatie**: de grondslag van art. 25 Iw telt 25 regelingen; het besluit staat op pagina 2 van de soort (BK-02.1)
   en het artikel van het besluit dat naar art. 25 verwijst op pagina 4 van `verwezen_door` (BK-02.2), zoals in de
   nulmeting. Een volgorde op relevantie (de regeling die de vraag noemt eerst) is een vervolgstap, geen deel van X2b.

**Gevolg voor het plan.** X2b vervalt niet op deze meting: de verbinding die Lex het vaakst miste, staat nu op de eerste
plaats van één aanroep. Of Lex de tool kiest en of rondes en tokens dalen, meet de ketenset met Lex na de uitrol
(hoogstens 8 ketens, plafond 1M; plan X2b). Die beslist ook KR10 (de kern) en V5.
