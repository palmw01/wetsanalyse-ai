"""De snelle pre-push-poort (`scripts/snelle_poort.sh`): de registertests van wat je raakt, ook met SKIP_HOOK=1.

Wat stil mis kan gaan: een test die hernoemd of verplaatst is en uit de lijst valt (de laag toetst dan niets meer), of een
hook die de snelle laag niet meer aanroept of hem met SKIP_HOOK=1 alsnog overslaat. Alleen de standaardbibliotheek.
"""
from __future__ import annotations

import re

from routeboek import WORTEL

SCRIPT = (WORTEL / "scripts" / "snelle_poort.sh").read_text(encoding="utf-8")
HOOK = (WORTEL / ".githooks" / "pre-push").read_text(encoding="utf-8")


def _lijst(naam: str) -> list[str]:
    blok = re.search(rf"^{naam}=\((.*?)^\)", SCRIPT, re.S | re.M)
    assert blok, f"{naam} niet gevonden"
    return [r.strip().strip('"') for r in blok.group(1).splitlines() if r.strip() and not r.strip().startswith("#")]


def test_elk_pad_in_de_lijsten_bestaat():
    for naam, map_ in (("GRAPH_QA_TESTS", "tools/graph-qa"), ("API_TESTS", "api"), ("FRONTEND_TESTS", "frontend")):
        paden = _lijst(naam)
        assert paden, naam
        for pad in paden:
            assert (WORTEL / map_ / pad).exists(), f"{naam}: {pad} bestaat niet meer in {map_}"
    for test in _lijst("GRAPH_QA_NIET"):
        bestand, _, functie = test.partition("::")
        assert f"def {functie}(" in (WORTEL / "tools/graph-qa" / bestand).read_text(encoding="utf-8"), test


def test_de_hook_draait_de_snelle_poort_voor_skip_hook_en_alleen_alles_slaat_hem_over():
    snel = HOOK.index('| scripts/snelle_poort.sh')
    overslaan = HOOK.index('if [ -n "${SKIP_HOOK:-}" ]')
    assert snel < overslaan, "SKIP_HOOK=1 mag alleen de volle suites overslaan, niet de snelle poort"
    alles = HOOK.index('"${SKIP_HOOK:-}" = "alles"')
    assert alles < snel
    assert HOOK.count("exit 0") >= 3 and "SKIP_HOOK=alles" in HOOK
