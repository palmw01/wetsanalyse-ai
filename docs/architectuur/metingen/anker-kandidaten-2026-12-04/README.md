# Kandidaten bij een omschreven bepaling – meting zonder model (4 dec 2026)

Soort: *meting* · Spoor X, verbeterpunt uit de eindmeting
([`../bronketen-2026-12-04-eindmeting/`](../bronketen-2026-12-04-eindmeting/README.md) §2–3) bij de ankerstap X2a
(plan [`../../plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6 X2)

## Wat

In de eindmeting omschreef de vraag soms een artikel in plaats van het bij nummer te noemen: "het artikel over herziening
in de Awir". Lex koos dan zelf een anker. In BK-20 koos hij art. 21 en riep hij `omgeving` aan op dat ene artikel. De
ankerstap kende alleen wat de vraag letterlijk noemt.

**De uitbreiding** (`tools/graph-qa/agent/anker.py`, `kandidaten`):

- **De omschrijving.** Een lidwoord of aanwijzend woord met "artikel" of "bepaling", zonder nummer erachter. De
  omschrijving is het woord ervoor ("het **boete**artikel") en wat na "over/inzake/betreffende" komt, tot aan de naam van
  de regeling.
- **De regeling.** Die moet in hetzelfde zinsdeel staan, met haar naam (de herkenning van X1a) of met een afkorting op
  de vaste plek erna ("… in de AWR"). Zo'n afkorting telt alleen als ze bij precies één regeling hoort. Los telt een
  afkorting niet als regeling: daar blijft X1a streng, want in een document geeft dat te veel ruis.
- **Het zoeken.** Binnen het BWB-id van die regeling, op opschrift (gewicht 3) en tekst, met de stamlogica van
  `opbouw_lucene` (`queries.bepalingen_in_regeling`). Een treffer in een lid telt voor zijn artikel. De **som** van de
  scores per artikel bepaalt de volgorde; met het maximum stond art. 19 Iw (één treffer) vóór art. 25 Iw (twintig). Eerst
  wordt gezocht met alle woorden; levert dat te weinig op, dan wordt aangevuld met één woord.
- **De uitkomst.** De eerste vijf (`MAX_KANDIDATEN`) staan onder een eigen kop KANDIDATEN in het ankerblok, met nummer en
  opschrift. De kop zegt dat het zoektreffers zijn, geen herkenning, en dat Lex er één kiest en die leest in plaats van
  breed te zoeken. Zonder kandidaten is het blok byte-gelijk aan X2a. Er draait geen model.

**Meting.** `uv run python -m eval.anker_kandidaten --naar <deze map>` draait `anker.herken` op de twintig vragen van de
ketenset (`docs/lex-bench/bronketen/set.json`) tegen de graaf van acceptatie, via de MCP-proxy. Per vraag kijkt het
script waar het anker van de set staat: als anker, als kandidaat (op welke plek) of nergens. Tokens: 0. Code: branch
`claude/anker-omschrijving` op master `a9c6a2bc`. Gegevens: [`uitslagen.json`](uitslagen.json),
[`rapport.md`](rapport.md).

## Uitkomst

Vijf van de twintig vragen omschrijven een bepaling en noemen de regeling. Alleen op die vijf kan de stap iets doen:

| keten | omschrijving | verwacht | uitkomst | kandidaten |
|---|---|---|---|---|
| BK-02 | "het artikel over uitstel van betaling in de Invorderingswet 1990" | art. 25 Iw | **kandidaat 1** | 25, 26, 25a, 28, 70b |
| BK-05 | idem | art. 25 Iw | **kandidaat 1** | idem |
| BK-19 | "het boeteartikel in de AWR" | art. 67f AWR | **kandidaat 4** | 67r, 67e, 67d, 67f, 67ob |
| BK-07 | "het verzuim- en vergrijpboeteartikel in de AWR" | art. 67f AWR | niet | 67q, 67pa, 67b, 67n, 27e |
| BK-20 | "het artikel over herziening in de Awir" | art. 16 Awir | niet | 21, 37, 41, 21a, 20 |

**Drie van de vijf hebben het verwachte anker onder de kandidaten, twee op plek 1.** Zonder deze stap had geen van de vijf
een bepaling als anker, alleen de regeling, en BK-19, BK-07 en BK-20 niet eens dat (een afkorting telde los niet).

**BK-07** mist. "Verzuim- en vergrijpboete" wordt "verzuim" en "vergrijpboete", en art. 67f gebruikt die samenstellingen
niet: het noemt een vergrijp en een boete. Zonder woordsplitser is dat niet generiek te vangen. De kandidaten zijn dan
artikelen met "verzuim" in de tekst. Een woordsplitser is meer dan deze stap, en één vraag is geen reden.

**BK-20** mist volgens de set, maar de verwachting is twijfelachtig:

- **Art. 16 Awir** heeft als opschrift "Voorschot op tegemoetkoming" en noemt herziening alleen in lid 5 en 6, als herziening
  van het voorschot. Het staat op plek 7.
- **Art. 20, 21 en 21a** hebben "Herziening tegemoetkoming" als opschrift. Die staan alle drie onder de kandidaten.
  Art. 21, de keuze van Lex in de eindmeting, staat op 1.

De eindmeting noemde art. 16 tegenover 21 al een conceptverwachting (*Grenzen*). Met de kandidaten kiest Lex uit 21, 21a
en 20 en ziet hij hun opschrift. Of hij dan art. 16 vindt, blijft een vraag voor de meting met Lex.

**Geen ruis op de rest.** De vijftien andere vragen krijgen geen kandidaten:

- negen omschrijven een artikel zonder de regeling te noemen (BK-06, -08, -10 tot -14, -17, -18);
- vier noemen alleen een regeling (BK-01, -03, -04, -09);
- twee noemen een artikel uit een hoofdstuk of afdeling (BK-15, -16), en dat is geen omschrijving in deze vorm.

## Grenzen

- **Een kleine set.** Vijf vragen met een omschrijving in een genoemde regeling.
- **Zonder regeling zoekt de stap niets.** Een omschrijving zonder regeling ("het artikel over uitstel van betaling", BK-11)
  krijgt geen kandidaten: zoeken over alle regelingen is het brede zoeken dat de stap juist wil voorkomen.
- **Of Lex een kandidaat kiest en leest, is niet gemeten.** Dat volgt in de gebundelde meting met Lex.
- **Kosten.** Eén of twee SPARQL-vragen per beurt, alleen bij zo'n omschrijving. In de beurtcontext komen de kop en vijf
  regels erbij, ~150–250 tokens per ronde. Het voorvoegsel verandert niet.
