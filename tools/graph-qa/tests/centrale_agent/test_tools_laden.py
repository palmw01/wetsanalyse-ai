"""De meetvlag `tools_laden` (X5d, docs/architectuur/toolreview-centraal.md V1).

`profiel` (standaard) is de vorm van nu: `meer_tools` stapt over naar `centraal_breed`, met een eigen voorvoegsel.
`verwijzing` stuurt de tools die alleen in dat profiel staan uitgesteld mee (`defer_loading`), en `meer_tools` laadt ze
met `tool_reference`-blokken: dezelfde agent, dezelfde systeemtekst, hetzelfde voorvoegsel. Zonder vlag is elk verzoek
byte-gelijk aan eerst; dat bewaken `tests/context/test_modelverzoeken.py` en `test_centrale_agent.py`.
"""
from __future__ import annotations

import asyncio

import pytest

from agent import overdracht, profielen
from agent.agent import answer_stream
from agent.agentvorm import CENTRAAL, CENTRAAL_BREED, agent_voor
from agent.models import ChatRequest
from agent.verzoekopbouw import opbouw
from tests.fakes import FakeGraph, FakeLLM, make_settings, response, text_block, tool_block

VRAAG = "Sinds wanneer geldt artikel 9 van de Invorderingswet 1990?"


def _run(gen):
    async def _collect():
        return [e async for e in gen]
    return asyncio.run(_collect())


def _namen(schemas: list[dict]) -> list[str]:
    return [s["name"] for s in schemas]


def test_de_vlag_staat_standaard_op_profiel_en_kent_twee_waarden():
    assert ChatRequest(question="x").tools_laden == "profiel"
    assert ChatRequest(question="x", tools_laden="verwijzing").tools_laden == "verwijzing"
    with pytest.raises(ValueError):
        ChatRequest(question="x", tools_laden="alles")


def test_uitgesteld_zijn_precies_de_tools_die_alleen_het_brede_profiel_heeft():
    s = make_settings()
    kern = agent_voor(CENTRAAL).toolschemas(s, None, {})
    met = agent_voor(CENTRAAL).toolschemas(s, None, {}, uitgesteld=True)
    # De geladen tools zijn byte-gelijk aan de vorm van nu, in dezelfde volgorde; de uitgestelde komen erachter.
    assert met[:len(kern)] == kern
    extra = met[len(kern):]
    assert extra and all(t.get("defer_loading") is True for t in extra)
    assert not any("defer_loading" in t for t in kern)
    rest = set(profielen.PROFIELEN[CENTRAAL_BREED].tools) - set(profielen.PROFIELEN[CENTRAAL].tools)
    assert set(_namen(extra)) == rest == overdracht.uitgestelde_tools(s, None)
    # Het brede profiel zelf verandert niet, en een uitgestelde tool draagt geen cachepunt (de API weigert dat).
    breed = agent_voor(CENTRAAL_BREED)
    assert breed.toolschemas(s, None, {}, uitgesteld=True) == breed.toolschemas(s, None, {})
    assert not any("cache_control" in t for t in extra)


def test_de_opbouw_telt_alleen_de_geladen_tools():
    s = make_settings()
    kern = agent_voor(CENTRAAL).toolschemas(s, None, {})
    met = agent_voor(CENTRAAL).toolschemas(s, None, {}, uitgesteld=True)
    zonder, uit = opbouw(tools=kern), opbouw(tools=met)
    assert "tools_uitgesteld" not in zonder
    assert uit["tools_uitgesteld"] == len(met) - len(kern)
    for veld in ("tools_tekens", "tools_aantal", "tools_hash"):
        assert uit[veld] == zonder[veld]
    assert uit["samenstelling"] == zonder["samenstelling"]


def test_in_de_vorm_profiel_stapt_meer_tools_over_zoals_nu():
    assert overdracht._meer_tools(None, {}, {}) == {"specialist": CENTRAAL_BREED}


