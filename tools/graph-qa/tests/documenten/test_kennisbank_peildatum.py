"""De kennisbank met een peildatum (ADR-020 §7, F6): de poort vraagt de api met de peildatum van de beurt, een stuk dat
toen niet gold of intussen is ingetrokken komt terug met dat label, en de toelichting zegt het. Zonder afwijking blijft
het resultaat gelijk aan zonder peildatum."""
from __future__ import annotations

import json
from typing import Any

import httpx

from agent.document_read import DocumentReadApi
from agent.tool_execution import document_port
from agent.tools import document_tools as dt
from tests.documenten.test_kennisbank import KENNIS, KENNISSTUK, OUD, STUK, FakeKennisbank
from tests.fakes import make_settings


def _tool(naam: str, port: Any, **args) -> dict[str, Any]:
    return json.loads(dt.dispatch_document(naam, args, port))


def _treffer(document: str, **kennis) -> dict[str, Any]:
    return {"document_id": document, "titel": "Werkinstructie", "pagina": 1, "start": 0, "eind": 7, "tekst": "uitstel",
            "alle_termen": True, "kennisbank": {"versie": "1", "datum": "2026-01-15", "geldig_tot": None, **kennis}}


class _Port(FakeKennisbank):
    def zoek(self, vraag, documenten, limiet, *, kennisbank=False):
        uit = super().zoek(vraag, documenten, limiet, kennisbank=kennisbank)
        return {**uit, "peildatum": "2026-03-01"} if kennisbank else uit


def test_zoeken_labelt_wat_op_de_peildatum_niet_gold():
    port = _Port(kennis_treffers=[
        _treffer(OUD, geldig_vanaf="2026-01-15", ingetrokken_op="2026-06-01T10:00:00+00:00"),
        _treffer(STUK, geldig_vanaf="2026-06-01", op_peildatum="nee"),
        _treffer("22222222-3333-4444-8555-666666666666", op_peildatum="onbekend"),
        _treffer("33333333-4444-4555-8666-777777777777", geldig_vanaf="2026-01-01", op_peildatum="ja")])
    uit = _tool(dt.ZOEKEN, port, vraag="uitstel", scope="kennisbank")
    assert uit["zoekvraag"] == {"vraag": "uitstel", "scope": "kennisbank", "peildatum": "2026-03-01"}
    oud, nieuw, onbekend, geldt = uit["resultaten"]
    assert oud["ingetrokken"] == "2026-06-01" and "op_peildatum" not in oud and oud["geldig_vanaf"] == "2026-01-15"
    assert nieuw["op_peildatum"] == "nee" and onbekend["op_peildatum"] == "onbekend"
    assert "op_peildatum" not in geldt and "ingetrokken" not in geldt
    assert dt.PEILDATUM.format(peildatum="2026-03-01") in uit["toelichting"]


def test_zonder_afwijking_geen_zin_over_de_peildatum():
    port = _Port(kennis_treffers=[_treffer(STUK, geldig_vanaf="2026-01-01", op_peildatum="ja")])
    uit = _tool(dt.ZOEKEN, port, vraag="uitstel", scope="kennisbank")
    assert "Peildatum" not in uit["toelichting"]
    assert dt.peildatum_toelichting([{"op_peildatum": "nee"}], "") == ""


def test_de_lijst_noemt_een_ingetrokken_versie_die_toen_gold():
    ingetrokken = {**KENNISSTUK, "id": OUD, "status": "ingetrokken",
                   "kennisbank": {**KENNIS, "ingetrokken_op": "2026-06-01T10:00:00+00:00", "op_peildatum": "onbekend"}}
    port = FakeKennisbank(stukken=[KENNISSTUK, ingetrokken])
    port.peildatum = "2026-03-01"
    uit = _tool(dt.LIJST, port, scope="kennisbank")
    rijen = {r["id"]: r for r in uit["resultaten"]}
    assert rijen[OUD]["ingetrokken"] == "2026-06-01" and rijen[OUD]["op_peildatum"] == "onbekend"
    assert "Peildatum 2026-03-01" in uit["toelichting"]


def test_de_poort_vraagt_de_api_met_de_peildatum():
    gevraagd: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        gevraagd.append(request)
        if request.url.path.endswith("/kennisbank"):
            return httpx.Response(200, json=[])
        return httpx.Response(200, json={"vraag": "x", "treffers": []})

    settings = make_settings(wetsanalyse_api_url="http://api", wetsanalyse_api_token="t")
    port = DocumentReadApi(settings, "gebruiker-a", "g1", transport=httpx.MockTransport(handler))
    port.zoek("uitstel", [], 5, kennisbank=True)
    port.kennisbank()
    assert all("peildatum" not in r.url.params for r in gevraagd)
    port = DocumentReadApi(settings, "gebruiker-a", "g1", transport=httpx.MockTransport(handler))
    port.peildatum = "2026-03-01"
    gevraagd.clear()
    port.zoek("uitstel", [], 5, kennisbank=True)
    port.kennisbank()
    port.zoek("uitstel", ["d1"], 5)  # de eigen documenten kennen geen peildatum
    assert [r.url.params.get("peildatum") for r in gevraagd] == ["2026-03-01", "2026-03-01", None]


def test_de_peildatum_van_de_beurt_gaat_naar_de_poort():
    class B:
        documenten = FakeKennisbank()
        settings = make_settings()

    assert document_port(B, {"werkgebied_peildatum": "2026-03-01"}).peildatum == "2026-03-01"
    assert document_port(B, {}).peildatum == ""


def test_een_ingetrokken_versie_die_toen_gold_is_te_lezen():
    ingetrokken = {**KENNISSTUK, "status": "ingetrokken",
                   "kennisbank": {**KENNIS, "ingetrokken_op": "2026-06-01T10:00:00+00:00"}}
    uit = _tool(dt.LEZEN, FakeKennisbank(stukken=[ingetrokken]), document=STUK, van_pagina=1, tot_pagina=1)
    assert uit["status"] == "ok" and uit["document"]["kennisbank"]["ingetrokken"] == "2026-06-01"
