"""Zicht in productie op de ketens van een beurt: schakels, leemtes en de rang van de bronnen (plan kennis en retrieval).

*Wat verder bij een toptoepassing hoort*: per beurt het aantal schakels, leemtes en de rang van de bronnen als logveld,
met een paneel in Grafana. `beurtmeting.gemeten` geeft elk event aan een `Ketenteller` en zet `als_dict()` als `keten`
op de logregel `beurt_meting` en het `meting`-event. Alleen tellingen en namen uit de code, geen inhoud.

- **schakel**: een aanroep die een verbinding uit het plan (§3.3) volgt en iets vond. Welke tool welke verbinding legt,
  staat in `VERBINDINGEN`; een connectortool telt alleen met een doel (een bepaling of regeling), want zonder doel is
  het vrij zoeken, geen verbinding. *Noemt* (passage → bepaling) telt hier niet: het event draagt het argument
  `bepaling` van `zoek_in_document` niet.
- **leemte**: dezelfde aanroep die niets vond (de schakel bestaat niet, of de bron kent haar niet), en apart de
  leemteblokken van het antwoord (`leemteblokken`): wat het sjabloon zelf zegt niet te kunnen tonen.
- **rang**: per rang van ADR-020 (1 norm … 5 context) het aantal bronnen in de antwoordblokken, uit het veld `rang` dat
  de code op een blok zet (`bronmodel.rang`). Geen eigen tabel: zonder `rang` op het blok (een tekstantwoord, of een
  blok zonder rang) telt een bron niet mee. Elke bron één keer (op id of vindplaats).

Dit is geen pad (X3a): het zegt hoeveel schakels een beurt legde, niet welke route. Het is wel te tellen zonder het pad
te bouwen, en het laat zien hoe vaak Lex verbindingen volgt, hoe vaak die leeg zijn en op welke rang de antwoorden
rusten.
"""
from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

#: Per tool de verbinding die zij legt (plan §3.3). Elke tool staat in `tools.TOOLS`, elke verbinding in de ketenset
#: (`docs/lex-bench/bronketen/set.json`): `tests/denkproces/test_ketenmeting.py`.
VERBINDINGEN: dict[str, str] = {
    "follow_verwijzingen": "verwijst_naar",
    "verwijst_naar_deze": "verwijst_naar",
    "referenced_by": "verwijst_naar",
    "get_context": "verwijst_naar",
    "grondslagen": "berust_op",
    "geldigheid": "gewijzigd_door",
    "zoek_bekendmakingen": "gewijzigd_door",
    "zoek_uitspraken": "past_toe",
    "zoek_standpunten": "gaat_over",
}
#: Een tool die ook vrij zoekt: alleen een aanroep met een doel volgt een verbinding.
ALLEEN_MET_DOEL = frozenset({"zoek_bekendmakingen", "zoek_uitspraken", "zoek_standpunten"})
#: De rangen van ADR-020, als sleutels van het logveld (een getal als sleutel leest slecht in KQL).
RANGEN = ("1", "2", "3", "4", "5")


def _bronnen_met_rang(waarde: Any) -> Iterable[tuple[str, int]]:
    """Elke (sleutel, rang) in een antwoord: een dict met een gehele `rang` is een bron, met zijn id of vindplaats als
    sleutel."""
    if isinstance(waarde, Mapping):
        rang = waarde.get("rang")
        if isinstance(rang, int) and not isinstance(rang, bool):
            sleutel = waarde.get("id") or json.dumps(waarde.get("vindplaats") or waarde, sort_keys=True,
                                                     ensure_ascii=False, default=str)
            yield str(sleutel), rang
        for w in waarde.values():
            yield from _bronnen_met_rang(w)
    elif isinstance(waarde, list):
        for w in waarde:
            yield from _bronnen_met_rang(w)


class Ketenteller:
    """Telt uit de events van één beurt de schakels, de leemtes en de rang van de bronnen."""

    def __init__(self) -> None:
        self.schakels: Counter[str] = Counter()
        self.leemtes: Counter[str] = Counter()
        self.leemteblokken = 0
        self.rang: dict[str, int] = {}

    def zie(self, event: Mapping[str, Any]) -> None:
        soort = event.get("type")
        if soort == "tool_execution":
            self._aanroep(event)
        elif soort == "antwoord":
            self._antwoord(event.get("antwoord") or {})

    def _aanroep(self, event: Mapping[str, Any]) -> None:
        verbinding = VERBINDINGEN.get(str(event.get("tool") or ""))
        if verbinding is None or event.get("phase") != "end" or event.get("status") != "ok":
            return
        if event.get("tool") in ALLEEN_MET_DOEL and not event.get("doel"):
            return
        (self.schakels if event.get("aantal") else self.leemtes)[verbinding] += 1

    def _antwoord(self, antwoord: Mapping[str, Any]) -> None:
        # Het laatste antwoord van de beurt telt (een correctieronde vervangt het vorige).
        blokken = antwoord.get("blokken") or []
        self.leemteblokken = sum(1 for b in blokken if isinstance(b, Mapping) and b.get("soort") == "leemte")
        per_bron = dict(_bronnen_met_rang(blokken))
        telling = Counter(str(r) for r in per_bron.values())
        self.rang = {r: telling[r] for r in RANGEN if telling[r]}

    def als_dict(self) -> dict[str, Any]:
        return {
            "schakels": sum(self.schakels.values()),
            "leemtes": sum(self.leemtes.values()),
            "leemteblokken": self.leemteblokken,
            "per_verbinding": {v: {"gevonden": self.schakels[v], "leeg": self.leemtes[v]}
                               for v in sorted(set(self.schakels) | set(self.leemtes))},
            "rang": dict(self.rang),
        }
