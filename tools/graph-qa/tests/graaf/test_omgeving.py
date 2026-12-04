"""De omgevingstool (plan kennis-retrieval X2b): per soort verbinding een telling en de eerste paar, met rang en
geldigheid uit code (ADR-020), en een bron die uit staat is nooit "niets"."""
from __future__ import annotations

import json
from typing import Any

import pytest

from agent import tools
from agent.resultaat import BUDGET
from agent.tools import omgeving
from fakes import FakeGraph, make_settings

IW = "BWBR0004770"
ART25 = f"urn:bwb:{IW}:artikel:25"


def _tsv(kop: list[str], rijen: list[dict[str, str]]) -> str:
    regels = ["\t".join(f"?{k}" for k in kop)]
    regels += ["\t".join(json.dumps(r[k]) if r.get(k) else "" for k in kop) for r in rijen]
    return "\n".join(regels) + "\n"


REGELINGEN = [
    {"r": "urn:bwb:BWBR0024096", "citeertitel": "Leidraad Invordering 2008", "soort": "beleidsregel",
     "geldigVanaf": "2025-01-01"},
    {"r": "urn:bwb:BWBR0004772", "citeertitel": "Uitvoeringsbesluit Invorderingswet 1990", "soort": "AMvB",
     "geldigVanaf": "2024-07-01"},
    {"r": f"urn:bwb:{IW}", "citeertitel": "Invorderingswet 1990", "soort": "wet", "geldigVanaf": "2024-01-01"},
]


def _pagina(q: str, rijen: list[dict[str, str]]) -> list[dict[str, str]]:
    import re

    limit = re.search(r"LIMIT (\d+)", q)
    offset = re.search(r"OFFSET (\d+)", q)
    start = int(offset.group(1)) if offset else 0
    return rijen[start:start + int(limit.group(1))] if limit else rijen[start:]


def _graaf(verwezen: int = 2, zonder_anker: bool = False) -> FakeGraph:
    def antwoord(q: str) -> str:
        if "SELECT ?node ?label ?jci" in q or "SELECT ?node ?label WHERE" in q:
            return _tsv(["node", "label", "jci"], [] if zonder_anker else [{"node": ART25, "label": "Artikel 25"}])
        if "?bron (SAMPLE(?bl) AS ?bronLabel)" in q:
            if "FILTER(BOUND(?rs) &&" in q:  # alleen beleidsregels en circulaires
                return _tsv(["bron", "bronLabel", "bronJci", "ankerTekst", "citeertitel", "bepalingNummer", "bepalingSoort"],
                            [{"bron": "urn:bwb:BWBR0024096:artikel:25", "bronLabel": "Leidraad 25",
                              "ankerTekst": "artikel 25", "citeertitel": "Leidraad Invordering 2008",
                              "bepalingNummer": "25", "bepalingSoort": "Divisie"},
                             {"bron": "urn:bwb:BWBR0024096:artikel:25:o:1", "bronLabel": "Onderdeel 1",
                              "citeertitel": "Leidraad Invordering 2008", "bepalingNummer": "25", "bepalingSoort": "Divisie"}])
            rijen = [{"bron": "urn:bwb:BWBR0004772:artikel:6", "bronLabel": "Artikel 6"}]
            rijen += [{"bron": f"urn:bwb:BWBR0004772:artikel:{i}", "bronLabel": f"Artikel {i}"}
                      for i in range(100, 100 + max(0, verwezen - 2))]
            return _tsv(["bron", "bronLabel", "bronJci", "ankerTekst", "citeertitel"], _pagina(q, rijen))
        if "VALUES ?r" in q:
            return _tsv(["r", "citeertitel", "soort", "geldigVanaf", "geldigTot"], REGELINGEN)
        if "?vanuit ?ankerTekst ?naar" in q:
            return _tsv(["vanuit", "ankerTekst", "naar", "doelLabel", "doelRegeling", "doelBwb"],
                        [{"vanuit": "Artikel 25, lid 2", "ankerTekst": "artikel 9", "naar": f"urn:bwb:{IW}:artikel:9",
                          "doelLabel": "Artikel 9", "doelRegeling": "Invorderingswet 1990", "doelBwb": IW}])
        if "dossiersBepaling" in q:
            return _tsv(["bron", "inwerkingtredingsbron", "dossiersBepaling", "bepalingInwerking"],
                        [{"bron": "Stb.2023-499", "inwerkingtredingsbron": "Stb.2023-500",
                          "dossiersBepaling": "36202 | 36108", "bepalingInwerking": "2024-01-01"}])
        if "?relatie ?doel" in q:
            return _tsv(["relatie", "doel", "citeertitel", "label"],
                        [{"relatie": "berust-op-mij", "doel": "urn:bwb:BWBR0004772",
                          "citeertitel": "Uitvoeringsbesluit Invorderingswet 1990"}])
        if "?relatie ?a ?b" in q:
            return _tsv(["relatie", "a", "b"], [{"relatie": "1-staat-in", "a": "Hoofdstuk IV", "b": f"urn:bwb:{IW}:h:4"},
                                                {"relatie": "3-lid", "a": "1", "b": f"{ART25}:lid:1"}])
        return _tsv(["x"], [])
    return FakeGraph(results=antwoord)


