# Plan: annotaties en begrippen scheiden (activiteit 2 en 3a)

Stand: besloten, 10 dec 2026 (de vier keuzes volgens de aanbeveling; nog niets gebouwd). Aanleiding: een vraag van de gebruiker over het artefact *JAS-annotaties* in een
werkgebied: "het voelt alsof hier dezelfde functionaliteit zit als in het begrippenkader".

**Stand 12 dec 2026:** A1–A6 zijn gebouwd, in één bundel (#2267, 10 dec 2026); het nalopen van het annotatieoverzicht
volgde in #2269.

## Aanleiding

De methode heeft twee aparte stappen.

- **Activiteit 2** is annoteren: markeren (2a), classificeren (2b) en de samenhang vastleggen (2c, de diagrammen).
  Hier werk je met de annotatie.
- **Activiteit 3a** is begrippen formuleren. Je doet dat op basis van de markeringen uit activiteit 2.

De skill volgt dezelfde indeling: werkstroom B is markeren, C is samenhang, D is begrippen.

De app volgt die scheiding niet:

| | Wat het nu is | Waar het bij hoort |
|---|---|---|
| **Annotaties** in de sidebar (`/annotaties`, `AnnotatiesClient`) | Kaarten per bepaling met een kleurstrip, *te doen* en *alles*, en *Door mij bewerkt*. Een kaart opent het annotatiepaneel (Tekst, Graaf, Diagram). **Er is geen filter per werkgebied.** | Activiteit 2 |
| **Artefact JAS-annotaties** in een werkgebied (`artefacten/annotaties`, `ElementenTab`) | Een platte lijst van alle markeringen per bepaling, met filters op klasse en rol, de balk *Dekking door begrippen*, en een selectiebalk om een begrip te maken, te koppelen of buiten behandeling te zetten. | Activiteit 3a, terwijl de naam activiteit 2 belooft |
| **Begrippenkader** (`BegrippenKader`) | De voorstellen van Lex (*Te doen*), *Nog zonder begrip* (maken, koppelen ook als waarde, geen begrip met reden, met bovenaan de teller van wat landt) en de begrippen. | Activiteit 3a |
| **Begrippagina** (`BegripPassages`) | *Passages toevoegen* met een rol naar keuze. | Activiteit 3a |

Daardoor zit dezelfde handeling op drie plekken:

- een begrip maken uit markeringen: in `SelectieBalk` en in `NogZonderBegrip`;
- markeringen koppelen aan een begrip: in `SelectieBalk`, `NogZonderBegrip` en `BegripPassages`;
- markeringen buiten behandeling zetten: in `SelectieBalk` en in `NogZonderBegrip`.

De dekking door begrippen staat ook twee keer: als `DekkingBalk` en als de teller boven *Nog zonder begrip*. Dat gaat
in tegen het kernprincipe "één component per patroon, geen deeloplossingen ernaast" (frontend `CLAUDE.md`,
*Generieke componenten*).

Het scherm voor activiteit 2 binnen een werkgebied ontbreekt. Je kunt er niet de annotaties van de bepalingen in het
werkgebied beoordelen, met hun diagrammen en met wat nog te doen staat.

## Doel

1. **Eén annotatieoverzicht, op twee plekken.** Het artefact *JAS-annotaties* wordt hetzelfde scherm als
   `/annotaties`, met alleen de bepalingen van het werkgebied. Een kaart opent hetzelfde annotatiepaneel. Het overzicht
   in de sidebar krijgt een filter per werkgebied.
2. **Begrippen alleen in het begrippenkader.** Een begrip maak je op één plek, en markeringen koppel je of zet je
   buiten behandeling op één plek: in de voorstellen van Lex en *Nog zonder begrip* in het kader, en op de begrippagina
   voor de passages van één begrip. Het annotatieartefact heeft geen begripshandelingen.
3. **Van annotatie naar begrip hooguit een verwijzing.** Bij een markering staat bij welk begrip ze hoort, of dat ze
   nog geen begrip heeft. Een klik opent het begrip of het kader. Er komt geen tweede bediening.

Wat niet verandert:

- de api van de inventaris (`GET …/elementen`): het manifest van de begrippenketen, koppelen en de acceptatie-MCP lezen
  haar;
- de dekking (`GET …/dekking`);
- de begrippenketen;
- de vorm van het annotatiepaneel.

## Ontwerp

### Annotatieoverzicht per werkgebied

**Wat bij een werkgebied hoort, rekent de api.** Het gaat om de bepalingen onder de selecties van het werkgebied.
`werkgebied_store.omvat` is daarvoor niet genoeg: een selectie op een structuurdeel draagt de artikelen niet in haar
pad (api `CLAUDE.md`, §*Werkgebieden*). De werkvoorraad rekent het al goed uit de bronboom (`annotatie_eenheden` via
`lees_bron`). Het filter gebruikt daarom dezelfde eenheden:

- een laag hoort bij het werkgebied als haar `bron_iri` een eenheid is, of een node onder of boven een eenheid;
- het veld `werkgebied` op een rij van het overzicht bestaat al, maar is nu altijd leeg.

**Nog niet geannoteerd.** In een werkgebied wil je ook zien wat nog niet geannoteerd is. De werkvoorraad noemt die
eenheden al (stand `nieuw`). Het overzicht toont ze als rij *Nog niet geannoteerd*, met *Vraag Lex* (annoteren gaat
via het gesprek, zoals in het artefactmodel). Een eenheid die geannoteerd is maar niets opleverde, heet *Geen
markeringen*. Buiten een werkgebied staan zulke rijen er niet: daar is geen selectie.

**Eén component.** `AnnotatiesClient` krijgt een optioneel werkgebied:

- zonder werkgebied is het het overzicht van nu, met een keuzelijst *Werkgebied* (in de URL als `?werkgebied=`);
- met werkgebied ligt het filter vast en komen de rijen uit de werkvoorraad erbij.

De kaart en het paneel blijven gelijk. Een vormtest bewaakt dat het artefact geen eigen lijst meer bouwt.

### Begrippen in het kader

Wat de selectiebalk nu kan, moet in het kader terechtkomen. Anders verlies je iets:

| Kan nu alleen in de selectiebalk | Waar het heen gaat |
|---|---|
| Markeringen van verschillende termen samen tot één begrip maken | *Nog zonder begrip*: per term een vinkje, en *Samen één begrip* als je er meer kiest. Zie keuze 2 hieronder. |
| Bij het maken een andere rol dan *duiding* kiezen | Vervalt. Een nieuw begrip rust op een duiding (de poort vraagt een aanduidende passage). Een definitie of context voeg je daarna toe op de begrippagina, met *Passages toevoegen*. |
| Een markering buiten behandeling weer *terughalen* | *Nog zonder begrip* krijgt ingeklapt *Geen begrip (n)*, met per markering de reden en *Terughalen* (`DELETE …/buiten-behandeling/{id}`). |
| Verworpen en vervangen markeringen bekijken | Het annotatiepaneel (historie). Voor begrippen tellen ze niet mee. |
| Filteren op klasse en rol over alle markeringen | Vervalt. *Nog zonder begrip* deelt per term en blok in de volgorde van de methode in. Zie keuze 3. |

`DekkingBalk` vervalt. De teller boven *Nog zonder begrip* zegt hetzelfde: hoeveel er landt en hoeveel begrippen af
zijn.

### Van markering naar begrip

Opent het annotatiepaneel in de context van een werkgebied (het artefact of een gesprek in het werkgebied), dan krijgt
de reviewkaart een regel:

- *Begrip: termijn* (een link naar de begrippagina), uit `primair` van `GET …/begrippen`;
- of *Nog zonder begrip* (een link naar het kader, op die term).

Het is alleen een regel, zonder knop. Buiten een werkgebied staat er niets, want een begrip hoort bij een werkgebied
of is generiek.

## PR-stapel

Werkwijze:

- Elke PR toetst eerst haar eigen stap: een korte check van het ontwerp tegen de code, vóór het bouwen.
- Er komt één bundel `alles-samen` met één merge naar acceptatie.
- Elke PR draait vooraf `scripts/snelle_poort.sh` en `scripts/sonar_lokaal.py` (≥ 80% dekking op nieuwe code).

1. **A1 · api: lagen per werkgebied.**
   - `GET /v1/annotatie/node-lagen?werkgebied_id=` geeft alleen de lagen van het werkgebied, met de eenheden van de
     werkvoorraad en de bronboom uit `lees_bron`. Een onbekend werkgebied geeft 404.
   - Is een regeling niet te lezen, dan meldt het antwoord `volledig: false`. Het geeft nooit stil een kortere lijst.
   - Het veld `werkgebied` wordt gevuld.
   - De BFF stuurt de parameter door. Let op de valkuil bij de BFF-proxy (geheugen: *BFF-proxy: forward alle
     query-params*).
   - Tests: een structuurdeel als selectie, een lid onder een artikelselectie, een laag buiten het werkgebied en een
     onbereikbare regeling.
2. **A2 · frontend: één overzicht met een werkgebiedfilter.**
   - `AnnotatiesClient` krijgt `werkgebiedId?`, en de sidebar krijgt de keuzelijst *Werkgebied* in de URL.
   - `lijstLagen({werkgebied})`.
   - Tests: vitest op de rekenkern (`annotatieOverzicht.ts`), en de browserregressie in `test-annotatie-nodes.mjs` voor
     het filter.
3. **A3 · artefact JAS-annotaties wordt het overzicht.**
   - `DetailPaginas.Annotaties` toont `AnnotatiesClient` met een vast werkgebied, plus de rijen *Nog niet geannoteerd*
     en *Geen markeringen* uit de werkvoorraad.
   - Een kaart opent `NodeAnnotatiePaneel` op de pagina, zoals in `/annotaties`.
   - In deze PR verdwijnt `ElementenTab` nog niet: A4 haalt hem weg zodra het kader alles kan.
   - Tests: `test-werkgebieden.mjs`, met beelden op 390 en 1280 px.
4. **A4 · begrippen alleen in het kader.**
   - *Nog zonder begrip* krijgt *Samen één begrip* (keuze 2) en *Geen begrip (n)* met *Terughalen*.
   - `ElementenTab`, `SelectieBalk` en `DekkingBalk` gaan weg.
   - Een vormtest `app/begripMaken.test.ts`: `maakBegrip` staat alleen in `NogZonderBegrip`, en `koppelElementen` alleen
     daar en in `BegripPassages`.
   - De tekst in `BegrippenKader` ("op de tab Elementen … *Nieuw begrip uit selectie*") verwijst naar *Nog zonder
     begrip*.
   - De oude links met `?tab=elementen` gaan via `oudeTabNaar` naar het annotatieoverzicht.
   - Tests: `test-begrippen.mjs` en `test-werkgebieden.mjs` aangepast; `werkgebiedPaden.test.ts`.
5. **A5 · de verwijzing van markering naar begrip.**
   - De regel *Begrip: …* of *Nog zonder begrip* op de reviewkaart, in de context van een werkgebied.
   - Tests: een DOM-test op de regel, en het scenario in `test-annotatie-nodes.mjs`.
6. **A6 · documentatie.**
   - Frontend `CLAUDE.md` (*Werkgebieden*, *Annotaties buiten het gesprek*) en de root-`CLAUDE.md` (activiteit 2 en
     3a).
   - `docs/acceptatie/` waar een scenario de tab Elementen gebruikt.

A1 en A2 kunnen vóór de rest naar acceptatie: ze voegen alleen iets toe. A3 en A4 horen samen in één bundel, anders
staat het artefact even zonder begripshandelingen terwijl het kader ze nog niet heeft.

## Keuzes van de gebruiker

Besloten op 10 dec 2026: alle vier volgens de aanbeveling ("Akkoord, alle vier").

1. **Nog niet geannoteerde bepalingen tonen in het annotatieoverzicht van het werkgebied.** Aanbeveling: ja, als
   filter *Nog niet geannoteerd* naast *te doen* en *alles*. Zonder dat filter zie je in een nieuw werkgebied een leeg
   overzicht, terwijl de werkvoorraad weet wat er ligt.
2. **Markeringen van verschillende termen samen tot één begrip maken in het kader.** Aanbeveling: ja, klein: vinkjes
   per term in *Nog zonder begrip* en *Samen één begrip*. Het komt voor (een synoniem, een verbuiging die de keten niet
   samenvoegde) en kan nu alleen in de selectiebalk. Het alternatief is maken en daarna *combineren*: dat werkt, maar
   kost een tweede begrip en een opvolging.
3. **De platte lijst van alle markeringen laten vervallen.** Aanbeveling: ja. *Nog zonder begrip* toont per term wat
   nog geen begrip heeft. Wat al landt, staat bij zijn begrip. Een markering zoek je in het annotatieoverzicht op haar
   bepaling.
4. **Contextbronnen in het annotatieoverzicht van het werkgebied.** De werkvoorraad telt alleen analysebronnen.
   Aanbeveling: analysebronnen zoals de werkvoorraad, plus contextbronnen die al een annotatie hebben, met het label
   *context*. Zo staat er geen bepaling die je niet hoeft te annoteren als *Nog niet geannoteerd*.
