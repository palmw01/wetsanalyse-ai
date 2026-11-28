"""Download van BWB-bronbestanden: toestand-XML en WTI.

De ``BwbDownloader`` ontdekt beschikbare toestanden via de SRU-zoekdienst en
haalt de gewenste toestand-XML op, met lokale caching. Een ``requests.Session``
wordt geïnjecteerd zodat de download-laag testbaar is.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import requests
from bronmodel.bwb.models import ToestandRef
from lxml import etree

from app.config import Settings

logger = logging.getLogger(__name__)

# Namespaces in het SRU-antwoord (geverifieerd).
_SRU_NS = {
    "sru": "http://docs.oasis-open.org/ns/search-ws/sruResponse",
    "gzd": "http://standaarden.overheid.nl/sru",  # NOSONAR: namespace-id, geen verbinding
    "dcterms": "http://purl.org/dc/terms/",
    "bwb": "http://standaarden.overheid.nl/bwb/terms/",  # NOSONAR: namespace-id, geen verbinding
}

#: Records per SRU-pagina, en een vangnet tegen een eindeloze paginering.
_SRU_PAGINA = 1000
_SRU_MAX_PAGINAS = 20


class DownloadError(RuntimeError):
    """Een download of discovery is mislukt."""


class BwbDownloader:
    """Haalt BWB-bronbestanden op met lokale caching."""

    def __init__(self, settings: Settings, session: requests.Session | None = None) -> None:
        self._settings = settings
        self._session = session or requests.Session()
        self._session.headers.setdefault("User-Agent", "bwb-import/0.1 (+legal-tech ETL)")

    # ----------------------------------------------------------------- discovery
    def discover_toestanden(self, bwb_id: str) -> list[ToestandRef]:
        """Vraag alle toestanden (versies) van een regeling op via SRU.

        De lijst is gesorteerd op geldigheidsstartdatum (oudste eerst).
        """
        logger.info("SRU-discovery voor %s", bwb_id)
        toestanden: list[ToestandRef] = []
        # Pagineren op `numberOfRecords`: met alleen de eerste pagina kan de nieuwste toestand stil ontbreken.
        start, gelezen = 1, 0
        for _ in range(_SRU_MAX_PAGINAS):
            root = self._sru_pagina(bwb_id, start)
            records = root.findall(".//gzd:gzd", _SRU_NS)
            for record in records:
                ref = self._parse_record(record, bwb_id)
                if ref is not None:
                    toestanden.append(ref)
            gelezen += len(records)
            totaal = root.findtext("sru:numberOfRecords", namespaces=_SRU_NS)
            if not records or not totaal or not totaal.strip().isdigit() or gelezen >= int(totaal):
                break
            start += len(records)
        else:
            raise DownloadError(f"SRU-discovery voor {bwb_id} overschrijdt {_SRU_MAX_PAGINAS} pagina's")

        if not toestanden:
            raise DownloadError(f"Geen toestanden gevonden voor {bwb_id}")

        # Twee toestanden met dezelfde ingangsdatum: de laatst zichtbaar gemaakte is de nieuwste (GR-15).
        toestanden.sort(key=lambda t: (t.geldig_vanaf or "", t.zicht_vanaf or ""))
        logger.info("%d toestanden gevonden voor %s", len(toestanden), bwb_id)
        return toestanden

    def _sru_pagina(self, bwb_id: str, start: int) -> etree._Element:
        params = {
            "operation": "searchRetrieve",
            "version": "2.0",
            "x-connection": "BWB",
            "maximumRecords": str(_SRU_PAGINA),
            "startRecord": str(start),
            "query": f"dcterms.identifier={bwb_id}",
        }
        # De SRU-dienst kan HTTP 406 teruggeven terwijl de body een valide
        # searchRetrieveResponse is; we beoordelen daarom de inhoud, niet de status.
        response = self._session.get(self._settings.sru_base_url, params=params, timeout=60)
        if not response.content:
            raise DownloadError(f"Lege SRU-respons voor {bwb_id} (HTTP {response.status_code})")
        try:
            return etree.fromstring(response.content)
        except etree.XMLSyntaxError as exc:  # pragma: no cover - defensief
            raise DownloadError(f"Onleesbare SRU-respons voor {bwb_id}: {exc}") from exc

    def _parse_record(self, gzd: etree._Element, bwb_id: str) -> ToestandRef | None:
        locatie = gzd.findtext(".//bwb:locatie_toestand", namespaces=_SRU_NS)
        if not locatie:
            return None
        return ToestandRef(
            bwb_id=bwb_id,
            locatie_toestand=locatie,
            geldig_vanaf=gzd.findtext(".//bwb:geldigheidsperiode_startdatum", namespaces=_SRU_NS),
            geldig_tot=gzd.findtext(".//bwb:geldigheidsperiode_einddatum", namespaces=_SRU_NS),
            zicht_vanaf=gzd.findtext(".//bwb:zichtperiode_startdatum", namespaces=_SRU_NS),
            locatie_wti=gzd.findtext(".//bwb:locatie_wti", namespaces=_SRU_NS),
        )

    def latest_toestand(self, bwb_id: str, *, peildatum: str | None = None) -> ToestandRef:
        """Geef de toestand die op `peildatum` (ISO, default vandaag) geldt: de laatste die dan al is ingegaan.

        BWB publiceert toestanden vooruit (een Belastingplan per 1 januari staat er in december al). Die tekst geldt nog
        niet en hoort niet als "de" regeling in de graaf. Is er nog geen enkele toestand ingegaan (een nieuwe regeling),
        dan de eerste.
        """
        toestanden = self.discover_toestanden(bwb_id)
        peil = peildatum or date.today().isoformat()
        geldend = [t for t in toestanden if (t.geldig_vanaf or "") <= peil]
        latest = geldend[-1] if geldend else toestanden[0]
        logger.info("Nieuwste toestand %s: geldig vanaf %s", bwb_id, latest.geldig_vanaf or "?")
        return latest

    # ------------------------------------------------------------------ download
    def download_toestand(self, bwb_id: str, ref: ToestandRef | None = None) -> Path:
        """Download (en cache) de toestand-XML. Gebruikt de nieuwste indien geen ref."""
        ref = ref or self.latest_toestand(bwb_id)
        target = self._cache_path(bwb_id, ref.locatie_toestand)
        return self._download_to(ref.locatie_toestand, target)

    def download_wti(self, ref: ToestandRef) -> Path | None:
        if not ref.locatie_wti:
            return None
        target = self._cache_path(ref.bwb_id, ref.locatie_wti)
        return self._download_to(ref.locatie_wti, target)

    def _cache_path(self, bwb_id: str, url: str) -> Path:
        return self._settings.data_dir / bwb_id / url.rsplit("/", 1)[-1]

    def _download_to(self, url: str, target: Path) -> Path:
        if target.exists() and target.stat().st_size > 0:
            logger.info("Cache-hit: %s", target)
            return target
        logger.info("Download %s -> %s", url, target)
        response = self._session.get(url, timeout=120)
        if response.status_code != 200 or not response.content:
            raise DownloadError(f"Download mislukt ({response.status_code}) voor {url}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(response.content)
        return target
