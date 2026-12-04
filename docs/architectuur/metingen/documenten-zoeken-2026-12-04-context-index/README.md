# Zoeken met titel en kop in de index (ADR-019 fase 5, 5g stap 2)

Soort: *meting* · 4 december 2026 · plan [`plan-documenten-fase5.md`](../../plan-documenten-fase5.md) §5g · vergelijkt met
de [nulmeting van de kennisbank](../documenten-zoeken-2026-12-04-kennisbank/README.md)

## Wat

*Contextual retrieval* zonder model: elke chunk krijgt in de fulltext-index de kop waaronder hij staat en de titel van
het document erbij, met een lager gewicht dan de tekst (`setweight`: tekst A, kop B, titel C). De kop is bij een
document met blokken (Markdown, TXT, DOCX) het laatste blok met soort `kop` ervóór; een PDF heeft nog geen koppen. De
tekst van een treffer en zijn offsets veranderen niet (D5); `zoek` geeft de kop terug in `kop`. Code: branch
`claude/kennisbank-context-index`.

Dezelfde set en hetzelfde script als de nulmeting (`api/scripts/documenten_zoeken.json`, 32 vragen met een vindplaats
voor de eigen documenten en 32 voor de kennisbank), lokaal tegen `postgres:16-alpine`. Tokens: 0.

- [`uitslagen.json`](uitslagen.json) en [`rapport.md`](rapport.md): de gebouwde vorm.
- [`uitslagen-variant-lengtenormalisatie.json`](uitslagen-variant-lengtenormalisatie.json) en
  [`rapport-variant-lengtenormalisatie.md`](rapport-variant-lengtenormalisatie.md): dezelfde code met `ts_rank_cd(…, 2)`
  (de score gedeeld door de lengte van de chunk), alleen gemeten, niet gebouwd.

## Uitkomst

| recall@5 (recall@10), MRR | vraag als zin | zoekwoorden |
|---|---|---|
| kennisbank, nulmeting | 66% (72%), 0,45 | 59% (69%), 0,47 |
| **kennisbank, titel en kop in de index** | **88% (91%), 0,67** | **84% (91%), 0,68** |
| eigen documenten, nulmeting | 84% (88%), 0,68 | 88% (88%), 0,78 |
| eigen documenten, titel en kop | 81% (88%), 0,68 | 88% (88%), 0,80 |
| variant: ook lengtenormalisatie (kennisbank) | 91% (97%) | 84% (91%) |

Per soort in de kennisbank, recall@5 vóór → na:

| soort | n | vraag | zoekwoorden |
|---|---|---|---|
| letterlijk | 3 | 3/3 → 3/3 | 3/3 → 3/3 |
| parafrase | 3 | 3/3 → 3/3 | 2/3 → 3/3 |
| nummer | 8 | 5/8 → **8/8** | 5/8 → **7/8** |
| tabelwaarde | 2 | 2/2 → 2/2 | 1/2 → 1/2 |
| context | 5 | 1/5 → **4/5** (10: 5/5) | 1/5 → **5/5** |
| verdringing | 5 | 3/5 → 3/5 | 1/5 → 2/5 |
| zeldzaam | 6 | 4/6 → 5/6 | 6/6 → 6/6 |

Drie keer gedraaid: de kennisbank 88%/88%/88% en 84%/84%/84% recall@5. Bij de eigen documenten verandert tegen dezelfde
run van de nulmeting alleen Z05 (plek 5 → 1); het verschil van één vraag in de tabel is de tiebreak op een uuid, die per
run anders valt. In de kennisbank zakken K04 en K05 van plek 4 naar 5, nog binnen de top 5.

## Wat het zegt

- **Context is opgelost.** Alle vijf contextvragen staan in de top 10, met zoekwoorden in de top 3. "Binnen vier weken na
  de dagtekening van de aanmaning" wordt gevonden op "termijn verzoek uitstel ondernemer", omdat de titel en de kop de
  ontbrekende woorden dragen.
