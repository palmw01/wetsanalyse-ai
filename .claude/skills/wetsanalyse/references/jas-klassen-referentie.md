# JAS-klassen – volledige referentie

Grondslag: [bronnen en beslisregister](bronnen.md) — M04, M01, P05, P07, P18.
De dertien klassen van het Juridisch Analyseschema, zoals vastgelegd in de officiële
Rijksspecificatie. Dit zijn de **enige** toegestane klassen; verzin er geen bij.

**Bron.** `docs/wetsanalyse/wetsanalyse-rijk/H2-JAS.md` (BZK, W3C-licentie – zie
`wetsanalyse-rijk/BRON.md`) en de JAS-tabel `docs/wetsanalyse/wa-table.png`. Per klasse staan de
drie bronvelden *omschrijving / vraag / uitdrukkingswijze* hier **volledig**, met regelverwijzing,
plus de korte definitie uit de tabel. Regelverwijzingen zoals `H2:44` betekenen: `H2-JAS.md`,
regel 44.

**Waarom deze referentie er is.** De compacte tabel in `SKILL.md` volstaat voor het gewone geval.
Sla dit bestand op zodra je twijfelt tussen twee klassen, een grensgeval tegenkomt, of de
uitdrukkingswijze van een klasse precies wilt weten.

## Inhoud

- Dertien klassen, zestien rijen
- Samenloop en bronstatus
- 1 Rechtssubject · 2 Rechtsobject · 3 Rechtsbetrekking · 4 Rechtsfeit · 5 Voorwaarde · 6 Afleidingsregel
- 7 Variabele en variabelewaarde · 8 Parameter en parameterwaarde · 9 Operator · 10 Tijdsaanduiding
- 11 Plaatsaanduiding · 12 Delegatiebevoegdheid en delegatie-invulling · 13 Brondefinitie

Per klasse staan eerst de drie bronvelden uit de Rijksspecificatie, daarna wat het boek ernaast zet (M01 h.4, in
eigen woorden): subklassen, de samenhang met andere klassen, en de afbakening tegenover klassen waarmee zij verward
wordt. Alleen de drie bronvelden gaan naar de annotatieketen van Lex; de rest is voor wie de skill leest.

Zoek je één klasse, ga dan direct naar haar kop; je hoeft dit bestand niet helemaal te lezen.

## Dertien klassen, zestien rijen

De JAS-tabel nummert **zestien** rijen; onze labelset telt er dertien. Drie paren zijn
samengevoegd omdat de bron ze "vanwege de nauwe samenhang" (`H2:80`, `H2:89`, `H2:125`) gezamenlijk
behandelt:

| tabelrijen | onze klasse |
|---|---|
| 7 Variabele + 8 Variabelewaarde | Variabele en variabelewaarde |
| 9 Parameter + 10 Parameterwaarde | Parameter en parameterwaarde |
| 14 Delegatiebevoegdheid + 15 Delegatie-invulling | Delegatiebevoegdheid en delegatie-invulling |

Het onderscheid binnen een paar blijft inhoudelijk gelden — een parameter is de *beschrijving*,
een parameterwaarde de *concrete waarde* — maar beide krijgen hetzelfde label. Zeg in de
`toelichting` welke helft je bedoelt.

## Samenloop en bronstatus

Deze bronvelden zijn herkenningshulp; uitdrukkingswijzen zijn geen contextloze
beslisregels. De ordening in H3 rechtvaardigt geen algemene 'diepste klasse wint'.
Alleen de expliciete tijd/plaats-voorrang boven variabele/parameter geldt bij dezelfde
functie; de tijdsaanduiding legt dan met haar subtype vast welke klasse zij verbijzondert:
*verbijzondert parameter* (een duur, een vaste datum) of *verbijzondert variabele* (een moment dat per geval
verschilt), en zij neemt de relaties van die klasse over (zie §10, *Verbijzondering*). Andere samenloop: onderscheid overlap van
concurrerende interpretaties.
Lees [fragmentgrenzen](markeren-fragmentgrenzen.md) en de [markeringslijst](markeringslijst.md) voor de
projectregels, en [voorbeelden](voorbeelden.md) voor een uitgewerkte bepaling.

---

## 1. Rechtssubject

**Omschrijving** (`H2:26`) — Een rechtssubject is de drager van rechten en plichten. Het is een
partij in een rechtsbetrekking.

**Vraag** (`H2:27`) — Wie heeft het recht? Wie heeft de plicht? Van wie is een rechtsobject? Bij
wie hoort een waarde?

**Uitdrukkingswijze** (`H2:28`) — Te herkennen aan een zelfstandig naamwoord waarmee een persoon
of andere entiteit wordt beschreven, of aan een persoonlijk voornaamwoord zoals ‘hij’, ‘zij’ en
soms ook ‘het’. Maar ook een onbepaald of betrekkelijk voornaamwoord kan wijzen op een
rechtssubject, bijvoorbeeld ‘iemand’, ‘een ieder’ of ‘degene’.

**Uit de JAS-tabel** (rij 1) — "Drager van rechten en plichten. Natuurlijke persoon of
rechtspersoon. Partij in een rechtsbetrekking **of bij een rechtsfeit**."

> De tabel is hier ruimer dan de prozatekst: een rechtssubject kan ook partij zijn bij een
> *rechtsfeit*, niet alleen bij een rechtsbetrekking.

**Specialisatie** (M01 h.4 §1, *Relatie met eigen klasse*) — Een rechtssubject kan een bijzondere vorm van een ander
zijn: een binnenlandse belastingplichtige is een natuurlijke persoon. Wat voor het algemene subject geldt (kenmerken,
rechtsbetrekkingen, rechtsfeiten), geldt dan ook voor het bijzondere. Bovenaan staat de persoon, met daaronder de
natuurlijke persoon en de rechtspersoon. Noteer een specialisatie in de toelichting; het is geen relatietype (zie
[relaties](relaties.md)).

**Samenhang** (M01 h.4 §1, *Relatie met andere klassen*) — Een rechtssubject is partij in een of meer
rechtsbetrekkingen, verricht een rechtsfeit of ondervindt de gevolgen ervan, en kan eigenaar of houder van een
rechtsobject zijn. In de catalogus: `rechthebbende`, `plichthebbende`, `verricht`, `bevoegde`.

**Afbakening**

- *Rechtsobject* — beide zijn een naamwoordgroep. De toets is de functie: draagt het een recht of plicht (subject), of
  gaat het recht of de plicht erover (object)? Ook een persoon kan voorwerp zijn.
- *Variabele en variabelewaarde* — een kenmerk van een persoon ("gehuwd", "ouder dan 18") is een variabele, niet een
  tweede subject. Markeer het subject en het kenmerk apart als beide een functie dragen.
- *Plaatsaanduiding* — "de gemeente" is een subject als zij handelt of iets moet, en een plaats als zij een gebied
  aanwijst.

---

## 2. Rechtsobject

**Omschrijving** (`H2:35`) — Een rechtsobject is het voorwerp van een rechtsbetrekking en/of
rechtsfeit. Een rechtsobject kan zowel een fysieke (bijvoorbeeld een personenauto of een huis) als
een niet-fysieke verschijningsvorm (bijvoorbeeld medische zorg) hebben.

