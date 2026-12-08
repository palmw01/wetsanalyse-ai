# ADR-009: Het werkgebiedrapport als gestructureerd document

**Status:** aangenomen, 7 nov 2026.

## Context

De export van een werkgebied maakte regels `(stijl, tekst)` rechtstreeks uit de stand. De PDF kende geen document, en de Markdown was een aparte functie in de werkplek die alleen het dossier gaf. Twee uitvoervormen van hetzelfde werk konden zo uit elkaar lopen, en een JSON-export had niets om te tonen.

## Besluit

**Het rapport is één document, en elke uitvoervorm komt daaruit.**

```
verzamel → bouw_rapport → Rapport (JSON) → rapport_regels → [(stijl, tekst)] → PDF of Markdown
```

- **Contract:** `api/app/werkgebied_rapport.py`, in Pydantic, met `schema_naam`, `versie` en `extra="forbid"`. Het staat in de api, want alleen de api gebruikt het.
- **Codes in het document, woorden in de tekstlaag.** Het document draagt `lifecycle: "human_approved"` en ISO-datums. Alleen `rapport_regels` maakt labels en zinnen. Uitzondering: de leesbare herkomstnamen komen uit `verklaringen` en gaan als tekst het document in.
- **`door`:** `bron`, `lex` of `analist`, bij wat inhoud draagt.
- **De uitvoer ziet alleen het document.** De PDF gaat letterlijk door de JSON heen, dus wat niet in het document staat, kan niet in het rapport komen.

## Wat van ADR-008 komt, en wat niet

Overgenomen: een gesloten contract met een versie, `door`, tekst die uit de structuur volgt, en feiten uit de code. Wat ontbreekt wordt gezegd.

Bewust anders, want een rapport is geen chatantwoord:

- **Geen `blokken: list[Blok]`.** Een antwoord kiest per vraag een sjabloon. Een rapport heeft altijd dezelfde delen in dezelfde volgorde, dus dat zijn vaste velden, en een vergeten deel is een fout.
- **Geen gedeelde blokken.** `Markering` en `VastgelegdBegrip` zijn chatmaat. Het rapport vraagt status, herkomst, koppelingen en toen en nu; delen zou de blokken opblazen en de werkplek raken. Alleen `Vindplaats` komt uit `bronmodel/antwoord.py`, dat daarvoor niet wijzigt.
- **`door` is ruimer.** Een geaccordeerd begrip is geen `bron` en geen `lex`.
- **Geen `Onvulbaar`.** Er zit geen model in de keten. Wat niet te lezen was, staat in het rapport op het voorblad en op zijn plek.

## Gevolgen

Een JSON-export voor de gebruiker vraagt `formaat=json`, een schemabestand uit `Rapport.model_json_schema()` en een knop, zonder wijziging aan het document. Een nieuw veld hoort in het contract én in de tekstlaag; de dekkingstest faalt als het niet in de regels terechtkomt.

## Aanvulling (nov 2026): opmaak, indeling en graaf

**Status:** aangenomen, 7 nov 2026. Het rapport moet er professioneel uitzien en een jurist moet het kunnen overdragen. De lijn hierboven blijft staan: één document, en de uitvoer ziet alleen het document.

