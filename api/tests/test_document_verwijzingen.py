"""De wetsverwijzingen in een document, bij het verwerken (`app.document_verwijzingen`, plan kennis-retrieval X1a).

De graaf is een nep-SPARQL (`sparql_select` vervangen): de regelingen en per bronnode haar status. Een document gaat door
de echte upload en verwerking; daarna staat per verwijzing een rij bij de chunk.
"""
from __future__ import annotations

import pytest
from sqlalchemy import select, update
from test_documenten import B, client, maak_pdf, tel, upload  # noqa: F401 – `client` is een fixture
from test_documenten_tekst import klaar_tekst

from app import document_verwijzingen as dv
from bronmodel.wetsverwijzingen import ARTIKEL, REGELING, Wetsverwijzing

IW, AWR, AWB = "BWBR0004770", "BWBR0002320", "BWBR0005537"
REGELINGEN = [
    {"r": f"urn:bwb:{IW}", "citeertitel": "Invorderingswet 1990", "afkortingen": "IW|Iw 1990"},
    {"r": f"urn:bwb:{AWR}", "citeertitel": "Algemene wet inzake rijksbelastingen", "afkortingen": "AWR"},
    {"r": f"urn:bwb:{AWB}", "citeertitel": "Algemene wet bestuursrecht", "afkortingen": "Awb"},
    {"r": "niet-een-regeling"},
]
KNOPEN = {f"urn:bwb:{IW}:artikel:25": "goed", f"urn:bwb:{IW}:artikel:25:lid:3": "", f"urn:bwb:{IW}:artikel:36": "goed",
          f"urn:bwb:{AWR}:artikel:23": "vervallen", f"urn:bwb:{AWB}:artikel:6%3A7": "goed"}


class Graaf:
    def __init__(self, weg: bool = False):
        self.weg, self.vragen = weg, []

    async def __call__(self, _client, query: str) -> list[dict]:
        self.vragen.append(query)
        if self.weg:
            raise ConnectionError("De kennisgraaf is niet geconfigureerd")
        if "bwb:Regeling" in query:
            return REGELINGEN
        return [{"n": iri, "status": st} for iri, st in KNOPEN.items() if f"<{iri}>" in query]


@pytest.fixture
def graaf(monkeypatch):
    dv._cache.clear()
    g = Graaf()
    monkeypatch.setattr(dv, "sparql_select", g)
    yield g
    dv._cache.clear()


MD = """# Beleidsnotitie uitstel onder de Invorderingswet 1990

Artikel 25, derde lid, regelt de zekerheid. Zie ook artikel 9 en artikel 30h.

De bestuurder is aansprakelijk op grond van artikel 36 van de Invorderingswet 1990, en bezwaar gaat volgens artikel 6:7 Awb.

Oude dossiers noemen artikel 23 AWR, en artikel 31 van de Participatiewet. Zie ook de Algemene wet bestuursrecht.

Gelijke behandeling volgt uit artikel 1 Gw. Artikel 5 van de arbeidsovereenkomst telt niet.
""".encode()


def rijen_kort(rijen: list[dict]) -> list[tuple]:
    return [(r["pagina"], r["soort"], r["bwb_id"], r["artikel"], r["lid"], r["status"], r["bron_iri"]) for r in rijen]


async def test_bij_het_verwerken_staat_elke_verwijzing_bij_haar_chunk_met_status(client, graaf):  # noqa: F811
    doc = await klaar_tekst(client, MD, "notitie.md", headers={"Content-Type": "text/markdown"})
    rijen = await dv.van_document(doc["id"])
    assert rijen_kort(rijen) == [
        (1, REGELING, IW, "", "", "in_graaf", f"urn:bwb:{IW}"),
        (2, ARTIKEL, IW, "25", "3", "afgeleid", f"urn:bwb:{IW}:artikel:25:lid:3"),
        (2, ARTIKEL, IW, "9", "", "onbekend", ""),
        (2, ARTIKEL, IW, "30h", "", "onbekend", ""),
        (3, ARTIKEL, IW, "36", "", "in_graaf", f"urn:bwb:{IW}:artikel:36"),
        (3, ARTIKEL, AWB, "6:7", "", "in_graaf", f"urn:bwb:{AWB}:artikel:6%3A7"),
        (4, ARTIKEL, AWR, "23", "", "vervallen", f"urn:bwb:{AWR}:artikel:23"),
        (4, ARTIKEL, "", "31", "", "onbekend", ""),
        (4, REGELING, AWB, "", "", "in_graaf", f"urn:bwb:{AWB}"),
        (5, ARTIKEL, "BWBR0001840", "1", "", "buiten_graaf", "urn:bwb:BWBR0001840:artikel:1"),
    ]
    assert all(r["chunk_start"] <= r["start"] < r["eind"] for r in rijen)
    assert [r["graafstatus"] for r in rijen if r["status"] == "vervallen"] == ["vervallen"]
    assert [r["naam"] for r in rijen if r["artikel"] == "31"] == ["Participatiewet"]
    from app import db

    async with db.get_engine().connect() as conn:
        versie = (await conn.execute(select(db.documenten.c.verwijzingen_versie)
                                     .where(db.documenten.c.id == doc["id"]))).scalar()
    assert versie == dv.VERSIE
    # Opnieuw herkennen vervangt de rijen, en de lijst regelingen komt uit de cache.
    vragen = len(graaf.vragen)
    assert await dv.leg_vast(doc["id"]) == len(rijen)
    assert len(await dv.van_document(doc["id"])) == len(rijen)
    assert not any("bwb:Regeling" in q for q in graaf.vragen[vragen:])