def test_in_de_vorm_verwijzing_laadt_meer_tools_met_verwijzingen_en_de_aanwijzingen():
    class B:
        settings = make_settings()

    update, inhoud = overdracht._meer_tools(B(), {"tools_laden": "verwijzing"}, {})
    assert update == {}, "geen ander profiel: het voorvoegsel blijft"
    tekst, *refs = inhoud
    assert tekst["type"] == "text" and tekst["text"].startswith("MEER TOOLS:")
    assert all(r["type"] == "tool_reference" for r in refs)
    assert {r["tool_name"] for r in refs} == overdracht.uitgestelde_tools(B.settings, None)
    berichten = [{"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": inhoud}]}]
    assert overdracht.geladen_tools({"messages": berichten}) == {r["tool_name"] for r in refs}
    assert overdracht.geladen_tools({"messages": [{"role": "user", "content": "x"}]}) == frozenset()


def test_een_beurt_in_de_vorm_verwijzing_houdt_het_voorvoegsel_en_voert_de_geladen_tool_uit():
    graph = FakeGraph(result="")
    llm = FakeLLM([response([tool_block("t1", "meer_tools", {})], "tool_use"),
                   response([tool_block("t2", "geldigheid", {"bwb_id": "BWBR0004770", "artikel": "9"})], "tool_use"),
                   response([text_block("Antwoord.")], "end_turn")],
                  buiten_aanbod=True)  # `geldigheid` is uitgesteld: de API laadt hem, de nep niet
    _run(answer_stream(VRAAG, settings=make_settings(), llm=llm, graph=graph, tools_laden="verwijzing"))
    eerste, tweede, derde = llm.calls
    # Elke ronde dezelfde tools en dezelfde systeemtekst: geen tweede voorvoegsel.
    assert eerste["tools"] == tweede["tools"] == derde["tools"]
    assert eerste["system"] == tweede["system"] and "MEER TOOLS:" not in str(eerste["system"])
    uitgesteld = {t["name"] for t in eerste["tools"] if t.get("defer_loading")}
    assert "geldigheid" in uitgesteld and "meer_tools" in {t["name"] for t in eerste["tools"]}
    resultaten = [b for m in derde["messages"] if isinstance(m["content"], list)
                  for b in m["content"] if b.get("type") == "tool_result"]
    geladen, gelezen = resultaten[0], resultaten[1]
    # Het resultaat draagt alleen verwijzingen; de aanwijzingen staan als tekst ernaast in hetzelfde bericht (een
    # tekstblok ín het resultaat gaf op acceptatie een 400 van de provider).
    assert all(r["type"] == "tool_reference" for r in geladen["content"])
    assert {r["tool_name"] for r in geladen["content"]} == uitgesteld
    [bericht] = [m for m in derde["messages"] if isinstance(m["content"], list) and geladen in m["content"]]
    assert bericht["content"][0] is geladen
    assert [b["type"] for b in bericht["content"][1:]] == ["text"]
    assert bericht["content"][1]["text"].startswith("MEER TOOLS:")
    assert not gelezen.get("is_error") and "tool_buiten_profiel" not in str(gelezen["content"])
    assert graph.queries, "de geladen tool is uitgevoerd"


def test_zonder_meer_tools_blijft_een_uitgestelde_tool_buiten_het_profiel():
    from agent.nodes.antwoord import BUITEN_PROFIEL

    graph = FakeGraph(result="")
    llm = FakeLLM([response([tool_block("t1", "geldigheid", {"bwb_id": "BWBR0004770"})], "tool_use"),
                   response([text_block("Antwoord.")], "end_turn")],
                  buiten_aanbod=True)
    _run(answer_stream(VRAAG, settings=make_settings(), llm=llm, graph=graph, tools_laden="verwijzing"))
    [resultaat] = [b for m in llm.calls[1]["messages"] if isinstance(m["content"], list)
                   for b in m["content"] if b.get("type") == "tool_result"]
    assert resultaat["content"] == BUITEN_PROFIEL and not graph.queries