def _alles_aan(_soort: str) -> bool:
    return True


def _alleen_graaf(soort: str) -> bool:
    return omgeving.SOORTEN[soort][0] == "graaf"


def _roep(antwoorden: dict[str, Any]):
    aanroepen: list[tuple[str, dict[str, Any]]] = []

    def roep(tool: str, args: dict[str, Any]) -> str:
        aanroepen.append((tool, args))
        return json.dumps(antwoorden[tool])
    roep.aanroepen = aanroepen  # type: ignore[attr-defined]
    return roep


def _per_soort(tekst: str) -> dict[str, dict[str, Any]]:
    data = json.loads(tekst)
    assert data["status"] == "ok", data
    return {r["soort"]: r for r in data["resultaten"]}


def test_overzicht_per_soort_met_rang_en_geldigheid():
    tekst = omgeving.uitvoeren(_graaf(), {"bwb_id": IW, "artikel": "25", "peildatum": "2025-06-01"},
                               beschikbaar=_alleen_graaf, roep=_roep({}))
    data = json.loads(tekst)
    assert data["bepaling"] == {"id": ART25, "label": "Artikel 25", "peildatum": "2025-06-01",
                                "regeling_op_peildatum": "ja"}
    soorten = _per_soort(tekst)
    # Het gepubliceerde beleid staat bovenaan (hermeting spoor X, BK-05).
    assert list(soorten) == ["beleidsregels", "plaats", "verwijst_naar", "verwezen_door", "grondslag", "wijzigingen",
                             "kamerstukken"]
    # De beleidsregel staat apart, met haar eigen rang, en telt niet onder verwezen_door.
    assert soorten["beleidsregels"]["telling"] == 1
    leidraad = soorten["beleidsregels"]["eerste"][0]
    assert leidraad["rang"] == "Gepubliceerd beleid" and leidraad["regeling"] == "Leidraad Invordering 2008"
    assert leidraad["op_peildatum"] == "ja"
    # De volgende stap is één leesaanroep, en een onderdeel van dezelfde divisie is geen tweede stuk beleid.
    assert leidraad["lezen"] == {"tool": "get_bepaling", "args": {"bwb_id": "BWBR0024096", "nummer": "25"}}
    assert soorten["verwezen_door"]["telling"] == 1
    assert soorten["verwezen_door"]["eerste"][0]["rang"] == "Norm"
    # Wijzigingen en Kamerdossiers komen uit één lezing van de geldigheid, met de rang van hun brontype.
    assert [r["id"] for r in soorten["wijzigingen"]["eerste"]] == ["stb-2023-499", "stb-2023-500"]
    assert soorten["wijzigingen"]["rang"] == "Uitleg"
    assert soorten["kamerstukken"]["eerste"][0]["zoeken"] == {"tool": "zoek_kamerstukken", "args": {"dossier": "36202"}}
    # De plaats noemt de delen en de leden, zonder tekst.
    assert [r["label"] for r in soorten["plaats"]["eerste"]] == ["Hoofdstuk IV", "lid 1"]
    assert len(tekst) <= BUDGET


