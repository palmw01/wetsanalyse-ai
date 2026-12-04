"""De contractregel en de gedeelde parameterteksten staan één keer in het voorvoegsel (toolreview X5, voorstel V2).

Dezelfde regel stond in drie vormen (`RESULTAAT: JSON met …`, `Resultaatcontract: {…}`, `CONTRACT: …`) in elke graaf- en
connectortool: 11 keer in `centraal`, 21 keer in `centraal_breed`. Een JSON-schema kan geen tekst delen, dus staat hij nu
in `SYSTEM_PROMPT`, waar elke agent op bouwt. Deze test bewaakt twee kanten: geen schema draagt hem weer, en elke agent die
een tool met het contract krijgt, kent het uit zijn systeemtekst. Hetzelfde voor `artikel`/`nummer` en voor `vraag` van de
overdrachten van de centrale agent.
"""
from __future__ import annotations

import re

import pytest

from agent import overdracht, profielen, tools
from agent.agentvorm import Subagent, agent_voor
from agent.prompts import ARGUMENTEN, RESULTAATCONTRACT, SYSTEM_PROMPT
from fakes import make_settings

#: De drie vormen van vóór V2, en de kern ervan.
OUDE_VORMEN = re.compile(r"RESULTAAT: JSON|Resultaatcontract|\nCONTRACT:|Is .volledig. false")

ALLE_CONNECTORS = {n: {"aan": True} for n in ("kamerstukken", "rechtspraak", "bekendmakingen", "kennisgroepen",
                                               "wetgeving_live")}


def _schemas(naam: str) -> list[dict]:
    instellingen = make_settings(**{f"connector_{n}": True for n in ALLE_CONNECTORS}, documenten=True)
    return agent_voor(naam).toolschemas(instellingen, None, ALLE_CONNECTORS)


def test_geen_toolbeschrijving_draagt_de_contractregel_nog():
    for t in tools.TOOLS + tools.JAS_TOOLS:
        assert not OUDE_VORMEN.search(t["description"]), t["name"]


@pytest.mark.parametrize("naam", sorted(profielen.PROFIELEN))
def test_elke_agent_kent_het_contract_uit_zijn_systeemtekst(naam: str):
    agent = agent_voor(naam)
    for tekst in (agent.systeemtekst, Subagent(agent.profiel).systeemtekst):
        assert tekst.startswith(SYSTEM_PROMPT)
    assert RESULTAATCONTRACT in SYSTEM_PROMPT and ARGUMENTEN in SYSTEM_PROMPT
    for s in _schemas(naam):
        assert not OUDE_VORMEN.search(s.get("description", "")), (naam, s["name"])


def test_de_uitleg_van_artikel_en_nummer_staat_in_het_voorvoegsel_en_het_schema_houdt_een_voorbeeld():
    """De valkuil van de dubbele punt (Awb 3:40) blijft zichtbaar: in het voorvoegsel voluit, in het schema als voorbeeld."""
    assert "'3:40'" in ARGUMENTEN and "Algemene wet bestuursrecht" in ARGUMENTEN and "'nummer'" in ARGUMENTEN
    gezien = 0
    for t in tools.TOOLS:
        props = t["input_schema"].get("properties", {})
        if props.get("artikel") is tools._ART:
            gezien += 1
    assert "'3:40'" in tools._ART["description"] and "'25.1.1'" in tools._NUM["description"]
    assert gezien >= 8


@pytest.mark.parametrize("naam", [overdracht.CENTRAAL, overdracht.CENTRAAL_BREED])
def test_de_centrale_agent_kent_de_uitleg_bij_vraag(naam: str):
    agent = agent_voor(naam)
    met_vraag = [o for o in agent.eigen_tools.values() if "vraag" in o.schema["input_schema"].get("properties", {})]
    assert met_vraag, "geen overdracht met 'vraag': dan hoort VRAAG_UITLEG niet in de systeemtekst"
    assert overdracht.VRAAG_UITLEG in agent.systeemtekst
    for o in met_vraag:
        assert "DE VRAAG BIJ EEN OVERDRACHT" in o.schema["input_schema"]["properties"]["vraag"]["description"]
    # Alleen de centrale agent: een gewone specialist heeft geen overdrachten.
    assert overdracht.VRAAG_UITLEG not in SYSTEM_PROMPT