- **Versie 2 (`werkgebied-rapport-v2`).** Nieuw zijn `document` (titel, kenmerk `WG-<id[:8]>-r<revisie>`, `concept` zolang het werkgebied niet `afgerond` is), `samenvatting` (kerncijfers als `{code, aantal}` in een vaste volgorde) en `verantwoording.besluiten` (het besluitenlog: de beslissende audit-acties met datum, wie, onderwerp en reden; het werk van Lex zelf staat alleen geteld). Het JSON-schema staat in `api/app/schemas/werkgebied-rapport-v2.schema.json`, gemaakt met `werkgebied_rapport.schrijf_schema()` en bewaakt door een test. Er is geen compat-laag naar v1, want niemand buiten de api las het.
- **Versie 3 (`werkgebied-rapport-v3`, 7 dec 2026, plan methode-gaten G3).** Nieuw is `afleidingsregels`: per regel de naam, de uitvoer, de stand, de regeltekst, de dragers met hun rol en beoordeling, de beoordeelde voorbeelden, de gaten en de telling van de open punten. Het hoofdstuk heet *7. Afleidingsregels*; de open punten schuiven naar *8* en dragen bij ontbrekend beleid de `vorm` (G2). Naast het rapport staat de *oplevering* per geadresseerde (`open-punten-oplevering-v1`, `Oplevering` in `werkgebied_rapport.py`): de besloten punten voor het beleid of de wetgever, met dezelfde zetter. Het v2-schemabestand blijft staan.
- **Versie 4 (`werkgebied-rapport-v4`, 8 dec 2026, plan methode-gaten G6).** De begripskaart (bijlage *Begripskaarten*) draagt `kenmerk_van` (de naam van het begrip waarvan dit een kenmerk is), `interpretatiebronnen` (soort, vindplaats, duiding en bij jurisprudentie instantie en onherroepelijk) en `validatie` (door, op en waarmee: een naspeling van een scenario of een review). Het v3-schemabestand blijft staan.
- **Versie 5 (`werkgebied-rapport-v5`, 8 dec 2026, plan methode-gaten fase 5, 5d, G12).** Elke lezing van een open punt draagt `onderbouwing`: per bron de interpretatiebron (soort, vindplaats, duiding, instantie, onherroepelijk) met de letterlijke `passage` en `door` (`lex` of `jurist`); het punt zelf draagt `onderbouwing` voor een bron die niet over één lezing gaat. Hoofdstuk *Open punten* noemt ze per lezing. Additief; het v4-schemabestand blijft staan.
- **Kenmerk en inhoudscode.** Het kenmerk `WG-<id[:8]>-r<revisie>` zegt welk werkgebied en welke revisie het is. Maar de revisie verandert niet als annotaties, begrippen of graafgegevens veranderen. `document.inhoud_hash` is daarom de identiteit van de inhoud: SHA-256 over het document zonder `stand` en zonder de hash zelf, als JSON met gesorteerde sleutels (`werkgebied_rapport.inhoud_hash`). Gelijke inhoud geeft dezelfde code, ongeacht moment of exporteur; dus is achteraf exact vast te stellen welke analyseversie beoordeeld of gedeeld is. De code staat kort (12 tekens) op het titelblad en in de voetregel, en volledig in het colofon en de JSON.
- **Een documentstatus wordt niet verzonnen.** Het titelblad en het colofon noemen de status van het werkgebied en "concept" volgt uit een code. Het woord "definitief" staat er niet, want daarover beslist geen code.
- **Indeling.** Vooraan staan het titelblad, het colofon, de inhoud, de samenvatting, een leeswijzer, het werkgebied, de deelvragen, de analyse per bepaling en een begrippenlijst. Bijlagen met letters bevatten de naslag: de begripskaarten, het bronnenregister, de contextbepalingen, de samenhang, wat niet is meegenomen en de verantwoording. Annotatie en wettekst blijven bij elkaar. Alleen de contextbepalingen zonder markering gaan naar een bijlage.
- **Graafgegevens komen via de api in het document** (`api/app/bepaling_graaf.py`), net als de toestanden: de regeling (WTI-soort, verantwoordelijke, toestand), de opbouw van elke bepaling en de verwijzingen vanuit het dossier (alleen uitgaand; inkomende verwijzingen uit de hele graaf zijn ruis). Dat gebeurt best-effort met het signaal `graaf_onvolledig`, alleen met strikt gelezen IRI's in de query, en altijd met een expliciete sortering.
- **Eén graaflezing voor rapport en werkplek; dit ADR is de eigenaar.** `bepaling_graaf` leest de graaf voor het rapport én voor het paneel naast het gesprek (ADR-008, *Detail bij een antwoord*). De bouwstenen `Structuurdeel`, `Verwijzing` (met `in_graaf` en `in_dossier`) en `RegelingInfo` staan in `api/app/bepaling_graaf_contract.py`; het rapportcontract importeert ze. Er is geen gedeeld blokkenmodel: alleen de graaflezing is gedeeld. `structuur_voor(iris)` geeft voor losse bepalingen de delen erboven (het rapport leidt ze zelf uit de bronboom af). De tellingen van wat ernaar verwijst en waarvoor ze grondslag of bevoegdheid is, komen alleen met `met_inkomend=True`; het paneel vraagt ze, het rapport nooit. Een wijziging aan deze lezer of dit contract raakt beide, en hoort hier vastgelegd.
- **Een begrensde lijst is nooit een totaal.** Elke rijenquery draagt een expliciete grens: de verwijzingenquery vraagt per blok `MAX_VERWIJZINGSRIJEN + 1` rijen. Komt die extra rij, dan is het resultaat `volledig: false` (het signaal `graaf_onvolledig`), `Wettekst.verwijzingen_volledig` onwaar, en zegt de bijlage Samenhang dat de lijst onvolledig is en de aantallen een ondergrens ("minstens"). Een aantal komt uit een telquery, nooit uit het aantal begrensde rijen.
- **Toegankelijkheid.** Reportlab (open source) maakt geen tagged PDF, dus volledige PDF/UA-1 is met deze renderer niet haalbaar. Het rapport doet wat wél kan: `/Lang nl-NL`, de titel in het venster, metadata, bladwijzers, ingesloten letters, één kolom en contrast volgens WCAG AA. Kleur is nooit de enige drager. Een overstap naar een renderer met tags (WeasyPrint of ReportLab PLUS) vraagt een eigen ADR. De laag `(stijl, tekst)` houdt die overstap beperkt.
- **Markeringen staan in de wettekst.** Een bepaling draagt `spans` (start, eind, nr, klasse; offsets in codepoints, alleen ankers die nog letterlijk op hun plek staan). De tekstlaag zet ze als eigen regel `Spans` (JSON) vlak vóór het citaat, zodat elke regel `(stijl, tekst)` blijft. De PDF kleurt het fragment in de klassekleur, onderstreept waar markeringen overlappen en zet het nummer erachter. Markdown maakt het vet met ⁽ⁿ⁾. Zonder die tekens staat de wettekst er letterlijk. De lijst onder de bepaling herhaalt het citaat dan niet.

