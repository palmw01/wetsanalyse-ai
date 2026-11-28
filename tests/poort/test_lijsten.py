"""Het contract van een lijst (de lijstcommando's, `/regelingen`, …) op drie plekken, zonder de onderdelen te importeren.

`packages/bronmodel/bronmodel/lijsten.py` is de bron: de soorten lijsten en de vorm van een lijst. graph-qa bouwt haar
(`agent.models.LIJST_ACTIES` is de actie), de api bewaart haar op het bericht (`lijst` in `gesprek_contracts`), en de
werkplek leest haar met `parseLijst` (`frontend/lib/lijst.ts`). Een veld dat aan één kant anders heet, valt stil weg.
"""
from __future__ import annotations

import ast
import re

from routeboek import FRONTEND, WORTEL

LIJSTEN = WORTEL / "packages" / "bronmodel" / "bronmodel" / "lijsten.py"
TS = FRONTEND / "lib" / "lijst.ts"


def _velden_python(klasse: str) -> set[str]:
    for knoop in ast.parse(LIJSTEN.read_text(encoding="utf-8")).body:
        if isinstance(knoop, ast.ClassDef) and knoop.name == klasse:
            return {s.target.id for s in knoop.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)}
    raise AssertionError(f"{klasse} staat niet in {LIJSTEN}")


def _velden_ts(interface: str) -> set[str]:
    m = re.search(rf"export interface {interface} \{{(.*?)\n?\}}", TS.read_text(encoding="utf-8"), re.S)
    assert m, f"{interface} staat niet in {TS}"
    return set(re.findall(r"\b([a-z_]+)\??:", m.group(1)))


def test_de_vorm_van_een_lijst_is_aan_beide_kanten_gelijk():
    for py, ts in (("Lijst", "Lijst"), ("LijstRij", "LijstRij"), ("Kenmerk", "Kenmerk"), ("RijLabel", "RijLabel"),
                   ("RijDoel", "RijDoel")):
        assert _velden_python(py) == _velden_ts(ts), py


def test_de_acties_van_graph_qa_zijn_de_namen_van_het_register():
    namen = re.findall(r'^\s+LijstSoort\("([a-z_]+)"', LIJSTEN.read_text(encoding="utf-8"), re.M)
    models = (WORTEL / "tools" / "graph-qa" / "agent" / "models.py").read_text(encoding="utf-8")
    m = re.search(r"^LIJST_ACTIES = \((.*?)\)", models, re.M)
    assert m and re.findall(r'"([a-z_]+)"', m.group(1)) == namen


def test_de_api_bewaart_de_lijst_op_het_bericht():
    contracten = (WORTEL / "api" / "app" / "gesprek_contracts.py").read_text(encoding="utf-8")
    store = (WORTEL / "api" / "app" / "gesprek_store.py").read_text(encoding="utf-8")
    assert contracten.count("    lijst: dict = {}") == 2, "BerichtInvoer en Bericht dragen allebei de lijst"
    # `_inhoud` schrijft de velden uit de tabel `_VELDEN` in de JSON-kolom; de lijst gaat er ongewijzigd in.
    velden = store.split("_VELDEN = ", 1)[1].split("\n\n", 1)[0]
    assert 'lijst=inhoud.get("lijst"' in store and '("lijst", None)' in velden and "for veld, zet in _VELDEN" in store \
        and '"lijst"' in store.split("_OPTIONEEL", 1)[1].split(")", 1)[0]
