"""Het meetscript van de regels-agent (bijlage A §7.1 en §7.4) op de eigen kleine set: alles goed, en een fout in de
verwachting zakt precies het veld dat ze raakt."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from eval import regels_meting as m

SET = Path(__file__).resolve().parents[2] / "eval" / "regelsets" / "klein.json"


def test_de_kleine_set_haalt_alle_grenzen(tmp_path):
    uitslag = m.meet(m.laad(SET))
    assert all(uitslag["goed_genoeg"].values())
    assert all(v["recall"] == 1.0 for v in uitslag["opstellen"]["velden"].values())
    assert uitslag["uitsluiting"]["kringen"]["recall"] == 1.0 and uitslag["model"] is False
    assert m.main([str(SET), "--naar", str(tmp_path)]) == 0
    assert "## Opstellen (per veld)" in (tmp_path / "meting.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(("pad", "waarde", "veld"), [
    (("regels", 0, "invoer"), ["percentage", "belastingschuld"], "invoer"),     # de volgorde telt
    (("regels", 1, "soort"), "rekenregel", "soort"),
    (("regels", 0, "gevallen"), 2, "gevallen"),
])
def test_een_afwijking_raakt_alleen_haar_veld(pad, waarde, veld):
    data = copy.deepcopy(m.laad(SET))
    data["verwacht"][pad[0]][pad[1]][pad[2]] = waarde
    velden = m.meet(data)["opstellen"]["velden"]
    assert velden[veld]["recall"] == 0.75
    assert all(v["recall"] == 1.0 for k, v in velden.items() if k != veld)


def test_een_gemist_gat_en_een_gemiste_drager():
    data = copy.deepcopy(m.laad(SET))
    data["verwacht"]["gaten"].append({"code": "geen_invoer", "waar": "e1"})
    data["verwacht"]["dragers"]["tijdsaanduiding"].append("e99")
    uitslag = m.meet(data)
    assert uitslag["gaten"]["recall"] == 0.75 and uitslag["gaten"]["gemist"] == [["geen_invoer", "e1"]]
    assert uitslag["dragers"]["tijdsaanduiding"]["recall"] == 0.5
    assert uitslag["goed_genoeg"] == {"inventaris": False, "opstellen": True, "volledigheidstoets": False}


def test_een_set_zonder_schema_weigert_het(tmp_path):
    p = tmp_path / "x.json"
    p.write_text('{"dossier": {}}', encoding="utf-8")
    with pytest.raises(ValueError):
        m.laad(p)
