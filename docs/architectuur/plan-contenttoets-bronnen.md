# Plan: van de contenttoets naar de kennis van Lex

Soort: *plan* (zie [`../README.md`](../README.md)) · 3 december 2026 · besloten (P1–P8 op 3 dec 2026, telkens het voorstel),
in uitvoering (zie *Stand*) · hoort bij [`plan-contenttoets.md`](plan-contenttoets.md) en [ADR-019](adr-019-documenten-uploaden.md) (fase 5f, de kennisbank)

## Kort

De contenttoets zegt bij een bewering soms *niet in de bron*: Lex vond in de graaf geen bepaling die haar draagt. Vaak
weet de redacteur wel waar de regel vandaan komt: uit beleid dat Lex nog niet kent. Dit plan maakt van dat moment een
terugkoppeling. De redacteur houdt de bewering, voegt het brondocument toe, en dat document wordt een **voorstel voor de
kennisbank**. Een beheerder beoordeelt het. Na opname vindt Lex de bron bij de volgende toets wel.

Zo voedt de praktijk de kennis van Lex, maar nooit ongezien: niets komt in de kennisbank zonder dat een mens met de
juiste rol het heeft beoordeeld, en elke opname is herleidbaar naar de toets, de bewering en de persoon die het
voorstelde.

Het plan raakt twee eerdere besluiten van de contenttoets. Beide zijn op 3 december 2026 bijgewerkt in
[`plan-contenttoets.md`](plan-contenttoets.md) §*Besluiten*:

- **Besluit 3 van de contenttoets (26 nov 2026):** de toets steunt alleen op de graaf. Het sjabloon weigert elke passage
  van buiten de graaf (`sjablonen/contenttoets.in_de_graaf`). Zonder een aanpassing vindt Lex de bron uit de kennisbank
  wel, maar mag hij haar niet gebruiken. Besloten (P1): de kennisbank wordt een tweede bron, alleen de geldende stukken, met het label *volgens beleid*.
- **Besluit 5 van de contenttoets (25 nov 2026):** het rapport en de besluiten bewaren we alleen in het gesprek, zonder
  gedeelde opslag en zonder audit. Een voorstel voor de kennisbank is per definitie gedeeld werk en vraagt een audit.
  Besloten (P3): het voorstel krijgt een eigen plek met audit. De toets zelf blijft in het gesprek.

## De huidige stand

### De contenttoets

- De skill `.claude/skills/contenttoets/` en het profiel `.claude/lex-agents/contenttoets.md`. Het profiel heeft alleen
  de leestools van de graaf; geen documenttools en geen connectors.
- Vier oordelen: *juist*, *mogelijk onjuist*, *onvolledig*, *niet in de bron* (`bronmodel/contenttoets.py`, `OORDELEN`).
  *Niet in de bron* betekent: niet gevonden in wat Lex kan lezen, en dus niet fout. De skill noemt als eerste mogelijke
  herkomst "een werkinstructie, een formulier of de uitvoeringspraktijk, die niet in de graaf staan"
  (`references/bronkeuze.md`).
- Bij *niet in de bron* geeft Lex geen herschreven zin, maar een vraag aan de redacteur: *waar komt dit vandaan?*
  (`references/herschrijven.md`, regel 5). Dat is precies het haakje voor dit plan: er is nog geen plek voor het
  antwoord.
- Het paneel *Contenttoets* (C6) en de besluiten (C7): per bevinding *Eens* of *Oneens* met het oordeel, en bij het
  voorstel *Overnemen*, *Aanpassen* of *Afwijzen*, met een reden bij oneens of afwijzen. De besluiten staan op het
  bericht in het gesprek (`toetsbesluiten`, `PUT /v1/gesprekken/{id}/runs/{run_id}/toetsbesluiten/{nr}`), met `door` en
  `op`, maar zonder audit. Waarden in `bronmodel.contenttoets` (`TOETSOORDELEN`, `VOORSTELBESLUITEN`).
- **Let op:** *Overnemen* gaat nu over het **voorstel van Lex** (de herschreven zin). Bij *niet in de bron* is er geen
  herschreven zin. Wat de gebruiker bedoelt met "toch overnemen", is: *de bewering blijft staan, want ze klopt volgens
  beleid*. Dat is een ander besluit. Het plan noemt het **behouden op beleid** (werknaam, zie P2).
- De contenttoets en de documenten staan elk achter een eigen proefvlag, alleen op acceptatie (`contenttoets`,
  `documenten`).

### De documenten en de kennisbank

- **Eigen documenten** (ADR-019): scope `gebruiker` (privé, gekoppeld per gesprek, verloopt 90 dagen na het laatste
  gebruik) en scope `werkgebied` (gedeeld; iedere gebruiker leest, F5). De beheerder ziet van een privédocument alleen
  de metadata (K9).
