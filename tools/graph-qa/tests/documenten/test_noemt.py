"""*Noemt* in de documenttools (plan kennis-retrieval X1b) en het signaal bij een vervallen artikel (X1c).

De api herkent de wetsverwijzingen bij het verwerken; de tools geven per treffer en per pagina de bepalingen die de
passage noemt, en `zoek_in_document` met `bepaling` de passages die een bepaling noemen. Een fictieve notitie noemt een
vervallen artikel (27a Iw) en een artikel dat de regeling niet meer kent (99 Iw): het resultaat zegt het, en het
denkproces ook.
"""
from __future__ import annotations

import json
from typing import Any

import httpx

from agent import spoorbronnen as sb
from agent.document_read import DocumentReadApi
from agent.tools import document_tools as dt
from tests.documenten.test_documenten import BIJLAGE, DOC, P1, P2, FakeDocumenten
from tests.documenten.test_kennisbank import KENNISSTUK, STUK, FakeKennisbank
from tests.fakes import make_settings

IW = "urn:bwb:BWBR0004770"
VERVALLEN = {"bepaling": f"{IW}:artikel:27a", "label": "artikel 27a Invorderingswet 1990", "status": "vervallen",
             "klopt_niet": True}
VERNUMMERD = {"regeling": IW, "label": "artikel 99 Invorderingswet 1990", "status": "niet_in_regeling",
              "klopt_niet": True}
GOED = {"bepaling": f"{IW}:artikel:25:lid:1", "label": "artikel 25, lid 1 Iw 1990", "status": "in_graaf"}


class Noemend(FakeKennisbank):
    """De poort met `noemt` op treffers en pagina's, en de omgekeerde zoekvraag."""

    def __init__(self, noemt=(VERVALLEN, VERNUMMERD, GOED, {**GOED, "bepaling": f"{IW}:artikel:9", "label": "artikel 9"}),
                 **kw):
        super().__init__(**kw)
        self._noemt = list(noemt)

    def zoek(self, vraag, documenten, limiet, *, kennisbank=False):
        antwoord = super().zoek(vraag, documenten, limiet, kennisbank=kennisbank)
        return {**antwoord, "treffers": [{**t, "noemt": self._noemt} for t in antwoord["treffers"]]}

    def paginas(self, document_id, van, tot):
        antwoord = super().paginas(document_id, van, tot)
        return {**antwoord, "paginas": [{**p, **({"noemt": [GOED]} if p["nummer"] == 2 else {})}
                                        for p in antwoord["paginas"]]}

    def noemt(self, bepaling, documenten, limiet, *, kennisbank=False):
        self.verzoeken.append(("noemt", (bepaling, tuple(documenten), limiet, kennisbank)))
        doc = STUK if kennisbank else DOC
        t = {"document_id": doc, "titel": "Notitie", "pagina": 2, "start": 0, "eind": 40, "tekst": P2[:40],
             "noemt": [VERVALLEN] if bepaling.endswith("27a") else [GOED]}
        if kennisbank:
            t["kennisbank"] = {"versie": "2026-1", "datum": "2026-01-15", "geldig_tot": None}
        return {"status": "ok", "bepaling": bepaling, "treffers": [t, {**t, "document_id": "vreemd"}],
                "volledig": limiet >= 3, "aantal": 3}


def _tool(naam: str, port: Any, **args) -> dict[str, Any]:
    return json.loads(dt.dispatch_document(naam, args, port))


