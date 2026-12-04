"""Spoor X, X6: de citeermaat zonder beoordelaar (`eval/citeermaat.py`). Fictieve teksten, geen graaf of model."""
from __future__ import annotations

import json

from eval import citeermaat as cm

ART = "urn:bwb:BWBR0000001:artikel:7"
LID1 = ART + ":lid:1"
LID_TEKST = "De ontvanger zendt de schuldenaar een schriftelijke herinnering binnen vier weken na de vervaldag."


def _artikel() -> str:
    return json.dumps({"status": "ok", "volledig": True, "aantal": 1, "artikel": {"iri": ART, "delen": 1},
                       "resultaten": [{"lid": LID1, "nummer": "1", "tekst": LID_TEKST}]})


def _lees(tool: str, args: dict) -> str:
    if tool == "get_artikel" and args.get("artikel") == "7":
        return _artikel()
    if tool == "inhoudsopgave":
        return json.dumps({"status": "ok", "volledig": True, "aantal": 1,
                           "resultaten": [{"iri": "urn:bwb:BWBR0000001:hoofdstuk:II", "titel": "Herinnering"}]})
    if tool == "get_context":
        return json.dumps({"status": "ok", "volledig": True, "aantal": 1,
                           "resultaten": [{"iri": "urn:bwb:BWBR0000009:artikel:1", "tekst": "Een verwezen tekst."}]})
    return json.dumps({"status": "error", "reden": "niet_gevonden"})


def _eind(tool: str, doel: dict, status: str = "ok", **filters) -> dict:
    return {"type": "tool_execution", "phase": "end", "tool": tool, "doel": doel, "filters": filters, "status": status}


def _citaatblok(tekst: str, iri: str) -> dict:
    return {"type": "antwoord", "antwoord": {"blokken": [
        {"items": [{"tekst": tekst, "vindplaats": {"iri": iri, "label": "Artikel 7, lid 1"}}]}]}}


def _bronnen(*uris: str) -> dict:
    return {"type": "sources", "sources": [{"uri": u} for u in uris]}


def test_een_juist_citaat_staat_letterlijk_bij_zijn_vindplaats_en_op_het_pad():
    events = [_eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "7"}), _citaatblok(LID_TEKST, LID1), _bronnen(LID1)]
    m = cm.meet_beurt("E01", 1, "Zie het citaat.", events, lees=_lees, bestaat=lambda i: True)
    [c] = m.citaten
    assert (c.letterlijk, c.uit_gelezen, c.herkomst) == (True, True, "blok")
    assert m.op_pad == {LID1: True} and m.ids[LID1] is True
    assert LID1 in m.gelezen


def test_een_verbuigd_citaat_en_een_citaat_bij_de_verkeerde_bepaling():
    anders = "urn:bwb:BWBR0000001:artikel:8"
    events = [_eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "7"}), _citaatblok(LID_TEKST, anders)]
    tekst = 'Het artikel zegt: "De ontvanger zendt de schuldenaar een herinnering binnen vier weken."'
    m = cm.meet_beurt("E02", 1, tekst, events, lees=_lees, bron=lambda iri: "Artikel 8 zegt iets anders.")
    blok, aanhaling = m.citaten
    assert blok.letterlijk is False and blok.uit_gelezen is True  # gelezen, maar het staat niet in artikel 8
    assert aanhaling.herkomst == "tekst" and aanhaling.letterlijk is False is aanhaling.uit_gelezen
    assert m.op_pad[anders] is False


def test_een_aanhaling_die_al_een_citaatblok_is_telt_een_keer():
    tekst = f'> "{LID_TEKST}"\n\nArtikel 7, lid 1'
    events = [_eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "7"}), _citaatblok(LID_TEKST, LID1)]
    assert len(cm.meet_beurt("E03", 1, tekst, events, lees=_lees).citaten) == 1


def test_een_bron_die_een_verbinding_bereikte_ligt_op_het_pad_maar_is_niet_gelezen():
    verwezen = "urn:bwb:BWBR0000009:artikel:1"
    events = [_eind("get_context", {"bwb_id": "BWBR0000001", "artikel": "7"}), _eind("search_wetgeving", {}),
              _bronnen(verwezen, ART + ":lid:2", "urn:bwb:BWBR0000005:artikel:3")]
    m = cm.meet_beurt("E04", 1, "Antwoord.", events, lees=_lees, bestaat=lambda i: i == verwezen)
    assert m.gelezen_bron == {verwezen: False, ART + ":lid:2": True, "urn:bwb:BWBR0000005:artikel:3": False}
    assert m.op_pad == {verwezen: True, ART + ":lid:2": True, "urn:bwb:BWBR0000005:artikel:3": False}
    assert m.bereikt == [verwezen]
    assert m.ids[verwezen] is True and m.ids["urn:bwb:BWBR0000005:artikel:3"] is False


