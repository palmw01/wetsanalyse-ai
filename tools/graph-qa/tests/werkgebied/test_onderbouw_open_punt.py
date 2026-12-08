"""De onderbouwing van een lezing (G12, plan methode-gaten fase 5d): de client van graph-qa post haar naar de route die
alleen toevoegt. Tegen de échte client: pad, methode en payload op de grens. De leesronde (5e) gebruikt dit."""

from __future__ import annotations

import asyncio
import json

import httpx

from agent.wetsanalyse_api import WetsanalyseApi
from fakes import make_settings


def test_de_onderbouwing_gaat_naar_de_route_die_alleen_toevoegt():
    verzoeken: list[httpx.Request] = []

    def api(request: httpx.Request) -> httpx.Response:
        verzoeken.append(request)
        return httpx.Response(200, json={"id": "p/1", "revisie": 4})

    client = WetsanalyseApi(make_settings(wetsanalyse_api_url="http://api:3000",
                                          wetsanalyse_api_token="t", qa_api_token="q"), "jurist")
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(api))
    onderbouwing = {"lezing": "A", "bronnen": [{"soort": "jurisprudentie", "vindplaats": "ECLI:NL:HR:2020:1",
                                                "passage": "Het telt mee."}]}

    async def draai():
        try:
            return await client.onderbouw_open_punt("wg1", "p/1", onderbouwing)
        finally:
            await client.aclose()

    assert asyncio.run(draai()) == {"id": "p/1", "revisie": 4}
    verzoek, = verzoeken
    assert verzoek.method == "POST"
    assert verzoek.url.raw_path.decode() == "/v1/werkgebieden/wg1/open-punten/p%2F1/onderbouwing"
    assert json.loads(verzoek.content) == onderbouwing
    assert verzoek.headers["X-User-Id"] == "jurist"
