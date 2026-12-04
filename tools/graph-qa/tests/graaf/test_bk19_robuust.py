"""Eindmeting spoor X, BK-19: twee toolfouten die Lex rondes kostten.

- `inhoudsopgave(vanaf="VIIIA")` gaf `ongeldige_invoer`: een hoofdstuk als "VIIIA" (AWR) is geen bepalingsnummer. Nu zoekt
  de tool `vanaf` ook als structuurdeel op zijn nummer, met of zonder soortwoord ("hoofdstuk VIIIA").
- `get_standpunt` gaf `ondeelbare_eenheid_te_groot`: elke pagina droeg het hele `stuk` (3,9k tekens aan metadata), en
  naast een alinea van 5k paste dat niet. Nu krijgt zo'n pagina een slank `stuk` (`stuk_tekst.slank_stuk`).
"""
from __future__ import annotations

import json

from agent.graph import queries
from agent.tools import dispatch
from agent.tools.stuk_tekst import slank_stuk, tekstpagina
from tests.fakes import FakeGraph

AWR = "BWBR0002320"
H8A = f"urn:bwb:{AWR}:hoofdstuk:VIIIA"


def _tsv(kop: str, *rijen: str) -> str:
    return json.dumps("\n".join([kop, *rijen]))


def _graaf(structuur: list[str], *, deel: str | None = None):
    """Een nepgraaf: de structuurdelen op nummer, een lege inhoudsopgave en het deel zelf (`structuurdeel`)."""
    def antwoord(q: str) -> str:
        if "?node ?soort ?titel WHERE" in q:
            return _tsv("?node\t?soort\t?titel", *structuur)
        if "?ouder ?oudersoort ?oudernummer" in q:  # structuurdeel
            if deel and f"<{deel}>" in q:
                return _tsv("?node\t?soort\t?nummer\t?titel\t?ouder\t?oudersoort\t?oudernummer",
                            f'<{deel}>\t"Hoofdstuk"\t"VIIIA"\t"Bestuurlijke boeten"\t<urn:bwb:{AWR}>\t"Regeling"\t""')
            return _tsv("?node\t?soort\t?nummer\t?titel\t?ouder\t?oudersoort\t?oudernummer")
        return _tsv("?deel\t?niveau\t?ouder")
    return FakeGraph(results=antwoord)


def test_een_hoofdstuk_als_vanaf_wordt_opgezocht_als_structuurdeel():
    for vanaf in ("VIIIA", "hoofdstuk VIIIA", "Hoofdstuk  VIIIA"):
        g = _graaf([f'<{H8A}>\t"Hoofdstuk"\t"Bestuurlijke boeten"'], deel=H8A)
        uit = json.loads(dispatch("inhoudsopgave", g, {"bwb_id": AWR, "vanaf": vanaf}))
        assert uit["status"] == "ok" and uit["resultaten"][0]["iri"] == H8A, vanaf
        assert any(f"<{H8A}>" in q for q in g.queries)
    g = _graaf([f'<{H8A}>\t"Hoofdstuk"\t""'], deel=H8A)
    dispatch("inhoudsopgave", g, {"bwb_id": AWR, "vanaf": "hoofdstuk VIIIA"})
    [q] = [q for q in g.queries if "?node ?soort ?titel WHERE" in q]
    assert "FILTER(?t IN (bwb:Hoofdstuk))" in q


def test_een_dubbelzinnig_nummer_noemt_de_kandidaten():
    a1, a2 = f"urn:bwb:{AWR}:hoofdstuk:II:afdeling:1", f"urn:bwb:{AWR}:hoofdstuk:VIII:afdeling:1"
    g = _graaf([f'<{a1}>\t"Afdeling"\t"A"', f'<{a2}>\t"Afdeling"\t"B"'])
    uit = json.loads(dispatch("inhoudsopgave", g, {"bwb_id": AWR, "vanaf": "afdeling 1"}))
    assert uit["status"] == "error" and uit["reden"] == "deel_dubbelzinnig"
    assert [k["iri"] for k in uit["kandidaten"]] == [a1, a2]
    assert uit["alternatief"] == {"tool": "inhoudsopgave", "args": {"bwb_id": AWR, "vanaf": a1}}