**Vraag** (`H2:36`) — Wat is het voorwerp van een recht of plicht? Waar is het rechtssubject
eigenaar of houder van? Waar heeft een waarde betrekking op? Waarover is iets verschuldigd?

**Uitdrukkingswijze** (`H2:37`) — Te herkennen aan een zelfstandig naamwoord waarmee het voorwerp
van een recht of plicht wordt omschreven, bijvoorbeeld een studie, een woning of een
dienstbetrekking. Ook een aanwijzend of betrekkelijk voornaamwoord kan wijzen op een rechtsobject,
bijvoorbeeld ‘dat’, ‘hetgeen’ en ‘welk(e)’.

**Uit de JAS-tabel** (rij 2) — "Voorwerp van een rechtsbetrekking of rechtsfeit met een fysieke of
een niet-fysieke verschijningsvorm."

**Specialisatie** (M01 h.4 §2, *Relatie met eigen klasse*) — Ook een rechtsobject kan een bijzondere vorm van een ander
zijn: een personenauto is een motorrijtuig. De kenmerken van het algemene object gelden voor het bijzondere.

**Samenhang** (M01 h.4 §2, *Relatie met andere klassen*) — Een rechtsobject is het voorwerp van een rechtsbetrekking
of rechtsfeit, en heeft kenmerken met een waarde (het loon bij een dienstbetrekking). In de catalogus: `voorwerp`,
`kenmerk`, `onderdeel`.

**Afbakening**

- *Rechtssubject* — beide zijn een naamwoordgroep; de functie beslist, niet het woord. Draagt het een recht of plicht,
  dan is het een subject; gaat het recht of de plicht erover, dan een object.
