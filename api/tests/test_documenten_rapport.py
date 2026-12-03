"""Een gedeeld eigen document in het werkgebiedrapport (ADR-019, plan fase 5, besluit F3 van 3 dec 2026).

Een eigen bijlage *Eigen documenten*, nooit tussen de wettekst. Per document de bestandsnaam, de sha256, de uploaddatum en
wie het deelde; per citaat de vindplaats `doc:<id>:p<n>`. Een citaat komt alleen in het rapport als het letterlijk op die
pagina staat. Na verwijderen de grafsteen.
"""
from __future__ import annotations

from app import documenten_store as store
from app.werkgebied_rapport import (BIJLAGEN, EIGEN_DOCUMENTEN, DocumentCitaat, GedeeldDocument, eigen_documenten_regels,
                                    rapport_regels)
from test_documenten import B, C, MEMO, _gesprek, client, klaar  # noqa: F401
from test_documenten_delen import _gedeeld, _in_werkgebied, _werkgebied

DOC = "0b9e2c1a-3f4d-4e5f-8a9b-0c1d2e3f4a5b"
PAGINA = "Beleidsnotitie over de invordering\nDe ontvanger kan uitstel van\nbetaling verlenen aan de belasting￾schuldige."


def test_alleen_een_letterlijk_citaat_bij_zijn_vindplaats_telt():
    paginas, eenheden = {(DOC, 1): PAGINA}, {DOC: "pagina"}
    tekst = (f'De notitie zegt: "De ontvanger kan uitstel van betaling verlenen" (doc:{DOC}:p1).\n\n'
             f'Een parafrase: "de ontvanger mag altijd uitstel geven aan iedereen" (doc:{DOC}:p1).\n\n'
             f'„uitstel van betaling verlenen aan de belasting-schuldige” staat er ook (doc:{DOC}:p1).\n\n'
             f'Te kort: "kan uitstel" (doc:{DOC}:p1).\n\n'
             '"De ontvanger kan uitstel van betaling verlenen" zonder vindplaats in de alinea.\n\n'
             f'Een andere pagina: "De ontvanger kan uitstel van betaling verlenen" (doc:{DOC}:p2).')
    assert store.citaten_in(tekst, paginas, eenheden) == [
        (DOC, 1, "De ontvanger kan uitstel van betaling verlenen"),
        (DOC, 1, "uitstel van betaling verlenen aan de belasting-schuldige")]
    # Een document dat niet in het werkgebied gedeeld is, telt niet.
    assert store.citaten_in(tekst, paginas, {}) == []


def test_de_bijlage_staat_er_alleen_met_eigen_documenten():
    from test_werkgebied_export import _vul
    from app.werkgebied_rapport import Rapport

    zonder = _vul(Rapport, "r", True, []).model_copy(update={"eigen_documenten": None})
    koppen = [t for s, t in rapport_regels(zonder) if s == "Heading1" and t.startswith("Bijlage")]
    assert koppen == [f"Bijlage {chr(65 + i)}. {n}" for i, n in enumerate(BIJLAGEN)]
    leeg = zonder.model_copy(update={"eigen_documenten": []})
    regels = rapport_regels(leeg)
    assert ("Heading1", f"Bijlage H. {EIGEN_DOCUMENTEN}") in regels
    assert ("Meta", "Er zijn geen eigen documenten in dit werkgebied gedeeld.") in regels


def test_de_regels_noemen_bestand_hash_datum_en_per_citaat_de_vindplaats():
    doc = GedeeldDocument(id=DOC, titel="Beleidsnotitie", bestandsnaam="notitie.pdf", sha256="ab" * 32,
                          geupload_op="2026-12-03T10:00:00+00:00", gedeeld_door="jurist-a",
                          citaten=[DocumentCitaat(vindplaats=f"doc:{DOC}:p1", plek="p. 1", tekst="De ontvanger kan uitstel verlenen")])
    regels = eigen_documenten_regels([doc])
    assert ("Heading2", "Beleidsnotitie") in regels
    assert ("Meta", f"Bestand: notitie.pdf · sha256: {'ab' * 32} · geüpload op 3 december 2026 · gedeeld door jurist-a") in regels
    assert ("Citaat", "“De ontvanger kan uitstel verlenen”") in regels
    assert ("Meta", f"notitie.pdf, p. 1 · doc:{DOC}:p1") in regels
    zonder = eigen_documenten_regels([doc.model_copy(update={"citaten": []})])
    assert ("Meta", "Lex citeerde in dit werkgebied (nog) niet uit dit document.") in zonder
    weg = eigen_documenten_regels([doc.model_copy(update={"citaten": [], "verwijderd_op": "2026-12-04T09:00:00+00:00"})])
    assert ("BodyText", "Bron verwijderd op 4 december 2026. De tekst en de citaten zijn niet meer beschikbaar.") in weg


async def test_het_rapport_neemt_de_citaten_uit_de_gesprekken_in_het_werkgebied(client):
    from app import db

    wg = await _werkgebied(client)
    doc = await _gedeeld(client, wg)
    privé = await klaar(client, maak_ander(), wie=C)
    await _gesprek("g-c", "gebruiker-c")
    await _in_werkgebied("g-c", wg)
    await _gesprek("g-los", "gebruiker-c")
    citaat = "De ontvanger kan uitstel van betaling verlenen."
    async with db.get_engine().begin() as conn:
        for gid in ("g-c", "g-los"):
            await conn.execute(db.gesprek_berichten.insert().values(
                gesprek_id=gid, rol="assistant", created=db.utcnow(),
                inhoud={"tekst": f'Volgens de notitie: "{citaat}" (doc:{doc["id"]}:p1). En "{citaat}" (doc:{privé["id"]}:p1).'}))
    docs = await store.rapport_documenten(wg)
    assert [(d["id"], d["bestandsnaam"], d["sha256"], d["gedeeld_door"]) for d in docs] == [
        (doc["id"], "memo.pdf", doc["sha256"], "gebruiker-b")]
    assert docs[0]["citaten"] == [{"vindplaats": f"doc:{doc['id']}:p1", "plek": "p. 1", "nummer": 1,
                                   "tekst": "De ontvanger kan uitstel van betaling verlenen."}]
    # Na verwijderen: de grafsteen, zonder citaten.
    await client.delete(f"/v1/documenten/{doc['id']}", headers=B)
    weg = await store.rapport_documenten(wg)
    assert weg[0]["verwijderd_op"] and weg[0]["citaten"] == []


async def test_de_export_van_het_werkgebied_draagt_de_bijlage(client):
    wg = await _werkgebied(client)
    await _gedeeld(client, wg)
    r = await client.get(f"/v1/werkgebieden/{wg}/export", params={"formaat": "md"}, headers=B)
    assert r.status_code == 200, r.text
    assert f"## Bijlage H. {EIGEN_DOCUMENTEN}" in r.text and "Bestand: memo.pdf" in r.text


def maak_ander() -> bytes:
    from test_documenten import maak_pdf
    return maak_pdf(["De ontvanger kan uitstel van betaling verlenen."])
