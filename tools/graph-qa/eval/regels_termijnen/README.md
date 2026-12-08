# Testset afleidingsregels Termijnen (december 2026)

Het werkgebied *Termijnen* zoals het op 8 december 2026 op acceptatie stond: van werkgebied tot geaccordeerde
afleidingsregels. Het is bevroren met `tools/graph-qa/eval/bevries_regels_termijnen.py`, en gemaakt voor plan
methode-gaten fase 4, deel 4c (R4): een testset voor de afleidingsregels. Net als een meetbestand pas je deze set achteraf
niet meer aan. Een nieuwe stand wordt een nieuwe map.

## Wat erin staat

| bestand | inhoud |
|---|---|
| `werkgebied.json` | Het dossier: analysevraag, afbakening, aanleiding, praktijkvoorbeelden, peildatum, bronselecties en deelvragen. |
| `bepalingen.json` | Per bronselectie de tekst per bronnode, de lagen (alle `geaccordeerd`), de markeringen, de relaties, impliciete partijen en het regelskelet. |
| `begrippen.json` | 21 begrippen, alle geaccordeerd, met koppelingen naar de markeringen. |
| `primair.json` | Per markering het begrip dat ze primair aanduidt (`primair` uit `GET …/begrippen`). |
| `regels.json` | R1–R8, elk volledig: gevallen, dragers met hun beoordeling, voorbeelden met oordeel, de poort, de gaten, de regeltekst en de opvolging. |
| `regelketen.json` | De afgeleide hiërarchie (`GET …/regels/hierarchie`). |
| `open_punten.json` | 20 open punten, alle besloten: 17 gekozen en 3 gesignaleerd. |
| `parameterwaarden.json` | De termijn van zes weken (art. 9 lid 1) en de drempel voor uitbetaling in één keer (Leidraad 9.3), elk met een tijdvak. |
| `scenarios.json` | S01 (happy) en de variant S02, beide geaccordeerd, met de naspeling per scenario en de controle van 1e. |
| `herleiding.json` | De herleiding per soort (G4). |
| `toets.json` | De werkgebiedtoets (G5). |

Er staan geen personen en geen tijdstippen in. Wie iets deed en wanneer, staat in de audit op acceptatie. De id's zijn
gebleven, omdat de bestanden naar elkaar verwijzen. Wettekst komt letterlijk uit de BWB; teksten uit het boek of uit
de readers staan er niet in.

## Hoe de set is gemaakt

1. **Werkgebied (activiteit 1).** Lex stelde het werkgebied samen met de vraagkaarten en zette het juridisch scenario op uit het
   praktijkvoorbeeld (G10c). De agent-jurist (Claude, via de acceptatie-MCP) beantwoordde de kaarten.
2. **Bronselectie per deelvraag.** De agent-jurist werkte de drie deelvragen af met Lex, in de vraagkaarten van de
   bronselectie (kernbepalingen, wat eraan hangt, afronden), en legde elke deelvraag vast als *beoordeeld*. Wat Lex
   niet voorstelde, noemde hij zelf. Ter analyse: art. 9 lid 1, 5, 6, 7, art. 24 lid 1 (met onderdelen en slottekst),
   lid 2 en lid 8 van de Invorderingswet 1990, art. 13 lid 1 AWR en Leidraad Invordering 2008, 9.3 en 9.5. Als context:
   art. 13 lid 2 AWR, art. 65 Mijnbouwwet, art. 4:93 lid 1 Awb, art. 9 lid 10 en 11 en art. 24 lid 5 Iw, en Leidraad
   9.2 en 24.1. Het dossier is volledig (aanleiding, context, doel, analysevraag, praktijkvoorbeeld, afbakening).
3. **Annotatie (activiteit 2).** Lex annoteerde de bepalingen. De agent-jurist beoordeelde elke markering en elk
   relatievoorstel, en vulde aan met eigen markeringen en relaties. Daarna zijn alle lagen afgerond, ook de twee lagen op
   contextbepalingen die Lex had gemaakt (art. 13 lid 2 AWR en art. 65 Mijnbouwwet).
4. **Begrippen (3a).** Lex stelde de begrippen voor. De agent-jurist schreef de definities en toelichtingen in eigen
   woorden, beoordeelde de dragende koppelingen en accordeerde.