async def test_een_kop_of_voetregel_telt_niet(client, graaf):  # noqa: F811
    kop = "Kopregel volgens artikel 36 van de Invorderingswet 1990"
    pdf = maak_pdf(["Eerste pagina zonder verwijzing.", "Tweede pagina noemt artikel 25 Iw 1990.",
                    "Derde pagina."], kop=kop)
    r = await upload(client, pdf, B, naam="memo.pdf")
    assert r.status_code == 202, r.text
    rijen = await dv.van_document(r.json()["id"])
    assert [(x["pagina"], x["artikel"], x["status"]) for x in rijen] == [(2, "25", "in_graaf")]


async def test_zonder_graaf_niets_en_de_bewaartaak_probeert_het_later(client, monkeypatch):  # noqa: F811
    dv._cache.clear()
    weg = Graaf(weg=True)
    monkeypatch.setattr(dv, "sparql_select", weg)
    doc = await klaar_tekst(client, MD, "notitie.md", headers={"Content-Type": "text/markdown"})
    assert doc["status"] == "klaar"
    assert await tel("document_verwijzingen", document_id=doc["id"]) == 0
    assert await dv.herken_open() == 0
    weg.weg = False
    assert await dv.herken_open() == 1
    assert await tel("document_verwijzingen", document_id=doc["id"]) == 10
    assert await dv.herken_open() == 0
    dv._cache.clear()


async def test_een_graaf_zonder_regelingen_is_een_graaf_die_weg_is(client, monkeypatch):  # noqa: F811
    dv._cache.clear()

    async def leeg(_client, _query):
        return []

    monkeypatch.setattr(dv, "sparql_select", leeg)
    doc = await klaar_tekst(client, MD, "notitie.md", headers={"Content-Type": "text/markdown"})
    assert await dv.leg_vast(doc["id"]) is None


async def test_verwijderen_neemt_de_verwijzingen_mee(client, graaf):  # noqa: F811
    doc = await klaar_tekst(client, MD, "notitie.md", headers={"Content-Type": "text/markdown"})
    assert await tel("document_verwijzingen", document_id=doc["id"]) == 10
    r = await client.delete(f"/v1/documenten/{doc['id']}", headers=B)
    assert r.status_code == 200, r.text
    assert await tel("document_verwijzingen", document_id=doc["id"]) == 0
    # Een document zonder inhoud krijgt geen rijen terug, en een onbekend document niets.
    assert await dv.leg_vast(doc["id"]) is None
    assert await dv.leg_vast("bestaat-niet") is None


async def test_een_fout_in_de_herkenning_laat_het_document_klaar(client, monkeypatch):  # noqa: F811
    async def stuk(_document_id):
        raise RuntimeError("stuk")

    monkeypatch.setattr(dv, "leg_vast", stuk)
    doc = await klaar_tekst(client, MD, "notitie.md", headers={"Content-Type": "text/markdown"})
    assert doc["status"] == "klaar"


async def test_de_lus_herkent_tot_er_niets_meer_is(monkeypatch):
    import asyncio

    from app import documenten_store as store

    rondes = []

    async def herken_open():
        rondes.append(1)
        return 0 if len(rondes) > 2 else 5

    async def niets():
        return 0

    async def slaap(_):
        raise asyncio.CancelledError

    async def ruim_op():
        return {}

    monkeypatch.setattr(store, "ruim_op", ruim_op)
    monkeypatch.setattr(store, "herindexeer", niets)
    monkeypatch.setattr(dv, "herken_open", herken_open)
    monkeypatch.setattr(store.asyncio, "sleep", slaap)
    with pytest.raises(asyncio.CancelledError):
        await store.lus(0)
    assert len(rondes) == 3


def stand() -> dv.Graafstand:
    return dv.graafstand_uit(REGELINGEN)


