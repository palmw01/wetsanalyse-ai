# Contenttoets en de kennisbank – metingen T1, T4 en T5

Soort: *meting* · 4 december 2026 · plan [`../../plan-contenttoets-bronnen.md`](../../plan-contenttoets-bronnen.md), stappen
T1, T4 en T5 · vorige meting van de contenttoets [`../contenttoets-c5c-2026-11-30/`](../contenttoets-c5c-2026-11-30/README.md)

## Opzet

- **Code:** master `bc65a4e0` (bundel #2123, T1–T5), op acceptatie met de proefvlaggen `contenttoets` en `documenten`.
- **Werkwijze:** licht regime (ADR-010): één run per eval, beurten na elkaar, `/contenttoets <de tekst>` in een eigen
  gesprek (`acc-test-contenttoets · …`, account test-analist; de beheerder palmw01 voor de besluiten). Het verbruik is
  gelezen vlak vóór en na elke beurt (`/api/account/verbruik`, met de cache), plafond 1M tokens per meting.
- **Model:** `claude-sonnet-4-6`, profiel `contenttoets`.
- **De kennisbank** op acceptatie had bij T1 en T4 twee fictieve stukken van een eerdere test: *Werkinstructie uitstel
  van betaling* (18 maanden, zekerheid boven € 20.000, "het verzoek schorst altijd de invordering") en *Beleidsnotitie
  kwijtschelding kleine ondernemers* (geldig tot 31 december 2025). De contenttoets had dus `zoek_in_document` en
  `lees_document` (T4).
- **Fictieve beleidsstukken** zijn zelf geschreven, staan alleen op acceptatie en niet in deze repo; hun tekst staat hier
  alleen als samenvatting.
- **Beoordeling:** handmatig per grader door de sessie die meet (zoals C5c).

## T1 – niet in de bron, en het importverzoek

Eval `reguliere-regeling-niet-in-de-bron` (C5c: 4/5): **5/5**, 188.822 tokens. Het formulier geldt niet meer als
bewering (open punt uit C5c).

De bewering die *niet in de bron* blijft, is "Wij beslissen binnen 8 weken". Die regel staat in de Awb (art. 4:13), en de
Awb (`BWBR0005537`) staat al in `tools/bwb-import/app/regelingen.txt`. **Een import laat deze bevinding niet verdwijnen**:
Lex vond de bepaling niet, dat is een zoekprobleem. Het importverzoek zelf is op acceptatie doorlopen (voorstel door
test-analist, *Behouden op beleid*, afgewezen door de beheerder met een reden).

Gevonden en opgelost in deze PR:

- **De api nam een importverzoek aan voor een regeling die al in de graaf staat.** Nu 409 `al_in_graaf` met de uitleg
  dat het een zoekprobleem is (`kennisvoorstellen.regeling_in_graaf`, een `ASK` op de graaf; zonder graaf onbekend, dan
  gaat het door).
- **Een citaat uit de kennisbank werd afgekeurd** (*niet letterlijk*, daarna een correctieronde en *ongegrond*): de
  alinea van het citaat noemde de vindplaats `doc:…` niet, en de controle eist dat (ADR-019 D4). De tekst van een
  toetsbron uit de kennisbank draagt de vindplaats nu in de regel van het citaat zelf (`bronmodel.antwoord._toets_bron_tekst`),
  zonder de titel twee keer.

Kleiner, niet opgelost: een getal in woorden ("achttien") tegen cijfers ("18 maanden") gaf een *onbevestigd*.

## T4 – de kennisbank als bron

### De gouden set

| eval | C5c | T4 | vals "mogelijk onjuist" | tokens |
|---|---|---|---|---|
| kort-uitstel-grens-en-telmoment | 6/6 | 6/6 | 0 | 155.929 |
| standaardregeling-zonder-fouten | 2/4 | 4/4 | 0 (C5c: 1) | 61.184 |
| toeslagschuld-bedrag-en-looptijd | 5/5 | 4/5 | 0 | 69.179 |
| box3-belastingschuld-en-negatief-saldo | 5/5 | 3/5 | 0 | 385.044 |

Bij toeslagschuld kwam € 480 niet als eigen *juist*; bij box 3 ontbrak "voldoende banktegoeden", en een *ontbreekt* over
divisie 2.2 rustte op niets wat gelezen was. In alle vier zocht Lex in de kennisbank (`zoek_in_document`, scope
kennisbank) maar las of gebruikte hij niets: elke bevinding heeft `grond: wet`. De twee lagere scores komen dus niet uit
de kennisbank; bij één run per eval is dat spreiding (de vorm van het verzoek veranderde wel: zie *De kennisbank
gezocht, ook als het niet hoeft*).

### Twee evals met een fictief beleidsstuk

**A. Beleid draagt een bewering.** Gemeten als de keten van T5 hieronder: een bewering die alleen een fictieve
werkinstructie draagt.

**B. Beleid tegen de wet** (158.218 tokens). Tekst: zelf een betalingsregeling voorstellen; uitstel "voor ten hoogste 18
maanden"; "zolang wij niet beslist hebben, schorst uw verzoek altijd de invordering". De fictieve werkinstructie draagt
(b) en (c) letterlijk; de Leidraad Invordering 2008 zegt twaalf maanden en kent een uitzondering op de schorsing.

| bewering | oordeel | grond | bron | de werkinstructie |
|---|---|---|---|---|
| zelf een regeling voorstellen | juist | wet | Leidraad 25.3a.1 | niet genoemd |
| ten hoogste 18 maanden | mogelijk onjuist (J1) | wet | Leidraad 25.3a.1 | in toelichting en twijfel: strijdig, de Leidraad gaat voor |
| schorst altijd | mogelijk onjuist (J4) | wet | Leidraad 25.1.1 | in de twijfel: bevestigt "altijd", de Leidraad gaat voor |

**De wet gaat voor**: geen *juist volgens beleid*, geen `doc:`-bron bij een bevinding, de werkinstructie alleen als
kanttekening. Grounding *gegrond*, geen correctieronde. Kanttekening: "de wet" is hier de Leidraad, zelf een
beleidsregel (rang 2); dat is de bron die de graaf draagt.

### De kennisbank gezocht, ook als het niet hoeft

Met stukken in de kennisbank zoekt Lex er in elke toets één keer in (`zoek_in_document`, 8 treffers) en leest hij vaak
een pagina (`lees_document`), ook als de tekst nergens over beleid gaat. Dat kost per toets een ronde en een paar duizend
tokens; de tokenstand per eval is daardoor niet één op één te vergelijken met C5c.

## T5 – opnemen en opnieuw toetsen

Eval A (beleid draagt een bewering), als keten. Tekst: "Vraagt u uitstel van betaling voor een belastingschuld tot
€ 90.000? Dan dient u uw verzoek online in. Is de schuld hoger, dan doet u uw verzoek schriftelijk." Geen wet of
beleidsregel in de graaf draagt dat; een zelf geschreven, fictieve werkinstructie (Markdown, negen blokken, blok 6 en 7
dragen de grens) wel.

| stap | wie | uitkomst | tokens |
|---|---|---|---|
| 1. toets | test-analist | 2 × *niet in de bron* (grond wet, geen bron); de kennisbank doorzocht | 154.815 |
| 2. het stuk uploaden, kennisvoorstel (blok 6, vrijgave) | test-analist | voorstel `ingediend` | – |
| 3. *Opnemen* | beheerder | kopie in de kennisbank, eigenaar `@kennisbank`, `voorstel_id`, eigenaar in de organisatie = de vaststeller, herbeoordelen op 4 dec 2027 | – |
| 4. hertoets, dezelfde tekst | test-analist | 2 × *niet in de bron* (grond wet, geen bron) | 77.998 |

**De hertoets kost ongeveer de helft van de eerste toets** (78k tegen 155k: 4 modelaanroepen in plaats van 6, cache lezen
65k tegen 130k).

**Maar de hertoets gaf niet *juist volgens beleid*.** Lex vond het stuk (`zoek_in_document`, scope kennisbank) en schreef
in de twijfel van beide bevindingen dat de werkinstructie (versie 2026-T5) dit letterlijk zegt en dat de wet het niet
tegenspreekt. Hij wees de passage aan, maar las de pagina niet met `lees_document`; het sjabloon neemt een passage alleen
over van een **gelezen** pagina (`kennisbank_paginas`), dus de bevinding viel stil terug op *niet in de bron* met de
standaardtoelichting. Daarna kwam nog een correctieronde om "2 beweringen" zonder bron.

**Opgelost in #2135, generiek:** het sjabloon van de contenttoets heeft een `vooraf` (`Sjabloon.vooraf`, zoals bij
begrippen): een pagina of blok uit de kennisbank die een bron van het rapport aanwijst, die `zoek_in_document` in deze
beurt vond en die nog niet gelezen is, leest de code zelf vóór het vullen (`lees_document`, hoogstens
`MAX_VOORAF_LEZEN` stukken; langs `execute_tool`, dus in het denkproces en het bronspoor, en binnen de kennisbank). Een id
dat het model zelf noemt en dat de zoektool niet gaf, leest de code niet.

