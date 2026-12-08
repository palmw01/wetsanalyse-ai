"""Het stapvoorstel uit de relaties (G10e, plan methode-gaten fase 5 §4, deel 5b): zonder model.

Getoetst: drie stappen (ontstaat, wijzigt, eindigt) met de toestand die doorloopt, een relatie die nog een voorstel van
de keten is, de gaten met hun reden, een stap die de jurist al invulde (nooit overschreven, de afwijking als verschil),
de route met *Overnemen* via de gewone PATCH, en dat het agent-token de route mag lezen."""
from __future__ import annotations

from sqlalchemy import insert

from app import db, scenario_voorstel as sv
from app.scenario_contracts import ScenarioInhoud
from gedeelde_bron import _nieuw, client, database, graaf  # noqa: F401

R_ONTSTAAT, R_WIJZIGT, R_EINDIGT, R_AFGEWEZEN = (f"R{n:016x}" for n in (1, 2, 3, 4))

ELEMENTEN = {
    "f-aanslag": {"tekst": "het opleggen van de aanslag", "klasse": "Rechtsfeit", "lifecycle": "human_approved"},
    "f-uitstel": {"tekst": "het verlenen van uitstel", "klasse": "Rechtsfeit", "lifecycle": "voorgesteld"},
    "f-betaling": {"tekst": "de betaling", "klasse": "Rechtsfeit", "lifecycle": "human_approved"},
    "f-los": {"tekst": "de aanmaning", "klasse": "Rechtsfeit", "lifecycle": "human_approved"},
    "rb-betalen": {"tekst": "de verplichting tot betaling van de aanslag", "klasse": "Rechtsbetrekking",
                   "lifecycle": "human_approved"},
    "rb-weg": {"tekst": "een verworpen betrekking", "klasse": "Rechtsbetrekking", "lifecycle": "rejected"},
}


def _relatie(rid: str, type_: str, van: str, naar: str, lifecycle: str = "human_approved", herkomst: str = "mens") -> dict:
    return {"id": rid, "type": type_, "van": {"soort": "element", "id": van}, "naar": {"soort": "element", "id": naar},
            "lifecycle": lifecycle, "herkomst": herkomst}


RELATIES = [
    _relatie(R_ONTSTAAT, "creeert", "f-aanslag", "rb-betalen"),
    _relatie(R_WIJZIGT, "wijzigt", "f-uitstel", "rb-betalen", lifecycle="voorgesteld", herkomst="agent"),
    _relatie(R_EINDIGT, "beeindigt", "f-betaling", "rb-betalen"),
    # Afgewezen telt niet, en een relatie van een ander type (geen rechtsgevolg) ook niet.
    _relatie(R_AFGEWEZEN, "creeert", "f-aanslag", "rb-weg", lifecycle="rejected"),
    _relatie("R" + "f" * 16, "voorwerp", "f-aanslag", "rb-betalen"),
]


def _stap(gebeurtenis: str, markering: str = "", begrip: str = "", **velden) -> dict:
    feit = {"markering_id": markering, "begrip_id": begrip} if markering or begrip else None
    return {"id": f"st-{gebeurtenis[:8].replace(' ', '-')}", "gebeurtenis": gebeurtenis, "rechtsfeit": feit,
            "toestand_voor": [], "toestand_na": [], "rechtsgevolgen": [], "bronnen": [], **velden}


DRIE = [_stap("aanslag opgelegd", "f-aanslag"), _stap("uitstel verleend", "f-uitstel"), _stap("aanslag betaald", "f-betaling")]


def _ids(rbs: list[dict]) -> list[str]:
    return [rb["verwijzing"]["id"] for rb in rbs]


def test_drie_stappen_ontstaat_wijzigt_eindigt():
    uit = sv.afleiden(DRIE, RELATIES, ELEMENTEN)
    een, twee, drie = (x["voorstel"] for x in uit)
    assert all(x["gaten"] == [] for x in uit)

    # Stap 1: vóór is leeg, de verplichting ontstaat, met de relatie als grondslag en de markering als verwijzing.
    assert een["toestand_voor"] == [] and _ids(een["toestand_na"]) == ["rb-betalen"]
    (g,) = een["rechtsgevolgen"]
    assert (g["effect"], g["grondslag"], g["rechtsbetrekking"]["verwijzing"]) == (
        "ontstaat", {"relatie_id": R_ONTSTAAT}, {"soort": "markering", "id": "rb-betalen"})
    assert g["rechtsbetrekking"]["tekst"] == ELEMENTEN["rb-betalen"]["tekst"]
    assert g["relatie"] == {"type": "creeert", "leesvorm": "creëert", "stand": "vastgesteld", "herkomst": "mens"}

    # Stap 2: vóór is de toestand na stap 1; wat wijzigt, wordt vervangen (een voorstel van de keten, met die stand).
    assert twee["toestand_voor"] == een["toestand_na"]
    (g,) = twee["rechtsgevolgen"]
    assert (g["effect"], g["relatie"]["stand"], g["relatie"]["herkomst"]) == ("wijzigt", "voorstel", "agent")
    assert _ids(twee["toestand_na"]) == ["rb-betalen"] and twee["toestand_na"][0]["relatie_stand"] == "voorstel"

    # Stap 3: wat eindigt, gaat eruit.
    assert drie["toestand_voor"] == twee["toestand_na"]
    assert [g["effect"] for g in drie["rechtsgevolgen"]] == ["eindigt"] and drie["toestand_na"] == []