def test_meer_dan_de_eerste_paar_wijst_naar_een_soort():
    soorten = _per_soort(omgeving.uitvoeren(_graaf(verwezen=12), {"bwb_id": IW, "artikel": "25"},
                                            beschikbaar=_alleen_graaf, roep=_roep({})))
    rij = soorten["verwezen_door"]
    assert rij["telling"] == 11 and len(rij["eerste"]) == omgeving.PER_SOORT
    assert rij["openen"] == {"tool": "omgeving", "args": {"bwb_id": IW, "artikel": "25", "soorten": ["verwezen_door"]}}


def test_een_soort_is_een_gepagineerde_lijst_die_rond_komt():
    graaf = _graaf(verwezen=30)
    args: dict[str, Any] = {"bwb_id": IW, "artikel": "25", "soorten": ["verwezen_door"], "limit": 7}
    gezien: list[str] = []
    for _ in range(10):
        data = json.loads(omgeving.uitvoeren(graaf, args, beschikbaar=_alleen_graaf, roep=_roep({})))
        assert data["telling"] == 29 and data["soort"] == "verwezen_door"
        gezien += [r["id"] for r in data["resultaten"]]
        if data["volledig"]:
            break
        assert data["vervolg"]["tool"] == "omgeving"
        args = data["vervolg"]["args"]
    assert len(gezien) == len(set(gezien)) == 29


def test_de_argumenten_van_het_model_blijven_gelijk():
    args = {"bwb_id": IW, "artikel": "25"}
    omgeving.uitvoeren(_graaf(), args, beschikbaar=_alleen_graaf, roep=_roep({}))
    assert args == {"bwb_id": IW, "artikel": "25"}


def test_een_bron_die_uit_staat_is_geen_niets():
    soorten = _per_soort(omgeving.uitvoeren(_graaf(), {"bwb_id": IW, "artikel": "25",
                                                       "soorten": ["uitspraken", "verwezen_door"]},
                                            beschikbaar=_alleen_graaf, roep=_roep({})))
    assert soorten["uitspraken"] == {"soort": "uitspraken", "rang": "Uitleg", "uit": "rechtspraak staat uit"}
    data = json.loads(omgeving.uitvoeren(_graaf(), {"bwb_id": IW, "artikel": "25", "soorten": ["uitspraken"]},
                                         beschikbaar=_alleen_graaf, roep=_roep({})))
    assert data["status"] == "error" and data["reden"] == "bron_uit"


def test_zonder_soorten_geen_bron_die_uit_staat():
    soorten = _per_soort(omgeving.uitvoeren(_graaf(), {"bwb_id": IW, "artikel": "25"},
                                            beschikbaar=_alleen_graaf, roep=_roep({})))
    assert not {"uitspraken", "standpunten", "kennisbank", "documenten"} & set(soorten)