- **De kennisbank** (fase 5f, #2073–#2076): scope `platform`. De beheerder uploadt via *Beheer › Kennisbank*, achter
  het admin-token en met 2FA; iedereen leest. Per stuk een versie, een datum, `geldig_tot`, een soort (`beleid`,
  `handleiding`, `overig`) en `geupload_door`. Een nieuwe versie (`vervangt`) trekt de vorige in zodra ze klaar is.
  Intrekken in plaats van wissen: de inhoud blijft te lezen, zoeken laat het stuk weg. De eigenaar is `@kennisbank`.
  Grens: 200 stukken of 2 GB (K5).
- **De normhiërarchie** (ADR-019 D4): de wet is de norm, een document is context of toepassing. Bij tegenspraak
  benoemt Lex het verschil en wint de wet. Een documentcitaat telt nooit als onderbouwing van wat de wet zegt.
- **Brongetrouwheid** (D4): een citaat uit een document is alleen geldig als het letterlijk op een opgehaalde pagina
  staat; de vindplaats is `doc:<id>:p<n>`.
- **Privacy** (K1, D8): geen persoonsgegevens of vertrouwelijke casusinformatie; een melding bij het uploaden. De
  kennisbank heeft geen bewaartermijn: een stuk blijft tot het wordt ingetrokken of verwijderd.
- **Rollen**: er zijn er twee, `beheerder` en `analist`. Een rol *kennisbeheerder* of *redacteur* bestaat niet.

### De graaf

- De BWB-importer haalt de regelingen uit een vaste lijst (`tools/bwb-import/app/regelingen.txt`). Een gepubliceerde
  beleidsregel (zoals de Leidraad Invordering 2008) staat in de BWB en kan dus gewoon in de graaf, als hij op die lijst
  staat.
- Dat is belangrijk voor dit plan: **"beleid dat niet in Lex zit" is soms een regeling die wel in de BWB staat maar die
  we niet importeren.** Dan is de oplossing geen upload, maar een regel in de importlijst. De stroom hieronder vraagt
  daarom eerst: is het een gepubliceerde regeling?

## De stroom van begin tot eind

1. **De toets.** Lex geeft bij een bewering *niet in de bron*, met wat hij zocht en de vraag *waar komt dit vandaan?*
2. **Het besluit van de redacteur.** In het paneel kiest de redacteur bij die bevinding *Behouden op beleid* (P2). Hij
   geeft aan waar de regel staat, op een van drie manieren:
   - **Een gepubliceerde regeling** (een BWB-id, een citeertitel of een link naar wetten.overheid.nl). Dan wordt het een
     **importverzoek** voor de graaf, geen upload (zie stap 4b).
   - **Een stuk dat al in Lex staat**: een eigen document (privé of in een werkgebied) of een stuk uit de kennisbank.
     Staat het al geldend in de kennisbank, dan is er geen voorstel nodig: dan vond Lex het niet, en dat is een
     zoekprobleem (zie stap 6).
   - **Een nieuw bestand**: de upload gaat door de gewone pijplijn van ADR-019 (controle, extractie, de melding over
     persoonsgegevens), eerst als privédocument van de redacteur.
   Bij de bron hoort de plek in het document (pagina of passage) en een korte toelichting: welke regel, waarom geldt hij.
3. **Het voorstel.** Het besluit maakt een **kennisvoorstel**: een eigen object bij de api, los van het gesprek, met:
   - het document (zijn id en `sha256`) en de aangewezen passage;
   - de herkomst: welke toets (gesprek, run, bevinding), het citaat van de bewering, het oordeel van Lex, de peildatum;
   - wie het voorstelde en wanneer, en de toelichting;
   - de gegevens die de kennisbank vraagt: titel, soort, versie, datum, eventueel `geldig_tot`, en de vaststeller
     (wie het beleid vaststelde);
   - de verklaring van de indiener dat het stuk aan de eisen voldoet (zie *Procesafspraken*);
   - een status: *ingediend*, *in behandeling*, *opgenomen*, *afgewezen* (met reden), *teruggetrokken*.
   Meerdere toetsen die hetzelfde stuk aanwijzen (dezelfde `sha256`), worden één voorstel met meer herkomst. Zo ziet de
   beoordelaar ook hoe vaak de praktijk het stuk mist.
4. **De beoordeling.**
   - **4a. Een document.** De beoordelaar (P4) ziet in een rij *Voorstellen* bij *Beheer › Kennisbank* het voorstel,
     opent het document en de herkomst, en toetst het aan de eisen. Hij kiest: *opnemen* (met de gegevens, eventueel
     aangepast), *opnemen als nieuwe versie van* een bestaand stuk, *afwijzen* met een reden, of *vragen om aanvulling*.
     Opnemen zet het stuk in de kennisbank (scope `platform`, eigenaar `@kennisbank`), met een verwijzing naar het
     voorstel. Het privédocument van de indiener blijft privé en verloopt zoals altijd.
   - **4b. Een gepubliceerde regeling.** De beoordelaar zet het BWB-id op de importlijst (een gewone PR op
     `regelingen.txt`, zoals nu). Na de volgende import staat de regeling in de graaf. Het voorstel krijgt de status
     *opgenomen in de graaf* met de PR erbij.
5. **De terugmelding.** De indiener ziet de status van zijn voorstellen (een lijst *Mijn voorstellen*), en het paneel van
   de toets toont bij de bevinding de status van het voorstel. Een afwijzing draagt de reden.
6. **De volgende toets.** Na opname vindt Lex het stuk via de documenttools met `scope: kennisbank`, zoals P1 besloot.
   Een bewering die op dat stuk steunt, krijgt een oordeel *met beleid als bron* (P1), nooit een oordeel over wat de wet
   zegt. Vindt Lex het geldende stuk niet, terwijl het er staat, dan is dat een meetbevinding voor het zoeken (fase 5,
   5c), geen nieuw voorstel.

### Wat er met de toets zelf gebeurt

Het **oordeel van Lex blijft staan**. Het was juist op het moment van toetsen: de bron stond niet in wat Lex kon lezen.
Overschrijven zou de herkomst wissen. Wat verandert:

- naast het oordeel staat het besluit *Behouden op beleid* van de redacteur, met de bron die hij aanwees;
- na opname toont de bevinding *bron opgenomen in de kennisbank op …* (of *in de graaf*), met een knop **Opnieuw
  toetsen**. Die start een nieuwe toets van dezelfde content; het oude rapport blijft in het gesprek. Of opnieuw toetsen
  automatisch gebeurt, is keuze P5.

Het rapport als Markdown (C7) noemt het besluit, de aangewezen bron en de status van het voorstel, zodat de redacteur
het aan een collega kan doorgeven.

## Procesafspraken

Dit zijn afspraken tussen mensen. De code bewaakt wat ze kan (de verplichte velden, de rechten, de audit); de rest staat
in de uitleg bij het voorstel en in deze afspraken. Ze gelden vanaf de eerste stap op acceptatie, en worden vóór
productie met de eigenaar en de FG doorgenomen.

### Wie mag wat

- **Voorstellen**: iedere gebruiker die de contenttoets mag gebruiken (P4). Een voorstel is geen opname.
- **Beslissen**: de beheerder van Lex, of een kennisbeheerder als die rol er komt (P4). Wie een voorstel indient,
  beslist er niet zelf over, ook niet als hij beheerder is (vier ogen).
- **Wie het beleid vaststelde**, is iets anders dan wie het in Lex zet. Het voorstel noemt de vaststeller (bijvoorbeeld
  de directie, een kennisgroep, de staatssecretaris). Lex stelt geen beleid vast en wordt geen bron van beleid.

### Eisen aan een brondocument

Een stuk komt alleen in de kennisbank als het aan alle eisen voldoet:

- **Vastgesteld.** Het is geldend beleid, door een bevoegde vaststeller vastgesteld. Geen concept, geen discussiestuk,
  geen e-mail, geen persoonlijke notitie. Een werkinstructie telt alleen als ze formeel is vastgesteld (P6).
- **Gepubliceerd of publiceerbaar.** Staat het in de Staatscourant of in de BWB, dan hoort het in de graaf, niet in de
  kennisbank (stap 4b). Intern beleid mag in de kennisbank als het binnen de organisatie gedeeld mag worden met iedere
  gebruiker van Lex: iedereen leest de kennisbank.
- **Geen persoonsgegevens** en geen vertrouwelijke casusinformatie (K1, D8). Ook geen namen van behandelaars in
  voorbeelden. De beoordelaar kijkt daar zelf naar; de melding bij het uploaden is niet genoeg.
- **Versie en datum.** Elk stuk heeft een versie, een datum van vaststelling en, als het bekend is, een einddatum
  (`geldig_tot`). Zonder datum geen opname.
- **Leesbaar.** Tekst die Lex kan citeren (PDF met tekstlaag, DOCX, TXT, MD). Een scan zonder tekst niet (K10, geen OCR).
- **Het hele stuk.** Geen uitknipsel: de passage staat in het voorstel, het stuk in de kennisbank, zodat de context
  meegaat.
- **De normhiërarchie.** Een beleidsstuk gaat nooit boven de wet. Spreekt het de wet tegen, dan wint de wet en meldt Lex
  het verschil. De beoordelaar neemt zo'n stuk niet op zonder dat te noteren; het stuk kan wel worden opgenomen, want het
  verschil zelf is nuttige kennis voor de redacteur. Een beleidsstuk maakt een bewering over **wat de wet zegt** nooit
  juist.

### Intrekken en nieuwe versies

- Komt er een nieuwe versie van het beleid, dan neemt de beoordelaar die op als *nieuwe versie van* (`vervangt`). De
  vorige wordt dan vanzelf ingetrokken (fase 5f).
- Wordt het beleid ingetrokken, dan trekt de beheerder het stuk in, met een reden. Lex zoekt er dan niet meer in;
  oude citaten blijven te lezen, met *niet meer geldig*.
- **Wie houdt het bij?** Elk stuk heeft een **eigenaar in de organisatie** (de vaststeller of een aangewezen persoon),
  die de beheerder laat weten als er iets verandert. Daarnaast een **herbeoordeling**: elk stuk zonder `geldig_tot` krijgt
  een datum waarop de beheerder het opnieuw bekijkt (P7). Zonder die afspraak veroudert de kennisbank stil.
- Een toets met een peildatum in het verleden mag een stuk gebruiken dat toen gold. Dat werkt al zo: versie, datum en
  geldigheid staan op het stuk.

### Privacy

- Een upload van de redacteur is eerst een **privédocument**. De beheerder mag de inhoud van een privédocument niet zien
  (K9). Door een voorstel in te dienen, **geeft de indiener het document vrij voor beoordeling**. Dat zegt de knop
  letterlijk, en het staat in de audit. Pas dan ziet de beoordelaar de inhoud.
- Bij opname maakt de api een **kopie** in de kennisbank (eigenaar `@kennisbank`). Het privédocument van de indiener
  blijft van hem, met zijn eigen bewaartermijn. Wordt een van beide verwijderd, dan raakt dat de ander niet.
- Bij een afwijzing om privacyredenen (er staan persoonsgegevens in), laat de beoordelaar de indiener het privédocument
  verwijderen, of verwijdert hij het zelf met een reden (D9).
- Het voorstel bewaart van de toets **alleen het citaat van de bewering** en de verwijzing naar het gesprek, niet de hele
  content. De content kan persoonsgegevens bevatten (een brief); het citaat van één bewering zelden. Het voorstel toont
  het citaat pas na de vrijgave, net als het document.
- De beoordelaar ziet het gesprek van de indiener niet: gesprekken zijn per gebruiker gescopet.

### De audit

Een voorstel heeft een **append-only audit**, zoals de kennisbank en de documenten: ingediend (met vrijgave), aangevuld,
in behandeling genomen, opgenomen (met het kennisbank-id), afgewezen (met reden), teruggetrokken. Elke rij met wie en
wanneer. Het stuk in de kennisbank verwijst naar het voorstel, zodat je van een citaat in een antwoord terug kunt naar de
toets waaruit het kwam.

## Mogelijke uitbreiding: beleid in de kennisgraaf

Op termijn kan beleid ook in de graaf zelf. Vier opties, met hun gevolgen. Dit plan kiest niet; de keuze staat als P8.

### Optie A. Het blijft in de kennisbank

Beleid is een document met pagina's, citeerbaar via `doc:`. Gevolgen:

- er bestaat al alles voor (fase 5f); niets nieuws te bouwen;
- geen structuur: geen artikel en lid, alleen pagina's en passages. De contenttoets kan een bewering niet zo precies
  koppelen als aan een wetsbepaling;
- de wetsanalyse (annoteren, begrippen) gebruikt het niet: JAS annoteert alleen wettekst.

### Optie B. Gepubliceerd beleid via de BWB-importer

Een beleidsregel in de Staatscourant staat vaak al in de BWB. Gevolgen:

- het past in de bestaande pijplijn (een regel in `regelingen.txt`), met de hele structuur, de toestanden en de
  verwijzingen; volledig reproduceerbaar uit overheid.nl;
- alleen voor gepubliceerd beleid; intern beleid valt erbuiten;
- dit is stap 4b van de stroom en kan meteen.

### Optie C. Intern beleid als eigen regeling in de graaf

De importer of de api zet een vastgesteld intern stuk om naar dezelfde structuur als een BWB-regeling, in een eigen
named graph (bijvoorbeeld `urn:wa:graph:beleid:<id>`), met een eigen identiteit (geen BWB-id, geen jci). Gevolgen:

- Lex leest het met dezelfde tools als de wet; de contenttoets kan per artikel citeren; annoteren kan;
- de graaf is niet meer volledig reproduceerbaar uit overheid.nl. Na een herstart moet de api of een job het terugzetten
  uit Postgres, zoals de annotatielagen (de graafwacht dekt dat nu niet);
- de structuur moet uit een PDF of DOCX komen. Dat is foutgevoelig zonder een structuurlaag (fase 4d, Docling, niet
  gebouwd);
- de grens tussen wet en beleid wordt in de graaf vager. De normhiërarchie moet dan in de graaf staan (een eigen
  brontype), anders ziet een tool beleid aan voor wet;
- de repo is publiek: de omzetting mag geen intern materiaal in de repo brengen.

### Optie D. Een koppeling in de graaf, de tekst in de kennisbank

De tekst blijft in de kennisbank (optie A), maar de api projecteert een **verwijzing** naar de graaf: "dit beleidsstuk,
passage X, werkt artikel Y uit", als annotatie in een eigen named graph, zoals de begrippen en de annotatielagen.
Gevolgen:

- Lex vindt vanaf een wetsbepaling het beleid dat haar uitwerkt, en andersom; de contenttoets kan bij *niet in de bron*
  langs die koppeling zoeken;
- de tekst blijft op één plek, met de versies en het intrekken van de kennisbank;
- het past in het patroon van de api als enige schrijver met een projectie;
- het vraagt een nieuwe soort relatie en iemand die de koppeling legt (de beoordelaar bij opname, of Lex als voorstel).

Later komt **RegelSpraak** (plan contenttoets, *Later*): dan is de bron een geformaliseerde regel, ongeacht of die uit
wet of beleid komt. Opties C en D maken die stap kleiner; optie A niet.

## Keuzes

Bij elke keuze het voorstel en het alternatief met zijn gevolg. Alle acht zijn besloten door de gebruiker op
3 december 2026, telkens het voorstel.

### P1. Mag de contenttoets de kennisbank als bron gebruiken?

Dit raakt besluit 3 van de contenttoets (alleen de graaf).

**Besloten (3 dec 2026): het voorstel.** Besluit 3 van de contenttoets wordt daarmee: de graaf, en daarnaast alleen de
geldende stukken uit de kennisbank, met het label *volgens beleid*. Zo staat het in het plan contenttoets, §*Besluiten*, punt 3; bouwen doet T4.

- **Voorstel: ja, alleen geldende stukken uit de kennisbank, als tweede bron met een eigen label.** Het profiel krijgt
  `lijst_documenten` en `zoek_in_document` met `scope: kennisbank` (geen eigen of gedeelde documenten), en het sjabloon
  laat een `doc:`-passage toe als die uit de kennisbank komt. Een bevinding die op beleid steunt, krijgt het oordeel
  *juist volgens beleid* (of *mogelijk onjuist volgens beleid*), zichtbaar anders dan *juist*. Een bewering over een
  bevoegdheid of een recht blijft aan de wet getoetst (J4). Gevolg: de terugkoppeling werkt; de skill, het profiel en het
  sjabloon veranderen, dus een meting (ADR-010); het contract krijgt een brontype erbij, met een spiegel in de werkplek.
- **Alternatief: alleen de graaf, zoals nu; beleid komt alleen via optie B of C in de graaf.** Gevolg: besluit 3 blijft
  zuiver en de toets blijft simpel; maar intern beleid blijft altijd *niet in de bron*, en het voorstel heeft alleen zin
  voor gepubliceerde regelingen. De rest van dit plan krimpt tot stap 4b.
- **Alternatief: de kennisbank als bron, maar alleen als context.** Lex noemt het stuk in de toelichting ("staat in …"),
  het oordeel blijft *niet in de bron*. Gevolg: geen nieuw oordeel en geen contractwijziging, wel een hint voor de
  redacteur; maar de toets wordt nooit *juist* op beleid.

### P2. Welk besluit neemt de redacteur bij *niet in de bron*?

**Besloten (3 dec 2026): het voorstel**, een eigen besluit *Behouden op beleid*.

- **Voorstel: een eigen besluit *Behouden op beleid*,** naast *Eens* en *Oneens*, alleen bij *niet in de bron*. Het
  vraagt een bron (stap 2) en maakt het voorstel. Gevolg: het besluit zegt wat het is; het contract van de
  toetsbesluiten krijgt een waarde en velden erbij.
- **Alternatief: *Oneens* met een reden en een bijlage.** Gevolg: geen nieuwe waarde; maar *Oneens* zegt dat Lex het
  fout had, en dat is niet zo: de bron stond er niet.
- **Alternatief: los van de toets, een knop *Stel een bron voor* in de kennisbank.** Gevolg: ook bruikbaar zonder toets;
  maar de herkomst (welke bewering) gaat verloren, en dat was het punt.

### P3. Waar staat het voorstel?

Dit raakt besluit 5 van de contenttoets (alleen in het gesprek, geen audit).

**Besloten (3 dec 2026): het voorstel**, een eigen object *kennisvoorstel* met audit. Besluit 5 van de contenttoets
blijft voor de toets zelf gelden; zo staat het in het plan contenttoets, §*Besluiten*, punt 5.

- **Voorstel: een eigen object *kennisvoorstel* bij de api, met audit, naast de kennisbank.** De toets en de besluiten
  blijven in het gesprek; het voorstel verwijst ernaar. Gevolg: besluit 5 blijft voor de toets gelden; het voorstel is
  gedeeld werk met een eigen leven (beoordelen, terugmelden).
- **Alternatief: een stuk in de kennisbank met status *voorgesteld*.** Gevolg: geen nieuw object; maar de kennisbank
  bevat dan stukken die niet gelden, en elke zoekvraag moet ze weglaten. Een fout daar zet ongezien beleid in een
  antwoord.

### P4. Wie mag voorstellen, en wie beslist?

**Besloten (3 dec 2026): het voorstel**: iedere gebruiker stelt voor, de beheerder beslist, niet over zijn eigen
voorstel. Geen nieuwe rol.

- **Voorstel: iedere gebruiker stelt voor; de beheerder beslist, niet over zijn eigen voorstel.** Geen nieuwe rol nu.
  Gevolg: klein te bouwen en past in de rollen van nu; bij één beheerder kan die geen eigen voorstel beoordelen, en dat
  moet een tweede beheerder doen.
- **Alternatief: een nieuwe rol *kennisbeheerder*.** Die beoordeelt voorstellen en beheert de kennisbank, zonder de
  rest van het beheer (gebruikers, modellen, tokens). Gevolg: het past beter bij een organisatie (de kennisgroep, niet
  de technisch beheerder); maar het is een nieuwe rol in de login, de rechtentabel en de BFF, en de kennisbank zit nu
  achter het admin-token.
- **Alternatief: alleen beheerders stellen voor.** Gevolg: geen vrijgave van privédocumenten nodig; maar de redacteur
  kan het niet zelf, en dan is het geen terugkoppeling uit de praktijk.

### P5. Wordt de toets na opname opnieuw gedraaid?

**Besloten (3 dec 2026): het voorstel**: niet automatisch; de redacteur kiest *Opnieuw toetsen*.

- **Voorstel: nee, de redacteur kiest *Opnieuw toetsen*.** Het oude rapport blijft staan. Gevolg: geen tokens zonder
  vraag, en de redacteur toetst meestal toch een nieuwe versie van de tekst.
- **Alternatief: automatisch, alleen de beweringen met dat voorstel.** Gevolg: de redacteur ziet het resultaat zonder
  iets te doen; maar het kost tokens op naam van wie (de redacteur, de beheerder?), en een deeltoets vraagt een nieuwe
  route.

### P6. Welke stukken mogen in de kennisbank?

**Besloten (3 dec 2026): het voorstel**: alleen vastgesteld beleid, met vaststeller, versie en datum.

- **Voorstel: alleen vastgesteld beleid, met vaststeller, versie en datum; een werkinstructie alleen als ze formeel is
  vastgesteld.** Gevolg: de kennisbank blijft betrouwbaar; veel praktijkkennis (een handleiding van een team) valt
  erbuiten.
- **Alternatief: ook handleidingen en werkinstructies, met de soort zichtbaar in het antwoord.** Gevolg: Lex kent meer
  van de praktijk; maar een handleiding is geen norm, en het label *juist volgens beleid* wordt dan te sterk. Dan moet
  het oordeel ook de soort noemen.

### P7. Wie houdt de kennisbank actueel?

**Besloten (3 dec 2026): het voorstel**: een eigenaar per stuk en een herbeoordelingsdatum.

- **Voorstel: een eigenaar per stuk in de organisatie, plus een herbeoordelingsdatum** (standaard een jaar na opname)
  op elk stuk zonder `geldig_tot`. De beheerder ziet in *Beheer › Kennisbank* wat verlopen is. Gevolg: een kleine
  wijziging (een kolom en een filter); de afspraak met de eigenaren is mensenwerk.
- **Alternatief: alleen `geldig_tot`, zoals nu.** Gevolg: niets te bouwen; maar een stuk zonder einddatum veroudert
  stil.

### P8. Beleid in de kennisgraaf (de uitbreiding)

**Besloten (3 dec 2026): het voorstel**: nu de kennisbank (A) en de BWB-import (B); de koppeling in de graaf (D)
na een meting; geen eigen regelingen in de graaf (C).

- **Voorstel: nu A en B; D als volgende stap na een meting; C niet.** Gepubliceerd beleid gaat via de importer, intern
  beleid blijft in de kennisbank, en een koppeling in de graaf (D) komt pas als de meting laat zien dat de contenttoets
  beleid mist dat er wel staat. Gevolg: geen nieuw graafmodel nu; de graaf blijft reproduceerbaar uit overheid.nl.
- **Alternatief: C, intern beleid als regeling in de graaf.** Gevolg: dezelfde tools en citeren per artikel, ook voor
  annoteren; maar een eigen omzetting, een graaf die niet meer alleen uit overheid.nl komt, en de normhiërarchie in de
  graaf.
- **Alternatief: alleen A.** Gevolg: het eenvoudigst; de stap naar RegelSpraak blijft groter, en gepubliceerd beleid dat
  in de BWB staat, wordt dan dubbel beheerd (als upload en in de BWB).

## Volgorde

Kleine stappen, elk een eigen PR in de bundel, achter de proefvlaggen `contenttoets` en `documenten`, alleen op
acceptatie. Bij UI-werk eerst schermafbeeldingen.

**T0. Procesafspraken vastleggen.** Deze afspraken als uitleg in Lex (bij *Beheer › Kennisbank* en bij het voorstel) en
in de skill contenttoets (`references/bronkeuze.md`: wat de redacteur bij *niet in de bron* kan doen). Geen code.
*Meten:* niets; de gebruiker keurt de tekst goed.

**T1. Importverzoek voor gepubliceerd beleid (optie B, zonder P1).** Bij *niet in de bron* kan de redacteur een
gepubliceerde regeling noemen; de beheerder ziet de verzoeken en zet ze op de importlijst. Kan los van de rest.
*Meten:* bij de gouden set van de contenttoets: welke *niet in de bron* verdwijnen na het importeren van de genoemde
regeling (één run per eval).

**T2. Het besluit *Behouden op beleid* en het kennisvoorstel (P2, P3, P4).** De api: het voorstel met de herkomst, de
vrijgave en de audit; de werkplek: het besluit in het paneel, de upload of de keuze van een bestaand document, en *Mijn
voorstellen*. Nog geen beoordeling.
*Meten:* een browserscenario van toets tot voorstel; een test dat de beheerder zonder vrijgave niets van het
privédocument ziet; een test dat het voorstel niet meer van de content bewaart dan het citaat.

**T3. Beoordelen en opnemen.** *Voorstellen* bij *Beheer › Kennisbank*: opnemen (als kopie, met de verwijzing naar het
voorstel), opnemen als nieuwe versie, afwijzen, vragen om aanvulling; vier ogen; de terugmelding in het paneel.
*Meten:* een browserscenario van voorstel tot opname; een test dat een indiener zijn eigen voorstel niet kan opnemen;
een test dat intrekken of verwijderen van het origineel de kopie niet raakt.

**T4. De contenttoets leest de kennisbank (P1).** Het profiel, de skill, het sjabloon en het contract (een brontype en
het label *volgens beleid*), met de spiegel in de werkplek.
*Meten:* een lichte meting op acceptatie (ADR-010): de gouden set ongewijzigd (geen nieuwe valse *mogelijk onjuist*,
het verzoek zonder kennisbankstukken byte-gelijk), en twee nieuwe evals met een **fictief** beleidsstuk in de kennisbank
(niet in de repo, alleen tekst die we zelf maken): een bewering die het stuk draagt, en een bewering waar het stuk de wet
tegenspreekt (de wet moet winnen).

**T5. Opnieuw toetsen (P5) en herbeoordeling (P7).** De knop bij de bevinding, de datum en het filter in de beheertab.
*Meten:* een browserscenario; tokens per hertoets in het meetlogboek.

**T6. De koppeling in de graaf (optie D, P8).** Alleen als de meting van T4 laat zien dat de toets beleid mist dat er
wel staat. Eigen plan.

### Stand

- **T0** (4 dec 2026, PR `claude/contenttoets-t0-afspraken`): de eisen en afspraken staan in de skill
  (`references/bronkeuze.md`, *Wat de redacteur kan doen bij niet in de bron*) en in Lex als uitklap *Eisen aan een stuk
  in de kennisbank, en de afspraken* bij Beheer › Kennisbank (`KennisEisen`, tekst in `frontend/lib/kennisvoorstel.ts`;
  `kennisvoorstel.test.ts` bewaakt dat de skill dezelfde eisen noemt). Bij het voorstel komt dezelfde uitklap in T1/T2.

- **T1** (4 dec 2026, PR `claude/contenttoets-t1-importverzoek`, rust op T0): het kennisvoorstel als eigen object bij de
  api (`api/app/kennisvoorstellen.py`; tabellen `kennisvoorstellen`, `kennisvoorstel_herkomst`, `kennisvoorstel_audit`)
  met de bronsoort *regeling*. In het paneel bij *niet in de bron* de knop *Behouden op beleid* (het toetsbesluit
  `behouden`, P2) met een BWB-id, link of citeertitel, de toelichting, de eisen en de vrijgave; daarna de stand van het
  voorstel bij de bevinding, met *Voorstel terugtrekken* zolang het open is. Beheer › Kennisbank kreeg *Voorstellen*: in
  behandeling nemen, *Opgenomen in de graaf…* met de link naar de PR op `regelingen.txt`, of afwijzen met een reden;
  vier ogen in de api. Hetzelfde object draagt in T2 de documenten. Achter `DOCUMENTEN` (api) en het paneel van de
  contenttoets (`CONTENTTOETS`). *Meten* volgt na de uitrol, op verzoek.

- **T2** (4 dec 2026, PR `claude/contenttoets-t2-kennisvoorstel`, rust op T1): de bronsoort *document*. In het
  formulier drie keuzes (regeling, een document dat al in Lex staat, een nieuw bestand dat eerst een privédocument
  wordt), met de plek (pagina of blok, passage) en wat de kennisbank vraagt (soort, versie, datum, `geldig_tot`,
  vaststeller). De api toetst dat de indiener het document mag lezen, dat het klaar is en niet al in de kennisbank staat
  (409 `al_in_kennisbank`), en voegt voorstellen voor hetzelfde bestand samen op de sha256. Na de vrijgave leest de
  beheerder het document (`GET /v1/admin/kennisvoorstellen/{id}/paginas` en `…/bestand`, met 2FA, de eerste lezing in
  de audit); zonder voorstel nog steeds niet (K9). *Mijn voorstellen* staat in het instellingenvenster bij Kennisbank.
  Browserscenario `frontend/scripts/test-kennisvoorstel.mjs` (toets → voorstel, Mijn voorstellen, beheer lezen en
  afwijzen). Opnemen in de kennisbank volgt in T3.

- **T3** (4 dec 2026, PR `claude/contenttoets-t3-opnemen`, rust op T2): beoordelen en opnemen. *Opnemen…* zet een
  **kopie** in de kennisbank via de gewone pijplijn (eigenaar `@kennisbank`, kolom `documenten.kennisvoorstel_id` als
  verwijzing naar het voorstel), met de gegevens uit het voorstel die de beheerder kan aanpassen, eventueel als *nieuwe
  versie van* een geldend stuk (de vorige wordt ingetrokken zodra de nieuwe klaar is). *Aanvulling vragen…* zet het
  voorstel op `aanvulling_gevraagd` met een reden; de indiener vult aan in *Mijn voorstellen* (`PATCH
  /v1/kennisvoorstellen/{id}`) en het is weer ingediend. Vier ogen ook bij opnemen. Getest: de indiener neemt zijn eigen
  voorstel niet op; verwijderen van het origineel en intrekken van de kopie raken elkaar niet; een dubbel in de
  kennisbank is dat stuk. Het browserscenario loopt door tot de opname.

- **T5** (4 dec 2026, PR `claude/contenttoets-t5-hertoets-herbeoordeling`, rust op T3): *Opnieuw toetsen* bij een
  bevinding waarvan het voorstel is opgenomen: de knop zet `/contenttoets <dezelfde tekst>` klaar in het invoerveld
  (`VulInContext`, een paneel start zelf geen beurt; P5: niet automatisch), en het oude rapport blijft staan.
  Herbeoordeling (P7): per stuk in de kennisbank een **eigenaar in de organisatie** (`documenten.kennis_eigenaar`; bij
  opname uit een voorstel de vaststeller) en een **herbeoordelingsdatum** (`documenten.herbeoordelen_op`: een jaar na
  opname bij een stuk zonder einddatum, leeg met een einddatum, en hij volgt een gewijzigde einddatum tenzij de beheerder
  er zelf een kiest). In Beheer › Kennisbank het filter *Te herbeoordelen*, het label *Herbeoordelen* en *Herbeoordeeld*
  (`POST /v1/admin/kennisbank/{id}/herbeoordeeld`, in de audit). *Meten*: tokens per hertoets in het meetlogboek, na de
  uitrol.

- **Metingen T1, T4 en T5** (4 dec 2026, op acceptatie na bundel #2123; [`metingen/contenttoets-bronnen-t1-t4-t5-2026-12-04/`](metingen/contenttoets-bronnen-t1-t4-t5-2026-12-04/README.md)):
  T1 5/5, en de *niet in de bron* die overblijft (Awb 4:13) is een zoekprobleem, geen importverzoek: de api weigert nu
  een voorstel voor een regeling die al in de graaf staat (409 `al_in_graaf`). T4: de gouden set 17/20 met 0 vals
  *mogelijk onjuist*, en bij beleid tegen de wet gaat de wet voor. T5: de keten toets → voorstel → opname → hertoets
  werkt, de hertoets kost 78k tegen 155k; maar na opname bleef het *niet in de bron*, omdat het sjabloon alleen een
  **gelezen** pagina uit de kennisbank overneemt en Lex de gevonden pagina niet las. Nu leest de code een aangewezen,
  gevonden pagina zelf vóór het vullen (`Sjabloon.vooraf`). Ook opgelost: een citaat uit de kennisbank werd afgekeurd
  (de vindplaats stond niet in de alinea van het citaat). Hermeting na de uitrol (bundel #2137): de hertoets geeft nu 2 × *juist volgens beleid* met de bron uit de
  kennisbank, gegrond, 54k tokens.

- **T6 vervalt** (4 dec 2026). Het beleid werd in elke meting gevonden; wat misging, zat tussen vinden en gebruiken (het
  sjabloon), niet in de vindbaarheid. Een koppeling in de graaf (optie D) helpt daar niet. Blijkt later dat
  een stuk niet gevonden wordt terwijl het er staat, dan komt T6 terug met een eigen plan.

### Stand T4

- **T4** (4 dec 2026, PR `claude/contenttoets-t4-kennisbank-lezen`, op master: het hangt niet af van T1–T3, want een stuk
  kan ook met de hand in de kennisbank staan). De contenttoets krijgt `zoek_in_document` en `lees_document`, **alleen
  als de kennisbank geldende stukken heeft** (`agent/contenttoets.py`: `contenttoets_zonder`, met de aanwijzing
  `KENNISBANK_TOETS` in de context van de beurt). Zonder stukken is het verzoek byte-gelijk: het profiel, de methodetekst
  en het sjabloon zijn ongewijzigd, alleen de toollijst van het profiel groeide. De tools lezen dan alleen de kennisbank
  (`document_port.alleen_kennisbank`), geen eigen of gedeeld document. Het sjabloon neemt een passage van een **gelezen
  pagina** uit de kennisbank letterlijk over (`kennisbank_paginas`, `passage_in`); rust een oordeel alleen daarop, dan
  zet de code `grond: "beleid"` op de bevinding (`bronmodel.antwoord.Toetsbevinding`), en de werkplek toont *Juist
  volgens beleid* met "beleid uit de kennisbank · geen wettekst". Wet en beleid samen is een oordeel op de wet. Een
  pagina uit de kennisbank is geen doel en telt niet in de controlestap per bepaling. *Meten* (ADR-010, licht) volgt na
  de uitrol, op verzoek: de gouden set ongewijzigd, en twee evals met een fictief beleidsstuk (alleen op acceptatie).

T0 en T1 kunnen nu. T2 en T3 volgen op elkaar. T4 kan na T3, of eerder met een stuk dat de beheerder
met de hand in de kennisbank zet. Productie volgt pas als beide proefvlaggen daar aan gaan (K11, plan contenttoets).

## Risico's

- **Ongezien beleid in een antwoord.** Elk stuk gaat langs een beoordelaar, en een voorstel staat nooit in de
  kennisbank (P3).
- **Beleid boven de wet.** Het label *volgens beleid*, de normhiërarchie in het omhulsel van een kennisbankstuk, en de
  eval waarin het stuk de wet tegenspreekt.
- **Persoonsgegevens in de kennisbank.** Iedereen leest de kennisbank. De vrijgave, de controle door de beoordelaar en
  de afspraak *geen persoonsgegevens* moeten alle drie werken.
- **Een volle beheerder.** Bij veel voorstellen wordt de beoordeling een knelpunt. Het samenvoegen per `sha256` en de
  telling per voorstel helpen kiezen; een eigen rol (P4) is het alternatief.
- **Verouderd beleid.** Zonder eigenaar en herbeoordeling (P7) blijft een ingetrokken regel in de kennisbank.
- **De grens van de kennisbank.** 200 stukken of 2 GB (K5); daarna Blob Storage in een eigen bicep-PR.
