"""De opschoonregel voor een verwijderd eigen document (ADR-019 D8.2, plan fase 4, stap 4a)."""
from __future__ import annotations

from bronmodel.document_opschonen import PASSAGE_WEG, VERWIJDERD, raakt, schoon, zonder_alineas

DOC = "3f2a9c1e-7b4d-4e8a-9c0f-1a2b3c4d5e6f"
ANDER = "9e8d7c6b-5a49-4382-a716-151413121110"


def test_de_alinea_over_het_document_en_wat_ervan_erft_gaat_weg() -> None:
    tekst = (f"Paragraaf 4 zegt (doc:{DOC}:p3):\n\n"
             "\"Bij een kleine schuld verleent de medewerker uitstel voor ten hoogste acht maanden.\"\n\n"
             "- maximaal 8 maanden\n\n"
             "Artikel 25 van de Invorderingswet 1990 regelt het uitstel zelf.\n\n"
             f"De notitie (doc:{ANDER}:p1) zegt iets anders.")
    uit = zonder_alineas(tekst, DOC)
    assert uit == (f"{PASSAGE_WEG}\n\nArtikel 25 van de Invorderingswet 1990 regelt het uitstel zelf.\n\n"
                   f"De notitie (doc:{ANDER}:p1) zegt iets anders.")
    assert "acht maanden" not in uit and "8 maanden" not in uit


def test_de_alinea_ervoor_zonder_eigen_vindplaats_gaat_ook_weg() -> None:
    """Nameting acceptatie 2 dec 2026: "Het memo noemt de codenaam Zilverreiger-4711 …" stond vóór de alinea met de
    vindplaats, en bleef na verwijderen staan. Een alinea met een andere vindplaats ervoor blijft."""
    tekst = (f"Artikel 9 regelt de termijn.\n\nHet memo noemt de codenaam **Zilverreiger-4711** en negen werkdagen.\n\n"
             f"De relevante zin luidt letterlijk:\n\n\"Een verzoek met codenaam Zilverreiger-4711 …\" (doc:{DOC}:p1)\n\n"
             "Artikel 25 regelt het uitstel zelf.")
    uit = zonder_alineas(tekst, DOC)
    assert uit == f"Artikel 9 regelt de termijn.\n\n{PASSAGE_WEG}\n\nArtikel 25 regelt het uitstel zelf."
    assert "Zilverreiger" not in uit


def test_een_tekst_zonder_het_document_blijft_byte_gelijk() -> None:
    for tekst in ("Artikel 9 bepaalt de termijn.", f"Zie doc:{ANDER}:p2.", "", f"xdoc:{DOC}:p3"):
        assert zonder_alineas(tekst, DOC) == tekst
    assert zonder_alineas(f"Kort: doc:{DOC}", DOC) == PASSAGE_WEG


def test_schoon_door_berichten_toolresultaten_en_beelden() -> None:
    bericht = {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "t1",
         "content": f'{{"resultaten": [{{"kop": "[document {DOC} · p. 2]", "tekst": "geheim"}}]}}'},
        {"type": "tool_result", "tool_use_id": "t2", "content": [
            {"type": "text", "text": "{\"beeld\": 1}"},
            {"type": "image", "source": {"type": "documentpagina", "document": DOC, "pagina": 2}}]},
        {"type": "tool_result", "tool_use_id": "t3", "content": "Artikel 9: de termijn."}]}
    uit = schoon(bericht, DOC)
    assert uit["content"][0]["content"] == VERWIJDERD
    assert uit["content"][1]["content"][1] == {"type": "text", "text": VERWIJDERD}
    assert uit["content"][2] == bericht["content"][2]
    assert raakt(bericht, DOC) and not raakt(uit, DOC)
    assert schoon(("lees_document", f"[document {DOC} · p. 1] tekst"), DOC) == ("lees_document", VERWIJDERD)
    assert not raakt({"a": [1, "x", None]}, DOC)
