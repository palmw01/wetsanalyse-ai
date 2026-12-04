"""Toolreview X5 V6: `taakagent` staat alleen in het voorvoegsel van een beurt met een werkgebied.

Elke taak van de deelvragen-, begrippen- en annotatie-agent gaat over een werkgebied. Zonder werkgebied kostte het
schema ≈ 0,6k tokens per ronde. `werkgebied` (samenstellen) blijft in elke beurt: zonder werkgebied begin je daar.
"""
from __future__ import annotations

from agent.agentvorm import agent_voor
from agent.overdracht import OVERDRACHT, voor
from tests.fakes import make_settings


def _namen(profiel: str, werkgebied: bool) -> set[str]:
    return {s["name"] for s in agent_voor(profiel).toolschemas(make_settings(), None, None, werkgebied=werkgebied)}


def test_taakagent_alleen_met_een_werkgebied():
    for profiel in ("centraal", "centraal_breed"):
        assert "taakagent" in _namen(profiel, True)
        zonder = _namen(profiel, False)
        assert "taakagent" not in zonder and "regie_plan" not in zonder
        assert "werkgebied" in zonder, "samenstellen kan zonder werkgebied"


def test_de_overdrachten_van_het_werkgebied():
    assert {n for n, o in OVERDRACHT.items() if o.werkgebied} == {"taakagent", "regie_plan"}
    assert "taakagent" not in voor("centraal", werkgebied=False)
