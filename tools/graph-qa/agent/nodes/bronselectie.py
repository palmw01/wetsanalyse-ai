"""De bronselectie-worker (spoor J): één stap van de bronselectie per deelvraag.

De logica staat in `agent/bronselectie.py` en draait op de event loop van de beurt (de api-client is async),
zoals de agents. De stand komt bij elke beurt vers van de api; deze node bewaart niets in de state. Zoeken is
de bronnenrun (`bronnen_run.zoek_run`, zonder model) over het hele werkgebied.

Uit gaan een `token` (de zin van Lex), een `vraagkaart` (het kaartje, ook na herladen te beantwoorden) en een
`artefact` `{soort: "bronselectie", ref: {werkgebied_id, deelvraag_id?}}`: het paneel naast het gesprek.
"""
from __future__ import annotations

import logging
from typing import Any

from langgraph.config import get_stream_writer

from .. import bronselectie as bs
from ..agents import Context
from ..agents.uitvoering import draai
from ..narratie import _stap
from ..state import State
from .agent_taak import STORING, ZONDER_API
from .context import met_api, zeg

logger = logging.getLogger("graph_qa.bronselectie")

ZONDER_WERKGEBIED = ("De bronselectie hoort bij een werkgebied. Open het gesprek vanuit het werkgebied, of stel er "
                     "eerst een samen.")
CONFLICT = "Iemand anders werkte intussen aan deze deelvraag; hieronder de stand van nu."


def _graafhulpen(b, stuur):
    """De hulpen van de bronselectie over de graaf, alle zonder model: de regelingen in een tekst, de citeertitels, de
    gebeurtenissen, de woordenkloof en de schakelregelingen (`bs.verwerk` en `bs.start` roepen ze aan)."""

    def vind(tekst: str) -> list[str]:
        """De regelingen die een eigen tekst bij naam of afkorting noemt (uit de graaf, zonder model)."""
        from ..overzicht import regelingen_in_vraag
        return regelingen_in_vraag(b.graph, tekst) if b.graph is not None else []

    def namen(bwb_ids: set[str]) -> dict[str, str]:
        """De citeertitels voor de bevestiging; zonder graaf geen namen."""
        from ..regelingnamen import regelingnamen
        return regelingnamen(b.graph, bwb_ids) if b.graph is not None else {}

    def stel_voor(werkgebied: dict[str, Any], regelingen: list[str]) -> list[dict[str, Any]]:
        """De gebeurtenissen uit de koppen van de regelingen (zonder model); zonder graaf geen voorstel."""
        from ..zoekvragen import gebeurtenis_opties
        if b.graph is None:
            return []
        _stap(stuur, "Lex", "zoekt de gebeurtenis in de koppen van de regelingen")
        return gebeurtenis_opties(b.graph, regelingen=regelingen, dossier=werkgebied)

    def toets(werkgebied: dict[str, Any], regelingen: list[str], woorden: list[str], voorwerp: bool) -> dict[str, Any]:
        """De woordenkloof en het voorwerp (zonder model); zonder graaf niets."""
        from ..deelvraag_zoeken import STANDAARD_PROFIEL
        from ..zoekvragen import (brugtermen, is_voorwerp, ontbrekende_woorden, regelingen_met_woord,
                                  regelingen_van_gebeurtenis)
        if b.graph is None:
            return {}
        streng = STANDAARD_PROFIEL.brug_omschrijving
        gekozen = (werkgebied.get("gebeurtenis") or "").strip()
        bereik = regelingen or (regelingen_van_gebeurtenis(b.graph, gekozen) if gekozen else [])
        ontbrekend = ontbrekende_woorden(b.graph, woorden, bereik) if woorden else []
        elders = {w: regelingen_met_woord(b.graph, w, bereik) for w in ontbrekend} if streng and bereik else {}
        return {"voorwerp": bool(voorwerp and gekozen and is_voorwerp(b.graph, gekozen, regelingen)),
                "ontbrekend": ontbrekend,
                "brug": {w: brugtermen(werkgebied, w, alleen_omschrijving=streng)[:5] for w in ontbrekend},
                "elders": {w: r for w, r in elders.items() if r}}

    def schakel(regelingen: list[str]) -> list[dict[str, Any]]:
        """Regelingen buiten het zoekbereik die er een van toepassing verklaren (zonder model); zonder graaf geen."""
        from ..schakelbepalingen import schakelregelingen
        return schakelregelingen(b.graph, regelingen) if b.graph is not None else []

    return vind, namen, stel_voor, toets, schakel


