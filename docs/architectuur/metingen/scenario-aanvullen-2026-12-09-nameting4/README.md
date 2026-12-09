# Vierde nameting: Lex vult het scenario aan (fase 5c), na fixronde 4

9 december 2026, acceptatie, commit `c027b48b` (#2245: een voorstel met een relatie vanuit het rechtsfeit van de stap is
sterk). De publish van graph-qa op die commit was geslaagd vóór de run (08:16 UTC). Licht regime: één run, met dezelfde
opzet als [de derde nameting](../scenario-aanvullen-2026-12-09-nameting3/README.md) in een vers werkgebied
(`acc-test-2026-12-09-scenario-aanvullen-nameting4`), plus één relatie.

## Opzet

Via de BFF, zoals `opzet.mjs` van 8 dec:

- vier bronselecties uit de Invorderingswet 1990 (art. 3 lid 1, 9 lid 1, 11 en 12 lid 1, rol *analyseren*);
- het happy scenario *Aanslag tot aanmaning* met drie stappen, zonder rechtsgevolgen en zonder rechtsfeit per stap. Het
  stapvoorstel gaf drie gaten (`geen_rechtsfeit`).

**Welk rechtsfeit telt bij S01.3.** De stap noemt zelf geen rechtsfeit (`rechtsfeit: null`). Volgens de diff
(`_rechtsfeiten`) tellen dan de actuele markeringen van de klasse Rechtsfeit in de bronnen van de stap. In art. 11 zijn
dat er twee, beide *voorgesteld*:

- `3a6a374f70e6` "maant de ontvanger hem schriftelijk aan" (de aanmaning; past bij S01.3);
- `a35baf1bf500` "de belastingschuldige een belastingaanslag niet binnen de gestelde termijn betaalt".

Art. 12 lid 1 heeft geen Rechtsfeit-markering (wel `880006c438e4`, Rechtsbetrekking, *voorgesteld*).

**De relatie.** Vóór de run gelegd zoals de werkplek dat doet: `POST /api/annotatie/v2/relaties` met
`van: element 3a6a374f70e6`, `naar: element 880006c438e4`, `type: creeert`, `verwachte_revisies` op de laag van art. 11
(de drager is de van-kant, catalogus `drager: van`). Antwoord 201: relatie `Rdac4603998e2df30`, `herkomst: mens`,
`lifecycle: human_approved`; de laag van art. 11 ging naar revisie 2. Geen relatie naar de taakbepaling `bc95b3a2cdd2`.

Let op: de relatie staat in een gedeelde laag en blijft staan. Een volgende meting met deze opzet heeft haar dus al.

De kaarten zijn beantwoord zoals de werkplek dat doet: `intake_actie` met `stap` (`sc_gat`) en `deelvraag_id` van de
kaart. Bij S01.3 is de optie gekozen via de kaart (`keuzes: ["880006c438e4"]`).

| Beurt | Modelstap | Tokens (in + uit) | Kaart |
|---|---|---|---|
| 01 *Vul het scenario aan uit de analyse* | ja | 2.211 (2.130 + 81) | S01.1, 1/3, geen opties |
| 02a antwoord S01.1, zonder `deelvraag_id` (fout van de meter) | ja | 2.215 (2.130 + 85) | opnieuw S01.1, 1/3, geen opties |
| 02 antwoord S01.1 | nee | 0 | S01.2, 2/3, uit code, geen opties |
| 03 antwoord S01.2 | nee | 0 | S01.3, 3/3, **één optie uit code** |
| 04 keuze S01.3 (de optie) | nee | 0 | geen stap meer open |
| 05 opnieuw, in een nieuw gesprek | nee | 0 | geen |

In totaal **4.426 tokens**. De delta van het accountverbruik (4.426) is gelijk aan de som van de `meting`-events. Zonder
de foute beurt 02a was het 2.211: de helft van nameting 3 (4.473), omdat de modelstap bij S01.3 vervalt.

## Oordeel

- **A. Het dwangbevel komt bij S01.3 zonder modelstap op de kaart: opgelost.** Beurt 03 had geen modelaanroep
  (`aanroepen: []`, 0 tokens) en de kaart bij S01.3 droeg precies één optie, `880006c438e4`:
  - label: "De invordering van de belastingaanslag kan geschieden bij een door de ontvanger uit te vaardigen dwangbevel.
    (Invorderingswet 1990 – Artikel 12, Lid 1) – nog een voorstel, niet beoordeeld";
  - reden (`omschrijving`): "Rechtsbetrekking in Invorderingswet 1990 – Artikel 12, Lid 1, een eigen bron van deze stap;
    nog een voorstel; het rechtsfeit “maant de ontvanger hem schriftelijk aan” creëert haar".

  Het voorbehoud en de reden staan er dus allebei. De relatie zelf is beoordeeld (gelegd door de jurist), dus de tekst
  "(de relatie is nog een voorstel)" staat er terecht niet.