def test_het_voorstel_past_in_het_contract_van_een_stap():
    """Overnemen is de gewone PATCH: zonder de sleutels die het voorstel erbij zet, is elke stap een geldige stap."""
    for st, x in zip(DRIE, sv.afleiden(DRIE, RELATIES, ELEMENTEN), strict=True):
        kaal = {v: [sv._kaal(y, v) for y in x["voorstel"][v]] for v in sv.VELDEN}
        ScenarioInhoud(naam="n", stappen=[{**st, **kaal}])


def test_de_gaten_met_hun_reden():
    stappen = [_stap("zonder rechtsfeit"), _stap("alleen een begrip", begrip="b-1"),
               _stap("markering weg", "f-bestaat-niet"), _stap("zonder relatie", "f-los"),
               _stap("buiten", "f-aanslag", buiten_werkgebied={"reden": "hoort bij de inning"}),
               _stap("betaald zonder schuld", "f-betaling")]
    uit = sv.afleiden(stappen, RELATIES, ELEMENTEN)
    assert [[g["code"] for g in x["gaten"]] for x in uit] == [
        ["geen_rechtsfeit"], ["rechtsfeit_zonder_markering"], ["markering_weg"], ["geen_relatie"],
        ["buiten_werkgebied"], ["eindigt_niet_in_toestand"]]
    assert uit[3]["gaten"][0]["reden"] == "Het rechtsfeit draagt geen relatie creëert, wijzigt of beëindigt."
    assert R_EINDIGT in uit[5]["gaten"][0]["reden"]
    # Waar een gat is, blijven de gevolgen leeg en loopt de toestand ongewijzigd door.
    assert all(x["voorstel"]["rechtsgevolgen"] == [] for x in uit[:5])

    # Een relatie naar een verworpen rechtsbetrekking is een gat; de afgewezen relatie zelf telt niet.
    eind = [_relatie(R_ONTSTAAT, "creeert", "f-aanslag", "rb-weg")]
    (x,) = sv.afleiden([_stap("a", "f-aanslag")], eind, ELEMENTEN)
    assert [g["code"] for g in x["gaten"]] == ["eindpunt_weg"] and x["voorstel"]["rechtsgevolgen"] == []


def test_wat_de_jurist_invulde_blijft_en_het_verschil_komt_in_beeld():
    eigen = {"tekst": "belastingschuld", "verwijzing": None, "bronnen": []}
    stappen = [_stap("aanslag opgelegd", "f-aanslag", toestand_na=[eigen]), *DRIE[1:]]
    (een, twee, _) = sv.per_stap(stappen, RELATIES, ELEMENTEN, "S01")
    assert een["nr"] == "S01.1" and een["toen"]["toestand_na"] == [eigen]
    # Het ingevulde veld blijft; de lege velden komen uit het voorstel.
    assert een["overnemen"]["toestand_na"] == [eigen]
    assert een["overnemen"]["rechtsgevolgen"] == een["voorstel"]["rechtsgevolgen"]
    assert een["over_te_nemen"] is True
    assert {(v["veld"], v["soort"]) for v in een["verschillen"]} == {
        ("toestand_na", "alleen_voorstel"), ("toestand_na", "alleen_scenario")}
    assert {v["label"] for v in een["verschillen"]} == {"belastingschuld", ELEMENTEN["rb-betalen"]["tekst"]}
    # Het voorstel van de volgende stap volgt de analyse, niet wat de jurist schreef.
    assert _ids(twee["voorstel"]["toestand_voor"]) == ["rb-betalen"]

    # Is alles overgenomen, dan is er niets meer over te nemen en geen verschil.
    overgenomen = [{**st, **{v: [sv._kaal(y, v) for y in s["overnemen"][v]] for v in sv.VELDEN}}
                   for st, s in zip(stappen, sv.per_stap(stappen, RELATIES, ELEMENTEN, "S01"), strict=True)]
    na = sv.per_stap(overgenomen, RELATIES, ELEMENTEN, "S01")
    assert [s["over_te_nemen"] for s in na] == [False, False, False]
    assert na[1]["verschillen"] == [] and na[2]["verschillen"] == []
    assert sv.telling(na) == {"stappen": 3, "met_voorstel": 3, "met_gat": 0, "over_te_nemen": 0}