def test_status_van_elke_soort():
    s = stand()
    assert s.regelingen == frozenset({IW, AWR, AWB})

    def st(**kw):
        return dv.status_van(Wetsverwijzing(0, 1, **kw), s, KNOPEN)

    assert st(soort=ARTIKEL, artikel="4") == ("onbekend", "", "")
    assert st(soort=ARTIKEL, bwb_id=IW, artikel="25", lid="3") == ("in_graaf", f"urn:bwb:{IW}:artikel:25:lid:3", "goed")
    # Een lid dat de graaf niet kent, wijst naar zijn artikel.
    assert st(soort=ARTIKEL, bwb_id=IW, artikel="25", lid="9") == ("in_graaf", f"urn:bwb:{IW}:artikel:25", "goed")
    # De regeling staat in de graaf, het artikel niet: vernummerd of geschrapt (X1c). Afgeleid blijft het onbekend.
    assert st(soort=ARTIKEL, bwb_id=IW, artikel="99") == ("niet_in_regeling", "", "")
    assert st(soort=ARTIKEL, bwb_id=IW, artikel="99", afgeleid=True) == ("onbekend", "", "")
    assert st(soort=ARTIKEL, bwb_id=AWR, artikel="23") == ("vervallen", f"urn:bwb:{AWR}:artikel:23", "vervallen")
    assert st(soort=ARTIKEL, bwb_id="BWBR0001840", artikel="1") == (
        "buiten_graaf", "urn:bwb:BWBR0001840:artikel:1", "")
    assert st(soort=ARTIKEL, bwb_id="BWBR0001840", artikel="1", afgeleid=True) == ("onbekend", "", "")
    assert st(soort=ARTIKEL, bwb_id=IW, artikel="36", afgeleid=True) == ("afgeleid", f"urn:bwb:{IW}:artikel:36", "goed")
    assert st(soort=REGELING, bwb_id=IW) == ("in_graaf", f"urn:bwb:{IW}", "")
    assert st(soort=REGELING, bwb_id="BWBR0001840") == ("buiten_graaf", "urn:bwb:BWBR0001840", "")


def test_alleen_een_artikel_met_regeling_gaat_naar_de_graaf():
    vv = [Wetsverwijzing(0, 1, ARTIKEL, bwb_id=IW, artikel="25", lid="3"), Wetsverwijzing(0, 1, ARTIKEL, artikel="4"),
          Wetsverwijzing(0, 1, REGELING, bwb_id=IW)]
    assert dv.te_vragen(vv) == {f"urn:bwb:{IW}:artikel:25", f"urn:bwb:{IW}:artikel:25:lid:3"}


async def test_alleen_een_geldige_iri_gaat_een_query_in_en_in_porties(monkeypatch):
    vragen = []

    async def sparql(_client, query):
        vragen.append(query)
        return []

    monkeypatch.setattr(dv, "sparql_select", sparql)
    monkeypatch.setattr(dv, "PER_VRAAG", 2)
    iris = [f"urn:bwb:{IW}:artikel:{n}" for n in range(3)] + ["urn:bwb:BWBR1> } DROP <x", "https://elders"]
    assert await dv.knoopstanden(None, iris) == {}
    assert len(vragen) == 2 and not any("DROP" in q or "elders" in q for q in vragen)
    assert await dv.knoopstanden(None, []) == {}


async def test_de_regelingen_komen_een_keer_per_proces(monkeypatch):
    dv._cache.clear()
    vragen = []

    async def sparql(_client, query):
        vragen.append(query)
        return REGELINGEN

    monkeypatch.setattr(dv, "sparql_select", sparql)
    a = await dv.graafstand(None)
    b = await dv.graafstand(None)
    assert a is b and len(vragen) == 1
    monkeypatch.setitem(dv._cache, "op", dv._cache["op"] - dv.GELDIG_S - 1)
    await dv.graafstand(None)
    assert len(vragen) == 2
    dv._cache.clear()


async def test_een_meegegeven_client_blijft_open(client, graaf):  # noqa: F811
    import httpx

    doc = await klaar_tekst(client, MD, "notitie.md", headers={"Content-Type": "text/markdown"})
    async with httpx.AsyncClient() as eigen:
        assert await dv.leg_vast(doc["id"], eigen) == 10
        assert not eigen.is_closed


async def test_een_ingetrokken_versie_houdt_haar_verwijzingen(client, graaf):  # noqa: F811
    from app import db

    doc = await klaar_tekst(client, MD, "notitie.md", headers={"Content-Type": "text/markdown"})
    async with db.get_engine().begin() as conn:
        await conn.execute(update(db.documenten).where(db.documenten.c.id == doc["id"]).values(
            status="ingetrokken", verwijzingen_versie=0))
    assert await dv.herken_open() == 1