def test_een_zoektreffer_noemt_hoogstens_een_paar_bepalingen_en_zegt_wat_niet_klopt() -> None:
    uit = _tool(dt.ZOEKEN, Noemend(), vraag="uitstel")
    [rij] = uit["resultaten"]
    assert rij["noemt"] == [
        {"bepaling": f"{IW}:artikel:27a", "label": "artikel 27a Invorderingswet 1990", "status": "vervallen"},
        {"regeling": IW, "label": "artikel 99 Invorderingswet 1990", "status": "niet_in_regeling"},
        {"bepaling": f"{IW}:artikel:25:lid:1", "label": "artikel 25, lid 1 Iw 1990"},
    ]
    assert rij["noemt_meer"] == 1
    assert uit["signalen"] == [dt.NOEMT_VERVALLEN]
    assert dt.NOEMT_UITLEG in uit["toelichting"] and dt.VERVALLEN in uit["toelichting"]


def test_zonder_verwijzing_is_het_resultaat_gelijk_aan_voor_x1b() -> None:
    gewoon = _tool(dt.ZOEKEN, FakeDocumenten(), vraag="uitstel")
    assert "noemt" not in gewoon["resultaten"][0] and "signalen" not in gewoon
    assert "noemt:" not in gewoon["toelichting"]
    zonder_signaal = _tool(dt.ZOEKEN, Noemend(noemt=[GOED]), vraag="uitstel")
    assert "signalen" not in zonder_signaal and dt.VERVALLEN not in zonder_signaal["toelichting"]
    assert dt.NOEMT_UITLEG in zonder_signaal["toelichting"]


def test_ook_in_de_kennisbank() -> None:
    uit = _tool(dt.ZOEKEN, Noemend(), vraag="uitstel", scope="kennisbank")
    assert uit["resultaten"][0]["noemt"][0]["status"] == "vervallen" and uit["signalen"] == [dt.NOEMT_VERVALLEN]
    assert uit["resultaten"][0]["kennisbank"] is True


def test_een_gelezen_pagina_noemt_haar_bepalingen() -> None:
    uit = _tool(dt.LEZEN, Noemend(), document=DOC)
    per = {r["pagina"]: r.get("noemt") for r in uit["resultaten"]}
    assert per == {1: None, 2: [{"bepaling": f"{IW}:artikel:25:lid:1", "label": "artikel 25, lid 1 Iw 1990"}]}
    assert "signalen" not in uit and dt.NOEMT_UITLEG in uit["toelichting"]
    assert P1 in json.dumps(uit, ensure_ascii=False)


def test_vanaf_een_bepaling_de_passages_die_haar_noemen() -> None:
    port = Noemend()
    uit = _tool(dt.ZOEKEN, port, bepaling=f"{IW}:artikel:27a", limit=2)
    assert port.verzoeken[-1] == ("noemt", (f"{IW}:artikel:27a", (DOC,), 2, False))
    # Een treffer buiten de bijlagen telt nooit, ook als de api hem gaf.
    assert [r["document"] for r in uit["resultaten"]] == [DOC]
    assert uit["zoekvraag"] == {"bepaling": f"{IW}:artikel:27a"}
    assert (uit["volledig"], uit["totaal"]) == (False, 3)
    assert uit["signalen"] == [dt.NOEMT_VERVALLEN] and "Er zijn 3 passages" in uit["toelichting"]
    kb = _tool(dt.ZOEKEN, port, bepaling=f"{IW}:artikel:25", scope="kennisbank")
    assert port.verzoeken[-1] == ("noemt", (f"{IW}:artikel:25", (), 10, True))
    # In de kennisbank scopet de api, zoals bij zoeken op woorden: elk stuk daar is voor iedereen.
    assert kb["resultaten"][0]["document"] == STUK and kb["resultaten"][0]["versie"] == "2026-1"
    assert kb["herkomst"] == dt.HERKOMST_KENNISBANK and "signalen" not in kb


