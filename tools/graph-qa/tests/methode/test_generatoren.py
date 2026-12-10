"""De generatoren in `scripts/` als programma: `--check` op de repo, schrijven en de melding bij drift.

De drifttests per generator (`test_methode_drift.py`, `test_bronpakket.py`, de poorttests van de kopieën) toetsen de
inhoud; hier staat de werking van `main` zelf, die de poort alleen als `genereer_jas_klassen.py --check` draait. Een
generator die schrijft, schrijft hier naar een tijdelijke map: de repo verandert niet.
"""
from __future__ import annotations

import sys

import pytest

from scripts import (genereer_agentprofielen, genereer_begripverwachting, genereer_bronpakket, genereer_jas_klassen,
                     genereer_jas_relaties, genereer_operatoren, genereer_regelgaten,
                     genereer_startactiviteiten)

KOPIEEN = [  # (module, de constanten met een doelbestand)
    (genereer_begripverwachting, ("API_DOEL", "FRONTEND_DOEL")),
    (genereer_regelgaten, ("API_DOEL",)),
    (genereer_operatoren, ("API_DOEL",)),
    (genereer_jas_relaties, ("API_DOEL", "GRAPHQA_DOEL", "FRONTEND_DOEL")),
    (genereer_startactiviteiten, ("API_DOEL", "GRAPHQA_DOEL", "FRONTEND_DOEL")),
]


def test_de_check_van_de_poort_is_groen(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["genereer_jas_klassen.py", "--check"])
    assert genereer_jas_klassen.main() == 0
    assert "jas_klassen.py komt overeen met de skill-referentie." in capsys.readouterr().out


@pytest.mark.parametrize("module, doelen", KOPIEEN)
def test_een_kopie_schrijven_en_controleren(monkeypatch, tmp_path, capsys, module, doelen):
    monkeypatch.setattr(module, "WORTEL", tmp_path)
    for naam in doelen:
        monkeypatch.setattr(module, naam, tmp_path / f"{naam}.txt")
    assert module.main(["--check"]) == 1                      # nog niet geschreven
    fout = capsys.readouterr().err
    assert all(f"{naam}.txt loopt uit de pas" in fout for naam in doelen) and "Draai:" in fout
    assert module.main([]) == 0
    assert "bijgewerkt uit de skill." in capsys.readouterr().out
    assert module.main(["--check"]) == 0
    (tmp_path / f"{doelen[0]}.txt").write_text("met de hand bewerkt", encoding="utf-8")
    assert module.main(["--check"]) == 1


@pytest.mark.parametrize("module", [genereer_agentprofielen, genereer_bronpakket])
def test_een_python_kopie_schrijven_en_controleren(monkeypatch, tmp_path, capsys, module):
    monkeypatch.setattr(module, "DOEL", tmp_path / "doel.py")
    assert module.main(["--check"]) == 1
    assert module.main([]) == 0
    assert module.main(["--check"]) == 0
    capsys.readouterr()


@pytest.mark.parametrize("onderdeel", ["genereer_jas_relaties", "genereer_begripverwachting", "genereer_regelgaten",
                                       "genereer_operatoren",
                                       "genereer_startactiviteiten", "genereer_agentprofielen", "genereer_bronpakket"])
def test_een_afwijkend_onderdeel_maakt_de_check_rood(monkeypatch, onderdeel):
    from scripts import genereer_agentprofielen as _a, genereer_bronpakket as _b  # noqa: F401 – al geladen
    monkeypatch.setattr(sys, "argv", ["genereer_jas_klassen.py", "--check"])
    monkeypatch.setattr(sys.modules[f"scripts.{onderdeel}"], "main", lambda argv: 1)
    assert genereer_jas_klassen.main() == 1


def test_een_afwijkend_methodepakket_of_klassenblok_maakt_de_check_rood(monkeypatch, tmp_path, capsys):
    from scripts import genereer_methodepakket
    monkeypatch.setattr(sys, "argv", ["genereer_jas_klassen.py", "--check"])
    monkeypatch.setattr(genereer_methodepakket, "DOEL", tmp_path / "ontbreekt.py")
    assert genereer_jas_klassen.main() == 1
    assert "methodepakket.py wijkt af" in capsys.readouterr().err


def test_de_conceptdossiers_van_de_referentieset(monkeypatch, tmp_path, capsys):
    from scripts import render_jas_referentieset as r
    monkeypatch.setattr(sys, "argv", ["render_jas_referentieset.py", "--check"])
    assert r.main() == 0 and "gesynchroniseerd" in capsys.readouterr().out
    (tmp_path / "v1").mkdir()
    (tmp_path / "v1" / "cases.json").write_bytes((r.MAP / "v1" / "cases.json").read_bytes())
    monkeypatch.setattr(r, "MAP", tmp_path)
    assert r.main() == 1 and "Opnieuw genereren" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["render_jas_referentieset.py"])
    assert r.main() == 0
    monkeypatch.setattr(sys, "argv", ["render_jas_referentieset.py", "--check"])
    assert r.main() == 0


def test_het_blinde_formulier_schrijven(monkeypatch, tmp_path, capsys):
    from scripts import blind_formulier
    from scripts.blind_formulier import gegevens
    casus = gegevens()["casussen"][0]["id"]
    uit = tmp_path / "formulier.html"
    monkeypatch.setattr(blind_formulier, "veilig_pad", lambda p: uit)
    monkeypatch.setattr(sys, "argv", ["blind_formulier.py", "--uit", str(uit), "--casus", casus])
    assert blind_formulier.main() == 0
    assert "Formulier geschreven" in capsys.readouterr().out
    assert casus in uit.read_text(encoding="utf-8")


def test_ook_waarde_alleen_bij_een_klasse_met_een_begrip(tmp_path):
    """P28 (besluit V1): `ook_waarde` kan alleen bij een klasse die een begrip verwacht, en een onbekend veld is een fout."""
    import json

    bron = json.loads(genereer_begripverwachting.BRON.read_text(encoding="utf-8"))
    klasse = next(k for k, v in bron["klassen"].items() if v["verwacht"] != "begrip")
    fout = json.loads(json.dumps(bron))
    fout["klassen"][klasse]["ook_waarde"] = True
    pad = tmp_path / "fout.json"
    pad.write_text(json.dumps(fout), encoding="utf-8")
    with pytest.raises(ValueError, match="ook_waarde"):
        genereer_begripverwachting.lees(pad)
    fout = json.loads(json.dumps(bron))
    fout["klassen"][klasse]["verzonnen"] = 1
    pad.write_text(json.dumps(fout), encoding="utf-8")
    with pytest.raises(ValueError, match="onbekend veld"):
        genereer_begripverwachting.lees(pad)
