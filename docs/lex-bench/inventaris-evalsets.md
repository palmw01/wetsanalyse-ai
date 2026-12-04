# Inventaris van de evalsets: welke lagen en verbindingen ze meten

Soort: *meting* (referentie) · 4 december 2026 · stap X0a van
[`plan-kennis-retrieval.md`](../architectuur/plan-kennis-retrieval.md) §6 · de lagen en verbindingen uit §2.1 en §3.3
van dat plan

Per evalset: wat ze meet, langs welke lagen van de kennis van Lex en langs welke verbindingen ertussen, met welke maten,
met of zonder model, en de laatste meting in het [meetlogboek](../architectuur/metingen/README.md). Geteld op master
`7e48a800`. Dit is een inventaris, geen oordeel over de sets: elke set meet wat ze moest meten. De vraag hier is alleen
of een set een **keten** over de lagen meet (G2 van het plan).

## Kort

- **Geen set legt per schakel een verwachte bron en een soort verbinding vast.** De bronselectie-eval meet bepalingen
  per deelvraag in de graaf, `documenten_zoeken` meet de vindplaats in een document, de golden sets van de centrale agent
  meten Lex als geheel (route, tools, sjabloon, inhoud in proza). Verbindingen komen alleen impliciet voor: als
  verplichte tool (`grondslagen`, `verwijst_naar_deze`) of als twee regelingen naast elkaar in een verwachting.
- **De documentlaag staat los.** De kennisbankstukken in `documenten_zoeken.json` noemen geen wetsartikel; één vraag
  (Z17) vraagt naar een memo dat een artikel noemt, en die telt als vindplaats in het document, niet als koppeling.
- **Bruikbaar als grondstof voor ketens**: rechtspraakvragen R17, R18, R20, R26, R27 en R30; kennisgroepenvragen 2, 4,
  13, 14 en 15; de agentset S04, D02, B02 en E03; de kwaliteitsset K13, K15 en K17; Kamerstukken K18. Zie §4.
- **De ketenset landt bij Lex Bench als eigen meetas `bronketen`** ([`bronketen/`](bronketen/)), niet onder `keten`:
  in [`plan-lex-bench.md`](../architectuur/plan-lex-bench.md) §8 en §12 is de *ketentest* de keten van stappen (bronnen →
  annotaties → begrippen → regels), een andere vraag dan een keten van bronnen over de lagen.

## 1. De sets

