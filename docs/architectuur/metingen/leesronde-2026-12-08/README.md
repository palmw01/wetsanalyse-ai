# De leesronde van Lex: lichte meting (fase 5e, G12)

Soort: *meting* · 8 december 2026 · code `1a42358e` (bundel #2224, met 5c), op acceptatie

Plan: [`plan-methode-gaten-fase5.md`](../../plan-methode-gaten-fase5.md) §6. Wat er gemeten moest worden:

- zijn de bronnen terecht;
- is elke passage letterlijk;
- klopt de toewijzing aan de lezing of het punt;
- wat kost het, als delta van het verbruik, met een plafond van 600k.

## Opzet

De brief vroeg om drie open punten van Termijnen met een toets aan wetsgeschiedenis of rechtspraak. Termijnen heeft er
maar één: **K1**, over art. 72 Mijnbouwwet, met twee open toetsen (de memorie van toelichting en de rechtspraak). De
andere achttien punten hebben geen toets, of alleen een toets aan beleid of wettekst, en die bronsoorten leest de
leesronde niet. Daarom is één punt gemeten, met twee subagents. Bij de andere punten is geen toets toegevoegd: het
werkgebied is de referentieset van 4c.

Twee beurten in één gesprek, zoals de werkplek ze stuurt:

1. de actie `lezingen_onderbouwen` met het open punt als onderwerp (*Onderbouw de lezingen*);
2. de klik *Start de subagents* op de kaart `sa_start`.

Het verbruik is direct voor en na de tweede beurt gelezen. De meting van 5c liep op hetzelfde account. Elk kind meet
daarom ook zelf zijn verbruik (`contextopbouw` van het deelgesprek). Alle gegevens staan in [`meting.json`](meting.json).

## Uitkomst

| | |
|---|---|
| Plan | uit code, 0 modelrondes, 0 tokens, 6 s; twee taken (`wetsgeschiedenis_lezen`, `rechtspraak_lezen`) |
| Kaart | schatting ~600k uit de profielgrenzen, plafond ~2,08M (een kwart van wat er deze week nog is) |
| Tokens | kinderen samen 401.202 (10 en 8 modelaanroepen); verbruik +404.889. Onder het plafond van 600k |
| Duur | 138 s voor beide kinderen samen (parallel) |
| Kind wetsgeschiedenis | `niet_gelukt` op de rondegrens; las art. 72, Stb. 2002, 542 en 603 en de MvT (kst-26219-3), citeerde de MvT |
| Kind rechtspraak | `niet_gelukt` op de rondegrens; LiDO koppelt geen uitspraak aan art. 72; las 13 uitspraken bij de Mijnbouwwet als geheel en citeerde er geen |
| Vastgelegd | één `Interpretatiebron` (wetsgeschiedenis, kst-26219-3) **bij het punt**, niet bij een lezing |
| Lex kiest niets | de keuze bleef C en de toetsen bleven open; alleen de revisie ging van 2 naar 3 (de onderbouwing) |

### Zijn de bronnen terecht?

**Deels.** De MvT bij de Mijnbouwwet hoort bij de toets: ze is de memorie van toelichting bij het dossier waaruit
art. 72 komt (26219, Stb. 2002, 542). De subagent zag zelf dat ze art. 72 niet toelicht. Het wetsvoorstel van 1998 had
een eigen regeling voor de betaling en de invordering (art. 80, 81 en 83 van het voorstel). De verwijzing naar de
Invorderingswet 1990 in art. 72 kwam dus waarschijnlijk later in de behandeling. De laatste twee alinea's van de passage (476 en 562)
laten die eigen regeling zien, en dat zegt iets over het punt. De eerste vijf (189–193: rente, uitstel, bestuurlijke
boete) zeggen er niets over. Het stuk dat art. 72 wel toelicht, waarschijnlijk een nota van wijziging in 26219, heeft
de subagent niet gevonden: zijn rondes waren op.

De rechtspraak: terecht dat er niets is vastgelegd. Geen van de dertien gelezen uitspraken gaat over art. 72. Het
filter *gelezen én geciteerd* hield ze buiten de onderbouwing.

### Is de passage letterlijk?

**Per alinea wel, als geheel niet.** [`toets_passage.py`](toets_passage.py) legt de vastgelegde passage naast de XML
van KOOP (630 alinea's):

- de alinea's 189 tot en met 193 staan er heel en letterlijk in;
- daarna volgt alinea 476, heel;
- daarna het begin van alinea 562, afgekapt op `MAX_PASSAGE` met "…".

`subagent.passagetekst` voegt alle passages van het blok `extern` samen met een spatie. Daardoor is één passage drie
plekken uit het stuk, zonder teken waar de sprongen zitten. Een lezer houdt de passage voor één aaneengesloten citaat,
en dat is ze niet. Dit is de belangrijkste bevinding.

### Klopt de toewijzing?

**Het punt is juist, de duiding niet.** De subagent schreef niet in de vorm `<id> lezing <label>` of `<id> geen
lezing`. Zijn bevindingen beginnen met "De memorie van toelichting bij de Mijnbouwwet (kst-26219-3, dossier …". Er
staat dus geen lezing, en de bron hangt terecht aan het punt: de MvT steunt of weerspreekt geen van de drie lezingen.
De duiding neemt de tekst vanaf het id. Daardoor begint ze midden in de zin, met ", dossier 26219, datum 1998-09-29)
bevat een paragraaf 7.8 …", en valt het onderwerp van de zin weg (`leesronde.toewijzing`).

De instantie is leeg, zoals bedoeld: alleen een uitspraak krijgt een instantie, uit `orgaan` van het gelezen stuk. Bij
rechtspraak is er niets vastgelegd, dus de instantie is niet getoetst.

## Bevindingen om op te lossen

1. **De passage plakt niet-aaneengesloten alinea's aan elkaar** (`leesronde.vondsten` via `subagent.passagetekst`).
   Leg per aaneengesloten reeks één bron vast, of laat " … " zien tussen twee alinea's die niet op elkaar volgen.
   Toets met de XML van het stuk, zoals [`toets_passage.py`](toets_passage.py).
2. **De duiding begint midden in een zin** (`leesronde.toewijzing`). Staat het id niet aan het begin van een regel,
   neem dan de hele zin waarin het staat, of de `kern` van het blok.
3. **Het aanbod "Zal ik verder lezen?" valt weg.** Beide kinderen stopten op hun rondegrens met `aanbod: true`.
   `_leesronde_vast` sluit de beurt af met tekst uit code en zet de kaart van `subagent.open_aanbod` er niet onder. De
   jurist hoort niet dat de rondes op waren en kan niet laten doorlezen, terwijl het stuk dat art. 72 toelicht juist
   daar te vinden was.
4. **De subagent volgt de vorm van de toewijzing niet bij `niet_gelukt`.** De regel staat in de opdracht
   (`TOEWIJZING_AANWIJZING`), maar het rapport zonder afronding schrijft vrije tekst. De bron landt dan altijd bij het
   punt. Dat is veilig, maar een lezing wordt zo nooit onderbouwd zolang het kind niet afrondt.
5. **Leestekens op de startkaart** (al van vóór 5e, `subagent.startkaart`, 14 nov 2026). `.replace(",", ".")` op de hele
   zin maakt van de komma's in de zin punten: "~2.079.390 tokens samen. een kwart van wat je deze week nog hebt: …
   meer. en wat loopt maakt af." Alleen het getal hoort te worden omgezet.

## Wat het niet zegt

Eén punt met één run. Of een lezing ooit door een kind wordt onderbouwd, is hier niet gemeten: geen van beide kinderen
rondde af. Beide kinderen stopten op de rondegrens (8 rondes), niet op het tokenplafond van 300k: ze gebruikten 182k en 219k. Een tweede punt met een toets aan
wetsgeschiedenis of rechtspraak is er pas als iemand er een in Termijnen of een ander werkgebied zet.
