"""`eval.vergelijk_rapporten`: de Markdown en het programma, op een vaste vergelijking (geen model)."""
from __future__ import annotations

import json

from eval import vergelijk_rapporten as vr

V = {"voor_git": "a" * 40, "na_git": "b" * 40, "casussen": "v1",
     "metrics": {"micro_f1": {"voor": 0.5, "na": 0.6, "delta": 0.1, "binnen_spreiding": False},
                 "macro_f1": {"voor": None, "na": None, "delta": None, "binnen_spreiding": None}},
     "per_klasse": {"Rechtssubject": {"f1_voor": {"min": 0.5, "max": 0.7}, "f1_na": None, "f1_binnen_spreiding": True,
                                      "ankerdekking_voor": None, "ankerdekking_na": {"min": 1.0, "max": 1.0},
                                      "ankerdekking_binnen_spreiding": None}},
     "elementen": {"c1:3-12": {"tekst": "ontvanger", "voor": None, "na": {"klassen": ["Rechtssubject"], "geel": False}}}}


def test_de_markdown():
    md = vr.markdown(V)
    assert md.startswith("Voor `aaaaaaa` → na `bbbbbbb`, casussen `v1`.")
    assert "| micro_f1 | 50% | 60% | 10% | **buiten spreiding** |" in md
    assert "| macro_f1 | – | – | – | – |" in md
    assert "| Rechtssubject | 50–70% | – | binnen spreiding | – | 100–100% | – |" in md
    assert "| c1:3-12 | ontvanger | – | {'klassen': ['Rechtssubject'], 'geel': False} |" in md
    assert "| plek |" not in vr.markdown({**V, "elementen": {}})


def test_als_programma(monkeypatch, tmp_path, capsys):
    voor, na = tmp_path / "voor.json", tmp_path / "na.json"
    voor.write_text("{}", encoding="utf-8")
    na.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(vr, "veilig_pad", lambda p: p)
    monkeypatch.setattr("sys.argv", ["vergelijk_rapporten", str(voor), str(na)])
    assert vr.main() == 2 and "niet vergelijkbaar" in capsys.readouterr().out
    monkeypatch.setattr(vr, "vergelijk", lambda a, b: V)
    md, js = tmp_path / "v.md", tmp_path / "v.json"
    monkeypatch.setattr("sys.argv", ["vergelijk_rapporten", str(voor), str(na), "--md", str(md), "--json", str(js)])
    assert vr.main() == 0
    assert md.read_text(encoding="utf-8") == vr.markdown(V)
    assert json.loads(js.read_text(encoding="utf-8")) == V