def test_de_omgekeerde_vraag_weigert_wat_niet_kan() -> None:
    port = Noemend()
    for args, stuk in (({"bepaling": "artikel 25 Iw"}, "urn:bwb:"),
                       ({"bepaling": f"{IW}:artikel:25", "vraag": "uitstel"}, "niet met allebei"),
                       ({"bepaling": f"{IW}:artikel:25", "scope": "kennisbank", "document": DOC}, "zonder document"),
                       ({"bepaling": f"{IW}:artikel:25", "document": "9e8d7c6b-5a49-4382-a716-151413121110"},
                        "hoort niet bij")):
        uit = _tool(dt.ZOEKEN, port, **args)
        assert uit["status"] == "error" and stuk in uit["melding"], args
    assert _tool(dt.ZOEKEN, FakeDocumenten(), bepaling=f"{IW}:artikel:25")["reden"] == "documenten_api_niet_ingesteld"
    assert _tool(dt.ZOEKEN, port)["melding"] == dt.GEEN_VRAAG


def test_de_omgekeerde_vraag_zonder_treffers_of_bijlagen() -> None:
    class Leeg(Noemend):
        def noemt(self, bepaling, documenten, limiet, *, kennisbank=False):
            return {"status": "ok", "treffers": [], "volledig": True, "aantal": 0}

    uit = _tool(dt.ZOEKEN, Leeg(), bepaling=f"{IW}:artikel:25")
    assert uit["aantal"] == 0 and "noemt deze bepaling letterlijk" in uit["toelichting"]
    geen = _tool(dt.ZOEKEN, Noemend(bijlagen=[{**BIJLAGE, "status": "verwerken"}]), bepaling=f"{IW}:artikel:25")
    assert geen["toelichting"] == "Geen leesbare eigen documenten in dit gesprek."

    class Kapot(Noemend):
        def noemt(self, *_a, **_k):
            return {"status": "unavailable", "reden": "documenten_api_onbereikbaar"}

    assert _tool(dt.ZOEKEN, Kapot(), bepaling=f"{IW}:artikel:25")["reden"] == "documenten_api_onbereikbaar"


def test_het_denkproces_zegt_het_signaal() -> None:
    data = json.loads(dt.dispatch_document(dt.ZOEKEN, {"vraag": "uitstel"}, Noemend()))
    regel = sb.uitkomstregel(dt.ZOEKEN, {"vraag": "uitstel"}, {"status": "ok", "aantal": 1}, data)
    assert regel == "1 gevonden; een passage noemt een bepaling die vervallen of vernummerd is"
    assert sb.uitkomstregel(dt.ZOEKEN, {}, {"status": "error", "foutcode": "documenten_uit"},
                            {"signalen": ["noemt_vervallen"]}) == "niet beschikbaar in deze omgeving"


def test_de_adapter_vraagt_de_route_van_de_api() -> None:
    gezien = []

    def handler(request: httpx.Request) -> httpx.Response:
        gezien.append(request.url)
        return httpx.Response(200, json={"bepaling": "x", "treffers": [], "volledig": True, "aantal": 0})

    settings = make_settings(wetsanalyse_api_url="http://api", wetsanalyse_api_token="geheim")
    api = DocumentReadApi(settings, "u1", "g1", transport=httpx.MockTransport(handler))
    assert api.noemt(f"{IW}:artikel:25", [DOC], 5)["status"] == "ok"
    assert api.noemt(f"{IW}:artikel:25", [], 5, kennisbank=True)["aantal"] == 0
    assert gezien[0].path == "/v1/documenten/noemt" and gezien[0].params.get_list("document") == [DOC]
    assert gezien[1].params["kennisbank"] == "true" and "document" not in gezien[1].params


def test_noemt_veld_slaat_lege_items_over_en_kort_een_label_in() -> None:
    assert dt.noemt_veld({"noemt": [{"status": "in_graaf"}, "raar"]}, 3) == {}
    lang = dt.noemt_veld({"noemt": [{"label": "x" * 300, "status": "afgeleid", "bepaling": f"{IW}"}]}, 3)
    assert len(lang["noemt"][0]["label"]) == 120 and lang["noemt"][0]["status"] == "afgeleid"
    assert KENNISSTUK["id"] == STUK