- *Variabele en variabelewaarde* — een bedrag of toeslag is voorwerp als het recht of de plicht erover gaat ("recht
  op een toeslag"), en een variabele als het een kenmerk met een waarde is ("de hoogte van de toeslag").
- *Rechtsfeit* — een handeling als zelfstandig naamwoord ("de betaling") is voorwerp als de norm erover gaat, en
  rechtsfeit als zij de juridische toestand verandert.

---

## 3. Rechtsbetrekking

**Omschrijving** (`H2:44`) — Een rechtsbetrekking is een juridische relatie tussen twee
rechtssubjecten en beschrijft een specifieke juridische toestand tussen deze rechtssubjecten. Een
van deze rechtssubjecten heeft een plicht en de ander het bijbehorend recht. De algemene juridische
toestand van een rechtssubject is de verzameling van alle specifieke rechtsbetrekkingen waarin dit
rechtssubject als rechthebbende of plichthebbende partij optreedt.

**Vraag** (`H2:45`) — Hoe verhouden twee rechtssubjecten zich tot elkaar? Welke relatie(s) hebben
twee rechtssubjecten met elkaar?

**Uitdrukkingswijze** (`H2:46`) — Te herkennen aan een of meer werkwoorden, langs **twee**
herkenningsroutes:

- *hoofdwerkwoord met hulpwerkwoord* — bij een recht: ‘kan verzoeken’, ‘mag wijzigen’; bij een
  plicht: ‘stelt vast’, ‘mag niet inhalen’, ‘is verplicht informatie te verstrekken’, ‘moet
  informeren’, ‘dient te voldoen’.
- *samengesteld werkwoord* — bij een recht: ‘heeft recht op’, ‘heeft aanspraak op’; bij een plicht:
  ‘heeft de plicht om’, ‘draagt de last om’.

**Uit de JAS-tabel** (rij 3) — "Juridische relatie tussen twee rechtssubjecten waarvan het ene
rechtssubject rechthebbend en het andere rechtssubject plichthebbend is."

**Subklassen** (M01 h.4 §3, *Subklassen*; in eigen woorden) — Het boek onderscheidt vier soorten, naar Hohfeld. Noem
een soort alleen als de tekst haar draagt; een markering krijgt er geen eigen label voor.

- *Aanspraak tegenover verplichting* — de ene partij moet iets doen of laten, de andere kan daarop aanspraak maken. Dit
  is de meest voorkomende soort. Drie varianten, naar wat er kan als de verplichting niet wordt nagekomen: direct af te
  dwingen; pas af te dwingen na een ingebrekestelling of aanmaning; of niet af te dwingen. Of nakoming af te dwingen
  is, staat vaak in een andere bepaling: één passage zonder sanctie maakt een verplichting niet zwak.
- *Bevoegdheid tegenover gehoudenheid* — de ene partij kan een rechtshandeling verrichten, de andere is daaraan
  onderworpen. *Gebonden*: de bevoegdheid moet worden uitgeoefend als aan de voorwaarden is voldaan; te herkennen aan
  de tegenwoordige tijd ("kent toe", "neemt het besluit") of aan een werkwoord als "moeten". *Discretionair*: er is ruimte om haar wel of niet uit te
  oefenen, of om af te wegen; te herkennen aan "kan", "naar zijn oordeel", "naar zijn mening" (M01 h.4 §4.2.2).
- *Immuniteit tegenover geen bevoegdheid* — een partij is gevrijwaard van de bevoegdheid van een ander. Lastig te
  onderscheiden van een bevoegdheid onder een voorwaarde: een termijn waarna een bevoegdheid vervalt, is een voorwaarde
  in de tijd, geen immuniteit. Laat een onderbouwde immuniteit staan.
- *Vrijheid tegenover geen aanspraak* — een partij mag kiezen, en een ander kan daar niets tegen inbrengen. Hier horen
  geen rechtsfeiten bij.

**Samenhang** (M01 h.4 §3, *Relatie met andere klassen*) — Een rechtsbetrekking heeft altijd twee partijen en een
voorwerp, vaak een duur, en ontstaat, wijzigt of eindigt door een rechtsfeit. Loop bij elke rechtsbetrekking na: wie
is rechthebbende, wie plichthebbende, wat is het voorwerp, welke voorwaarden gelden, en hoe lang geldt zij? Noemt de
tekst een partij niet, maak haar dan expliciet als interpretatie met de bepaling waar de regeling haar noemt, nooit
als citaat (uitgewerkt in relaties.md). In de catalogus: `rechthebbende`, `plichthebbende`,
`voorwerp`, `voorwaarde`, `tijd`, en vanuit het rechtsfeit `creeert`, `wijzigt`, `beeindigt`.

**Afbakening**

- *Rechtsfeit* — een rechtsbetrekking is een toestand (een recht of plicht die geldt), een rechtsfeit een verandering
  die zo'n toestand doet ontstaan, wijzigen of eindigen. "Mag oversteken" is de norm; het oversteken zelf is een
  handeling.
- *Afleidingsregel* — "is … verschuldigd" kan een plicht uitdrukken of de uitkomst van een berekening inleiden. Staat
  er hoe het bedrag wordt bepaald, dan is dat deel de afleidingsregel; de plicht om te betalen blijft de
  rechtsbetrekking.
- *Delegatiebevoegdheid en delegatie-invulling* — "kunnen regels worden gesteld" is een bevoegdheid, maar de meer
  specifieke klasse gaat voor: delegatie.

---

## 4. Rechtsfeit

**Omschrijving** (`H2:53`) — Een rechtsfeit is een handeling of gebeurtenis die, of tijdsverloop
dat een wijziging in de juridische toestand teweegbrengt. Aan een rechtsfeit zijn dus
rechtsgevolgen verbonden die een rechtsbetrekking creëren, wijzigen of beëindigen.

**Vraag** (`H2:54`) — Wat is de gebeurtenis of handeling die, of het tijdsverloop dat gevolgen
heeft voor de rechtsbetrekking?

**Uitdrukkingswijze** (`H2:55`) — Te herkennen aan een actieve werkwoordsvorm, al dan niet in
combinatie met een zelfstandig naamwoord, zoals ‘indienen van een bezwaarschrift’, ‘toekennen van
een subsidie’, ‘horen van belanghebbende’ of ‘kenbaar maken van elektronische bereikbaarheid’.

**Uit de JAS-tabel** (rij 4) — "Handeling of gebeurtenis die, of tijdsverloop dat een wijziging in
de juridische toestand teweegbrengt."

**Onderscheid met rechtsbetrekking.** Beide zijn werkwoordelijk. Een rechtsbetrekking beschrijft
een *toestand* (‘mag’, ‘moet’, ‘heeft recht op’); een rechtsfeit beschrijft een *verandering* en
staat vaak in genominaliseerde vorm (‘indienen van…’).

**Subklassen** (M01 h.4 §4, *Subklassen*; in eigen woorden) — Vier soorten. Noem een soort alleen als de tekst haar
draagt.

- *Rechtshandeling* — een handeling die op het rechtsgevolg gericht is (een bezwaarschrift indienen, een besluit
  nemen). Niet elke handeling is een rechtshandeling: controleer of het gevolg beoogd is en of de wet het eraan
  verbindt.
- *Feitelijke handeling met rechtsgevolg* — het gevolg treedt in zonder dat het beoogd was (schade veroorzaken).
- *Gebeurtenis met rechtsgevolg* — niemand handelt (een overlijden).
- *Tijdsverloop met rechtsgevolg* — een termijn verstrijkt en daardoor verandert er iets.

**Samenhang** (M01 h.4 §4, *Relatie met andere klassen*) — Een rechtsfeit werkt altijd op een rechtsbetrekking (het
creëert, wijzigt of beëindigt haar), heeft een voorwerp, en hangt aan een tijdstip of periode. Een handeling heeft
bovendien een subject dat haar verricht. Loop na: welke rechtsbetrekking raakt het, wie verricht het, wat is het
voorwerp, en wanneer? Vind je geen rechtsbetrekking waarop het werkt, dan is het waarschijnlijk geen rechtsfeit. In de
catalogus: `creeert`, `wijzigt`, `beeindigt`, `verricht`, `voorwerp`, `tijd`.

**Afbakening**

- *Voorwaarde* — dezelfde handeling kan rechtsfeit zijn (zij verandert de toestand) of een eis voor een gevolg
  ("indien hij betaalt"). In een voorwaardelijke bijzin is zij een voorwaarde; de handeling daarbinnen kan daarnaast
  een eigen markering krijgen als zij elders als rechtsfeit werkt.
- *Tijdsaanduiding* — "het verstrijken van de termijn" is tijdsverloop met rechtsgevolg; "zes weken na de dagtekening"
  is de tijdsaanduiding. De startgebeurtenis in een termijn hoort bij de tijdsaanduiding.
- *Rechtsobject* — een handeling als zelfstandig naamwoord is voorwerp als de norm erover gaat. Heeft zij een eigen
  voorwerp ("het indienen van een bezwaarschrift"), dan is dat voorwerp het rechtsobject.

---

## 5. Voorwaarde

**Omschrijving** (`H2:62`) — Een voorwaarde is een conditie die beschrijft aan welke omstandigheid
voldaan moet zijn voor het intreden van een rechtsgevolg. Een voorwaarde kan ook betrekking hebben
op een rechtssubject of op een waarde die bij een rechtsobject of bij een afleidingsregel hoort.
Een voorwaarde bevat vaste elementen, die in de logica operanden en operatoren worden genoemd.
Operanden kunnen rechtssubjecten of rechtsobjecten, eigenschappen van rechtssubjecten of
rechtsobjecten, berekeningen of waarden zijn. Een operator is de beschrijving van een vergelijking
die in de voorwaarde voorkomt, zoals ‘groter dan’, ‘kleiner dan’ en ‘gelijk aan’.

**Vraag** (`H2:63`) — Welke eisen worden gesteld aan een rechtssubject, een rechtsobject, een
rechtsbetrekking of een rechtsfeit? Onder welke omstandigheden geldt een waarde bij een
rechtsobject?

**Uitdrukkingswijze** (`H2:64`) — Te herkennen aan een voorwaardelijke bijzin, in de meeste
gevallen ingeleid door een voegwoord zoals ‘indien’, ‘als’, ‘tenzij’, ‘mits’ of een combinatie van
woorden, zoals ‘met dien verstande dat’ of ‘met uitzondering van’. Ook kan een voorwaarde afgeleid
worden uit een **bijwoord bij een werkwoord**, zoals ‘schriftelijk’ of ‘elektronisch’. Voorwaarden
kunnen enkelvoudig of samengesteld zijn: een samengestelde voorwaarde bestaat uit verschillende
eisen die alle vervuld moeten zijn (cumulatief) of waarvan er één vervuld moet zijn (alternatief).

**Uit de JAS-tabel** (rij 5) — "Conditie bij een rechtssubject, rechtsobject, rechtsbetrekking,
rechtsfeit **of afleidingsregel**. Bepaalt aan welke eisen voldaan moet worden."

> *Uit het boek, niet uit H2:* **‘voor zover’** leidt ook een voorwaarde in. H2:64 noemt het niet; het boek
> classificeert "Voor zover geen toepassing is gegeven aan …" en "voor zover de geadresseerde kenbaar heeft gemaakt
> dat …" als voorwaarde (M01 h.7, Awb 2:9 en 2:13), en ook "voor zover van toepassing".

**Let op** — een voorwaarde hoeft geen voegwoord te hebben. Een bijwoord (‘schriftelijk’) of een
voorzetselbepaling draagt hem net zo goed.

**Samengestelde voorwaarden** (M01 h.4 §5; M04 H2:64) — Naast "en" en "of" zeggen ook "in elk geval" en "ten minste"
iets over de samenhang. Een opsomming onder een aanhef als "bevat ten minste:" is een samengestelde voorwaarde: elk
onderdeel ("de naam en het adres van de indiener") is een eis, en dus een eigen Voorwaarde (M01 h.4 §5, Awb 6:5). "Bevat ten minste a en b" is cumulatief en vaak niet uitputtend: zoek dan of een andere
bepaling of een beleidsregel er eisen aan toevoegt. Een voorwaarde kan zelf weer een samengestelde voorwaarde
bevatten; leg het bereik vast voor je classificeert.

**Samenhang** (M01 h.4 §5, *Relatie met andere klassen*) — Een voorwaarde hoort bij een rechtsfeit, rechtsbetrekking,
rechtssubject of rechtsobject, of is deel van een afleidingsregel. Een voorwaarde zonder iets waarop zij werkt, is
onvolledig. Wat zij vergelijkt, is haar invoer. In de catalogus: `voorwaarde`, `invoer`, `operator_in`.

**Afbakening**

- *Rechtsfeit* — dezelfde handeling is een rechtsfeit als zij de toestand verandert, en een voorwaarde als zij een eis
  is voor een gevolg ("indien hij betaalt").
- *Operator* — de vergelijking binnen de voorwaarde ("meer bedraagt dan") is de operator; de voorwaarde is het geheel.
- *Afleidingsregel* — een regel die bepaalt óf een recht bestaat, is een beslisregel (afleidingsregel) met voorwaarden
  erin. Een losse eis is alleen een voorwaarde.
- *Brondefinitie* — een definitie bevat vaak eisen ("voor zover …"). Het geheel is de brondefinitie; de eis daarin kan
  een eigen markering Voorwaarde krijgen.
- *Variabele en variabelewaarde* — in een voorwaarde staat altijd een variabele (M02 p. 33, deelactiviteit 2b). De
  propositie in een voorwaardelijke bijzin ("Indien een bestuursorgaan een elektronisch bericht niet met succes kan
  bezorgen …") is een ja/nee-variabele: het boek markeert "een elektronisch bericht niet met succes kan bezorgen bij de
  geadresseerde" en "een vormvoorschrift zich daartegen verzet" als variabele met de waarde ja of nee (M01 h.7, Awb
  2:7 en 2:11). Het voegwoord hoort bij de voorwaarde, niet bij de variabele.
- *Rechtsfeit* — staat in de voorwaardelijke bijzin een handeling ("Indien een bestuursorgaan een bericht elektronisch
  verzendt"), dan krijgt die handeling een eigen markering Rechtsfeit, zonder het voegwoord (M01 h.7, Awb 2:10: "een
  bericht elektronisch verzendt", "heeft laten weten een dergelijke kennisgeving niet te willen ontvangen").
- *Tijdsaanduiding* — een voorwaarde kan op een tijdsverloop slaan: een handeling moet binnen een termijn plaatsvinden om
  rechtsgevolg te hebben, of een bevoegdheid vervalt na een termijn (M01 h.4 §4.2.2 *Voorwaarden*; §3 bij Awb 3:18 en AWR
  11). De termijn blijft een Tijdsaanduiding; stelt de tekst haar als eis, dan kan het zinsdeel daarnaast een Voorwaarde
  zijn.

---

## 6. Afleidingsregel

**Omschrijving** (`H2:71`) — Een afleidingsregel is een regel die nieuwe feiten of waarden creëert
met behulp van bestaande feiten of waarden. Te denken valt aan regels die bepalen of een recht
bestaat (een *beslisregel*), of die de hoogte en duur van een recht bepalen (een *rekenregel*). De
variabele die vastgesteld wordt door de afleidingsregels, noemen we **uitvoervariabele**. Bij een
rekenregel is dit de uitkomst van de rekensom; bij een beslisregel een conclusie als ja/nee of
waar/onwaar. De variabelen die gebruikt worden voor de vaststelling, noemen we
**invoervariabelen**. Als sprake is van vaste getallen of waarden in een afleidingsregel die over
een periode gelijk zijn voor alle rechtssubjecten en rechtsobjecten, noemen we deze **parameters**.

Afleidingsregels worden ook gebruikt om te bepalen of een rechtssubject of rechtsobject tot een
bepaalde doelgroep behoort; het gaat dan om het afleiden van **specialisaties** van
rechtssubjecten en rechtsobjecten op basis van bepaalde kenmerken.

**Vraag** (`H2:72`) — Hoe wordt een variabele berekend of afgeleid? Hoe wordt een specifiek
rechtssubject of rechtsobject bepaald?

**Uitdrukkingswijze** (`H2:73`) — Te herkennen aan woorden die duiden op een berekening of
afleiding, zoals ‘is (…) verminderd met’, ‘bedraagt (…) vermeerderd met’, ‘wordt gesteld op’ of
‘is het gezamenlijke bedrag van’, maar ook eenvoudigweg ‘en’.

**Uit de JAS-tabel** (rij 6) — "Regel die op basis van bestaande feiten of waarden nieuwe feiten of
waarden creëert."

**Specialisaties afleiden en afleidingshiërarchie** (M01 h.4 §6) — "Wordt beschouwd als" en "zijn" leiden af of
iemand of iets tot een groep hoort: ook dat is een afleidingsregel, met een rechtssubject of rechtsobject als uitvoer.
Een afleidingsregel kan de uitkomst van een andere regel nodig hebben (eerst het dagloon, dan de uitkering). Signaleer
dat bij de samenhang: de invoer van deze regel is de uitvoer van een andere bepaling. Het uitwerken van die keten hoort
bij het opstellen van regels (activiteit 3b).

**Andere vormen** (M01 h.3 stap 3a, h.6 en h.7) — Ook een begrenzing is een afleiding: "wordt ten minste op nihil
gesteld" en "wordt tot geen hoger bedrag in aanmerking genomen dan" leveren elk een eigen uitkomst (het bedrag na de
nihilstelling, het bedrag na de maximumstelling). In de nihilstelling is "ten minste op nihil gesteld" daarnaast een
Voorwaarde (alleen als het bedrag negatief is), en "nihil" een vaste waarde zonder eigen begrip (M01 h.6, Zvw 43
lid 3). Twee bewerkingen in één lid, verbonden door "en", zijn twee afleidingsregels. En een tijdstip kan worden afgeleid: "geldt als tijdstip" of "is
invorderbaar zes weken na de dagtekening" bepaalt een tijdstip uit andere waarden. Dan is de duur ("zes weken") invoer
en het woord "na" de operator (zie §10, *Verbijzondering*).

**Samenhang** (M01 h.4 §6, *Relatie met andere klassen*) — Een afleidingsregel heeft altijd precies één uitvoer (een
variabele, rechtssubject of rechtsobject), en invoer, operatoren en vaak voorwaarden. In de catalogus: `uitvoer`,
`invoer`, `operator_in`, `voorwaarde`.

**Afbakening**

- *Parameter en parameterwaarde* — "bedraagt € 23" legt een waarde vast en is geen berekening: parameter. Pas met
  invoer en een bewerking is het een afleidingsregel.
- *Rechtsbetrekking* — "is … verschuldigd" kan een plicht uitdrukken (rechtsbetrekking) of de uitkomst van een
  berekening inleiden. Staat er hoe het bedrag wordt bepaald, dan is dat deel de afleidingsregel.
- *Voorwaarde* — een beslisregel bevat voorwaarden; de voorwaarden zijn deel van de regel, niet de regel.
- *Operator* — de afleidingsregel is de regel als geheel, de operator het woord dat daarbinnen verbindt ("vermeerderd
  met"); beide markeren mag.

---

## 7. Variabele en variabelewaarde

**Omschrijving** (`H2:80`) — Een *variabele* is een kenmerk van een rechtssubject, rechtsobject,
rechtsbetrekking of rechtsfeit dat voor verschillende instanties daarvan (dus voor specifieke
personen, zaken, relaties, handelingen of gebeurtenissen in de werkelijkheid) een andere waarde kan
hebben. Een *variabelewaarde* geeft de waarde aan die een bepaalde variabele kan hebben. De wijze
waarop een variabelewaarde is omschreven in wetgeving kan een beperking in de mogelijke waarden
voor een variabele inhouden, of een voorwaarde aan een variabele stellen.

**Vraag** (`H2:81`) — Wat zijn de specifieke kenmerken van een rechtsobject, rechtssubject,
rechtsbetrekking of rechtsfeit? Welke eigenschappen worden genoemd? Welke waarde heeft een
rechtsobject? Hoe lang of hoe hoog is een rechtsobject? En voor de waarde: welk bedrag, welke duur
of welke hoogte hoort bij deze variabele?

**Uitdrukkingswijze** (`H2:82`) — vier varianten:

- **getal of datum** — een concreet bedrag, een concrete datum, een concrete tijdsduur of een
  andere numerieke waarde;
- **tekst** — bijvoorbeeld de variabele ‘naam van een werkgever’;
- **enumeratiewaarde** — een limitatieve opsomming van de mogelijke waarden, in getallen of tekst;
- **booleaanse waarde** — een bijzondere enumeratiewaarde met twee waarden, ‘ja’ (waar) of ‘nee’
  (onwaar); bijvoorbeeld de variabele ‘geregistreerd in het donorregister’.

**Uit de JAS-tabel** (rij 7 + 8) — "Beschrijving van een waarde die per rechtssubject,
rechtsobject, rechtsbetrekking of rechtsfeit kan verschillen." / "Concrete waarde die een bepaalde
variabele kan hebben."

**Samenhang** (M01 h.4 §7–8, *Relatie met andere klassen*) — Een variabele is een kenmerk van een rechtssubject,
rechtsobject, rechtsfeit of rechtsbetrekking; een variabelewaarde hoort bij een variabele. Kenmerken van een algemeen
subject of object gelden ook voor de specialisaties ervan. Zoek bij elke variabele waar zij een kenmerk van is. In de
catalogus: `kenmerk`, `waarde`, `invoer`, `uitvoer`.

**Afbakening**

- *Parameter en parameterwaarde* — de toets: kan de waarde per rechtssubject, rechtsobject, rechtsbetrekking of
  rechtsfeit verschillen, dan is het een variabele (H2:80); is zij voor allen gelijk over een bepaalde of onbepaalde
  periode, dan een parameter (H2:89).
- *Tijdsaanduiding* en *Plaatsaanduiding* — kan een formulering zowel tijd of plaats als variabele zijn, dan krijgt zij
  de specifiekere klasse: de tijds- of plaatsaanduiding (H2:107, H2:116). De variabele gaat daarbij niet verloren: een
  datum die per geval verschilt ("de dagtekening van het aanslagbiljet") is één element Tijdsaanduiding met het subtype
  *verbijzondert variabele*, niet nog eens een Variabele; zij is dan wel kenmerk van het rechtsobject (§10).
- *Rechtsobject* — een bedrag of toeslag is voorwerp als het recht of de plicht erover gaat ("recht op een toeslag"),
  en een variabele als het een kenmerk met een waarde is ("de hoogte van de toeslag").

---

## 8. Parameter en parameterwaarde

**Omschrijving** (`H2:89`) — Een *parameter* is een beschrijving van een waarde die gelijk is voor
alle rechtssubjecten, rechtsobjecten, rechtsbetrekkingen en rechtsfeiten. Vanwege de stabiele
waarde wordt een parameter ook wel constante genoemd. Parameters worden gebruikt in
afleidingsregels en voorwaarden. In de regel geldt een parameter voor een bepaalde periode,
bijvoorbeeld een kalenderjaar, **maar hij kan ook voor een onbepaalde duur gelden** (bijvoorbeeld
voor de hele geldigheidsduur van de wettelijke regel). De waarde die een parameter in de
desbetreffende periode heeft, is een *parameterwaarde*. De parameter is dus de omschrijving van de
waarde, en de parameterwaarde is de concrete waarde die daaraan is toegekend.

**Vraag** (`H2:90`) — Is sprake van een waarde die gedurende een periode een vaste hoogte heeft
voor alle rechtssubjecten en rechtsobjecten?

**Uitdrukkingswijze** (`H2:91`) — Een parameter is te herkennen aan een beschrijving van een
waarde, bijvoorbeeld van een tarief, een (drempel)bedrag (eventueel met een maximum of een
minimum) of een vrijstelling. Een parameterwaarde is te herkennen aan bijvoorbeeld een bedrag in
geld, een percentage of een datum.

**Uit de JAS-tabel** (rij 9 + 10) — "Beschrijving van een waarde die over een **(bepaalde of
onbepaalde)** periode gelijk is voor alle rechtssubjecten, rechtsobjecten, rechtsbetrekkingen en
rechtsfeiten." / "Concrete waarde die een parameter over een periode kan hebben."

**Toets variabele of parameter** — varieert de waarde per rechtssubject of rechtsobject binnen de
periode? Ja → variabele. Nee, gelijk voor allen → parameter. Een constante zonder periodegebonden
waarde blijft een parameter; "onbepaalde duur" telt mee.

**Eenheid en losse waarde** (M01 h.4 §9–10) — De eenheid (procent, weken, euro) hoort bij de parameter, niet bij de
waarde: bij "een wachttijd van 104 weken" is *wachttijd* de parameter, *weken* de eenheid en *104* de waarde. Een
parameterwaarde komt ook voor zonder dat de parameter is uitgedrukt ("ten minste vijf arbeidsuren minder"): markeer dan
de waarde en zeg in de toelichting welke parameter je erbij leest. Parameter en waarde staan vaak in verschillende
regelingen: de wet noemt "een percentage", de ministeriële regeling het getal.

**Samenhang** (M01 h.4 §9–10, *Relaties met andere klassen*) — Een parameter is invoer van een afleidingsregel of deel
van een voorwaarde; een parameterwaarde geeft de parameter zijn waarde voor de periode waarin hij geldt. In de
catalogus: `invoer`, `waarde`, `tijd`.

**Afbakening**

- *Variabele en variabelewaarde* — de toets: een parameter is gelijk voor alle rechtssubjecten, rechtsobjecten,
  rechtsbetrekkingen en rechtsfeiten, over een bepaalde of onbepaalde periode (H2:89–90); een variabele kan per geval
  een andere waarde hebben (H2:80). Dat een waarde niet per rechtssubject verschilt, pleit dus vóór een parameter, niet
  ertegen. Een vaste wettelijke waarde zonder einddatum blijft een parameter.
- *Tijdsaanduiding* en *Plaatsaanduiding* — kan een formulering zowel tijd of plaats als parameter zijn, dan krijgt zij
  de specifiekere klasse: de tijds- of plaatsaanduiding (H2:107, H2:116). De parameter gaat daarbij niet verloren: de
  tijdsaanduiding verbijzondert hem. Een duur als "zes weken" is één element Tijdsaanduiding met het subtype
  *verbijzondert parameter*, niet nog eens een Parameter; een los getal in cijfers erin (de "48" in "binnen 48 uur")
  is een geneste parameterwaarde. Binnen een afleidingsregel is de duur een vaste waarde van de regel (H2:71) en dus een
  eigen element, als Tijdsaanduiding, niet als Parameter.
- *Operator* — "tweemaal" en "de helft van" drukken een bewerking uit: de operator. Het getal daarin is geen eigen
  parameter, tenzij de tekst het als waarde vastlegt.

---

## 9. Operator

**Omschrijving** (`H2:98`) — Een operator is een woord, een combinatie van woorden **of een teken**
dat een rekenkundige bewerking, een samengestelde voorwaarde, een gelijkstelling of een
vergelijking van twee waarden of berekeningen uitdrukt. Een operator beschrijft hoe verschillende
elementen van een berekening, voorwaarde of samengestelde voorwaarde met elkaar verbonden worden om
tot een resultaat te leiden. Drie typen:

- **rekenkundige operatoren** — voeren een bewerking uit, zoals optellen, aftrekken,
  vermenigvuldigen;
- **vergelijkingsoperatoren** — vergelijken variabelen met elkaar of een variabele met een
  parameter;
- **logische operatoren** — bepalen bij samengestelde voorwaarden of aan (ten minste) één
  voorwaarde moet worden voldaan (OF, disjunctie, alternatief) of aan alle (EN, conjunctie,
  cumulatief); ook kan er sprake zijn van een voorwaarde waaraan niet voldaan mag zijn (NIET,
  negatie).

**Vraag** (`H2:99`) — Hoe worden variabelen of parameters verbonden in een berekening? In welke
verhouding staan voorwaarden tot elkaar? Welke vergelijking wordt in een voorwaarde gemaakt?

**Uitdrukkingswijze** (`H2:100`) —
rekenkundig: ‘het gezamenlijke bedrag van’, ‘de som van’, ‘vermeerderd met’, ‘verminderd met’,
‘percentage van’;
vergelijking: ‘groter dan’, ‘kleiner dan’, ‘meer bedraagt dan’, ‘is gelijk aan’;
logisch: ‘en’, ‘of’, ‘niet’, ‘ten minste’.

**Uit de JAS-tabel** (rij 11) — "Formulering die duidt op een rekenkundige bewerking, een
samengestelde voorwaarde, een gelijkstelling of een vergelijking."

**Samenloop met afleidingsregel — de bron lost dit niet op.** ‘het gezamenlijke bedrag van’,
‘vermeerderd met’, ‘verminderd met’ en ‘en’ staan letterlijk in *beide* uitdrukkingswijzen
(`H2:73` en `H2:100`). Er is geen bronregel die voorrang geeft. Werkafspraak: de **afleidingsregel**
is de regel als geheel (de hele bepaling die een waarde vaststelt), de **operator** is het woord of
de woordgroep die de verbinding maakt binnen die regel. Beide markeren mag; zie
`markeren-fragmentgrenzen.md` over overlappende markeringen. Noteer je keuze in de `toelichting`.

**Samenhang** (M01 h.4 §11, *Relatie met andere klassen*) — Een operator hoort bij de afleidingsregel of voorwaarde
waarin hij staat, en verbindt operanden. De volgorde van de operanden telt bij aftrekken en vergelijken. In de
catalogus: `operator_in`, `operand`.

**Afbakening**

- *Afleidingsregel* — woorden als "vermeerderd met" en "het gezamenlijke bedrag van" staan in beide
  uitdrukkingswijzen (H2:73, H2:100), en de bron geeft geen voorrang. Werkafspraak: de afleidingsregel is de regel als
  geheel, de operator het woord dat daarbinnen verbindt; beide markeren mag.
- *Voorwaarde* — de vergelijking is de operator, de hele eis de voorwaarde. Een voegwoord dat een voorwaarde inleidt
  ("indien", "tenzij") is geen operator; "en" tussen twee woorden van één naamwoordgroep ook niet. "Met uitzondering
  van" is in een berekening wel een operator: het boek maakt er een aftrekking van ("min"), net als van "wordt niet in
  aanmerking genomen" (M01 h.6). Buiten een berekening blijft het een signaal van een voorwaarde (H2:64).
- *Tijdsaanduiding* — in een regel die een tijdstip afleidt, is het woord dat de duur bij het startmoment telt ("na",
  "voor", "later") de operator; de duur zelf is een Tijdsaanduiding, geen operator.

---

## 10. Tijdsaanduiding

**Omschrijving** (`H2:107`) — Een tijdsaanduiding is een omschrijving van een tijdstip of tijdvak.
Een tijdsaanduiding is nodig om de geldigheid van een rechtsbetrekking te duiden, om een
tijdsverloop met rechtsgevolg uit te drukken of als variabele bij een specifiek rechtssubject of
rechtsobject. Ook kan een tijdsaanduiding (met name een tijdstip) een parameterwaarde zijn — een
voorbeeld is een peildatum die wordt vergeleken met een andere datum (als variabele) in een
voorwaarde.

De tijdsaanduiding is als aparte klasse opgenomen, hoewel deze ook beschouwd zou kunnen worden als
een verduidelijking van de klassen variabele of parameter. **Gelet op het belang van de
tijdsaanduiding voor het bepalen van de duur van een rechtsbetrekking of het tijdstip van een
tijdsverloop met rechtsgevolgen**, is tijdsaanduiding als aparte klasse opgenomen.

**Vraag** (`H2:108`) — Wanneer, op welk moment? Sinds wanneer of tot wanneer, vanaf welk moment of
tot welk moment?

**Uitdrukkingswijze** (`H2:109`) — Te herkennen aan een concrete datum (bijvoorbeeld 1 september
2009), of aan een omschrijving die een datum beschrijft (de eerste maandag van de maand). Tijdvakken
zijn vaak te herkennen aan woorden die een periode duiden, zoals jaar, maand, week en dag, of
specialisaties daarvan zoals kalenderjaar.

**Uit de JAS-tabel** (rij 12) — "Aanduiding van een tijdstip of tijdvak."

**Prioriteitsregel** (`H2:107`, letterlijk) — "Een formulering kan zowel tot de klasse
tijdsaanduiding als tot de klasse parameter of variabele behoren. Als dat zich voordoet, kiezen we
bij de analyse voor de meest specifieke klasse, dus de tijdsaanduiding."

**Verbijzondering** (`H2:107`; M01 h.4 §12, *Relatie met andere klassen*; de vorm als subtype is een projectkeuze
van 7 nov 2026, aangevuld 24 nov 2026) — Volgens dezelfde bronregel kan een tijdsaanduiding ook een parameter(waarde)
of een variabele zijn. De voorrang beslist over de *klasse*: het is één element Tijdsaanduiding. Het boek vraagt
daarnaast dat de analyse vastlegt of de tijdsaanduiding een parameter of een variabele verbijzondert, en zegt dat zij
de relaties overneemt van de klasse die zij verbijzondert. Dat legt het subtype vast. De toets is die van §7 en §8: is
de tijdsaanduiding voor iedereen gelijk, dan verbijzondert zij een parameter; kan zij per rechtssubject, rechtsobject,
rechtsbetrekking of rechtsfeit verschillen, dan een variabele.

- Een **duur of hoeveelheid** in de tijdsaanduiding ('zes weken', 'één maand', 'binnen 48 uur') is
  één element Tijdsaanduiding met het subtype **verbijzondert parameter**: een termijn is voor iedereen gelijk. Markeer
  dezelfde formulering niet nog eens als Parameter.
- **Begrenst de termijn een handeling, recht of plicht** ('binnen een termijn van ten minste een maand na het
  uitnodigen', art. 9 AWR), dan is de hele termijn één Tijdsaanduiding en krijgt de duur geen eigen element. **Leidt de
  zin uit de termijn een tijdstip af** ('is invorderbaar zes weken na de dagtekening'), dan is er een Afleidingsregel
  (H2:71; M01 h.7, de tijdstippen in Awb 2:11 en 2:19). Daarin is de duur ('zes weken') een eigen Tijdsaanduiding met
  *verbijzondert parameter*, invoer van de regel en operand van de operator ('na'), en de hele termijn het afgeleide
  tijdstip, met *verbijzondert variabele*: het verschilt per geval. Besluit van de eigenaar, 29 nov 2026.
- Een **vaste datum of peildatum** ('1 september 2009', 'het einde van het kalenderjaar') verbijzondert ook een
  **parameter**: zij is voor ieder geval dezelfde. Het boek noemt zo'n datum een tijdsaanduiding als parameterwaarde
  (M01 h.4 §12, de voorbeelden bij art. 23 Wet MRB 1994 en art. 8.17 Wet IB 2001).
- Een **moment dat per geval verschilt** ('de dagtekening van het aanslagbiljet', 'het einde van de belastingplicht')
  is één element Tijdsaanduiding met het subtype **verbijzondert variabele**: welke datum het is, hangt af van het
  aanslagbiljet of van de belastingplichtige. Markeer het niet nog eens als Variabele. Het boek gebruikt hetzelfde
  onderscheid bij de ouderenkorting: het einde van het kalenderjaar is de parameter, het einde van de belastingplicht
  de variabele (M01 h.4 §12).
- Een **los getal** in de tijdsaanduiding (de '48' in 'binnen 48 uur') is een eigen, geneste
  markering Parameter en parameterwaarde, subtype parameterwaarde: het is de concrete waarde, de
  tijdsaanduiding is de omschrijving waarin die waarde staat. Een telwoord in woorden ('zes' in 'zes
  weken') is deel van de duur en geen los getal.
- Een **leeftijd** die een rechtsbetrekking begrenst ('die de leeftijd van een en twintig jaren niet hebben bereikt')
  is een tijdstip: de dag waarop iemand die leeftijd bereikt (M01 h.4 §12, BW 1:395a). Zij verbijzondert een
  variabele: de datum verschilt per persoon.
- Wat **als tijdstip geldt** ('De tweede verzending van een bericht … geldt als tijdstip waarop het bericht is
  verzonden'), is zelf een Tijdsaanduiding: een moment in de vorm van een handeling, *verbijzondert variabele* (M01
  h.7, Awb 2:11 lid 3). De gelijkstelling zelf is de afleidingsregel.
- Zegt de context niet of het moment per geval verschilt ('de overige dagen', 'het kalenderjaar' zonder meer), dan
  blijft het subtype leeg en noteer je de twijfel. Raad het niet. De annotatieketen zet daarom alleen bij een duur of
  hoeveelheid zelf een subtype; bij een datum of moment is het een oordeel over de context, dat de jurist maakt.

**Samenhang** (M01 h.4 §12, *Relatie met andere klassen*) — Een tijdsaanduiding neemt de relaties over van de klasse
die zij verbijzondert. Met *verbijzondert parameter* mag zij wat een Parameter mag: invoer van een regel, operand, en
de plek waar een parameterwaarde hoort (`waarde`). Met *verbijzondert variabele* mag zij wat een Variabele mag:
kenmerk van een rechtssubject, rechtsobject, rechtsbetrekking of rechtsfeit (`kenmerk`), invoer, operand, en de plek
waar een variabelewaarde hoort. Haar eigen relaties houdt zij daarnaast: zij zegt wanneer een rechtsbetrekking geldt
of een rechtsfeit plaatsvindt (`tijd`). Zonder subtype heeft zij alleen die eigen relaties. De catalogus legt dit
vast in `verbijzonderingen` (`relaties.json`); de api toetst bij elke relatie het subtype.

**Afbakening**

- *Variabele en variabelewaarde*, *Parameter en parameterwaarde* — kan een formulering zowel tijdsaanduiding als
  parameter of variabele zijn, dan krijgt zij de specifiekere klasse: de tijdsaanduiding (H2:107). Zij verbijzondert
  dan die parameter of variabele: een duur als "zes weken" is één element met het subtype *verbijzondert parameter*,
  een datum die per geval verschilt ("de dagtekening van het aanslagbiljet") één met het subtype *verbijzondert
  variabele*; een los getal in cijfers erin is een geneste parameterwaarde.
- *Rechtsfeit* — de termijn is de tijdsaanduiding; dat zij verstrijkt en daardoor iets verandert, is het rechtsfeit.
  De startgebeurtenis ("na de dagtekening") hoort bij de tijdsaanduiding.

---

## 11. Plaatsaanduiding

**Omschrijving** (`H2:116`) — Een plaatsaanduiding is een plaats of een gebied waar bepaalde
wetgeving betrekking op heeft. Zij bepaalt het toepassingsbereik van de regels voor
rechtssubjecten, rechtsobjecten, rechtsbetrekkingen of rechtsfeiten. **De meeste wetgeving geldt
voor heel Nederland en heeft daarom geen expliciete plaatsaanduiding.** Zodra het werkingsgebied
beperkter of ruimer moet zijn, wordt in wetgeving wel een expliciete plaatsaanduiding opgenomen.

**Vraag** (`H2:117`) — Waar (voor welk gebied of welke plaats) geldt de wettelijke regel (niet)?

**Uitdrukkingswijze** (`H2:118`) — Uitgedrukt met een algemene beschrijving van het gebied (een
lidstaat van de EU) of met de naam van een specifiek gebied (de gemeente Amsterdam, de provincie
Limburg, Nederland, Zwitserland).

**Uit de JAS-tabel** (rij 13) — "Aanduiding van een plaats of gebied."

**Prioriteitsregel** (`H2:116`, letterlijk) — "Een formulering in de wetgeving kan zowel tot de
klasse plaatsaanduiding als tot de klasse parameter of variabele behoren. Als dit zich voordoet,
kiezen we voor de meest specifieke klasse, namelijk de plaatsaanduiding."

**Let op** — markeer geen plaatsaanduiding waar er geen staat. Het landelijke bereik is impliciet
en is dus géén markering.

**Verbijzondering** (H2:116; M01 h.4 §13) — Net als de tijdsaanduiding kan een plaatsaanduiding een parameter of een
variabele verbijzonderen, en dat leg je vast met hetzelfde subtype. Is het gebied voor iedereen hetzelfde ('in
Nederland', 'het continentaal plat'), dan *verbijzondert parameter*; verschilt het per geval ('de gemeente waar hij
woont', 'het land van vestiging'), dan *verbijzondert variabele*. Zegt de context het niet, laat het subtype dan leeg.

**Samenhang** (M01 h.4 §13, *Relatie met andere klassen*) — Net als de tijdsaanduiding neemt een plaatsaanduiding de
verbanden over van de klasse die zij verbijzondert. Vaak is zij deel van een voorwaarde of bepaalt zij wie tot een
groep hoort ("in Nederland wonen"). In de catalogus: `plaats`.

**Afbakening**

- *Variabele en variabelewaarde*, *Parameter en parameterwaarde* — kan een formulering zowel plaatsaanduiding als
  parameter of variabele zijn, dan krijgt zij de specifiekere klasse: de plaatsaanduiding (H2:116).
- *Rechtssubject* — "de gemeente" als bestuursorgaan is een subject, als gebied een plaats.

---

## 12. Delegatiebevoegdheid en delegatie-invulling

**Omschrijving** (`H2:125`) — Een *delegatiebevoegdheid* maakt het mogelijk of schrijft voor dat
(nadere) regels worden gesteld over een rechtsbetrekking, rechtsfeit of afleidingsregel. Met
*delegatie-invulling* duiden we de regeling of het regelingsonderdeel aan waarin de
delegatiebevoegdheid is gebruikt.

Een delegatiebevoegdheid wordt **altijd aan een specifiek rechtssubject toegekend**: de regering
(bij een amvb, vastgesteld door de Koning) of een minister (bij een ministeriële regeling). De
delegatie kan verplicht of facultatief zijn. Vaak is subdelegatie mogelijk: bepalingen in een amvb
kunnen verder worden uitgewerkt in een ministeriële regeling.

Vier dingen die de bron hier expliciet maakt en die je bij het annoteren nodig hebt:

1. **Delegaties bepalen het werkgebied.** "Het herkennen van delegatiebevoegdheden is vooral van
   belang voor het bepalen van het werkgebied van de Wetsanalyse. Als de delegatiebevoegdheid
   daadwerkelijk is gebruikt, moet de op grond daarvan vastgestelde gedelegeerde regelgeving in het
   werkgebied worden betrokken."
2. **De delegerende wet wijst nooit naar de invulling.** "De delegerende wet bevat logischerwijs
   geen concrete verwijzingen naar de delegatie-invulling. Die is immers op het moment van
   voorbereiden van die wet nog niet vastgesteld." Zoek een delegatie-invulling dus niet in de
   moederwet.
3. **wetten.nl-metadata is onvolledig.** De wetsinformatie bij een artikel "is echter niet altijd
   volledig. Afstemming met wetgevingsjuristen om het werkgebied compleet te maken is daarom van
   belang." Dat geldt ook voor de verwijzingen die de kennisgraaf uit die bron overneemt.
4. **Een delegatie-invulling is niet lexicaal te herkennen.** "In de delegatie-invulling wordt niet
   met standaard uitdrukkingswijzen gewerkt" (`H2:127`). Je vindt hem alleen via de relatie met de
   grondslag, niet via signaalwoorden.

**Vraag** (`H2:126`) — Geeft een wetsartikel de opdracht om (nadere) regels te stellen? Verwijst
een bepaling in een gedelegeerde regeling naar een artikel in de bovenliggende wet?

**Uitdrukkingswijze** (`H2:127`) — Verplichte delegatie: ‘bij (of krachtens) algemene maatregel van
bestuur / bij ministeriële regeling worden regels gesteld (…)’. Facultatieve bevoegdheid: ‘kunnen
regels worden gesteld’. Bij ‘**bij of krachtens**’ kan subdelegatie plaatsvinden.

**Uit de JAS-tabel** (rij 14 + 15) — "Bevoegdheid om in lagere regelgeving (nadere) regels te
stellen." / "Gedelegeerde regeling waarin (nadere) regels zijn gesteld."

**Andere vormen** (M01 h.4 §14–15) — Een delegatie staat niet altijd als "worden regels gesteld". Ook "het door Onze
Minister vastgestelde bedrag" of "wordt vastgesteld bij regeling van Onze Minister" draagt een opdracht om iets in
lagere regelgeving vast te leggen. Een delegatie-invulling herken je aan de verwijzing terug naar de grondslag ("het
loon, bedoeld in artikel 42, tweede lid, van de wet"). "Het bij regeling van Onze Minister … vastgestelde bedrag" is
tegelijk een delegatiebevoegdheid en een parameter: het boek classificeert dezelfde formulering twee keer (M01 h.6,
Zvw 43 lid 3). Ook "bij of krachtens de wet worden voorgeschreven" is een delegatiebevoegdheid (M01 h.7, Awb 2:7
lid 3).

**Samenhang** (M01 h.4 §14–15, *Relatie met andere klassen*) — Delegatiebevoegdheid en delegatie-invulling horen bij
elkaar, en de bevoegdheid komt toe aan een rechtssubject (de regering, een minister). In de catalogus:
`delegatie_over`, `bevoegde`.

**Afbakening**

- *Rechtsbetrekking* — elke delegatie is een bevoegdheid, maar de specifiekere klasse gaat voor. Een bevoegdheid om
  iets anders te doen dan regels stellen (een besluit nemen, uitstel verlenen) is een rechtsbetrekking.

---

## 13. Brondefinitie

**Omschrijving** (`H2:134`) — Een brondefinitie is een begripsomschrijving die expliciet is
opgenomen in de wetgeving en een eenduidige betekenis geeft aan een in de wetgeving (veel)
gebruikte term. Brondefinities staan in de regel in een of meer artikelen aan het begin van een wet
of gedelegeerde regeling. **Als in de wet een term is gedefinieerd, wordt deze definitie standaard
hergebruikt in de daarop gebaseerde gedelegeerde regelingen. De definities worden in de
gedelegeerde regeling niet opnieuw opgenomen.**

"Brondefinities moeten worden onderscheiden van de begrippen en begripsomschrijvingen die bij de
Wetsanalyse worden gemaakt voor geclassificeerde formuleringen in de wetgeving. Deze begrippen
hebben geen directe wettelijke bron, maar zijn nodig om formuleringen uniek te kunnen aanduiden."

**Vraag** (`H2:135`) — Is deze term uitdrukkelijk omschreven in de wetgeving?

**Uitdrukkingswijze** (`H2:136`) — Een artikel met brondefinities bestaat in de regel uit een
**aanhef en verschillende onderdelen**, bij voorkeur in alfabetische volgorde. Vaak staat dit
artikel aan het begin van de regeling, **maar er kunnen ook brondefinities zijn die voor een
specifiek onderdeel gelden** — een hoofdstuk, paragraaf of zelfs één artikel.

**Uit de JAS-tabel** (rij 16) — "In de wetgeving opgenomen definitie."

> *Uit het boek, niet uit H2:* de aanhef luidt vaak "In deze wet (en de daarop berustende bepalingen) wordt
> verstaan onder…". `H2-JAS.md` noemt die formulering niet; de voorbeelden in het boek hebben haar allemaal (M01 h.4
> §16). Een brondefinitie kan een term ook uitbreiden: "onder X wordt mede verstaan …" (M01 h.4 §16, het pleegkind in
> de Wet IB 2001).

**Twee valkuilen**

- Annoteer je een amvb of ministeriële regeling, dan staan de definities daar **niet**: zoek ze in
  de moederwet.
- Een brondefinitie is een markering van tekst die in de wet staat. Een omschrijving die jij zelf
  formuleert om een markering te benoemen, is géén brondefinitie — die hoort bij activiteit 3 en
  valt buiten de huidige scope.

**Samenhang** (M01 h.4 §16, *Relatie met andere klassen*) — Een brondefinitie hoort bij een term die voor een
rechtssubject, rechtsobject, variabele of parameter wordt gebruikt. De catalogus staat `definieert` ook toe naar een
rechtsbetrekking, rechtsfeit, tijds- of plaatsaanduiding: dat is ruimer dan het boek en een projectkeuze (P18).

**Afbakening**

- *Voorwaarde* — de omschrijving bevat vaak eisen. Het geheel is de brondefinitie; een eis daarin kan een eigen
  markering krijgen.
- *Rechtssubject* — de gedefinieerde term kan een partij aanduiden. Markeer de definitie als brondefinitie en de term,
  waar hij in een norm voorkomt, als rechtssubject.
