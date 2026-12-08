"""De regels-agent (R5, ADR-018 bijlage A §2.2): vijf taken in code, op de kern (`agent/regels_kern.py`) en een
nep-api. Een conceptregel is een voorstel met herkomst `lex`; de stand per uitvoer zet hij met de stap-route, nooit met
de besluitroute; een ontbrekend begrip maakt hij niet."""
from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path

import pytest

from agent import regels_kern as kern
from agent.agents import Context, regels, register
from agent.overdracht import TAAKAGENTS
from agent.werkgebied_context import context_tekst
from agent.wetsanalyse_api import WetsanalyseApiFout

SET = json.loads((Path(__file__).resolve().parents[2] / "eval" / "regelsets" / "klein.json").read_text(encoding="utf-8"))


def _dossier(**vervang) -> kern.Dossier:
    d = copy.deepcopy(SET["dossier"])
    d.update(vervang)
    return kern.Dossier.uit(d)


# --- de kern --------------------------------------------------------------------------------------------------------

def test_de_inventaris_vindt_de_drie_soorten_dragers():
    d = _dossier()
    per = {}
    for x in kern.inventaris(d):
        per.setdefault(x.soort, []).append(x.element_id)
    assert per == {"afleidingsregel": ["e1", "e9"], "rechtsbetrekking": ["e6"], "tijdsaanduiding": ["e8"]}
    # Een Rechtsbetrekking zonder voorwaarde is geen drager; een Tijdsaanduiding aan een Afleidingsregel ook niet.
    zonder = copy.deepcopy(SET["dossier"])
    zonder["bepalingen"][1]["lijst"]["relaties"] = []
    assert "e6" not in {x.element_id for x in kern.inventaris(kern.Dossier.uit(zonder))}


def test_van_onder_naar_boven_volgt_de_keten():
    """De uitvoer van een regel die de keten eerder zet, komt eerder (bijlage A §5.2)."""
    d = _dossier()
    volgorde = [x.element_id for x in kern.inventaris(d)]
    assert volgorde.index("e6") < volgorde.index("e1"), "r1 (uitstel) staat in de keten, de rest niet"


def test_een_concept_uit_het_skelet():
    d = _dossier()
    groepen = kern.per_uitvoer(kern.inventaris(d))
    c = kern.concept(d, groepen["b1"])
    assert (c.soort, c.uitvoer, [i["naam"] for i in c.invoer]) == ("rekenregel", "termijnbedrag",
                                                                    ["belastingschuld", "percentage"])
    assert c.regelbegrip_id == "b4" and not c.ontbreekt
    a = c.aanmaak
    assert a["herkomst"] == "lex" and a["inhoud"]["uitvoer_begrip_id"] == "b1"
    assert [i["rol"] for i in a["inhoud"]["invoer"]] == ["invoer", "parameter"]
    assert {(x["element_id"], x["rol"]) for x in a["dragers"]} >= {("e1", "grondslag"), ("e2", "uitvoer")}
    assert [t["soort"] for t in a["inhoud"]["gevallen"][0]["uitkomst"]] == ["begrip", "tekst", "begrip"]


def test_een_ontbrekend_begrip_maakt_de_agent_niet():
    d = _dossier()
    c = kern.concept(d, kern.per_uitvoer(kern.inventaris(d))["el:e8"])
    assert c.aanmaak is None and any("uitvoer" in o for o in c.ontbreekt)


def test_de_gaten_komen_van_de_api_en_worden_niet_nagerekend():
    codes = {(g["code"], g["waar"]["soort"]) for g in kern.gaten(_dossier())}
    assert codes == {("geen_uitvoer", "skelet"), ("voorwaarde_zonder_begrip", "regel"), ("kring", "keten")}