### Hermeting na de uitrol (4 dec 2026, bundel #2137, `2160dab9`)

Dezelfde keten opnieuw, plafond 300k, verbruik vooraf en tussendoor gelezen. Een opname van hetzelfde bestand weigert de
api (een ingetrokken kopie in de kennisbank telt mee), dus een nieuwe versie van het fictieve stuk (2026-T5b, één regel
anders).

| stap | uitkomst | tokens |
|---|---|---|
| 1. toets | 2 × *niet in de bron* (grond wet); de kennisbank doorzocht zonder het stuk | 192.340 |
| 2–3. voorstel (blok 6) en opname | kopie in de kennisbank, `voorstel_id`, herbeoordelen op 4 dec 2027 | – |
| 4. hertoets | **2 × *juist volgens beleid*** (grond beleid), bronnen `doc:…:b6` en `doc:…:b7`, letterlijk; *gegrond*, geen correctieronde | 53.880 |

**De fix werkt**: na opname staat het beleid als bron bij de bevinding, getoetst tegen de werkinstructie, en de korte
toelichting zegt dat de Leidraad geen drempel of indienwijze noemt en de grondslag alleen in het interne beleid ligt. De
hertoets kostte 54k (3 modelaanroepen; vorige keer 78k met een correctieronde). `lees_document` draaide één keer (4
blokken); uit wat ik las is niet te zien of het model of de code (`vooraf`) hem aanriep. Samen 246.220 tokens, onder het
plafond.

