"""De virusscan van een eigen document (ADR-019 D6.3, plan fase 4, stap 4b): clamd via het INSTREAM-protocol.

clamd draait als eigen interne container app (`<appName>-clamav`, alleen bereikbaar binnen de omgeving) en de api praat
er over TCP mee (`CLAMAV_ADRES`, `host:poort`). Het protocol:

- `zINSTREAM\\0`, dan de bytes in stukken met elk een lengte van vier bytes (big-endian) ervoor, en een stuk van lengte
  nul als einde;
- clamd antwoordt met één regel: `stream: OK`, `stream: <signatuur> FOUND`, of `… ERROR` (bijvoorbeeld
  `INSTREAM size limit exceeded`, boven `StreamMaxLength`, standaard 25 MB).

**Fail-closed**: elke uitkomst behalve `schoon` weigert het document. Een scanner die niet antwoordt, een time-out of een
antwoord dat de module niet kent, laat niets door. Geen inhoud in de logregels, wel de signatuur.
"""
from __future__ import annotations

import asyncio
import logging
import struct
from dataclasses import dataclass

logger = logging.getLogger("wetsanalyse.documenten")

#: Zo groot is één stuk naar clamd (ruim onder de standaard `StreamMaxLength`).
STUK = 64 * 1024
#: Hoe lang de hele scan mag duren, inclusief verbinden.
TIMEOUT_S = 60.0

#: De uitkomsten, zoals ze in `documenten.virusscan` staan (hoogstens 16 tekens).
SCHOON = "schoon"
GEVONDEN = "gevonden"
TE_GROOT = "te_groot"
NIET_BEREIKBAAR = "niet_bereikbaar"
FOUT = "fout"
OVERGESLAGEN = "overgeslagen"


@dataclass(frozen=True)
class Uitkomst:
    stand: str
    #: De signatuur bij `gevonden` (bijv. `Eicar-Test-Signature`), anders leeg.
    signatuur: str = ""


def lees_antwoord(regel: bytes) -> Uitkomst:
    """Eén antwoord van clamd als uitkomst. Wat de module niet kent, is een fout (fail-closed)."""
    tekst = regel.rstrip(b"\0\r\n").decode("utf-8", "replace").strip()
    _, _, rest = tekst.partition(": ")
    rest = rest or tekst
    if rest == "OK":
        return Uitkomst(SCHOON)
    if rest.endswith(" FOUND"):
        return Uitkomst(GEVONDEN, rest.removesuffix(" FOUND").strip())
    if "size limit exceeded" in rest:
        return Uitkomst(TE_GROOT)
    return Uitkomst(FOUT)


def _host_poort(adres: str) -> tuple[str, int]:
    host, _, poort = adres.rpartition(":")
    if not host or not poort.isdigit():
        raise ValueError(f"CLAMAV_ADRES is geen host:poort: {adres!r}")
    return host, int(poort)


async def _scan(adres: str, inhoud: bytes) -> Uitkomst:
    host, poort = _host_poort(adres)
    lezer, schrijver = await asyncio.open_connection(host, poort)
    try:
        try:
            schrijver.write(b"zINSTREAM\0")
            for i in range(0, len(inhoud), STUK):
                stuk = inhoud[i:i + STUK]
                schrijver.write(struct.pack(">I", len(stuk)) + stuk)
                await schrijver.drain()
            schrijver.write(struct.pack(">I", 0))
            await schrijver.drain()
        except (BrokenPipeError, ConnectionResetError):
            pass  # clamd stopt met lezen boven zijn grens en zegt waarom; dat antwoord staat nog klaar
        antwoord = await lezer.read(4096)
        if not antwoord:
            raise ConnectionError("clamd sloot de verbinding zonder antwoord")
        return lees_antwoord(antwoord)
    finally:
        schrijver.close()
        try:
            await schrijver.wait_closed()
        except OSError:  # clamd sloot de verbinding al (bij een te groot bestand)
            pass


async def scan(adres: str, inhoud: bytes, timeout_s: float = TIMEOUT_S) -> Uitkomst:
    """Scan de bytes bij clamd op `adres`. Zonder adres: `overgeslagen` (de straat heeft geen scanner)."""
    if not adres:
        return Uitkomst(OVERGESLAGEN)
    try:
        return await asyncio.wait_for(_scan(adres, inhoud), timeout_s)
    except (OSError, asyncio.TimeoutError, ValueError):
        logger.warning("virusscan_niet_bereikbaar", extra={"categorie": "documenten"}, exc_info=True)
        return Uitkomst(NIET_BEREIKBAAR)
