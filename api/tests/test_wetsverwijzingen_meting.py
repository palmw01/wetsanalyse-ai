"""De meting van X1a (`scripts/meet_wetsverwijzingen.py`): de set is bruikbaar, de maten rekenen goed, en de meting draait
van begin tot eind op SQLite, door de echte verwerking van de api (zonder de openbare PDF's: geen netwerk)."""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

_PAD = Path(__file__).resolve().parent.parent / "scripts" / "meet_wetsverwijzingen.py"
_spec = importlib.util.spec_from_file_location("meet_wetsverwijzingen", _PAD)
meting = importlib.util.module_from_spec(_spec)
sys.modules["meet_wetsverwijzingen"] = meting
_spec.loader.exec_module(meting)


def test_de_set_is_bruikbaar():
    s = meting.laad()
    assert meting.vormfouten(s) == []
    for label in s["labels"]:
        doc = s["documenten"][label["doc"]]
        if doc.get("paginas"):
            assert meting.spans(doc["paginas"][label["pagina"] - 1], label), label
    # `niet_in_regeling` (X1c) kwam na de meting van X1a; de tests van X1c en de ketenmeting dragen die status.
    assert {lab["status"] for lab in s["labels"]} == set(meting.dv.STATUSSEN) - {meting.dv.NIET_IN_REGELING}, \
        "elke status van X1a heeft labels"


def test_vormfouten_noemen_wat_niet_klopt():
    s = copy.deepcopy(meting.laad())
    s["labels"] += [{"doc": "bestaat-niet", "pagina": 1, "tekst": "x", "status": "in_graaf", "bwb_id": "BWBR1"},
                    {"doc": "memo", "pagina": 1, "tekst": "", "status": "raar"},
                    {"doc": "memo", "pagina": 1, "tekst": "x", "status": "vervallen"}]
    fouten = "\n".join(meting.vormfouten(s))
    for stuk in ("onbekend document bestaat-niet", "onbekende status raar", "geen tekst", "vervallen zonder bwb_id"):
        assert stuk in fouten


def test_de_maten():
    s = {"labels": [
        {"doc": "d", "pagina": 1, "tekst": "artikel 1 van de Wet a", "bwb_id": "BWBR1", "artikel": "1", "lid": "2",
         "status": "in_graaf"},
        {"doc": "d", "pagina": 1, "tekst": "artikel 2 Wb", "bwb_id": "BWBR2", "artikel": "2", "lid": None,
         "status": "in_graaf"},
        {"doc": "d", "pagina": 1, "tekst": "artikel 3", "bwb_id": None, "artikel": "3", "lid": None,
         "status": "onbekend"},
    ]}
    tekst = "artikel 1 van de Wet a, artikel 2 Wb, artikel 3 en artikel 4 Wc."

    def rij(start, eind, bwb, artikel, lid, status, bron):
        return {"pagina": 1, "start": start, "eind": eind, "bwb_id": bwb, "artikel": artikel, "lid": lid,
                "status": status, "bron_iri": bron}

    rijen = {"d": [rij(0, 22, "BWBR1", "1", "", "in_graaf", "urn:bwb:BWBR1:artikel:1"),  # goed, minder precies
                   rij(24, 36, "BWBR9", "2", "", "in_graaf", "urn:bwb:BWBR9:artikel:2"),  # verkeerde regeling
                   rij(38, 47, "", "3", "", "onbekend", ""),
                   rij(51, 63, "BWBR3", "4", "", "onbekend", "")]}  # zonder label, zonder bronnode
    u = meting.vergelijk(s, rijen, {"d": [tekst]})
    assert u["herkenning"] == {"herkend": 4, "labels": 3, "geraakt": 3, "precisie": 0.75, "recall": 1.0}
    assert (u["koppeling"]["precisie"], u["koppeling"]["recall"], u["koppeling"]["exact_met_lid"]) == (0.5, 0.5, 0)
    assert (u["streng"]["met_bwb"], u["streng"]["goed"]) == (3, 1)
    assert u["status"]["goed"] == 3 and u["gemist"] == []
    assert "Fout gekoppeld" in meting.rapport(u)
    assert meting.koppeling_klopt({"bwb_id": "BWBR1", "artikel": "1", "lid": "3"}, s["labels"][0]) is False


def test_de_meting_zonder_extern_haalt_de_poort(capsys, tmp_path):
    assert meting.main(["--zonder-extern", "--uit", str(tmp_path)]) == 0
    u = json.loads((tmp_path / "uitslagen.json").read_text(encoding="utf-8"))
    assert u["koppeling"]["precisie"] >= meting.DREMPEL
    assert "Meting X1a" in capsys.readouterr().out


def test_een_onbruikbare_set_stopt_de_meting(tmp_path, capsys):
    s = json.loads(meting.SET.read_text(encoding="utf-8"))
    s["labels"].append({"doc": "bestaat-niet", "pagina": 1, "tekst": "x", "status": "onbekend"})
    pad = tmp_path / "set.json"
    pad.write_text(json.dumps(s), encoding="utf-8")
    assert meting.main(["--set", str(pad), "--zonder-extern"]) == 2
