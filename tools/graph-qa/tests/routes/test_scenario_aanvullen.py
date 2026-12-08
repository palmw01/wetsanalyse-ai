"""Lex vult het juridisch scenario aan uit de analyse (plan methode-gaten fase 5, deel 5c, G10e met Lex).

De route is code: het stapvoorstel van 5b naast het gesprek, zonder model. Alleen een stap met een gat krijgt één
modelstap die een vraag stelt met hoogstens twee kandidaten; de code toetst dat elke kandidaat een bestaande markering van
de klasse Rechtsbetrekking is. Een antwoord wordt een concept in een revisie van het scenario, nooit een relatie in de
annotatielaag. Zonder gat: geen modelstap en 0 tokens.
"""
from __future__ import annotations

import asyncio
import copy

import pytest

from agent import scenario_aanvullen as sa
from agent.models import SCENARIO_ACTIES, ChatRequest, IntakeActie
from fakes import FakeGraph, FakeLLM, make_settings, response, tool_block

WID, SID = "wg1", "sc-0001"
BRON1, BRON2 = "urn:bwb:BWBR0004770:artikel:9:lid:1", "urn:bwb:BWBR0004770:artikel:11:lid:1"

SCENARIO = {"id": SID, "sid": "S01", "naam": "Aanslag tot aanmaning", "happy": True, "revisie": 3, "status": "concept",
            "inhoud": {"naam": "Aanslag tot aanmaning", "happy": True, "praktijkvoorbeeld_id": "", "variant_van": "",
                       "afwijking": "", "rechtssubject": {"rol": "belastingschuldige", "naam": "Jansen (voorbeeld)"},
                       "toelichting": "",
                       "stappen": [
                           {"id": "st-1", "nr": "S01.1", "gebeurtenis": "De aanslag wordt opgelegd", "moment": "",
                            "soort": "handeling", "rechtsfeit": None, "toestand_voor": [], "toestand_na": [],
                            "rechtsgevolgen": [{"effect": "ontstaat", "grondslag": None, "rechtsbetrekking": {
                                "tekst": "Jansen moet de aanslag betalen", "verwijzing": None, "bronnen": [],
                                "stand": "nog_niet_geanalyseerd"}}],
                            "bronnen": [{"soort": "bronselectie", "id": "bs1", "bestaat": True, "label": "art. 9"}],
                            "buiten_werkgebied": None, "toelichting": "", "deelvragen": []},
                           {"id": "st-2", "nr": "S01.2", "gebeurtenis": "De betalingstermijn verstrijkt", "moment": "",
                            "soort": "tijdsverloop", "rechtsfeit": None, "toestand_voor": [], "toestand_na": [],
                            "rechtsgevolgen": [], "bronnen": [], "buiten_werkgebied": None, "toelichting": "",
                            "deelvragen": ["dv2"]},
                           {"id": "st-3", "nr": "S01.3", "gebeurtenis": "De ontvanger stuurt een aanmaning", "moment": "",
                            "soort": "handeling", "rechtsfeit": None, "toestand_voor": [], "toestand_na": [],
                            "rechtsgevolgen": [], "bronnen": [], "buiten_werkgebied": None, "toelichting": "",
                            "deelvragen": []}]}}

WERKGEBIED = {"id": WID, "naam": "Invordering", "analysevraag": "Wanneer volgt een aanmaning?",
              "bronnen": [{"id": "bs1", "bron_iri": BRON1, "label": "Artikel 9, lid 1"},
                          {"id": "bs2", "bron_iri": BRON2, "label": "Artikel 11, lid 1"}],
              "deelvragen": [{"id": "dv2", "vraag": "Wanneer is de aanslag invorderbaar?", "bronnen": ["bs2"],
                              "stappen": ["st-2"]}]}

WEERGAVE = {BRON1: {"elementen": [{"id": "e1", "klasse": "Rechtssubject", "tekst": "de belastingschuldige",
                                   "lifecycle": "accepted"}]},
            BRON2: {"elementen": [
                {"id": "e7", "klasse": "Rechtsbetrekking", "tekst": "is de belastingschuldige de aanslag verschuldigd",
                 "lifecycle": "accepted"},
                {"id": "e8", "klasse": "Rechtsbetrekking", "tekst": "oud", "lifecycle": "accepted", "verouderd": True},
                {"id": "e9", "klasse": "Rechtsbetrekking", "tekst": "afgewezen", "lifecycle": "afgewezen"},
                {"id": "e10", "klasse": "Rechtsgevolg", "tekst": "vervalt de termijn", "lifecycle": "accepted"}]}}


