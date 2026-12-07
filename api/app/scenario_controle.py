"""De controle van 1e (G10d, plan methode-gaten fase 2c): deelvragen en gebeurtenissen verbonden.

Elke deelvraag hoort bij een of meer gebeurtenissen uit een scenario, en elke gebeurtenis bij een of meer deelvragen.
Wat geen tegenhanger heeft, staat gemotiveerd buiten het werkgebied (skill wetsanalyse, `references/juridisch-scenario.md`).
Deterministisch, uit Postgres. De werkplek, het rapport en later de toets van G5 lezen deze ene functie; er is geen
tweede telling.

- `deelvragen_zonder_stap`: actieve deelvragen zonder geldige stap en zonder `buiten_scenario`. Een deelvraag over het
  begrippenkader hoeft geen gebeurtenis te hebben (K5); ze staat hier alleen als ze aan een stap hing die verdween.
- `stappen_zonder_deelvraag`: stappen zonder deelvraag en zonder `buiten_werkgebied`.
- `scenarios_zonder_happy`: de scenario's van een werkgebied dat er wel heeft, maar geen happy scenario.

Fase 2e voegt hier de controles van M02 §3.6.1 aan toe.
"""
from __future__ import annotations

from sqlalchemy import select

from . import db
from .werkgebied_contracts import DeelvraagSoort
from .werkgebied_store import werkgebied_rij


async def controle_in(conn, werkgebied_id: str) -> dict:
    from . import scenario_store, werkgebied_deelvragen
    vragen = [d for d in await werkgebied_deelvragen.lijst_in(conn, werkgebied_id) if d["status"] == "actief"]
    stappen = await scenario_store.stappen_in(conn, werkgebied_id)
    k = db.werkgebied_deelvraag_koppelingen
    ooit = set((await conn.execute(select(k.c.deelvraag_id).where(
        k.c.soort == "stap", k.c.deelvraag_id.in_([d["id"] for d in vragen])))).scalars()) if vragen else set()

    def zonder(d: dict) -> bool:
        if d["stappen"] or d["buiten_scenario"]:
            return False
        # Een begrippenkadervraag mag zonder gebeurtenis; alleen een koppeling die wegviel, meldt hem.
        return d["soort"] != DeelvraagSoort.begrippenkader.value or d["id"] in ooit

    gekoppeld = {x for d in vragen for x in d["stappen"]}
    t = db.scenarios
    scenarios = (await conn.execute(select(t.c.id, t.c.nr, t.c.inhoud).where(t.c.werkgebied_id == werkgebied_id)
                                    .order_by(t.c.volgorde, t.c.nr))).all()
    zonder_happy = [] if any(r.inhoud.get("happy") for r in scenarios) else [
        {"id": r.id, "sid": scenario_store.sid(r.nr), "naam": r.inhoud.get("naam", "")} for r in scenarios]
    uit = {
        "deelvragen_zonder_stap": [{"id": d["id"], "vraag": d["vraag"], "soort": d["soort"],
                                    "stap_verdwenen": d["id"] in ooit} for d in vragen if zonder(d)],
        "stappen_zonder_deelvraag": [{k_: st[k_] for k_ in ("id", "scenario_id", "sid", "nr", "gebeurtenis")}
                                     for st in stappen.values() if st["id"] not in gekoppeld and not st["buiten_werkgebied"]],
        "scenarios_zonder_happy": zonder_happy,
    }
    uit["in_orde"] = not any(uit.values())
    uit["telling"] = {"deelvragen": len(vragen), "stappen": len(stappen), "scenarios": len(scenarios),
                      "deelvragen_buiten_scenario": sum(1 for d in vragen if d["buiten_scenario"] and not d["stappen"]),
                      "stappen_buiten_werkgebied": sum(1 for st in stappen.values() if st["buiten_werkgebied"])}
    return uit


async def controle(werkgebied_id: str) -> dict:
    """De controle van 1e voor één werkgebied (404 als het er niet is)."""
    async with db.get_engine().connect() as conn:
        await werkgebied_rij(conn, werkgebied_id)
        return await controle_in(conn, werkgebied_id)