def bronselectie_node(b, state: State) -> dict[str, Any]:
    from ..wetsanalyse_api import WetsanalyseApiFout

    writer = get_stream_writer()
    actie = dict(state.get("intake_actie") or {})
    wid = bs.werkgebied_van(actie["intake_id"]) if actie.get("intake_id") else state.get("werkgebied_id", "")
    if not wid:
        return zeg(writer, ZONDER_WERKGEBIED)
    if not b.settings.legt_zelf_vast:
        return zeg(writer, ZONDER_API)
    onderwerp = state.get("onderwerp") or {}
    aangewezen = onderwerp.get("id", "") if onderwerp.get("soort") == "deelvraag" else ""

    async def stap(stuur) -> dict[str, Any]:
        async with met_api(b, state.get("user_id", "")) as api:
            return await met(api, stuur)

    async def met(api, stuur) -> dict[str, Any]:
        ctx = Context(api=api, settings=b.settings, user_id=state.get("user_id", ""), run_id=state.get("run_id", ""),
                      gesprek_id=state.get("gesprek_id", ""), graph=b.graph, llm=b.llm,
                      melding=lambda bericht: _stap(stuur, "Lex", bericht),
                      gestopt=lambda: bool(b.stop_check and b.stop_check()))

        async def zoek(deelvraag_id: str) -> str:
            from ..bronnen_run import zoek_run
            _stap(stuur, "Lex", "zoekt bepalingen bij het werkgebied en zijn deelvragen")
            return await zoek_run(ctx, wid)

        vind, namen, stel_voor, toets, schakel = _graafhulpen(b, stuur)

        try:
            if actie:
                return await bs.verwerk(api, actie, zoek, vind, stel_voor, toets, namen)
            if state.get("actie") == "bepaling_toevoegen":
                return await bs.vraag_toevoegen(api, wid, aangewezen)
            return await bs.start(api, wid, zoek, vraag=state.get("question", ""), deelvraag_id=aangewezen,
                                  stel_voor=stel_voor, toets=toets, schakel=schakel)
        except WetsanalyseApiFout as fout:
            if fout.status == 412:
                uit = await bs.start(api, wid, None)
                return {**uit, "zinnen": [CONFLICT]}
            if fout.status == 404:
                return {"zinnen": ["Dit werkgebied bestaat niet (meer)."]}
            raise

    try:
        uit = draai(stap, loop=b.loop, schrijf=writer)
    except Exception:  # noqa: BLE001 – een storing is een zin in het gesprek, de oorzaak staat in het log
        logger.exception("bronselectie mislukt", extra={"categorie": "technisch"})
        return zeg(writer, STORING)
    tekst = " ".join(z for z in uit.get("zinnen") or [] if z).strip()
    kaart = uit.get("kaart")
    writer({"type": "token", "content": tekst})
    if kaart:
        writer({"type": "vraagkaart", "vraagkaart": kaart})
    did = uit.get("deelvraag") or (kaart or {}).get("deelvraag_id") or ""
    writer({"type": "artefact", "artefact": {"soort": "bronselectie", "titel": "Bronselectie",
                                             "ref": {"werkgebied_id": wid, **({"deelvraag_id": did} if did else {})}}})
    inhoud = tekst + (f"\n\n[Vraag: {kaart['vraag']}]" if kaart else "")
    return {"answer": tekst, "messages": [{"role": "assistant", "content": inhoud.strip()}]}


