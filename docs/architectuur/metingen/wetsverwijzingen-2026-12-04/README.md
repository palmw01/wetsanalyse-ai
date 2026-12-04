# Wetsverwijzingen in documenten herkennen (spoor X, X1a)

Soort: *meting* · 4 december 2026 · plan [`plan-kennis-retrieval.md`](../../plan-kennis-retrieval.md) §6, X1a · code op
branch `claude/x1a-verwijzingen-4a67b3` (`fee3927f`, op master `89f27da7`)

## Wat

X1a laat de api bij het verwerken van een document (elke scope) de wetsverwijzingen herkennen: *noemt*, door code, zonder
model. Per verwijzing komt er een rij in `document_verwijzingen`, bij de chunk (KR2), met de offsets, de bronnode
(`bronmodel.vindplaats`) en een status: *in de graaf*, *buiten de graaf*, *vervallen*, *onbekend* of *afgeleid*. De
herkenning is die van de importer (`bronmodel/bwb/references.py`) en van graph-qa (de naamvormen, nu in
`bronmodel/regelingnamen.py`); de namen van de regelingen komen uit de graaf.

De poort van het plan: **precisie ≥ 0,95 op de koppeling** (een verkeerde koppeling is erger dan geen). Twee metingen:

1. **De set** (`api/scripts/wetsverwijzingen_set.json`, script `api/scripts/meet_wetsverwijzingen.py`): 66 handgelabelde
   verwijzingen in de drie fictieve documenten van 5a, de fictieve kennisbank van 5g (21 stukken, alleen gelezen), de twee
   openbare PDF's van 5a (ON 957 en de Toelichting aangifte C 2023, uit de cache, sha256 getoetst) en twee nieuwe fictieve
   documenten met de vormen die een jurist schrijft. De documenten gaan door de echte upload, extractie en verwerking van
   de api (SQLite); de graaf is de stand van acceptatie op 4 dec 2026 (63 regelingen met hun namen, en de status van de
   genoemde artikelen), achter een nep-endpoint.
2. **Blind** (`blind/`): de herkenning op 26 echte publicaties zonder labels: de opnamen van Staatsblad en Staatscourant in
   `tools/graph-qa/tests/fixtures/koop/` (wijzigingswetten, Leidraad-wijzigingen, een verzamelbesluit). Elke koppeling is
   met de hand beoordeeld (`blind/oordeel.json`). Dit is de controle op de set, die door dezelfde hand is geschreven als de
   code.

Tokens: 0.

## Uitkomst

| | precisie | recall | |
|---|---|---|---|
| **koppeling** (set; de poort) | **1,00** (47 van 47) | **0,96** (47 van 49) | alle 47 ook op het lid |
| herkenning (set, een span raakt een label) | 1,00 (66 van 66) | 1,00 (66 van 66) | |
| koppeling streng, vóór de graafcontrole (set) | 0,98 (47 van 48) | | |
| status (set) | 65 van 66 goed | | |
| **koppeling blind** (26 publicaties) | **1,00** (74 van 74) | niet gemeten | 7 keer het artikel waar de tekst een lid noemt |

De poort is gehaald.

**Set, per status:** in de graaf 40, buiten de graaf 1 (artikel 1 Gw), vervallen 2 (AWR 22 en 23), onbekend 19, afgeleid 4.

**De twee missers in de set** (recall), allebei aan de veilige kant:

- "Zorgverzekeringswet 2023" (p. 70 van de toelichting): een jaartal achter de naam, dat niet bij de naam hoort. De vorm
  leest "Zorgverzekeringswet 2023" als één titel en kent hem niet: *onbekend*. De naam zonder jaartal koppelen zou
  "Wet inkomstenbelasting 1964" aan de Wet IB 2001 hangen; dat is de verkeerde koppeling die de poort verbiedt.
- "de AWR kent in artikel 30h": de regeling staat vóór het artikel. Het artikel krijgt de regeling uit de titel
  (*afgeleid*, de Invorderingswet), maar de graaf kent geen artikel 30h daarin, dus blijft het *onbekend* zonder
  bronnode. Dat is de reden dat *afgeleid* een knoop in de graaf vraagt. De strenge precisie (0,98) telt deze ene als
  fout: zonder graafcontrole was het een verkeerde koppeling.

**Blind, zonder koppeling** (geen bronnode, dus geen precisiefout): 557 artikelen zonder regeling, vooral in
wijzigingsbesluiten ("In artikel 25.1.8a …"; de titel noemt de Leidraad, maar het script leest de kop "STAATSCOURANT" als
titel, de api neemt de titel van het document), en 17 namen buiten de graaf, waarvan een paar ruis zijn ("Rijkswet",
"Besluit van de Staatssecretaris van Financiën", een titel die over een voetnoot heen loopt). Die krijgen *onbekend*.

## Hoe de code tijdens de meting veranderde

De set en de labels stonden er vóór de herkenning. Daarna, in deze volgorde:

1. Eerste run: koppeling precisie 0,979 (46 van 47), recall 0,958. De ene fout was geen fout van de code: "Belastingregeling
   voor het Koninkrijk" op p. 25 van de toelichting is een terechte vermelding die de labelscan miste. Het label is
   toegevoegd (66 in plaats van 65). Twee missers kwamen door het afbreekteken (U+FFFE op de plek van het streepje, in "jonggehandicapten") midden in
   een titel; de herkenning leest het woord nu aaneen, met de offsets van de tekst.
2. Een test vond een precisierisico: in "Uitvoeringsbesluit Invorderingswet" werd "Invorderingswet" de Invorderingswet
   1990. Een naam direct na een woord als *besluit*, *regeling* of *reglement* telt nu als deel van die andere titel.
3. De blinde controle (70 van 70 goed) liet zien dat in "artikel 6a of artikel 28 van de Wet …" het eerste artikel de
   naam kreeg en het tweede wegviel. Nu krijgen beide de naam (74 van 74).

## Grenzen

- Een regeling alleen bij afkorting of korte naam ("de Zvw", "de Leidraad", "de wet") en een verwijzing als "van die
  wet" worden niet herkend; de set labelt ze ook niet. Een afkorting telt alleen direct achter een artikel.
- Een regeling buiten de graaf heeft alleen een BWB-id als `bronmodel.bwb.afkortingen` haar kent (Gw, Sr, Sv, BW-boeken):
  zonder de zoekdienst van overheid.nl is er geen id, dus *onbekend* met de naam.
- Een onderdeel komt niet in de bronnode (het lid wel); een lid dat de graaf niet kent, wijst naar zijn artikel.
- *Afgeleid* kijkt naar de titel van het document, en bij een document met blokken naar de kop erboven. Een PDF heeft
  geen koppen.
- "2Artikel 8" (een voetnootcijfer tegen het woord aan) wordt niet herkend.

## Wat er staat

- `set/uitslagen.json`, `set/rapport.md`: de meting op de set (`uv run python scripts/meet_wetsverwijzingen.py` vanuit
  `api/`; exit 1 onder de poort).
- `blind/blind.py`, `blind/herkend.json`, `blind/oordeel.json`: de blinde controle en het oordeel per koppeling.
