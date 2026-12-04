"""
Centrale configuratie: één gevalideerd Settings-model dat de omgeving één keer
inleest, zodat de rest van de code niet meer verspreid os.environ hoeft te raadplegen.

We gebruiken bewust een gewone pydantic BaseModel + from_env() i.p.v. pydantic-settings:
zelfde effect (validatie, één inleespunt), maar geen extra runtime-dependency.
De secrets zijn optioneel zodat import en /health blijven werken zonder volledige
config; de agent roept require_llm()/require_graph() aan zodra hij ze echt nodig heeft.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel


def _pakketversie() -> str:
    """De versie van deze agent, voor de herkomst bij een annotatie. Onbekend → lege string:
    liever geen versie dan een verzonnen versie."""
    try:
        from importlib.metadata import version

        return version("graph-qa")
    except Exception:
        return ""


def _read_secret(env: Mapping[str, str], name: str) -> str | None:
    """Lees een secret: eerst `<NAME>_FILE` (host-bestand, Docker-conventie), anders `<NAME>`."""
    path = env.get(name + "_FILE")
    if path:
        try:
            return Path(path).read_text(encoding="utf-8").strip()
        except OSError:
            return None
    return env.get(name)


class Settings(BaseModel):
    # GraphDB MCP
    graphdb_mcp_url: str = ""                  # verplicht; zie require_graph()
    graphdb_token: str | None = None
    repository_id: str = "inning"
    graphdb_sparql_tool: str = "sparql_query"  # naam van de SPARQL-tool op de MCP-server
    similarity_index: str = ""                 # GraphDB similarity-index voor semantic_search; leeg = uit
    # Bronconnectors (ADR-013). Uit tot de straat ze aanzet; de toollaag biedt een uitgezette connector niet aan.
    connector_kamerstukken: bool = False
    kamerstukken_sru_url: str = "https://repository.overheid.nl/sru"
    connector_rechtspraak: bool = False
    connector_bekendmakingen: bool = False
    connector_kennisgroepen: bool = False
    connector_wetgeving_live: bool = False

    # LLM (Azure AI Foundry / Anthropic)
    azure_foundry_api_key: str | None = None
    azure_foundry_base_url: str | None = None
    llm_model: str = "claude-sonnet-4-6"
    # Model per ROL. Leeg = `llm_model`, dus zonder deze env-vars draait alles op één model.
    #
    # De rollen in deze keten verschillen sterk in wat ze vragen: de router-knop draait de voorstellen van
    # het werkgebied samenstellen (`nodes/werkgebied.py`; tot ADR-016 §A7 ook de supervisor). De ophaal-agent zoekt een bepaling op met getypeerde tools. Dat is ander
    # werk dan het JAS-oordeel van de classifier en de gerichte reviewer – en dáár mag je niet op
    # besparen: die twee blijven bewust op `llm_model`, zonder eigen knop, zodat niemand ze per
    # ongeluk degradeert. Een goedkopere reviewer degradeert precies het oordeel waarvoor hij bestaat.
    #
    # De ophaal-agent is de gevaarlijkste om te verlagen: kiest hij de verkeerde bepaling, dan is
    # alles daarna brongetrouw én verkeerd, en dat ziet de jurist niet. Verlaag hem pas na meting
    # met `eval/run_eval.py`.
    # Sinds 15 nov 2026 kiest de beheerder per agentprofiel en per stap een modelprofiel (`agent/modelkeuze.py`, ook voor
    # de classifier en de reviewer, met een waarschuwing in het beheer). Dat gaat voor deze env-knoppen; zonder keuze
    # gelden ze zoals hier.
    llm_model_router: str = ""
    llm_model_ophaal: str = ""
    # Herkomst die met elke annotatie meereist: welk model/welke agentversie het voorstel maakte.
    # `llm_provider` is beschrijvend (de adapter praat via Azure AI Foundry met de Anthropic-SDK);
    # `agent_versie` komt uit de image-tag/env en valt terug op de pakketversie.
    llm_provider: str = "anthropic_via_azure_foundry"
    agent_versie: str = ""

    # Agent-loop
    max_turns: int = 20
    # Cap op de historie die per beurt naar de LLM gaat (tegen onbegrensde promptgroei in een lange
    # sessie). Char-budget; 0 = uit. Ruim genoeg dat de huidige vraag + tool-resultaten altijd passen.
    max_history_chars: int = 40000

    # De wetsanalyse-API: waar de uitkomst van een beurt wordt vastgelegd. Leeg = niet vastleggen
    # – zo blijft lokaal draaien zonder api mogelijk.
    wetsanalyse_api_url: str = ""
    wetsanalyse_api_token: str | None = None
    # De commit waaruit dit image is gebouwd (`LEX_REVISIE`, een build-arg van de publish-workflow). Leeg buiten een
    # image. Gaat mee met de melding van wat er in het image zit (`agent/imagemelding.py`).
    revisie: str = ""
    # Alleen voor machine-lokale MCP/CLI-clients; nooit door een modelargument instelbaar.
    annotatie_read_user_id: str = ""

    # API-laag
    qa_api_token: str | None = None
    cors_origins: list[str] = ["*"]
    rate_limit: int = 60          # verzoeken per venster (per proces, per gebruiker; IP als terugval)
    rate_window_seconds: float = 60.0
    # Achter een reverse proxy: de eerste X-Forwarded-For-hop als client-IP nemen (de terugval van de
    # rate-limit als er geen gebruiker bekend is).
    # Standaard uit (peer-IP), zodat een gespooft header de limiet niet omzeilt tenzij bewust aangezet.
    trust_proxy: bool = False

    # Orkestrator
    enable_planning: bool = True      # lichte plan-node vóór de agent (plan→retrieve→reason→verify)
    enable_memory_context: bool = True  # eerder geraadpleegde bepalingen als pointer-context injecteren

    # Taalanalyse voor de annotatieketen (ADR-002). Zonder geïnstalleerd model degradeert hij
    # zichtbaar naar alleen tokens; de parsedetectoren melden zich dan overgeslagen.
    taal_provider: str = "spacy:nl_core_news_md"
    # Eén classificatiecall voor alle kandidaten (`universeel`), één per klassefamilie (`familie`) of
    # één per exacte toegestane klasseverzameling (`klasseverzameling`). Gemeten, niet aangenomen: de
    # baselineproef (docs/architectuur/metingen/hybrid-v1-baseline-2026-09-29) koos volgens
    # het vooraf vastgelegde criterium klasseverzameling: 0 contractfouten tegenover 15 (U0), stabiliteit
    # ≥ universeel op 6/8 casussen, 1,45× de kosten per run.
    classifier_granulariteit: Literal["universeel", "familie", "klasseverzameling"] = "klasseverzameling"
    # Hoeveel classificatiebatches tegelijk naar het model gaan. De batches zijn onafhankelijk (elk een
    # eigen klasseverzameling, eigen prompt en eigen toolschema), dus parallel verandert de uitkomst
    # niet, alleen de doorlooptijd: vier batches van ~15 s duren na elkaar een minuut. De resultaten
    # worden in batchvolgorde samengevoegd. 1 = na elkaar.
    classifier_parallel: int = 4
    # Leeg = providerdefault. Opus 4.7+/Sonnet 5 weigeren sampling-parameters (400); daarom geen
    # vaste waarde. De reproduceerbaarheid komt uit de beperkte keuze (enum op labels), niet uit
    # deze knop. Wat er gebruikt is, staat in de provenance van de beurt.
    classifier_temperature: float | None = None
    # Een kandidaat met één mogelijke klasse en alleen sterk, hoog-deterministisch bewijs (datum,
    # definitieonderdeel, delegatieformule …) wordt zonder modelaanroep voorgesteld. Het blijft een
    # VOORSTEL: de jurist beoordeelt het zoals elk ander (ADR-001 §10.5).
    deterministisch_accepteren: bool = True
    # De gerichte reviewer (ADR-001): alleen op twijfelgevallen (detectieconflict, geen
    # geldige classificatie, twee klassen op één fragment). Uit = die gevallen gaan zonder tweede
    # modeloordeel naar de jurist; de resolver blijft gewoon draaien.
    gerichte_review: bool = True
    # Mag de classifier een andere grens kiezen dan de kandidaatspan (een spanoptie)? Standaard uit
    # (ADR-001): in een A/B-meting koos het model 82× een optie, 8× raak tegen de
    # referentie – de kandidaatspan was 23× raak geweest. De grens komt uit de detector; het model
    # classificeert. De opties blijven in het herkomstspoor.
    classifier_spankeuze: bool = False
    # Directe ouderteksten uit de graaf als apart contextblok voor classifier en reviewer. Context is
    # bewijs voor duiding, nooit een annotatiedoel of offsetruimte (broncontext.py).
    broncontext: bool = True
    # Proefvlag (ADR-011): de keten stelt relaties tussen haar voorstellen voor, deterministisch en zonder model
    # (`jas_pipeline/relaties.py`). Standaard uit; uit = de uitkomst van de keten is bitgelijk aan zonder deze code.
    relatie_voorstellen: bool = False
    # Proefvlag (plan contenttoets, C2): de route `/contenttoets` met het profiel `contenttoets`. Standaard uit, alleen
    # acceptatie tot de meting (C5); uit zegt Lex het in een vaste zin, zonder model.
    contenttoets: bool = False
    # Proefvlag (ADR-019 D10): eigen documenten. Aan biedt de toollaag `lijst_documenten`, `lees_document` en
    # `zoek_in_document` aan (alleen in de profielen van de centrale agent) en noemt de beurt de bijlagen van het
    # gesprek. Standaard uit, alleen acceptatie; uit is het verzoek byte-gelijk aan zonder deze code.
    documenten: bool = False
    # Proefvlag (plan kennis-retrieval, X2a): de ankerstap (`agent/anker.py`) zet wat de vraag letterlijk noemt als regel
    # in de beurtcontext van de centrale agent. Standaard uit, alleen acceptatie tot de meting beslist; uit is het verzoek
    # byte-gelijk aan zonder deze code. `ChatRequest.ankerstap` zet hem per beurt aan of uit (meten).
    ankerstap: bool = False

    # Geheugen (LangGraph-checkpointer). Voorrang: `checkpoint_db_url` (Postgres, gedeeld → horizontaal
    # veilig) → anders `checkpoint_db_path` (durable AsyncSqliteSaver, per-instance) → anders in-memory.
    checkpoint_db_url: str | None = None
    checkpoint_db_path: str | None = "conversations_checkpoints.db"

    # Prompt-caching op het stabiele deel van de systeemprompt (identiteit, specialist), dat per
    # tool-ronde identiek de deur uit gaat. De annotatieketen heeft er niets aan: elke batch heeft
    # een eigen prompt en schema. Uit te
    # zetten met `PROMPT_CACHING=false`; de adapter schakelt zichzelf bovendien uit zodra de
    # provider `cache_control` weigert (het is op Azure AI Foundry een beta-functie).
    prompt_caching: bool = True
    # Hoe lang het cachepunt op de systeemprompt (en dus de tools ervóór) blijft staan. Een jurist leest een antwoord en
    # vraagt dan door; met 5 minuten was het hele voorvoegsel dan weg (nulmeting context 12 nov 2026: 53k van 76k
    # gewogen tokens in één beurt). Schrijven kost bij 1h 2× in plaats van 1,25×, lezen daarna 0,1×. De historie houdt
    # 5 minuten: de API eist de langere TTL vóór de kortere. `5m` zet het terug; weigert de provider het, dan valt de
    # adapter zelf terug op 5 minuten.
    prompt_cache_ttl: Literal["5m", "1h"] = "1h"

    # Hoe lang de adapter op één LLM-call wacht, en hoe vaak hij het opnieuw probeert.
    #
    # Waarom dit een knop is. Is de provider overbelast (`overloaded_error`), dan wacht elke call
    # 120 s en probeert de SDK het daarna nog twee keer; een eval-job loopt zo uren voordat hij
    # wordt afgekapt. Voor een jurist die zit te wachten is lang doorwachten juist goed —
    # een traag antwoord is beter dan geen antwoord — maar voor een meting die zes suites achter
    # elkaar draait is het fataal. Vandaar dezelfde code met twee instellingen: de werkplek houdt
    # 120 s, de eval-job zet `LLM_TIMEOUT_SECONDS=45`.
    #
    # `max_retries` is gelijk aan de SDK-default (2), maar staat hier expliciet: dit getal
    # vermenigvuldigt zich met de timeout tot de tijd die één mislukte call kost.
    llm_timeout_seconds: float = 120.0
    llm_max_retries: int = 2

    # Grounding
    # Bij een ongegrond antwoord één corrigerende her-vraag (`correct_node`), hoogstens één keer.
    #
    # Staat aan, want uit is de groundingcontrole een melding onder het antwoord en verder niets:
    # de jurist leest dan een antwoord waarvan de keten zelf heeft vastgesteld dat er citaten in staan
    # die niet in de bron voorkomen. Voor een platform waarvan brongetrouwheid het bestaansrecht is, is
    # signaleren te weinig zolang herstellen één call kost – en die call komt er alléén als er
    # werkelijk iets mis is. `GROUNDING_CORRECT=false` zet hem uit.
    grounding_correct: bool = True
    curate_sources: bool = True       # bronnenlijst beperken tot in het antwoord aangehaalde regelingen

    # Observability (gated op otel_endpoint; leeg = alleen JSON-logs)
    otel_endpoint: str = ""
    otel_service_name: str = "graph-qa"
    otel_metrics_enabled: bool = True
    log_format: str = "json"
    log_level: str = "info"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        e = env if env is not None else os.environ
        cors = [o.strip() for o in e.get("CORS_ORIGINS", "*").split(",") if o.strip()]
        raw: dict[str, Any] = {
            "graphdb_mcp_url": e.get("GRAPHDB_MCP_URL"),
            "graphdb_token": _read_secret(e, "GRAPHDB_TOKEN"),
            "repository_id": e.get("GRAPHDB_REPOSITORY_ID"),
            "graphdb_sparql_tool": e.get("GRAPHDB_SPARQL_TOOL"),
            "similarity_index": e.get("SIMILARITY_INDEX"),
            "connector_kamerstukken": e.get("CONNECTOR_KAMERSTUKKEN"),
            "kamerstukken_sru_url": e.get("KAMERSTUKKEN_SRU_URL"),
            "connector_rechtspraak": e.get("CONNECTOR_RECHTSPRAAK"),
            "connector_bekendmakingen": e.get("CONNECTOR_BEKENDMAKINGEN"),
            "connector_kennisgroepen": e.get("CONNECTOR_KENNISGROEPEN"),
            "connector_wetgeving_live": e.get("CONNECTOR_WETGEVING_LIVE"),
            "azure_foundry_api_key": _read_secret(e, "AZURE_FOUNDRY_API_KEY"),
            "azure_foundry_base_url": e.get("AZURE_FOUNDRY_BASE_URL"),
            "llm_model": e.get("LLM_MODEL"),
            "llm_model_router": e.get("LLM_MODEL_ROUTER"),
            "llm_model_ophaal": e.get("LLM_MODEL_OPHAAL"),
            "llm_provider": e.get("LLM_PROVIDER"),
            "agent_versie": e.get("AGENT_VERSION") or _pakketversie(),
            "max_turns": e.get("MAX_TURNS"),
            "max_history_chars": e.get("MAX_HISTORY_CHARS"),
            "taal_provider": e.get("TAAL_PROVIDER"),
            "classifier_granulariteit": e.get("CLASSIFIER_GRANULARITEIT"),
            "classifier_temperature": e.get("CLASSIFIER_TEMPERATURE"),
            "classifier_parallel": e.get("CLASSIFIER_PARALLEL"),
            "deterministisch_accepteren": e.get("DETERMINISTISCH_ACCEPTEREN"),
            "gerichte_review": e.get("GERICHTE_REVIEW"),
            "classifier_spankeuze": e.get("CLASSIFIER_SPANKEUZE"),
            "broncontext": e.get("BRONCONTEXT"),
            "relatie_voorstellen": e.get("RELATIE_VOORSTELLEN"),
            "contenttoets": e.get("CONTENTTOETS"),
            "documenten": e.get("DOCUMENTEN"),
            "ankerstap": e.get("ANKERSTAP"),
            "grounding_correct": e.get("GROUNDING_CORRECT"),
            "prompt_caching": e.get("PROMPT_CACHING"),
            "prompt_cache_ttl": e.get("PROMPT_CACHE_TTL"),
            "llm_timeout_seconds": e.get("LLM_TIMEOUT_SECONDS"),
            "llm_max_retries": e.get("LLM_MAX_RETRIES"),
            "wetsanalyse_api_url": e.get("WETSANALYSE_API_URL"),
            "wetsanalyse_api_token": _read_secret(e, "WETSANALYSE_API_TOKEN"),
            "revisie": e.get("LEX_REVISIE"),
            "annotatie_read_user_id": e.get("ANNOTATIE_READ_USER_ID"),
            "qa_api_token": _read_secret(e, "QA_API_TOKEN"),
            "cors_origins": cors or None,
            "rate_limit": e.get("QA_RATE_LIMIT"),
            "rate_window_seconds": e.get("QA_RATE_WINDOW_SECONDS"),
            "trust_proxy": e.get("TRUST_PROXY"),
            "otel_endpoint": e.get("OTEL_EXPORTER_OTLP_ENDPOINT"),
            "otel_service_name": e.get("OTEL_SERVICE_NAME"),
            "log_format": e.get("LOG_FORMAT"),
            "log_level": e.get("LOG_LEVEL"),
            "checkpoint_db_url": _read_secret(e, "CHECKPOINT_DB_URL"),
            "checkpoint_db_path": e.get("CHECKPOINT_DB_PATH"),
        }
        # None én lege string weglaten zodat de veld-defaults van kracht blijven (een gezet-maar-leeg
        # MAX_TURNS="" e.d. zou anders bij pydantic-coercie de import laten crashen i.p.v. de default te nemen)
        return cls(**{k: v for k, v in raw.items() if v is not None and v != ""})

    @property
    def legt_zelf_vast(self) -> bool:
        """Schrijft graph-qa de uitkomst van een beurt zelf weg?

        Zo ja, dan is een beurt niet meer afhankelijk van een browser die blijft kijken. Zo nee, dan
        blijft de werkplek dat doen – en dan is een gesloten tabblad nog steeds werkverlies."""
        return bool(self.wetsanalyse_api_url and self.wetsanalyse_api_token)

    def model_voor(self, rol: str) -> str:
        """Welk model draait deze rol? Onbekende of niet-ingestelde rol → `llm_model`.

        Alleen `router` en `ophaal` hebben een eigen knop; de classifier, de reviewer en de
        QA-specialisten draaien per definitie op `llm_model`. Dat is geen omissie maar de grens:
        wie een oordeel velt over wetgeving krijgt het sterkste model, en dat hoort niet met een
        env-var te verzwakken.
        """
        return {"router": self.llm_model_router, "ophaal": self.llm_model_ophaal}.get(
            rol, ""
        ) or self.llm_model

    def require_api(self) -> None:
        """Kan graph-qa schrijven, dan MOET zijn eigen endpoint een token hebben.

        Zonder `QA_API_TOKEN` staat `/v1/runs` open (zie `_check_auth`), en dan is een open endpoint
        met een schrijfpad naar andermans gesprekken een gat: het verzoek draagt zelf de `user_id`
        waarnamens er geschreven wordt. Fail-fast bij boot in plaats van dat stil laten bestaan."""
        if self.legt_zelf_vast and not self.qa_api_token:
            raise ValueError(
                "graph-qa mag naar de wetsanalyse-API schrijven (WETSANALYSE_API_URL/_TOKEN), "
                "maar zijn eigen endpoint is open. Zet QA_API_TOKEN."
            )

    def controleer_historie_grens(self) -> None:
        """Waarschuw als het promptbudget de opslagrem raakt.

        `max_history_chars` begrenst wat er per beurt naar het model gaat; de reducer in de
        orkestrator begrenst wat er in de checkpointer blijft staan. Die tweede hoort ruim boven de
        eerste te liggen – anders snoeit de opslagrem binnen het venster dat de LLM tóch al krijgt,
        en verlies je context die je net wilde meegeven.
        """
        import logging

        from .orchestrator import MAX_HISTORIE_CHARS

        if self.max_history_chars * 2 > MAX_HISTORIE_CHARS:
            logging.getLogger("graph_qa.config").warning(
                "MAX_HISTORY_CHARS ligt dicht bij de opslaggrens van de checkpointer; "
                "verhoog MAX_HISTORIE_CHARS in orchestrator.py of verlaag dit budget",
                extra={"categorie": "technisch", "max_history_chars": self.max_history_chars,
                       "max_historie_chars": MAX_HISTORIE_CHARS},
            )

    def require_llm(self) -> None:
        if not self.azure_foundry_api_key or not self.azure_foundry_base_url:
            raise ValueError(
                "LLM niet geconfigureerd: zet AZURE_FOUNDRY_API_KEY en AZURE_FOUNDRY_BASE_URL."
            )

    def require_graph(self) -> None:
        if not self.graphdb_mcp_url:
            raise ValueError("Graaf niet geconfigureerd: zet GRAPHDB_MCP_URL.")
        if not self.graphdb_token:
            raise ValueError("Graaf niet geconfigureerd: zet GRAPHDB_TOKEN.")