def _voorstel(scenario):
    """Het voorstel van 5b in zijn vorm: een stap zonder rechtsgevolgen heeft hier het gat `geen_relatie`."""
    stappen = []
    for s in scenario["inhoud"]["stappen"]:
        gaten = [] if s["rechtsgevolgen"] else [{"code": "geen_relatie", "reden": "Geen relatie draagt deze stap."}]
        stappen.append({"stap_id": s["id"], "nr": s["nr"], "gebeurtenis": s["gebeurtenis"],
                        "toen": {"toestand_voor": [], "toestand_na": s["toestand_na"],
                                 "rechtsgevolgen": s["rechtsgevolgen"]},
                        "voorstel": {}, "overnemen": [], "verschillen": [], "gaten": gaten, "over_te_nemen": 0})
    met_gat = sum(1 for s in stappen if s["gaten"])
    return {"scenario_id": scenario["id"], "sid": "S01", "revisie": scenario["revisie"], "status": "concept",
            "telling": {"stappen": len(stappen), "met_voorstel": len(stappen) - met_gat, "met_gat": met_gat,
                        "over_te_nemen": 0}, "stappen": stappen}


class NepApi:
    """Lezen, en alleen `wijzig_scenario` schrijft: een relatie in de laag of een andere schrijfaanroep laat de test falen."""

    def __init__(self, scenarios=None, conflict=False) -> None:
        self.scenarios = copy.deepcopy([SCENARIO] if scenarios is None else scenarios)
        self.conflict = conflict
        self.wijzigingen: list[dict] = []

    async def lijst_scenarios(self, werkgebied_id):
        assert werkgebied_id == WID
        return copy.deepcopy(self.scenarios)

    async def haal_werkgebied(self, werkgebied_id):
        return WERKGEBIED

    async def scenario_voorstel(self, werkgebied_id, scenario_id):
        return _voorstel(next(s for s in self.scenarios if s["id"] == scenario_id))

    async def haal_weergave(self, bron_iri, vorm):
        assert vorm == "lijst"
        return WEERGAVE[bron_iri]

    async def wijzig_scenario(self, werkgebied_id, scenario_id, verwachte_revisie, inhoud):
        from agent.wetsanalyse_api import WetsanalyseApiFout
        if self.conflict:
            raise WetsanalyseApiFout("conflict", status=412)
        self.wijzigingen.append({"revisie": verwachte_revisie, "inhoud": inhoud})
        s = next(s for s in self.scenarios if s["id"] == scenario_id)
        s["inhoud"] = copy.deepcopy(inhoud)
        for i, stap in enumerate(s["inhoud"]["stappen"], 1):  # de leesvelden zet de api er weer bij
            stap.update(nr=f"S01.{i}", deelvragen=[])
        s["revisie"] += 1
        return copy.deepcopy(s)

    async def aclose(self):
        return None

    def __getattr__(self, naam):
        raise AssertionError(f"de route roept {naam} aan")


def _beurt(vraag, *, api, llm=None, actie=None, intake_actie=None, werkgebied=WID):
    from agent.agent import answer_stream

    llm = llm or FakeLLM([])
    settings = make_settings(wetsanalyse_api_url="http://api", wetsanalyse_api_token="t")

    async def run():
        return [e async for e in answer_stream(vraag, "g1", settings=settings, llm=llm, graph=FakeGraph(results=""),
                                               actie=actie, intake_actie=intake_actie, user_id="u1",
                                               werkgebied_id=werkgebied, agent_api=lambda s, u: api)]
    return asyncio.run(run()), llm


def _tekst(events):
    return "".join(e["content"] for e in events if e["type"] == "token")


def _kaart(events):
    kaarten = [e["vraagkaart"] for e in events if e["type"] == "vraagkaart"]
    assert len(kaarten) <= 1
    if kaarten:
        IntakeActie.model_validate({"intake_id": kaarten[0]["intake_id"], "stap": kaarten[0]["stap"],
                                    "deelvraag_id": kaarten[0]["deelvraag_id"]})
    return kaarten[0] if kaarten else None


def _model_kiest(*ids, vraag="Ontstaat hier de plicht om de aanslag te betalen?"):
    return FakeLLM([response([tool_block("t1", sa.TOOL, {"vraag": vraag, "kandidaten": list(ids)})], "tool_use")])


