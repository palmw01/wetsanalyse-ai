"""De virusscan van een eigen document (ADR-019 D6.3, plan fase 4, stap 4b).

Een nep-clamd in het proces spreekt het INSTREAM-protocol: hij meldt de EICAR-teststring als gevonden, sluit boven een
grens zoals clamd met `INSTREAM size limit exceeded`, of zwijgt. Klaar als: de EICAR-testtekst wordt geweigerd, en een
scanner die er niet is of niet antwoordt, laat niets door (fail-closed).
"""
from __future__ import annotations

import asyncio
import struct

import pytest
from test_documenten import B, MEMO, client, klaar, tel  # noqa: F401 – `client` is een fixture

from app import virusscan

#: De standaard testtekst voor antivirus (EICAR): onschadelijk, en elke scanner meldt hem.
EICAR = rb"X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


class NepClamd:
    """Een clamd die INSTREAM leest. `grens`: boven zoveel bytes stopt hij met de fout van clamd; `zwijg`: geen antwoord."""

    def __init__(self, grens: int = 25 * 1024 * 1024, zwijg: bool = False) -> None:
        self.grens, self.zwijg, self.ontvangen = grens, zwijg, []

    async def _sessie(self, lezer: asyncio.StreamReader, schrijver: asyncio.StreamWriter) -> None:
        assert await lezer.readexactly(10) == b"zINSTREAM\0"
        data = b""
        while True:
            (lengte,) = struct.unpack(">I", await lezer.readexactly(4))
            if lengte == 0:
                break
            data += await lezer.readexactly(lengte)
            if len(data) > self.grens:
                schrijver.write(b"INSTREAM size limit exceeded. ERROR\0")
                await schrijver.drain()
                schrijver.close()
                return
        self.ontvangen.append(data)
        if self.zwijg:
            await asyncio.sleep(5)
        schrijver.write(b"stream: Eicar-Test-Signature FOUND\0" if EICAR in data else b"stream: OK\0")
        await schrijver.drain()
        schrijver.close()

    async def __aenter__(self) -> str:
        self.server = await asyncio.start_server(self._sessie, "127.0.0.1", 0)
        return f"127.0.0.1:{self.server.sockets[0].getsockname()[1]}"

    async def __aexit__(self, *_a) -> None:
        self.server.close()


async def _vrije_poort() -> str:
    """Een adres waar niets luistert."""
    server = await asyncio.start_server(lambda *_: None, "127.0.0.1", 0)
    poort = server.sockets[0].getsockname()[1]
    server.close()
    await server.wait_closed()
    return f"127.0.0.1:{poort}"


@pytest.mark.parametrize(("regel", "stand", "signatuur"), [
    (b"stream: OK\0", "schoon", ""),
    (b"stream: Eicar-Test-Signature FOUND\0", "gevonden", "Eicar-Test-Signature"),
    (b"INSTREAM size limit exceeded. ERROR\0", "te_groot", ""),
    (b"stream: Can't allocate memory ERROR\0", "fout", ""),
    (b"iets anders\0", "fout", ""),
])
def test_het_antwoord_van_clamd(regel, stand, signatuur):
    assert virusscan.lees_antwoord(regel) == virusscan.Uitkomst(stand, signatuur)


async def test_schoon_en_gevonden_over_het_protocol():
    nep = NepClamd()
    async with nep as adres:
        groot = MEMO + b"a" * (3 * virusscan.STUK)  # meer stukken: samen moeten ze het hele bestand zijn
        assert (await virusscan.scan(adres, groot)).stand == "schoon"
        assert nep.ontvangen[-1] == groot
        uitslag = await virusscan.scan(adres, MEMO + EICAR)
    assert (uitslag.stand, uitslag.signatuur) == ("gevonden", "Eicar-Test-Signature")


async def test_boven_de_grens_van_clamd_is_te_groot():
    async with NepClamd(grens=100 * 1024) as adres:
        assert (await virusscan.scan(adres, b"x" * (400 * 1024))).stand == "te_groot"


async def test_een_scanner_die_er_niet_is_of_zwijgt_is_niet_bereikbaar():
    assert (await virusscan.scan(await _vrije_poort(), MEMO)).stand == "niet_bereikbaar"
    async with NepClamd(zwijg=True) as adres:
        assert (await virusscan.scan(adres, MEMO, timeout_s=0.2)).stand == "niet_bereikbaar"
    assert (await virusscan.scan("geen-poort", MEMO)).stand == "niet_bereikbaar"


async def test_zonder_adres_overgeslagen():
    assert (await virusscan.scan("", MEMO)).stand == "overgeslagen"


# --- in de verwerking ---------------------------------------------------------------------------------------------

@pytest.fixture
def scanner(monkeypatch):
    from app.config import get_settings

    def zet(adres: str, timeout_s: float = 5.0) -> None:
        monkeypatch.setattr(get_settings(), "clamav_adres", adres)
        monkeypatch.setattr(get_settings(), "clamav_timeout_s", timeout_s)
    return zet


async def test_een_schoon_document_wordt_verwerkt(client, scanner):  # noqa: F811
    async with NepClamd() as adres:
        scanner(adres)
        doc = await klaar(client)
    assert (doc["status"], doc["virusscan"]) == ("klaar", "schoon")


async def test_de_eicar_testtekst_wordt_geweigerd_zonder_inhoud(client, scanner):  # noqa: F811
    async with NepClamd() as adres:
        scanner(adres)
        doc = await klaar(client, MEMO + EICAR)
    assert (doc["status"], doc["virusscan"]) == ("geweigerd", "gevonden")
    assert "malware" in doc["weigerreden"]
    assert await tel("document_bestanden", document_id=doc["id"]) == 0
    assert await tel("document_paginas", document_id=doc["id"]) == 0


async def test_een_scanner_die_er_niet_is_laat_niets_door(client, scanner):  # noqa: F811
    scanner(await _vrije_poort())
    doc = await klaar(client)
    assert (doc["status"], doc["virusscan"]) == ("geweigerd", "niet_bereikbaar")
    assert "niet bereikbaar" in doc["weigerreden"]
    assert await tel("document_paginas", document_id=doc["id"]) == 0


async def test_een_scanner_die_niet_antwoordt_laat_niets_door(client, scanner):  # noqa: F811
    async with NepClamd(zwijg=True) as adres:
        scanner(adres, timeout_s=0.2)
        doc = await klaar(client)
    assert (doc["status"], doc["virusscan"]) == ("geweigerd", "niet_bereikbaar")


async def test_te_groot_voor_de_scanner_wordt_geweigerd(client, scanner):  # noqa: F811
    async with NepClamd(grens=1024) as adres:
        scanner(adres)
        doc = await klaar(client)
    assert (doc["status"], doc["virusscan"]) == ("geweigerd", "te_groot")
    assert "te groot voor de virusscan" in doc["weigerreden"]


async def test_zonder_scanner_in_de_straat_overgeslagen(client):  # noqa: F811
    doc = await klaar(client)
    assert (doc["status"], doc["virusscan"]) == ("klaar", "overgeslagen")