def test_connectors_en_kennisbank_via_hun_eigen_tool():
    roep = _roep({
        "zoek_uitspraken": {"status": "ok", "volledig": False, "aantal": 2, "totaal": 41,
                            "vervolg": {"tool": "zoek_uitspraken", "args": {"bwb_id": IW, "artikel": "25", "offset": 2}},
                            "resultaten": [{"id": "ECLI:NL:HR:2005:AR7930", "label": "HR 2005", "datum": "2005-01-01"},
                                           {"id": "ECLI:NL:HR:2001:AB1429", "label": "HR 2001", "datum": "2001-01-01"}]},
        "zoek_standpunten": {"status": "ok", "volledig": True, "aantal": 1,
                             "resultaten": [{"id": "kg:207:2024:2", "label": "KG:207:2024:2", "datum": "2024-03-01"}]},
        "zoek_in_document": {"status": "ok", "volledig": True, "aantal": 1, "resultaten": [
            {"vindplaats": "doc:kb1:p2", "document": "kb1", "titel": "Werkinstructie uitstel", "tekst": "art. 25 Iw",
             "kennisbank": {"geldig_vanaf": "2024-01-01"}}]},
    })
    tekst = omgeving.uitvoeren(_graaf(), {"bwb_id": IW, "artikel": "25", "peildatum": "2025-06-01",
                                          "soorten": ["uitspraken", "standpunten", "kennisbank"]},
                               beschikbaar=_alles_aan, roep=roep)
    soorten = _per_soort(tekst)
    assert soorten["uitspraken"]["telling"] == 41 and soorten["uitspraken"]["rang"] == "Uitleg"
    # Een uitspraak geldt niet, ze verklaart: op de peildatum bestond ze (ADR-020 R5), tenzij de tool het zelf zegt.
    assert soorten["uitspraken"]["eerste"][0]["op_peildatum"] == "ja"
    assert soorten["standpunten"]["rang"] == "Intern beleid"
    kb = soorten["kennisbank"]
    assert kb["rang"] == "Intern beleid" and kb["eerste"][0]["id"] == "doc:kb1:p2"
    assert kb["eerste"][0]["geldig"] == "vanaf 2024-01-01" and kb["eerste"][0]["op_peildatum"] == "ja"
    # Elke soort langs haar eigen tool, met de bepaling als id en de peildatum alleen waar de tool hem kent.
    assert ("zoek_uitspraken", {"bwb_id": IW, "artikel": "25", "aantal": omgeving.CONNECTOR_AANTAL,
                                "peildatum": "2025-06-01"}) in roep.aanroepen
    assert ("zoek_in_document", {"bepaling": ART25, "limit": omgeving.DOCUMENT_AANTAL, "scope": "kennisbank"}) in roep.aanroepen


def test_een_soort_die_mislukt_kost_alleen_die_soort():
    roep = _roep({"zoek_uitspraken": {"status": "error", "reden": "bron_onbereikbaar"}})
    soorten = _per_soort(omgeving.uitvoeren(_graaf(), {"bwb_id": IW, "artikel": "25",
                                                       "soorten": ["uitspraken", "beleidsregels"]},
                                            beschikbaar=_alles_aan, roep=roep))
    assert soorten["uitspraken"]["mislukt"] == "bron_onbereikbaar"
    assert soorten["beleidsregels"]["telling"] == 1


def test_een_bepaling_die_er_niet_is():
    data = json.loads(omgeving.uitvoeren(_graaf(zonder_anker=True), {"bwb_id": IW, "artikel": "999"},
                                         beschikbaar=_alleen_graaf, roep=_roep({})))
    assert data["reden"] == "niet_gevonden" and data["alternatief"]["tool"] == "search_wetgeving"


@pytest.mark.parametrize("args, reden", [
    ({"bwb_id": IW, "soorten": ["plaats"]}, "ongeldige_soort"),
    ({"bwb_id": IW, "artikel": "25", "soorten": ["onzin"]}, "ongeldige_soort"),
])
def test_ongeldige_soorten(args, reden):
    data = json.loads(omgeving.uitvoeren(_graaf(), args, beschikbaar=_alleen_graaf, roep=_roep({})))
    assert data["reden"] == reden


def test_de_regeling_als_geheel():
    soorten = _per_soort(omgeving.uitvoeren(_graaf(), {"bwb_id": IW}, beschikbaar=_alleen_graaf, roep=_roep({})))
    assert list(soorten) == ["grondslag"]
    assert soorten["grondslag"]["eerste"][0]["relatie"] == "berust-op-mij"


class _Poort:
    def __init__(self, gesprek_id: str = "") -> None:
        self.gesprek_id = gesprek_id


