"""Configuratie voor de BWB-import, geladen uit omgeving/.env.

Geen globale state: ``Settings.from_env()`` bouwt een onveranderlijk
configuratie-object dat expliciet wordt doorgegeven aan de componenten.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from bronmodel.bwb import SCHEMAS
from dotenv import load_dotenv

from .dekking import STANDAARD_DREMPEL
from .rdf_vocab import DEFAULT_BASE_IRI, DEFAULT_ONTOLOGY_IRI

logger = logging.getLogger(__name__)

# Wortel van het project (bwb-import/), onafhankelijk van de werkdirectory.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Officiële endpoints van het Basiswettenbestand (geverifieerd).
DEFAULT_SRU_BASE_URL = "https://zoekservice.overheid.nl/sru/Search"


def _as_bool(value: str | None, *, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "ja", "yes", "on"}


def _as_float(value: str | None, *, default: float) -> float:
    """Getal uit de omgeving; onleesbaar valt terug op de default MET een waarschuwing.

    Die waarschuwing is het punt. Stilzwijgend op 0 vallen zou een controle uitzetten door een
    tikfout in de bicep — het enige faalgedrag dat een drempel niet mag hebben, want dan denk je
    dat je bewaakt wordt terwijl er niets meet.
    """
    if value is None or not value.strip():
        return default
    try:
        return float(value.strip())
    except ValueError:
        logger.warning(
            "Onleesbare numerieke instelling %r; val terug op %s", value, default
        )
        return default


@dataclass(frozen=True, slots=True)
class Settings:
    """Onveranderlijke runtime-configuratie."""

    data_dir: Path
    schemas_dir: Path
    default_bwb_id: str
    sru_base_url: str
    validate_xsd: bool
    detect_tekstuele_refs: bool
    import_wti: bool
    graphdb_url: str
    graphdb_repository: str
    graphdb_user: str | None
    graphdb_password: str | None
    graphdb_base_iri: str
    graphdb_ontology_iri: str
    # Ondergrens voor de tekstdekking (graaf/bron). Onder deze waarde eindigt de import met een
    # foutcode, zodat een dip zich meldt in plaats van in de logs te blijven staan. 0 = uit — de
    # ontsnapping voor een regeling die legitiem lager meet.
    min_dekking: float = STANDAARD_DREMPEL
    # Route 4 van de definities (`ToestandParser(aanduiding=)`): "… wordt aangeduid als X" en "(hierna: X)". Standaard
    # uit (plan bronselectie Termijnen, stap 6); aan verandert de graaf bij de volgende import.
    definitie_aanduiding: bool = False
    # De vaste lijst (`app/regelingen.txt`) hoort altijd bij de run; de args komen erbij. Uit alleen voor een run met
    # precies de genoemde regelingen (lokaal, de tests): `BWB_VASTE_LIJST=false`.
    vaste_lijst: bool = True

    @classmethod
    def from_env(cls, *, env_file: Path | None = None) -> Settings:
        """Laad instellingen uit ``.env`` (indien aanwezig) en omgeving."""
        load_dotenv(dotenv_path=env_file or (PROJECT_ROOT / ".env"))

        data_dir = Path(os.getenv("BWB_DATA_DIR", str(PROJECT_ROOT / "data")))
        schemas_dir = Path(os.getenv("BWB_SCHEMAS_DIR", str(SCHEMAS)))

        return cls(
            data_dir=data_dir,
            schemas_dir=schemas_dir,
            default_bwb_id=os.getenv("BWB_DEFAULT_ID", "BWBR0004770"),
            sru_base_url=os.getenv("BWB_SRU_URL", DEFAULT_SRU_BASE_URL),
            validate_xsd=_as_bool(os.getenv("BWB_VALIDATE_XSD"), default=True),
            detect_tekstuele_refs=_as_bool(os.getenv("BWB_DETECT_TEKSTUELE_REFS"), default=True),
            import_wti=_as_bool(os.getenv("BWB_IMPORT_WTI"), default=False),
            graphdb_url=os.getenv("GRAPHDB_URL", "http://localhost:7200"),
            graphdb_repository=os.getenv("GRAPHDB_REPOSITORY", "inning"),
            graphdb_user=os.getenv("GRAPHDB_USER") or None,
            graphdb_password=os.getenv("GRAPHDB_PASSWORD") or None,
            graphdb_base_iri=os.getenv("GRAPHDB_BASE_IRI", DEFAULT_BASE_IRI),
            graphdb_ontology_iri=os.getenv("GRAPHDB_ONTOLOGY_IRI", DEFAULT_ONTOLOGY_IRI),
            min_dekking=_as_float(os.getenv("BWB_MIN_DEKKING"), default=STANDAARD_DREMPEL),
            definitie_aanduiding=_as_bool(os.getenv("BWB_DEFINITIE_AANDUIDING"), default=False),
            vaste_lijst=_as_bool(os.getenv("BWB_VASTE_LIJST"), default=True),
        )