# --- herkennen ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("vraag", [
    "Vul het scenario aan uit de analyse",
    "Kun je het juridisch scenario aanvullen met de annotaties?",
    "vul scenario S01 aan uit de relaties",
])
def test_de_vaste_vormen_worden_herkend(vraag):
    assert sa.is_aanvulvraag(vraag)


@pytest.mark.parametrize("vraag", [
    "Stel het juridisch scenario op",          # de stap `scenario` van de intake: uit het praktijkvoorbeeld
    "Vul het praktijkvoorbeeld aan",
    "Wat zegt de analyse over artikel 9?",
    "Vul het scenario aan",                    # zonder de analyse als bron blijft het de intake
])
def test_andere_vragen_niet(vraag):
    assert not sa.is_aanvulvraag(vraag)


def test_de_actie_vraagt_een_werkgebied():
    assert SCENARIO_ACTIES == (sa.ACTIE,)
    assert ChatRequest(question="Vul het scenario aan", actie="scenario_aanvullen", werkgebied_id=WID).actie
    with pytest.raises(ValueError):
        ChatRequest(question="Vul het scenario aan", actie="scenario_aanvullen")


# --- de kandidaten en de toets ----------------------------------------------------------------------------------------

def test_alleen_actuele_markeringen_van_de_klasse_rechtsbetrekking():
    aanbod = sa.kandidaten([{**WEERGAVE[BRON2], "label": "Artikel 11, lid 1"}, {**WEERGAVE[BRON1], "label": "Artikel 9"}])
    assert [k["id"] for k in aanbod] == ["e7"]
    assert aanbod[0]["bepaling"] == "Artikel 11, lid 1"


def test_de_toets_laat_een_verzonnen_id_weg_en_begrenst():
    aanbod = [{"id": i, "tekst": i, "bepaling": "b"} for i in ("a", "b", "c")]
    assert [k["id"] for k in sa.toets(["x", "c", "c", "a", "b"], aanbod)] == ["c", "a"]
    assert sa.toets([], aanbod) == []


# --- de route ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("vraag,actie", [("Vul het scenario aan uit de analyse", None),
                                         ("Vul het scenario aan", "scenario_aanvullen")])
def test_de_route_zet_het_scenario_naast_het_gesprek_en_vraagt_bij_het_gat(vraag, actie):
    api = NepApi()
    events, llm = _beurt(vraag, api=api, actie=actie, llm=_model_kiest("e7", "verzonnen-id"))
    [artefact] = [e["artefact"] for e in events if e["type"] == "artefact"]
    assert artefact == {"soort": "scenario", "titel": "Aanslag tot aanmaning",
                        "ref": {"werkgebied_id": WID, "scenario_id": SID}}
    assert _tekst(events).startswith("Van de 3 stappen vult de analyse er 1")
    # Eén modelstap, bij het eerste gat (stap 2): zijn bronnen komen van de deelvraag die eraan hangt.
    assert len(llm.calls) == 1 and llm.calls[0]["tool_choice"] == {"type": "tool", "name": sa.TOOL}
    assert "e7" in str(llm.calls[0]["messages"]) and "e10" not in str(llm.calls[0]["messages"])
    kaart = _kaart(events)
    assert (kaart["intake_id"], kaart["modus"], kaart["stap"], kaart["deelvraag_id"]) == (f"sc-{SID}", "scenario",
                                                                                         "sc_gat", "st-2")
    assert [o["waarde"] for o in kaart["opties"]] == ["e7"], "een verzonnen kandidaat valt weg"
    assert (kaart["nr"], kaart["totaal"]) == (1, 2)
    assert api.wijzigingen == [], "de route zelf schrijft niets"
    assert not [e for e in events if e["type"] == "error"]


def test_zonder_markeringen_bij_de_stap_stelt_de_code_de_vraag():
    leeg = {**WERKGEBIED, "deelvragen": []}
    api = NepApi()
    api.haal_werkgebied = lambda _w: _klaar(leeg)  # type: ignore[method-assign]
    events, llm = _beurt("Vul het scenario aan uit de analyse", api=api)
    assert llm.calls == []
    kaart = _kaart(events)
    assert kaart["vraag"] == sa.vaste_vraag({"nr": "S01.2", "gebeurtenis": "De betalingstermijn verstrijkt"})
    assert kaart["opties"] == []