@pytest.mark.parametrize(("a", "b", "uitkomst"), [
    ({"voorwaarden": {"verband": "alle", "delen": [{"element_ids": ["x"]}]}},
     {"voorwaarden": {"verband": "alle", "delen": [{"element_ids": ["x"], "niet": True}]}}, kern.SLUITEN_UIT),
    ({}, {"voorwaarden": {"verband": "alle", "delen": [{"element_ids": ["x"]}]}}, kern.SLUITEN_NIET_UIT),
    ({"voorrang": 1}, {}, kern.SLUITEN_UIT),
    ({"voorwaarden": {"verband": "een_van", "delen": [{"element_ids": ["x"]}]}},
     {"voorwaarden": {"verband": "alle", "delen": [{"element_ids": ["y"]}]}}, kern.NIET_VAST_TE_STELLEN),
])
def test_uitsluiting_per_paar(a, b, uitkomst):
    """Wat de code niet kan vaststellen, is een open punt voor de jurist, geen oordeel."""
    assert kern.paar(a, b) == uitkomst


def test_de_uitsluiting_en_een_kring():
    d = _dossier()
    [u] = kern.uitsluiting(d)
    assert u["uitvoer_begrip_id"] == "b5" and u["paren"][0]["uitkomst"] == kern.SLUITEN_UIT
    assert kern.kringen(d) == [["r2", "r3"]]


def test_voorbeelden_uit_de_voorwaarden():
    d = _dossier()
    rijen = kern.voorbeelden(d.regels[0], {b["id"]: b["naam"] for b in d.begrippen})
    soorten = [r["soort"] for r in rijen if r["geval"] == "A"]
    assert soorten[:2] == ["normaal", "niet_vervuld"] and soorten.count("grens") == 3
    assert any("net boven" in r["invoer"] and "501" in r["invoer"] for r in rijen)
    assert all(r["uitkomst"] == "open" for r in rijen), "de uitkomst geeft de jurist"


# --- de agent met een nep-api ---------------------------------------------------------------------------------------

class NepApi:
    def __init__(self, *, conflict: bool = False) -> None:
        self.voorgesteld: list[dict] = []
        self.stappen: list[tuple[str, str]] = []
        self.conflict = conflict
        d = SET["dossier"]
        self._lijst = {b["bron_iri"]: b["lijst"] for b in d["bepalingen"]}
        self._skelet = {b["bron_iri"]: b["skelet"] for b in d["bepalingen"]}

    async def haal_werkgebied(self, wg):
        if wg == "weg":
            raise WetsanalyseApiFout("niet gevonden", status=404)
        return {"id": wg, "bronnen": [{"id": f"s{n}", "bron_iri": b["bron_iri"], "label": b["label"], "rol": "analyseren"}
                                      for n, b in enumerate(SET["dossier"]["bepalingen"])]}

    async def haal_weergave(self, bron_iri, vorm):
        return self._lijst[bron_iri] if vorm == "lijst" else self._skelet[bron_iri]

    async def lijst_begrippen(self, wg):
        return {"begrippen": [{"id": b["id"], "inhoud": {"naam": b["naam"]}, "status": b["status"]}
                              for b in SET["dossier"]["begrippen"]], "primair": SET["dossier"]["primair"]}

    async def lijst_regels(self, wg):
        return copy.deepcopy(SET["dossier"]["regels"])

    async def haal_hierarchie(self, wg):
        return copy.deepcopy(SET["dossier"]["keten"])

    async def haal_werkvoortgang(self, wg, soort):
        assert soort == "regels"
        return []

    async def zet_werkvoortgang(self, wg, soort, onderwerp, actie, *, verwachte_revisie=None, label=""):
        self.stappen.append((onderwerp, actie))
        return {"onderwerp": onderwerp, "stand": "in_behandeling", "revisie": 1}

    async def stel_regel_voor(self, wg, aanmaak):
        if self.conflict:
            raise WetsanalyseApiFout("al een regel", status=409, reden="uitvoer_heeft_regel")
        self.voorgesteld.append(aanmaak)
        return {"id": f"r-nieuw-{len(self.voorgesteld)}", "status": "concept"}


def _voer(taak: str, api: NepApi, **extra):
    invoer = register.invoer("regels", taak, {"werkgebied_id": "wg-klein", **extra})
    return asyncio.run(regels.voer_uit(invoer, Context(api=api, settings=None)))