5. **Regels (3b).** R1–R8 zijn ingevoerd met `api/scripts/importeer_regels_termijnen.py`, dat de begrippen en markeringen
   sinds deze PR op inhoud vindt in plaats van op vaste id's (herkomst `import`). De agent-jurist beoordeelde de dragers en
   besloot de open punten. Hij zette per geval minstens één nagerekend voorbeeld met `waarden` (zie hieronder), beoordeelde
   die als `juist` en accordeerde de regels. R3 en R6 zijn `geaccordeerd_als_beleidsregel`: ze rusten op de Leidraad.
6. **Scenario's en naspelen (3c, 4a).** S01 en S02 zijn nagespeeld. Bij S01 klopte één stap niet; dat werd een
   onderzoekspunt aan die stap, dat daarna besloten is.
7. **Bevriezen.** Het script leest alles via de BFF, met een accounttoken uit de omgeving.

### De voorbeelden

Elk voorbeeld is met de hand nagerekend tegen de wettekst. Waar het kon, staan de gevallen uit Leidraad 9.5 erin (een
maand: 15 maart → 15 april; zes weken: 15 maart → 26 april). Daarnaast:

- **R1**: 9, 10 en 12 termijnen (lid 5, 6 en 7).
- **R2**: 20 november + zes weken = 1 januari, via de laatste volzin van lid 5.
- **R4**: de vervaldagen per lid. Lid 6 is gelezen als "telkens aan het eind van de maand" (open punt 96f6c88e, gesignaleerd).
- **R5**: bedragen die deelbaar zijn; de afronding is gesignaleerd (aabe71c1).
- **R6**: € 40 en € 100 tegen de drempel van € 49, en derdenbeslag.
- **R7**: beide rijen van de slottekst van art. 24 lid 1.
- **R8**: de algemene bevoegdheid en de beperking tot dezelfde belasting en hetzelfde tijdvak.

De api zet bij elk voorbeeld het signaal "beoordeeld door wie het maakte": het team werkt onder één account.

## De set voor de regelmeting

`eval/regelsets/termijnen.json` is dezelfde stand in de vorm `regelmeting/1` van `eval/regels_meting.py` (fase 4b). Hij
wordt gemaakt uit de bestanden hierboven met `bevries_regels_termijnen.py --regelset`; deze map blijft de bron. De
verwachting komt uit de geaccordeerde regels:

- **dragers**: de dragers met rol `grondslag`, per klasse (Afleidingsregel, Rechtsbetrekking, Tijdsaanduiding);
- **regels**: per regel de naam van het uitvoerbegrip, de soort, de invoer op volgorde, het aantal gevallen en de
  grondslag. Drie regels (R2, R3, R4) hebben dezelfde uitvoer *vervaldag*; de meting koppelt per uitvoer, dus daar
  telt hoogstens één van de drie;
- **gaten**: alleen wat de api met een code geeft (skelet, regel, keten). Een gat zonder code, zoals een
  `uitzondering_op` naar een contextbron, staat hier niet in;
- **uitsluiting**: het oordeel van de jurist (`UITSLUITING` in het script). Bij R5 overlappen lid 5 en lid 6 met lid 7
  zoals de voorwaarden er nu staan: een positieve aanslag met een dagtekening vóór het jaar valt onder beide. De paren
  bij *vervaldag* dragen de regel erbij, want R2, R3 en R4 hebben dezelfde labels. R2 en R4 lid 5 en 6 overlappen (één
  termijn, dan geldt lid 4); R3 noemt niet op welke aanslagen hij ziet, dus niet vast te stellen;
- **kringen**: geen.

## Wat verschilt van november

De set van november (de proef in `docs/architectuur/proef-afleidingsregels-termijnen.md`) is niet opnieuw ingeladen, maar
opnieuw opgebouwd. Daardoor:

- **Andere id's.** Vandaar dat het importscript nu zoekt op inhoud (tekst, klasse, bronnode). Bij nul of meer dan één
  treffer stopt het.
- **Relaties met de hand.** De relaties die het team in november legde, stelde Lex nu niet allemaal voor. Wat ontbrak, is
  door de agent-jurist gelegd.
- **Het regelbegrip van R8** (ce401bb2) had geen aanduidende passage. Daarom is er een eigen markering Afleidingsregel op
  art. 24 lid 2 gekomen, gekoppeld als duiding.
- **Art. 9 lid 1** was eerst niet in de beoordeling meegenomen. De tien relatievoorstellen daar zijn later besloten.
- **`uitzondering_op` naar Awb 4:93 lid 3** kan nu, omdat een hele bepaling als eindpunt mag (M-1-1). Het open punt
  daarover is besloten met die relatie.
