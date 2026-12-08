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


def _begrippen(data: dict) -> dict[str, Any]:
    """De begrippen en per markering het begrip dat ze primair aanduidt (`primair`, voor de regelmeting)."""
    return {"begrippen.json": data["begrippen"], "primair.json": data["primair"]}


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
        **_begrippen(_ok(bff("GET", f"{wg}/begrippen"), "Begrippen")),
        "regels.json": regels,
        "regelketen.json": _ok(bff("GET", f"{wg}/regels/hierarchie"), "Hiërarchie"),
        "open_punten.json": _ok(bff("GET", f"{wg}/open-punten"), "Open punten")["open_punten"],
        "parameterwaarden.json": _ok(bff("GET", f"{wg}/parameterwaarden"), "Parameterwaarden")["parameterwaarden"],
        "scenarios.json": {"scenarios": scenarios, "naspelen": naspelen,
                           "controle": _ok(bff("GET", f"{wg}/scenarios/controle"), "Controle")},
        "herleiding.json": _ok(bff("GET", f"{wg}/herleiding?ingang=soort"), "Herleiding"),
        "toets.json": _ok(bff("GET", f"{wg}/toets"), "Toets"),
    }


# --- de regelmeting (fase 4b, `eval/regels_meting.py`) -----------------------------------------------------------------
#
# `--regelset` maakt uit de losse bestanden één set in de vorm `regelmeting/1`: het dossier zoals de api het geeft, en de
# verwachting van het team. De verwachting komt uit de geaccordeerde regels; de uitsluiting is het oordeel van de jurist.

REGELSET = HIER / "regelsets" / "termijnen.json"
DRAGERSOORT = {"Afleidingsregel": "afleidingsregel", "Rechtsbetrekking": "rechtsbetrekking",
               "Tijdsaanduiding": "tijdsaanduiding"}

#: Sluiten de gevallen van één uitvoer elkaar uit? Het oordeel van de jurist, per uitvoerbegrip (naam) en paar.
#: Een kant is een label, of (regel, label) als het label niet eenduidig is: de drie regels voor `vervaldag` (R2, R3, R4)
#: dragen dezelfde labels.
R2, R3, R4 = ("5d7792df-4495-409f-ada8-91d78221b8b1", "483f0890-ca75-4e8d-becc-a03abdd4b8d9",
              "b74692a1-929f-4933-b4af-4091a5313c1c")
UITSLUITING: dict[str, list[tuple[Any, Any, str]]] = {
    "aantal termijnen": [("lid 5", "lid 6", "sluiten_uit"), ("lid 5", "lid 7", "sluiten_uit"),
                         ("lid 6", "lid 7", "sluiten_uit")],
    "termijnbedrag": [("lid 5", "lid 6", "sluiten_uit"), ("lid 5", "lid 7", "sluiten_niet_uit"),
                      ("lid 6", "lid 7", "sluiten_niet_uit")],
    "vervaldag": [
        # R4: het aantal termijnen volgt uit één lid van art. 9 (zoals R1).
        ((R4, "lid 5"), (R4, "lid 6"), "sluiten_uit"), ((R4, "lid 5"), (R4, "lid 7"), "sluiten_uit"),
        ((R4, "lid 6"), (R4, "lid 7"), "sluiten_uit"),
        # R2 (lid 1 via lid 4) en R4: lid 5 en 6 kunnen tot één termijn leiden (november, december), en dan geldt lid 4;
        # lid 7 geeft altijd twaalf termijnen.
        ((R2, ""), (R4, "lid 5"), "sluiten_niet_uit"), ((R2, ""), (R4, "lid 6"), "sluiten_niet_uit"),
        ((R2, ""), (R4, "lid 7"), "sluiten_uit"),
        # R3 (Leidraad, een maand na de dagtekening) zegt niet op welke aanslagen hij ziet: niet vast te stellen.
        ((R2, ""), (R3, ""), "niet_vast_te_stellen"), ((R3, ""), (R4, "lid 5"), "niet_vast_te_stellen"),
        ((R3, ""), (R4, "lid 6"), "niet_vast_te_stellen"), ((R3, ""), (R4, "lid 7"), "niet_vast_te_stellen"),
    ],
    "wijze van uitbetaling": [("in één keer", "anders", "sluiten_uit")],
    "tijdstip van verrekening": [("rij 2", "rij 1", "sluiten_uit")],
}


def _lees(naam: str) -> Any:
    return json.loads((UIT / naam).read_text(encoding="utf-8"))


