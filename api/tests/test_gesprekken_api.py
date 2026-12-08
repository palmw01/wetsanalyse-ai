"""Gesprekken-domein (api): chatgeschiedenis, berichten-append, per-gebruiker-scoping (X-User-Id)."""
from __future__ import annotations

import pytest
from bronmodel.antwoord import Antwoord
from httpx import ASGITransport, AsyncClient

BASIS = "/v1/gesprekken"
# De BFF zet de ingelogde identiteit als vertrouwde X-User-Id-header; de tests doen dat expliciet.
A = {"X-User-Id": "gebruiker-a"}
B = {"X-User-Id": "gebruiker-b"}


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setenv("WETSANALYSE_AUTH_REQUIRED", "0")

    from app import db, ratelimit
    from app.config import get_settings
    from app.deps import get_gesprek_store
    from app.gesprek_contracts import Gesprek
    from app.gesprek_store import GesprekStore
    from conftest import maak_testgebruikers

    get_settings.cache_clear()
    get_gesprek_store.cache_clear()
    ratelimit.reset()

    db.init_engine("sqlite+aiosqlite://")
    await db.create_all()
    await maak_testgebruikers("gebruiker-a", "gebruiker-b")

    # Gesprek van een andere gebruiker – moet voor gebruiker-a onzichtbaar zijn (404).
    await GesprekStore().maak_gesprek(Gesprek(id="andermans", user_id="gebruiker-b", titel="Van B"))

    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac

    get_settings.cache_clear()
    get_gesprek_store.cache_clear()
    await db.dispose_engine()


async def _maak(client, headers=A, titel="Vraag over invordering") -> str:
    r = await client.post(BASIS, json={"titel": titel}, headers=headers)
    assert r.status_code == 201
    return r.json()["id"]


async def test_gesprek_lifecycle_en_berichten(client):
    gid = await _maak(client)

    # verschijnt in de eigen lijst
    lijst = (await client.get(BASIS, headers=A)).json()
    assert any(g["id"] == gid for g in lijst)

    # user-bericht + assistent-bericht (met denk/bronnen) toevoegen
    r1 = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "user", "tekst": "Wat is uitstel?"}, headers=A)
    assert r1.status_code == 201
    r2 = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "Uitstel is …", "denk": "even nadenken",
        "bronnen": [{"titel": "art. 9"}],
    }, headers=A)
    assert r2.status_code == 201

    # volledig gesprek: berichten op volgorde, payload behouden
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert [b["rol"] for b in doc["berichten"]] == ["user", "assistant"]
    assert doc["berichten"][1]["denk"] == "even nadenken"
    assert doc["berichten"][1]["bronnen"][0]["titel"] == "art. 9"

    # samenvatting telt de berichten
    lijst = (await client.get(BASIS, headers=A)).json()
    assert next(g for g in lijst if g["id"] == gid)["aantal_berichten"] == 2

    # hernoemen
    doc = (await client.patch(f"{BASIS}/{gid}", json={"titel": "Uitstel van betaling"}, headers=A)).json()
    assert doc["titel"] == "Uitstel van betaling"


async def test_annotatie_bericht_verwijzing(client):
    gid = await _maak(client)
    r = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "Ik heb art. 9 geannoteerd.",
        "annotatie_slug": "doc-abc", "annotatie_titel": "Invorderingswet 1990 – art. 9 lid 1",
    }, headers=A)
    assert r.status_code == 201
    # Het bericht draagt het label zelf, zodat het gesprek leesbaar blijft als het document later
    # verwijderd wordt (er is geen foreign key die dat afdwingt).
    assert r.json()["annotatie_titel"] == "Invorderingswet 1990 – art. 9 lid 1"
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert doc["berichten"][0]["annotatie_slug"] == "doc-abc"
    assert doc["berichten"][0]["annotatie_titel"] == "Invorderingswet 1990 – art. 9 lid 1"


async def test_bronnode_annotatie_en_toolspoor_overleven_het_heropenen(client):
    """Een bronnode-laag heeft geen slug. Valt `annotatie_doel` weg, dan wijst het bericht na herladen
    nergens meer naar en verdwijnt de chip naar het annotatiepaneel."""
    gid = await _maak(client)
    doel = {"bron_iri": "urn:bwb:BWBR0004770:artikel:9:lid:1",
            "label": "Invorderingswet 1990 – Artikel 9, Lid 1", "snapshot_id": "s1"}
    spoor = [{"run_id": "r1", "call_id": "c1", "tool": "get_annotatiedekking", "phase": "end", "status": "ok"}]
    await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "", "denk": "· klaar", "annotatie_slug": "",
        "annotatie_doel": doel, "tool_executions": spoor, "run_id": "r1",
    }, headers=A)
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "oud"}, headers=A)
    berichten = (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"]
    assert berichten[0]["annotatie_doel"] == doel
    assert berichten[0]["tool_executions"] == spoor
    # Een bericht zonder deze velden (ook van vóór deze fix) levert een lege terugval.
    assert berichten[1]["annotatie_doel"] is None and berichten[1]["tool_executions"] == []


async def test_reeksplek_overleeft_het_heropenen(client):
    """De leden van één reeks zijn losse berichten met een eigen run_id; `reeks` brengt ze samen."""
    gid = await _maak(client)
    for index in range(2):
        r = await client.post(f"{BASIS}/{gid}/berichten", json={
            "rol": "assistant", "run_id": f"run-1.{index + 1}",
            "reeks": {"run_id": "run-1", "index": index, "totaal": 2, "ouder": "Artikel 9"},
        }, headers=A)
        assert r.status_code in (200, 201), r.text
    berichten = (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"]
    assert [(b["run_id"], b["reeks"]["index"]) for b in berichten] == [("run-1.1", 0), ("run-1.2", 1)]
    fout = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "reeks": {"run_id": "run-1", "index": 0, "totaal": 0}}, headers=A)
    assert fout.status_code == 422


