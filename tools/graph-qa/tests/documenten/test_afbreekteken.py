"""Een woord dat in een PDF aan het eind van een regel is afgebroken (meting 4d, 3 dec 2026).

PDFium zet het streepje om in U+FFFE en plakt de helften aan elkaar: "pachtover￾eenkomst". De canonieke tekst houdt
dat teken; de citaatcontrole en de plek van een passage lezen het als niets óf een streepje (besluit gebruiker 3 dec
2026). Op acceptatie keurde de controle beide citaten af: Lex schreef het woord met een zacht afbreekstreepje."""
from __future__ import annotations

import json

from bronmodel.extern import doc_id

from agent.annotatie import komt_letterlijk_voor
from agent.documenten import passages
from agent.grounding import check_grounding
from agent.tools import document_tools as dt

DOC = "3f2a9c1e-7b4d-4e8a-9c0f-1a2b3c4d5e6f"
TEKST = ("Hebt u de woning verpacht? Dan geeft u de WOZ￾waarde aan, tenzij u met de pachter een pachtover"
         "￾eenkomst hebt voor ten minste 12 jaar. De invorderings￾rente bedraagt 4,5 procent per jaar.")


def _trace() -> list[tuple[str, str]]:
    rij = {"vindplaats": doc_id(DOC, 1), "pagina": 1, "tekst": TEKST}
    return [(dt.LEZEN, json.dumps({"status": "ok", "resultaten": [rij]}, ensure_ascii=False))]


def test_een_afgebroken_woord_telt_aaneen_en_met_streepje() -> None:
    assert komt_letterlijk_voor(TEKST, "een pachtovereenkomst hebt voor ten minste 12 jaar")
    assert komt_letterlijk_voor(TEKST, "Dan geeft u de WOZ-waarde aan")
    # Zoals het model het overschreef: met een zacht afbreekstreepje, of met het teken zelf.
    assert komt_letterlijk_voor(TEKST, "De invorderings­rente bedraagt 4,5 procent per jaar.")
    assert komt_letterlijk_voor(TEKST, "De invorderings￾" "rente bedraagt 4,5 procent per jaar.")
    # Een ander woord blijft een ander woord.
    assert not komt_letterlijk_voor(TEKST, "een huurovereenkomst hebt voor ten minste 12 jaar")
    assert not komt_letterlijk_voor(TEKST, "De invorderingskosten bedragen 4,5 procent per jaar.")


def test_zonder_afbreekteken_verandert_er_niets() -> None:
    tekst = "De termijn is zes weken."
    assert komt_letterlijk_voor(tekst, "termijn is zes weken")
    assert not komt_letterlijk_voor(tekst, "termijn is zeven weken")


def test_het_citaat_is_gegrond_en_krijgt_zijn_plek() -> None:
    citaat = "tenzij u met de pachter een pachtovereenkomst hebt voor ten minste 12 jaar"
    antwoord = f'De notitie zegt (doc:{DOC}:p1): "{citaat}".'
    r = check_grounding(antwoord, _trace())
    assert r.niveau == "gegrond" and not r.niet_letterlijk
    start, eind = passages(antwoord, [citaat], _trace())[doc_id(DOC, 1)]
    assert [*TEKST][start:eind] == [*"tenzij u met de pachter een pachtover￾eenkomst hebt voor ten minste 12 jaar"]