def test_een_regeling_als_geheel_op_het_pad_dekt_haar_artikelen_niet():
    events = [_eind("geldigheid", {"bwb_id": "BWBR0000001"})]
    lees = lambda tool, args: json.dumps({"status": "ok", "volledig": True, "aantal": 1,  # noqa: E731
                                          "resultaten": [{"iri": "urn:bwb:BWBR0000001", "geldig_vanaf": "2020-01-01"}]})
    events.append(_bronnen("urn:bwb:BWBR0000001", ART))
    m = cm.meet_beurt("B01", 1, "", events, lees=lees)
    assert m.gelezen_bron == {"urn:bwb:BWBR0000001": True, ART: False}


def test_een_opname_zonder_filters_met_een_lang_stuk_is_niet_heel():
    def lees(tool: str, args: dict) -> str:
        return json.dumps({"status": "ok", "volledig": False, "aantal": 1, "stuk": {"id": "ECLI:NL:HR:2000:1"},
                           "vervolg": {"tool": tool, "args": {"offset": 10}}, "resultaten": [{"nr": 1, "tekst": "Begin."}]})
    events = cm.events_van_opname_lex({"toolaanroepen": [{"tool": "get_uitspraak", "doel": {"id": "ECLI:NL:HR:2000:1"},
                                                          "status": "ok"}], "antwoord": {}})
    m = cm.meet_beurt("BK-17", None, '"Een zin uit een latere pagina van de uitspraak."', events, lees=lees)
    assert m.niet_herhaald == 1 and m.citaten[0].letterlijk is None


def test_de_opbouw_die_gelezen_is_ligt_op_het_pad():
    hoofdstuk = "urn:bwb:BWBR0000001:hoofdstuk:II"
    events = [_eind("inhoudsopgave", {"bwb_id": "BWBR0000001"}, vanaf="II"), _bronnen(hoofdstuk, "urn:bwb:BWBR0000001")]
    m = cm.meet_beurt("B04", 1, "Opbouw.", events, lees=_lees)
    assert m.op_pad == {hoofdstuk: True, "urn:bwb:BWBR0000001": True} == m.gelezen_bron


def test_een_id_dat_niet_bestaat_en_een_dat_niet_te_toetsen_is():
    events = [_bronnen("urn:bwb:BWBR0000002:artikel:1", "ECLI:NL:HR:2020:1")]
    m = cm.meet_beurt("E05", 1, "Antwoord.", events, lees=_lees,
                      bestaat=lambda i: False if i.startswith("urn:") else None)
    assert m.ids == {"urn:bwb:BWBR0000002:artikel:1": False, "ECLI:NL:HR:2020:1": None}


def test_een_gelezen_stuk_naast_de_wet_bestaat_en_ligt_op_het_pad():
    def lees(tool: str, args: dict) -> str:
        return json.dumps({"status": "ok", "volledig": True, "aantal": 1, "stuk": {"id": "kst-1-2", "label": "Kst 1, nr. 2"},
                           "resultaten": [{"nr": 1, "tekst": "Een alinea."}]})
    events = [_eind("get_kamerstuk", {"id": "kst-1-2"}), _bronnen("kst-1-2")]
    m = cm.meet_beurt("K01", 1, "Antwoord.", events, lees=lees)
    assert m.ids == {"kst-1-2": True} and m.op_pad == {"kst-1-2": True}


def test_zonder_graaf_alleen_het_pad_uit_de_events():
    events = [_eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "7", "lid": "1"}), _citaatblok(LID_TEKST, LID1),
              _bronnen(LID1)]
    m = cm.meet_beurt("E06", 1, "", events)
    assert m.citaten[0].letterlijk is None and m.op_pad == {LID1: True} and m.ids[LID1] is True


def test_niet_herhaalde_aanroepen_tellen_mee():
    def kapot(tool: str, args: dict) -> str:
        raise RuntimeError("graaf weg")
    events = [_eind("get_bepaling", {"bwb_id": "BWBR0000001"}), _eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "7"}),
              _eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "99"}),
              _eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "8"}, status="error")]
    assert cm.herhaal_trace(events, kapot)[1] == 3  # get_bepaling zonder nummer, twee keer de fout; de mislukte telt niet
    assert cm.herhaal_trace(events, _lees)[1] == 2  # get_bepaling, en artikel 99 dat niet bestaat


def test_de_samenvatting_en_de_runs():
    events = [_eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "7"}), _citaatblok(LID_TEKST, LID1), _bronnen(LID1)]
    run = {"id": "E01", "run": 1, "beurten": [{"label": "opzet", "tekst": "", "events": []},
                                               {"label": "gemeten", "tekst": "x", "events": events}]}
    maten = cm.meet_runs([json.dumps(run), ""], lees=_lees, bestaat=lambda i: True)
    assert len(maten) == 1
    s = cm.samenvatting(maten)
    assert s["citaten"] == 1 and s["letterlijk"] == {"getoetst": 1, "ja": 1, "niet_getoetst": 0, "aandeel": 1.0}
    assert s["op_pad"]["aandeel"] == s["gelezen"]["aandeel"] == 1.0 and s["uit_gelezen"]["ja"] == 1 and s["niet_herhaald"] == 0
    assert cm.samenvatting([])["letterlijk"]["aandeel"] is None