async def test_toolspoor_is_begrensd(client):
    gid = await _maak(client)
    r = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "x", "tool_executions": [{"tool": "t"}] * 201,
    }, headers=A)
    assert r.status_code == 422


async def test_hergebruik_overleeft_het_opslaan(client):
    """Lex hergebruikte de gedeelde laag. Zonder dit veld is na herladen niet meer te zien dat er
    niets opnieuw is bekeken – dan leest het als een verse annotatie."""
    gid = await _maak(client)
    hergebruik = {"slug": "laag1", "volledig": True, "leden": [{"lid": "2", "hash": "h"}],
                  "telling": {"markeringen": 3, "beoordeeld": 1, "afgewezen": 0, "te_beoordelen": 2}}
    await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "", "annotatie_slug": "laag1", "hergebruik": hergebruik,
    }, headers=A)
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "gewoon"}, headers=A)
    berichten = (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"]
    assert berichten[0]["hergebruik"] == hergebruik
    assert berichten[1]["hergebruik"] == {}


async def test_overzicht_overleeft_het_opslaan(client):
    """Het overzicht van een onderwerp (graph-qa `agent/overzicht.py`): zonder dit veld toonde de
    werkplek na herladen alleen de duiding, zonder blok en zonder 3D-doelen."""
    gid = await _maak(client)
    overzicht = {"onderwerp": "invordering", "gevraagd": "invordering", "scope": [], "volledig": True,
                 "definities": [], "trefwoorden": [],
                 "regelingen": [{"bwb_id": "BWBR0004770", "citeertitel": "Invorderingswet 1990", "soort": "wet",
                                 "delen": [{"iri": "urn:bwb:BWBR0004770:hoofdstuk:II", "soort": "Hoofdstuk",
                                            "label": "Hoofdstuk II – Invordering in eerste aanleg", "jci": "",
                                            "bepalingen": [{"iri": "urn:bwb:BWBR0004770:artikel:8", "nummer": "8",
                                                            "label": "Artikel 8"}], "subdelen": []}],
                                 "ook_genoemd": []}]}
    await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "De invordering staat vooral in de Iw.", "overzicht": overzicht,
    }, headers=A)
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "gewoon"}, headers=A)
    berichten = (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"]
    assert berichten[0]["overzicht"] == overzicht
    assert berichten[1]["overzicht"] == {}


async def test_de_lijst_overleeft_het_opslaan(client):
    """De lijst van een lijstcommando (`/regelingen`, `bronmodel.lijsten`): na herladen hetzelfde kaartje en paneel."""
    gid = await _maak(client)
    lijst = {"soort": "regelingen", "titel": "Regelingen in de kennisgraaf", "eenheid": ["regeling", "regelingen"],
             "bron": "de kennisgraaf", "peildatum": "2026-11-28", "toelichting": "",
             "kenmerken": [{"sleutel": "bwb_id", "label": "BWB-id"}],
             "rijen": [{"id": "BWBR0004770", "titel": "Invorderingswet 1990", "sub": "IW 1990",
                        "waarden": {"bwb_id": "BWBR0004770"}, "label": None,
                        "doel": {"soort": "bron", "id": "urn:bwb:BWBR0004770", "jci": ""}}]}
    await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "Regelingen in de kennisgraaf: 1 regeling.", "lijst": lijst,
    }, headers=A)
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "gewoon"}, headers=A)
    berichten = (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"]
    assert berichten[0]["lijst"] == lijst
    assert berichten[1]["lijst"] == {}


async def test_de_keuzekaart_overleeft_het_opslaan(client):
    """De keuzekaart voor open punten (fase 4a): na herladen kiest de jurist nog in het gesprek."""
    gid = await _maak(client)
    kaart = {"werkgebied_id": "wg1", "werkgebied_naam": "Termijnen", "regel": {"id": "r1", "naam": "R4"},
             "punten": [{"id": "op1", "soort": "interpretatiekeuze", "soort_naam": "interpretatiekeuze",
                         "vraag": "Telt de dag van verzending mee?"}], "open": 1, "melding": ""}
    await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "Bij regel R4 staat 1 keuze open.", "keuzekaart": kaart}, headers=A)
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "gewoon"}, headers=A)
    berichten = (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"]
    assert berichten[0]["keuzekaart"] == kaart
    assert berichten[1]["keuzekaart"] == {}


async def test_het_sjabloon_overleeft_het_opslaan(client):
    """Het antwoord als sjabloon (ADR-008): de blokken komen na herladen terug; een ongeldig sjabloon wordt geweigerd."""
    gid = (await client.post(BASIS, json={}, headers=A)).json()["id"]
    vindplaats = {"iri": "urn:bwb:BWBR0004770:artikel:2", "label": "Artikel 2", "jci": "", "regeling": "Invorderingswet 1990"}
    antwoord = {"sjabloon": "begrip", "versie": 1, "doelen": [vindplaats], "blokken": [
        {"soort": "definities", "door": "bron", "items": [{"term": "x", "tekst": "x: y", "vindplaats": vindplaats, "bereik": ""}]},
        {"soort": "toelichting", "door": "lex", "kop": "Toelichting van Lex", "tekst": "Uitleg."},
    ]}
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "x", "antwoord": antwoord}, headers=A)
    # De api geeft het antwoord in de vorm van het contract terug: een veld dat de agent niet meestuurde, komt met zijn
    # default mee. Vergelijk daarom met het model, zodat een nieuw optioneel veld in bronmodel deze test niet breekt.
    verwacht = Antwoord.model_validate(antwoord).model_dump(mode="json")
    assert (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"][0]["antwoord"] == verwacht
    fout = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "x", "antwoord": {"sjabloon": "begrip", "blokken": [{"soort": "tabel"}]}}, headers=A)
    assert fout.status_code == 422


