#!/usr/bin/env python3
"""De api-helft van de meting van X1b/X1c (`docs/architectuur/plan-kennis-retrieval.md` §6, X1): wat geeft de api voor
de ketens wet → kennisbank en wet → eigen document uit de ketenset?

    cd api && uv run python scripts/meet_noemt_ketens.py --uit <map>

Zonder model en zonder netwerk. De fictieve stukken van BK-13 t/m BK-16 (`noemt_ketens.json`, gemaakt naar de
beschrijving in de set) gaan door de echte verwerking van `documenten_store` (SQLite in het geheugen, zoals de meting van
X1a), en `document_verwijzingen.leg_vast` herkent hun verwijzingen tegen de graaf van de X1a-set met de status van de
genoemde artikelen (een nep-endpoint, `meet_wetsverwijzingen.graaf_transport`). Daarna legt het script vast wat de api
antwoordt op elke aanroep van een documenttool uit de set, en op de omgekeerde vraag vanaf het anker van de casus (de
passages die de bepaling noemen). Het resultaat (`api-antwoorden.json`) speelt graph-qa af door zijn echte documenttools
(`eval/bronketen_documenten.py`), vóór en na X1b.

De documenten-id's zijn uuid's; het bestand noemt bij elk id het fictieve id uit de set, zodat de scorer van de ketenset
(`staat_in`) het herkent.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx  # noqa: E402
import meet_wetsverwijzingen as x1a  # noqa: E402

from app import db, document_verwijzingen as dv, documenten_store as store, kennisbank  # noqa: E402

FIXTURE = Path(__file__).with_name("noemt_ketens.json")
SET = Path(__file__).resolve().parents[2] / "docs" / "lex-bench" / "bronketen" / "set.json"
EIGENAAR = "meting-noemt"
BEHEERDER = "meting-beheerder"
DOCUMENTTOOL = "zoek_in_document"
LIMIET = 10


def laad(pad: Path = FIXTURE, setpad: Path = SET) -> tuple[dict[str, Any], dict[str, Any]]:
    return json.loads(pad.read_text(encoding="utf-8")), json.loads(setpad.read_text(encoding="utf-8"))


def graaf(fixture: dict[str, Any]) -> dict[str, Any]:
    """De graaf van de X1a-set, met de status van de artikelen die de fictieve stukken noemen."""
    basis = x1a.laad()["graaf"]
    return {"regelingen": basis["regelingen"], "knopen": {**basis["knopen"], **fixture["knopen"]}}


def vragen(ketenset: dict[str, Any]) -> list[dict[str, Any]]:
    """Elke aanroep van een documenttool in de set, en per casus met een fictief stuk de omgekeerde vraag vanaf het anker:
    `{casus, soort: woorden|bepaling, args}`."""
    uit = []
    for c in ketenset["casussen"]:
        if not c.get("fictief"):
            continue
        for s in c["schakels"]:
            for a in s["aanroepen"]:
                if a["tool"] == DOCUMENTTOOL:
                    uit.append({"casus": c["casus_id"], "soort": "woorden", "args": dict(a["args"])})
        scope = {"scope": "kennisbank"} if c["fictief"]["scope"] == "kennisbank" else {}
        uit.append({"casus": c["casus_id"], "soort": "bepaling", "args": {"bepaling": c["anker"]["bron"], **scope}})
    return uit


async def _laad(fictief: str, doc: dict[str, Any]) -> str:
    kennis = store.Kennisstuk(door=BEHEERDER, versie="1") if doc["scope"] == "kennisbank" else None
    eigenaar = store.KENNISBANK if kennis else EIGENAAR
    if doc.get("tekst"):
        rij, _ = await store.ontvang(eigenaar, f"{fictief.split(':')[1]}.md", "text/markdown",
                                     doc["tekst"].encode("utf-8"), doc["titel"], kennis=kennis)
        await store.verwerk(rij["id"])
    else:
        rij, _ = await store.ontvang(eigenaar, f"{fictief.split(':')[1]}.txt", "text/plain",
                                     "\n\n".join(doc["paginas"]).encode("utf-8"), doc["titel"], kennis=kennis)
        await store._naar(rij["id"], "ontvangen", "verwerken", eenheid=store.PAGINA)
        await store._leg_vast(rij["id"], doc["paginas"])
    if (await store.lees(rij["id"], EIGENAAR))["status"] != "klaar":
        raise RuntimeError(f"{fictief}: niet klaar")
    return rij["id"]


async def meet(fixture: dict[str, Any], ketenset: dict[str, Any]) -> dict[str, Any]:
    ids: dict[str, str] = {}
    echte, dv.sparql_select = dv.sparql_select, x1a._select
    dv._cache.clear()
    try:
        for fictief, doc in fixture["documenten"].items():
            ids[await _laad(fictief, doc)] = fictief
        async with httpx.AsyncClient(transport=x1a.graaf_transport(graaf(fixture))) as client:
            for doc_id in ids:
                if await dv.leg_vast(doc_id, client) is None:
                    raise RuntimeError(f"{ids[doc_id]}: de verwijzingen zijn niet herkend")
    finally:
        dv.sparql_select = echte
        dv._cache.clear()
    eigen = [d for d in await store.lijst(EIGENAAR) if d["id"] in ids]
    stukken = await kennisbank.lijst()
    eigen_ids = [d["id"] for d in eigen]
    antwoorden = []
    for v in vragen(ketenset):
        kb = v["args"].get("scope") == "kennisbank"
        if v["soort"] == "woorden":
            antwoord = await store.zoek(EIGENAAR, v["args"]["vraag"], None if kb else eigen_ids, LIMIET, kennisbank=kb)
        else:
            antwoord = await store.passages_die_noemen(EIGENAAR, v["args"]["bepaling"], None if kb else eigen_ids,
                                                       LIMIET, kennisbank=kb)
        antwoorden.append({**v, "antwoord": antwoord})
    return {"schema": "noemt-api-antwoorden-1", "set": ketenset["versie"], "ids": ids, "bijlagen": eigen,
            "kennisbank": stukken, "antwoorden": antwoorden,
            "verwijzingen": {ids[i]: [{k: r[k] for k in ("pagina", "soort", "bwb_id", "artikel", "lid", "bron_iri",
                                                           "status")} for r in await dv.van_document(i)] for i in ids}}


async def _op_sqlite(fixture: dict[str, Any], ketenset: dict[str, Any]) -> dict[str, Any]:
    db.init_engine("sqlite+aiosqlite://")
    try:
        await db.create_all()
        return await meet(fixture, ketenset)
    finally:
        await db.dispose_engine()


def rapport(u: dict[str, Any]) -> str:
    regels = ["# X1b/X1c: wat de api antwoordt op de ketens met een fictief stuk", ""]
    for fictief, rijen in u["verwijzingen"].items():
        regels.append(f"- {fictief}: " + (", ".join(f"{r['bron_iri'] or r['bwb_id'] + ' art. ' + r['artikel']} "
                                                    f"({r['status']})" for r in rijen) or "geen verwijzingen"))
    regels.append("")
    for a in u["antwoorden"]:
        treffers = a["antwoord"]["treffers"]
        regels.append(f"- {a['casus']} {a['soort']} {json.dumps(a['args'], ensure_ascii=False)}: {len(treffers)} "
                      f"treffers, noemt {sorted({n.get('bepaling') or n.get('regeling') for t in treffers for n in t.get('noemt') or []})}")
    return "\n".join(regels)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--uit", type=Path, help="map voor api-antwoorden.json")
    a = p.parse_args(argv)
    uitslag = asyncio.run(_op_sqlite(*laad()))
    if a.uit:
        a.uit.mkdir(parents=True, exist_ok=True)
        (a.uit / "api-antwoorden.json").write_text(json.dumps(uitslag, ensure_ascii=False, indent=1) + "\n",
                                                   encoding="utf-8")
    print(rapport(uitslag))
    return 0


if __name__ == "__main__":
    sys.exit(main())
