"""De bronselectie per deelvraag vanuit haar gebeurtenissen (plan methode-gaten 2c-3): het vertrekpunt per deelvraag,
de terugval (stappen → werkgebied → zonder), één pool per gebeurtenis, het dossier en het gebeurteniskaartje."""
from __future__ import annotations

import asyncio

from agent import bronnen_vinden as bv
from agent import bronselectie, zoekvragen
from agent.werkgebied_context import context_tekst


def _kandidaat(iri: str, tekst: str) -> dict:
    return {"bron_iri": iri, "bwb_id": iri.split(":")[2], "zoekvraag": "b", "signaal": "voorwaarde", "zin": tekst,
            "tekst": tekst, "via": "omgeving"}


POOLS = {
    "verzoek om uitstel": [_kandidaat("urn:bwb:BWBR0004770:artikel:25:lid:1", "Het verzoek om uitstel wordt gedaan.")],
    "verlenen van uitstel": [_kandidaat("urn:bwb:BWBR0004770:artikel:25:lid:2",
                                        "De ontvanger kan uitstel verlenen onder voorwaarden."),
                             _kandidaat("urn:bwb:BWBR0004770:artikel:25:lid:1", "Het verzoek om uitstel wordt gedaan.")],
    "invordering": [_kandidaat("urn:bwb:BWBR0004770:artikel:9:lid:1", "De invordering van uitstel begint.")],
}


def _nep(monkeypatch) -> list[str]:
    gevraagd: list[str] = []

    def pool(graph, *, gebeurtenis, regelingen, buiten=None):
        gevraagd.append(gebeurtenis)
        return {"grondslag": [], "kandidaten": POOLS[gebeurtenis], "omgeving": [], "volledig": True,
                "regelingen": regelingen or ["BWBR0004770"]}

    monkeypatch.setattr(zoekvragen, "pool", pool)
    monkeypatch.setattr(bv, "bepaling_opties", lambda *a, **k: [])
    return gevraagd


def _zoek(invoer: dict) -> list[dict]:
    v = bv.Verzameling([])
    bv._deelvraag(object(), invoer, v)
    return v.lijst()


def test_het_vertrekpunt_per_deelvraag_en_de_terugval():
    werkgebied = {"gebeurtenis": "invordering"}
    assert bv.gebeurtenissen_van({"gebeurtenissen": [" verzoek  om uitstel", "verzoek om uitstel", ""]},
                                 werkgebied) == ("verzoek om uitstel",)
    assert bv.gebeurtenissen_van({}, werkgebied) == ("invordering",)
    assert bv.gebeurtenissen_van({"gebeurtenissen": []}, {}) == ()


def test_elke_deelvraag_zoekt_vanuit_haar_eigen_gebeurtenis_met_één_pool_per_gebeurtenis(monkeypatch):
    gevraagd = _nep(monkeypatch)
    invoer = {"naam": "Uitstel", "analysevraag": "Wanneer krijgt iemand uitstel?", "dossier": {"gebeurtenis": "invordering"},
              "deelvragen": [
                  {"id": "d1", "vraag": "Onder welke voorwaarden wordt uitstel verleend?",
                   "gebeurtenissen": ["verlenen van uitstel"]},
                  {"id": "d2", "vraag": "Hoe wordt het verzoek om uitstel gedaan?",
                   "gebeurtenissen": ["verzoek om uitstel", "verlenen van uitstel"]},
                  {"id": "d3", "vraag": "Wanneer begint de invordering van uitstel?"}]}
    kandidaten = _zoek(invoer)
    # Eén pool per gebeurtenis: "verlenen van uitstel" deelt d1 met d2; d3 valt terug op die van het werkgebied.
    assert sorted(gevraagd) == ["invordering", "verlenen van uitstel", "verzoek om uitstel"]
    per = {}
    for k in kandidaten:
        for b in k["bewijs"]:
            per.setdefault(b["detail"]["deelvraag_id"], []).append((k["bron_iri"].rsplit(":", 1)[1], b["detail"]))
    assert {iri for iri, _ in per["d1"]} == {"1", "2"}
    assert all(d.get("gebeurtenissen") == ["verlenen van uitstel"] for _, d in per["d1"])
    assert all("gebeurtenissen" not in d for _, d in per["d3"]), "de terugval draagt geen eigen gebeurtenissen"
    assert {iri for iri, _ in per["d3"]} == {"1"}


