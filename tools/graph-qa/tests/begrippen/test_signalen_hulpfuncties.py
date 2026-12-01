"""De signalen uit definities, per hulpfunctie (Sonar G4): een gebruik buiten een bekend bereik en een homoniem.

Zonder taalmodel: de manifest- en taalobjecten zijn kale namespaces met alleen de velden die de signalen lezen.
"""
from __future__ import annotations

from types import SimpleNamespace

from agent.begrippen_pipeline.model import Hypothese, Polariteit, Sterkte
from agent.begrippen_pipeline.signalen import _gebruik_signalen, _homoniemen


def _term(term, anker, bron_iri, omvat=lambda iri: True, formule=""):
    return SimpleNamespace(term=term, anker=anker, bron_iri=bron_iri,
                           bereik=SimpleNamespace(omvat=omvat, formule=formule))


def test_een_gebruik_zonder_bekend_bereik_is_onbeslist():
    gebruik = SimpleNamespace(element_id="e2", bron_iri="urn:b2", tekst="termijn")
    manifest = SimpleNamespace(formuleringen=[gebruik], formulering=lambda eid: gebruik)
    taal = {"e2": SimpleNamespace(term="termijn", beperkt=False)}

    [signaal] = _gebruik_signalen(manifest, taal, _term("termijn", "e1", "urn:b1", omvat=lambda iri: None))
    assert signaal.hypothese == Hypothese.ZELFDE_BETEKENIS and (signaal.van, signaal.naar) == ("e1", "e2")
    assert signaal.bewijs.code == "BEREIK_ONBEKEND"
    assert signaal.bewijs.polariteit == Polariteit.ONBESLIST and signaal.bewijs.sterkte == Sterkte.ZWAK
    assert signaal.bewijs.fragment == "termijn (bereik onbekend)"


def test_dezelfde_term_elders_anders_gedefinieerd_is_een_homoniem():
    a, b = _term("termijn", "e1", "urn:b1"), _term("termijn", "e3", "urn:b3")
    [signaal] = _homoniemen([a, b, _term("aanslag", "e4", "urn:b4")])
    assert (signaal.van, signaal.naar) == ("e1", "e3")
    assert signaal.bewijs.code == "ANDERE_DEFINITIE" and signaal.bewijs.polariteit == Polariteit.TEGEN
    # Dezelfde bron is geen homoniem.
    assert _homoniemen([a, _term("termijn", "e5", "urn:b1")]) == []
