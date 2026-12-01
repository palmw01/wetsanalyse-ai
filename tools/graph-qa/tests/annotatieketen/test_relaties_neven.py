"""`relaties._NEVEN` (regel 14, het object van een subject): de nevenschikking tussen twee objecten, in lineaire tijd.

Het oude patroon `\\s*,?\\s+(?:of|en)\\s+$` liep kwadratisch op een lange reeks witruimte (Sonar `python:S8786`). Het
nieuwe moet op elke tussenruimte hetzelfde zeggen; het oude staat hier alleen als orakel.
"""
from __future__ import annotations

import itertools
import re
import time

import pytest

from agent.jas_pipeline import relaties as R

_OUD = re.compile(r"\s*,?\s+(?:of|en)\s+$", re.IGNORECASE)

# Tussenruimtes uit echte wettekst (AWR art. 50 lid 4, Iw 1990 art. 9) en de randen eromheen.
ECHT = [" of ", " en ", ", of ", ", en ", " OF ", " En ", "  of  ", ",of ", " , en ", "\nof\n", " of", "of ", " of\n",
        " en/of ", " dan wel ", " van ", " ", "", ",", " ,", ", ", " noch ", " of, ", " oof ", " ofen ", " eno ",
        " of ", "\tof\t", " ,, of ", " of de ", " en het "]


def _alle_korte():
    """Elke reeks van hoogstens vijf tekens uit de bouwstenen van het patroon."""
    for n in range(6):
        for t in itertools.product((" ", ",", "o", "f", "e", "n", "x"), repeat=n):
            yield "".join(t)


@pytest.mark.parametrize("tussen", ECHT)
def test_zelfde_uitkomst_op_echte_tussenruimte(tussen):
    voor = " " + tussen                   # zo roept `_object_van_subject` hem aan
    assert bool(R._NEVEN.fullmatch(voor)) == bool(_OUD.fullmatch(voor))


def test_zelfde_uitkomst_op_alle_korte_reeksen():
    verschil = [t for t in _alle_korte() if bool(R._NEVEN.fullmatch(" " + t)) != bool(_OUD.fullmatch(" " + t))]
    assert not verschil


def test_lineair_op_lange_witruimte():
    # Zonder 'of'/'en' aan het eind moet het patroon alle splitsingen afwijzen; lineair is dat milliseconden.
    lang = " " * 200_000 + "x"
    begin = time.perf_counter()
    assert R._NEVEN.fullmatch(lang) is None
    assert time.perf_counter() - begin < 0.5
