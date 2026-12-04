"""F3 van ADR-020: `NIET_ALS_WET` en `document_in_bron` komen uit de tabel in `bronmodel.rang`, en weigeren precies wat
ze vóór F3 weigerden."""
from __future__ import annotations

import pytest

from agent.sjablonen import Onvulbaar, document_in_bron, vul
from agent.sjablonen.vullen import NIET_ALS_WET, RESULTAAT_BRONTYPE
from agent.tools.begrip_tools import AFGELEIDE_TOOL_NAMEN
from agent.tools.document_tools import DOCUMENT_TOOL_NAMEN

_DOC = "doc:0b5f1c2e-1111-2222-3333-444455556666"


def test_niet_als_wet_is_gelijk_aan_de_opsomming_van_voor_f3():
    assert NIET_ALS_WET == AFGELEIDE_TOOL_NAMEN | DOCUMENT_TOOL_NAMEN
    assert set(RESULTAAT_BRONTYPE) == NIET_ALS_WET


def _oud(invoer: dict) -> str:
    """De regel van vóór F3, letterlijk: het eerste `doc:`-id in een veld met vindplaatsen."""
    def ids(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("bepaling", "iri", "id", "bron") and isinstance(v, str):
                    yield v
                else:
                    yield from ids(v)
        elif isinstance(x, list):
            for v in x:
                yield v if isinstance(v, str) else None
                yield from ids(v)

    for veld in ("onderbouwing", "extern", "stukken"):
        for waarde in ids(invoer.get(veld)):
            if isinstance(waarde, str) and waarde.strip().lower().startswith("doc:"):
                return waarde.strip()
    return ""


_WAARDEN = [_DOC, f"{_DOC}:p3", f" {_DOC}:b2 ", "DOC:kapot", "doc:", "doc:xyz:p1", "kst-36123-3", "stb-2023-123",
            "ECLI:NL:HR:2020:1234", "kg:013:2026:4", "CELEX:32016R0679", "bwbt:BWBR0015703:2026-07-01_0:artikel:31",
            "urn:bwb:BWBR0004770:artikel:9", "jci1.3:c:BWBR0004770&artikel=9", "BWBR0004770", "", "  ", "zie doc:x",
            "document", "urn:jas:element:1"]


@pytest.mark.parametrize("waarde", _WAARDEN)
@pytest.mark.parametrize("vorm", [
    lambda w: {"onderbouwing": [{"bepaling": w, "van": "a", "tot": "b"}]},
    lambda w: {"extern": [{"id": w, "van_nr": 1, "tot_nr": 2}]},
    lambda w: {"stukken": [w]},
    lambda w: {"onderbouwing": [{"bepaling": "urn:bwb:BWBR0004770:artikel:9", "waarom": w}]},
])
def test_document_in_bron_weigert_precies_wat_het_weigerde(waarde, vorm):
    invoer = vorm(waarde)
    assert document_in_bron(invoer) == _oud(invoer)


def test_de_weigering_houdt_haar_code():
    with pytest.raises(Onvulbaar) as fout:
        vul("antwoord_duiding", {"kort_antwoord": "x", "onderbouwing": [{"bepaling": f"{_DOC}:p1"}]}, [])
    assert fout.value.code == "document_als_wettekst"