async def test_dekking_overleeft_het_opslaan(client):
    """Wat de annotatieketen wel en niet kon bekijken, met de fasen en hun duur – ook na herladen."""
    gid = await _maak(client)
    dekking = {"per_bron": {"urn:bwb:BWBR0004770:artikel:9:lid:1": {
                   "dimensies": {"tijd": "uitgevoerd"}, "ongedekt": [{"tekst": "is invorderbaar", "start": 21, "eind": 36}]}},
               "proces": {"ACCEPTED": 4, "REJECTED": 2}, "gedegradeerd": [], "taal_model": "nl_core_news_md",
               "fasen": [{"fase": "Detectie", "samenvatting": "6 kandidaten", "ms": 120}]}
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "", "dekking": dekking}, headers=A)
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "gewoon"}, headers=A)
    berichten = (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"]
    assert berichten[0]["dekking"] == dekking
    assert berichten[1]["dekking"] == {}


async def test_annotatie_titel_is_optioneel(client):
    """Berichten van vóór dit veld hebben de sleutel niet in hun JSON-inhoud; die leveren "" op."""
    gid = await _maak(client)
    r = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "x", "annotatie_slug": "doc-oud",
    }, headers=A)
    assert r.status_code == 201
    assert r.json()["annotatie_titel"] == ""
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert doc["berichten"][0]["annotatie_titel"] == ""


async def test_run_id_maakt_de_beurt_idempotent(client):
    """Een agent-run hangt niet meer aan één browserverbinding: er kunnen twee tabbladen meekijken.
    Die zouden elk hun eigen kopie van hetzelfde antwoord wegschrijven – vandaar de sleutel."""
    gid = await _maak(client)
    eerste = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "Het antwoord.", "run_id": "run-abc",
    }, headers=A)
    tweede = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "tekst": "Het antwoord.", "run_id": "run-abc",
    }, headers=A)
    assert eerste.status_code == 201 and tweede.status_code == 201
    # Dezelfde rij terug, geen tweede.
    assert tweede.json()["id"] == eerste.json()["id"]
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert len(doc["berichten"]) == 1
    assert doc["berichten"][0]["run_id"] == "run-abc"


async def test_zonder_run_id_blijft_alles_append_only(client):
    """De dedupe mag het gewone gedrag niet aanraken: twee losse beurten zijn twee berichten."""
    gid = await _maak(client)
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "user", "tekst": "hoi"}, headers=A)
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "user", "tekst": "hoi"}, headers=A)
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert len(doc["berichten"]) == 2


async def test_user_scoping_404(client):
    # andermans gesprek → 404 op alle sub-resources (lekt niet)
    assert (await client.get(f"{BASIS}/andermans", headers=A)).status_code == 404
    assert (await client.post(f"{BASIS}/andermans/berichten", json={"rol": "user", "tekst": "x"}, headers=A)).status_code == 404
    assert (await client.patch(f"{BASIS}/andermans", json={"titel": "kaping"}, headers=A)).status_code == 404
    assert (await client.delete(f"{BASIS}/andermans", headers=A)).status_code == 404
    # en niet in de eigen lijst
    assert all(g["id"] != "andermans" for g in (await client.get(BASIS, headers=A)).json())
    # de eigenaar ziet 'm wel
    assert any(g["id"] == "andermans" for g in (await client.get(BASIS, headers=B)).json())


async def test_geen_gebruikerscontext_401(client):
    # zonder X-User-Id → 401 (geen gebruikerscontext), ook al is client-auth uit
    assert (await client.get(BASIS)).status_code == 401
    assert (await client.post(BASIS, json={"titel": "x"})).status_code == 401


async def test_verwijderen(client):
    gid = await _maak(client)
    await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "user", "tekst": "hoi"}, headers=A)
    assert (await client.delete(f"{BASIS}/{gid}", headers=A)).status_code == 204
    assert (await client.get(f"{BASIS}/{gid}", headers=A)).status_code == 404


async def test_onbekende_gebruiker_401(client):
    """Een X-User-Id die geen account is, komt er niet in.

    De header is vertrouwd (de BFF zet 'm uit de sessie), maar de api had daar geen eigen slot op.
    Wie het client-token heeft, kon zo elke identiteit aannemen.
    """
    onbekend = {"X-User-Id": "bestaat-niet"}
    assert (await client.get(BASIS, headers=onbekend)).status_code == 401
    assert (await client.post(BASIS, json={"titel": "x"}, headers=onbekend)).status_code == 401


async def test_gedeactiveerde_gebruiker_verliest_toegang(client):
    """Deactiveren moet meteen bijten, niet pas als de sessie verloopt.

    Op gebruiker-b: die is analist. Gebruiker-a is de eerste beheerder en wordt beschermd door de
    invariant dat de laatste actieve beheerder niet gedeactiveerd kan worden.
    """
    from app import users
    from app.routers.auth import vergeet_actief

    gemaakt = await client.post(BASIS, json={"titel": "van b"}, headers=B)
    gid = gemaakt.json()["id"]
    assert (await client.get(f"{BASIS}/{gid}", headers=B)).status_code == 200

    await users.patch_user("gebruiker-b", active=False)
    vergeet_actief("gebruiker-b")  # in productie doet de admin-router dit

    assert (await client.get(f"{BASIS}/{gid}", headers=B)).status_code == 401
    assert (await client.get(BASIS, headers=B)).status_code == 401


