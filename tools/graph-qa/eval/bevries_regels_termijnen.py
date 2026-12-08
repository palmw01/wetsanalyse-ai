#!/usr/bin/env python3
"""Bevriest het werkgebied Termijnen van acceptatie als testset voor de afleidingsregels (plan methode-gaten fase 4,
deel 4c).

    WETSANALYSE_ACC_URL=… WETSANALYSE_ACC_TOKEN=… python tools/graph-qa/eval/bevries_regels_termijnen.py

Leest via de BFF, met een accounttoken uit de omgeving (zoals `api/scripts/importeer_regels_termijnen.py`), en schrijft
naar `tools/graph-qa/eval/regels_termijnen/`: de bepalingen met hun tekst, markeringen, relaties en regelskelet, de
begrippen, de regels, de open punten, de parameterwaarden, de scenario's met hun naspeling, de herleiding en de toets.

Eenmalig: de uitkomst staat in de repo en wordt niet achteraf gewijzigd (zoals een meetbestand). Geen personen en geen
tijdstippen: wie iets deed en wanneer staat in de audit op acceptatie, niet in de set. De id's blijven, want de bestanden
verwijzen naar elkaar.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
from pathlib import Path
from typing import Any

HIER = Path(__file__).resolve().parent
UIT = HIER / "regels_termijnen"
WERKGEBIED_NAAM = "Termijnen"
sys.path.insert(0, str(HIER.parents[2] / "api" / "scripts"))

#: Velden die een persoon, een tijdstip of een interne meting dragen: weg uit de set.
WEG = {"aangemaakt", "aangemaakt_door", "gewijzigd", "gewijzigd_door", "toegevoegd", "toegevoegd_door", "door", "op",
       "beslist_door", "beslist_op", "beoordeeld_door", "beoordeeld_op", "begonnen", "afgerond_op", "bijgewerkt",
       "afgerond", "geproduceerd_door", "trace", "runs", "laatst_gewijzigd", "geaccordeerd_op", "geaccordeerd_door", "beslissingen",
       "gevalideerd_op", "werkgebied_id", "verwijderd", "prullenbak"}


def schoon(waarde: Any) -> Any:
    if isinstance(waarde, dict):
        return {k: schoon(v) for k, v in waarde.items() if k not in WEG}
    if isinstance(waarde, list):
        return [schoon(v) for v in waarde]
    return waarde


def _ok(antwoord: tuple[int, Any], wat: str) -> Any:
    status, data = antwoord
    if status >= 300:
        raise SystemExit(f"{wat}: {status} {json.dumps(data, ensure_ascii=False)[:400]}")
    return data


def _q(iri: str) -> str:
    return urllib.parse.quote(iri, safe="")


def bepalingen(bff, werkgebied: dict) -> list[dict]:
    """Per bronselectie de bepaling: tekst per bronnode, markeringen, relaties en het regelskelet."""
    uit = []
    for sel in werkgebied["bronnen"]:
        iri = sel["bron_iri"]
        vol = _ok(bff("GET", f"/api/annotatie/v2/weergave?bron_iri={_q(iri)}"), f"Weergave {iri}")
        lijst = _ok(bff("GET", f"/api/annotatie/v2/weergave?vorm=lijst&bron_iri={_q(iri)}"), f"Lijst {iri}")
        skelet = _ok(bff("GET", f"/api/annotatie/v2/weergave?vorm=skelet&bron_iri={_q(iri)}"), f"Skelet {iri}")
        uit.append({
            "bron_iri": iri, "label": sel["label"], "rol": sel["rol"], "bereik": sel["bereik"],
            "snapshot_id": sel["snapshot_id"], "bron_hash": sel["bron_hash"],
            "tekst": [{"bron_iri": s["bron_iri"], "label": s.get("label", ""), "tekst": s.get("tekst", "")}
                      for s in vol["segmenten"]],
            "lagen": [{"bron_iri": x["bron_iri"], "status": x.get("status"), "revisie": x.get("revisie")}
                      for x in lijst["lagen"]],
            "markeringen": lijst["elementen"],
            "relaties": lijst["relaties"],
            "impliciet": lijst.get("impliciet", []),
            "skelet": {k: v for k, v in skelet.items() if k not in {"doel", "schema_versie", "vorm"}},
        })
    return uit


def bevries(bff) -> dict[str, Any]:
    data = _ok(bff("GET", "/api/werkgebieden?q=" + _q(WERKGEBIED_NAAM)), "Werkgebieden")
    wid = next(w["id"] for w in data["werkgebieden"] if w["naam"] == WERKGEBIED_NAAM)
    wg = f"/api/werkgebieden/{wid}"
    werkgebied = _ok(bff("GET", wg), "Werkgebied")
    regels = [_ok(bff("GET", f"{wg}/regels/{r['id']}"), f"Regel {r['id']}")
              for r in _ok(bff("GET", f"{wg}/regels"), "Regels")["regels"]]
    scenarios = _ok(bff("GET", f"{wg}/scenarios"), "Scenario's")["scenarios"]
    naspelen = {s["id"]: _ok(bff("GET", f"{wg}/scenarios/{s['id']}/naspelen"), f"Naspelen {s['id']}")
                for s in scenarios}
    return {
        "werkgebied.json": {k: werkgebied[k] for k in ("id", "naam", "analysevraag", "afbakening", "aanleiding",
                                                         "context", "doel", "praktijkvoorbeelden", "gebeurtenis",
                                                         "regelingen", "thema", "peildatum", "bronnen", "deelvragen")},
        "bepalingen.json": bepalingen(bff, werkgebied),
        "begrippen.json": _ok(bff("GET", f"{wg}/begrippen"), "Begrippen")["begrippen"],
        "regels.json": regels,
        "regelketen.json": _ok(bff("GET", f"{wg}/regels/hierarchie"), "Hiërarchie"),
        "open_punten.json": _ok(bff("GET", f"{wg}/open-punten"), "Open punten")["open_punten"],
        "parameterwaarden.json": _ok(bff("GET", f"{wg}/parameterwaarden"), "Parameterwaarden")["parameterwaarden"],
        "scenarios.json": {"scenarios": scenarios, "naspelen": naspelen,
                           "controle": _ok(bff("GET", f"{wg}/scenarios/controle"), "Controle")},
        "herleiding.json": _ok(bff("GET", f"{wg}/herleiding?ingang=soort"), "Herleiding"),
        "toets.json": _ok(bff("GET", f"{wg}/toets"), "Toets"),
    }


def main() -> int:
    from importeer_regels_termijnen import bff_client  # noqa: PLC0415 - het pad komt hierboven

    bff = bff_client(os.environ["WETSANALYSE_ACC_URL"], os.environ["WETSANALYSE_ACC_TOKEN"].strip())
    UIT.mkdir(exist_ok=True)
    for naam, inhoud in bevries(bff).items():
        (UIT / naam).write_text(json.dumps(schoon(inhoud), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(naam)
    return 0


if __name__ == "__main__":
    sys.exit(main())