def _kant(kant: Any) -> Any:
    return {"regel_id": kant[0], "geval": kant[1]} if isinstance(kant, tuple) else kant


def _verwacht(bepalingen: list[dict], begrippen: list[dict], regels: list[dict], keten: dict) -> dict[str, Any]:
    klasse = {m["id"]: m["klasse"] for b in bepalingen for m in b["markeringen"]}
    naam = {b["id"]: b["inhoud"]["naam"] for b in begrippen}
    dragers: dict[str, list[str]] = {s: [] for s in DRAGERSOORT.values()}
    verwachte_regels = []
    for r in regels:
        grond = [d["element_id"] for d in r["dragers"] if d["rol"] == "grondslag"]
        for e in grond:
            soort = DRAGERSOORT.get(klasse.get(e, ""))
            if soort and e not in dragers[soort]:
                dragers[soort].append(e)
        i = r["inhoud"]
        verwachte_regels.append({"uitvoer": naam[i["uitvoer_begrip_id"]], "soort": i["soort"],
                                 "invoer": [naam[x["begrip_id"]] for x in i["invoer"]],
                                 "gevallen": len(i["gevallen"]), "grondslag": sorted(grond)})
    gaten = {(g["code"], s["id"]) for b in bepalingen for s in b["skelet"].get("regels") or []
             for g in s.get("gaten") or [] if g.get("code")}
    gaten |= {(g["code"], r["id"]) for r in regels for g in r["gaten"] if g.get("code")}
    gaten |= {(s["code"], ",".join(s.get("regel_ids") or [])) for s in keten.get("signalen") or [] if s.get("code")}
    per_naam = {naam[r["inhoud"]["uitvoer_begrip_id"]]: r["inhoud"]["uitvoer_begrip_id"] for r in regels}
    return {
        "dragers": dragers,
        "regels": verwachte_regels,
        "gaten": [{"code": c, "waar": w} for c, w in sorted(gaten)],
        "uitsluiting": [{"uitvoer_begrip_id": per_naam[u],
                         "paren": [{"a": _kant(a), "b": _kant(b), "uitkomst": k} for a, b, k in p]}
                        for u, p in UITSLUITING.items()],
        "kringen": [list(s.get("regel_ids") or []) for s in keten.get("signalen") or [] if s.get("code") == "kring"],
    }


def regelset() -> dict[str, Any]:
    """De set voor `eval/regels_meting.py`, uit de losse bestanden van deze map."""
    werkgebied, bepalingen = _lees("werkgebied.json"), _lees("bepalingen.json")
    begrippen, regels, keten = _lees("begrippen.json"), _lees("regels.json"), _lees("regelketen.json")
    return {
        "schema": "regelmeting/1", "naam": "termijnen",
        "toelichting": "Het werkgebied Termijnen van 8 december 2026 (fase 4c), uit eval/regels_termijnen/ met "
                       "bevries_regels_termijnen.py --regelset. De verwachting komt uit de geaccordeerde regels R1-R8 "
                       "(dragers met rol grondslag, invoer op volgorde, aantal gevallen), de gaten met een code van de "
                       "api (skelet, regel, keten) en het oordeel van de jurist over de uitsluiting.",
        "dossier": {
            "schema": "regelset/1", "werkgebied_id": werkgebied["id"],
            "bepalingen": [{"bron_iri": b["bron_iri"], "label": b["label"], "rol": b["rol"],
                            "lijst": {"elementen": b["markeringen"], "relaties": b["relaties"]}, "skelet": b["skelet"]}
                           for b in bepalingen],
            "begrippen": [{"id": b["id"], "naam": b["inhoud"]["naam"], "status": b["status"]} for b in begrippen],
            "primair": _lees("primair.json"),
            "regels": regels,
            "keten": keten,
        },
        "verwacht": _verwacht(bepalingen, begrippen, regels, keten),
    }


def main() -> int:
    if "--regelset" in sys.argv[1:]:
        REGELSET.parent.mkdir(exist_ok=True)
        REGELSET.write_text(json.dumps(regelset(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(REGELSET.relative_to(HIER.parent))
        return 0
    from importeer_regels_termijnen import bff_client  # noqa: PLC0415 - het pad komt hierboven

    bff = bff_client(os.environ["WETSANALYSE_ACC_URL"], os.environ["WETSANALYSE_ACC_TOKEN"].strip())
    UIT.mkdir(exist_ok=True)
    for naam, inhoud in bevries(bff).items():
        (UIT / naam).write_text(json.dumps(schoon(inhoud), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(naam)
    return 0


if __name__ == "__main__":
    sys.exit(main())
