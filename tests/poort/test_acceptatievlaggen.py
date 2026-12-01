"""De vlaggen die alleen op acceptatie mogen, staan in `azure-infra.yml` achter precies één conditie.

De guards in `poort.yml` toetsten per vlag of het woord `acceptatie` in de regel stond. Een omgekeerde conditie
(`!= "acceptatie"`) of een commentaar met dat woord kwam er zo doorheen, en dan zet de volgende productie-deploy de api
publiek of de werkplaats aan (review ronde 2, 29 nov 2026). Nu doet `scripts/acceptatievlaggen.py` het, op één vorm.
"""
from __future__ import annotations

import importlib.util

import pytest

from routeboek import WORTEL

_spec = importlib.util.spec_from_file_location("acceptatievlaggen", WORTEL / "scripts" / "acceptatievlaggen.py")
vlaggen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vlaggen)

ACC = '[ "${{ inputs.omgeving }}" = "acceptatie" ] && '


def test_de_workflow_houdt_zich_eraan():
    assert vlaggen.fouten(vlaggen.WORKFLOW.read_text(encoding="utf-8")) == []


def test_elke_vlag_staat_ook_echt_in_de_workflow():
    """Anders toetst de lijst iets wat er niet meer is, en ziet niemand een hernoemde vlag."""
    tekst = vlaggen.WORKFLOW.read_text(encoding="utf-8")
    assert all(f"args+=({v})" in tekst for v in vlaggen.VLAGGEN)


def test_de_poort_draait_het_script():
    assert "run: python3 scripts/acceptatievlaggen.py" in (WORTEL / ".github/workflows/poort.yml").read_text("utf-8")


@pytest.mark.parametrize("regel", [
    f"          {ACC}args+=(--api-extern)",
    f"          {ACC}args+=(--werkplaats)",
    f'          {ACC}[ "${{{{ inputs.graphdb_proxy }}}}" = "true" ] && args+=(--graphdb-proxy-extern)',
    "          # --api-extern staat hieronder achter de conditie",
])
def test_de_vaste_vorm_mag(regel):
    assert vlaggen.fouten(regel) == []


@pytest.mark.parametrize("regel", [
    # De omgekeerde conditie: met de oude toets ("acceptatie" in de regel) groen, en precies verkeerd.
    '          [ "${{ inputs.omgeving }}" != "acceptatie" ] && args+=(--api-extern)',
    "          args+=(--api-token-login)  # alleen bedoeld voor acceptatie",
    f"          {ACC}true; args+=(--skill-regels)",
    f"          {ACC}args+=(--contenttoets) || args+=(--relatie-voorstellen)",
    '          vlag="--werkplaats"  # acceptatie',
    f"          {ACC}args+=(--graphdb-proxy-extern)",
    '          [ "${{ inputs.omgeving }}" = "productie" ] || args+=(--api-extern)  # acceptatie',
])
def test_een_andere_vorm_faalt(regel):
    assert vlaggen.fouten(regel), regel


def test_main_meldt_wat_er_mis_is(monkeypatch, tmp_path, capsys):
    workflow = tmp_path / "azure-infra.yml"
    monkeypatch.setattr(vlaggen, "WORKFLOW", workflow)
    workflow.write_text(f"          {ACC}args+=(--api-extern)\n", encoding="utf-8")
    assert vlaggen.main() == 0
    assert capsys.readouterr().out.startswith(f"ok - {len(vlaggen.VLAGGEN)} acceptatievlaggen")
    workflow.write_text("          args+=(--api-extern)\n", encoding="utf-8")
    assert vlaggen.main() == 1
    uit = capsys.readouterr().out
    assert "azure-infra.yml:1: `--api-extern` zonder de vaste acceptatie-conditie" in uit and "Schrijf het als" in uit
