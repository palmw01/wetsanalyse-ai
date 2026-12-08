"""De werkgebiedtoets volgt de kwaliteitsrubriek (G5, plan methode-gaten fase 3 §5, K5).

`references/kwaliteit.md` in de skill wetsanalyse noemt de aspecten van de rubriek in een tabel; de toets
(`api/app/werkgebied_toets.ASPECTEN`) geeft per aspect een oordeel. Verandert de rubriek (een aspect erbij, eruit,
hernoemd of in een andere volgorde), dan wordt deze test rood en hoort de toets mee te veranderen. Statisch gelezen,
zonder de api te importeren.
"""
from __future__ import annotations

import ast
import re

from routeboek import WORTEL

RUBRIEK = WORTEL / ".claude" / "skills" / "wetsanalyse" / "references" / "kwaliteit.md"
TOETS = WORTEL / "api" / "app" / "werkgebied_toets.py"


def _rubriek() -> list[str]:
    """De eerste kolom van de tabel onder de kop `| Aspect | …`, tot de eerste regel die geen tabelrij is."""
    regels = RUBRIEK.read_text(encoding="utf-8").splitlines()
    start = next(i for i, r in enumerate(regels) if re.match(r"\|\s*Aspect\s*\|", r))
    uit = []
    for r in regels[start + 2:]:
        if not r.startswith("|"):
            break
        uit.append(r.strip("|").split("|")[0].strip())
    return uit


def _toets() -> list[str]:
    boom = ast.parse(TOETS.read_text(encoding="utf-8"))
    for knoop in boom.body:
        doel = getattr(knoop, "target", None) if isinstance(knoop, ast.AnnAssign) else None
        if isinstance(knoop, ast.Assign):
            doel = knoop.targets[0]
        if getattr(doel, "id", "") == "ASPECTEN":
            return [naam for _sleutel, naam, _toetst in ast.literal_eval(knoop.value)]
    raise AssertionError("ASPECTEN staat niet in api/app/werkgebied_toets.py")


def test_de_toets_heeft_de_aspecten_van_de_rubriek():
    rubriek, toets = _rubriek(), _toets()
    assert len(rubriek) == 10, rubriek
    assert toets == rubriek, (
        "De aspecten van de werkgebiedtoets wijken af van de kwaliteitsrubriek (references/kwaliteit.md): "
        f"rubriek {rubriek}, toets {toets}. Pas werkgebied_toets.ASPECTEN aan, met een oordeel per aspect.")
