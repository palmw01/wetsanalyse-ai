# Hermeting spoor X: zes ketens na de vijf verbeterpunten uit de eindmeting

Soort: *meting* · 4 december 2026 · plan [`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §7 *Eindbalans* ·
set [`docs/lex-bench/bronketen/set.json`](../../../lex-bench/bronketen/set.json) · herkenning
[`herkenning.json`](../../../lex-bench/bronketen/herkenning.json) (ongewijzigd) · eerder:
[nulmeting](../bronketen-2026-12-04-met-lex/README.md), [eindmeting](../bronketen-2026-12-04-eindmeting/README.md)

## Wat

Zes ketens uit de eindmeting opnieuw, op master `c20a752f` (bundel #2152 met de vijf verbeterpunten), op dezelfde
manier: `claude-sonnet-4-6`, één beurt per keten in een eigen gesprek (`acc-test-hermeting · BK-nn`), na elkaar, met het
verbruik vóór elke beurt, zonder werkgebied en zonder bronkeuze, met de meetvlag `ankerstap=aan`. Eén run. De
gesprekken zijn daarna opgeruimd, ook het deelgesprek van een subagent.

Elke keten hoort bij een verbeterpunt:

| keten | verbeterpunt | PR |
|---|---|---|
| BK-05 | een divisie van de Leidraad citeerbaar | #2150 |
| BK-17 | peildatum: het label draagt de aanroep voor de tekst van toen (`lees_toen`) | #2148 |
| BK-19 | de toolfouten van de eindmeting | #2151 |
| BK-20 | kandidaten bij een omschreven artikel | #2149 |
| BK-07, BK-10 | `list_regelingen` overbodig na het anker | #2151 |

- [`opname-lex.json`](opname-lex.json): dezelfde vorm als de eindmeting, inclusief `verbruik_voor`.
  - De bronnen bevatten alleen de iri's van wettekst.
  - Subagents namen de opname over uit `GET /api/gesprekken/<id>?vorm=kort`.
- [`uitslagen.json`](uitslagen.json), [`rapport.md`](rapport.md): `eval/bronketen_lex.py`.

**Verbruik:** 1.440.775 tokens (6.443.454 → 7.884.229) bij een plafond van 1,8M, zonder 429.

- 1.420.284 daarvan is de som van `contextopbouw.som`.
- Het verschil (20.491) komt van de subagent `wetsgeschiedenis_lezen` in BK-17. Die telt niet in de som van de beurt.

## Uitkomst per keten

Per cel: nulmeting → eindmeting → hermeting.

| keten | schakels | pad | anker eerste doel | rondes | tokens |
|---|---|---|---|---|---|
| BK-05 | 1/1 → 0/1 → 0/1 | volledig → onderbroken → onderbroken | nee → nee → **ja** | 8 → 5 → 4 | 384k → 199k → 158k |
| BK-07 | 1/2 → 1/2 → 1/2 | onderbroken ×3 | nee ×3 | 14 → 8 → 11 | 606k → 282k → 435k |
| BK-10 | 2/2 → 2/2 → 2/2 | volledig ×3 | nee → ja → ja | 5 → 3 → 4 | 154k → 84k → 119k |
| BK-17 | 0/3 → 1/3 → 1/3 | onderbroken ×3 | ja ×3 | 7 → 7 → 6 | 250k → 237k → 199k |
| BK-19 | 1/2 → 1/2 → **2/2** | onderbroken → onderbroken → **volledig** | nee ×3 | 6 → 12 → 9 | 176k → 386k → 286k |
| BK-20 | 1/2 → 1/2 → 1/2 | onderbroken ×3 | nee ×3 | 12 → 10 → 7 | 402k → 280k → 220k |
| **samen** | **6 → 6 → 7 van 12** | **2 → 1 → 2 volledig** | **1 → 2 → 3** | **8,7 → 7,5 → 6,8** | **329k → 245k → 237k** |

## Per verbeterpunt

1. **BK-19, de toolfouten (#2151): opgelost, en de keten is voor het eerst volledig.**
   - In de eindmeting gaven twee aanroepen een fout. Nu staan alle 15 aanroepen op `ok`.
   - Lex begint in ronde 1 bij de boeteartikelen: `get_artikel` en `zoek_standpunten` op AWR 67e en 67f.
   - Lex noemt nu de leemte (geen standpunt bij het artikel). Die schakel was in alle eerdere metingen gemist.
   - De keten kost nog 9 rondes en 286k. Het duidingssjabloon weigerde nog één keer (`genoemd_onbekend`), en
     `get_standpunt` gaf twee keer `has_more`.
2. **BK-20, kandidaten bij een omschreven artikel (#2149): de kandidaten komen, maar het verwachte artikel zit er niet
   bij.**
   - Lex leest in ronde 1 drie kandidaten (Awir art. 20, 21 en 21a). In ronde 2 roept hij `omgeving` en
     `zoek_standpunten` op alle drie aan.
   - De set verwacht art. 16 (de inkomende verwijzing van de Wet op de zorgtoeslag), en dat staat niet tussen de
     kandidaten. *verwijst_naar* blijft gemist.
   - Wel 7 rondes en 220k, tegen 10 en 280k.
   - Of art. 16 hier "het artikel over herziening" is, stond als open punt van de set al bij de nulmeting.
3. **BK-17, de tekst op de peildatum (#2148): niet zichtbaar in deze beurt.**
   - Het label zegt opnieuw dat op 1 juni 2009 een andere tekst gold. Maar het draagt de zin "De kennisgraaf heeft per
     regeling één toestand" en geen `lees_toen`.
   - Volgens #2148 is dat de vorm van het label als de wetgeving buiten de kennisgraaf in de beurt niet aanstaat.
   - Het antwoord zegt bovendien dat de Kamerstukken en het Staatsblad "in deze beurt niet kunnen worden geraadpleegd".
   - Waarschijnlijk staan de bronnen voor deze vraag uit, door de straat of de bronkeuze van de beurt. Dat zou de
     peildatumstap en de wetsgeschiedenis allebei verklaren. Dat is niet nagegaan: het bronstand-event van de beurt staat
     niet in de opname.
   - Een subagent `wetsgeschiedenis_lezen` rondde af zonder de wetsgeschiedenis. Dossier 32129 noemt het antwoord wel
     (*wetsgeschiedenis_van* bereikt via de tekst, zoals in de eindmeting).
   - *geldt_op* blijft gemist.
4. **BK-05, de Leidraad citeerbaar (#2150): niet geraakt.**
   - Lex las deze keer de Leidraad niet. Hij las art. 25 Iw en de fictieve werkinstructie in de kennisbank.
   - Het antwoord zegt dat de Leidraad "als beleidsregel in de kennisgraaf … apart kan worden opgezocht", maar zoekt haar
     niet op.
   - De fix is dus niet getoetst. De schakel is gemist om een andere reden dan in de eindmeting: niet gelezen, in plaats
     van gelezen maar niet te citeren.
   - Het juiste anker is nu wel het eerste doel (art. 25 Iw in ronde 1).
5. **BK-07 en BK-10, `list_regelingen` na het anker (#2151): half.**
   - BK-07 roept het niet meer aan: ronde 1 is `zoek_opbouw` op de AWR.
   - BK-10 roept het in ronde 1 nog aan. Die vraag noemt geen regeling ("het uitstel van betaling"), dus er is geen
     anker.
   - Ook BK-17 en BK-19 riepen `list_regelingen` nog aan, beide in een ronde ná de eerste gerichte aanroep.
   - BK-07 kostte 11 rondes en 435k, tegen 8 en 282k. Lex las drie boeteartikelen (67b, 67n, 67q) en zocht bij elk
     uitspraken.
   - Het antwoord was *ongegrond*: één citaat was niet letterlijk, en het sjabloon weigerde twee keer.
   - De schakel *past_toe* vraagt de oudste uitspraak, en die blijft gemist (*verwant*).

## Wat dit zegt

- **Over de zes ketens**:
  - het juiste anker als eerste doel 1 → 2 → 3;
  - de schakels 6 → 6 → 7 van 12;
  - de rondes 8,7 → 7,5 → 6,8 per beurt;
  - de tokens 329k → 245k → 237k per beurt.

  Eén keten werd volledig (BK-19).
- **Wat de verbeterpunten deden:** twee raakten aantoonbaar (de toolfouten; `list_regelingen` in BK-07), één kwam
  zichtbaar maar zonder de verwachte bron (de kandidaten), en twee werden in deze beurten niet geraakt (de Leidraad niet
  gelezen; de peildatumstap niet aangeboden).
- **De vervolgvraag voor BK-17** is de bronstand van de beurt: welke bronnen deden mee bij een vraag met een datum en
  "waarom gewijzigd"? Dat is te zien in het event `bronstand` en de logregel `beurt_meting` van die run. Run-id
  `c20df915cfd54845810a907bdce346b2` staat in de opname.

## Grenzen

- **Eén run per keten, en de spreiding is groot.** BK-07 kostte 606k, 282k en 435k; BK-19 176k, 386k en 286k. Een
  verschil per keten is geen effect.
- **De herkenning is ongewijzigd.** BK-05 blijft "artikel 25" van de Leidraad vragen, en "de oudste uitspraak" (BK-07,
  BK-17) en art. 16 Awir (BK-20) blijven de verwachting.
- **De subagent van BK-17** telt niet in de tokens van de beurt, wel in het verbruik.
