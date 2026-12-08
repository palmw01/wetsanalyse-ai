"""De contracten van de regie langs het scenario (plan methode-gaten fase 4d, G11).

De regie start naast bronnen en annoteren ook de begrippen- en de regels-agent, zet haar stand per fase in
`werkvoortgang` (soort `regie`), en haar knop zegt of het plan de werkvolgorde volgt (`volgorde`). Zonder die velden is
een bevestiging byte-gelijk aan vroeger.
"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.delegatie_contracts import DelegatieStart
from app.gesprek_contracts import Bevestiging
from app.werkvoortgang_contracts import Soort


@pytest.mark.parametrize("opdracht", ["bronnen", "annoteren", "begrippen", "regels"])
def test_een_regie_start_elke_fase_van_de_regie(opdracht):
    d = DelegatieStart(werkgebied_id="w1", gesprek_id="g1", opdracht=opdracht, plan_id="0123456789abcdef")
    assert d.opdracht == opdracht


def test_een_subagent_is_geen_opdracht_van_een_regie():
    with pytest.raises(ValidationError):
        DelegatieStart(werkgebied_id="w1", gesprek_id="g1", opdracht="subagent", plan_id="0123456789abcdef")


def test_de_knop_draagt_de_volgorde_alleen_als_hij_hem_volgt():
    oud = Bevestiging(soort="regie", werkgebied_id="w1", aantal=2, plan_id="0" * 16, opdracht="annoteren")
    assert "volgorde" not in oud.model_dump()
    nieuw = Bevestiging(soort="regie", werkgebied_id="w1", aantal=1, plan_id="0" * 16, opdracht="begrippen",
                        volgorde=True)
    assert nieuw.model_dump()["volgorde"] is True and nieuw.model_dump()["opdracht"] == "begrippen"


def test_de_regie_heeft_een_eigen_soort_werkvoortgang():
    assert Soort("regie") == Soort.regie
