"""De adapter praat met Azure Foundry zoals Foundry het wil.

Sinds SDK 2 stuurt de gewone `anthropic.Anthropic` de sleutel als `Authorization: Bearer`; Foundry
wil hem als `api-key`/`x-api-key`. Met de verkeerde client faalt elke beurt op acceptatie met een
401, terwijl alle andere tests groen blijven (die vervangen de client). Deze test kijkt naar het
verzoek zelf.
"""
from __future__ import annotations

import httpx2

from agent.adapters.anthropic_llm import AnthropicLLM
from fakes import make_settings


def _verzoek() -> httpx2.Request:
    gezien: list[httpx2.Request] = []

    def antwoord(req: httpx2.Request) -> httpx2.Response:
        gezien.append(req)
        return httpx2.Response(200, json={
            "id": "m", "type": "message", "role": "assistant", "model": "m",
            "content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1}})

    s = make_settings(azure_foundry_api_key="sleutel", azure_foundry_base_url="https://x/anthropic/")
    client = AnthropicLLM(s)._client.with_options(http_client=httpx2.Client(transport=httpx2.MockTransport(antwoord)))
    client.messages.create(model="m", max_tokens=5, messages=[{"role": "user", "content": "hoi"}])
    return gezien[0]


def test_sleutel_gaat_als_api_key_en_niet_als_bearer():
    req = _verzoek()
    assert req.headers.get("x-api-key") == "sleutel"
    assert "authorization" not in req.headers


def test_pad_en_api_versie_van_foundry():
    req = _verzoek()
    assert str(req.url) == "https://x/anthropic/v1/messages?api-version=2025-04-15"