def test_een_deel_dat_er_niet_is_wijst_naar_de_hele_regeling():
    for vanaf in ("XIV", "hoofdstuk XIV", "hoofdstuk ?!"):
        uit = json.loads(dispatch("inhoudsopgave", _graaf([]), {"bwb_id": AWR, "vanaf": vanaf}))
        assert uit["reden"] == "deel_niet_gevonden", vanaf
        assert uit["alternatief"] == {"tool": "inhoudsopgave", "args": {"bwb_id": AWR}}


def test_een_nummer_zonder_bepaling_valt_terug_op_het_structuurdeel():
    """"4" in de Awb is hoofdstuk 4, geen artikel: de bepaling bestaat niet, het hoofdstuk wel."""
    h4 = "urn:bwb:BWBR0005537:hoofdstuk:4"
    g = _graaf([f'<{h4}>\t"Hoofdstuk"\t"Bijzondere bepalingen"'], deel=h4)
    uit = json.loads(dispatch("inhoudsopgave", g, {"bwb_id": "BWBR0005537", "vanaf": "4"}))
    assert uit["status"] == "ok" and uit["resultaten"][0]["iri"] == h4


def test_een_artikel_zonder_delen_opent_geen_afdeling_met_hetzelfde_nummer():
    art9 = f"urn:bwb:{AWR}:artikel:9"

    def antwoord(q: str) -> str:
        if "?ouder ?oudersoort ?oudernummer" in q:
            return _tsv("?node\t?soort\t?nummer\t?titel\t?ouder\t?oudersoort\t?oudernummer",
                        f'<{art9}>\t"Artikel"\t"9"\t""\t<urn:bwb:{AWR}>\t"Regeling"\t""')
        if "?node ?soort ?titel WHERE" in q:
            raise AssertionError("niet als structuurdeel zoeken: artikel 9 bestaat")
        return _tsv("?deel\t?niveau\t?ouder")
    uit = json.loads(dispatch("inhoudsopgave", FakeGraph(results=antwoord), {"bwb_id": AWR, "vanaf": "9"}))
    assert uit["status"] == "ok" and uit["zonder_delen"] == "artikel 9"


def test_structuurdelen_op_nummer_weigert_vreemde_tekens():
    for fout in ('VIII"A', "", "a b"):
        try:
            queries.structuurdelen_op_nummer(AWR, fout)
        except ValueError:
            continue
        raise AssertionError(fout)


# --- get_standpunt: een slank stuk -------------------------------------------------------------------------------------

def _stuk() -> dict:
    return {"id": "kg:1:2023:6", "label": "KG:1:2023:6", "bron_hash": "abc", "status": "geldend",
            "noemt": [{"id": f"x{i}", "label": "y" * 40} for i in range(40)], "tekststanden": {"a": "b" * 1500},
            "bijlagen": []}


def test_een_slank_stuk_houdt_de_losse_waarden():
    s = slank_stuk(_stuk())
    assert s == {"id": "kg:1:2023:6", "label": "KG:1:2023:6", "bron_hash": "abc", "status": "geldend", "bijlagen": [],
                 "ingekort": ["noemt", "tekststanden"]}
    assert slank_stuk({"id": "x"}) == {"id": "x"}


def test_een_pagina_met_een_lange_alinea_krijgt_een_slank_stuk():
    rijen = [{"nr": i, "tekst": "Korte alinea.", "kop": "Kop"} for i in range(10)]
    rijen.insert(5, {"nr": 99, "tekst": "lang " * 1150, "kop": "Kop"})
    eerste = json.loads(tekstpagina(rijen, tool="get_standpunt", args={"id": "kg:1:2023:6"}, offset=0, stuk=_stuk()))
    assert eerste["status"] == "ok" and "noemt" in eerste["stuk"]
    lang = json.loads(tekstpagina(rijen, tool="get_standpunt", args={"id": "kg:1:2023:6"}, offset=5, stuk=_stuk()))
    assert lang["status"] == "ok" and lang["stuk"]["ingekort"] == ["noemt", "tekststanden"]
    assert lang["stuk"]["bron_hash"] == "abc" and lang["resultaten"][0]["nr"] == 99


def test_een_alinea_die_ook_zonder_stuk_niet_past_blijft_een_fout():
    from agent.resultaat import TeGroot
    rijen = [{"nr": 1, "tekst": "x " * 5000}]
    try:
        tekstpagina(rijen, tool="get_standpunt", args={"id": "kg:1:2023:6"}, offset=0, stuk=_stuk())
    except TeGroot:
        return
    raise AssertionError("verwacht TeGroot")
