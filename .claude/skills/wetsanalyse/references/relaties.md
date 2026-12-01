# Relaties tussen markeringen

Grondslag: [bronnen en beslisregister](bronnen.md): P18 en P24, met M01, M02, M04, M05, M06, M07 en M16.
Het besluit staat in ADR-011 (`docs/architectuur/adr-011-relaties-tussen-markeringen.md`).
De catalogus zelf staat in `relaties.json`, naast `SKILL.md`. Dit bestand legt uit hoe je hem gebruikt.

## Waarom relaties bij activiteit 2 horen

Een markering zegt welke juridische functie een formulering heeft. Een relatie zegt hoe twee markeringen
samenhangen. Je hebt ze nodig voor het diagram rond een centrale klasse (deelactiviteit 2c). Er zijn vier
centrale klassen: de rechtsbetrekking, het rechtsfeit, de afleidingsregel en de voorwaarde (M02).

- **De methode noemt de verbanden wel, maar geeft ze geen namen.** Het JAS-schema tekent lijnen zonder type
  (M04 H2). Per klasse beschrijven de omschrijvingen waarmee hij samenhangt.
  - Een rechtsbetrekking heeft een rechthebbende en een plichthebbende, en een voorwerp.
  - Een rechtsfeit creëert, wijzigt of beëindigt een rechtsbetrekking.
  - Een afleidingsregel heeft invoer en precies één uitvoer.
  - Een voorwaarde vergelijkt operanden: wat vergeleken wordt (een variabele, een tijdsaanduiding) is invoer van
    de voorwaarde, ook als er geen aparte operator gemarkeerd is (M04 H2:62).
  - Een variabele is een kenmerk van een subject, object, betrekking of feit.
  - Een rechtssubject staat in relatie tot rechtsobjecten, bijvoorbeeld als eigenaar of houder (M01 h.4 §1): "de
    gebruiker van het gebouw". In de catalogus `betrokken_object`; de aard van de relatie (eigenaar, houder, gebruiker)
    staat in de toelichting, niet in het type.
  - Een tijdsaanduiding neemt de relaties over van de klasse die zij verbijzondert (M01 h.4 §12): met het subtype
    *verbijzondert variabele* is zij bijvoorbeeld kenmerk van het aanslagbiljet, met *verbijzondert parameter* krijgt
    zij een parameterwaarde. Een plaatsaanduiding doet hetzelfde (M01 h.4 §13). De catalogus legt dat vast in
    `verbijzonderingen`.
  - Een voorwaarde en een afleidingsregel bestaan uit operanden en operatoren.

  Dat zijn de rollen in de catalogus (M01 h.4, M05).
- **Code, leesvorm, richting en drager zijn projectkeuzes.** Ze staan zo in de catalogus, met per type een
  bron, en `methodisch` zegt of het verband uit de methode komt.
- **Een rol hoort bij de relatie, niet bij de markering.** Hetzelfde rechtssubject kan in de ene
  rechtsbetrekking plichthebbende zijn en in de andere rechthebbende. Je zet nooit een rol als label op een
  element.

## Hoe je een relatie legt

1. **Begin bij de centrale klasse.** Neem de rechtsbetrekking, het rechtsfeit, de afleidingsregel of de
   voorwaarde, en zoek de markeringen die eraan hangen.
2. **Kies het type uit de catalogus.** Het klassenpaar moet passen (`van`, `naar`; bij `waarde` ook het
   subtype, en bij een tijdsaanduiding telt het subtype als de klasse die zij verbijzondert). Past geen type, dan leg je geen relatie. Een waarde of tak hoort in de toelichting, niet in het type.
3. **Een eindpunt mag in een andere bepaling liggen.** Een uitzondering in lid 5 kan naar een regel in lid 1
   wijzen, en een begrip uit een andere regeling kan de invoer zijn.
4. **Volgorde telt bij `invoer` en `operand`.** "A verminderd met B" is iets anders dan "B verminderd met A".
   Geef de operanden van een operator en de invoer van een regel een volgnummer zodra de volgorde de
   uitkomst verandert. Dat volgnummer is uniek per operator of regel.
5. **De partij die de tekst niet noemt, benoem je; alleen de jurist legt haar vast.** Zie *De partij die de tekst
   niet noemt* hieronder.
