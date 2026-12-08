"""Elke soort aanhaking van een open punt heeft een keten in de herleiding (G4, plan methode-gaten fase 3 §4).

Een open punt hangt aan een regel, geval, markering, begrip, deelvraag, het werkgebied of een stap
(`open_punt_contracts.Aanhaking.soort`). De herleiding (`werkgebied_herleiding.AANHAKINGEN`) volgt elke soort tot de bron.
Komt er een soort bij zonder keten, dan zou de herleiding dat punt stil als *zonder bron* tonen, of erover struikelen.
Statisch gelezen, zonder de api te importeren.
"""
from __future__ import annotations

import ast

from routeboek import WORTEL

APP = WORTEL / "api" / "app"


def _soorten_van_aanhaking() -> list[str]:
    boom = ast.parse((APP / "open_punt_contracts.py").read_text(encoding="utf-8"))
    for klasse in boom.body:
        if isinstance(klasse, ast.ClassDef) and klasse.name == "Aanhaking":
            for veld in klasse.body:
                if isinstance(veld, ast.AnnAssign) and getattr(veld.target, "id", "") == "soort":
                    literal = veld.annotation
                    assert isinstance(literal, ast.Subscript) and getattr(literal.value, "id", "") == "Literal"
                    elts = literal.slice.elts if isinstance(literal.slice, ast.Tuple) else [literal.slice]
                    return [ast.literal_eval(e) for e in elts]
    raise AssertionError("Aanhaking.soort staat niet als Literal in api/app/open_punt_contracts.py")


def _ketens() -> list[str]:
    boom = ast.parse((APP / "werkgebied_herleiding.py").read_text(encoding="utf-8"))
    for knoop in boom.body:
        if isinstance(knoop, ast.Assign) and any(getattr(t, "id", "") == "AANHAKINGEN" for t in knoop.targets):
            assert isinstance(knoop.value, ast.Dict)
            return [ast.literal_eval(k) for k in knoop.value.keys if k is not None]
    raise AssertionError("AANHAKINGEN staat niet in api/app/werkgebied_herleiding.py")


def test_elke_soort_aanhaking_heeft_een_keten():
    soorten, ketens = _soorten_van_aanhaking(), _ketens()
    assert len(soorten) >= 7, soorten
    zonder = sorted(set(soorten) - set(ketens))
    assert not zonder, f"deze soorten aanhaking hebben geen keten in werkgebied_herleiding.AANHAKINGEN: {zonder}"
    overbodig = sorted(set(ketens) - set(soorten))
    assert not overbodig, f"AANHAKINGEN noemt soorten die Aanhaking niet kent: {overbodig}"