# --- de route ----------------------------------------------------------------------------------------------------------

async def _vul_annotatie():
    async with db.get_engine().begin() as conn:
        for i, inhoud in ELEMENTEN.items():
            await conn.execute(insert(db.annotatie_v2_elementen).values(id=i, laag_id="laag", inhoud={"id": i, **inhoud}))
        for r in RELATIES:
            await conn.execute(insert(db.annotatie_v2_relaties).values(id=r["id"], laag_id="laag", inhoud=r))


async def test_de_route_en_overnemen_via_de_patch(client):
    await _vul_annotatie()
    wg = await _nieuw(client)
    stappen = [{k: v for k, v in st.items() if k != "id"} for st in DRIE]
    s = (await client.post(f"/v1/werkgebieden/{wg['id']}/scenarios",
                           json={"inhoud": {"naam": "Aanslag tot betaling", "stappen": stappen}})).json()
    url = f"/v1/werkgebieden/{wg['id']}/scenarios/{s['id']}"

    from sqlalchemy import event
    gelezen: list[str] = []

    def noteer(_conn, _cursor, statement, *_):
        if "FROM annotatie_v2_relaties" in statement:
            gelezen.append(statement)
    engine = db.get_engine().sync_engine
    event.listen(engine, "before_cursor_execute", noteer)
    try:
        r = await client.get(f"{url}/voorstel")
    finally:
        event.remove(engine, "before_cursor_execute", noteer)
    assert r.status_code == 200, r.text
    # Review api (8 dec 2026): de relatietabel wordt in SQL gefilterd, niet helemaal gelezen.
    assert gelezen and all("WHERE" in q for q in gelezen), gelezen
    v = r.json()
    assert (v["scenario_id"], v["sid"], v["revisie"]) == (s["id"], s["sid"], 1)
    assert v["telling"] == {"stappen": 3, "met_voorstel": 3, "met_gat": 0, "over_te_nemen": 3}
    st = v["stappen"][1]
    assert st["stap_id"] == s["inhoud"]["stappen"][1]["id"] and st["nr"] == f"{s['sid']}.2"
    g = st["voorstel"]["rechtsgevolgen"][0]
    # Gelezen zoals een scenario: met `bestaat`, `label` en de stand van de rechtsbetrekking.
    assert g["grondslag"] == {"relatie_id": R_WIJZIGT, "bestaat": True, "label": "wijzigt"}
    assert g["rechtsbetrekking"]["stand"] == "geanalyseerd" and g["rechtsbetrekking"]["verwijzing"]["bestaat"]
    assert g["relatie"]["stand"] == "voorstel"

    # Overnemen is de gewone PATCH met een revisie (de werkplek laat weg wat de api afleidt, `teBewaren`).
    inhoud = s["inhoud"]
    for stap, voorstel in zip(inhoud["stappen"], v["stappen"], strict=True):
        for veld in sv.VELDEN:
            stap[veld] = [sv._kaal(y, veld) for y in voorstel["overnemen"][veld]]
    schoon = {**{k: inhoud[k] for k in ("naam", "praktijkvoorbeeld_id", "happy", "variant_van", "afwijking",
                                       "rechtssubject", "toelichting")},
              "stappen": [{k: x[k] for k in ("id", "gebeurtenis", "moment", "soort", "toelichting", "bronnen",
                                             "buiten_werkgebied", *sv.VELDEN)}
                          | {"rechtsfeit": {k: x["rechtsfeit"][k] for k in ("markering_id", "begrip_id")}}
                          for x in inhoud["stappen"]]}
    for x in schoon["stappen"]:
        x["bronnen"] = [{"soort": b["soort"], "id": b["id"]} for b in x["bronnen"]]
    r = await client.patch(url, json={"verwachte_revisie": v["revisie"], "inhoud": schoon})
    assert r.status_code == 200, r.text
    v = (await client.get(f"{url}/voorstel")).json()
    assert v["revisie"] == 2 and v["telling"]["over_te_nemen"] == 0

    assert (await client.get(f"/v1/werkgebieden/{wg['id']}/scenarios/onbekend/voorstel")).status_code == 404


def test_het_agent_token_leest_het_voorstel_en_beslist_niets():
    from app import agent_toegang
    assert agent_toegang.mag(agent_toegang.AGENT_CLIENT, "GET", "/werkgebieden/{a}/scenarios/{b}/voorstel")
    assert not agent_toegang.mag(agent_toegang.AGENT_CLIENT, "POST", "/werkgebieden/{a}/scenarios/{b}/voorstel")
