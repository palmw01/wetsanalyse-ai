"""Elke workflow begrenst het `GITHUB_TOKEN` zelf, bovenaan (CodeQL `actions/missing-workflow-permissions`).

Zonder een `permissions`-blok krijgt een job de standaardrechten van de repo, en die kunnen schrijven. Een job met een
eigen blok was al begrensd, maar een nieuwe job zonder blok (de `deploy`-jobs in de publish-workflows, dec 2026) viel
erdoorheen. Daarom staat het blok op workflowniveau, op alleen lezen; een job die meer nodig heeft, zegt dat zelf.
Alleen de standaardbibliotheek, zoals de andere poorttests.
"""
from __future__ import annotations

import re

from routeboek import WORTEL

WORKFLOWS = sorted((WORTEL / ".github" / "workflows").glob("*.yml"))

#: Workflows die bovenaan meer dan lezen mogen, met de reden. Een nieuwe uitzondering hoort hier met een reden bij.
RUIMER = {
    # Zet auto-merge aan op een Dependabot-PR; dat vraagt schrijfrecht op de inhoud en de PR.
    "dependabot-auto-merge.yml": {"contents: write", "pull-requests: write"},
}


def _kop(tekst: str) -> str:
    """Alles vóór `jobs:`: daar staat het blok dat voor de hele workflow geldt."""
    return tekst.partition("\njobs:\n")[0]


def _rechten(kop: str) -> set[str] | None:
    m = re.search(r"^permissions:(.*)$((?:\n  .*)*)", kop, re.M)
    if m is None:
        return None
    if m.group(1).strip():  # `permissions: {}` of `permissions: read-all`
        return {m.group(1).strip()}
    return {regel.strip() for regel in m.group(2).splitlines() if regel.strip() and not regel.strip().startswith("#")}


def test_er_zijn_workflows():
    assert len(WORKFLOWS) > 5, "geen workflows gevonden: dan toetst deze test niets"


def test_elke_workflow_begrenst_het_token_bovenaan():
    zonder = [w.name for w in WORKFLOWS if _rechten(_kop(w.read_text(encoding="utf-8"))) is None]
    assert not zonder, f"geen `permissions` op workflowniveau: {zonder}"


def test_bovenaan_alleen_lezen():
    for w in WORKFLOWS:
        rechten = _rechten(_kop(w.read_text(encoding="utf-8")))
        toegestaan = RUIMER.get(w.name, {"contents: read"})
        assert rechten is not None and rechten <= toegestaan | {"{}"}, f"{w.name}: bovenaan {rechten}"


def test_de_tekst_herkent_een_ontbrekend_blok():
    assert _rechten("name: x\non: push\n") is None
    assert _rechten("name: x\npermissions:\n  contents: read\n") == {"contents: read"}
    assert _rechten("permissions: {}\n") == {"{}"}