def test_de_agent_staat_in_het_register_en_bij_de_overdracht():
    assert register.AGENTS["regels"] is regels and "regels" in TAAKAGENTS
    assert regels.MODEL_TAKEN == frozenset(), "alles in code (K2 is een latere keuze)"


def test_opstellen_stelt_alleen_voor_wat_kan_en_zet_de_stand():
    api = NepApi()
    u = _voer("opstellen", api)
    assert u.status == "ok" and u.voorstellen == ["r-nieuw-1"]
    [a] = api.voorgesteld
    assert a["herkomst"] == "lex" and a["inhoud"]["uitvoer_begrip_id"] == "b1"
    assert api.stappen == [("b1", "starten"), ("b1", "afronden")], "alleen de stap-route, nooit een besluit"
    assert "accorderen doe jij" in u.tekst and "ontbreekt" in u.tekst
    assert "uitstel van betaling" not in u.tekst.split("ontbreekt")[0], "een uitvoer met een regel slaat hij over"
    assert u.meting["model"] is False


def test_een_conflict_bij_de_api_is_geen_dubbele_regel():
    u = _voer("opstellen", NepApi(conflict=True))
    assert u.status == "ok" and u.voorstellen == []


def test_inventariseren_toetsen_uitsluiting_en_voorbeelden():
    api = NepApi()
    inv = _voer("inventariseren", api)
    assert "termijnbedrag" in inv.tekst and inv.meting["dragers"] == {"afleidingsregel": 2, "rechtsbetrekking": 1,
                                                                       "tijdsaanduiding": 1}
    assert "3 gaten" in _voer("volledigheidstoets", api).tekst
    uit = _voer("uitsluiting_toetsen", api)
    assert "sluiten elkaar uit" in uit.tekst and "kring" in uit.tekst
    vb = _voer("voorbeelden", api, regel_id="r1")
    assert vb.status == "ok" and vb.artefact["ref"]["regel_id"] == "r1"
    assert api.voorgesteld == [] and api.stappen == [], "lezen en toetsen schrijven niets"


def test_zonder_werkgebied_of_regel_vraagt_de_agent_het():
    assert _voer("voorbeelden", NepApi()).status == "geweigerd"
    invoer = register.invoer("regels", "inventariseren", {"werkgebied_id": ""})
    assert asyncio.run(regels.voer_uit(invoer, Context(api=NepApi(), settings=None))).status == "geweigerd"
    invoer = register.invoer("regels", "inventariseren", {"werkgebied_id": "weg"})
    assert asyncio.run(regels.voer_uit(invoer, Context(api=NepApi(), settings=None))).status == "geweigerd"


def test_een_regel_als_object_gaat_mee():
    p = register.parameters("regels", "voorbeelden", onderwerp={"soort": "regel", "id": "r1", "werkgebied_id": "wg"})
    assert p == {"werkgebied_id": "wg", "regel_id": "r1"}


# --- het dossier van het gesprek ------------------------------------------------------------------------------------

def test_het_dossier_noemt_de_stand_van_de_regels():
    wg = {"naam": "Termijnen", "werkvoortgang": {"telling": {"regels": {"in_behandeling": 1, "voorlopig_afgerond": 2}},
                                                 "onderwerpen": [{"soort": "regels", "onderwerp": "b1",
                                                                  "label": "termijnbedrag", "stand": "in_behandeling"}]}}
    tekst = context_tekst(wg)
    assert "Stand van de afleidingsregels per uitvoer (1 in behandeling, 2 voorlopig afgerond):" in tekst
    assert "- termijnbedrag: in behandeling" in tekst
    assert context_tekst({"naam": "Termijnen", "werkvoortgang": {"telling": {}}}) == "Werkgebied: Termijnen", \
        "zonder stand byte-gelijk"


# --- de vormen uit Termijnen (fase 4c) ------------------------------------------------------------------------------

