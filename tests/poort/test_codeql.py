"""CodeQL (`.github/workflows/codeql.yml`): de codeanalyse van GitHub, als rapport naast SonarQube Cloud.

Wat stil mis kan gaan: een taal die wegvalt (dan analyseert niets die code meer), een action op een tag in plaats van een
commit (SonarQube S8541), te ruime rechten voor de hele workflow, of de meetbestanden die toch geanalyseerd worden (die
zijn bewijs en worden niet gewijzigd). Alleen de standaardbibliotheek, zoals de andere poorttests.
"""
from __future__ import annotations

import re

from routeboek import WORTEL

TEKST = (WORTEL / ".github" / "workflows" / "codeql.yml").read_text(encoding="utf-8")


def test_drie_talen_zonder_build():
    talen = re.search(r"^\s*taal: \[(.*)\]\s*$", TEKST, re.M).group(1)
    assert {t.strip() for t in talen.split(",")} == {"python", "javascript-typescript", "actions"}
    assert "build-mode: none" in TEKST
    assert "queries: security-extended" in TEKST, "de standaardsuite overlapt met SonarQube en vond niets"


def test_een_push_breekt_de_wekelijkse_run_niet_af():
    assert "group: codeql-${{ github.event_name }}-${{ github.ref }}" in TEKST


def test_actions_op_een_commit():
    acties = re.findall(r"uses: (\S+)", TEKST)
    assert acties, "geen actions gevonden: dan toetst deze test niets"
    for actie in acties:
        assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", actie), f"niet op een commit vastgepind: {actie}"


def test_schrijfrecht_alleen_voor_de_analyse():
    kop = TEKST.partition("\njobs:\n")[0]
    assert re.search(r"^permissions:\n  contents: read\n", kop, re.M), "de workflow zelf mag alleen lezen"
    assert "security-events: write" in TEKST.partition("\njobs:\n")[2]


def test_de_meetbestanden_en_tests_blijven_buiten_de_analyse():
    for pad in ("docs/architectuur/metingen", '"**/tests/**"'):
        assert f"- {pad}" in TEKST, f"{pad} staat niet in paths-ignore"


def test_geen_verplichte_check():
    """CodeQL is een rapport: `poort` wacht er niet op (de workflow heeft daarom een paths-filter)."""
    poort = (WORTEL / ".github" / "workflows" / "poort.yml").read_text(encoding="utf-8")
    assert "codeql" not in poort.lower()
