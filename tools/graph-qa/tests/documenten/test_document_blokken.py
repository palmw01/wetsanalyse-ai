"""Eigen documenten zonder pagina's (ADR-019 fase 4, 4c): Lex leest een TXT- of Markdownbestand per blok.

Een blok is een alinea, kop, lijstitem of tabel, met de vindplaats `doc:<id>:b<n>` en de kop `[document <id> · blok <n>]`.
`lees_document` leest blokken met `van_blok`/`tot_blok` (besluit gebruiker 2 dec 2026); `van_pagina` bij een blokdocument
(of andersom) is een fout met de juiste parameters erin. De controle, de bronnen en het opschonen werken per blok zoals per
pagina.
"""
from __future__ import annotations

import json

from bronmodel.document_opschonen import PASSAGE_WEG, VERWIJDERD, schoon
from bronmodel.extern import doc_id

from agent.documenten import beurtcontext_blok, bijlagen_van
from agent.grounding import check_grounding
from agent.provenance import collect_sources
from agent.tools import document_tools as dt
from tests.documenten.test_documenten import FakeDocumenten

MEMO = "5b1d2c3e-4f5a-4b6c-8d7e-9f0a1b2c3d4e"
B1, B2, B3 = "Memo uitstel van betaling", "Het project heeft de codenaam IJsvogel-5823.", "termijn | weken\nuitstel | 6"
BIJLAGE = {"id": MEMO, "titel": "Memo uitstel", "bestandsnaam": "memo.md", "paginas": 3, "eenheid": "blok",
           "tokens_geschat": 30, "status": "klaar"}


def _port(**kw) -> FakeDocumenten:
    port = FakeDocumenten(bijlagen=(BIJLAGE,), paginas={MEMO: {1: B1, 2: B2, 3: B3}}, **kw)
    soorten = {1: "kop", 2: "alinea", 3: "tabel"}
    echt = port.paginas
    port.paginas = lambda d, van, tot: {**(r := echt(d, van, tot)),
                                        "paginas": [{**p, "soort": soorten[p["nummer"]]} for p in r["paginas"]]}
    return port


def _lees(port=None, **args) -> dict:
    return json.loads(dt.dispatch_document(dt.LEZEN, {"document": MEMO, **args}, port or _port()))


def test_een_blokdocument_wordt_per_blok_gelezen():
    r = _lees()
    assert r["status"] == "ok" and r["volledig"] and r["document"]["blokken"] == 3 and "paginas" not in r["document"]
    assert [(x["blok"], x["vindplaats"], x["kop"], x["soort"]) for x in r["resultaten"]] == [
        (1, f"doc:{MEMO}:b1", f"[document {MEMO} · blok 1]", "kop"),
        (2, f"doc:{MEMO}:b2", f"[document {MEMO} · blok 2]", "alinea"),
        (3, f"doc:{MEMO}:b3", f"[document {MEMO} · blok 3]", "tabel")]
    assert [x["blok"] for x in _lees(van_blok=2, tot_blok=2)["resultaten"]] == [2]


def test_de_verkeerde_eenheid_is_een_fout_met_de_juiste_parameters():
    r = _lees(van_pagina=1)
    assert r["status"] == "error" and r["reden"] == "ongeldige_argumenten" and "van_blok" in r["melding"]
    pdf = json.loads(dt.dispatch_document(dt.LEZEN, {"document": "3f2a9c1e-7b4d-4e8a-9c0f-1a2b3c4d5e6f", "van_blok": 1},
                                          FakeDocumenten()))
    assert pdf["status"] == "error" and "van_pagina" in pdf["melding"]
    assert _lees(van_blok=9)["reden"] == "ongeldige_argumenten"


def test_het_vervolg_noemt_de_blokparameters(monkeypatch):
    monkeypatch.setattr(dt, "MAX_TOKENS_AANROEP", 12)  # past één blok (48 tekens), niet twee
    r = _lees()
    assert not r["volledig"] and r["vervolg"] == {"tool": dt.LEZEN, "args": {"document": MEMO, "van_blok": 2, "tot_blok": 3}}


def test_lijst_zoek_en_bekijk_kennen_blokken():
    lijst = json.loads(dt.dispatch_document(dt.LIJST, {}, _port()))["resultaten"][0]
    assert (lijst["eenheid"], lijst["blokken"]) == ("blok", 3) and "paginas" not in lijst
    port = _port(treffers=[{"document_id": MEMO, "titel": "Memo uitstel", "pagina": 2, "eenheid": "blok", "start": 0,
                            "eind": 20, "tekst": B2[:20]}])
    t = json.loads(dt.dispatch_document(dt.ZOEKEN, {"vraag": "codenaam"}, port))["resultaten"][0]
    assert (t["blok"], t["vindplaats"], t["kop"]) == (2, f"doc:{MEMO}:b2", f"[document {MEMO} · blok 2]")
    beeld = json.loads(dt.dispatch_document(dt.BEKIJKEN, {"document": MEMO, "pagina": 1}, _port()))
    assert beeld["status"] == "error" and beeld["reden"] == "geen_afbeelding"


def test_de_beurtcontext_noemt_blokken():
    blok = beurtcontext_blok(bijlagen_van({"status": "ok", "documenten": [BIJLAGE]}))
    assert f"(doc:{MEMO}): Markdown, 3 blokken, ±30 tokens; lees het helemaal" in blok


def test_de_beurtcontext_noemt_het_soort_bestand():
    """Meting 4c op acceptatie (3 dec 2026): zonder het soort hield Lex een tekstbestand voor "het Word-document"."""
    regels = beurtcontext_blok([{**BIJLAGE, "id": f"{MEMO[:-1]}{n}", "bestandsnaam": naam, "titel": f"doc {n}"}
                                for n, naam in enumerate(["a.docx", "b.txt", "c.PDF", "d"])]).splitlines()
    assert [r.split("): ", 1)[1].split(",", 1)[0] for r in regels if r.startswith("- ")] == ["Word", "tekst", "PDF", "3 blokken"]


def test_een_citaat_uit_een_blok_is_gegrond_en_het_blok_is_een_bron():
    trace = [(dt.LEZEN, dt.dispatch_document(dt.LEZEN, {"document": MEMO}, _port()))]
    goed = f'Het memo zegt: "{B2}" (doc:{MEMO}:b2).'
    assert check_grounding(goed, trace).niveau == "gegrond"
    fout = check_grounding(f'Het memo zegt: "{B2}" (doc:{MEMO}:b1).', trace)
    assert fout.niveau == "ongegrond" and fout.niet_letterlijk == [B2]
    bronnen = {s.uri: s.label for s in collect_sources(trace)}
    assert bronnen[doc_id(MEMO, 2, "blok")] == "Memo uitstel, blok 2"


def test_opschonen_na_verwijderen_kent_blokken():
    trace_tekst = dt.dispatch_document(dt.LEZEN, {"document": MEMO}, _port())
    assert schoon(trace_tekst, MEMO) == VERWIJDERD
    assert schoon(f"Inleiding.\n\nHet memo zegt (doc:{MEMO}:b2): x.\n\nArtikel 9 Iw.", MEMO) == \
        f"{PASSAGE_WEG}\n\nArtikel 9 Iw."
