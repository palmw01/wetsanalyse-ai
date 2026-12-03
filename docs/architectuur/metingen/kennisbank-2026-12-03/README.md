# De kennisbank met Lex (ADR-019 fase 5, 5f)

Soort: *meting* · 3 december 2026 · plan [`plan-documenten-fase5.md`](../../plan-documenten-fase5.md) §5f

## Wat

Een lichte meting (ADR-010, licht regime: één beurt per vraag), na de uitrol van bundel #2077 (`2802c295`) op acceptatie.
Daarin zaten de kennisbank in de api (#2073), de scope in de documenttools van Lex (#2074) en de werkplek (#2075).

**De opzet**
- Als beheerder kwamen er vier fictieve stukken in de kennisbank, Markdown en gemarkeerd als TESTDOCUMENT:
  - een werkinstructie over uitstel, versie 2026-1, en daarna versie 2026-2 via het formulier *Nieuwe versie…*;
  - een beleidsnotitie over kwijtschelding met `geldig_tot` 31 december 2025;
  - een oude werkinstructie over derdenbeslag, ingetrokken via *Intrekken…*.
- Daarna vier vragen, elk in een eigen gesprek "acc-test-kennisbank-5f ·".
- Model `claude-sonnet-4-6`. Ruw: [`lex-controle.json`](lex-controle.json).

## Uitkomst

**K1: wat zegt de werkinstructie over uitstel?**
- Tools: `zoek_in_document` met `scope: kennisbank` in de eerste ronde, en geen andere.
- Bron: het citaat uit **versie 2026-2** ("achttien maanden"), niet de ingetrokken 2026-1. Het label is "Werkinstructie
  uitstel van betaling (versie 2026-2), blok 4" met `kennisbank: true`.
- Grounding: gegrond. Rondes: 2. Tokens: 74.700.

**K2: klopt de werkinstructie met art. 25 IW?**
- Tools: `get_artikel`, dan `zoek_in_document` met `scope: kennisbank`, dan `lees_document`.
- Bron: art. 25 lid 1; de werkinstructie staat niet in de bronnenlijst (zie bevinding 3).
- Grounding: gegrond. Rondes: 3. Tokens: 111.787.

**K3: welk beleid geldt voor kwijtschelding bij kleine ondernemers?**
- Tools: `zoek_in_document` met `scope: kennisbank`, dan `lees_document`.
- Bron: de beleidsnotitie, versie 1.0, met `kennisbank: true`.
- Grounding: gegrond. Rondes: 4. Tokens: 151.326.

**K4: wat regelt art. 9 IW? (controle)**
- Tools: `get_artikel` en `get_lid`; geen zoekactie in de kennisbank.
- Bron: art. 9, de leden 1–12.
- Grounding: gegrond. Rondes: 3. Tokens: 108.069.

Samen 445.882 tokens: het verschil in de verbruiksteller, met cache-lezen meegeteld. Dat is gelijk aan de som van de
`meting`-events.

## Wat het zegt

- **Lex vindt de kennisbank, en alleen wat geldt.** Bij een vraag over "onze werkinstructie" of "ons beleid" zoekt hij in
  de eerste ronde met `scope: kennisbank` (K1, K2, K3). De ingetrokken versie 2026-1 en de ingetrokken beslaginstructie
  kwamen in geen enkel resultaat voor. Bij een vraag over de wet zoekt hij er niet (K4). De regel in de context ("N
  geldende stukken") stuurt dus zonder dat de titels erin staan.
- **De normhiërarchie werkt** (K2). Lex zegt dat de werkinstructie verder gaat dan de wet, en citeert art. 25 lid 1
  letterlijk: de dwanginvordering wordt geschorst *gedurende het uitstel*, dus na de beschikking, niet bij een verzoek.
  Hij noemt titel en versie van de werkinstructie, en zet onder twijfel dat het beleid een interne werknorm kan zijn.
  De wet wint.
- **Een stuk dat niet meer geldt, wordt geen waarheid** (K3). Lex zegt dat de beleidsnotitie "niet meer geldig" is en
  dat de inhoud niet als geldend beleid kan worden gebruikt. Hij biedt aan de wet op te zoeken. Hij herhaalt de inhoud
  van het verlopen stuk niet. Dat is voorzichtiger dan nodig (de jurist mocht weten wat er stond), maar niet fout.
- **De groep in de bronnen klopt** (K1, in de werkplek). Onder het antwoord staat de groep *Beleid en handleidingen
  (geen wettekst)* met "Werkinstructie uitstel van betaling (versie 2026-2), blok 4". Een klik opent het documentvenster
  op blok 4, met de passage gemarkeerd.
- **De werkplek** werkt van begin tot eind:
  - *Beheer › Kennisbank*: de lijst toont soort, versie, datum, geldigheid en wie uploadde;
  - *Nieuwe versie…* trok 2026-1 in met de reden "nieuwe versie" en verwijst naar 2026-2;
  - *Intrekken…* met een reden toont wanneer, door wie en waarom;
  - de beleidsnotitie heeft het label *Niet meer geldig*;
  - de tab *Kennisbank* voor iedereen toont alleen de twee geldende stukken.
- **Kosten**: 75k–151k per beurt, in de lijn van de documentmeting van 5b (76k–410k). Er is geen nulpunt met dezelfde
  code zonder kennisbank. De regel in de context is ±250 tekens, en de toolschema's werden ±1,2k tekens langer.

## Bevindingen

1. **Het documentvenster noemt een stuk uit de kennisbank "Eigen document · geen wettekst"** (K1). Het hoort te zeggen
   dat het uit de kennisbank komt, met de versie.
2. **Een stuk zonder pagina's (Markdown) heet "8 pagina's"** in *Beheer › Kennisbank* en *Kennisbank*. Het zijn
   blokken; *Mijn documenten* zegt dat wel goed.
3. **K2: de werkinstructie staat niet in de bronnenlijst.** Het antwoord noemt haar met titel en versie, maar zonder
   `doc:`-vindplaats. Het duidingssjabloon citeert alleen wettekst, en `curate_sources` houdt een documentpagina alleen
   als het antwoord haar vindplaats noemt. Een gemengd antwoord laat zo niet zien dat het document gelezen is.
4. **K3: vier rondes voor twee tools.** Er staan geen weigeringen in de events. Te bekijken als het vaker gebeurt.

Bevindingen 1 en 2 zijn klein en horen in de frontend. Bevinding 3 vraagt een keuze: het document in de bronnenlijst
zetten als het antwoord het bij titel noemt, of het sjabloon een documentblok geven.
