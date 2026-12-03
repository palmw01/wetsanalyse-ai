#!/usr/bin/env python3
"""De retrieval-eval van de eigen documenten (ADR-019 fase 5a, `docs/architectuur/plan-documenten-fase5.md`).

    cd api && uv run python scripts/meet_documenten_zoeken.py --dsn postgresql://… --uit <map>

Meet `documenten_store.zoek` zonder Lex en zonder model: elke vraag uit `documenten_zoeken.json` in twee vormen (de
vraag van de jurist en de zoekwoorden van het model), met recall@5, recall@10 en MRR per soort. De documenten komen
als tekst per pagina rechtstreeks in de store (`_leg_vast`, zoals na de extractie van een PDF); een extern document
met `pad` gaat door de echte upload en extractie.

Zonder `--dsn` draait het op SQLite: dan telt `_zoek_python` de termen, en dat is niet wat acceptatie doet. Een meting
voor het meetlogboek draait dus altijd op Postgres, in een eigen schema dat na afloop weer weg is.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import db, documenten_store as store  # noqa: E402

SET = Path(__file__).with_name("documenten_zoeken.json")
VORMEN = ("vraag", "zoekwoorden")
K = (5, 10)
LIMIET = 10
EIGENAAR = "meting-documenten-zoeken"
#: Een afbreekstreepje aan het regeleinde, zoals PDFium het in de tekstlaag zet (meting 4d).
AFBREEKTEKEN = "\ufffe"


def laad_set(pad: Path = SET) -> dict[str, Any]:
    return json.loads(pad.read_text(encoding="utf-8"))


def _norm(tekst: str) -> str:
    """Zoals een lezer de tekst ziet: een afbreekteken (U+FFFE, meting 4d) telt niet, witruimte is één spatie."""
    return re.sub(r"\s+", " ", tekst.replace(AFBREEKTEKEN, "")).strip()


def vormfouten(s: dict[str, Any]) -> list[str]:
    """Wat er niet klopt aan de set; leeg als ze bruikbaar is. Elke verwachte tekst staat letterlijk op zijn pagina."""
    fouten: list[str] = []
    soorten, docs = set(s.get("soorten") or []), s.get("documenten") or {}
    ids = [v.get("id") for v in s.get("vragen") or []]
    fouten += [f"dubbel id {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for sleutel, doc in docs.items():
        if not doc.get("titel") or not (doc.get("paginas") or doc.get("pad")):
            fouten.append(f"{sleutel}: titel en paginas (of pad) zijn verplicht")
    for v in s.get("vragen") or []:
        vid = v.get("id")
        if v.get("soort") not in soorten:
            fouten.append(f"{vid}: onbekende soort {v.get('soort')!r}")
        if not all(str(v.get(vorm) or "").strip() for vorm in VORMEN):
            fouten.append(f"{vid}: vraag en zoekwoorden zijn verplicht")
        if v.get("soort") == "geen_antwoord":
            if v.get("verwacht"):
                fouten.append(f"{vid}: geen_antwoord heeft geen verwachting")
            continue
        doc = docs.get(v.get("document"))
        if doc is None:
            fouten.append(f"{vid}: onbekend document {v.get('document')!r}")
            continue
        if not v.get("verwacht"):
            fouten.append(f"{vid}: geen verwachting")
        paginas = doc.get("paginas")
        for w in v.get("verwacht") or []:
            if paginas is None:
                continue  # een extern document: de tekst kennen we pas na de extractie
            nr = w.get("pagina")
            if not isinstance(nr, int) or not 1 <= nr <= len(paginas):
                fouten.append(f"{vid}: pagina {nr!r} bestaat niet")
            elif _norm(w.get("tekst") or "") not in _norm(paginas[nr - 1]) or not w.get("tekst"):
                fouten.append(f"{vid}: de verwachte tekst staat niet op p. {nr}")
    return fouten


def raakt(treffer: dict[str, Any], document_id: str, verwacht: list[dict[str, Any]]) -> bool:
    """Een treffer raakt als hij op een verwachte pagina van het goede document staat en de verwachte tekst bevat."""
    return treffer["document_id"] == document_id and any(
        treffer["pagina"] == w["pagina"] and _norm(w["tekst"]) in _norm(treffer["tekst"]) for w in verwacht)


def rang(treffers: list[dict[str, Any]], document_id: str, verwacht: list[dict[str, Any]]) -> int | None:
    """De plek (vanaf 1) van de eerste treffer die raakt, of None."""
    return next((i for i, t in enumerate(treffers, 1) if raakt(t, document_id, verwacht)), None)


def maten(rangen: list[int | None]) -> dict[str, Any]:
    """Recall@k en MRR over een lijst rangen (None = niet gevonden binnen de limiet)."""
    n = len(rangen)
    if n == 0:
        return {"n": 0, **{f"recall@{k}": None for k in K}, "mrr": None}
    return {"n": n, **{f"recall@{k}": round(sum(1 for r in rangen if r and r <= k) / n, 3) for k in K},
            "mrr": round(sum(1 / r for r in rangen if r) / n, 3)}


def samenvatting(uitslagen: list[dict[str, Any]], soorten: list[str]) -> dict[str, Any]:
    """Per vorm het totaal en per soort de maten; `geen_antwoord` apart, met hoeveel er toch terugkwam."""
    uit: dict[str, Any] = {}
    for vorm in VORMEN:
        mee = [u for u in uitslagen if u["vorm"] == vorm and u["soort"] != "geen_antwoord"]
        uit[vorm] = {"totaal": maten([u["rang"] for u in mee]),
                     "per_soort": {s: maten([u["rang"] for u in mee if u["soort"] == s])
                                   for s in soorten if s != "geen_antwoord"},
                     "geen_antwoord": [{"id": u["id"], "treffers": u["aantal"]} for u in uitslagen
                                       if u["vorm"] == vorm and u["soort"] == "geen_antwoord"]}
    return uit


def _pct(x: float | None) -> str:
    return "–" if x is None else f"{x:.0%}"


def rapport(s: dict[str, Any], uitslagen: list[dict[str, Any]], motor: str) -> str:
    """Het meetverslag in Markdown: lijsten per vorm en soort, en de missers bij naam."""
    sam = samenvatting(uitslagen, s["soorten"])
    regels = [f"# Retrieval-eval eigen documenten (motor: {motor})", ""]
    for vorm in VORMEN:
        t = sam[vorm]["totaal"]
        regels += [f"## Vorm: {vorm}", "",
                   f"- **totaal** ({t['n']} vragen): recall@5 {_pct(t['recall@5'])}, recall@10 {_pct(t['recall@10'])}, "
                   f"MRR {t['mrr'] if t['mrr'] is not None else '–'}"]
        for soort, m in sam[vorm]["per_soort"].items():
            regels.append(f"- {soort} ({m['n']}): recall@5 {_pct(m['recall@5'])}, recall@10 {_pct(m['recall@10'])}, "
                          f"MRR {m['mrr'] if m['mrr'] is not None else '–'}")
        geen = ", ".join(f"{g['id']} {g['treffers']}" for g in sam[vorm]["geen_antwoord"])
        regels.append(f"- geen antwoord (treffers die toch terugkwamen): {geen or '–'}")
        mis = [u for u in uitslagen if u["vorm"] == vorm and u["soort"] != "geen_antwoord" and not u["rang"]]
        regels.append("- niet gevonden: " + (", ".join(f"{u['id']} ({u['soort']}: {u['tekst']!r})" for u in mis)
                                             or "–"))
        regels.append("")
    return "\n".join(regels)


async def _laad_document(sleutel: str, doc: dict[str, Any], basis: Path) -> str:
    """Zet een document klaar bij de meeteigenaar en geef zijn id."""
    if doc.get("pad"):
        inhoud = (basis / doc["pad"]).read_bytes()
        rij, _ = await store.ontvang(EIGENAAR, Path(doc["pad"]).name, "application/pdf", inhoud, doc["titel"])
        await store.verwerk(rij["id"])
    else:
        paginas = doc["paginas"]
        inhoud = "\n\n".join(paginas).encode("utf-8")
        rij, _ = await store.ontvang(EIGENAAR, f"{sleutel}.txt", "text/plain", inhoud, doc["titel"])
        # Zoals na de extractie van een PDF: tekst per pagina, met masker en chunks van de store zelf.
        await store._naar(rij["id"], "ontvangen", "verwerken", eenheid=store.PAGINA)
        await store._leg_vast(rij["id"], paginas)
    status = (await store.lees(rij["id"], EIGENAAR))["status"]
    if status != "klaar":
        raise RuntimeError(f"{sleutel}: status {status}")
    return rij["id"]


async def meet(s: dict[str, Any], basis: Path = SET.parent) -> list[dict[str, Any]]:
    """Laad de documenten en zoek elke vraag in beide vormen over alle documenten van de meeteigenaar."""
    ids = {k: await _laad_document(k, d, basis) for k, d in s["documenten"].items()}
    uitslagen = []
    for v in s["vragen"]:
        for vorm in VORMEN:
            treffers = (await store.zoek(EIGENAAR, v[vorm], None, LIMIET))["treffers"]
            doc_id = ids.get(v.get("document") or "", "")
            uitslagen.append({"id": v["id"], "soort": v["soort"], "vorm": vorm, "tekst": v[vorm],
                              "aantal": len(treffers),
                              "rang": rang(treffers, doc_id, v["verwacht"]) if v["verwacht"] else None,
                              "top": [{"document": next((k for k, i in ids.items() if i == t["document_id"]), "?"),
                                       "pagina": t["pagina"], "score": round(t["score"], 4)} for t in treffers[:3]]})
    return uitslagen


async def _op_postgres(dsn: str, s: dict[str, Any], basis: Path) -> list[dict[str, Any]]:
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    schema = f"meting_{uuid.uuid4().hex}"
    beheer = create_async_engine(dsn)
    async with beheer.begin() as conn:
        await conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    db.init_engine(dsn, connect_args={"server_settings": {"search_path": schema}})
    try:
        await db.create_all()
        await db.reconcile_schema()
        return await meet(s, basis)
    finally:
        await db.dispose_engine()
        async with beheer.begin() as conn:
            await conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        await beheer.dispose()


async def _op_sqlite(s: dict[str, Any], basis: Path) -> list[dict[str, Any]]:
    db.init_engine("sqlite+aiosqlite://")
    try:
        await db.create_all()
        return await meet(s, basis)
    finally:
        await db.dispose_engine()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--dsn", default=os.environ.get("ANNOTATIE_TEST_DSN", ""), help="Postgres; leeg = SQLite")
    p.add_argument("--set", type=Path, default=SET)
    p.add_argument("--uit", type=Path, help="map voor uitslagen.json en rapport.md")
    a = p.parse_args(argv)
    s = laad_set(a.set)
    fouten = vormfouten(s)
    if fouten:
        print("\n".join(fouten), file=sys.stderr)
        return 2
    basis = a.set.parent
    uitslagen = asyncio.run(_op_postgres(a.dsn, s, basis) if a.dsn else _op_sqlite(s, basis))
    md = rapport(s, uitslagen, "postgres" if a.dsn else "sqlite")
    if a.uit:
        a.uit.mkdir(parents=True, exist_ok=True)
        (a.uit / "uitslagen.json").write_text(json.dumps({"samenvatting": samenvatting(uitslagen, s["soorten"]),
                                                          "uitslagen": uitslagen}, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
        (a.uit / "rapport.md").write_text(md + "\n", encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
