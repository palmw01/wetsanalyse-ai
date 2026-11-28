"""De meting telt een weigering op de functie die haar gooit (`nodes.sjabloon.redencode`): bij de blokken `extern` is
dat `extern.blokken`, ook nu het toetsen per aanwijzing in een hulpfunctie staat (refactor van 28 nov 2026)."""
from __future__ import annotations

import pytest

from agent.nodes.sjabloon import redencode
from agent.sjablonen import Onvulbaar, extern


@pytest.mark.parametrize("items", [
    [{"id": "geen-id", "van_nr": 1, "tot_nr": 1}],                                              # één fout
    [{"id": "geen-id", "van_nr": 1, "tot_nr": 1}, {"id": "ook-niet", "van_nr": 2, "tot_nr": 1}],  # meer fouten
    "geen lijst",                                                                                # de vorm
])
def test_een_weigering_komt_uit_extern_blokken(items):
    with pytest.raises(Onvulbaar) as fout:
        extern.blokken(items, [])
    assert redencode(fout.value) == "extern.blokken"


def test_in_een_rapport_gaan_de_fouten_naar_overgeslagen_zonder_weigering():
    overgeslagen: list[str] = []
    assert extern.blokken([{"id": "geen-id", "van_nr": 1, "tot_nr": 1}], [], overgeslagen=overgeslagen) == []
    assert len(overgeslagen) == 1 and "'geen-id' is geen id" in overgeslagen[0]
