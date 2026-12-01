"""De uitsluitingen van de dekking in `sonar-project.properties` (`sonar.coverage.exclusions`, plan-sonarqube.md G5).

Alleen eenmalige meetscripts in `tools/graph-qa/eval/` mogen er staan (besluit gebruiker 1 dec 2026): wat er niet meer
bestaat of buiten die map ligt, is een uitsluiting die stil dekking verbergt. Alleen de standaardbibliotheek.
"""
from __future__ import annotations

import re

from routeboek import WORTEL

PROPERTIES = (WORTEL / "sonar-project.properties").read_text(encoding="utf-8")


def _dekkingsuitsluitingen() -> list[str]:
    blok = re.search(r"^sonar\.coverage\.exclusions=\\\n((?:  .*\n)+)", PROPERTIES, re.M).group(1)
    return [r.strip().rstrip(",\\") for r in blok.splitlines()]


def test_elke_uitsluiting_is_een_bestaand_meetscript_in_eval():
    paden = _dekkingsuitsluitingen()
    assert paden, "geen uitsluitingen gelezen"
    for pad in paden:
        assert pad.startswith("tools/graph-qa/eval/") and "*" not in pad, f"{pad}: alleen losse meetscripts in eval/"
        assert (WORTEL / pad).is_file(), f"{pad} bestaat niet meer: haal de uitsluiting weg"


def test_de_uitsluitingen_hebben_een_reden():
    kop = PROPERTIES.partition("sonar.coverage.exclusions=")[0].rsplit("\n\n", 1)[-1]
    assert "besluit gebruiker" in kop and "bevroren" in kop