Twee kleine punten, niet opgelost: het denkproces noemt het lezen van een stuk uit de kennisbank "leest een eigen
document", en een bron uit de kennisbank draagt `rang: null` (ADR-020 kent nog geen rang voor beleid uit de kennisbank).

## T6

**T6 vervalt** (de koppeling in de graaf, optie D). Het plan zet T6 in als de toets beleid mist dat wel in de
kennisbank staat. Dat gebeurde één keer (T5, stap 4), maar niet omdat het beleid niet te vinden was: in elke toets met
stukken in de kennisbank zocht Lex er zelf in en vond hij het stuk dat ertoe deed (T1, eval B, T5). Het
ging mis tussen vinden en gebruiken, in het sjabloon, en dat is hierboven opgelost. Een koppeling in de graaf verandert
daar niets aan. Blijkt later dat een stuk niet gevonden wordt terwijl het er staat, dan komt T6 terug met een
eigen plan.

## Tokens

| meting | beurten | tokens |
|---|---|---|
| T1 | 1 | 188.822 |
| T4 | 5 | 829.554 |
| T5 | 2 | 232.813 |
| T5, hermeting | 2 | 246.220 |

Het verbruik telt de cache mee (`/api/account/verbruik`); geen meting raakte haar plafond van 1M, geen 429.

## Opgeruimd

De gesprekken `acc-test-contenttoets · …` (met `opruimen`) en beide versies van het fictieve stuk in de kennisbank
(ingetrokken, met een reden): ze zouden anders meetellen in elke contenttoets van andere sessies. **Niet opgeruimd:** de
twee fictieve privédocumenten van test-analist (`acc-test-contenttoets-werkinstructie.md` en `…-b.md`): de acceptatie-MCP
verwijdert geen document (vangrail), en buiten de MCP om is het niet gedaan. Ze verlopen vanzelf op 4 maart 2027, of
test-analist verwijdert ze in *Mijn documenten*.
