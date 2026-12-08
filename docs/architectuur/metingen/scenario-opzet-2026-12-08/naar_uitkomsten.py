"""Zet de ruwe meting (per geval een json uit so_meting.mjs) om in uitkomsten voor eval.scenario_opzet_eval."""
import json
import re
import sys
from pathlib import Path

bron, naar = Path(sys.argv[1]), Path(sys.argv[2])
geschrapt = json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv) > 3 else {}


def stappen_uit(omschrijving: str) -> list[int]:
    m = re.search(r"bij stap(?:pen)? ([\d, en]+)", omschrijving or "")
    return [int(x) - 1 for x in re.findall(r"\d+", m.group(1))] if m else []


uit = {}
for p in sorted(bron.glob("SO*.json")):
    d = json.loads(p.read_text())
    sc = (d.get("scenario_kaart") or {}).get("scenario") or {}
    dv = (d.get("deelvragen_kaart") or {}).get("opties") or []
    uit[d["id"]] = {"stappen": sc.get("stappen") or [], "vragen": sc.get("vragen") or [],
                    "rechtssubject": sc.get("rechtssubject") or {}, "geschrapt": geschrapt.get(d["id"], 0),
                    "deelvragen": [{"vraag": o["label"], "stappen": stappen_uit(o.get("omschrijving", ""))} for o in dv],
                    "tokens": d.get("tokens")}
naar.write_text(json.dumps(uit, ensure_ascii=False, indent=1) + "\n")
print(len(uit), "gevallen")
