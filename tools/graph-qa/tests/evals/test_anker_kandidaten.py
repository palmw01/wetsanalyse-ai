"""Het meetscript van de kandidaten bij een omschreven bepaling (`eval/anker_kandidaten.py`), zonder graaf."""
from __future__ import annotations

import json

from eval import anker_kandidaten as ak

CASUS = {"casus_id": "BK-X", "vraag": "het artikel over uitstel in de Iw", "anker": {"bron": "urn:bwb:B:artikel:25"}}


def _a(id_: str, soort: str) -> dict[str, str]:
    return {"id": id_, "label": id_, "soort": soort, "toestand": ""}


def test_anker_kandidaat_of_niet():
    assert ak.beoordeel(CASUS, [_a("urn:bwb:B:artikel:25", "bepaling")])["uitkomst"] == "anker"
    u = ak.beoordeel(CASUS, [_a("urn:bwb:B", "regeling"), _a("urn:bwb:B:artikel:26", "kandidaat"),
                             _a("urn:bwb:B:artikel:25", "kandidaat")])
    assert (u["uitkomst"], u["plek"], u["ankers"]) == ("kandidaat", 2, ["urn:bwb:B"])
    assert ak.beoordeel(CASUS, [])["uitkomst"] == "niet"
    assert "| BK-X | B:artikel:25 | kandidaat (2) | B:artikel:26; B:artikel:25 |" in ak.rapport([u])


def test_main_schrijft_de_meting(monkeypatch, tmp_path):
    from agent import anker
    from agent.adapters import graphdb_graph

    class Graaf:
        gesloten = False

        def close(self):
            Graaf.gesloten = True

    monkeypatch.setattr(graphdb_graph, "make_graph", lambda settings: Graaf())
    monkeypatch.setattr(ak, "laad_set", lambda: {"casussen": [CASUS]})
    monkeypatch.setattr(anker, "herken", lambda vraag, graph: [anker.Anker("urn:bwb:B:artikel:25", "x", "kandidaat", "")])
    ak.main(["--naar", str(tmp_path)])
    [u] = json.loads((tmp_path / "uitslagen.json").read_text(encoding="utf-8"))
    assert (u["uitkomst"], u["plek"]) == ("kandidaat", 1) and Graaf.gesloten
    assert "kandidaat (1)" in (tmp_path / "rapport.md").read_text(encoding="utf-8")
