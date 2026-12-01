"""De bronnenrun: de ontdekmethoden op de selectie van een werkgebied (spoor D, fase A).

Eén ingang: `zoek_run`, de zoekfunctie van de bronselectie (spoor J, `nodes/bronselectie.py`). De run maken of
hergebruiken, dan `bronnen_stroom` – de invoer bij de api halen, de methoden toepassen (`bronnen_vinden.vind`) en
de kandidaten terugzetten, het patroon van `begrippen_run.py`. Wat er gevonden is, toont de bronselectie per
deelvraag; deze module zegt alleen of het zoeken lukte.

Met `Zoekprofiel.model_kiest` (aan sinds de meting `bronselectie-2026-11-17-model`) kiest een model de bepalingen per
deelvraag: vooraf de budgetpoort, en het verbruik wordt geboekt op `bronnen-<run>`, idempotent, ook als het zoeken
faalt. Zonder model (een test zonder `maak_llm`, of `legt_zelf_vast` uit) kiest de code, zonder tokens. Events: `status`
per methode, dan `opgeslagen` en `done`; een fout is een `error`, en de api hoort het via `…/mislukt`.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, AsyncIterator, Awaitable, Callable

from .bronnen_vinden import vind
from .config import Settings
from .ports import GraphPort
from .agents import Context
from .wetsanalyse_api import WetsanalyseApi, WetsanalyseApiFout

logger = logging.getLogger(__name__)

WACHT_OP_ANDERE_RUN_S = 120.0
PEIL_S = 2.0

METHODE_NAAM = {"overzicht": "Overzicht op de analysevraag", "deelvraag": "Overzicht per deelvraag",
                "verwijzing_uit": "Verwijzingen vanuit de kern",
                "verwijzing_in": "Verwijzingen naar de kern", "definitie": "Definities van termen", "opschrift": "Opschriften van artikelen",
                "lid_verwijzing": "Verwijzingen binnen het artikel", "beleidsregel": "Beleidsregels bij het artikel",
                "artikelleden": "Andere leden van het artikel",
                "opbouw": "Opbouw van de wet", "gelijkenis": "Tekstuele gelijkenis"}

WEIGERING = {"geen_vertrekpunt": "Geef het werkgebied een analysevraag of neem eerst een bepaling op om te "
                                 "analyseren; daar zoek ik vanuit."}


def is_open(k: dict[str, Any]) -> bool:
    """Een open voorstel: voorgesteld, niet met de hand opgenomen, en gevonden door de laatste zoekopdracht
    (`vervallen` zet de api, `bronnen_run_store.vervallen`)."""
    return k.get("status") == "voorgesteld" and not k.get("in_selectie") and not k.get("vervallen")


def _status(bericht: str) -> dict[str, Any]:
    return {"type": "status", "message": f"Lex · {bericht}"}


def _graaf(settings: Settings) -> GraphPort:
    from .adapters.graphdb_graph import make_graph
    return make_graph(settings)


def _anthropic(settings: Settings) -> Any:
    from .adapters.anthropic_llm import AnthropicLLM
    return AnthropicLLM(settings)


async def _budget_op(settings: Settings, user_id: str,
                     budget_toegestaan: Callable[[], Awaitable[bool]] | None) -> bool:
    """Is het tokenbudget op? Zonder eigen poort die van de api, als graph-qa zelf vastlegt."""
    from .verbruik import budget_poort

    if budget_toegestaan is None and settings.legt_zelf_vast and user_id:
        budget_toegestaan = budget_poort(settings, user_id)
    return budget_toegestaan is not None and not await budget_toegestaan()


async def bronnen_stroom(werkgebied_id: str, api_run_id: str, run: Any, *, settings: Settings, user_id: str,
                         graph: GraphPort | None = None, methoden: tuple[str, ...] | None = None,
                         maak_llm: Callable[[Any], Any] | None = None,
                         budget_toegestaan: Callable[[], Awaitable[bool]] | None = None
                         ) -> AsyncIterator[dict[str, Any]]:
    """`graph`, `maak_llm` en `budget_toegestaan` zijn er voor tests. Zonder `maak_llm` maakt de dienst zelf een model,
    alleen als het profiel `model_kiest` heeft en graph-qa zelf vastlegt (dan is er een api om te boeken)."""
    from .deelvraag_zoeken import STANDAARD_PROFIEL
    from .verbruik import boek

    api = WetsanalyseApi(settings, user_id)
    eigen_graaf = graph is None
    llm, model, modelmeting = None, "", {"llm_calls": 0}
    try:
        try:
            data = await api.haal_bronnen_run(werkgebied_id, api_run_id)
            await api.meld_bronnen_loopt(werkgebied_id, api_run_id)
        except WetsanalyseApiFout as fout:
            yield {"type": "error", "message": "Het zoeken kon niet beginnen: de run is niet op te halen.",
                   "soort": "api", "status": fout.status}
            return
        invoer = data["invoer"]
        yield _status(f"Zoeken vanuit {len(invoer.get('kern', []))} bepalingen"
                      + (" en de analysevraag" if invoer.get("analysevraag") else ""))
        if run is not None and run.stop_gevraagd:
            await _mislukt(api, werkgebied_id, api_run_id, "Gestopt op verzoek.")
            yield {"type": "done"}
            return

        if STANDAARD_PROFIEL.model_kiest and invoer.get("deelvragen") and (maak_llm is not None or (settings.legt_zelf_vast and user_id)):
            if await _budget_op(settings, user_id, budget_toegestaan):
                await _mislukt(api, werkgebied_id, api_run_id, "Het tokenbudget is op.")
                yield {"type": "error", "message": "Je tokenbudget voor deze periode is op.", "soort": "budget"}
                return
            model = settings.llm_model
            llm = (maak_llm or _anthropic)(settings)

        lus = asyncio.get_running_loop()
        wachtrij: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

        def melding(m: str, aantal: int, volledig: bool, ms: int) -> None:
            tekst = f"{METHODE_NAAM.get(m, m)}: {aantal}{'' if volledig else ' (onvolledig)'} ({ms} ms)"
            lus.call_soon_threadsafe(wachtrij.put_nowait, _status(tekst))

        def zoek() -> dict[str, Any]:
            g = graph or _graaf(settings)
            try:
                return vind(g, invoer, methoden, melding, llm=llm, model=model, modelmeting=modelmeting)
            finally:
                if eigen_graaf:
                    g.close()

        taak = asyncio.ensure_future(asyncio.to_thread(zoek))
        while not taak.done() or not wachtrij.empty():
            try:
                yield await asyncio.wait_for(wachtrij.get(), timeout=0.2)
            except asyncio.TimeoutError:
                continue
        if llm is not None:
            await boek(api, llm, model, "", f"bronnen-{api_run_id}")
        try:
            uitkomst = taak.result()
        except Exception as fout:  # noqa: BLE001 – een onbereikbare graaf is een mislukte run, geen crash
            logger.exception("bronnenrun mislukt", extra={"categorie": "technisch"})
            await _mislukt(api, werkgebied_id, api_run_id, f"Zoeken faalde: {type(fout).__name__}")
            yield {"type": "error", "message": "Het zoeken naar bepalingen liep vast; de graaf is mogelijk niet bereikbaar.",
                   "soort": "graaf"}
            return
        if run is not None and run.stop_gevraagd:
            await _mislukt(api, werkgebied_id, api_run_id, "Gestopt op verzoek.")
            yield {"type": "done"}
            return
        gevraagd = [m for m in uitkomst["meting"].values() if not m.get("zonder_vraag")]
        if gevraagd and all(m.get("fout") for m in gevraagd):
            # Geen enkele methode kon de graaf bevragen: dat is geen lege uitkomst maar een storing.
            await _mislukt(api, werkgebied_id, api_run_id, "Geen enkele methode kon de graaf bevragen.")
            yield {"type": "error", "message": "Het zoeken naar bepalingen liep vast; de graaf is mogelijk niet bereikbaar.",
                   "soort": "graaf"}
            return
        try:
            meting = {m: {k: v for k, v in x.items() if k not in ("fout", "zonder_vraag")} for m, x in uitkomst["meting"].items()}
            await api.zet_bronnen_uitkomst(werkgebied_id, api_run_id,
                                           {"invoer_id": data["invoer_id"], **uitkomst, "meting": meting})
        except WetsanalyseApiFout as fout:
            await _mislukt(api, werkgebied_id, api_run_id, f"Opslaan geweigerd ({fout.status}): {fout.reden}")
            yield {"type": "error", "message": "De kandidaten zijn gevonden, maar de api weigerde ze op te slaan.",
                   "soort": "api", "status": fout.status}
            return
        yield {"type": "opgeslagen", "bronnen_run": api_run_id, "kandidaten": len(uitkomst["kandidaten"])}
        yield {"type": "done"}
    finally:
        await api.aclose()


async def _mislukt(api: WetsanalyseApi, werkgebied_id: str, run_id: str, reden: str) -> None:
    try:
        await api.meld_bronnen_mislukt(werkgebied_id, run_id, reden)
    except Exception:  # noqa: BLE001
        logger.warning("mislukte bronnenrun niet gemeld", exc_info=True)


def zoekmodules() -> tuple:
    """De modules die bepalen wat er gevonden wordt: de zoekstappen zelf, de queries (ook de fts) en het lezen van
    de rijen, de namen en plekken van een treffer, de aanwijzing in de vraag en de gedeelde taallijsten. Niet de
    toollaag of de taalprovider: die raken veel meer dan zoeken, en elke wijziging daar zou een nieuwe zoekronde
    starten."""
    from bronmodel import taal, vindplaats

    from . import (aanwijzing, bepaling_namen, bronnen_vinden, deelvraag_zoeken, overzicht, plekken, regelingnamen,
                   zoektermen, zoekvragen)
    from .graph import queries, results, structuur

    return (bronnen_vinden, deelvraag_zoeken, zoekvragen, zoektermen, queries, results, structuur, bepaling_namen,
            overzicht, plekken, regelingnamen, aanwijzing, taal, vindplaats)


def _zoekversie(lees=None) -> str:
    """De versie van de zoekcode: een hash van `zoekmodules()`. Gaat mee naar de api (`start_bronnen_run`), zodat
    nieuwe zoekcode tot een nieuwe zoekopdracht leidt, ook als het werkgebied gelijk bleef – anders bleef de uitkomst
    van de oude code staan, ook na *Verder onderzoeken* (Rekeningafspraken, 4 nov 2026). `lees` (pad → bytes) is er
    voor de test."""
    import hashlib
    from pathlib import Path

    lees = lees or Path.read_bytes
    h = hashlib.sha256()
    for module in zoekmodules():
        h.update(lees(Path(module.__file__)))
    return "z" + h.hexdigest()[:12]


ZOEKVERSIE = _zoekversie()


async def zoek_run(ctx: Context, werkgebied_id: str) -> str:
    """Bepalingen zoeken bij een werkgebied, voor de bronselectie (`nodes/bronselectie.py`): de run bij de api maken
    of hergebruiken, de methoden draaien (of wachten op wie al zoekt). Leeg als het lukte, anders waarom niet; wat
    er gevonden is, leest de bronselectie daarna per deelvraag bij de api."""
    api = ctx.api
    try:
        api_run = await api.start_bronnen_run(werkgebied_id, ZOEKVERSIE)
    except WetsanalyseApiFout as fout:
        if fout.status == 404:
            return "dit werkgebied bestaat niet (meer)"
        if fout.status == 409:
            return f"ik kan nog niet zoeken. {WEIGERING.get(fout.reden, '')}".strip()
        raise
    rid = str(api_run["id"])
    if api_run.get("status") in ("wacht", "mislukt"):
        fout_tekst = ""
        async for ev in bronnen_stroom(werkgebied_id, rid, ctx.run, settings=ctx.settings, user_id=ctx.user_id,
                                       graph=ctx.graph):
            if ev["type"] == "status":
                ctx.melding(str(ev.get("message", "")).removeprefix("Lex · "))
            elif ev["type"] == "error":
                fout_tekst = str(ev.get("message", ""))
        return fout_tekst
    if api_run.get("status") == "loopt":
        ctx.melding("Er loopt al een zoekopdracht op deze selectie; ik wacht op de uitkomst")
        return await _wacht(api, werkgebied_id, rid, ctx.run)
    ctx.melding("Voor deze selectie had ik al gezocht")
    return ""


async def _wacht(api: WetsanalyseApi, werkgebied_id: str, rid: str, run: Any) -> str:
    """Wacht op een run die een ander draait. Leeg = klaar, anders waarom niet."""
    gewacht = 0.0
    while gewacht < WACHT_OP_ANDERE_RUN_S:  # NOSONAR: peilt de api (ander proces); een Event werkt niet over procesgrenzen
        await asyncio.sleep(PEIL_S)
        gewacht += PEIL_S
        stand = await api.haal_bronnen_run(werkgebied_id, rid)
        if stand.get("status") == "klaar":
            return ""
        if stand.get("status") == "mislukt" or (run is not None and run.stop_gevraagd):
            break
    return "De zoekopdracht die al liep, is niet afgerond."
