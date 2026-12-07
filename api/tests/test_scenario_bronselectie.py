"""De bronselectie per deelvraag vanuit haar gebeurtenissen (plan methode-gaten 2c-3).

Een deelvraag draagt de gebeurtenissen van de stappen waaraan ze hangt; de invoer van de bronnenrun neemt ze per
deelvraag mee, zodat een nieuwe koppeling een nieuwe zoekronde is. Zonder koppeling blijft de invoer (en dus de run-id)
wat hij was."""
from __future__ import annotations

from app.bronnen_run_store import invoer_id, invoer_van
from gedeelde_bron import client, database, graaf  # noqa: F401
from test_scenarios import _happy, _met_deelvragen, _patch_deelvraag, _url, _wg_met_voorbeelden


async def test_de_gebeurtenissen_van_de_stappen_gaan_per_deelvraag_in_de_invoer(client):
    wg = await _wg_met_voorbeelden(client)
    s = (await client.post(_url(wg), json={"inhoud": _happy(wg)})).json()
    st1, st2 = [x["id"] for x in s["inhoud"]["stappen"]]
    wg, (dv1, dv2) = await _met_deelvragen(
        client, wg, {"vraag": "Wanneer verleent de ontvanger uitstel?"},
        {"vraag": "Wat is een belastingschuld?", "soort": "begrippenkader"})
    voor = invoer_van((await client.get(f"/v1/werkgebieden/{wg['id']}")).json())
    assert voor["deelvragen"] == [{"id": dv1["id"], "vraag": dv1["vraag"]}, {"id": dv2["id"], "vraag": dv2["vraag"]}]

    await _patch_deelvraag(client, wg["id"], dv1["id"], stappen=[st2, st1])
    wg = (await client.get(f"/v1/werkgebieden/{wg['id']}")).json()
    d1 = next(d for d in wg["deelvragen"] if d["id"] == dv1["id"])
    assert d1["gebeurtenissen"] == [
        {"stap": st2, "nr": "S01.2", "gebeurtenis": "verlenen van uitstel", "buiten_werkgebied": ""},
        {"stap": st1, "nr": "S01.1", "gebeurtenis": "verzoek om uitstel van betaling", "buiten_werkgebied": ""}]
    na = invoer_van(wg)
    assert na["deelvragen"][0]["gebeurtenissen"] == ["verlenen van uitstel", "verzoek om uitstel van betaling"]
    assert "gebeurtenissen" not in na["deelvragen"][1]
    assert invoer_id(na) != invoer_id(voor), "een nieuwe koppeling is een nieuwe zoekronde"


def test_zonder_koppeling_of_buiten_het_werkgebied_geen_sleutel():
    basis = {"naam": "N", "analysevraag": "V?", "bronnen": []}
    zonder = {**basis, "deelvragen": [{"id": "d1", "vraag": "Wanneer?", "status": "actief", "gebeurtenissen": []}]}
    assert invoer_van(zonder)["deelvragen"] == [{"id": "d1", "vraag": "Wanneer?"}]
    buiten = {**basis, "deelvragen": [{"id": "d1", "vraag": "Wanneer?", "status": "actief", "gebeurtenissen": [
        {"stap": "st-1", "nr": "S01.1", "gebeurtenis": "verzoek", "buiten_werkgebied": "elders geregeld"},
        {"stap": "st-2", "nr": "S01.2", "gebeurtenis": "  ", "buiten_werkgebied": ""},
        {"stap": "st-3", "nr": "S01.3", "gebeurtenis": "beslissing  op het verzoek", "buiten_werkgebied": ""},
        {"stap": "st-4", "nr": "S02.1", "gebeurtenis": "beslissing op het verzoek", "buiten_werkgebied": ""}]}]}
    assert invoer_van(buiten)["deelvragen"][0]["gebeurtenissen"] == ["beslissing op het verzoek"]
