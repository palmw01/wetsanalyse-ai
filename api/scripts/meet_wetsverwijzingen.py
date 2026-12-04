#!/usr/bin/env python3
"""De meting van X1a (`docs/architectuur/plan-kennis-retrieval.md` §6, X1): herkent de api de wetsverwijzingen goed?

    cd api && uv run python scripts/meet_wetsverwijzingen.py [--uit <map>] [--zonder-extern]

Zonder model en zonder netwerk naar de graaf. De documenten gaan door de echte upload, extractie en verwerking van
`documenten_store` (op SQLite in het geheugen, zoals de 5a-meting zonder `--dsn`); daarna herkent
`document_verwijzingen.leg_vast` de verwijzingen, met de graaf uit de set (`graaf`: de regelingen en de status van de
genoemde artikelen, de stand van acceptatie) achter een nep-endpoint. De openbare PDF's komen uit de cache van 5a of van
hun bron, met een toets op de sha256 (`--zonder-extern` laat ze weg).

Een herkende verwijzing raakt een label als hun spans overlappen. De maten:

- herkenning: precisie (geraakte herkende / alle herkende) en recall (geraakte labels / alle labels);
- koppeling (de poort van X1a, ≥ 0,95): van de verwijzingen met een bronnode, het deel waarvan de bronnode klopt.
  Klopt is: zelfde regeling en artikel, en hetzelfde lid of geen lid (het artikel is minder precies, niet verkeerd).
  Een bronnode zonder label telt als fout. Recall: de labels met een BWB-id die een goede bronnode kregen;
- streng: dezelfde precisie over elke herkende verwijzing met een BWB-id, vóór de graafcontrole;
- status: het deel van de geraakte labels met de verwachte status.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx  # noqa: E402
import meet_documenten_zoeken as vijf_a  # noqa: E402
from bronmodel import parse_rows  # noqa: E402

from app import db, document_verwijzingen as dv  # noqa: E402

SET = Path(__file__).with_name("wetsverwijzingen_set.json")
DREMPEL = 0.95


def laad(pad: Path = SET) -> dict[str, Any]:
    """De set, met de documenten uit `documenten_zoeken.json` die hij noemt."""
    s = json.loads(pad.read_text(encoding="utf-8"))
    bron = vijf_a.laad_set()
    docs = {k: bron["documenten"][k] for k in s["uit_documenten_zoeken"]}
    return {**s, "documenten": {**docs, **s["documenten"]}}


def vormfouten(s: dict[str, Any]) -> list[str]:
    """Wat aan de set niet klopt: een onbekend document, een onbekende status, een label zonder tekst."""
    fouten = []
    for i, label in enumerate(s["labels"]):
        if label["doc"] not in s["documenten"]:
            fouten.append(f"label {i}: onbekend document {label['doc']}")
        if label["status"] not in dv.STATUSSEN:
            fouten.append(f"label {i}: onbekende status {label['status']}")
        if not label.get("tekst") or label.get("nr", 1) < 1:
            fouten.append(f"label {i}: geen tekst of geen geldig nummer")
        if label["status"] != "onbekend" and not label.get("bwb_id"):
            fouten.append(f"label {i}: status {label['status']} zonder bwb_id")
    return fouten


def graaf_transport(graaf: dict[str, Any]) -> httpx.MockTransport:
    """Een SPARQL-endpoint met de stand uit de set: de regelingen, en per bronnode haar status."""
    def rij(**velden: str) -> dict[str, Any]:
        return {k: {"type": "uri" if k in ("r", "n") else "literal", "value": v} for k, v in velden.items()}

    def antwoord(verzoek: httpx.Request) -> httpx.Response:
        query = parse_qs(verzoek.content.decode())["query"][0]
        if "bwb:Regeling" in query:
            rijen = [rij(r=f"urn:bwb:{r['bwb_id']}", citeertitel=r["citeertitel"], afkortingen="|".join(r["afkortingen"]))
                     for r in graaf["regelingen"]]
        else:
            gevraagd = [d.strip("<>") for d in query.split("VALUES ?n {")[1].split("}")[0].split()]
            rijen = [rij(n=iri, status=graaf["knopen"][iri]) for iri in gevraagd if iri in graaf["knopen"]]
        return httpx.Response(200, json={"head": {"vars": []}, "results": {"bindings": rijen}})

    return httpx.MockTransport(antwoord)


def spans(tekst: str, label: dict[str, Any]) -> tuple[int, int]:
    pos = -1
    for _ in range(label.get("nr", 1)):
        pos = tekst.index(label["tekst"], pos + 1)
    return pos, pos + len(label["tekst"])


def koppeling_klopt(rij: dict[str, Any], label: dict[str, Any] | None) -> bool:
    if label is None or not label.get("bwb_id") or rij["bwb_id"] != label["bwb_id"]:
        return False
    if (rij["artikel"] or None) != label.get("artikel"):
        return False
    return not rij["lid"] or rij["lid"] == label.get("lid")


def vergelijk(s: dict[str, Any], rijen: dict[str, list[dict[str, Any]]],
              paginas: dict[str, list[str]]) -> dict[str, Any]:
    """Per herkende verwijzing het label dat ze raakt, en de maten."""
    labels = [{**lab, "span": spans(paginas[lab["doc"]][lab["pagina"] - 1], lab)} for lab in s["labels"]]
    herkend, geraakt = [], set()
    for doc, lijst in rijen.items():
        for r in lijst:
            raak = next((i for i, lab in enumerate(labels) if lab["doc"] == doc and lab["pagina"] == r["pagina"]
                         and r["start"] < lab["span"][1] and lab["span"][0] < r["eind"]), None)
            if raak is not None:
                geraakt.add(raak)
            tekst = paginas[doc][r["pagina"] - 1][r["start"]:r["eind"]]
            herkend.append({"doc": doc, "pagina": r["pagina"], "tekst": tekst, "status": r["status"],
                            "bwb_id": r["bwb_id"], "artikel": r["artikel"], "lid": r["lid"], "bron_iri": r["bron_iri"],
                            "label": raak})
    def deel(teller: int, noemer: int) -> float | None:
        return round(teller / noemer, 3) if noemer else None

    met_bron = [h for h in herkend if h["bron_iri"]]
    goed = [h for h in met_bron if koppeling_klopt(h, labels[h["label"]] if h["label"] is not None else None)]
    met_bwb = [h for h in herkend if h["bwb_id"]]
    streng = [h for h in met_bwb if koppeling_klopt(h, labels[h["label"]] if h["label"] is not None else None)]
    labels_bwb = [i for i, lab in enumerate(labels) if lab.get("bwb_id")]
    gekoppeld = {h["label"] for h in goed}
    geraakte_paren = [(h, labels[h["label"]]) for h in herkend if h["label"] is not None]
    for lab in labels:
        del lab["span"]
    return {
        "herkenning": {"herkend": len(herkend), "labels": len(labels), "geraakt": len(geraakt),
                       "precisie": deel(sum(1 for h in herkend if h["label"] is not None), len(herkend)),
                       "recall": deel(len(geraakt), len(labels))},
        "koppeling": {"met_bronnode": len(met_bron), "goed": len(goed), "precisie": deel(len(goed), len(met_bron)),
                      "labels_met_bwb": len(labels_bwb), "recall": deel(len(gekoppeld & set(labels_bwb)), len(labels_bwb)),
                      "exact_met_lid": sum(1 for h in goed if h["lid"] == (labels[h["label"]].get("lid") or ""))},
        "streng": {"met_bwb": len(met_bwb), "goed": len(streng), "precisie": deel(len(streng), len(met_bwb))},
        "status": {"geraakt": len(geraakte_paren),
                   "goed": sum(1 for h, lab in geraakte_paren if h["status"] == lab["status"]),
                   "per_status": {st: sum(1 for h in herkend if h["status"] == st) for st in dv.STATUSSEN}},
        "gemist": [lab for i, lab in enumerate(labels) if i not in geraakt],
        "fout_gekoppeld": [h for h in met_bwb if h not in streng],
        "herkend": herkend,
    }


async def _select(client: httpx.AsyncClient, query: str) -> list[dict]:
    """`graaf_client.sparql_select` tegen het nep-endpoint, zonder `GRAPHDB_URL`."""
    r = await client.post("https://graaf.meting.invalid/", data={"query": query})
    r.raise_for_status()
    return parse_rows(r.json())


async def meet(s: dict[str, Any], cache: Path = vijf_a.CACHE) -> dict[str, Any]:
    leeg = {**s, "vragen": []}
    rijen, paginas = {}, {}
    echte, dv.sparql_select = dv.sparql_select, _select
    dv._cache.clear()
    try:
        async with httpx.AsyncClient(transport=graaf_transport(s["graaf"])) as client:
            for sleutel in s["documenten"]:
                doc_id = await vijf_a._laad_document(leeg, sleutel, cache)
                if await dv.leg_vast(doc_id, client) is None:
                    raise RuntimeError(f"{sleutel}: de verwijzingen zijn niet herkend")
                rijen[sleutel] = await dv.van_document(doc_id)
                paginas[sleutel] = await vijf_a._paginateksten(doc_id)
    finally:
        dv.sparql_select = echte
        dv._cache.clear()
    return vergelijk(s, rijen, paginas)


async def _op_sqlite(s: dict[str, Any], cache: Path) -> dict[str, Any]:
    db.init_engine("sqlite+aiosqlite://")
    try:
        await db.create_all()
        return await meet(s, cache)
    finally:
        await db.dispose_engine()


def rapport(u: dict[str, Any]) -> str:
    h, k, st, ss = u["herkenning"], u["koppeling"], u["streng"], u["status"]
    regels = [
        "# Meting X1a: wetsverwijzingen in documenten", "",
        f"- herkenning: precisie {h['precisie']}, recall {h['recall']} ({h['herkend']} herkend, {h['labels']} labels, "
        f"{h['geraakt']} geraakt)",
        f"- koppeling (de poort, ≥ {DREMPEL}): precisie {k['precisie']} ({k['goed']} van {k['met_bronnode']} met een "
        f"bronnode), recall {k['recall']} (van {k['labels_met_bwb']} labels met een BWB-id); {k['exact_met_lid']} ook "
        "op het lid",
        f"- streng, vóór de graafcontrole: precisie {st['precisie']} ({st['goed']} van {st['met_bwb']} met een BWB-id)",
        f"- status: {ss['goed']} van {ss['geraakt']} geraakte labels; per status {ss['per_status']}",
        "", "## Gemist", "",
        *[f"- {lab['doc']} p. {lab['pagina']}: “{' '.join(lab['tekst'].split())}” ({lab['status']})" for lab in u["gemist"]],
        "", "## Fout gekoppeld (streng)", "",
        *[f"- {f['doc']} p. {f['pagina']}: “{' '.join(f['tekst'].split())}” → {f['bwb_id']} art. {f['artikel'] or '–'} "
          f"({f['status']})" for f in u["fout_gekoppeld"]],
        "", "## Herkend zonder label", "",
        *[f"- {f['doc']} p. {f['pagina']}: “{' '.join(f['tekst'].split())}” ({f['status']})"
          for f in u["herkend"] if f["label"] is None],
    ]
    return "\n".join(regels)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--set", type=Path, default=SET)
    p.add_argument("--uit", type=Path, help="map voor uitslagen.json en rapport.md")
    p.add_argument("--cache", type=Path, default=vijf_a.CACHE)
    p.add_argument("--zonder-extern", action="store_true", help="zonder de openbare PDF's (geen netwerk)")
    a = p.parse_args(argv)
    s = laad(a.set)
    if fouten := vormfouten(s):
        print("\n".join(fouten), file=sys.stderr)
        return 2
    if a.zonder_extern:
        extern = {k for k, d in s["documenten"].items() if d.get("bron")}
        s = {**s, "documenten": {k: d for k, d in s["documenten"].items() if k not in extern},
             "labels": [lab for lab in s["labels"] if lab["doc"] not in extern]}
    uitslag = asyncio.run(_op_sqlite(s, a.cache))
    md = rapport(uitslag)
    if a.uit:
        a.uit.mkdir(parents=True, exist_ok=True)
        (a.uit / "uitslagen.json").write_text(json.dumps(uitslag, ensure_ascii=False, indent=1), encoding="utf-8")
        (a.uit / "rapport.md").write_text(md + "\n", encoding="utf-8")
    print(md)
    return 0 if (uitslag["koppeling"]["precisie"] or 0) >= DREMPEL else 1


if __name__ == "__main__":
    sys.exit(main())
