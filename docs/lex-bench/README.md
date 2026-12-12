# Lex Bench

Soort: *meting* (referentie) · Plan: [`../architectuur/plan-lex-bench.md`](../architectuur/plan-lex-bench.md)

Lex Bench is de kwaliteitslaag naast Lex: per meetas een geordende set, met een mens die de verwachting vaststelt. De
score is een hulpmiddel, geen poort. Zolang geen jurist een verwachting vaststelt, heet elke uitkomst een trendmeting
(besluit 2, §22).

## Wat er nu staat

- **Bronselectie: het manifest en de scorekaart van arm L1 (LB1)** — [`bronselectie/manifest.json`](bronselectie/manifest.json)
  (`bench-bronselectie-v1`: de zes bestaande ontwikkelsets, niveau voorlopig, verwachting `concept`, nog niemand
  vastgesteld) en [`bronselectie/casus-schema-4.json`](bronselectie/casus-schema-4.json). Een run zonder model:
  `cd tools/graph-qa && uv run python -m eval.lex_bench --l1 <naam>`; hij gaat als meetmap naar
  `docs/architectuur/metingen/lex-bench-<datum>-<naam>/`. Het nulpunt: [`lex-bench-2026-11-17-nulpunt`](../architectuur/metingen/lex-bench-2026-11-17-nulpunt/).
  De poort toetst de vorm (`tests/poort/test_lex_bench.py`), nooit de score.
- **Het dashboard** — [`../../tools/lex-bench/`](../../tools/lex-bench/): een statische pagina in de stijl van Lex, met de
  scorekaart, het verloop per versie, de verschillen per categorie en de risicomatrix. Bijwerken met
  `uv run python -m eval.lex_bench --dashboard`. De workflow `lex-bench.yml` en de voortgangspagina (de rest van LB6)
  volgen later.

- **Het team, arm T (LB2)** — het profiel [`bench-analist`](../../.claude/agents/bench-analist.md) met een allowlist
  (`bron_lezen`, `graaf_lezen`, het eigen logboek en de skill; geen Lex en geen repo), de
  [briefing](briefing-analist.md) en het [formulier](bronselectie/formulier-analist.json). De opdracht van een analist en
  de controle van zijn formulier, en het samenvoegen van A en B tot de bevroren teamverwachting:
  `uv run python -m eval.lex_bench_team opdracht|controleer|samenvoegen`. De reviewer
  ([`bench-reviewer`](../../.claude/agents/bench-reviewer.md), [briefing](briefing-reviewer.md),
  [formulier](bronselectie/formulier-reviewer.json)) stelt per verschil tussen L1 en de teamverwachting een categorie
  voor, of leest bij een makkelijke casus de ene analist tegen: `uv run python -m eval.lex_bench_review
  opdracht|verwerk|tegenlezen`. Analist en reviewer draaiden voor het eerst in de pilot LB3 (hieronder). De poort
  toetst de allowlist (`tests/poort/test_lex_bench_team.py`).

- **De pilot (LB3)** — [het voorstel](pilot-lb3.md): drie nieuwe ontwikkelcasussen zonder verwachting
  ([`bronselectie/pilot/`](bronselectie/pilot/), LB-07 makkelijk, LB-08 gemiddeld, LB-09 moeilijk), LB-08 als casus voor
  arm L2, de tokens per arm met de plafonds, en hoe de run verloopt. Voor een casus buiten de referentieset legt
  `lex_bench_review opnemen` de graafantwoorden van L1 vast, en `lex_bench_review l2` meet de lijst van het paneel op
  acceptatie. De pilot draaide op 17 nov 2026, na akkoord: [`lex-bench-2026-11-17-pilot`](../architectuur/metingen/lex-bench-2026-11-17-pilot/README.md)
  (trendmeting, verwachtingen `concept`).

- **Bronselectie: de uitkomst op de (vroegere) blinde sets** — [`bronselectie/held-out.json`](bronselectie/held-out.json).
  Per set de uitkomst bij haar ene blinde meting, met de regel in het meetlogboek. Vergelijken met de code van nu, offline
  en zonder model: `cd tools/graph-qa && uv run python -m eval.lex_bench`. Het script faalt niet op een verschil. Deze
  uitkomsten stonden eerder als pin in `tests/evals/test_bronselectie_eval.py`; daar toetst de suite nu alleen het pad en de vorm
  (plan §4.5, §20.4).

- **Bronketen: twintig ketens van bronnen over de lagen (X0b)** — [`bronketen/`](bronketen/README.md): per schakel de
  verwachte bron en de soort verbinding, verwachting `concept`. Zonder model: `cd tools/graph-qa && uv run python -m
  eval.bronketen --naar <naam>`; de eerste meting is [`bronketen-2026-12-04-zonder-model`](../architectuur/metingen/bronketen-2026-12-04-zonder-model/README.md).
  Een eigen meetas, want `keten` (§8) is de keten van stappen. De inventaris van alle evalsets, met welke lagen en
  verbindingen ze meten (X0a): [`inventaris-evalsets.md`](inventaris-evalsets.md).

## Wat er nog niet staat

- de twintig casussen (er staan er nu zes);
- de risicomarkers en de traceerbaarheidsmatrix (§21);
- de workflow `lex-bench.yml` en de voortgangspagina (§6, LB6);
- de meetassen annotatie, begrippen en afleidingsregels (§8).