def test_een_lex_opname_van_de_bronketen():
    opname = {"beurten": [{"casus_id": "BK-01", "antwoord": {"tekst": f'Het lid zegt "{LID_TEKST}"', "doelen": [LID1],
                                                            "bronnen": [LID1, ""]},
                           "toolaanroepen": [{"tool": "get_artikel", "doel": {"bwb_id": "BWBR0000001", "artikel": "7"},
                                              "status": "ok"}]}]}
    [m] = cm.meet_opname_lex(opname, lees=_lees)
    assert m.id == "BK-01" and m.citaten[0].letterlijk is True and m.op_pad == {LID1: True}


def test_niet_gevonden_in_een_trace_die_niet_heel_is_is_niet_te_toetsen():
    events = [_eind("get_bepaling", {"bwb_id": "BWBR0000001"}), _eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "7"}),
              _bronnen("urn:bwb:BWBR0000001:artikel:9")]
    m = cm.meet_beurt("E07", 1, '"Een zin die nergens in de gelezen tekst staat."', events, lees=_lees)
    assert m.niet_herhaald == 1 and m.citaten[0].letterlijk is None
    assert m.op_pad == {"urn:bwb:BWBR0000001:artikel:9": None}


def test_een_lijst_vindplaatsen_in_een_rij_telt_als_bereikt():
    def lees(tool: str, args: dict) -> str:
        return json.dumps({"status": "ok", "volledig": True, "aantal": 1, "resultaten": [
            {"regeling": "urn:bwb:BWBR0000003", "vanuit_iri": ["urn:bwb:BWBR0000001:artikel:6", "urn:bwb:BWBR0000001:artikel:8"]}]})
    events = [_eind("grondslagen", {"bwb_id": "BWBR0000001"}), _bronnen("urn:bwb:BWBR0000001:artikel:8")]
    m = cm.meet_beurt("BK-03", None, "", events, lees=lees)
    assert m.op_pad == {"urn:bwb:BWBR0000001:artikel:8": True} and m.gelezen_bron == {"urn:bwb:BWBR0000001:artikel:8": False}


def test_het_anker_van_een_verbinding_ligt_op_het_pad_haar_treffers_niet():
    events = [_eind("zoek_uitspraken", {"bwb_id": "BWBR0000004"}), _eind("zoek_standpunten", {"bwb_id": "BWBR0000001", "artikel": "7"}),
              _bronnen("urn:bwb:BWBR0000004", ART, "urn:bwb:BWBR0000001:artikel:70")]
    m = cm.meet_beurt("BK-09", None, "", events, lees=_lees)
    assert m.op_pad == {"urn:bwb:BWBR0000004": True, ART: True, "urn:bwb:BWBR0000001:artikel:70": False}
    assert m.gelezen_bron["urn:bwb:BWBR0000004"] is False


def test_een_citaat_uit_een_zoektreffer_is_letterlijk_maar_niet_gelezen():
    """E09 op acceptatie: het blok citeerde Iw 12 lid 2, dat alleen in een zoektreffer stond."""
    lid2 = "urn:bwb:BWBR0000001:artikel:12:lid:2"
    tekst2 = "In afwijking van de algemene regel kunnen ook de kosten worden ingevorderd."

    def lees(tool: str, args: dict) -> str:
        if tool == "get_lid" and args == {"bwb_id": "BWBR0000001", "artikel": "12", "lid": "2"}:
            return json.dumps({"status": "ok", "volledig": True, "aantal": 1, "resultaten": [{"iri": lid2, "tekst": tekst2}]})
        return _lees(tool, args)
    events = [_eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "7"}), _eind("search_wetgeving", {}),
              _citaatblok(tekst2, lid2)]
    [c] = cm.meet_beurt("E09", 1, "", events, lees=lees).citaten
    assert (c.letterlijk, c.uit_gelezen) == (True, False)


def test_de_brontekst_van_een_vindplaats_uit_de_graaf():
    aanroepen = []

    def lees(tool: str, args: dict) -> str:
        aanroepen.append((tool, args))
        return _artikel() if tool == "get_artikel" else json.dumps({"status": "error", "reden": "niet_gevonden"})
    bron = cm.brontekst_via(lees)
    assert LID_TEKST in bron("urn:bwb:BWBR0000001:artikel:4%3A7")
    assert bron("urn:bwb:BWBR0000001:artikel:7:lid:9") is None
    assert bron("urn:bwb:BWBR0000001:id:divisie25") is None
    assert aanroepen == [("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "4:7"}),
                         ("get_lid", {"bwb_id": "BWBR0000001", "artikel": "7", "lid": "9"})]
    assert cm.brontekst_via(lambda tool, args: (_ for _ in ()).throw(RuntimeError("weg")))(ART) is None


def test_een_vindplaats_die_niet_op_te_halen_is_valt_terug_op_de_trace():
    events = [_eind("get_artikel", {"bwb_id": "BWBR0000001", "artikel": "7"}), _citaatblok(LID_TEKST, LID1)]
    [c] = cm.meet_beurt("E08", 1, "", events, lees=_lees, bron=lambda iri: None).citaten
    assert c.letterlijk is True