async def _klaar(waarde):
    return waarde


def test_zonder_gat_geen_modelstap_en_geen_tokens():
    vol = copy.deepcopy(SCENARIO)
    for s in vol["inhoud"]["stappen"]:
        s["rechtsgevolgen"] = SCENARIO["inhoud"]["stappen"][0]["rechtsgevolgen"]
    events, llm = _beurt("Vul het scenario aan uit de analyse", api=NepApi([vol]))
    assert llm.calls == [], "zonder gat: 0 tokens"
    assert _kaart(events) is None
    assert [e["artefact"]["soort"] for e in events if e["type"] == "artefact"] == ["scenario"]


def test_zonder_scenario_een_vaste_zin():
    events, llm = _beurt("Vul het scenario aan uit de analyse", api=NepApi([]))
    assert llm.calls == [] and _tekst(events) == sa.GEEN_SCENARIO
    assert not [e for e in events if e["type"] == "artefact"]


def test_buiten_een_werkgebied_een_vaste_zin():
    events, llm = _beurt("Vul het scenario aan uit de analyse", api=NepApi(), werkgebied=None)
    assert llm.calls == [] and sa.GEEN_WERKGEBIED in _tekst(events)


# --- het antwoord -----------------------------------------------------------------------------------------------------

def _klik(**kw):
    return {"intake_id": f"sc-{SID}", "stap": "sc_gat", "deelvraag_id": "st-2", "actie": "antwoord", **kw}


def test_een_gekozen_kandidaat_wordt_een_concept_in_het_scenario():
    api = NepApi()
    events, llm = _beurt("is de belastingschuldige de aanslag verschuldigd", api=api,
                         intake_actie=_klik(keuzes=["e7"]))
    assert llm.calls == [], "stap 3 heeft geen bronnen: de volgende vraag stelt de code"
    [w] = api.wijzigingen
    assert w["revisie"] == 3
    stap = w["inhoud"]["stappen"][1]
    assert stap["rechtsgevolgen"] == [{"effect": "ontstaat", "grondslag": None, "rechtsbetrekking": {
        "tekst": "is de belastingschuldige de aanslag verschuldigd", "verwijzing": {"soort": "markering", "id": "e7"},
        "bronnen": []}}]
    assert stap["toestand_na"] == [stap["rechtsgevolgen"][0]["rechtsbetrekking"]]
    # De leesvelden zijn weg: het contract weigert ze.
    assert "nr" not in stap and "deelvragen" not in stap and "'stand'" not in str(w["inhoud"])
    assert _tekst(events).startswith(sa.OPGESLAGEN)
    assert _kaart(events)["deelvraag_id"] == "st-3"


def test_een_kandidaat_die_geen_rechtsbetrekking_is_wordt_niet_opgenomen():
    api = NepApi()
    events, _ = _beurt("vervalt de termijn", api=api, intake_actie=_klik(keuzes=["e10"]),
                       llm=_model_kiest("e7"))
    assert api.wijzigingen == []
    assert _tekst(events).startswith(sa.NIET_TOEGEPAST)
    assert _kaart(events)["deelvraag_id"] == "st-2", "dezelfde stap opnieuw"


def test_getypt_antwoord_zonder_markering():
    api = NepApi()
    _beurt("de plicht om te betalen", api=api, intake_actie=_klik(tekst="De plicht om te betalen wordt opeisbaar"))
    rb = api.wijzigingen[0]["inhoud"]["stappen"][1]["rechtsgevolgen"][0]["rechtsbetrekking"]
    assert rb == {"tekst": "De plicht om te betalen wordt opeisbaar", "verwijzing": None, "bronnen": []}


def test_overslaan_en_stoppen_schrijven_niets():
    api = NepApi()
    events, _ = _beurt("overslaan", api=api, intake_actie=_klik(actie="overslaan"))
    assert api.wijzigingen == [] and _tekst(events).startswith(sa.OVERGESLAGEN)
    assert _kaart(events)["deelvraag_id"] == "st-3"
    events, _ = _beurt("stop", api=api, intake_actie=_klik(actie="afbreken"))
    assert api.wijzigingen == [] and _tekst(events) == sa.GESTOPT and _kaart(events) is None


def test_een_conflict_slaat_niets_op():
    events, _ = _beurt("x", api=NepApi(conflict=True), intake_actie=_klik(tekst="iets"))
    assert _tekst(events) == sa.CONFLICT and _kaart(events) is None
