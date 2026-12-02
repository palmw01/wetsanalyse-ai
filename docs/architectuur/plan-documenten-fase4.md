# Plan: eigen documenten, fase 4

Soort: *plan* (zie [`../README.md`](../README.md)) · 2 december 2026 · hoort bij [ADR-019](adr-019-documenten-uploaden.md)

Fase 1–3 staan op acceptatie, en twee nametingen zijn gedaan. Afbeeldingen worden gesignaleerd, en het paginabeeld (fase 6)
is al naar voren gehaald. Fase 4 heeft vier delen. Elk deel wordt een eigen PR met een eigen toets; ze komen samen in een
bundel.

## Volgorde

| Stap | Wat | Waarom eerst of later |
|---|---|---|
| **4a** | Opschonen na verwijderen (D8.2) | Een belofte uit de ADR en de melding bij het uploaden. Voorwaarde voor productie. |
| **4b** | Virusscan (K6) | Voorwaarde om de proefvlag breder te zetten. Infra: een eigen container app. |
| **4c** | TXT en MD, daarna DOCX, in blokken (`doc:<id>:b<n>`) | Gevraagde formaten (K10); er verandert een contract (vindplaats, venster). |
| **4d** | Structuurlaag (koppen, tabellen) | Pas na een meting. Tabellen in een afbeelding leest Lex nu al via het paginabeeld. |

## 4a. Opschonen na verwijderen (D8.2)

**Wat er nu na verwijderen blijft staan.** De api wist het bestand, de pagina's, het gebruik en de chunks, en laat een
grafsteen achter. De tekst van het document staat dan nog op vier andere plekken, steeds in de gesprekken waarin Lex het
document las:

1. de checkpoints van LangGraph (graph-qa, `AsyncPostgresSaver`): de toolresultaten in `messages`, met kop
   `[document <id> · p. <n>]`, in elke versie van de thread, niet alleen de laatste;
2. het bronregister in de state (`State.bronregister`), dat over beurten heen toolresultaten bewaart;
3. de events van de runs (`agent_run_events`): het `tool_execution`-event en de bronnen met `start`/`eind`;
4. de bewaarde berichten in de api (`berichten`): de bronnen met `doc:<id>:p<n>` en de antwoordtekst zelf, met de
   citaten.

**Welke gesprekken.** Niet alleen de gesprekken waaraan het document nu hangt. Ook een gesprek waarvan het eerder
losgemaakt is, kan de tekst dragen. De audit kent elk `gekoppeld` met het gesprek-id: dat is de lijst.

**Ontwerp.**

- **api, in de transactie van het verwijderen**:
  - de bronnen `doc:<id>…` in de berichten worden een grafsteen (`brontype: document`, `verwijderd_op`, zonder `start`,
    `eind` of passage);
  - de citaten in de antwoordtekst gaan eruit (K8, zie *Besluit 1*);
  - een opschoonopdracht per gesprek in een outbox-tabel.
- **api, na de commit**: de outbox gaat naar graph-qa (`POST /v1/documenten/{id}/opschonen` met de gesprek-id's), met
  herhaling tot het lukt. Dezelfde vorm als de projectie naar de graaf: direct na de commit, plus een lus als vangnet.
- **graph-qa, per gesprek (thread)**:
  - de laatste checkpoint laden en in `messages` elk toolresultaat met de kop `[document <id>` vervangen door
    `[document verwijderd]`; de verwijzing naar een paginabeeld ook;
  - de items van dat document uit het bronregister halen;
  - een nieuwe checkpoint schrijven en **alle oudere checkpoints van die thread wissen**: LangGraph bewaart elke versie,
    en `adelete_thread` wist alles, ook het gesprek zelf.
  - in `agent_run_events` de payloads van de runs van die gesprekken die het document noemen, vervangen.
- **audit**: `opgeschoond` met het aantal gesprekken, berichten en events, zonder inhoud.

**Klaar als:** een test die een gesprek met een gelezen document opbouwt, het document verwijdert, en daarna in de
checkpointtabellen, het bronregister, `agent_run_events` en `berichten` geen `[document <id>` en geen tekst van het
document meer vindt. Ook de herhaling na een storing van graph-qa is getest. Daarna een nameting op acceptatie.

**Grens (staat al in D8):** de back-up van Postgres (7 dagen) en de prompt-cache van de leverancier (hoogstens een uur).

## 4b. Virusscan (K6)

- ClamAV als interne container app (`external: false`), met `clamd` en een dagelijkse update van de definities.
- De api scant na `ontvangen` en vóór de extractie, en is *fail-closed*: is de scanner niet bereikbaar, dan is de status
  `geweigerd` (`virusscan: niet_bereikbaar`). Het veld `virusscan` bestaat al (`overgeslagen`).
- Een parameter `virusscan` in `main.bicep`, met een poortguard zoals de andere proefvlaggen. Uitrollen kan alleen met
  `azure-infra` (wat-if, dan deploy); dat doe ik niet zonder akkoord.
- Klaar als: de EICAR-testtekst wordt geweigerd, en een scanner die er niet is, laat niets door (api-tests met een nep-clamd).

## 4c. TXT, MD en DOCX

- Een document zonder pagina's krijgt **blokken**: een alinea of kop is één blok, met de vindplaats `doc:<id>:b<n>`. De
  vectoren van `bronmodel` weigeren die vorm nu nog (`…:b4` → geen id); 4c zet hem aan, in `bronmodel` en de werkplek
  tegelijk.
- TXT en MD lezen in het eigen proces, zonder nieuwe afhankelijkheid. Bij DOCX gaat het om de afweging in *Besluit 3*.
- Wat verandert: de extractie, de chunks, de vindplaats en de controle per blok, het documentvenster (tekst in plaats van
  pdf.js) en de toets bij het uploaden (type op inhoud).
- Klaar als: een citaat uit een blok is gegrond en krijgt een plek, en de zipbom- en XXE-tests voor DOCX (fase 4 in de
  ADR) slagen.

## 4d. Structuurlaag

Docling in een eigen job, voor koppen, tabellen en een inhoudsopgave in `lijst_documenten`. Het image is zwaar (modellen
van honderden MB), en het paginabeeld dekt de tabellen in een afbeelding al. Voorstel: pas bouwen als een meting op echte
documenten laat zien dat de tekstlaag tabellen of koppen verkeerd weergeeft.

## Besluiten die nodig zijn

1. **Citaten in bewaarde antwoorden** (K8). Twee mogelijkheden:
   - alleen de citaten en de vindplaatsen uit het document vervangen door *"[passage uit een verwijderd document]"*;
   - de hele alinea die over het document gaat vervangen (dezelfde regel als de controle, `alineas_met_document`).

   Mijn voorstel: de hele alinea. Een parafrase rond een citaat draagt de inhoud ook.
2. **Volgorde**: 4a, dan 4b, dan 4c; 4d pas na een meting.
3. **DOCX**: met `python-docx` (licht, geen modellen), of meteen via Docling? Mijn voorstel: `python-docx` in het eigen
   proces, met de zipbom- en XXE-grenzen. Docling pas met 4d.