- **Codes in een titel ook.** CIR-2026-03 (alleen in de titel boven de tabel) staat nu op plek 1, ON 957 op 3–4 (was 6),
  BR-UV-2026-01 op 5–7 (de passage over de duur; het kenmerk zelf staat op 1).
- **Verdringing blijft**, en daar helpt titel en kop niet: de passage en de vraag delen geen woord.
  - K12 ("betalingsregeling digitaal aanvragen"): de nieuwsbrief zegt "via het portaal indienen", het handboek "Digitaal
    aanvragen is nog niet mogelijk". Het handboek heeft alle drie de woorden en wint terecht op woorden, onterecht op
    inhoud (het is ouder).
  - K13 ("eisen bankgarantie"): de werkinstructie zegt "moet onherroepelijk zijn", niet "eisen". Met zoekwoorden nu plek 5.
  - K14 met zoekwoorden ("termijn beslissing verzoek kwijtschelding"): het handboek en ON 957 hebben de woorden vaker.
  Dit is parafrase; een zeldzaam-woordrangschikking lost het niet op. Lex vindt zo'n passage door opnieuw te zoeken met
  andere woorden (5b stap 2), of embeddings (5c) vinden haar.
- **Wat bij zeldzame woorden en samenstellingen nog mist** (zie *Wat pg_trgm of een andere rangschikking zou vragen*):
  - K26 als zin ("Wat staat er op het exploot?"): in de OF-terugval tellen "staat" en "exploot" even zwaar (allebei één
    term), en de toelichting C 2023 heeft veel chunks met "staat". Met zoekwoorden ("exploot") plek 1.
  - K31 met zoekwoorden ("kosten aanmaning"): de titel is "Kostenbesluit invordering". "Kosten" is een deel van de
    samenstelling, en de fulltext splitst geen samenstellingen. Als zin plek 2.

## Wat pg_trgm of een andere rangschikking zou vragen (niet gebouwd)

- **Lengtenormalisatie** (`ts_rank_cd(tsv, q, 2)`): geen infra, één argument in de twee zoekvragen. Gemeten in de
  variant: kennisbank als zin 88% → 91% (recall@10 97%), K26 en verdringing (recall@10) één vraag beter; zoekwoorden
  gelijk; eigen documenten 81% → 88% als zin. Het verschil is één tot twee vragen, binnen de ruis van de tiebreak. Het lost
  K12–K14 niet op. Een keuze om te maken, met dezelfde meting ervoor en erna.
- **Zeldzame woorden zwaarder (IDF, zoals BM25)**: in de OF-terugval telt nu elke term één. Een gewicht per term naar
  hoe weinig chunks hem hebben, vraagt een telling per term over het zoekbereik (een extra query per zoekvraag, of
  `ts_stat` vooraf). Geen infra. Lost K26 op; de verdringing (parafrase) niet.
- **`pg_trgm`** (trigrammen): vindt een deel van een woord ("kosten" in "Kostenbesluit", een tikfout, een code met een
  ander streepje). Vraagt de extensie in `azure.extensions` van de Flexible Server in `main.bicep`, dus een
  infra-deploy, en een GIN-index met `gin_trgm_ops` op de chunktekst (of een eigen kolom met tekst, kop en titel), plus
  een tweede ranglijst die met de fulltext wordt samengevoegd (RRF). Gemeten winst in deze set: K31 met zoekwoorden, meer
  niet; codes vindt de fulltext al (nummer 8/8 als zin, 7/8 en 8/8 binnen de top 10 met zoekwoorden).

## Kanttekeningen

- De set is zelf opgesteld en klein; één vraag is 3 procentpunt.
- Een PDF heeft geen koppen: daar helpt alleen de titel. De kennisbank bestaat in de praktijk vooral uit PDF's; een
  structuurlaag voor PDF (4d, niet gebouwd) zou de kop daar leveren.
- De meting zegt niets over Lex. `zoek_in_document` geeft de kop nu als `onder_kop` en de toolbeschrijving noemt hem; een
  lichte meting met Lex op acceptatie (ADR-010) volgt na de uitrol.
