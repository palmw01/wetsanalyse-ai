#!/usr/bin/env python3
"""De retrieval-eval van de eigen documenten (ADR-019 fase 5a, `docs/architectuur/plan-documenten-fase5.md`).

    cd api && uv run python scripts/meet_documenten_zoeken.py --dsn postgresql://… --uit <map>

Meet `documenten_store.zoek` zonder Lex en zonder model: elke vraag uit `documenten_zoeken.json` in twee vormen (de
vraag van de jurist en de zoekwoorden van het model), met recall@5, recall@10 en MRR per soort. De documenten komen
als tekst per pagina rechtstreeks in de store (`_leg_vast`, zoals na de extractie van een PDF); een openbaar document
met `bron` en `sha256` haalt het script op (of uit `--cache`), toetst de hash en stuurt het door de echte upload en
extractie. `--zonder-extern` laat die documenten en hun vragen weg (de tests: geen netwerk).

Twee corpora (plan fase 5, 5g): de eigen documenten van één gebruiker, en een kennisbank in het klein. Een document met
`kennisbank: true` gaat als stuk in de kennisbank (scope `platform`), en een vraag met `corpus: kennisbank` zoekt daar
(`zoek(…, kennisbank=True)`). Een document met `bestand` is een Markdown-bestand naast de set; het gaat door de echte
upload en extractie, in blokken. Een verwachting zonder `pagina` raakt in elk blok of elke pagina van het document.

Zonder `--dsn` draait het op SQLite: dan telt `_zoek_python` de termen, en dat is niet wat acceptatie doet. Een meting
voor het meetlogboek draait dus altijd op Postgres, in een eigen schema dat na afloop weer weg is.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import urllib.request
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
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "wetsanalyse-meting"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
CORPORA = ("eigen", "kennisbank")
#: Wie de stukken in de kennisbank uploadt (de audit; de eigenaar is `documenten_store.KENNISBANK`).
BEHEERDER = "meting-beheerder"


def laad_set(pad: Path = SET) -> dict[str, Any]:
    """De set, met de tekst van elk document met `bestand` (een pad naast de set) in `tekst`."""
    s = json.loads(pad.read_text(encoding="utf-8"))
    for doc in (s.get("documenten") or {}).values():
        if doc.get("bestand"):
            bestand = pad.parent / doc["bestand"]
            doc["tekst"] = bestand.read_text(encoding="utf-8") if bestand.is_file() else ""
    return s


def corpus(v: dict[str, Any]) -> str:
    return v.get("corpus") or "eigen"


def _norm(tekst: str) -> str:
    """Zoals een lezer de tekst ziet: een afbreekteken (U+FFFE, meting 4d) telt niet, witruimte is één spatie."""
    return re.sub(r"\s+", " ", tekst.replace(AFBREEKTEKEN, "")).strip()


def _documentfouten(sleutel: str, doc: dict[str, Any]) -> list[str]:
    if not doc.get("titel") or not (doc.get("paginas") or doc.get("bron") or doc.get("tekst")):
        return [f"{sleutel}: titel en paginas (of bron of bestand) zijn verplicht"]
    if doc.get("bron") and (not str(doc["bron"]).startswith("https://")
                            or not _SHA256.match(str(doc.get("sha256") or ""))):
        return [f"{sleutel}: een bron is een https-adres met een sha256"]
    return []


def vormfouten(s: dict[str, Any]) -> list[str]:
    """Wat er niet klopt aan de set; leeg als ze bruikbaar is. Elke verwachte tekst staat letterlijk op zijn pagina."""
    fouten: list[str] = []
    soorten, docs = set(s.get("soorten") or []), s.get("documenten") or {}
    ids = [v.get("id") for v in s.get("vragen") or []]
    fouten += [f"dubbel id {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    fouten += [f for sleutel, doc in docs.items() for f in _documentfouten(sleutel, doc)]
    for v in s.get("vragen") or []:
        vid = v.get("id")
        if corpus(v) not in CORPORA:
            fouten.append(f"{vid}: onbekend corpus {v.get('corpus')!r}")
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
        if corpus(v) != ("kennisbank" if doc.get("kennisbank") else "eigen"):
            fouten.append(f"{vid}: het corpus past niet bij het document")
        if not v.get("verwacht"):
            fouten.append(f"{vid}: geen verwachting")
        fouten += [f for w in v.get("verwacht") or [] for f in _verwachtfouten(vid, v["document"], doc, w)]
    return fouten


def _verwachtfouten(vid: str, sleutel: str, doc: dict[str, Any], w: dict[str, Any]) -> list[str]:
    """Staat één verwachte tekst waar de set zegt? Bij een bestand ergens in de tekst (de blokken kennen we pas na de
    extractie), bij een extern document pas na de extractie (`tekstfouten`), anders op zijn pagina."""
    nr, paginas = w.get("pagina"), doc.get("paginas")
    if doc.get("tekst"):
        if not w.get("tekst") or _norm(w["tekst"]) not in _norm(doc["tekst"]):
            return [f"{vid}: de verwachte tekst staat niet in {sleutel}"]
        return []
    if paginas is None:
        return [] if isinstance(nr, int) and nr >= 1 and w.get("tekst") else [f"{vid}: pagina en tekst zijn verplicht"]
    if not isinstance(nr, int) or not 1 <= nr <= len(paginas):
        return [f"{vid}: pagina {nr!r} bestaat niet"]
    if not w.get("tekst") or _norm(w["tekst"]) not in _norm(paginas[nr - 1]):
        return [f"{vid}: de verwachte tekst staat niet op p. {nr}"]
    return []


def tekstfouten(s: dict[str, Any], sleutel: str, paginas: list[str]) -> list[str]:
    """Na de extractie: staat elke verwachte tekst letterlijk op zijn pagina (of, zonder pagina, in één blok)?"""
    fouten = []
    for v in s["vragen"]:
        if v.get("document") != sleutel:
            continue
        for w in v["verwacht"]:
            nr = w.get("pagina")
            if nr is None:
                if not any(_norm(w["tekst"]) in _norm(p) for p in paginas):
                    fouten.append(f"{v['id']}: de verwachte tekst staat in geen enkel blok van het document")
            elif nr > len(paginas) or _norm(w["tekst"]) not in _norm(paginas[nr - 1]):
                fouten.append(f"{v['id']}: de verwachte tekst staat niet op p. {nr} van het opgehaalde document")
    return fouten


def zonder_extern(s: dict[str, Any]) -> dict[str, Any]:
    """De set zonder de documenten die opgehaald moeten worden, en zonder hun vragen."""
    extern = {k for k, d in s["documenten"].items() if d.get("bron")}
    return {**s, "documenten": {k: d for k, d in s["documenten"].items() if k not in extern},
            "vragen": [v for v in s["vragen"] if v.get("document") not in extern]}


def haal(doc: dict[str, Any], cache: Path = CACHE) -> bytes:
    """Het openbare document uit de cache of van zijn bron, alleen als de sha256 klopt."""
    pad = cache / f"{doc['sha256']}.pdf"
    if pad.exists():
        inhoud = pad.read_bytes()
    else:
        if not str(doc["bron"]).startswith("https://"):
            raise RuntimeError(f"{doc['bron']}: alleen https")
        verzoek = urllib.request.Request(doc["bron"], headers={"User-Agent": "wetsanalyse-meting"})  # noqa: S310
        with urllib.request.urlopen(verzoek, timeout=120) as antwoord:  # noqa: S310 – https, hierboven getoetst
            inhoud = antwoord.read()
    if hashlib.sha256(inhoud).hexdigest() != doc["sha256"]:
        raise RuntimeError(f"{doc['bron']}: de sha256 klopt niet (is het document gewijzigd?)")
    cache.mkdir(parents=True, exist_ok=True)
    pad.write_bytes(inhoud)
    return inhoud


def raakt(treffer: dict[str, Any], document_id: str, verwacht: list[dict[str, Any]]) -> bool:
    """Een treffer raakt als hij op een verwachte pagina van het goede document staat en de verwachte tekst bevat.
    Zonder pagina in de verwachting telt elke pagina (of elk blok) van het document."""
    return treffer["document_id"] == document_id and any(
        w.get("pagina") in (None, treffer["pagina"]) and _norm(w["tekst"]) in _norm(treffer["tekst"])
        for w in verwacht)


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


def per_corpus(uitslagen: list[dict[str, Any]], soorten: list[str]) -> dict[str, Any]:
    """De samenvatting per corpus dat vragen heeft (`eigen`, `kennisbank`)."""
    return {c: samenvatting([u for u in uitslagen if u.get("corpus", "eigen") == c], soorten)
            for c in CORPORA if any(u.get("corpus", "eigen") == c for u in uitslagen)}


def rapport(s: dict[str, Any], uitslagen: list[dict[str, Any]], motor: str) -> str:
    """Het meetverslag in Markdown: per corpus lijsten per vorm en soort, en de missers bij naam."""
    regels = [f"# Retrieval-eval eigen documenten (motor: {motor})", ""]
    for c in CORPORA:
        mee = [u for u in uitslagen if u.get("corpus", "eigen") == c]
        if mee:
            regels += [f"## Corpus: {c}", "", *_rapport_corpus(s, mee)]
    return "\n".join(regels)


def _rapport_corpus(s: dict[str, Any], uitslagen: list[dict[str, Any]]) -> list[str]:
    sam = samenvatting(uitslagen, s["soorten"])
    regels: list[str] = []
    for vorm in VORMEN:
        t = sam[vorm]["totaal"]
        regels += [f"### Vorm: {vorm}", "",
                   f"- **totaal** ({t['n']} vragen): recall@5 {_pct(t['recall@5'])}, recall@10 {_pct(t['recall@10'])}, "
                   f"MRR {t['mrr'] if t['mrr'] is not None else '–'}"]
        for soort, m in sam[vorm]["per_soort"].items():
            if not m["n"]:
                continue
            regels.append(f"- {soort} ({m['n']}): recall@5 {_pct(m['recall@5'])}, recall@10 {_pct(m['recall@10'])}, "
                          f"MRR {m['mrr'] if m['mrr'] is not None else '–'}")
        geen = ", ".join(f"{g['id']} {g['treffers']}" for g in sam[vorm]["geen_antwoord"])
        regels.append(f"- geen antwoord (treffers die toch terugkwamen): {geen or '–'}")
        mis = [u for u in uitslagen if u["vorm"] == vorm and u["soort"] != "geen_antwoord" and not u["rang"]]
        regels.append("- niet gevonden: " + (", ".join(f"{u['id']} ({u['soort']}: {u['tekst']!r})" for u in mis)
                                             or "–"))
        regels.append("")
    return regels


async def _paginateksten(document_id: str) -> list[str]:
    uit: list[str] = []
    while True:
        deel = await store.paginas(document_id, EIGENAAR, len(uit) + 1, None)
        uit += [p["tekst"] for p in deel["paginas"]]
        if not deel["paginas"] or len(uit) >= deel["document"]["paginas"]:
            return uit


async def _laad_document(s: dict[str, Any], sleutel: str, cache: Path) -> str:
    """Zet een document klaar bij de meeteigenaar en geef zijn id."""
    doc = s["documenten"][sleutel]
    kennis = store.Kennisstuk(door=BEHEERDER, versie="1") if doc.get("kennisbank") else None
    if doc.get("bron"):
        inhoud = await asyncio.to_thread(haal, doc, cache)
        rij, _ = await store.ontvang(EIGENAAR, f"{sleutel}.pdf", "application/pdf", inhoud, doc["titel"], kennis=kennis)
        await store.verwerk(rij["id"])
    elif doc.get("tekst"):
        rij, _ = await store.ontvang(EIGENAAR, f"{sleutel}.md", "text/markdown", doc["tekst"].encode("utf-8"),
                                     doc["titel"], kennis=kennis)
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
    if doc.get("bron") or doc.get("tekst"):
        fouten = tekstfouten(s, sleutel, await _paginateksten(rij["id"]))
        if fouten:
            raise RuntimeError("\n".join(fouten))
    return rij["id"]


async def meet(s: dict[str, Any], cache: Path = CACHE) -> list[dict[str, Any]]:
    """Laad de documenten en zoek elke vraag in beide vormen over alle documenten van de meeteigenaar."""
    ids = {k: await _laad_document(s, k, cache) for k in s["documenten"]}
    uitslagen = []
    for v in s["vragen"]:
        for vorm in VORMEN:
            treffers = (await store.zoek(EIGENAAR, v[vorm], None, LIMIET,
                                         kennisbank=corpus(v) == "kennisbank"))["treffers"]
            doc_id = ids.get(v.get("document") or "", "")
            uitslagen.append({"id": v["id"], "corpus": corpus(v), "soort": v["soort"], "vorm": vorm, "tekst": v[vorm],
                              "aantal": len(treffers),
                              "rang": rang(treffers, doc_id, v["verwacht"]) if v["verwacht"] else None,
                              "top": [{"document": next((k for k, i in ids.items() if i == t["document_id"]), "?"),
                                       "pagina": t["pagina"], "score": round(t["score"], 4)} for t in treffers[:3]]})
    return uitslagen


async def _op_postgres(dsn: str, s: dict[str, Any], cache: Path) -> list[dict[str, Any]]:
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
        return await meet(s, cache)
    finally:
        await db.dispose_engine()
        async with beheer.begin() as conn:
            await conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        await beheer.dispose()


async def _op_sqlite(s: dict[str, Any], cache: Path) -> list[dict[str, Any]]:
    db.init_engine("sqlite+aiosqlite://")
    try:
        await db.create_all()
        return await meet(s, cache)
    finally:
        await db.dispose_engine()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--dsn", default=os.environ.get("ANNOTATIE_TEST_DSN", ""), help="Postgres; leeg = SQLite")
    p.add_argument("--set", type=Path, default=SET)
    p.add_argument("--uit", type=Path, help="map voor uitslagen.json en rapport.md")
    p.add_argument("--cache", type=Path, default=CACHE, help="map voor de opgehaalde openbare documenten")
    p.add_argument("--zonder-extern", action="store_true", help="zonder de openbare documenten (geen netwerk)")
    a = p.parse_args(argv)
    s = laad_set(a.set)
    fouten = vormfouten(s)
    if fouten:
        print("\n".join(fouten), file=sys.stderr)
        return 2
    if a.zonder_extern:
        s = zonder_extern(s)
    try:
        uitslagen = asyncio.run(_op_postgres(a.dsn, s, a.cache) if a.dsn else _op_sqlite(s, a.cache))
    except RuntimeError as fout:
        print(str(fout), file=sys.stderr)
        return 2
    md = rapport(s, uitslagen, "postgres" if a.dsn else "sqlite")
    if a.uit:
        a.uit.mkdir(parents=True, exist_ok=True)
        (a.uit / "uitslagen.json").write_text(json.dumps({"samenvatting": per_corpus(uitslagen, s["soorten"]),
                                                          "uitslagen": uitslagen}, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
        (a.uit / "rapport.md").write_text(md + "\n", encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