# ── run_id: de database dwingt af dat één beurt één bericht oplevert ─────────────────────────────

async def test_hetzelfde_run_id_levert_nooit_een_tweede_bericht(client):
    """Twee tabbladen kunnen op dezelfde run meekijken en de api draait op meerdere replica's. De
    check-then-insert dekt het normale geval goedkoop; de partiële unieke index dekt de race."""
    from app.gesprek_contracts import BerichtInvoer, Gesprek, Rol
    from app.gesprek_store import GesprekStore

    store = GesprekStore()
    await store.maak_gesprek(Gesprek(id="g-run", user_id="gebruiker-a", titel="t"))

    eerste = await store.voeg_bericht_toe("g-run", BerichtInvoer(
        rol=Rol.assistant, tekst="het antwoord", run_id="run-abc"))
    tweede = await store.voeg_bericht_toe("g-run", BerichtInvoer(
        rol=Rol.assistant, tekst="hetzelfde antwoord nog eens", run_id="run-abc"))

    assert tweede.id == eerste.id, "een tweede schrijver hoort het bestaande bericht terug te krijgen"

    gesprek = await store.laad_gesprek("g-run")
    assert len([b for b in gesprek.berichten if b.run_id == "run-abc"]) == 1


async def test_run_id_na_veel_berichten_en_in_een_ander_gesprek(client):
    """Review api, 28 nov 2026: een late herhaling na meer dan twintig berichten, dezelfde run_id in een ander gesprek en
    een te lange run_id gaven een 500."""
    gid, ander = await _maak(client), await _maak(client)
    eerste = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "run_id": "run-laat"}, headers=A)
    for i in range(25):
        await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "user", "tekst": f"vraag {i}"}, headers=A)
    later = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "run_id": "run-laat"}, headers=A)
    assert later.status_code == 201 and later.json()["id"] == eerste.json()["id"]
    elders = await client.post(f"{BASIS}/{ander}/berichten", json={"rol": "assistant", "run_id": "run-laat"}, headers=A)
    assert elders.status_code == 409 and elders.json()["detail"]["fout"] == "run_id_elders"
    te_lang = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "run_id": "r" * 65}, headers=A)
    assert te_lang.status_code == 422


async def test_berichten_zonder_run_id_blijven_naast_elkaar_bestaan(client):
    """De index is partieel: alleen niet-lege run_ids zijn uniek. Vragen van de gebruiker dragen er
    geen, en die mogen er zoveel zijn als je wilt."""
    from app.gesprek_contracts import BerichtInvoer, Gesprek, Rol
    from app.gesprek_store import GesprekStore

    store = GesprekStore()
    await store.maak_gesprek(Gesprek(id="g-leeg", user_id="gebruiker-a", titel="t"))
    for i in range(3):
        await store.voeg_bericht_toe("g-leeg", BerichtInvoer(rol=Rol.user, tekst=f"vraag {i}"))

    gesprek = await store.laad_gesprek("g-leeg")
    assert len(gesprek.berichten) == 3


# --- het artefact (spoor D, fase AF) ---------------------------------------------------------------

ARTEFACTEN = [
    {"soort": "annotatie", "ref": {"bron_iri": "urn:bwb:BWBR0004770:artikel:9", "label": "Artikel 9"},
     "titel": "Invorderingswet 1990 – artikel 9"},
    {"soort": "begrippen", "ref": {"werkgebied_id": "wg1", "run_id": "r1"}, "titel": "Begrippen in Invordering"},
    {"soort": "werkgebied", "ref": {"werkgebied_id": "wg2"}, "titel": "Box 3"},
    {"soort": "deelvraag", "ref": {"werkgebied_id": "wg2", "deelvraag_id": "d1"}, "titel": "Wie betaalt?"},
    {"soort": "begrip", "ref": {"werkgebied_id": "wg2", "begrip_id": "b1", "kaart_run_id": "k1", "actie": "voorbeelden"},
     "titel": "termijn"},
]


async def test_een_artefact_overleeft_het_heropenen_en_komt_terug_in_de_respons(client):
    gid = await _maak(client)
    for i, a in enumerate(ARTEFACTEN):
        r = await client.post(f"{BASIS}/{gid}/berichten", json={
            "rol": "assistant", "tekst": "klaar", "run_id": f"run{i}", "artefact": a,
            "tool_executions": [{"call_id": "c", "tool": "t"}]}, headers=A)
        assert r.status_code == 201, r.text
        # De respons draagt het hele bericht, niet een deel.
        assert r.json()["artefact"] == a and r.json()["tool_executions"] == [{"call_id": "c", "tool": "t"}]
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert [b["artefact"] for b in doc["berichten"]] == ARTEFACTEN


@pytest.mark.parametrize("artefact", [
    {"soort": "annotatie", "ref": {}},
    {"soort": "begrippen", "ref": {"werkgebied_id": "wg1"}},
    {"soort": "werkgebied", "ref": {}},
    {"soort": "deelvraag", "ref": {"werkgebied_id": "wg1"}},
    {"soort": "begrip", "ref": {"werkgebied_id": "wg1"}},
    {"soort": "onbekend", "ref": {"x": "y"}},
])
async def test_een_artefact_zonder_geldige_verwijzing_wordt_geweigerd(client, artefact):
    gid = await _maak(client)
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "artefact": artefact}, headers=A)
    assert r.status_code == 422