6. **Tekstuele relaties alleen waar de tekst ze uitdrukt.** `uitzondering_op` ("in afwijking van", "met
   uitzondering van") en `toepassing` ("is van toepassing", "vindt toepassing") leg je alleen als die
   woorden er staan. Ze zijn geen regelstructuur.
7. **Een hele bepaling als eindpunt, alleen waar de wet naar de hele bepaling verwijst.** Bij `uitzondering_op` en
   `toepassing` mag de kant naar een bepaling zijn in plaats van een markering ("In afwijking van artikel 4:93 Awb",
   "vindt het eerste lid toepassing"): de verwijzing wijst de bepaling aan, ook als die niet geannoteerd is of als
   context in het werkgebied staat. Een andere relatie wijst altijd een markering aan; een bepaling draagt geen relatie.
   Staat zo'n bepaling als context, dan is ze een kandidaat om te analyseren: de jurist beslist.

## De partij die de tekst niet noemt

De wet noemt vaak maar één van de twee partijen van een rechtsbetrekking: wie een recht heeft, of wie iets moet. De
andere partij volgt dan uit de regeling. Het boek noemt dat de dieptestructuur onder de tekst, en zegt dat je de andere
partij expliciet moet maken om de rechtsbetrekking te kunnen duiden (M01 h.4, §4.2.2 *Rechten en plichten* en §4.3.1).
Een rechtsbetrekking met één partij is dus niet af.

Zo doe je dat, zonder iets te verzinnen:

1. **Zoek eerst waar de partij wel staat.** In een ander lid, in de definities van de regeling, of in de bepaling die
   de bevoegdheid toekent. Staat zij daar letterlijk, koppel de relatie dan aan die markering.
2. **Staat zij nergens letterlijk, benoem haar dan als interpretatie.** Zeg wie het vermoedelijk is en uit welke
   bepaling dat volgt ("de ontvanger, op grond van artikel 3"). Het is een lezing, geen citaat: zet haar nooit tussen
   aanhalingstekens en geef haar geen tekstanker.
3. **Kun je haar niet onderbouwen, schrijf dan "onbekend"** en maak er een open punt van, met de bron die nodig is. Een
   waarschijnlijke partij zonder vindplaats ("de Staat", "de inspecteur") vul je niet in.

In de annotatie van Lex geldt daarnaast: alleen de jurist legt een impliciete partij vast (ADR-011). Lex noemt haar in
een antwoord of toelichting, als interpretatie met de vindplaats, en legt haar niet zelf als relatie vast.

## Het diagram rond een centrale klasse

De samenhang van activiteit 2 is in de methode een diagram per centrale klasse (M02 §3.4 activiteit 2,
deelactiviteit c, p. 32–35). Het toont de brontekst, de markeringen met hun klasse, en de verbanden daartussen. Het helpt
overzicht te houden tijdens het markeren, het werk te bespreken, en het slaat de brug tussen de gebeurtenis uit het
werkgebied (activiteit 1) en de markeringen. Het is een tussenresultaat: zodra elke formulering die een begrip verwacht er een heeft,
kan hetzelfde diagram met begrippen in plaats van formuleringen worden getekend, herleidbaar naar de markeringen (M02
p. 34–35; zie [begrippen](begrippen.md)).

Wat de bron over de vorm zegt, in eigen woorden:

- **Het vertrekpunt is een rechtsbetrekking bij een gebeurtenis.** De handleiding begint bij de rechtsbetrekking die bij
  een gebeurtenis (een rechtsfeit) uit het werkgebied hoort (M02 p. 33). Het rechtsfeit dat haar creëert, wijzigt of beëindigt, hoort dus in
  haar diagram en krijgt daarnaast geen los diagram. Een rechtsfeit zonder zo'n rechtsbetrekking in de bepaling, een
  afleidingsregel die nergens aan hangt en een voorwaarde met een drager elders zijn zelf een vertrekpunt.
- **Ook verder dan één stap.** De niet-centrale formuleringen hebben zelf ook verbanden (het voorwerp met de variabele die
  zijn kenmerk is, die variabele met de afleidingsregel die haar oplevert); die staan in hetzelfde diagram (M02 p. 34).
- **Alleen wat aan een centrale klasse hangt.** Een formulering die met geen enkele centrale formulering samenhangt, hoort
  niet in de analyse van deze gebeurtenis (M02 p. 35). Een markering die nergens aan hangt, is dus een signaal: de relatie
  mist, of de markering is overbodig.

## Wanneer is een diagram sluitend

De bron noemt per klasse met welke klassen zij samenhangt, en zegt bij een deel daarvan dat dat verband er *altijd* is
(M01 h.4, *Relatie met andere klassen*, per klasse). Die lijst staat in de catalogus onder `verwacht`, met per verband
de bron. Een diagram is sluitend als:

1. elke markering in de bepaling in een diagram staat, of als losse markering genoemd wordt;
2. elke markering in het diagram die niet alleen een eindpunt is (een knoop in een andere bepaling of een rechtsbetrekking
   met een eigen diagram), de verbanden heeft die de bron *altijd* verwacht, of ze als ontbrekend genoemd krijgt;
3. elke relatie een drager heeft: beide eindpunten bestaan en zijn niet afgewezen.

Wat de bron *altijd* verwacht:

- **rechtsbetrekking**: rechthebbende, plichthebbende (ook als de tekst er maar één noemt: zie *De partij die de tekst
  niet noemt*), voorwerp;
- **rechtsfeit**: de rechtsbetrekking die het creëert, wijzigt of beëindigt, het voorwerp, het tijdstip of de periode;
- **afleidingsregel**: uitvoer (precies één) en invoer;
- **voorwaarde**: de drager waarvoor zij geldt, en wat zij toetst (in een voorwaarde staat altijd een variabele, M02 p. 33);
- **variabele**: waarvan zij een kenmerk is; een **variabelewaarde** of **parameterwaarde**: waarvan zij een waarde is;
- **operator**: de regel of voorwaarde waarin zij werkt, en haar operanden;
- **delegatiebevoegdheid**: wie bevoegd is; **brondefinitie**: wat zij definieert.

Wat je *nagaat* maar niet eist, omdat de bron het alleen bij een soort van de klasse noemt of als gebruikelijk: wie een
rechtsfeit verricht (alleen bij een handeling, niet bij een gebeurtenis of tijdsverloop), het rechtsfeit waardoor een
rechtsbetrekking ontstaat (het staat vaak in een andere bepaling, of volgt uit de gebeurtenis van het werkgebied), de duur van een rechtsbetrekking,
voorwaarden en operatoren. Een tijds- of plaatsaanduiding neemt de verbanden over van de klasse die zij verbijzondert; het
diagram toetst haar op haar eigen klasse, want het verband waarmee zij in het diagram hangt (tijd van een rechtsfeit,
invoer van een regel) is al het verband dat de methode van haar vraagt.

Een ontbrekend verband is een signaal, geen fout: de tekst noemt het niet (dan staat het in een andere bepaling, of het
is een impliciete partij), of de relatie of markering mist nog. Het diagram noemt het; de jurist beslist.

### De maat per bepaling

Of de samenhang van een bepaling af is, telt het platform op één manier (projectkeuze, uit de regels hierboven):

- een **gat** is een verband dat de bron *altijd* verwacht, dat niet is vastgelegd en waarover de jurist niet besliste;
- een **losse markering** heeft geen geldende relatie en is zelf geen centrale formulering (de handleiding laat zulke
  markeringen niet meedoen, M02 p. 36; de leidraad zegt hetzelfde, M03 p. 12);
- wat je alleen *nagaat*, telt niet mee;
- een bepaling is **sluitend** als zij geen gaten en geen losse markeringen heeft. De maat geldt voor wat er nu staat,
  voorstellen van Lex meegerekend; een afgewezen markering of relatie telt niet.

### Een gat afhandelen

Een gat sluit je op een van vier manieren:

1. **Leg de relatie**, ook naar een markering in een andere bepaling (een partij in een ander lid, een term in een
   definitieartikel).
2. **Leg een impliciete partij vast** als de tekst een partij van een rechtsbetrekking niet noemt en de regeling haar
   wel aanwijst (*De partij die de tekst niet noemt*). Alleen de jurist doet dat.
3. **Geef een uitvoer zonder eigen formulering een begrip**: heeft de uitkomst van een afleidingsregel geen formulering
   in de tekst (de vervaldag in "De eerste termijn vervalt één maand na de dagtekening"), dan is zij een tussenresultaat.
   Zij krijgt een begrip dat op de markering van de regel rust, met de rol *afgeleid* (M01 §2.2.2; zie
   [afleidingsregels](afleidingsregels.md) en [begrippen](begrippen.md)). Dan telt het gat *uitvoer* niet meer: de
   uitvoer is vastgelegd, als begrip in plaats van als markering. Markeer het werkwoord niet als variabele: een variabele
   neem je zonder werkwoord (M02 p. 33).
4. **Besluit dat de tekst het niet draagt**: een open punt van de soort *gat in de annotatie* aan die markering, met de
   rol die ontbreekt en de reden (de rechtsbetrekking die dit rechtsfeit creëert, staat in een andere regeling; de wet
   noemt geen voorwerp). Zolang het punt open staat, telt het gat; heeft de jurist het besloten, dan telt het niet meer.
   Zo blijft zichtbaar wat er bewust niet is vastgelegd, en waarom.

Een losse markering sluit je door haar relatie te leggen, of door haar af te wijzen als zij niets bijdraagt aan een
centrale formulering. Lex stelt relaties voor; het besluit is van de jurist.

## Specialisatie en afleidingshiërarchie

Twee verbanden uit het boek die geen relatietype in de catalogus zijn, en waar je ze dan laat:

- **Specialisatie** (M01 h.4 §1 en §2): een rechtssubject of rechtsobject is een bijzondere vorm van een ander. Noteer
  het in de toelichting van de markering. Als begripsrelatie *soort van* krijgt het later een plek bij de begrippen
  (activiteit 3).
- **Afleidingshiërarchie** (M01 h.4 §6): een regel heeft de uitkomst van een andere regel nodig. Signaleer het bij de
  samenhang met de relatie `invoer`, die naar een andere bepaling mag wijzen. De keten van regels zelf (volgorde,
  vertakking) werk je uit bij het opstellen van regels (activiteit 3b).

## Zorgvuldig duiden

Vier dingen die bij het leggen van relaties vaak misgaan (M01 h.4, rechtsbetrekking en rechtsfeit):

- **Forceer geen volledige relatie.** Een verband dat de tekst niet draagt of dat nog niet vaststaat, krijgt die
  status. Een partij die de tekst niet noemt, benoem je met haar vindplaats of als onbekend (zie hierboven).
- **Een immuniteit is een eigen soort rechtsbetrekking.** Laat een onderbouwde immuniteit staan; maak er geen
  bevoegdheid onder een voorwaarde van zonder dat de tekst dat zegt.
- **Eén passage zonder sanctie maakt een verplichting nog niet zwak.** Of nakoming is af te dwingen, staat vaak in een
  andere bepaling.
- **Niet elke handeling is een rechtshandeling.** Controleer of het rechtsgevolg beoogd is en of de wet het eraan
  verbindt.

Drie patronen die helpen de soort te vinden (M16 §3.3.2 en §3.3.3; M07 Ar 5.17):

- **Een immuniteit staat vaak waar iets van rechtswege gebeurt.** "De bevoegdheid tot het vaststellen van de aanslag
  vervalt door verloop van drie jaren" (art. 11 lid 3 Awr) is een tijdsverloop dat de bevoegdheid van de inspecteur
  beëindigt. Daarna is de belastingplichtige immuun voor een aanslag over die schuld.
- **Een uitgeoefende bevoegdheid schept vaak een plicht.** De inspecteur "kan uitnodigen tot het doen van aangifte"
  (art. 6 Awr); wie is uitgenodigd, moet aangifte doen (art. 8 Awr). De gehoudenheid tegenover een bevoegdheid staat
  vaak niet in de tekst, ook niet als het werkwoord zacht klinkt. Maak haar expliciet zoals een partij die de tekst
  niet noemt.
- **Vergunning, ontheffing, vrijstelling en erkenning.** Een vergunning staat een handeling toe en is meestal een
  uitzondering op een verbod elders in de wet. Een ontheffing maakt een uitzondering voor één geval, een vrijstelling
  voor een categorie. Een erkenning stelt vast dat iemand aan eisen voldoet. Zoek bij een vergunning, ontheffing of
  vrijstelling het verbod of gebod waarop zij een uitzondering is: daar hangt zij aan.

Markeer een formulering ook niet als afleidingsregel omdat zij een gevolg beschrijft: de klasse volgt uit haar eigen
omschrijving, en het verband leg je vast als relatie.

Een relatietabel is verplicht waar relaties voorkomen; een diagram is aanvullend. De tabel blijft leidend.

## Kardinaliteit is een signaal

Een afleidingsregel heeft precies één uitvoer en minstens één invoer. Een regel zonder uitvoer of zonder
invoer is onvolledig geannoteerd. Dat is een signaal voor de jurist en geen weigering: de graafcontrole
meldt het, het schrijfpad laat het toe. Zo kun je een diagram stap voor stap opbouwen.

## Het regelskelet

De relaties rond een afleidingsregel zijn de grondstof voor activiteit 3b. Met uitvoer, invoer (op volgorde),
operatoren en operanden, voorwaarden, parameters met hun waarde, tijd en uitzonderingen kan een regel later
in natuurlijke taal worden opgesteld. De naam "bepalen X" en de begrippen komen dan uit activiteit 3.
Een regelskelet is compleet als de regel, zijn uitvoer, zijn invoer en zijn voorwaarden gemarkeerd en
verbonden zijn.

## Wat niet in activiteit 2 hoort

- Relaties tussen afleidingsregels: vertakking, volgorde en herhaling. Die ontstaan bij het opstellen van
  regels (3b).
- Een waarde of tak als label op een lijn ("is gesteld op zes weken", "wel of geen schrikkeljaar"). Dat is
  regelinhoud.
- Specialisatie als relatietype. In activiteit 2 staat zij in de toelichting; als begripsrelatie *soort van* hoort
  zij bij activiteit 3.
- Rechtsgevolg en juridisch relevant feit als eigen element. Die horen bij de methode wetsuitvoering (JRM), niet bij
  een wetsanalyse. Dat een rechtsfeit een rechtsbetrekking creëert, wijzigt of beëindigt, leg je hier wel vast: als
  relatie.
- Feittypen, objecttypen, datatypen en de syntaxis van RegelSpraak (3b en 6).
