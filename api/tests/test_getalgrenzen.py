"""Getallen uit een verzoek die de database in gaan, hebben een bovengrens (review api ronde 2, 29 nov 2026).

Zonder grens nam FastAPI elk geheel getal aan en weigerde pas de driver het: een `offset` of `pagina` boven int64 gaf een
`OverflowError` (SQLite) of `DataError` (Postgres), dus een 500. Een tokenaantal boven int4 in een `Integer`-kolom gaf op
Postgres hetzelfde, en dan ging het verbruik van die beurt stil verloren. Nu is het een 422.
"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.grenzen import INT4_MAX
from test_gesprekken_api import A, client  # noqa: F401 – fixture

TE_GROOT = 10**20


@pytest.mark.parametrize("pad,params", [
    ("/v1/gesprekken", {"offset": TE_GROOT}),
    ("/v1/berichten", {"pagina": TE_GROOT}),
    ("/v1/annotatie/node-lagen", {"offset": TE_GROOT}),
])
async def test_een_te_grote_offset_is_een_422_geen_500(client, pad, params):  # noqa: F811
    r = await client.get(pad, params=params, headers=A)
    assert r.status_code == 422, r.text


async def test_de_grens_zelf_mag(client):  # noqa: F811
    r = await client.get("/v1/gesprekken", params={"offset": INT4_MAX}, headers=A)
    assert r.status_code == 200 and r.json() == []


async def test_verbruik_boven_een_integer_kolom_is_een_422(client):  # noqa: F811
    r = await client.post("/v1/verbruik", json={"invoer": INT4_MAX + 1, "run_id": "r1"}, headers=A)
    assert r.status_code == 422, r.text


def test_tokens_en_budget_aandeel_zijn_begrensd():
    from app.begrippen_run_contracts import BatchInvoer
    from app.delegatie_contracts import DelegatieStart

    with pytest.raises(ValidationError, match="less than or equal"):
        BatchInvoer(soort="vraag", ids=["a"], model="m", promptversie="p", tokens=INT4_MAX + 1)
    with pytest.raises(ValidationError, match="less than or equal"):
        DelegatieStart.model_validate({"soort": "subagent", "gesprek_id": "g", "opdracht": "subagent",
                                       "plan_id": "abcdefgh", "budget_aandeel": INT4_MAX + 1})
