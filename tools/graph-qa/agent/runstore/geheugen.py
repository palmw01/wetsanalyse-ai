"""De runs in het geheugen van dit proces — het oorspronkelijke gedrag.

De default zonder database: lokaal draaien en de testsuite. Op één replica is dit precies goed en
een stuk sneller dan een store die per event naar Postgres schrijft. Draaien er meer replica's, dan
is `PostgresStore` de juiste keuze — deze store ziet de runs van een ander proces niet.
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import UTC, datetime
from collections.abc import AsyncIterator, Callable
from typing import Any

from . import (
    BEWAAR_NA_AFLOOP_S,
    MAX_EVENTS,
    RECENT_S,
    VLUCHTIGE_TYPES,
    BijAfbraak,
    Run,
    RunBestaatAl,
    afgebroken_events,
    meld_afbraak,
    sluit_af,
)

logger = logging.getLogger("graph_qa.runs")


class GeheugenStore:
    """Houdt de lopende en recent afgeronde runs bij, één per gesprek. In dit proces."""

    def __init__(self, *, max_events: int = MAX_EVENTS, bewaar_s: float = BEWAAR_NA_AFLOOP_S,
                 bij_afbraak: BijAfbraak | None = None) -> None:
        self._runs: dict[str, Run] = {}
        self._bij_afbraak = bij_afbraak
        self._max_events = max_events
        self._bewaar_s = bewaar_s

    async def schoon_document(self, conversation_id: str, document_id: str) -> int:
        """Na het verwijderen van een eigen document (ADR-019 D8.2): de events en het resultaat van de runs van dit gesprek
        zonder het document. Geeft het aantal herschreven events."""
        from bronmodel.document_opschonen import raakt, schoon

        aantal = 0
        for run in self._runs.values():
            if run.conversation_id != conversation_id:
                continue
            for i, event in enumerate(run.events):
                if raakt(event, document_id):
                    run.events[i] = schoon(event, document_id)
                    aantal += 1
            if raakt(run.resultaat, document_id):
                run.resultaat = schoon(run.resultaat, document_id)
        return aantal

    # -- opvragen ------------------------------------------------------------------------------

    async def get(self, run_id: str, *, user_id: str | None = None) -> Run | None:
        """De run, of niets als hij niet van deze gebruiker is.

        `user_id=None` slaat de controle over – alleen voor intern gebruik, nooit vanaf een
        request. Een run van iemand anders levert `None` en dus een 404: precies zoals de api
        andermans document behandelt, zodat het bestaan niet lekt.
        """
        self._ruim_op()
        run = self._runs.get(run_id)
        if run is None:
            return None
        if user_id is not None and run.user_id != user_id:
            return None
        return run

    async def actief_voor(self, conversation_id: str, *, user_id: str | None = None) -> Run | None:
        """De lopende run van dit gesprek, of de laatst afgeronde die nog binnen de bewaartermijn
        valt – beide zijn een geldige reden om aan te haken."""
        self._ruim_op()
        kandidaten = [
            r for r in self._runs.values()
            if r.conversation_id == conversation_id and (user_id is None or r.user_id == user_id)
        ]
        if not kandidaten:
            return None
        # Een lopende run wint altijd van een afgeronde; anders de meest recente.
        lopend = [r for r in kandidaten if r.loopt]
        return sorted(lopend or kandidaten, key=lambda r: r.gestart)[-1]

    async def voor_gebruiker(self, user_id: str, *, recent_s: float = RECENT_S) -> list[Run]:
        self._ruim_op()
        if not user_id:
            return []
        nu = time.monotonic()
        uit = [r for r in self._runs.values()
               if r.user_id == user_id and (r.loopt or (r.eind_op is not None and nu - r.eind_op <= recent_s))]
        return sorted(uit, key=lambda r: r.gestart, reverse=True)

    # -- starten -------------------------------------------------------------------------------

    async def start(
        self,
        *,
        conversation_id: str,
        vraag: str,
        maak_stroom: Callable[[Run], AsyncIterator[dict[str, Any]]],
        user_id: str = "",
        ouder_run_id: str = "",
    ) -> Run:
        """Registreer een run en zet hem als achtergrondtaak weg.

        `maak_stroom` krijgt de Run mee zodat de driver een stopverzoek kan zien; hij levert de
        eventstroom (in de praktijk `answer_stream`). De taak hangt bewust **niet** aan de
        request-scope: dat is de hele omkering.
        """
        self._ruim_op()
        if conversation_id:
            # Bewust ZONDER user-filter: twee beurten op één thread_id schrijven door elkaar in de
            # checkpointer, ongeacht wie ze start. De bescherming geldt de data, niet de gebruiker.
            bestaand = await self.actief_voor(conversation_id)
            if bestaand is not None and bestaand.loopt:
                raise RunBestaatAl(bestaand.run_id)

        run = Run(run_id=uuid.uuid4().hex, conversation_id=conversation_id,
                  user_id=user_id, vraag=vraag, ouder_run_id=ouder_run_id)
        self._runs[run.run_id] = run
        run.taak = asyncio.create_task(self._draai(run, maak_stroom))
        return run

    async def kinderen(self, run_id: str) -> list[Run]:
        return [r for r in self._runs.values() if run_id and r.ouder_run_id == run_id and r.loopt]

    async def _draai(self, run: Run, maak_stroom: Callable[[Run], AsyncIterator[dict[str, Any]]]) -> None:
        try:
            async for event in sluit_af(maak_stroom(run), run, self._bij_afbraak):
                await self._voeg_toe(run, event)
            nieuwe_status = run.uitkomst
        except asyncio.CancelledError:
            await self._rond_af(run, "gestopt")
            raise
        except Exception:
            # De stroom zelf saniteert zijn fouten al naar een `error`-event; komt er tóch een
            # exception doorheen, dan is dat een defect in de driver en hoort het in het log.
            logger.exception("run mislukt", extra={"categorie": "technisch", "run_id": run.run_id})
            melding = "Er ging iets mis bij het beantwoorden. Probeer het opnieuw."
            await self._voeg_toe(run, {"type": "error", "message": melding})
            await self._voeg_toe(run, {"type": "done", "uitkomst": "mislukt"})
            await meld_afbraak(self._bij_afbraak, run, melding)
            nieuwe_status = "mislukt"
        await self._rond_af(run, nieuwe_status)

    async def _rond_af(self, run: Run, status: str) -> None:
        run.status = status
        run.eind_op = time.monotonic()
        run.afgerond_op = datetime.now(UTC)
        async with run._wakker:
            run._wakker.notify_all()
        if run.gewist:
            self._runs.pop(run.run_id, None)

    async def wis_gesprek(self, conversation_id: str) -> None:
        for run_id in [i for i, r in self._runs.items() if r.conversation_id == conversation_id and not r.loopt]:
            del self._runs[run_id]

    async def _voeg_toe(self, run: Run, event: dict[str, Any]) -> None:
        run.events.append({**event, "seq": run.geproduceerd})
        run.geproduceerd += 1
        self._cap(run)
        async with run._wakker:
            run._wakker.notify_all()

    def _cap(self, run: Run) -> None:
        """Snoei de log als hij te lang wordt – maar gooi alleen narratie weg.

        Een generieke ringbuffer zou bij een lange beurt precies het begin van het antwoord
        opeten, en dan ziet een late aanhaker een tekst die klopt noch compleet is.
        """
        if len(run.events) <= self._max_events:
            return
        teveel = len(run.events) - self._max_events
        behouden: list[dict[str, Any]] = []
        gedropt = 0
        for event in run.events:
            if gedropt < teveel and event.get("type") in VLUCHTIGE_TYPES:
                gedropt += 1
                continue
            behouden.append(event)
        run.events = behouden
        run.weggevallen += gedropt

    # -- stoppen -------------------------------------------------------------------------------

    async def vraag_stop(self, run: Run) -> None:
        """Vraag om te stoppen. Bewust een vlag en géén `task.cancel()`.

        De nodes zijn synchroon en de MCP-verbinding wordt in een `finally` gesloten; die onder een
        nog draaiende executor-thread wegtrekken is vragen om kapotte verbindingen. De run stopt dus
        op de eerstvolgende grens waar de driver de vlag leest – dat kan tientallen seconden duren,
        en de UI hoort dat niet weg te moffelen.
        """
        run.stop_gevraagd = True

    async def stop_gevraagd(self, run: Run) -> bool:
        """In dit proces is het verzoek de vlag zelf; er valt niets op te halen."""
        return run.stop_gevraagd

    # -- meekijken -----------------------------------------------------------------------------

    async def volg(self, run: Run, vanaf: int = 0) -> AsyncIterator[dict[str, Any]]:
        """Lever de events vanaf `vanaf` en volg daarna live mee.

        Elke abonnee houdt zijn eigen cursor en wacht op een `Condition` – geen `asyncio.Queue`,
        want die kun je maar één keer leegdrinken en er kunnen meerdere tabbladen meekijken.
        Losraken van deze generator laat de run ongemoeid.

        Twee dingen waar de vorm op is gebouwd:

        - **Een gat blijkt uit de seq-sprong**, niet uit een teller. Het snoeien (`_cap`) haalt
          narratie weg waar die ook staat, dus "de eerste N zijn weg" is een verkeerde aanname:
          daarmee schuiven de nummers op en krijgt een aanhaker betekenisvolle events dubbel.
        - **De toestandscontrole hoort onder de lock.** Staat ze erbuiten, dan kan de run afronden
          tussen `if not run.loopt` en het wachten – de `notify_all` is dan al geweest en de kijker
          blijft hangen op een run die klaar is, met een SSE-stream die nooit sluit.
        """
        cursor = vanaf
        gezien = False
        while True:
            for event in [e for e in run.events if e.get("seq", 0) >= cursor]:
                seq = int(event.get("seq", cursor))
                if seq > cursor:
                    # Wees expliciet over het gat in plaats van stilzwijgend een verminkte tekst te
                    # leveren; dit dekt zowel te laat aanhaken als tussentijds snoeien.
                    yield {"type": "gat", "weggevallen": seq - cursor}
                yield event
                gezien = gezien or event.get("type") == "done"
                cursor = seq + 1
            async with run._wakker:
                afgelopen = cursor >= run.geproduceerd and not run.loopt
                if afgelopen:
                    break
                if cursor >= run.geproduceerd:
                    # `tot` legt de cursor van deze ronde vast: de lus verzet hem pas na het wachten.
                    def nieuw(tot: int = cursor) -> bool:
                        return tot < run.geproduceerd or not run.loopt

                    await run._wakker.wait_for(nieuw)
        if not gezien:
            # Ook wie aanhaakt ná de `done` (`vanaf`) krijgt hem: alleen `done` sluit een beurt voor de client.
            einde = next((e for e in run.events if e.get("type") == "done"), None)
            for event in [einde] if einde else afgebroken_events():
                yield event

    # -- opruimen ------------------------------------------------------------------------------

    def _ruim_op(self) -> None:
        nu = time.monotonic()
        verlopen = [
            run_id for run_id, run in self._runs.items()
            if run.eind_op is not None and nu - run.eind_op > self._bewaar_s
        ]
        for run_id in verlopen:
            del self._runs[run_id]