- **De taakbepaling bij S01.1 blijft weg: blijft opgelost.** Beurt 01 ging naar het model (de taakbepaling is een
  voorstel zonder relatie, dus niet sterk) en de kaart had geen opties. De `tools_hash` (`76a5ab4d16b2`) is dezelfde als
  bij S01.1 in nameting 3: dezelfde enum met dat ene id.
- **Na de keuze staat `voorstel: true` op de verwijzing: ja.** Revisie 4 van het scenario heeft bij S01.3 zowel in
  `toestand_na` als in het rechtsgevolg (`effect: ontstaat`) de verwijzing `{soort: markering, id: 880006c438e4,
  voorstel: true}`, met `stand: geanalyseerd`. Het voorbehoud is nu ook langs de weg van de jurist getoetst.
- **De oude punten blijven opgelost:**
  - na het aanvullen telt de samenvatting geen gaten, met 0 tokens. Beurt 05 zegt dat bij 3 stappen de rechtsgevolgen
    er staan, door de jurist gegeven, en dat de analyse daar nog het rechtsfeit of de relatie mist;
  - de teller is absoluut: 1/3, 2/3 en 3/3;
  - elke kaart stelt één vraag;
  - een antwoord wordt een concept in de revisie: het scenario ging van revisie 1 naar 4. S01.1 en S01.2 als tekst
    (*nog niet geanalyseerd*), S01.3 met de verwijzing.
- **Tokens:** één modelstap van 2.211 bij S01.1, de rest 0 (afgezien van de foute beurt 02a). Ruim onder het plafond van
  50k.

## Bijvangst

- **De toelichting van de S01.3-kaart spreekt de reden tegen.** Ze zegt "De stap heeft nog geen rechtsfeit, dus de
  relaties zeggen er niets over", terwijl de optie er juist staat dankzij een relatie vanuit een rechtsfeit in de
  stapbronnen. De tekst komt uit het gat `geen_rechtsfeit` van het stapvoorstel (de stap zelf noemt geen rechtsfeit). Voor
  de jurist verwarrend; een kleine tekstfix.
- **Een klik zonder `deelvraag_id` meldt "opgeslagen" maar schrijft niets.** Beurt 02a (mijn fout: de werkplek stuurt het
  `deelvraag_id` van de kaart wel mee) gaf de tekst "Ik heb het als concept in het scenario gezet", terwijl het scenario op
  revisie 1 bleef; daarna vroeg Lex opnieuw naar S01.1, met een tweede modelstap. Langs de werkplek treedt dit niet op,
  maar de zin klopt dan niet. Een klik zonder stap zou de kaart opnieuw kunnen tonen zonder te zeggen dat er iets is
  opgeslagen.

## Wat dit betekent

Fixronde 4 werkt in deze opzet: met één relatie *creëert* vanuit het rechtsfeit van de stap komt het dwangbevel, dat nog
een voorstel is, zonder model en met voorbehoud en reden op de kaart, en de taakbepaling zonder relatie blijft weg. A is
daarmee opgelost voor het geval dat de jurist de samenhang heeft vastgelegd. Zonder relatie verandert er niets (S01.1
laat dat zien): dan kiest het model nog steeds, en dat leverde in de vorige metingen geen kandidaat op.

## Gegevens

- **Werkgebied:** `7f2f655c-aa38-475a-bd06-c651b31c7e91`, scenario `5db488eb-2107-4ea9-af55-f7b4c50109cf` (revisie 4).
- **Relatie:** `Rdac4603998e2df30` (`3a6a374f70e6` creëert `880006c438e4`), laag van art. 11
  `126df0f68d5a4e2d83b405bdd5a91134`, revisie 2.
- **Gesprekken:** `9321eb7a7cca4317` (01–04) en `d6ba4db23e704964` (05).
- **Runs:**
  - 01: `25c46f87f46148d09c7c05d8d159f0b0`
  - 02a: `5d1031077e0543e69c445e3224d2cfd3`
  - 02: `5b46bdcb522744a5aee787491f3583c4`
  - 03: `cb4d11a46b904acbbf750ccc36e98cad`
  - 04: `3f522661cb8642e5831cc5a461471178`
  - 05: `379ae796e66942d580f61cfa44103e29`
- Niet opgeruimd (voorvoegsel `acc-test-2026-12-09-scenario-aanvullen-nameting4`), de relatie ook niet.