| Set | Items | Lagen | Verbindingen | Maten | Model | Laatste meting |
|---|---|---|---|---|---|---|
| **Bronselectie** – `docs/wetsanalyse/referentieset-bronselectie/` (8 sets), scorer `eval/bronselectie_eval.py` | 7 sets met 28 deelvragen en 129 verwachte bepalingen, plus 12 in de set zonder deelvragen (de meting van 18 nov telt 10 sets, 172 bepalingen) | wet, ministeriële regeling, gepubliceerd beleid (de Leidraad in 6 van de 8 sets); 2 bepalingen buiten de graaf | geen als verbinding; impliciet bepaling → bepaling (rol `afhankelijkheid`) en beleidsregel → bepaling | recall (nodig, exact, @10/@20, pool), precisie, uitgesloten, rol juist, verkeerde deelvraag; met `--zoekvragen` de plek van de gebeurtenis en grondslag-recall | zonder (opname); `bronselectie_model_meting.py` met | `bronselectie-2026-11-18-keten-grens-2`: 172 verwacht, na de keten 134 → 138 |
| **Lex Bench, bronselectie** – `docs/lex-bench/bronselectie/` (LB-01 t/m LB-06, pilot LB-07 t/m LB-09, `held-out.json`) | 6 casussen + 3 pilot | als de bronselectie | als de bronselectie | de scorekaart van L1 (`eval/lex_bench.py`): recall, recall nodig, exact, precisie, pool, *Lex mist* / *Lex onterecht* | zonder (L1), team en reviewer met | `lex-bench-2026-11-17-pilot`: recall nodig 1/20, 1/30, 2/16 |
| **Documenten zoeken** – `api/scripts/documenten_zoeken.json`, scorer `api/scripts/meet_documenten_zoeken.py` | 28 documenten (23 kennisbank), 70 vragen in twee vormen, 6 zonder antwoord | eigen documenten, kennisbank, elk apart | geen | recall@5, recall@10, MRR per soort en vorm | zonder | `documenten-zoeken-2026-12-04-context-index`: kennisbank recall@5 66% → 88% |
| **Documenten met Lex** – `tools/graph-qa/eval/golden_documenten.jsonl`, scorer `eval/documenten_eval.py` | 2 (D01 gemengd, D02 injectie) | eigen document en wet | geen getypeerde; D01 vraagt beide brontypen | verplichte en verboden tools, brontypen, gelabelde citaten, injectie | met (of gescript) | geen regel in het logboek |
| **Centrale agent** – `golden_centrale_agent*.jsonl` (4 bestanden), `eval/centrale_agent_meting.mjs`, `centrale_agent_sets.py` | 42 opdrachten | wet; rechtspraak (9), Kamerstukken (7), bekendmakingen (2), beleidsregel (5), annotaties (1), begrippen (1) | alleen via verplichte tools: bepaling → bepaling (E03, B03), grondslag (B02), peildatum (B01) | route, delegatie, profiel, tools, sjabloon, citaten letterlijk, tokens, duur, rondes; inhoud door een mens | met, op acceptatie | `centrale-agent-2026-11-15-a6-eind`: 9 van 10 drempels, kwaliteitsset 20/22 |
| **Stukcontrole** – `tests/data/stukcontrole_set.json`, `eval/stukcontrole_set.py` | 12 (fictieve ECLI's) | rechtspraak | geen | vals `spreekt_tegen`, gevonden omgedraaide beweringen | met | geen eigen regel |
| **Routering** – `golden_routering.jsonl`, `golden_routering_centraal.jsonl` | 55 + 17 | alle, als routedoel | geen | route en `model: true/false` | zonder (componenttest) | geen regel |
| **Rechtspraak** – `tests/data/rechtspraak_vragenset_30.json` | 32 | rechtspraak, wet | uitspraak → bepaling met tekststand (R17, R18, R20), Leidraad → uitspraak (R26), drie lagen (R30) | route, tool en argumenten per vraag; oordeel goed/deels/fout | zonder (code) en met | `rechtspraak-iteratie-2026-11-11` ronde 5: 30/30 |
| **Kamerstukken** – `tests/data/kamerstukken_vragenset_30.json` | 30 | Kamerstukken, wet | kamerstuk → regeling (K14–K18; K18 Stb. → voorstel → MvT) | idem | zonder en met | ronde 6: 28 goed, 2 deels, 1,83M |
| **Bekendmakingen** – `tests/data/bekendmakingen_vragenset.json` | 30 | Staatsblad, Staatscourant, wet, beleid | bekendmaking → bepaling (B04, B09, B16, B23, B24) | idem, met opname per verzoek | zonder en met | `bekendmakingen-iteratie-2026-11-11` r6: 28 goed |
| **Wetgeving live** – `tests/data/wetgeving_live_vragenset.json` en `metingen/wetgeving-live-iteratie-2026-11-11/vragenset.json` | 18 + 30 | wet buiten de graaf; combinaties met rechtspraak (I02), Staatsblad (I06), Kamerstukken (I23), graaf (I28) | tekst op een peildatum (W07, I15) | toets tegen opnames; oordeel en tokens | zonder en met | ronde 7: 5 goed, 3 deels op 8 |
| **Kennisgroepen** – `docs/acceptatie/kennisgroepen-meting.md` (alleen Markdown) | 20 | standpunten, wet, wet buiten de graaf | standpunt → bepaling (2, 3, 4), → uitspraak (14), → Kamerstukken (15), tekststand (13) | garanties, oordeel, tokens | met | `kennisgroepen-2026-11-14`: 18 goed, 2 matig |
| **Kwaliteitsset** – `golden.jsonl`, `golden_gesprek`, `golden_duiding*`, `golden_klasse_twijfel` | 22 + 18 + 16 + 5 | wet, Leidraad, annotaties, begrippen | impliciet: K13 (bepaling → bepaling), K15 (grondslag), K17 (tekststand) | bronnen op regelingniveau, `expected_contains`, weigeren, sjabloon | met | laatst gebruikt 13 nov (S6, G1) |
| **Annotatie** – `golden_annotatie*.jsonl`, `referentieset/v1` | 10 + 14, 24 casussen | wet, annotaties | markering → bronnode | ankerdekking, klasse (`scoring`, `metrieken`) | met en zonder | `detector_audit` 2 dec, zonder model |
| **Begrippen** – `referentieset-begrippen` (v1, heldout-v1, heldout-v2) | 63 formuleringen, 52 paren | begrippen | begrip → passage, impliciet | BCubed, samengevoegd-verschillend | met | `begrippen-model-2026-10-15` |
| **Retrieval-smoke** – `eval/retrieval_smoke.py` | 28 controles | wet, Leidraad | bepaling → bepaling (`follow_verwijzingen`, `verwijst_naar_deze`, `referenced_by`), grondslag, geldigheid | alleen leegte en aantal rijen | zonder, tegen de echte graaf | geen regel |

## 2. Lagen tegen sets

Een kruis: de set heeft vragen of verwachtingen in die laag. Lagen zonder kruis meet geen set.

| Laag (§2.1) | Bron-selectie | Doc. zoeken | Centrale agent | Connector-sets | Kwaliteits-set | Annotatie / begrippen | Smoke |
|---|---|---|---|---|---|---|---|
| Wet (graaf) | × | | × | × | × | × | × |
| Wet buiten de graaf | × (2) | | | × | | | |
| Gepubliceerd beleid | × | | × | × | × | | × |
| Kennisgroepstandpunten | | | | × | | | |
| Wetsgeschiedenis, bekendmakingen | | | × | × | | | |
| Rechtspraak | | | × | × | | | |
| Kennisbank | | × | | | | | |
| Eigen documenten | | × | × (D01) | | | | |
| Annotaties | | | × (E10) | | × | × | |
| Begrippen | | | × (E07) | | × | × | |
| Relaties, afleidingsregels | | | | | | | |

## 3. Verbindingen tegen sets

| Verbinding (§3.3) | Gemeten als verbinding (per schakel) | Alleen impliciet |
|---|---|---|
| bepaling → bepaling (verwijst naar) | geen | bronselectie (afhankelijkheid), agentset E03/B03, smoke |
| regeling → bepaling (berust op) | geen | agentset B02, kwaliteitsset K15, smoke |
| beleidsregel → bepaling (werkt uit, gepubliceerd) | geen | bronselectie (Leidraad naast de wet), meting `bronselectie-2026-11-18-beleidsregel`, agentset S04/D02 |
| uitspraak → bepaling, met tekststand | geen | rechtspraak R17, R18, R20 |
| kamerstuk → regeling | geen | Kamerstukken K14–K18 |
| standpunt → bepaling | geen | kennisgroepen 2–4 |
| passage → bepaling (noemt) | bestaat nog niet (X1) | `documenten_zoeken` Z17 (als vindplaats) |
| passage → bepaling (werkt uit) | bestaat nog niet (X1e) | — |
| markering → bronnode, begrip → passage | annotatie- en begrippensets | — |

## 4. Grondstof voor de ketenset

De ketenset ([`bronketen/set.json`](bronketen/set.json)) is in eigen woorden opgesteld; deze bestaande vragen raken
dezelfde ketens half, en kunnen bij een volgende versie als casus of als controle dienen:

- **wet → AMvB → ministeriële regeling**: geen set heeft een AMvB-schakel. Wet → ministeriële regeling in de sets
  kwijtschelding en rekeningafspraken; agentset B02; wetgeving live I10 en I11 (één laag).
- **wet → beleidsregel**: agentset S04, D02, F05, M01, P03; kwaliteitsset K08, K10, K15, K20.
- **wet → uitspraak**: rechtspraak R01, R02, R17, R18, R20, R26, R27, R30; agentset S01, D01, E04, P01, P02; wetgeving
  live I02.
- **wet → standpunt**: kennisgroepen 2, 3, 4, 13, 14, 15.
- **wet → Kamerstukken, Staatsblad**: Kamerstukken K14, K16, K17, K18; bekendmakingen B04, B09, B16, B23, B24, B26;
  agentset S05, V04, M06.
- **wet → kennisbank**: geen; het dichtst bij zijn D01 (`golden_documenten`) en Z17.
- **peildatum over twee lagen**: rechtspraak R18, kennisgroepen 13.

## 5. Niet vastgesteld

- het aantal verwachte bepalingen in de bevroren teamverwachtingen van LB-07 t/m LB-09 (het logboek noemt het nodige
  deel: 20, 30 en 16);
- de overlap tussen `golden_annotatie*.jsonl` en `referentieset/v1`;
- of een meting `golden_documenten.jsonl` gebruikte zonder het bestand bij naam te noemen.
