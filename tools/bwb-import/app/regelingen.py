"""De vaste lijst met regelingen die de importer altijd in de graaf zet (`regelingen.txt`, naast dit bestand).

De lijst staat in het image en niet in de bicep: een bicep-param komt pas binnen bij een infra-deploy, en die draait niet
bij elke uitrol (`deploy/azure` blijft ongewijzigd). Met de lijst hier komt een nieuwe regeling binnen met de volgende
uitrol van bwb-import: de graafwacht (`--alleen-bij-verlies`) peilt dezelfde lijst, ziet de nieuwe regeling als
ontbrekend en importeert. De BWB-id's uit de args (de job in de bicep) komen er aanvullend bij, zonder dubbelen.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

BESTAND = Path(__file__).with_name("regelingen.txt")
_BWB_ID = re.compile(r"^BWB[RV]\d{7}$")


class OngeldigeLijst(ValueError):
    """De vaste lijst is niet te lezen: een regel zonder geldig BWB-id, of een id dat twee keer staat."""


def vaste_lijst(pad: Path = BESTAND) -> list[str]:
    """De BWB-id's uit de lijst, in volgorde. Een fout in de lijst is een fout, geen stille kortere lijst."""
    uit: list[str] = []
    for nr, regel in enumerate(pad.read_text(encoding="utf-8").splitlines(), start=1):
        waarde = regel.split("#", 1)[0].strip()
        if not waarde:
            continue
        if not _BWB_ID.fullmatch(waarde):
            raise OngeldigeLijst(f"{pad.name}, regel {nr}: geen BWB-id: {waarde!r}")
        if waarde in uit:
            raise OngeldigeLijst(f"{pad.name}, regel {nr}: {waarde} staat er al")
        uit.append(waarde)
    return uit


def samen(vast: Iterable[str], extra: Iterable[str]) -> list[str]:
    """De vaste lijst plus de extra id's die er nog niet in staan, in die volgorde."""
    return list(dict.fromkeys([*vast, *extra]))