def test_een_tijdsaanduiding_die_alleen_kwalificeert_is_geen_drager():
    """Bijlage A §2.2: alleen een Tijdsaanduiding die een tijdstip afleidt (invoer of operand erin). In Termijnen gaf
    elke losse termijn ("zes weken") anders een eigen regel (40 dragers, geen enkele verwacht)."""
    ids = {x.element_id for x in kern.inventaris(_dossier())}
    assert "e8" in ids and "e11" not in ids


@pytest.mark.parametrize(("naam", "kern_"), [("bepalen van het aantal termijnen", "aantal termijnen"),
                                             ("Bepalen termijnbedrag", "termijnbedrag"),
                                             ("bepalen van de vervaldagen van de termijnen", "vervaldagen van de termijnen"),
                                             ("termijnbedrag", "")])
def test_wat_een_regelbegrip_bepaalt(naam, kern_):
    assert kern.regelbegrip_kern(naam) == kern_


def test_de_uitvoer_volgt_uit_het_regelbegrip_van_de_drager():
    """Termijnen: aan de Afleidingsregel zelf hangt "bepalen van …", zonder uitvoerrelatie. Dan is dat het regelbegrip,
    en het uitvoerbegrip het begrip met die naam, of het langste waarmee de naam begint."""
    d = copy.deepcopy(SET["dossier"])
    d["bepalingen"][0]["lijst"]["relaties"] = [r for r in d["bepalingen"][0]["lijst"]["relaties"] if r["type"] != "uitvoer"]
    d["bepalingen"][0]["skelet"]["regels"][0]["uitvoer"] = []
    d["begrippen"] += [{"id": "rb", "naam": "bepalen van de termijnbedragen", "status": "concept"}]
    d["primair"]["e1"] = {"begrip_id": "rb", "naam": "bepalen van de termijnbedragen"}
    dos = kern.Dossier.uit(d)
    [x] = [x for x in kern.inventaris(dos) if x.element_id == "e1"]
    assert (x.begrip_id, x.regelbegrip_id) == ("b1", "rb")
    c = kern.concept(dos, kern.per_uitvoer(kern.inventaris(dos))["b1"])
    assert c.regelbegrip_id == "rb" and c.uitvoer == "termijnbedrag"
    assert dos.uitvoer_van_regelbegrip("bepalen van iets anders") is None


# --- invoer als begrip, keuze, bevoegdheid en toepassing (meting R5, 8 dec 2026) -------------------------------------

def test_een_begrip_op_naam_en_in_de_tekst():
    d = _dossier()
    assert d.begrip_op_naam("De belastingschuld")["id"] == "b2"
    assert d.begrip_op_naam("belastingschuld bedraagt") is None
    assert [b["id"] for b in d.begrippen_in("het percentage van de belastingschuld en de belastingschuld")] == ["b3", "b2"]
    assert d.begrippen_in("bepalen termijnbedrag") == [{"id": "b1", "naam": "termijnbedrag"}], "nooit een regelbegrip"


def _keuze_dossier() -> dict:
    """Een Afleidingsregel zonder skelet in een bepaling met twee waarden van één uitvoer en een losse invoer."""
    d = copy.deepcopy(SET["dossier"])
    iri = "urn:bwb:BWBR9999999:artikel:9"
    def e(i, klasse, tekst, start):
        return {"id": i, "klasse": klasse, "tekst": tekst, "eigenaar_iri": iri, "lifecycle": "human_approved",
                "ankers": [{"start": start, "eind": start + len(tekst)}]}
    d["bepalingen"].append({"bron_iri": iri, "label": "art. 9", "rol": "analyseren", "skelet": {"regels": []},
                            "lijst": {"relaties": [], "elementen": [
                                e("k1", "Variabele en variabelewaarde", "maandelijks", 0),
                                e("k2", "Variabele en variabelewaarde", "het bedrag", 20),
                                e("k3", "Afleidingsregel", "Dan wordt in één keer betaald", 40),
                                e("k4", "Variabele en variabelewaarde", "één keer", 51)]}})
    d["begrippen"] += [{"id": "w", "naam": "wijze van betalen", "status": "concept"},
                       {"id": "wb", "naam": "bepalen van de wijze van betalen", "status": "concept"},
                       {"id": "bd", "naam": "bedrag", "status": "concept"}]
    d["primair"].update({"k1": {"begrip_id": "w", "naam": "wijze van betalen"},
                         "k4": {"begrip_id": "w", "naam": "wijze van betalen"},
                         "k2": {"begrip_id": "bd", "naam": "bedrag"},
                         "k3": {"begrip_id": "wb", "naam": "bepalen van de wijze van betalen"}})
    return d