async def test_een_bevestiging_overleeft_het_heropenen(client):
    """Fase B: de knop *Laat Lex annoteren* staat na herladen nog bij het bericht."""
    gid = await _maak(client)
    b = {"soort": "werkgebied_annoteren", "werkgebied_id": "wg-1", "aantal": 7, "schatting": 21000,
         "bereik": "werkgebied", "deelvraag_id": ""}
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "7 bepalingen",
                                                            "run_id": "rb", "bevestiging": b}, headers=A)
    assert r.status_code == 201 and r.json()["bevestiging"] == b
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert doc["berichten"][-1]["bevestiging"] == b
    # Het bereik reist mee: na herladen annoteert de knop dezelfde deelvraag, niet het hele werkgebied.
    dv = {**b, "bereik": "deelvragen", "deelvraag_id": "dv-2"}
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "3 bepalingen",
                                                            "run_id": "rc", "bevestiging": dv}, headers=A)
    assert r.status_code == 201
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert doc["berichten"][-1]["bevestiging"] == dv
    fout = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "bevestiging": {**b, "bereik": "alles"}}, headers=A)
    assert fout.status_code == 422
    fout = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "bevestiging": {**b, "soort": "iets_anders"}}, headers=A)
    assert fout.status_code == 422


async def test_het_antwoord_op_een_bevestiging_blijft_bewaard(client):
    """Annuleren (of starten) legt de werkplek vast op het user-bericht, zodat de knop na herladen weg is."""
    gid = await _maak(client)
    for keuze in ("geannuleerd", "gestart"):
        r = await client.post(f"{BASIS}/{gid}/berichten", json={
            "rol": "user", "tekst": "Annuleren", "bevestiging_antwoord": {"keuze": keuze}}, headers=A)
        assert r.status_code == 201 and r.json()["bevestiging_antwoord"] == {"keuze": keuze}
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert [b["bevestiging_antwoord"] for b in doc["berichten"]] == [{"keuze": "geannuleerd"}, {"keuze": "gestart"}]
    fout = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "user", "bevestiging_antwoord": {"keuze": "misschien"}}, headers=A)
    assert fout.status_code == 422


VRAAGKAART = {
    "intake_id": "ik-1", "modus": "samenstellen", "soort": "vraag", "stap": "regelingen", "nr": 3, "totaal": 5,
    "vraag": "Welke regeling(en) horen bij het werkgebied?", "toelichting": "",
    "opties": [{"label": "Wet inkomstenbelasting 2001", "waarde": "BWBR0011353",
                "bron": {"bwb_id": "BWBR0011353"}, "omschrijving": "wet · 2 hoofdstukken"}],
    "meerkeuze": True, "vrije_tekst": True, "meer_tekst": False, "overslaanbaar": True, "vooringevuld": ["BWBR0011353"],
    "samenvatting": {}, "terug": True, "beantwoord": False, "deel": None,
}
#: Bij de bepalingen een kaartje per deelvraag (F3f): negen vaste stappen plus twintig deelvragen past.
BEPALINGENKAART = {**VRAAGKAART, "stap": "bepalingen", "nr": 29, "totaal": 29,
                   "deel": {"index": 19, "totaal": 20, "deelvraag": "Wie kan bezwaar maken?"}}


@pytest.mark.asyncio
async def test_het_oordeel_van_de_controle_overleeft_het_heropenen(client):
    gid = await _maak(client)
    g = {"niveau": "ongegrond", "grounded": False, "cited": 1, "unsupported": ["x"], "niet_letterlijk": ["y"], "afgekapt": True}
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "t", "run_id": "rg", "grounding": g}, headers=A)
    assert r.status_code == 201 and r.json()["grounding"] == g
    assert (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"][-1]["grounding"] == g


@pytest.mark.asyncio
async def test_de_uitkomst_van_een_beurt_overleeft_het_heropenen(client):
    gid = await _maak(client)
    u = {"status": "mislukt", "melding": "Deze beurt werd te lang."}
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "run_id": "ru", "uitkomst": u}, headers=A)
    assert r.status_code == 201 and r.json()["uitkomst"] == u and r.json()["tekst"] == ""
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert doc["berichten"][-1]["uitkomst"] == u
    fout = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "uitkomst": {"status": "anders"}}, headers=A)
    assert fout.status_code == 422


@pytest.mark.asyncio
async def test_de_delegaties_van_een_beurt_overleven_het_heropenen(client):
    """ADR-016 §A5: het bericht noemt de delegaties van zijn beurt; de werkplek haalt hun stand na herladen op."""
    gid = await _maak(client)
    r = await client.post(f"{BASIS}/{gid}/berichten",
                          json={"rol": "assistant", "run_id": "rd", "delegaties": ["a1b2c3d4e5f60718"]}, headers=A)
    assert r.status_code == 201 and r.json()["delegaties"] == ["a1b2c3d4e5f60718"]
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert doc["berichten"][-1]["delegaties"] == ["a1b2c3d4e5f60718"]
    # Een id met een vreemd teken, of meer id's dan één beurt kan noemen, wijst de api af.
    for fout in (["a/b"], [f"d{i}" for i in range(11)]):
        r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "delegaties": fout}, headers=A)
        assert r.status_code == 422


@pytest.mark.asyncio
async def test_een_doorgegeven_bericht_blijft_herkenbaar(client):
    """B5: de opdracht aan een subagent en de doorgegeven antwoorden zijn geen berichten van de jurist."""
    gid = await _maak(client)
    for soort in ("opdracht", "antwoorden"):
        r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "t", "doorgegeven": soort}, headers=A)
        assert r.status_code == 201 and r.json()["doorgegeven"] == soort
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "user", "tekst": "gewoon"}, headers=A)
    assert r.json()["doorgegeven"] is None
    berichten = (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"]
    assert [b["doorgegeven"] for b in berichten] == ["opdracht", "antwoorden", None]
    fout = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "user", "doorgegeven": "anders"}, headers=A)
    assert fout.status_code == 422