## Aanvulling (nov 2026): relaties en regelskelet

**Status:** aangenomen, 8 nov 2026. Hoort bij [ADR-011](adr-011-relaties-tussen-markeringen.md), *Gevolgen* (exports dragen de relaties).

- **Relaties bij de bepaling.** `Bepaling.relaties` draagt de relaties tussen markeringen (`Markeringsrelatie`: `code` uit de catalogus, leesvorm, `van` en `naar` als `RelatieEind`, volgorde, lifecycle, `veranderd`, toelichting). Elke relatie staat één keer, bij de bepaling van de drager (de kant die de catalogus aanwijst); staat die niet in het rapport, dan bij die van de andere kant. Een eindpunt in dezelfde bepaling draagt het nummer van de markering, een eindpunt elders zijn vindplaats. De tekstlaag zet ze na de markeringen als lijst *Relaties*, nooit als tabel.
- **Regelskelet.** Een markering van klasse Afleidingsregel draagt `regelskelet`: uitvoer, invoer op `volgorde`, operatoren met hun operanden op volgorde, voorwaarden, de parameters onder invoer en operanden met hun waarde, tijd, uitzonderingen (`uitzondering_op`, beide richtingen) en toepassing. Ontbreekt een onderdeel, dan zegt het blok dat ("Geen uitvoer vastgelegd."); meer dan één uitvoer is een waarschuwing, geen weigering. Het skelet is de grondstof voor activiteit 3b; het rapport stelt geen regel op.
- **Alleen wat vastgelegd en niet afgewezen is.** Een afgewezen relatie staat niet bij de bepalingen en niet in het regelskelet. *Herzien 8 nov 2026 (e2e WA TRM H1):* ze staat wel in de bijlage *Afgewezen relaties*, met haar reden (`Wettekst.afgewezen_relaties`), net als afgewezen markeringen: de lezer moet kunnen zien wat een jurist verwierp. En een relatie heet pas "beoordeeld: akkoord" als haar eindpunten beoordeeld zijn; anders "vastgelegd; een eindpunt is nog een voorstel van Lex". De relaties komen uit dezelfde stand als de markeringen (`annotatie_v2_relaties.bij_elementen`, met de operanden en waarden van een operator of parameter die eraan hangt). Het schema blijft `werkgebied-rapport-v2`: de velden zijn toegevoegd met een standaardwaarde, en het schemabestand is opnieuw gemaakt.


## Aanvulling: standaard alleen wat beoordeeld is (8 nov 2026)

De e2e van WA TRM H1 op acceptatie gaf een rapport van 153 kB, omdat alle onbeoordeelde voorstellen van Lex erin stonden
uitgeschreven. Een overdrachtsdossier draagt het oordeel van de jurist, niet de werkvoorraad. Daarom heeft de export één
keuze, `inhoud`:

