# Detectoren P24 – annotatiemeting zonder model (2 dec 2026)

**Wat:** de detectorwijzigingen van #2015 (leesregels uit Lokin en de Aanwijzingen, P24): `jas.afleiding.gelijkstelling`
v3 (*wordt (niet) gerekend tot*), nieuw `jas.voorwaarde.inversie` en `jas.voorwaarde.bij_handeling`, met de verklaringen en
profiel 05. De PR vroeg na de uitrol een annotatiemeting (P20).

**Hoe:** `python -m eval.detector_audit` op de stand vóór (`fcc8484d`) en na de bundel met #2015 (`3eabab67`, bundel #2027),
met `--vergelijk`. Zonder model, met de echte parser (spaCy 3.8, `nl_core_news_md` 3.8.0), op referentieset v1 en de
conceptcasussen als diagnostiek. 0 tokens. De vergelijking staat in [`vergelijking.json`](vergelijking.json) (alleen de
casussen die veranderden).

**Uitkomst:**
- De scenario's S0–S2 zijn gelijk: dezelfde kandidaten, dezelfde gedekte ankers, geen verloren anker.
- Twee nieuwe kandidaten, allebei in casussen die als diagnostiek meetellen (niet in v1):
  - LI-D3: "Is de betalingstermijn zes weken en is de dagtekening 15 maart", Voorwaarde (`jas.voorwaarde.inversie`);
  - UBT11: "Bij toepassing van het tweede lid", Voorwaarde (`jas.voorwaarde.bij_handeling`).
- IW03: dezelfde kandidaten, maar een andere invoer voor de classifier: de uitleg die met een vondst meegaat
  (`verklaringen.yaml`, *wordt (niet) gerekend tot* en de toelichting bij een fictie) is anders.

**Wat dit niet meet:** of het model op IW03 en de twee nieuwe kandidaten anders classificeert. Dat vraagt een run met het
model, en annotatieruns spreiden sterk (zie het meetlogboek); één run zegt daar weinig. Niet gedaan.