async def test_een_vraagkaart_overleeft_het_heropenen(client):
    """Activiteit 1: het kaartje waarmee Lex een werkgebied samenstelt staat na herladen nog."""
    gid = await _maak(client)
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "Welke regeling?",
                                                            "run_id": "rv", "vraagkaart": VRAAGKAART}, headers=A)
    assert r.status_code == 201 and r.json()["vraagkaart"] == VRAAGKAART
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert doc["berichten"][-1]["vraagkaart"] == VRAAGKAART
    # Het deel reist mee: zonder dat veld zou de werkplek na herladen niet weten bij welke deelvraag het hoort.
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "Welke bepalingen?",
                                                            "run_id": "rb", "vraagkaart": BEPALINGENKAART}, headers=A)
    assert r.status_code == 201 and r.json()["vraagkaart"] == BEPALINGENKAART


#: Het dossier van een bestaand werkgebied aanvullen: hetzelfde kaartje, met de wijzigingen in de samenvatting.
AANVULKAART = {**VRAAGKAART, "modus": "aanvullen", "soort": "samenvatting", "stap": "samenvatting", "nr": 1, "totaal": 1,
               "opties": [], "vooringevuld": [],
               "samenvatting": {"wijzigingen": [{"veld": "praktijkvoorbeeld", "label": "Praktijkvoorbeeld",
                                                 "toen": "", "nu": "Een spaarder met een tweede huis."}]}}


async def test_een_aanvulkaart_overleeft_het_heropenen(client):
    gid = await _maak(client)
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "Dit verandert er.",
                                                            "run_id": "ra", "vraagkaart": AANVULKAART}, headers=A)
    assert r.status_code == 201 and r.json()["vraagkaart"] == AANVULKAART
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert doc["berichten"][-1]["vraagkaart"]["modus"] == "aanvullen"
    # Een kaartje zonder modus is er een van het samenstellen.
    zonder = {k: v for k, v in VRAAGKAART.items() if k != "modus"}
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "run_id": "rs", "vraagkaart": zonder},
                          headers=A)
    assert r.json()["vraagkaart"]["modus"] == "samenstellen"
    # Opslaan staat op het user-bericht van de klik, zoals aanmaken.
    ia = {"intake_id": "ik-1", "stap": "samenvatting", "deel": None, "actie": "opslaan"}
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "user", "tekst": "Sla het op.", "intake_antwoord": ia},
                          headers=A)
    assert r.status_code == 201 and r.json()["intake_antwoord"] == ia


@pytest.mark.parametrize("fout", [{"stap": "peildatum"}, {"stap": "onderdelen"}, {"intake_id": "met spatie"}, {"nr": 0},
                                  {"vraag": ""}, {"nr": 41}, {"deel": {"index": 20, "totaal": 20}},
                                  {"modus": "wijzigen"}])
async def test_een_ongeldige_vraagkaart_wordt_geweigerd(client, fout):
    gid = await _maak(client)
    r = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "vraagkaart": {**VRAAGKAART, **fout}}, headers=A)
    assert r.status_code == 422


async def test_een_antwoord_op_een_kaartje_draagt_zijn_intake(client):
    """Zo bundelt de werkplek na herladen de antwoorden in één Vragen-kaart."""
    gid = await _maak(client)
    ia = {"intake_id": "ik-1", "stap": "naam", "deel": None, "actie": "antwoord"}
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "user", "tekst": "Box 3", "intake_antwoord": ia}, headers=A)
    assert r.status_code == 201 and r.json()["intake_antwoord"] == ia
    doc = (await client.get(f"{BASIS}/{gid}", headers=A)).json()
    assert doc["berichten"][-1]["intake_antwoord"] == ia
    bep = {**ia, "stap": "bepalingen", "deel": 2}
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "user", "tekst": "Art. 6:7", "intake_antwoord": bep},
                          headers=A)
    assert r.status_code == 201 and r.json()["intake_antwoord"] == bep
    fout = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "user", "tekst": "x", "intake_antwoord": {**ia, "stap": "peildatum"}}, headers=A)
    assert fout.status_code == 422


async def test_een_werkgebied_reeks_mag_een_onderdeel_hebben(client):
    gid = await _maak(client)
    r = await client.post(f"{BASIS}/{gid}/berichten", json={
        "rol": "assistant", "run_id": "w.1", "reeks": {"run_id": "w", "index": 0, "totaal": 1, "ouder": "WG"}},
        headers=A)
    assert r.status_code == 201, r.text


async def test_een_veraald_kaartje_breekt_het_gesprek_niet(client):
    """Een bewaard kaartje van vóór F3f (stap `onderdelen`, die nu `bepalingen` heet) haalt het contract van
    nu niet. Alleen dat veld valt weg: het gesprek blijft te openen én te verwijderen (anders een 500)."""
    from sqlalchemy import insert

    from app import db

    gid = await _maak(client)
    oud = {**VRAAGKAART, "stap": "onderdelen"}
    async with db.get_engine().begin() as conn:
        await conn.execute(insert(db.gesprek_berichten).values(
            gesprek_id=gid, rol="assistant", inhoud={"tekst": "Welke onderdelen?", "vraagkaart": oud}, run_id="oud",
            created=db.utcnow()))
        await conn.execute(insert(db.gesprek_berichten).values(
            gesprek_id=gid, rol="user", inhoud={"tekst": "Afdeling 5.1", "intake_antwoord": {
                "intake_id": "ik-1", "stap": "onderdelen", "actie": "antwoord"}}, run_id="", created=db.utcnow()))
    r = await client.get(f"{BASIS}/{gid}", headers=A)
    assert r.status_code == 200, r.text
    assert [(b["tekst"], b["vraagkaart"], b["intake_antwoord"]) for b in r.json()["berichten"]][-2:] == [
        ("Welke onderdelen?", None, None), ("Afdeling 5.1", None, None)]
    assert (await client.delete(f"{BASIS}/{gid}", headers=A)).status_code == 204