@pytest.mark.parametrize("documenten, poort, verwacht", [
    (False, _Poort("g1"), set()),
    (True, None, set()),
    (True, _Poort(""), {"kennisbank"}),  # de MCP-server (X10): de kennisbank, niet de documenten van een gesprek
    (True, _Poort("g1"), {"kennisbank", "documenten"}),
])
def test_documenten_alleen_met_vlag_en_poort(monkeypatch, documenten, poort, verwacht):
    gezien: dict[str, bool] = {}

    def nep(g, a, *, beschikbaar, roep):
        gezien.update({s: beschikbaar(s) for s in omgeving.SOORTEN})
        return "{}"
    monkeypatch.setattr(omgeving, "uitvoeren", nep)
    tools.dispatch("omgeving", _graaf(), {"bwb_id": IW, "artikel": "25"}, make_settings(documenten=documenten),
                   **({"documenten": poort} if poort is not None else {}))
    assert {s for s in ("kennisbank", "documenten") if gezien[s]} == verwacht
    assert not gezien["uitspraken"]  # geen connector in deze settings


def test_omgeving_staat_in_het_brede_profiel_en_niet_in_wetsanalyse():
    from agent.profielen import PROFIELEN

    assert "omgeving" in PROFIELEN["centraal_breed"].tools and "omgeving" in PROFIELEN["centraal"].tools
    for naam in ("retrieval", "duiding"):
        assert "omgeving" not in (PROFIELEN[naam].tools or ())


def test_een_connectorsoort_verwijst_voor_de_rest_naar_de_tool_van_de_bron():
    vervolg = {"tool": "zoek_uitspraken", "args": {"bwb_id": IW, "artikel": "25", "aantal": 25, "offset": 2}}
    roep = _roep({"zoek_uitspraken": {"status": "ok", "volledig": False, "aantal": 2, "totaal": 41, "vervolg": vervolg,
                                      "resultaten": [{"id": "ECLI:NL:HR:2005:AR7930"}, {"id": "ECLI:NL:HR:2001:AB1429"}]}})
    data = json.loads(omgeving.uitvoeren(_graaf(), {"bwb_id": IW, "artikel": "25", "soorten": ["uitspraken"]},
                                         beschikbaar=_alles_aan, roep=roep))
    assert data["telling"] == 41 and data["aantal"] == 2
    assert data["volledig"] is False and data["vervolg"] == vervolg


def test_een_vervangen_verwijzingstool_wijst_naar_de_omgeving():
    """Toolreview V5: verwijst_naar_deze en referenced_by staan niet meer bij de centrale agent; roept het model ze
    toch aan, dan zegt de weigering welke soort van `omgeving` hetzelfde doet."""
    from agent.agentvorm import agent_voor
    from agent.nodes.antwoord import BUITEN_PROFIEL, buiten_profiel
    from agent.overdracht import CENTRAAL, CENTRAAL_BREED

    breed = json.loads(buiten_profiel(agent_voor(CENTRAAL_BREED), "verwijst_naar_deze"))
    assert breed["reden"] == "tool_buiten_profiel" and "roep omgeving aan met soorten verwezen_door" in breed["aanwijzing"]
    # Sinds KR10 herzien staat omgeving in de kern: geen meer_tools ervoor.
    kern = json.loads(buiten_profiel(agent_voor(CENTRAAL), "get_context"))
    assert kern["aanwijzing"].startswith("get_context heb je niet: roep omgeving aan met soorten plaats, verwijst_naar")
    assert buiten_profiel(agent_voor(CENTRAAL), "geldigheid") == BUITEN_PROFIEL


def test_lezen_van_kiest_de_leestool_naar_de_soort_bepaling():
    assert omgeving.lezen_van("BWBR0004772", "6", "Artikel") == {"tool": "get_artikel",
                                                                 "args": {"bwb_id": "BWBR0004772", "artikel": "6"}}
    assert omgeving.lezen_van("BWBR0024096", "25.1", "Divisie")["tool"] == "get_bepaling"
    assert omgeving.lezen_van("", "6", "Artikel") is None and omgeving.lezen_van("BWBR0004772", "", "") is None
