"""Draai vanuit tools/graph-qa: `uv run python ../../docs/architectuur/metingen/x5c-overig-2026-12-04/omvang.py uit.json`.

V3: omvang van toolresultaten tegen de echte graaf op acceptatie (via de MCP-proxy), zonder model."""
import json, os, sys, time
sys.path.insert(0, "tests")
from fakes import make_settings
from agent.mcp_client import MCPClient
from agent.tools import dispatch

# De MCP-proxy zoals hij lokaal geregistreerd is (`claude mcp add`, project-scope): URL en token staan niet in de repo.
d = json.load(open(os.path.expanduser("~/.claude.json")))
s = next(p["mcpServers"]["graphdb"] for p in d.get("projects", {}).values() if "graphdb" in p.get("mcpServers", {}))
tok = s["headers"]["Authorization"].removeprefix("Bearer ").strip()
g = MCPClient(url=s["url"], token=tok, repository_id="inning", similarity_index="bwb_similarity")
st = make_settings(similarity_index="bwb_similarity", connector_rechtspraak=True, connector_kennisgroepen=True)
IW, AWB, LEIDR, AWR = "BWBR0004770", "BWBR0005537", "BWBR0024096", "BWBR0002320"
CALLS = [
 ("search_wetgeving", {"query": "uitstel van betaling"}),
 ("search_wetgeving", {"query": "betalingsregeling", "bwb_id": LEIDR}),
 ("search_wetgeving", {"query": "aansprakelijk bestuurder"}),
 ("search_wetgeving", {"query": "invorderingsrente"}),
 ("get_context", {"bwb_id": IW, "artikel": "9"}),
 ("get_context", {"bwb_id": IW, "artikel": "36"}),
 ("get_context", {"bwb_id": AWB, "artikel": "4:112"}),
 ("get_context", {"bwb_id": LEIDR, "nummer": "25.1"}),
 ("inhoudsopgave", {"bwb_id": IW}),
 ("inhoudsopgave", {"bwb_id": AWB}),
 ("inhoudsopgave", {"bwb_id": LEIDR}),
 ("zoek_opbouw", {"onderwerp": "invordering"}),
 ("follow_verwijzingen", {"bwb_id": IW, "artikel": "9"}),
 ("zoek_definitie", {"term": "belastingschuldige"}),
 ("get_artikel", {"bwb_id": IW, "artikel": "9"}),
 ("get_artikel", {"bwb_id": AWB, "artikel": "4:112"}),
 ("get_lid", {"bwb_id": AWR, "artikel": "2", "lid": "1"}),
 ("get_bepaling", {"bwb_id": LEIDR, "nummer": "25"}),
 ("list_regelingen", {}),
 ("semantic_search", {"query": "belasting te laat betaald"}),
 ("geldigheid", {"bwb_id": IW, "artikel": "9"}),
 ("grondslagen", {"bwb_id": IW}),
 ("verwijst_naar_deze", {"bwb_id": IW, "artikel": "9"}),
 ("overzicht_onderwerp", {"onderwerp": "uitstel van betaling"}),
 ("zoek_uitspraken", {"bwb_id": IW, "artikel": "36"}),
 ("zoek_standpunten", {"bwb_id": IW}),
]
uit = []
for naam, args in CALLS:
    t = time.time()
    try:
        raw = dispatch(naam, g, args, st)
    except Exception as e:  # noqa
        raw = f"EXC {type(e).__name__}: {e}"
    try:
        data = json.loads(raw); n = data.get("aantal"); vol = data.get("volledig"); stat = data.get("status")
    except Exception:
        n = vol = None; stat = raw[:80]
    uit.append({"tool": naam, "args": args, "tekens": len(raw), "tokens": round(len(raw) / 2.95), "aantal": n,
                "volledig": vol, "status": stat, "s": round(time.time() - t, 1)})
    print(f"{naam:22} {json.dumps(args, ensure_ascii=False)[:50]:50} {len(raw):7} ≈{round(len(raw)/2.95):6} n={n} vol={vol} {stat}", flush=True)
json.dump(uit, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