async def test_eigenaar_van_leest_geen_berichten(client):
    """Schrijfroutes komen elke beurt langs; de eigenaarscontrole hoeft het gesprek niet te laden."""
    from app.gesprek_contracts import Gesprek
    from app.gesprek_store import GesprekStore

    store = GesprekStore()
    await store.maak_gesprek(Gesprek(id="g-eigen", user_id="gebruiker-a", titel="t"))
    assert await store.eigenaar_van("g-eigen") == "gebruiker-a"
    assert await store.eigenaar_van("bestaat-niet") is None


# --- Zoeken en het archief apart (UI-02/UI-03) --------------------------------------------------

async def _ids(client, headers=A, **params) -> list[str]:
    r = await client.get(BASIS, params=params, headers=headers)
    assert r.status_code == 200, r.text
    return [g["id"] for g in r.json()]


async def test_zoeken_vindt_titel_en_berichttekst_hoofdletterongevoelig(client):
    titel = await _maak(client, titel="Uitstel van betaling")
    tekst = await _maak(client, titel="Iets anders")
    await client.post(f"{BASIS}/{tekst}/berichten", json={"rol": "user", "tekst": "Wat is de INVORDERINGSRENTE?"}, headers=A)
    await client.post(f"{BASIS}/{tekst}/berichten", json={"rol": "assistant", "tekst": "Dat staat elders."}, headers=A)
    await _maak(client, titel="Niets hiervan")

    assert await _ids(client, q="uitstel") == [titel]
    assert await _ids(client, q="invorderingsrente") == [tekst]
    # Het aantal berichten blijft het hele gesprek tellen, niet alleen de treffers.
    r = (await client.get(BASIS, params={"q": "invorderingsrente"}, headers=A)).json()
    assert r[0]["aantal_berichten"] == 2
    # Een lege term is geen filter.
    assert len(await _ids(client, q="  ")) == 3


async def test_zoeken_is_per_gebruiker(client):
    from app.gesprek_contracts import BerichtInvoer
    from app.gesprek_store import GesprekStore

    # Rechtstreeks in de store: een eerdere test zet gebruiker-b soms op inactief.
    await GesprekStore().voeg_bericht_toe("andermans", BerichtInvoer(rol="user", tekst="geheim"))
    assert await _ids(client, q="Van B") == []
    assert await _ids(client, q="geheim") == []
    assert [g.id for g in await GesprekStore().lijst_samenvattingen("gebruiker-b", zoek="geheim")] == ["andermans"]


async def test_zoeken_behandelt_procent_en_underscore_als_tekst(client):
    met = await _maak(client, titel="Rente 100% en art_9")
    await _maak(client, titel="Rente 1000 en art19")
    assert await _ids(client, q="100%") == [met]
    assert await _ids(client, q="art_9") == [met]


async def test_zoeken_kijkt_ook_in_het_archief_tenzij_je_filtert(client):
    gid = await _maak(client, titel="Oude verkenning")
    await client.patch(f"{BASIS}/{gid}", json={"gearchiveerd": True}, headers=A)
    assert await _ids(client, q="verkenning") == [gid]
    assert await _ids(client, q="verkenning", gearchiveerd="false") == []


async def test_actief_en_archief_hebben_elk_hun_eigen_pagina(client):
    """De sidebar haalt ze apart: een groot archief duwt geen actief gesprek meer uit de pagina."""
    actief = [await _maak(client, titel=f"Actief {i}") for i in range(3)]
    archief = []
    for i in range(5):
        gid = await _maak(client, titel=f"Archief {i}")
        await client.patch(f"{BASIS}/{gid}", json={"gearchiveerd": True}, headers=A)
        archief.append(gid)

    # Samen in één pagina van drie valt er een actief gesprek af; apart niet.
    assert not set(actief) <= set(await _ids(client, limit=3))
    assert set(await _ids(client, limit=3, gearchiveerd="false")) == set(actief)
    # Het archief bladert met offset, zonder overlap.
    eerste = await _ids(client, limit=3, gearchiveerd="true")
    tweede = await _ids(client, limit=3, offset=3, gearchiveerd="true")
    assert len(eerste) == 3 and len(tweede) == 2
    assert set(eerste) | set(tweede) == set(archief)


async def test_een_te_lange_zoekterm_wordt_geweigerd(client):
    r = await client.get(BASIS, params={"q": "x" * 201}, headers=A)
    assert r.status_code == 422


# ── Opruimen per groep (instellingen → Gesprekken) ──────────────────────────────────────────────

async def _zet(gid: str, **velden) -> None:
    """Rechtstreeks in de tabel: een werkgebied of ouder aanmaken hoort niet bij wat deze tests toetsen."""
    from sqlalchemy import update

    from app import db
    async with db.get_engine().begin() as conn:
        await conn.execute(update(db.gesprekken).where(db.gesprekken.c.id == gid).values(**velden))


async def _opruimset(client) -> dict[str, str]:
    """Vier gesprekken van A, één per plek, plus `andermans` (van B, uit de fixture)."""
    from app import db
    ids = {naam: await _maak(client, titel=naam) for naam in ("los", "los_archief", "wg", "wg_archief")}
    await _zet(ids["los_archief"], gearchiveerd=db.utcnow())
    await _zet(ids["wg"], werkgebied_id="wg-1")
    await _zet(ids["wg_archief"], werkgebied_id="wg-1", gearchiveerd=db.utcnow())
    return ids


