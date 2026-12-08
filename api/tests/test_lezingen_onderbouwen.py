"""Lezingen onderbouwen (G12, plan methode-gaten fase 5, 5d): een bron met haar letterlijke passage bij een lezing van een
open punt, en een voorstel `interpretatie` bij een begrip. Een onderbouwing is geen beslissing: de route voegt
toe (een vondst van Lex vervangt zijn eerdere bij dezelfde bron), het agent-token mag haar, en de keuze, de status, `te_toetsen` en de regels blijven staan."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app import agent_toegang, open_punten, regel_store
from app.begrip_voorstel_contracts import VoorstelInvoer
from app.open_punt_contracts import Lezing, OnderbouwingInvoer, OpenPuntInhoud
from app.open_punt_store import behoud_onderbouwing
from app.werkgebied_rapport import OpenPunt, OpenPuntLezing, OpenPuntOnderbouwing, open_punten_regels
from gedeelde_bron import client, database, graaf, snapshot2  # noqa: F401
from test_begrip_voorstellen import _begrip, _neem_over, _pad, _run, _uitkomst
from test_begrippen_runs import _werkgebied
from test_open_punten import _keuze, _opzet, _url

MVT = {"soort": "wetsgeschiedenis", "vindplaats": "kst-35302-3", "duiding": "De MvT spreekt van het jaar.",
       "passage": "De saldering vindt plaats over het kalenderjaar."}
HR = {"soort": "jurisprudentie", "vindplaats": "ecli:nl:hr:2020:1234", "instantie": "Hoge Raad",
      "onherroepelijk": "ja", "passage": "Het hof heeft terecht geoordeeld dat per termijn wordt gesaldeerd."}


# --- het contract -------------------------------------------------------------------------------------------

def test_een_lezing_zonder_onderbouwing_blijft_byte_gelijk():
    assert "onderbouwing" not in Lezing(label="A", omschrijving="x").model_dump()
    inhoud = OpenPuntInhoud(soort="onderzoekspunt", vraag="v", hangt_aan=[{"soort": "regel", "id": "r1"}])
    assert "onderbouwing" not in inhoud.model_dump(mode="json")


def test_de_invoer_draagt_de_vorm_van_een_interpretatiebron_met_passage():
    o = OnderbouwingInvoer(lezing="A", bronnen=[HR])
    assert o.bronnen[0].vindplaats == "ECLI:NL:HR:2020:1234" and o.bronnen[0].onherroepelijk == "ja"
    with pytest.raises(ValidationError):                                  # geen passage
        OnderbouwingInvoer(bronnen=[{**MVT, "passage": "  "}])
    with pytest.raises(ValidationError):                                  # vormtoets van de vindplaats
        OnderbouwingInvoer(bronnen=[{**MVT, "vindplaats": "de MvT"}])
    with pytest.raises(ValidationError):                                  # wie het vond zet de api
        OnderbouwingInvoer(bronnen=[{**MVT, "door": "lex"}])
    with pytest.raises(ValidationError):                                  # geen keuze langs deze weg
        OnderbouwingInvoer(bronnen=[MVT], gekozen="A")
    with pytest.raises(ValidationError):
        OnderbouwingInvoer(bronnen=[])


def test_een_patch_neemt_de_onderbouwing_over_per_label_en_verliest_niets():
    vondst = {**MVT, "door": "lex", "op": "2026-12-08"}
    oud = {"lezingen": [{"label": "A", "omschrijving": "a", "onderbouwing": [vondst]},
                        {"label": "B", "omschrijving": "b", "onderbouwing": [{**vondst, "passage": "Anders."}]}]}
    # De client stuurt een verzonnen onderbouwing mee bij A en laat B weg: A houdt de bewaarde, die van B gaat naar het punt.
    nieuw = {"lezingen": [{"label": "A", "omschrijving": "a2", "onderbouwing": [{**vondst, "passage": "Verzonnen."}]}]}
    uit = behoud_onderbouwing(oud, nieuw)
    assert uit["lezingen"] == [{"label": "A", "omschrijving": "a2", "onderbouwing": [vondst]}]
    assert [x["passage"] for x in uit["onderbouwing"]] == ["Anders."]
    # Zonder onderbouwing komt er geen leeg veld bij.
    assert behoud_onderbouwing({"lezingen": [{"label": "A"}]}, {"lezingen": [{"label": "A"}]}) == {"lezingen": [{"label": "A"}]}


# --- de route -----------------------------------------------------------------------------------------------

def test_het_agent_token_mag_onderbouwen_maar_niet_beslissen():
    pad = "/werkgebieden/{a}/open-punten/{b}"
    assert agent_toegang.mag(agent_toegang.AGENT_CLIENT, "POST", f"{pad}/onderbouwing")
    assert not agent_toegang.mag(agent_toegang.AGENT_CLIENT, "POST", f"{pad}/besluit")
    assert not agent_toegang.mag(agent_toegang.AGENT_CLIENT, "PATCH", pad)


async def test_onderbouwen_voegt_toe_en_beslist_niets(client, monkeypatch):
    wg, ids = await _opzet(client)
    p = (await client.post(_url(wg), json={"inhoud": _keuze([{"soort": "markering", "id": ids["ar"]}])})).json()
    p = (await client.post(_url(wg, p["id"], "besluit"), json={"verwachte_revisie": 1, "gekozen": "A",
                                                             "methode": "grammaticaal", "motivering": "Lid 2."})).json()
    naar_concept = []
    monkeypatch.setattr(regel_store, "naar_concept_door_open_punt", lambda *a, **k: naar_concept.append(a))
    # Het agent-token is in deze tests "anonymous": dan heet de vinder Lex.
    monkeypatch.setattr(open_punten, "AGENT_CLIENT", "anonymous")

    r = await client.post(_url(wg, p["id"], "onderbouwing"), json={"lezing": "B", "bronnen": [MVT, HR]})
    assert r.status_code == 200, r.text
    q = r.json()
    b = next(x for x in q["inhoud"]["lezingen"] if x["label"] == "B")
    assert [x["vindplaats"] for x in b["onderbouwing"]] == ["kst-35302-3", "ECLI:NL:HR:2020:1234"]
    assert {x["door"] for x in b["onderbouwing"]} == {"lex"} and b["onderbouwing"][0]["passage"] == MVT["passage"]
    # Keuze, status en te_toetsen staan er nog zo; geen regel naar concept.
    assert (q["status"], q["keuze"], q["inhoud"]["te_toetsen"]) == (p["status"], p["keuze"], p["inhoud"]["te_toetsen"])
    assert q["revisie"] == p["revisie"] + 1 and naar_concept == []

    # Dezelfde vondst nog eens: geen revisie. Een bron bij het punt zelf, zonder lezing.
    r = await client.post(_url(wg, p["id"], "onderbouwing"), json={"lezing": "B", "bronnen": [MVT]})
    assert r.json()["revisie"] == q["revisie"]
    r = await client.post(_url(wg, p["id"], "onderbouwing"), json={"bronnen": [{**MVT, "passage": "Elders."}]})
    assert [x["passage"] for x in r.json()["inhoud"]["onderbouwing"]] == ["Elders."]

    # De audit noemt het, met wie het vond; een onbekende lezing en een verouderde revisie zijn fouten.
    rev = (await client.get(_url(wg, p["id"], "revisies"))).json()["revisies"]
    assert any(x["actie"] == "open-punt-onderbouwd" and x["detail"]["door"] == "lex" for x in rev)
    r = await client.post(_url(wg, p["id"], "onderbouwing"), json={"lezing": "Z", "bronnen": [MVT]})
    assert r.status_code == 422 and r.json()["detail"]["fout"] == "lezing_onbekend"
    r = await client.post(_url(wg, p["id"], "onderbouwing"), json={"verwachte_revisie": 1, "bronnen": [HR]})
    assert r.status_code == 412


async def test_een_nieuwe_vondst_van_lex_vervangt_de_vorige_met_dezelfde_bron(client, monkeypatch):
    """Nameting leesronde 9 dec 2026: dezelfde kst kwam in een tweede ronde als tweede onderbouwing bij het punt, en de
    oude, foute bleef staan. Een vondst van Lex met dezelfde bron (soort en vindplaats) vervangt nu de vorige van Lex,
    ook bij een andere lezing; een vondst van de jurist blijft staan, en een gelijke vondst geeft geen revisie."""
    wg, ids = await _opzet(client)
    p = (await client.post(_url(wg), json={"inhoud": _keuze([{"soort": "markering", "id": ids["ar"]}])})).json()
    url = _url(wg, p["id"], "onderbouwing")
    # De jurist legt eerst zelf een passage uit hetzelfde stuk vast.
    jurist = {**MVT, "passage": "De jurist las dit zelf."}
    p = (await client.post(url, json={"bronnen": [jurist]})).json()
    monkeypatch.setattr(open_punten, "AGENT_CLIENT", "anonymous")

    p = (await client.post(url, json={"bronnen": [MVT, HR]})).json()            # ronde 1: bij het punt
    assert [x["door"] for x in p["inhoud"]["onderbouwing"]] == ["jurist", "lex", "lex"]

    # Ronde 2: hetzelfde stuk, nu bij lezing A en met een andere passage. Het verhuist; HR blijft bij het punt.
    tweede = {**MVT, "vindplaats": "KST-35302-3", "passage": "Per termijn, niet per jaar.", "duiding": "Anders."}
    q = (await client.post(url, json={"lezing": "A", "bronnen": [tweede]})).json()
    assert q["revisie"] == p["revisie"] + 1
    punt = q["inhoud"]["onderbouwing"]
    assert [(x["door"], x["vindplaats"]) for x in punt] == [("jurist", "kst-35302-3"), ("lex", "ECLI:NL:HR:2020:1234")]
    a = next(x for x in q["inhoud"]["lezingen"] if x["label"] == "A")
    assert [x["passage"] for x in a["onderbouwing"]] == ["Per termijn, niet per jaar."]
    rev = (await client.get(_url(wg, p["id"], "revisies"))).json()["revisies"]
    assert any(x["detail"].get("vervangen") == [{"soort": "wetsgeschiedenis", "vindplaats": "kst-35302-3"}]
               for x in rev if x["actie"] == "open-punt-onderbouwd")

    # Dezelfde vondst op dezelfde plek: geen revisie, niets vervangen.
    r = (await client.post(url, json={"lezing": "A", "bronnen": [tweede]})).json()
    assert r["revisie"] == q["revisie"] and r["inhoud"] == q["inhoud"]

    # Een lezing die zo leeg raakt, verliest het veld (byte-gelijk aan een lezing zonder onderbouwing).
    s = (await client.post(url, json={"lezing": "B", "bronnen": [tweede]})).json()
    a = next(x for x in s["inhoud"]["lezingen"] if x["label"] == "A")
    assert "onderbouwing" not in a


async def test_de_jurist_vervangt_niets(client):
    wg, ids = await _opzet(client)
    p = (await client.post(_url(wg), json={"inhoud": _keuze([{"soort": "markering", "id": ids["ar"]}])})).json()
    url = _url(wg, p["id"], "onderbouwing")
    await client.post(url, json={"bronnen": [MVT]})
    q = (await client.post(url, json={"bronnen": [{**MVT, "passage": "Nog een passage."}]})).json()
    assert [x["passage"] for x in q["inhoud"]["onderbouwing"]] == [MVT["passage"], "Nog een passage."]


async def test_de_jurist_vinkt_af_en_de_onderbouwing_blijft(client):
    wg, ids = await _opzet(client)
    p = (await client.post(_url(wg), json={"inhoud": _keuze([{"soort": "markering", "id": ids["ar"]}])})).json()
    p = (await client.post(_url(wg, p["id"], "onderbouwing"), json={"lezing": "B", "bronnen": [MVT]})).json()
    assert p["inhoud"]["lezingen"][1]["onderbouwing"][0]["door"] == "jurist"
    # De PATCH van de jurist (de knop "neem de vondst over als uitkomst"): afvinken, zonder de onderbouwing mee te sturen.
    inhoud = {**p["inhoud"], "hangt_aan": [{"soort": "markering", "id": ids["ar"]}],
              "lezingen": [{k: v for k, v in x.items() if k != "onderbouwing"} for x in p["inhoud"]["lezingen"]],
              "te_toetsen": [{"bronsoort": "wetsgeschiedenis", "omschrijving": "MvT bij lid 5", "getoetst": True,
                              "uitkomst": "kst-35302-3: " + MVT["passage"]}]}
    r = await client.patch(_url(wg, p["id"]), json={"verwachte_revisie": p["revisie"], "inhoud": inhoud})
    assert r.status_code == 200, r.text
    q = r.json()
    assert q["inhoud"]["te_toetsen"][0]["getoetst"] is True
    assert q["inhoud"]["lezingen"][1]["onderbouwing"] == p["inhoud"]["lezingen"][1]["onderbouwing"]


async def test_aanmaken_neemt_geen_onderbouwing_mee(client):
    wg, ids = await _opzet(client)
    inhoud = _keuze([{"soort": "markering", "id": ids["ar"]}])
    inhoud["lezingen"][0]["onderbouwing"] = [{**MVT, "door": "jurist"}]
    p = (await client.post(_url(wg), json={"inhoud": inhoud, "herkomst": "lex"})).json()
    assert all("onderbouwing" not in x for x in p["inhoud"]["lezingen"])


# --- het rapport --------------------------------------------------------------------------------------------

def test_het_rapport_noemt_de_onderbouwing_per_lezing():
    hr = OpenPuntOnderbouwing(soort="jurisprudentie", vindplaats="ECLI:NL:HR:2020:1234", instantie="Hoge Raad",
                              onherroepelijk="ja", passage="Per termijn.", door="lex")
    regels = open_punten_regels([OpenPunt(
        soort_naam="interpretatiekeuze", status="open", vraag="Saldering?",
        lezingen=[OpenPuntLezing(label="A", omschrijving="Per termijn.", onderbouwing=[hr])],
        onderbouwing=[OpenPuntOnderbouwing(soort="wetsgeschiedenis", vindplaats="kst-35302-3", door="jurist")])])
    tekst = [t for _, t in regels]
    assert "Onderbouwing van lezing A:" in tekst and "“Per termijn.”" in tekst
    assert "– Jurisprudentie: ECLI:NL:HR:2020:1234 (Hoge Raad, onherroepelijk: ja) (gevonden door Lex)" in tekst
    assert "Onderbouwing bij het punt:" in tekst


async def test_de_export_draagt_de_onderbouwing(client):
    from app import werkgebied_export as export
    wg, ids = await _opzet(client)
    p = (await client.post(_url(wg), json={"inhoud": _keuze([{"soort": "markering", "id": ids["ar"]}])})).json()
    await client.post(_url(wg, p["id"], "onderbouwing"), json={"lezing": "A", "bronnen": [HR]})
    punt = export._open_punt((await client.get(_url(wg, p["id"]))).json(), lambda a: a["id"], lambda iri: iri)
    assert punt.lezingen[0].onderbouwing[0].passage == HR["passage"] and punt.lezingen[0].onderbouwing[0].door == "jurist"


# --- het voorstel `interpretatie` bij een begrip -------------------------------------------------------------

def test_een_interpretatievoorstel_draagt_een_bron_en_alleen_dat():
    assert VoorstelInvoer(veld="interpretatie", interpretatiebron=MVT).interpretatiebron.passage == MVT["passage"]
    with pytest.raises(ValidationError):
        VoorstelInvoer(veld="interpretatie", tekst="x")
    with pytest.raises(ValidationError):
        VoorstelInvoer(veld="uitleg", tekst="x", interpretatiebron=MVT)


async def test_een_interpretatie_wordt_toegevoegd_nooit_vervangen(client):
    wg = await _werkgebied(client)
    bestaand = {"soort": "literatuur", "vindplaats": "Handboek, p. 3"}
    b = await _begrip(client, wg, interpretatiebronnen=[bestaand])
    run = await _run(client, wg, b, "interpretatie", 201)
    r = await _uitkomst(client, wg, b, run, [{"veld": "interpretatie", "interpretatiebron": HR},
                                            {"veld": "interpretatie", "interpretatiebron": MVT}])
    assert r.status_code == 200, r.text
    v1, v2 = r.json()["voorstellen"]
    assert v1["waarde"]["bron"]["vindplaats"] == "ECLI:NL:HR:2020:1234" and v1["waarde"]["passage"] == HR["passage"]
    assert v1["door"]["bron"] == "model"

    r = await _neem_over(client, wg, b, v1)
    assert r.status_code == 200, r.text
    b = r.json()
    assert [x["vindplaats"] for x in b["inhoud"]["interpretatiebronnen"]] == ["Handboek, p. 3", "ECLI:NL:HR:2020:1234"]
    assert "passage" not in b["inhoud"]["interpretatiebronnen"][1]
    # Met een eigen duiding is het voorstel aangepast; de bron komt erbij.
    r = await _neem_over(client, wg, b, v2, aanpassing="De MvT kiest het jaar.")
    assert r.status_code == 200, r.text
    assert r.json()["inhoud"]["interpretatiebronnen"][2]["duiding"] == "De MvT kiest het jaar."
    stand = {x["id"]: x["status"] for x in (await client.get(f"{_pad(wg, b)}/voorstellen")).json()["voorstellen"]}
    assert (stand[v1["id"]], stand[v2["id"]]) == ("overgenomen", "aangepast")

