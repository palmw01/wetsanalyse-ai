"""De zoekvraag in woorden, per deel (`sjablonen.extern`, Sonar G4): een argument zonder beschrijving en de periode."""
from __future__ import annotations

from agent.sjablonen.extern import _periodedeel, _zoekdeel


def test_een_argument_zonder_beschrijving_heet_naar_zichzelf():
    assert _zoekdeel("jaargang", "2025", None, "") == "jaargang 2025"


def test_de_periode_in_woorden():
    assert _periodedeel({"tot": "maart 2025"}) == "tot en met maart 2025"
    assert _periodedeel({"vanaf": "2024"}) == "vanaf 2024"
    assert _periodedeel({"vanaf": "2024", "tot": "2025"}) == "van 2024 tot en met 2025"
    assert _periodedeel({"vanaf": "2025", "tot": "2025"}) == "in 2025"
    assert _periodedeel({}) == ""