def test_zonder_enige_gebeurtenis_geen_pool(monkeypatch):
    gevraagd = _nep(monkeypatch)
    _zoek({"naam": "N", "analysevraag": "V?", "deelvragen": [{"id": "d1", "vraag": "Wanneer krijgt iemand uitstel?"}]})
    assert gevraagd == []


def test_meer_gebeurtenissen_om_de_beurt_elke_bepaling_één_keer(monkeypatch):
    _nep(monkeypatch)
    p = bv.Pools(object(), [], []).voor(("verzoek om uitstel", "verlenen van uitstel"))
    assert [k["bron_iri"][-1] for k in p["kandidaten"]] == ["1", "2"]
    assert p["volledig"] is True and p["regelingen"] == ["BWBR0004770"]
    assert bv.Pools(object(), [], []).voor(()) is None


DV = {"id": "d1", "vraag": "Wanneer verleent de ontvanger uitstel?", "status": "actief"}


def test_het_dossier_noemt_per_deelvraag_soort_en_gebeurtenissen():
    zonder = context_tekst({"naam": "Uitstel", "deelvragen": [DV, {**DV, "id": "d2", "vraag": "Wie beslist?",
                                                                    "soort": "direct", "gebeurtenissen": []}]})
    assert zonder == "Werkgebied: Uitstel\nDeelvragen:\n- Wanneer verleent de ontvanger uitstel?\n- Wie beslist?"
    met = context_tekst({"naam": "Uitstel", "deelvragen": [
        {**DV, "soort": "direct", "gebeurtenissen": [{"stap": "st-1", "nr": "S01.2", "gebeurtenis": "verlenen van uitstel"},
                                                     {"stap": "st-2", "nr": "S01.3", "gebeurtenis": "betalen"}]},
        {**DV, "id": "d2", "vraag": "Wat is een belastingschuld?", "soort": "begrippenkader"}]})
    assert met.splitlines()[2:] == [
        "- Wanneer verleent de ontvanger uitstel? (direct; gebeurtenissen: S01.2 verlenen van uitstel, S01.3 betalen)",
        "- Wat is een belastingschuld? (begrippenkader)"]


class _Api:
    def __init__(self, wg):
        self.wg = wg

    async def haal_werkgebied(self, wid):
        return self.wg


def test_met_een_gebeurtenis_bij_elke_deelvraag_vraagt_lex_niet_naar_die_van_het_werkgebied():
    ov = {"werkgebied_id": "w1", "naam": "Uitstel", "gebeurtenis": "", "revisie": 1,
          "deelvragen": [{"id": "d1", "status": "niet_gestart", "bronnen": [], "kandidaten": []}]}
    met = {"deelvragen": [{**DV, "gebeurtenissen": [{"nr": "S01.1", "gebeurtenis": "verzoek", "buiten_werkgebied": ""}]}]}
    stel_voor = lambda wg, regelingen: [{"gebeurtenis": "uitstel", "koppen": [], "genoemd": True, "score": 1.0}]  # noqa: E731
    kaart = asyncio.run(bronselectie._vraag_gebeurtenis(_Api(met), "w1", ov, stel_voor, "help mij de bronnen", "d1"))
    assert kaart is None
    buiten = {"deelvragen": [{**DV, "gebeurtenissen": [{"nr": "S01.1", "gebeurtenis": "verzoek",
                                                        "buiten_werkgebied": "elders"}]}]}
    assert bronselectie._gebeurtenis_per_deelvraag(buiten) is False
    assert bronselectie._gebeurtenis_per_deelvraag({"deelvragen": []}) is False
    # Vraagt de analist er zelf om, dan komt het kaartje wel.
    gevraagd = asyncio.run(bronselectie._vraag_gebeurtenis(_Api({**met, "regelingen": [], "bronnen": []}), "w1", ov, stel_voor,
                                                           "bepaal de gebeurtenis", "d1"))
    assert gevraagd is not None
