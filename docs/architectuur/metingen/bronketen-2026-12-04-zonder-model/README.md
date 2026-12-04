# Ketenset zonder model: bereiken de tools elke schakel? (X0b)

Soort: *meting* · 4 december 2026 · plan [`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6, X0b · set
[`docs/lex-bench/bronketen/set.json`](../../../lex-bench/bronketen/set.json) (`bench-bronketen-v1`)

## Wat

De twintig ketenvragen van de set, zonder model: per schakel voert `eval/bronketen.py` de aanroepen uit de set uit via
`tools.dispatch` (dezelfde toollaag als Lex en `graph-qa-mcp`), volgt een `vervolg` tot twintig pagina's en kijkt of de
verwachte id in het resultaat staat. Lokaal, tegen de graaf op acceptatie (via de MCP-proxy) en de vijf connectors
(Rechtspraak, Kamerstukken, Staatsblad, kennisgroepen, wetgeving live) bij hun bron. Zonder api: de documenttools gaven
`documenten_uit`. Code: branch `claude/x0-meetbasis-b9f7e8`. Tokens: 0.

- [`opname.json`](opname.json): per aanroep en pagina de id's uit de set die erin stonden, de status en of het leeg was.
  Geen tekst van de bron.
- [`uitslagen.json`](uitslagen.json) en [`rapport.md`](rapport.md): per schakel, per casus en samen.

## Uitkomst

| | |
|---|---|
| schakels goed | 35 van 39; elk van de 35 gemeten schakels (100%); 4 niet gemeten |
| volledig pad | 16 van 20; de 4 andere wachten alleen op de schakel *noemt* |
| goed op de eerste pagina | 29 van 35 |
| pas later | BK-05.1 en BK-10.1 en BK-13.2 (p. 6), BK-02.2 (p. 4), BK-08.1 (p. 3), BK-12.1 (p. 2) |
| aanroepen per pad, zonder model | 3,0 |

**Wat dit zegt.**

1. **Elke verbinding die bestaat, is in code te leggen.** Delegatie (7/7), beleidsregel (8/8), uitspraak met tekststand
   (5/5), standpunt (5/5, plus 2 juiste leemtes), tekst op een peildatum (4/4), vervallen (2/2) en wetsgeschiedenis
   (2/2). Een keten die Lex niet rondmaakt, breekt dus niet op de tools maar op de keuze van begin en tool, of op het
   bladeren.
2. **Het bladeren is de zwakke plek.** De Leidraad bij art. 25 Iw staat in `verwijst_naar_deze` en `get_context` pas op
   pagina 6 (inkomende verwijzingen uit de hele graaf eerst); het besluit dat naar art. 25 verwijst op pagina 4, en de
   Leidraad bij art. 9 op pagina 2. Een model bladert zelden zo ver. Dat is het argument voor de omgevingstool van X2b
   (per soort verbinding een telling en de eerste paar), en een vraag voor de toolreview (X5a).
3. **De schakel *noemt* bestaat niet.** Van een bepaling naar een passage in de kennisbank of een eigen document is er
   geen tool; `zoek_in_document` vindt hoogstens tekst, en dan alleen met de api. Dat is G1, en wat X1a/X1b bouwen.
4. **Vervallen is in de graaf te zien, als je het vraagt.** `geldigheid` geeft voor art. 27a en 42b Iw de status
   *vervallen* en de bekendmaking; `get_artikel` geeft alleen de tekst "Vervallen". Een document dat zo'n artikel noemt,
   krijgt het signaal pas met X1c.

**Grenzen.** Dit is een bovengrens: de juiste tool met de juiste argumenten. Of Lex die kiest, meet de nulmeting met
model. De uitspraken komen live van LiDO en de Rechtspraak; een verwachte ECLI is gekozen uit de oudste, zodat de
uitslag niet verschuift als er nieuwe uitspraken bijkomen. De verwachtingen zijn concept.