def test_een_keuze_is_een_beslisregel_met_een_geval_per_waarde():
    dos = kern.Dossier.uit(_keuze_dossier())
    c = kern.concept(dos, kern.per_uitvoer(kern.inventaris(dos))["w"])
    assert (c.soort, [g["label"] for g in c.gevallen]) == ("beslisregel", ["één keer", "maandelijks"])
    assert "keuze" in c.waarom and [i["naam"] for i in c.invoer] == ["bedrag"]
    assert any("dezelfde bepaling" in s for s in c.signalen), "invoer zonder relatie zegt het concept"
    assert c.aanmaak is not None


def test_een_rechtsbetrekking_in_een_afleidingsregel_is_de_drager():
    """De skill: een beslisregel over een bevoegdheid rust op de Rechtsbetrekking, niet op de Afleidingsregel eromheen."""
    d = _keuze_dossier()
    d["bepalingen"][-1]["lijst"]["elementen"].append(
        {"id": "k5", "klasse": "Rechtsbetrekking", "tekst": "wordt", "eigenaar_iri": "urn:bwb:BWBR9999999:artikel:9",
         "lifecycle": "human_approved", "ankers": [{"start": 44, "eind": 49}]})
    d["begrippen"].append({"id": "bv", "naam": "bevoegdheid", "status": "concept"})
    d["begrippen"].append({"id": "bbv", "naam": "bepalen van de bevoegdheid", "status": "concept"})
    d["primair"].update({"k5": {"begrip_id": "bv", "naam": "bevoegdheid"},
                         "k3": {"begrip_id": "bbv", "naam": "bepalen van de bevoegdheid"}})
    dos = kern.Dossier.uit(d)
    [x] = [x for x in kern.inventaris(dos) if x.begrip_id == "bv"]
    assert (x.soort, x.element_id, x.regelbegrip_id) == ("rechtsbetrekking", "k5", "bbv")
    assert "k3" not in {y.element_id for y in kern.inventaris(dos)}
    assert kern.concept(dos, [x]).soort == "beslisregel"


def test_een_toepassing_van_een_andere_bepaling_is_grondslag_van_dat_geval():
    d = copy.deepcopy(SET["dossier"])
    bron = d["bepalingen"][0]["bron_iri"]
    d["bepalingen"][1]["lijst"]["elementen"].append(
        {"id": "t1", "klasse": "Afleidingsregel", "tekst": "is artikel 1 van toepassing", "lifecycle": "human_approved",
         "eigenaar_iri": d["bepalingen"][1]["bron_iri"], "ankers": [{"start": 0, "eind": 27}]})
    d["bepalingen"][1]["lijst"]["relaties"].append(
        {"id": "Rt", "type": "toepassing", "van": {"id": "t1", "soort": "element"},
         "naar": {"id": bron, "soort": "bron", "tekst": "art. 1"}})
    for e in d["bepalingen"][0]["lijst"]["elementen"]:
        e.setdefault("eigenaar_iri", bron)
    dos = kern.Dossier.uit(d)
    groep = kern.per_uitvoer(kern.inventaris(dos))["b1"]
    assert {x.element_id for x in groep} == {"e1", "t1"}
    c = kern.concept(dos, groep)
    assert len(c.gevallen) == 1 and set(c.grondslag) == {"e1", "t1"}
    assert any("van toepassing" in s for s in c.signalen)


def test_opstellen_zegt_dat_het_een_proef_is():
    u = _voer("opstellen", NepApi())
    assert u.tekst.startswith("*Dit is een proef:*") and u.meting["proef"] is True
    assert "proef" not in _voer("inventariseren", NepApi()).tekst