- `beoordeeld` (standaard van de route): in de analyse per bepaling staan alleen markeringen waarover een jurist besliste
  (`BEOORDEELD`, ook een eigen markering) en geen relatievoorstellen van de keten. De kerncijfers tellen alles, en een zin
  noemt hoeveel voorstellen er niet in staan (`Wettekst.weggelaten_voorstellen`). Een relatie die de jurist legde blijft
  staan, ook als haar eindpunten nog voorstellen zijn, met dat label.
- `alles`: ook de voorstellen, zoals voorheen.

`Document.inhoud` legt de keuze vast, zodat de JSON zegt wat hij weglaat; het telt mee in `inhoud_hash`. De werkplek toont
het als vinkje *Met de voorstellen van Lex* in het exportmenu.


## Aanvulling: diagrammen van deelactiviteit 2c (19 nov 2026)

**Status:** aangenomen, 19 nov 2026 (plan goedgekeurd door de gebruiker). Bron: Handleiding §3.4 deelactiviteit c (de figuur
bij de zorgtoeslag) en Leidraad, analyseresultaat 10.

- **Eén model, drie tekenaars.** `api/app/diagram.py` bouwt het diagram rond één centrale markering (rechtsbetrekking,
  rechtsfeit, afleidingsregel, voorwaarde) uit de relaties van ADR-011, kiest de wortels en rekent een vaste layout uit:
  de centrale formulering in het midden, partijen links, het voorwerp rechts, voorwaarden erboven, de rest eronder. Geen
  layoutmotor: dezelfde stand geeft hetzelfde plaatje. `api/app/diagram_teken.py` maakt er een reportlab-tekening (PDF),
  SVG en Mermaid (Markdown) van.
- **In het contract.** `Bepaling.diagrammen` (een lijst, standaard leeg): het schema blijft `werkgebied-rapport-v2`, net als
  bij de relaties. Eén diagram per wortel over het hele rapport, bij de bepaling van de centrale markering: een voorwaarde
  of operator hoort in het diagram van haar drager en krijgt geen eigen. `ontbreekt` noemt wat de methode bij de klasse
  verwacht en niet als relatie is vastgelegd (rechthebbende, plichthebbende, voorwerp; wie het rechtsfeit verricht en wat
  het creëert, wijzigt of beëindigt; uitvoer en invoer).
- **De buurt is die van de werkplek**: twee relaties ver, in beide richtingen, afgewezen telt niet (`diagramBuurt`); gedeelde
  vectoren in `frontend/lib/graaf/diagram.vectoren.json`.
- **Brongetrouw.** Een knoop toont het letterlijke fragment, bij een lang fragment begin en eind met een weglatingsteken,
  nooit een parafrase. Een knoop in een andere bepaling draagt die vindplaats in plaats van een nummer.
- **Met begrippen** (Handleiding: het diagram mag met de begrippen zodra elke formulering er een heeft): bijlage
  *Begrippendiagrammen* toont hetzelfde diagram met de namen van de geaccordeerde begrippen, alleen als elke formulering
  die een begrip verwacht er een heeft; de rest staat eronder met wat ontbreekt. Een voorwaarde houdt haar tekst.
- **De lijst blijft leidend.** Het diagram is aanvullend (skill `relaties.md`); de lijst *Relaties* staat erboven.
- **Hergebruik.** `GET /v1/annotatie/diagram?element_id=&vorm=json|svg` levert hetzelfde diagram voor de werkplek, een
  artefact of Lex. Markdown krijgt een Mermaid-blok, geen SVG-bestand: het rapport blijft één `.md`.

## Aanvulling: eigen documenten (3 dec 2026)

Besluit F3 van [`plan-documenten-fase5.md`](plan-documenten-fase5.md) (ADR-019, stap 5e): een eigen document dat in het
werkgebied gedeeld is, is citeerbaar in het rapport, als eigen bijlage *Eigen documenten* achter de vaste bijlagen
(alleen met de proefvlag `documenten`; zonder staat de bijlage er niet en houden de andere hun letter). Per document de
bestandsnaam, de `sha256`, de uploaddatum en wie het deelde; per citaat de vindplaats `doc:<id>:p<n>` en de tekst. Een
citaat komt uit een antwoord van Lex in een gesprek in het werkgebied en staat er alleen als het letterlijk op die pagina
staat. Een document staat nooit tussen de wettekst. Na verwijderen toont de bijlage de grafsteen ("Bron verwijderd op …").
Contract: `GedeeldDocument`, `DocumentCitaat` en `Rapport.eigen_documenten` (het schema in `app/schemas/`).