async def test_telling_en_ids_per_groep(client):
    ids = await _opruimset(client)
    assert (await client.get(f"{BASIS}/telling", headers=A)).json() == {"recent": 1, "archief": 2}
    assert (await client.get(f"{BASIS}/groep/recent", headers=A)).json() == {"ids": [ids["los"]]}
    archief = (await client.get(f"{BASIS}/groep/archief", headers=A)).json()["ids"]
    assert sorted(archief) == sorted([ids["los_archief"], ids["wg_archief"]])
    # B telt alleen zijn eigen gesprek. Via de store: een eerdere test deactiveert B, en die stand blijft in de
    # actief-cache van het proces hangen.
    from app.gesprek_store import GesprekStore
    assert (await GesprekStore().telling("gebruiker-b")).model_dump() == {"recent": 1, "archief": 0}
    assert (await client.get(f"{BASIS}/groep/iets", headers=A)).status_code == 422


async def test_recent_verwijderen_laat_werkgebied_en_archief_staan(client):
    ids = await _opruimset(client)
    r = await client.post(f"{BASIS}/verwijderen", json={"groep": "recent", "ids": [ids["los"]]}, headers=A)
    assert r.status_code == 200 and r.json() == {"aantal": 1, "ids": [ids["los"]]}
    over = {g["id"] for g in (await client.get(BASIS, headers=A)).json()}
    assert over == {ids["los_archief"], ids["wg"], ids["wg_archief"]}


async def test_archief_leegmaken_neemt_ook_werkgebied_mee(client):
    ids = await _opruimset(client)
    await client.post(f"{BASIS}/{ids['wg_archief']}/berichten", json={"rol": "user", "tekst": "hoi"}, headers=A)
    lijst = (await client.get(f"{BASIS}/groep/archief", headers=A)).json()["ids"]
    r = await client.post(f"{BASIS}/verwijderen", json={"groep": "archief", "ids": lijst}, headers=A)
    assert r.json()["aantal"] == 2
    assert {g["id"] for g in (await client.get(BASIS, headers=A)).json()} == {ids["los"], ids["wg"]}
    assert (await client.get(f"{BASIS}/{ids['wg_archief']}", headers=A)).status_code == 404


async def test_bulk_wist_alleen_eigen_ids_in_de_groep(client):
    """Andermans id, een id uit een andere groep en een onbekend id vallen eruit, zonder fout."""
    ids = await _opruimset(client)
    r = await client.post(f"{BASIS}/verwijderen", json={
        "groep": "recent", "ids": [ids["los"], ids["wg"], ids["los_archief"], "andermans", "bestaat-niet"],
    }, headers=A)
    assert r.json() == {"aantal": 1, "ids": [ids["los"]]}
    from app.gesprek_store import GesprekStore
    assert await GesprekStore().eigenaar_van("andermans") == "gebruiker-b"
    assert (await client.get(f"{BASIS}/{ids['wg']}", headers=A)).status_code == 200


async def test_bulk_maakt_deelgesprekken_los(client):
    ids = await _opruimset(client)
    kind = await _maak(client, titel="kind")
    await _zet(kind, werkgebied_id="wg-1", ouder_id=ids["wg_archief"], delegatie_id="r-1")
    await client.post(f"{BASIS}/verwijderen", json={"groep": "archief", "ids": [ids["wg_archief"]]}, headers=A)
    doc = (await client.get(f"{BASIS}/{kind}", headers=A)).json()
    assert (doc["ouder_id"], doc["delegatie_id"], doc["werkgebied_id"]) == ("", "", "wg-1")


async def test_recent_archiveren(client):
    ids = await _opruimset(client)
    voor = (await client.get(f"{BASIS}/{ids['los']}", headers=A)).json()["updated"]
    r = await client.post(f"{BASIS}/archiveren", json={"groep": "recent", "ids": [ids["los"], ids["wg"]]}, headers=A)
    assert r.json() == {"aantal": 1, "ids": [ids["los"]]}
    doc = (await client.get(f"{BASIS}/{ids['los']}", headers=A)).json()
    assert doc["gearchiveerd"] is not None and doc["updated"] == voor
    assert (await client.get(f"{BASIS}/telling", headers=A)).json() == {"recent": 0, "archief": 3}
    assert (await client.post(f"{BASIS}/archiveren", json={"groep": "archief", "ids": []},
                              headers=A)).status_code == 422


async def test_bulk_grens_op_aantal_ids(client):
    from app.gesprek_contracts import MAX_BULK
    r = await client.post(f"{BASIS}/verwijderen", json={"groep": "recent", "ids": ["x"] * (MAX_BULK + 1)}, headers=A)
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_het_afgelegde_pad_overleeft_het_heropenen(client):
    """X3a: het pad uit de trace staat op het bericht, ook na herladen; zonder pad geen veld met inhoud."""
    gid = await _maak(client)
    pad = {"stappen": [{"van": "urn:bwb:BWBR0004770:artikel:25", "verbinding": "beleidsregels",
                        "naar": "urn:bwb:BWBR0024096:artikel:25", "rang": "Gepubliceerd beleid"}],
           "leemtes": [{"van": "urn:bwb:BWBR0004770:artikel:25", "verbinding": "standpunten"}],
           "knopen": ["urn:bwb:BWBR0004770:artikel:25", "urn:bwb:BWBR0024096:artikel:25"], "route": "a → b"}
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "t", "run_id": "rp", "pad": pad},
                          headers=A)
    assert r.status_code == 201 and r.json()["pad"] == pad
    berichten = (await client.get(f"{BASIS}/{gid}", headers=A)).json()["berichten"]
    assert berichten[-1]["pad"] == pad
    r = await client.post(f"{BASIS}/{gid}/berichten", json={"rol": "assistant", "tekst": "t", "run_id": "rq"}, headers=A)
    assert r.json()["pad"] == {}
