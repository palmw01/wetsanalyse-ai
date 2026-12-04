"""Procestaal boven een scheidingslijn is geen antwoord (nameting #1274, K07)."""
from __future__ import annotations

import pytest

from agent.narratie import zonder_aanloop


def test_procestaal_boven_een_scheidingslijn_gaat_eraf():
    tekst = ("Nu heb ik de letterlijke tekst van alinea 148. Ik kan het antwoord nu opbouwen.\n\n---\n\n"
             "**Twee lagen van bestuurdersaansprakelijkheid**\n\nDe Kamerstukken onderscheiden twee lagen.")
    antwoord, aanloop = zonder_aanloop(tekst)
    assert antwoord.startswith("**Twee lagen") and aanloop.startswith("Nu heb ik")


@pytest.mark.parametrize("tekst", [
    "**Kort antwoord**\n\n---\n\nArtikel 36 regelt de aansprakelijkheid.",               # een kop, geen procestaal
    'De wet zegt "ik heb het recht" niet.\n\n---\n\nVerder.',                           # een citaat
    "Artikel 36 regelt de hoofdelijke aansprakelijkheid van bestuurders.\n\n---\n\nMeer.",  # geen eerste persoon
    "Ik heb dit gelezen. Zonder scheidingslijn blijft alles staan.",
])
def test_zonder_procestaal_of_zonder_lijn_blijft_de_tekst(tekst):
    assert zonder_aanloop(tekst) == (tekst, "")


def test_procestaal_in_de_eerste_persoon_met_een_aanhaling_gaat_eraf():
    """Hermeting spoor X, BK-07: de aanloop noemde een arrest tussen aanhalingstekens en bleef boven het antwoord staan."""
    tekst = ('HR 2022:526 staat alleen in de gelezen tekst; ik haal dat arrest niet zelf op maar verwijs er hieronder naar '
             'als "het arrest dat de Hoge Raad noemt". Nu stel ik het volledige antwoord op.\n\n---\n\n'
             "**Structuur van het boetehoofdstuk**\n\nAfdeling 1 bevat twee paragrafen.")
    antwoord, aanloop = zonder_aanloop(tekst)
    assert antwoord.startswith("**Structuur") and aanloop.startswith("HR 2022:526")


def test_een_citaat_in_de_kop_zonder_eerste_persoon_blijft():
    """Procestaal ("laat me") met een citaat, maar niet in de eerste persoon: het citaat kan het antwoord dragen."""
    tekst = 'Artikel 67q bepaalt "indien nieuwe bezwaren bekend zijn geworden". Laat me dat uitleggen.\n\n---\n\nVerder.'
    assert zonder_aanloop(tekst) == (tekst, "")
