"""De startactiviteiten (G8) in de skill tegen het register, de methode en de gegenereerde kopieën.

Het bestand is een build-input: de api, graph-qa en de werkplek krijgen het gegenereerd (`genereer_startactiviteiten.py`).
Een kopie die met de hand is bewerkt, of een advies dat een activiteit noemt die de methode niet kent, maakt het advies
op de werkgebiedpagina stil onjuist.
"""
from __future__ import annotations

import json
import re
import runpy

from routeboek import WORTEL

SKILL = WORTEL / ".claude" / "skills" / "wetsanalyse"
DATA = json.loads((SKILL / "references" / "startactiviteiten.json").read_text(encoding="utf-8"))
REGISTER = (SKILL / "references" / "bronnen.md").read_text(encoding="utf-8")
UITLEG = (WORTEL / "frontend" / "lib" / "wetsanalyseUitleg.ts").read_text(encoding="utf-8")
GEN = runpy.run_path(str(WORTEL / "tools" / "graph-qa" / "scripts" / "genereer_startactiviteiten.py"))


def test_de_bron_staat_in_het_register():
    for m in re.findall(r"M\d\d", DATA["bron"]):
        assert f"| {m} |" in REGISTER
    assert "| P27 |" in REGISTER and "startactiviteiten.json" in REGISTER


def test_de_activiteiten_zijn_die_van_de_methode_in_de_werkplek():
    """De deelactiviteiten met een code in de uitleg van de methode (1a–4b), en de hoofdactiviteiten 5 en 6."""
    codes = re.findall(r'code: "(\d[a-g])"', UITLEG)
    assert [a["code"] for a in DATA["activiteiten"]] == codes + ["5", "6"]


def test_elk_advies_noemt_alleen_activiteiten_van_de_methode():
    v = GEN["lees"]()
    alle = [a["code"] for a in DATA["activiteiten"]]
    for code, a in v["advies"].items():
        assert a["activiteiten"] and set(a["activiteiten"]) <= set(alle), code
        assert a["activiteiten"] == [c for c in alle if c in a["activiteiten"]], f"{code}: niet in methodevolgorde"


def test_de_kopieen_zijn_gegenereerd():
    for doel, inhoud in GEN["genereer"]().items():
        assert doel.read_text(encoding="utf-8") == inhoud, f"{doel} loopt uit de pas: draai genereer_startactiviteiten.py"
