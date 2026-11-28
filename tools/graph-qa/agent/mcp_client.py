"""
MCP HTTP client voor de GraphDB MCP-server.

Implementeert het MCP Streamable HTTP transport protocol:
  - POST /mcp  voor initialize / tools/list / tools/call
  - Authorization: Bearer *** server stuurt initialize als plain JSON,
overige calls als SSE (text/event-stream) die direct sluit na het eerste event.
Gebruik httpx.post() (geen streaming) – de server sluit de verbinding zelf.

Eén persistente httpx.Client wordt hergebruikt over alle calls (connection pooling;
scheelt een TCP+TLS-handshake per tool-aanroep). close() sluit die client af.

Veiligheidsnet: call_tool weigert SPARQL-argumenten die eruitzien als een update
(INSERT/DELETE/LOAD/CLEAR/DROP/CREATE). De echte read-only-garantie hoort aan de
serverkant; dit is defense-in-depth zolang het model nog rauwe SPARQL kan sturen.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from typing import Any

import httpx

logger = logging.getLogger("graph_qa.mcp")


class MCPError(Exception):
    pass


# Sentinel voor "de server kent deze sessie niet (meer)"; zie `MCPClient._rpc`. Een eigen object en
# geen None, want None is een geldig JSON-RPC-resultaat (een 202 zonder body).
_SESSIE_WEG = object()


# Allowlist in plaats van blocklist. De vorige opzet zocht naar update-sleutelwoorden, en dat is
# een spel dat je niet wint: `LOAD`/`CLEAR`/`DROP` werden alleen aan het BEGIN van een regel
# herkend, dus `PREFIX x: <http://a/> LOAD <http://evil/x.ttl>` liep er zo doorheen. Nu is de vraag
# omgedraaid – wat overblijft na het strippen van commentaar, PREFIX en BASE moet met een
# lees-vorm beginnen. Alles wat daar niet aan voldoet wordt geweigerd, ook wat we nog niet kennen.
_LEESVORMEN = ("select", "ask", "construct", "describe")

# Commentaar tot regeleinde – maar niet elk '#' begint commentaar: een stringliteral kan er een
# bevatten ("nr. #3") en vrijwel elke prefix-IRI eindigt erop (<urn:bwb-ns:>). Beide
# vormen matchen daarom éérst, zodat alleen een echt losstaand '#' als commentaar wordt gestript.
_STRING_OF_HASH = re.compile(r'"(?:[^"\\]|\\.)*"' r"|'(?:[^'\\]|\\.)*'" r"|<[^>\s]*>" r"|#[^\n]*")
# Een PREFIX-/BASE-declaratie vooraan; herhaald strippen tot de eigenlijke query overblijft.
_DECLARATIE_RE = re.compile(
    r"^\s*(?:base\s*<[^>]*>|prefix\s+[^\s:]*:\s*<[^>]*>)\s*", re.IGNORECASE
)


def _query_kern(query: str) -> str:
    """De query zonder commentaar en zonder PREFIX-/BASE-declaraties – wat er echt wordt uitgevoerd."""
    zonder_commentaar = _STRING_OF_HASH.sub(lambda m: "" if m.group(0).startswith("#") else m.group(0), query or "")
    kern = zonder_commentaar.lstrip()
    while True:
        nieuw = _DECLARATIE_RE.sub("", kern, count=1)
        if nieuw == kern:
            return kern.lstrip()
        kern = nieuw.lstrip()


# Een SPARQL-query mag tekens als codepunt schrijven, ook sleutelwoorden: eerst terugzetten, dan pas lezen.
_CODEPUNT = re.compile(r"\\u([0-9a-fA-F]{4})|\\U([0-9a-fA-F]{8})")
_LETTERLIJK = re.compile(
    r'"""(?:[^"\\]|\\.|"(?!""))*"""' r"|'''(?:[^'\\]|\\.|'(?!''))*'''"
    r'|"(?:[^"\\\n]|\\.)*"' r"|'(?:[^'\\\n]|\\.)*'" r"|<[^<>\"{}|^`\\\s]*>" r"|#[^\n]*",
    re.DOTALL,
)
_SERVICE_RE = re.compile(r"(?<![\w:?$.\-])service\b", re.IGNORECASE)


def sparql_kern(query: str) -> str:
    """De query zoals de parser hem leest, met elke string als `""`, elke IRI als `<>` en zonder commentaar.
    Zo vindt een controle op sleutelwoorden geen tekst in een literal, en mist hij er geen."""
    leesbaar = _CODEPUNT.sub(lambda m: chr(min(int(m.group(1) or m.group(2), 16), 0x10FFFF)), query or "")
    def vervang(m: re.Match) -> str:
        teken = m.group(0)[0]
        return "" if teken == "#" else "<>" if teken == "<" else '""'
    return _LETTERLIJK.sub(vervang, leesbaar)


def _looks_like_update(query: str) -> bool:
    """True voor alles wat geen leesquery is – inclusief een lege of onherkenbare query.

    Bewust streng: het GraphDB-service-account achter de auth-proxy mág schrijven op de repository,
    dus dit vangnet is in de praktijk wat een schrijf-SPARQL vanuit de agent tegenhoudt. Bij twijfel
    weigeren kost hooguit een tool-foutmelding die het model kan herstellen; doorlaten kan de graaf
    kosten.
    """
    kern = _query_kern(query).lower()
    return not kern.startswith(_LEESVORMEN)


def _content_to_text(content: list[Any]) -> str:
    """Plat een MCP-content-lijst tot één tekst."""
    parts = []
    for item in content:
        if isinstance(item, dict):
            parts.append(item.get("text", str(item)))
        else:
            parts.append(str(item))
    return "\n".join(parts)


class MCPClient:
    """Dunne synchrone client voor de GraphDB MCP-server."""

    def __init__(
        self,
        url: str | None = None,
        token: str | None = None,
        repository_id: str | None = None,
        sparql_tool: str = "sparql_query",
        similarity_index: str = "",
    ) -> None:
        self.url = (url or os.environ["GRAPHDB_MCP_URL"]).rstrip("/")
        token = token or os.environ["GRAPHDB_TOKEN"]
        self._auth_header = f"Bearer {token}"
        self._repository_id = repository_id or os.environ.get("GRAPHDB_REPOSITORY_ID", "inning")
        self._sparql_tool = sparql_tool
        self._similarity_index = similarity_index
        self._session_id: str | None = None
        # De handshake en de sessiewissel onder één slot: de stdio-MCP-server roept deze client uit meer threads aan.
        # Herintredend, want `initialize` loopt zelf via `_rpc`.
        self._sessieslot = threading.RLock()
        self._client = httpx.Client(
            timeout=httpx.Timeout(connect=10.0, read=60.0, write=10.0, pool=10.0),
        )

    # ------------------------------------------------------------------
    # Intern: JSON-RPC over MCP HTTP
    # ------------------------------------------------------------------

    def _rpc(self, method: str, params: dict[str, Any] | None = None) -> Any:
        """Eén JSON-RPC-aanroep, met de MCP-handshake als voorwaarde van de verbinding.

        **De handshake hoort hier en niet bij de aanroeper.** GraphDB MCP Server 2.0.0 weigert
        zonder sessie élke `tools/call` — ook een kale `SELECT (COUNT(*) …)` — met een HTTP 400 en
        een XML-stacktrace. `make_graph()` had drie aanroepers: `agent/agent.py` en `api/main.py`
        riepen `initialize()` aan, `eval/retrieval_smoke.py` niet. Die smoke heeft daardoor nooit
        iets gemeten: zijn wachtlus las de 400 als "graaf nog niet gereed" en wachtte het volle
        budget uit, waarna de hele eval-run rood werd terwijl de graaf gezond was en de
        annotatieketen 10/10 haalde. Een voorwaarde die elke aanroeper moet onthouden, wordt vergeten.

        **En de sessie kan verlopen.** Een sessie-id dat de server niet (meer) kent geeft een 404;
        de client bleef die dan eeuwig meesturen. Dat is geen theorie: GraphDB draait zonder
        persistente opslag en komt na een herstart leeg én zonder sessies op. Eén automatische
        her-handshake vangt dat. Hoogstens één, want een tweede 404 komt ergens anders vandaan en
        moet zichtbaar zijn in plaats van in een lus verdwijnen.
        """
        if method != "initialize" and not self._session_id:
            with self._sessieslot:
                if not self._session_id:
                    self.initialize()

        verzonden = self._session_id
        antwoord = self._post(method, params)
        if antwoord is not _SESSIE_WEG:
            return antwoord

        with self._sessieslot:
            # Alleen opnieuw als niemand anders de sessie intussen al verving: anders volstaat de nieuwe.
            if self._session_id == verzonden:
                logger.info("MCP-sessie onbekend bij de server; opnieuw initialiseren")
                self._session_id = None
                self.initialize()
        antwoord = self._post(method, params)
        if antwoord is _SESSIE_WEG:
            raise MCPError(
                f"MCP-sessie blijft ongeldig na opnieuw initialiseren (methode {method!r})."
            )
        return antwoord

    def _post(self, method: str, params: dict[str, Any] | None = None) -> Any:
        """De feitelijke POST. Geeft de sentinel `_SESSIE_WEG` terug bij een verlopen sessie."""
        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
        }
        if params:
            payload["params"] = params

        headers = {
            "Authorization": self._auth_header,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id

        resp = self._client.post(self.url, json=payload, headers=headers)

        # Sla session-id op
        sid = resp.headers.get("Mcp-Session-Id")
        if sid:
            self._session_id = sid

        # 404 op een aanroep mét sessie = de server kent hem niet meer. Alleen dán, want zonder
        # sessie is een 404 gewoon een verkeerde URL en die moet je niet wegpoetsen met een retry.
        if resp.status_code == 404 and "Mcp-Session-Id" in headers and method != "initialize":
            return _SESSIE_WEG

        if resp.status_code == 202:
            return None

        ct = resp.headers.get("content-type", "")

        if "text/event-stream" in ct:
            return self._parse_sse_body(resp.text)
        else:
            try:
                data = resp.json()
            except Exception as exc:
                raise MCPError(
                    f"Geen geldige JSON van MCP-server (HTTP {resp.status_code}): {resp.text[:200]}"
                ) from exc
            if "error" in data:
                raise MCPError(f"MCP-fout: {data['error']}")
            # Non-2xx zonder JSON-RPC-result → expliciet falen i.p.v. stil een leeg resultaat teruggeven.
            if resp.status_code >= 400 and "result" not in data:
                raise MCPError(f"MCP HTTP {resp.status_code}: {resp.text[:200]}")
            return data.get("result")

    @staticmethod
    def _parse_sse_body(text: str) -> Any:
        """Haal het eerste JSON-RPC result-object uit een SSE-response body."""
        for line in text.splitlines():
            if not line.startswith("data:"):
                continue
            raw = line[5:].strip()
            if not raw:
                continue
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if "result" in msg:
                return msg["result"]
            if "error" in msg:
                raise MCPError(f"MCP-fout (SSE): {msg['error']}")
        raise MCPError(f"Geen bruikbaar resultaat in SSE-response: {text[:200]}")

    # ------------------------------------------------------------------
    # Publieke interface
    # ------------------------------------------------------------------

    def initialize(self) -> dict[str, Any]:
        """Handshake met de MCP-server; retourneert server-capabilities."""
        result = self._rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "graph-qa", "version": "0.1.0"},
            },
        )
        # notifications/initialized is optioneel; GraphDB hangt bij die call.
        return result or {}

    def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        result = self._rpc("tools/call", {"name": name, "arguments": arguments})
        if result is None:
            return []
        return result.get("content", [])

    def sparql(self, query: str) -> str:
        """Voer een read-only SPARQL-query uit via de MCP-sparql-tool.

        De read-only guard hoort hier – op de SPARQL-string – en niet in het generieke `call_tool`:
        anders zou hij ook de natuurlijke-taal-query van `similarity_search` scannen en die onterecht
        weigeren zodra ze met een verb begint of iets als 'delete where' bevat."""
        self._reject_updates({"query": query})
        if _SERVICE_RE.search(sparql_kern(query)):
            raise MCPError("Geweigerd: een query blijft binnen de graaf (SERVICE is niet toegestaan).")
        content = self.call_tool(
            self._sparql_tool,
            {"query": query, "repositoryId": self._repository_id},
        )
        return _content_to_text(content)

    def semantic_search(self, query: str, limit: int = 10) -> str:
        """Semantisch zoeken via de GraphDB-similarity-index (MCP-tool similarity_search)."""
        content = self.call_tool(
            "similarity_search",
            {
                "query": query,
                "similarityIndex": self._similarity_index,
                "connectorType": "similarity",
                "repositoryId": self._repository_id,
                "limit": limit,
            },
        )
        return _content_to_text(content)

    @staticmethod
    def _reject_updates(arguments: dict[str, Any]) -> None:
        """Weiger argumenten die een SPARQL-update bevatten (read-only vangnet)."""
        for value in arguments.values():
            if isinstance(value, str) and _looks_like_update(value):
                raise MCPError(
                    "Geweigerd: alleen read-only SPARQL is toegestaan "
                    "(update-sleutelwoord aangetroffen)."
                )

    def close(self) -> None:
        # Idempotent en best-effort: bij een SSE-client-disconnect kan `close()` samenvallen met een
        # nog lopende call in een executor-thread; laat het sluiten daar niet op stuklopen.
        try:
            self._client.close()
        except Exception:  # noqa: BLE001 – sluiten mag nooit de afhandeling breken
            logger.debug("MCP-client niet netjes gesloten", exc_info=True)

    def __enter__(self) -> "MCPClient":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()