- **De drempel in Leidraad 9.3** is € 49 vanaf 1 juli 2026 (Stcrt. 2026, 23373). In de toestand van 1 januari tot en met
  30 juni 2026 was hij € 23. Beide staan als parameterwaarde met een tijdvak.
- **Art. 24 lid 8 Iw** stond niet in de set van november. Lex vond het bij deelvraag 2: het maakt verrekening mogelijk
  van een voorlopige aanslag tot een negatief bedrag, in afwijking van art. 4:93 lid 4 Awb. Het is precies de kern van
  het praktijkvoorbeeld. Lex annoteerde het (twee markeringen); de agent-jurist voegde de rechtsbetrekking en drie
  relaties toe, waaronder `uitzondering_op` naar Awb 4:93 lid 4 als hele bepaling. De regels R7 en R8 noemen het nog
  niet als drager.
- **Leidraad 9.2** (afwijking van de betalingstermijnen bij voorlopige teruggaven) vond Lex ook; het staat als context.
- **Scenario's, naspelen, herleiding en toets** bestonden in november nog niet.

## R3: passen de keuzes zonder vrije tekst?

Ja. Alle twintig open punten passen in de vorm van de skill, zonder een veld met vrije tekst buiten vraag, toelichting en
motivering:

| soort | aantal | wat het besluit draagt |
|---|---|---|
| interpretatiekeuze | 7 | 6 met twee lezingen, 1 met drie; elk gekozen, met motivering en methode |
| ontbrekend uitvoeringsbeleid | 6 | 3 gekozen (beleid gevonden), 3 gesignaleerd met `vorm: beleidsregel` |
| onderzoekspunt | 3 | getoetst, met de uitkomst als motivering |
| gat in de annotatie | 4 | opgelost in de annotatie |

Ze hangen aan een regel (22), een geval (8) of een scenariostap (1). De geadresseerde volgt uit de soort: 13 naar
`beleid`, 7 `intern`. Eén punt is omgehangen van R7 naar R8 (c3abf339, de bevoegdheid in Leidraad 24.3).

## Bevindingen

- **Lex verzon een naam** in het scenario ("Veritas Energie B.V."). De toets maakt er een voorbeeldnaam van, maar het
  model bedacht hem wel.
- **De scenario-intake koppelt geen deelvragen** aan de stappen als je het werkgebied achteraf aanvult. Dat moest met de
  hand.
- **De leesvorm van een scenario kun je niet terugsturen** als PATCH. Er moest een schrijfvorm van gemaakt worden.
- **`waardebereik.minimum` en `maximum` zijn tekst**, geen getallen. Dat is niet logisch voor een bedrag.
- **Lex stelde de relaties van november niet voor**, waaronder voorwaarde, uitzondering en toepassing tussen de leden.
- **Bepalingen noemen in de bronselectie** lukt niet als een lijst met komma's waarin een Leidraad-divisie staat
  ("Leidraad Invordering 2008 9.3"): Lex vraagt dan één bepaling per regel. Per regel, met "artikel 9.3 Leidraad
  Invordering 2008", vond hij ze wel.
- **De status van een deelvraag in de bronselectie** zet alleen Lex (de vraagkaarten); de BFF laat de statusroute niet
  door.
- **De subagents in `.claude/agents/`** (agent-jurist, -gegevensspecialist, -regelspecialist) volgen de methode-gaten van
  fase 1–3 niet: geen scenario's, naspelen, herleiding of toets.
- **De werkgebiedtoets geeft nog een tekort** op vier aspecten (`toets.json`), hoewel alles geaccordeerd is:
  - *Samenhang*: gaten in de diagrammen en losse markeringen.
  - *Begrippen*: geen voorbeelden, en definities die eindigen op een punt.
  - *Afleidingsregels*: regelbegrippen met "bepalen van de", en voorwaarden zonder markering.
  - *Praktijkvoorbeelden*: stappen zonder rechtsgevolg of zonder bron, en S02 is niet nagespeeld.

  *Dekking* stond eerst ook op tekort (drie deelvragen zonder bron); dat is opgelost met de bronselectie per deelvraag.
  Dat is bewust zo bevroren: de toets laat zien wat een geaccordeerd werkgebied nog mist.

## Hoe diep de review ging

De agent-jurist heeft elke markering, relatie, koppeling, drager en elk voorbeeld beoordeeld. Hij deed dat als één
analist onder één account, met de wettekst ernaast, maar zonder tweede lezer. De oordelen zijn dus geen referentieset van
een team. Gebruik de set als realistische invoer voor de keten en de poorten, niet als gouden standaard voor de
annotatie.
