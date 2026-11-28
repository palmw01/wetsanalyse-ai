"""SRU-discovery: paginering op `numberOfRecords`, en de toestand die vandaag geldt."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import Settings
from app.downloader import BwbDownloader, DownloadError


def _record(datum: str) -> str:
    return (
        '<sru:record><gzd:gzd><bwb:locatie_toestand>https://x/BWBR1_' + datum + '_0.xml</bwb:locatie_toestand>'
        '<bwb:geldigheidsperiode_startdatum>' + datum + '</bwb:geldigheidsperiode_startdatum>'
        '</gzd:gzd></sru:record>'
    )


def _antwoord(totaal: int, data: list[str]) -> bytes:
    return (
        '<sru:searchRetrieveResponse xmlns:sru="http://docs.oasis-open.org/ns/search-ws/sruResponse"'
        ' xmlns:gzd="http://standaarden.overheid.nl/sru" xmlns:bwb="http://standaarden.overheid.nl/bwb/terms/">'
        f'<sru:numberOfRecords>{totaal}</sru:numberOfRecords><sru:records>'
        + "".join(_record(d) for d in data) + '</sru:records></sru:searchRetrieveResponse>'
    ).encode()


class _Antwoord:
    def __init__(self, inhoud: bytes) -> None:
        self.content, self.status_code = inhoud, 200


class _Sessie:
    """Geeft per `startRecord` een pagina terug."""

    def __init__(self, paginas: dict[int, bytes]) -> None:
        self.paginas, self.headers, self.starts = paginas, {}, []

    def get(self, url, params=None, timeout=None):
        start = int(params["startRecord"])
        self.starts.append(start)
        return _Antwoord(self.paginas[start])


def _downloader(sessie: _Sessie, tmp_path: Path) -> BwbDownloader:
    return BwbDownloader(Settings.from_env(env_file=tmp_path / "geen.env"), session=sessie)


def test_pagineert_tot_numberofrecords(tmp_path: Path) -> None:
    sessie = _Sessie({1: _antwoord(3, ["2020-01-01", "2021-01-01"]), 3: _antwoord(3, ["2022-01-01"])})
    toestanden = _downloader(sessie, tmp_path).discover_toestanden("BWBR1")
    assert sessie.starts == [1, 3]
    assert [t.geldig_vanaf for t in toestanden] == ["2020-01-01", "2021-01-01", "2022-01-01"]


def test_een_pagina_als_alles_binnen_is(tmp_path: Path) -> None:
    sessie = _Sessie({1: _antwoord(2, ["2020-01-01", "2021-01-01"])})
    assert len(_downloader(sessie, tmp_path).discover_toestanden("BWBR1")) == 2
    assert sessie.starts == [1]


def test_geen_toestanden_is_een_fout(tmp_path: Path) -> None:
    with pytest.raises(DownloadError):
        _downloader(_Sessie({1: _antwoord(0, [])}), tmp_path).discover_toestanden("BWBR1")


def test_toekomstige_toestand_telt_niet(tmp_path: Path) -> None:
    sessie = _Sessie({1: _antwoord(3, ["2026-01-01", "2026-10-01", "2027-01-01"])})
    gekozen = _downloader(sessie, tmp_path).latest_toestand("BWBR1", peildatum="2026-12-15")
    assert gekozen.geldig_vanaf == "2026-10-01"


def test_alleen_toekomst_geeft_de_eerste(tmp_path: Path) -> None:
    sessie = _Sessie({1: _antwoord(2, ["2027-01-01", "2028-01-01"])})
    gekozen = _downloader(sessie, tmp_path).latest_toestand("BWBR1", peildatum="2026-12-15")
    assert gekozen.geldig_vanaf == "2027-01-01"
