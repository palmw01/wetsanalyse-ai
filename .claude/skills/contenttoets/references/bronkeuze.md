# Bronnen

## Waartegen je toetst

Nu: **de tekst van de wet- en regelgeving in de kennisgraaf**, zoals de BWB hem levert. Dat zijn wetten, algemene
maatregelen van bestuur, ministeriële regelingen en beleidsregels, zoals de Invorderingswet 1990, de Uitvoeringsregeling
Invorderingswet 1990 en de Leidraad Invordering 2008.

Daarnaast **de geldende stukken in de kennisbank**: vastgesteld beleid van de organisatie dat een beheerder heeft
opgenomen (besluit P1 van het plan contenttoets-bronnen, 3 dec 2026). Zoek erin als de graaf een bewering over de
uitvoering niet draagt, en lees de pagina voor je haar aanwijst. Een oordeel dat alleen op de kennisbank rust, heet
*volgens beleid* ("juist volgens beleid"): een oordeel over het beleid, nooit over wat de wet zegt. Een bewering over een
bevoegdheid of een recht toets je aan de wet (J4). Spreekt een stuk uit de kennisbank de wet tegen, dan gaat de wet voor:
oordeel op de wet en noem het stuk als twijfel. Eigen documenten en documenten uit een werkgebied tellen niet.

Verder **niets buiten de graaf**: een bron buiten de graaf draagt geen bevinding, ook niet als die in het gesprek
aanstaat. Dat geldt voor een kennisgroepstandpunt, een Kamerstuk of een uitspraak, en voor wettekst die live van
overheid.nl komt (besluit 26 nov 2026). Staat de regeling die de tekst noemt niet in de graaf, dan is de bewering *niet in
de bron*, met die aanname erbij.

Later: **RegelSpraak**. Zodra regels als RegelSpraak beschikbaar zijn, wordt die de basis van de toets: een bewering kan
dan exact worden vergeleken met de geformaliseerde regel. Tot dan is de toets een lezing van de tekst.

## Welke bron een bewering kan dragen

Een publiekstekst over de uitvoering volgt meestal het beleid, niet alleen de wet. Zoek daarom op twee niveaus:

1. **De grondslag** in de wet: wie mag wat (bijvoorbeeld art. 25, eerste lid, Invorderingswet 1990: de ontvanger kan
   uitstel van betaling verlenen).
2. **De uitwerking** in de beleidsregel: de termijnen, bedragen en voorwaarden (bijvoorbeeld art. 25.3a en 25.5 van de
   Leidraad Invordering 2008).

Een bedrag of termijn in een webtekst komt bijna altijd uit de uitwerking. Een bewering over een bevoegdheid of een
recht toets je ook aan de grondslag (J4).

## Hoe je zoekt

- Begin bij de regeling die de tekst noemt of die het onderwerp draagt. Lees de inhoudsopgave van het hoofdstuk: de
  koppen wijzen vaak direct de bepaling aan (*Kort uitstel particulieren*, *Duur betalingsregeling particulieren*).
- Lees de bepaling zelf en de bepalingen eromheen. Een uitzondering staat vaak in een ander onderdeel of een volgend lid.
- Volg een verwijzing als de bepaling naar een ander artikel verwijst ("als bedoeld in artikel 25.5.1").
- Let op de toestand: de bepaling moet gelden op de peildatum.

## Wat *niet in de bron* betekent

Lex vond geen bepaling die de bewering draagt of tegenspreekt, in wat het kan lezen. Dat kan betekenen:

- de bewering komt uit een werkinstructie, een formulier of de uitvoeringspraktijk, die niet in de graaf staan;
- de bewering gaat over iets wat in een andere regeling staat die niet is gevonden;
- de bewering is onjuist, maar er is geen bepaling die het verschil laat zien.

Zeg wat er gezocht is en wat de waarschijnlijke herkomst is, als aanname. Maak er nooit *mogelijk onjuist* van.

## Wat de redacteur kan doen bij *niet in de bron*

Vaak weet de redacteur wel waar de regel vandaan komt: uit beleid dat Lex nog niet kent. Dan kan hij de bewering
**behouden op beleid** en de bron aanwijzen (plan `docs/architectuur/plan-contenttoets-bronnen.md`). Het oordeel van Lex
blijft staan: het was juist op het moment van toetsen. Naast het oordeel komt het besluit van de redacteur, met de bron.

De redacteur wijst de bron op een van drie manieren aan:

1. **Een gepubliceerde regeling** (een BWB-id, een citeertitel of een link naar wetten.overheid.nl). Dan hoort hij in
   de kennisgraaf, niet in de kennisbank: het voorstel wordt een verzoek om de regeling te importeren. Na de volgende
   import leest Lex hem als wettekst.
2. **Een stuk dat al in Lex staat**: een eigen document of een document uit een werkgebied. Staat het al geldend in de
   kennisbank, dan is er geen voorstel nodig: Lex vond het niet, en dat is een bevinding voor het zoeken.
3. **Een nieuw bestand**: eerst een privédocument van de redacteur, langs de gewone controle.

Bij de bron hoort de plek (pagina of passage) en een korte toelichting: welke regel staat daar, en waarom geldt hij.

**Een voorstel is geen opname.** Een beheerder beoordeelt het, en nooit de persoon die het indiende (vier ogen). Een stuk
komt alleen in de kennisbank als het aan alle eisen voldoet:

- **vastgesteld**: geldend beleid van een bevoegde vaststeller; geen concept, discussiestuk, e-mail of persoonlijke
  notitie, en een werkinstructie alleen als ze formeel is vastgesteld;
- **gepubliceerd of publiceerbaar**: staat het in de Staatscourant of de BWB, dan hoort het in de graaf; intern beleid
  alleen als iedere gebruiker van Lex het mag lezen;
- **geen persoonsgegevens** en geen vertrouwelijke casusinformatie, ook niet in voorbeelden;
- **versie en datum** van vaststelling, en als het bekend is een einddatum;
- **leesbaar**: tekst die Lex kan citeren (geen scan zonder tekst);
- **het hele stuk**, geen uitknipsel: de passage staat in het voorstel;
- **de normhiërarchie**: een beleidsstuk gaat nooit boven de wet. Spreekt het de wet tegen, dan wint de wet en noemt
  Lex het verschil.

Door een voorstel in te dienen, geeft de redacteur het document vrij voor beoordeling. Het voorstel bewaart van de toets
alleen het citaat van de bewering, niet de hele content. Elk stuk in de kennisbank heeft een eigenaar in de organisatie
en een datum waarop het opnieuw wordt bekeken.

Zodra de contenttoets de kennisbank leest (stap T4 van het plan), vindt Lex een opgenomen stuk bij de volgende toets.
Een bewering die erop steunt, is dan *juist volgens beleid*: een oordeel over het beleid, nooit over wat de wet zegt. Of de toets opnieuw draait, kiest de redacteur (*Opnieuw toetsen*).
