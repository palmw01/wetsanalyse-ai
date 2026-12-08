"""Hermeting spoor X, BK-07: een artikel dat de uitleg noemt zonder passage, maar waarvan de tekst gelezen is (of dat een
gelezen bepaling noemt), krijgt zijn passage van de code (`duiding.uit_gelezen_tekst`). Wat niet gelezen is, blijft een
weigering, met alleen dat artikel erin."""
from __future__ import annotations

import json

import pytest

from agent.sjablonen import Onvulbaar, vul
from agent.sjablonen.duiding import MAX_AANVULLEN, uit_gelezen_tekst
from tests.sjablonen.test_sjablonen import TIEN_2, ZIN_29, duiding, tien


def _citaten(a):
    return [c for b in a.blokken if b.soort == "citaten" for c in b.items]


def test_een_niet_gelezen_artikel_blijft_een_weigering_met_alleen_dat_artikel():
    with pytest.raises(Onvulbaar) as fout:
        vul("antwoord_duiding", duiding(twijfel=["Ook artikel 29 Wet OB 1968 en artikel 77 Iw spelen mee."]),
            [tien(tekst=ZIN_29)])
    assert fout.value.code == "genoemd_onbekend"
    assert "artikel 77" in str(fout.value) and "artikel 29" not in str(fout.value)


def test_hoogstens_max_aanvullen_passages():
    rijen = {f"urn:bwb:BWBR0000001:artikel:{n}": {"tekst": f"Zie artikel {n + 100} van de wet. Meer tekst hier."}
             for n in range(1, MAX_AANVULLEN + 3)}
    trace = [("get_artikel", json.dumps({"status": "ok", "volledig": True, "aantal": len(rijen),
                                         "resultaten": [{"iri": k, **v} for k, v in rijen.items()]}))]
    los = [f"artikel {n + 100}" for n in range(1, MAX_AANVULLEN + 3)]
    from agent.sjablonen.vullen import bron_rijen
    citaten, rest, zonder = uit_gelezen_tekst(los, bron_rijen(trace), trace)
    assert len(citaten) == MAX_AANVULLEN and rest == los[MAX_AANVULLEN:] and zonder == []


def test_de_overgenomen_passage_telt_als_doel():
    a = vul("antwoord_duiding", duiding(twijfel=["Ook artikel 29 Wet OB 1968 speelt mee."]), [tien(tekst=ZIN_29)])
    assert TIEN_2 in {d.iri for d in a.doelen} and len(_citaten(a)) == 2
