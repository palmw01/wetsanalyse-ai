"""Synchrone leesadapter voor de eigen documenten van de gebruiker (ADR-019 fase 2, `DocumentPort`).

Lex leest een document altijd bij de api: graph-qa heeft geen eigen opslag en geen eigen databaseverbinding (D1). De
actor is de gebruiker van de beurt (`X-User-Id`), nooit een toolargument, dus de api scopet vanzelf: het document van een
ander is daar een 404 (`document_bestaat_niet`). Daarbovenop toetst de tool dat een document bij het gesprek hoort
(`bijlagen`, D4): een vreemd id gaat nooit naar de api. Net als `regel_read.RegelReadApi`: fouten zijn nooit lege
resultaten, en het agent-token mag hier alleen lezen (`api/app/agent_toegang.py`).

De routes: `GET /v1/documenten?gesprek_id=&met_werkgebied=true` (de bijlagen, met hun stand: de gekoppelde documenten
en die gedeeld zijn in het werkgebied van het gesprek, plan fase 5, 5e), `GET /v1/documenten/{id}/paginas` (de canonieke tekst per pagina, hoogstens 50 per verzoek) en `GET /v1/documenten/zoek`
(fulltext, met de vindplaats `doc:<id>:p<n>` per treffer en de bepalingen die de passage noemt), `GET
/v1/documenten/noemt` (de passages die een bepaling noemen, plan kennis-retrieval X1b), en `GET /v1/documenten/{id}/paginas/{n}/beeld` (het beeld
van een pagina als PNG, voor `bekijk_pagina`). De kennisbank (plan fase 5, 5f): `GET /v1/kennisbank` (de geldende stukken,
voor iedereen) en zoeken met `kennisbank=true`; een stuk lezen gaat langs dezelfde routes als een eigen document.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import quote

import httpx

from .annotatie_read import _detail
from .config import Settings
from .wetsanalyse_api import TIMEOUT

#: Zoveel pagina's geeft de api in één verzoek (`documenten_store.MAX_PAGINAS_PER_VERZOEK`).
MAX_PAGINAS_PER_VERZOEK = 50


class DocumentReadApi:
    """De adapter op de api. `gesprek_id` is het gesprek van de beurt (de bijlagen); `al_gelezen` hoeveel documenttekst
    deze beurt al las (`lees_document`, het budget per beurt, D7)."""

    def __init__(self, settings: Settings, user_id: str = "", gesprek_id: str = "", *, al_gelezen: int = 0,
                 transport=None):
        self.settings = settings
        self.user_id = user_id
        self.gesprek_id = gesprek_id
        self.al_gelezen = al_gelezen
        self.al_bekeken = 0
        self.transport = transport
        self._bijlagen: dict[str, Any] | None = None
        self._kennisbank: dict[str, Any] | None = None
        #: De peildatum van de beurt (ADR-020 §7, X4c; JJJJ-MM-DD of leeg): de kennisbank geeft dan ook een ingetrokken
        #: versie die toen gold, en elk stuk zegt of het toen gold (`op_peildatum`).
        self.peildatum = ""

    def _request(self, method: str, path: str, data: dict[str, Any], sleutel: str = "", *,
                 png: bool = False) -> dict[str, Any]:
        """`sleutel`: zet het antwoord onder die sleutel (een lijst of een document met een eigen `status`). `png`: het
        antwoord is een PNG (het paginabeeld), onder `png` als bytes."""
        if not self.settings.wetsanalyse_api_url or not self.settings.wetsanalyse_api_token:
            return {"status": "unavailable", "volledig": False, "reden": "documenten_api_niet_ingesteld"}
        if not self.user_id:
            return {"status": "unavailable", "volledig": False, "reden": "documenten_gebruikerscontext_ontbreekt"}
        try:
            with httpx.Client(timeout=TIMEOUT, transport=self.transport) as client:
                response = client.request(
                    method, self.settings.wetsanalyse_api_url.rstrip("/") + "/v1" + path,
                    headers={"Authorization": f"Bearer {self.settings.wetsanalyse_api_token}",
                             "X-User-Id": self.user_id}, params=data)
                response.raise_for_status()
                if png:
                    if response.headers.get("content-type", "").split(";")[0] != "image/png" \
                            or not response.content.startswith(b"\x89PNG"):
                        raise ValueError("geen png")
                    return {"status": "ok", "png": response.content}
                result = response.json()
                if sleutel:
                    return {"status": "ok", sleutel: result}
                if not isinstance(result, dict):
                    raise ValueError("ongeldig documentantwoord")
                return {"status": "ok", **result}
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            detail = _detail(exc.response) if status in (400, 409, 422) else ""
            return {**({"detail": detail} if detail else {}),
                    "status": "invalid_request" if status in (400, 404, 409, 422) else "unavailable", "volledig": False,
                    "reden": ("document_bestaat_niet" if status == 404 else
                              "document_niet_klaar" if status == 409 else
                              "ongeldige_argumenten" if status in (400, 422) else
                              "documenten_niet_toegestaan" if status in (401, 403) else f"documenten_api_{status}"),
                    "http_status": status}
        except (httpx.HTTPError, ValueError):
            return {"status": "unavailable", "volledig": False, "reden": "documenten_api_onbereikbaar"}

    def bijlagen(self) -> dict[str, Any]:
        """De documenten van het gesprek, één keer per poort gelezen (een beurt maakt per aanroep een poort): de gekoppelde
        en die gedeeld zijn in het werkgebied van het gesprek (5e). Het werkgebied leidt de api af uit het gesprek, niet
        uit een argument: een beurt kan geen ander werkgebied noemen."""
        if self._bijlagen is None:
            if not self.gesprek_id:
                self._bijlagen = {"status": "ok", "documenten": []}
            else:
                self._bijlagen = self._request("GET", "/documenten", {"gesprek_id": self.gesprek_id[:64],
                                                                 "met_werkgebied": "true"}, "documenten")
        return self._bijlagen

    def kennisbank(self) -> dict[str, Any]:
        """De geldende stukken van de kennisbank (5f), één keer per poort gelezen: voor iedereen dezelfde, los van het
        gesprek."""
        if self._kennisbank is None:
            self._kennisbank = self._request("GET", "/kennisbank", {"peildatum": self.peildatum} if self.peildatum
                                             else {}, "documenten")
        return self._kennisbank

    def paginas(self, document_id: str, van: int, tot: int) -> dict[str, Any]:
        return self._request("GET", "/documenten/" + quote(document_id, safe="") + "/paginas", {"van": van, "tot": tot})

    def beeld(self, document_id: str, pagina: int) -> dict[str, Any]:
        """Het beeld van één pagina als PNG (ADR-019 fase 6): `{"status": "ok", "png": bytes}`."""
        return self._request("GET", "/documenten/" + quote(document_id, safe="") + "/paginas/" + str(int(pagina))
                             + "/beeld", {}, png=True)

    def zoek(self, vraag: str, documenten: list[str], limiet: int, *, kennisbank: bool = False) -> dict[str, Any]:
        """Zoeken in de genoemde documenten, of met `kennisbank` in de geldende stukken van de kennisbank."""
        data: dict[str, Any] = {"q": vraag[:500], "limiet": limiet}
        if kennisbank:
            data["kennisbank"] = "true"
            if self.peildatum:
                data["peildatum"] = self.peildatum
        else:
            data["document"] = documenten
        return self._request("GET", "/documenten/zoek", data)

    def noemt(self, bepaling: str, documenten: list[str], limiet: int, *, kennisbank: bool = False) -> dict[str, Any]:
        """De passages die een bepaling noemen (plan kennis-retrieval X1b), in de genoemde documenten of met `kennisbank`
        in de geldende stukken van de kennisbank."""
        data: dict[str, Any] = {"bepaling": bepaling[:300], "limiet": limiet}
        if kennisbank:
            data["kennisbank"] = "true"
        else:
            data["document"] = documenten
        return self._request("GET", "/documenten/noemt", data)
