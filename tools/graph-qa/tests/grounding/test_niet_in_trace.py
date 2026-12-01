"""Welke verwijzingen de trace niet draagt (`grounding._niet_in_trace`, Sonar G4): een BWB-id op zijn exacte id,
anders de verwijzing letterlijk."""
from __future__ import annotations

from agent.grounding import _niet_in_trace


def test_een_bwb_id_telt_exact_en_een_andere_verwijzing_letterlijk():
    trace = "BWBR0004770 artikel 9 van de Invorderingswet 1990"
    cited = ["BWBR0004770", "BWBR0001234", "artikel 9 van de Invorderingswet 1990", "artikel 10 van de Wet"]
    assert _niet_in_trace(cited, trace, {"BWBR0004770"}, set()) == ["BWBR0001234", "artikel 10 van de Wet"]
