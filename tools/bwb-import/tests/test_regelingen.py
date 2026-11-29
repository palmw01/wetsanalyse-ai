"""De vaste lijst met regelingen (`app/regelingen.txt`) en de vereniging met de args van de job.

De lijst staat in het image, niet in de bicep: een bicep-param komt pas binnen bij een infra-deploy. De import, de
droogloop en de graafwacht krijgen dezelfde lijst (`main.te_importeren`), anders ziet de wacht een regeling uit de lijst
nooit als verlies, of juist bij elke peiling.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import main as main_module
from app import regelingen
from app.main import ImportResult

WORTEL = Path(__file__).resolve().parents[3]
BICEP = WORTEL / "deploy" / "azure" / "main.bicep"


def _bicep_ids() -> list[str]:
    blok = re.search(r"(?s)param bwbIds array = \[(.*?)\]", BICEP.read_text(encoding="utf-8")).group(1)
    return re.findall(r"'(BWB[RV]\d{7})'", blok)


def test_de_vaste_lijst_is_geldig_en_bevat_wat_de_bicep_noemt():
    """De bicep blijft ongewijzigd; wat hij de job meegeeft, staat ook in de lijst, zodat de lijst de canonieke is."""
    vast = regelingen.vaste_lijst()
    assert len(vast) == len(set(vast)) >= 22
    assert set(_bicep_ids()) <= set(vast)


def test_een_fout_in_de_lijst_is_een_fout(tmp_path: Path):
    pad = tmp_path / "regelingen.txt"
    pad.write_text("# kop\nBWBR0002320  # AWR\n\nBWBR0002320\n", encoding="utf-8")
    with pytest.raises(regelingen.OngeldigeLijst, match="staat er al"):
        regelingen.vaste_lijst(pad)
    pad.write_text("BWBR0002320\nAWR\n", encoding="utf-8")
    with pytest.raises(regelingen.OngeldigeLijst, match="regel 2"):
        regelingen.vaste_lijst(pad)


def test_de_vereniging_houdt_de_volgorde_en_laat_geen_dubbelen():
    assert regelingen.samen(["A", "B"], ["B", "C", "A", "D"]) == ["A", "B", "C", "D"]
    assert regelingen.samen(["A"], []) == ["A"]


@pytest.fixture
def _met_lijst(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("BWB_VASTE_LIJST", "true")
    monkeypatch.setattr(regelingen, "vaste_lijst", lambda pad=regelingen.BESTAND: ["BWBR0002320", "BWBR0004770"])


def _nep_import(gedraaid: list[list[str]]):
    def nep(bwb_ids, settings, **_opties):
        gedraaid.append(list(bwb_ids))
        return [ImportResult(bwb_id=b, ok=True, overzicht=None) for b in bwb_ids]
    return nep


def test_de_import_krijgt_de_lijst_plus_de_args(monkeypatch: pytest.MonkeyPatch, _met_lijst):
    gedraaid: list[list[str]] = []
    monkeypatch.setattr(main_module, "run_imports", _nep_import(gedraaid))
    monkeypatch.setattr(main_module, "_print_overzicht", lambda o: None)
    main_module.main(["BWBR0004770", "BWBR0005537"])
    assert gedraaid == [["BWBR0002320", "BWBR0004770", "BWBR0005537"]]
    gedraaid.clear()
    main_module.main([])
    assert gedraaid == [["BWBR0002320", "BWBR0004770"]]


def test_de_graafwacht_peilt_dezelfde_vereniging(monkeypatch: pytest.MonkeyPatch, _met_lijst):
    """Een regeling die alleen in de lijst staat, telt bij de peiling mee: ontbreekt ze, dan importeert de wacht."""
    gepeild: list[list[str]] = []
    monkeypatch.setattr(main_module, "maak_writer", lambda settings: SimpleNamespace(
        graaf_is_compleet=lambda ids: gepeild.append(list(ids)) or True))
    monkeypatch.setattr(main_module, "run_imports", lambda *a, **k: pytest.fail("er is onnodig geïmporteerd"))
    assert main_module.main(["BWBR0005537", "--alleen-bij-verlies"]) == 0
    assert gepeild == [["BWBR0002320", "BWBR0004770", "BWBR0005537"]]


def test_zonder_vaste_lijst_alleen_de_genoemde(monkeypatch: pytest.MonkeyPatch):
    gedraaid: list[list[str]] = []
    monkeypatch.setattr(main_module, "run_imports", _nep_import(gedraaid))
    monkeypatch.setattr(main_module, "_print_overzicht", lambda o: None)
    main_module.main(["BWBR0005537"])
    main_module.main([])
    assert gedraaid == [["BWBR0005537"], ["BWBR0004770"]]
