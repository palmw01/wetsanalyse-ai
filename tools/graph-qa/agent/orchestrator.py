"""
LangGraph-orkestrator: plan → retrieve → reason → verify → finalize.

LangGraph levert het toestandsgraaf-substraat (nodes, conditionele edges, streaming,
checkpointing); de domeinlogica blijft die van Fase 1/2 – de nodes roepen de bestaande
LLMPort/GraphPort, de typed tool-registry, provenance en grounding aan. Geen
langchain-chatmodel: Azure Foundry blijft via AnthropicLLM.

Geheugen zit in de state en wordt door de checkpointer (thread_id = conversation_id)
gepersisteerd: `messages` (episodisch, append-reducer) en `entities_seen` (de "in
beeld"-set geraadpleegde bepalingen, semantische/entiteit-tier). De wrapper compileert
`build_graph()` met de gekozen checkpointer.

Streaming loopt via LangGraph's custom-stream (get_stream_writer); answer_stream
consumeert het en houdt het SSE-contract gelijk. Nodes zijn synchroon (threadpool),
zodat de blocking LLM-/MCP-calls de event-loop niet blokkeren.
"""
from __future__ import annotations

import asyncio
import functools
import logging
from collections.abc import Callable, Hashable
from typing import Any

from langgraph.graph import END, START, StateGraph

from .agent_common import BeurtGestopt, truncate
from .observability import get_tracer
from .doel import (  # noqa: F401 – re-export: tests importeren _kandidaten_uit_json hiervandaan
    _bepaal_doel,
    _doel_uit_json,
    _doel_uit_toolcalls,
    _heeft_opgegeven_doel,
    _kandidaten_uit_json,
)
from .agentvorm import voeg_keten_toe, voeg_overdracht_toe
from .nodes.annotatie import annoteer_node, emit_node
from .nodes.context import Bouw
from .nodes.annotatie_lezen import zoek_annotaties_node
from .nodes.bron_lezen import bron_lezen_node, route_na_bron_lezen
from .nodes.bron_lijst import bron_lijst_node, route_na_bron_lijst
from .nodes.begrippen_lezen import zoek_begrippen_node
from .nodes.regels_lezen import zoek_regels_node
from .nodes.contenttoets import bereid_contenttoets_node
from .nodes.bepaling import bepaling_node, route_na_bepaling
from .nodes.diagram_uitwerken import bouw_diagram_node
from .nodes.keuzekaart import bouw_keuzekaart_node
from .nodes.lijst import bouw_lijst_node
from .nodes.overzicht import bouw_overzicht_node, route_na_overzicht
from .nodes.bronselectie import bronselectie_node
from .nodes.scenario_aanvullen import scenario_aanvullen_node
from .nodes.werkgebied import werkgebied_intake_node
from .nodes.agent_taak import agent_taak_node
from .nodes.supervisie import (
    _entry_node,
    advance_node,
    afwijs_node,
    route_after_advance,
    ingang_node,
)
from .berichten import (  # noqa: F401 – re-export: tests en node-modules importeren ze hiervandaan
    MAX_HISTORIE_CHARS,
    _msg_lengte,
    _parse_final,
    _schoon_messages,
    _snoei_historie,
    _trim_messages,
    _voeg_toe_en_snoei,
)
from .narratie import (  # noqa: F401 – re-export, zie hierboven
    _grounding_melding,
    _stap,
    _toolregel,
)
from .focus import als_context as focus_als_context
from .state import State
from .config import Settings
from .ports import GraphPort, LLMPort

logger = logging.getLogger("graph_qa.orchestrator")



def _lopende_loop():
    """De event loop van de beurt, waarop de agents draaien (`nodes/agent_taak.py`); None buiten een loop."""
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        return None


def _memory_context(settings: Settings, state: State) -> str:
    """De context van het gesprek voor de agent (`Bouw.memory_context`, met `settings` vooraf ingevuld)."""
    # Het werkgebied van het gesprek: wat de analist vastlegde, ook zonder gespreksgeheugen.
    # Wat de analist met *Vraag Lex* aanwees: deze beurt, ook zonder gespreksgeheugen.
    werkgebied = (state.get("onderwerp_context") or "") + (state.get("werkgebied_context") or "")
    if not settings.enable_memory_context:
        return werkgebied
    # Bij advies staan de open markeringen al in het adviesblok, mét de afbakening erbij.
    open_elementen = [] if state.get("modus") == "advies" else \
        (state.get("context") or {}).get("bestaande_elementen")
    return focus_als_context(state.get("focus"), state.get("entities_seen"), open_elementen) + werkgebied


def _advies_context(state: State) -> str:
    """Contextblok voor een adviesvraag: waar gaat het over, en wat mag de agent niet doen.

    De 'wijzig niets'-instructie is hier een toelichting, geen slot – dat slot is topologisch
    (deze route emit geen element-events). Het staat er zodat het antwoord de juiste vorm heeft:
    een onderbouwing, geen voorstel voor een nieuwe annotatie.
    """
    if state.get("modus") != "advies":
        return ""
    c = state.get("context") or {}
    regels = ["", "--- WAAR DE VRAAG OVER GAAT ---"]
    plek = " ".join(x for x in (c.get("bwbId", ""), f"art. {c['artikel']}" if c.get("artikel") else "",
                                f"lid {c['lid']}" if c.get("lid") else "") if x)
    if plek:
        regels.append(f"Bepaling: {plek}")
    for veld, label in (("bron_iri", "Bronnode"), ("element_id", "Annotatie-ID"),
                        ("snapshot_id", "Getoonde bronsnapshot")):
        if c.get(veld):
            regels.append(f"{label}: {c[veld]}")
    if c.get("klasse"):
        regels.append(f"Voorgestelde JAS-klasse: {c['klasse']}")
    if c.get("fragment"):
        regels.append(f'Fragment: "{c["fragment"]}"')
    if c.get("corpus"):
        regels.append(f"\nBrontekst:\n{truncate(str(c['corpus']), 6000)}")
    regels += [
        "--- EINDE ---",
        "",
        "Dit is een ADVIESVRAAG bij een bestaande JAS-annotatie. Geef uitsluitend onderbouwing en "
        "duiding; stel geen nieuwe annotatie voor en zeg niet dat je iets hebt gewijzigd.",
    ]
    # Zonder deze afbakening motiveert het model álle markeringen die het in de gesprekshistorie
    # ziet staan – de annotatiebeurt zit immers in dezelfde thread. Wie één element aanklikt en
    # "motiveer" vraagt, verwacht één motivering. De laatste zin is de tegenkracht tegen dat
    # geheugen: zonder die toevoeging pakt het model er alsnog zijn eerdere voorstellen bij.
    if c.get("fragment"):
        buren = [b for b in (c.get("bestaande_elementen") or []) if isinstance(b, dict)]
        regels += [
            "",
            # Niet "ONDERWERP": dat woord gebruikt de basis-systeemprompt al voor de
            # onderwerp-afbakening van de agent (wel/geen wetgevingsvraag).
            f'AFBAKENING VAN DEZE VRAAG – het gaat over dit ene fragment: "{c["fragment"]}". '
            "Motiveer alleen dat element.",
            "Een andere markering uit dezelfde bepaling mag je erbij halen wanneer die NODIG is om "
            "dit element te onderbouwen – samenhang, afbakening, of het rechtsgevolg waar een "
            "voorwaarde bij hoort. Houd dat kort en breng het terug naar het onderwerp.",
            "Geef die andere markeringen GEEN eigen motivering, ook niet als je ze eerder in dit "
            "gesprek hebt voorgesteld.",
        ]
        if buren:
            # Meesturen in plaats van op het geheugen vertrouwen: anders hangt het antwoord af van
            # wat er toevallig nog in de historie stond, en verschilt het per gesprek.
            regels += [
                "",
                "--- ANDERE MARKERINGEN IN DEZE BEPALING (niet motiveren; alleen ter ondersteuning) ---",
            ]
            for b in buren[:20]:
                klasse = str(b.get("klasse", "")).strip()
                tekst = truncate(str(b.get("tekst", "")).strip(), 200)
                if klasse and tekst:
                    regels.append(f'{klasse} – "{tekst}"')
            regels.append("--- EINDE ---")
    return "\n".join(regels)


def build_graph(
    settings: Settings,
    llm: LLMPort,
    graph: GraphPort,
    stop_check: Callable[[], bool] | None = None,
    annotaties=None,
    begrippen=None,
    regels=None,
    agent_api=None,
    kinderen=None,
    documenten=None,
) -> StateGraph:
    """Bouw de (ongecompileerde) toestandsgraaf; de wrapper compileert 'm met een checkpointer."""
    # `model` is het sterke model: de annotatie-classifier, de reviewer en de QA-specialisten. De router
    # en de ophaal-agent mogen apart worden gezet (`Settings.model_voor`); staat er niets, dan is
    # het alle drie hetzelfde.
    model = settings.llm_model
    model_router = settings.model_voor("router")
    model_ophaal = settings.model_voor("ophaal")

    # Alles wat een verhuisde node uit deze scope nodig had, expliciet in één object. Nodes die nog
    # closure zijn gebruiken de vrije variabelen rechtstreeks; dat verschil verdwijnt naarmate de
    # rest volgt.
    b = Bouw(
        settings=settings, llm=llm, graph=graph, stop_check=stop_check,
        model=model, model_router=model_router, model_ophaal=model_ophaal,
        memory_context=functools.partial(_memory_context, settings), advies_context=_advies_context,
        annotaties=annotaties, begrippen=begrippen, regels=regels, loop=_lopende_loop(), agent_api=agent_api,
        kinderen=kinderen, documenten=documenten,
    )


    g = StateGraph(State)

    def stopbaar(fn):
        """Elke node begint met de vraag of er nog gewerkt moet worden.

        Zo stopt een beurt op een **nodegrens** in plaats van halverwege een LLM-call: de state die
        al gecommit is blijft consistent, en de MCP-verbinding wordt netjes afgesloten. De prijs is
        dat stoppen tijd kost – de lopende stap maakt zichzelf af."""
        @functools.wraps(fn)
        def bewaakt(state: State) -> dict[str, Any]:
            if stop_check is not None and stop_check():
                raise BeurtGestopt()
            return fn(state)
        return bewaakt

    tracer = get_tracer(__name__)

    def met_span(naam: str, fn):
        """Eén span per node, ná de stopcontrole: zo is te zien welke stap van een beurt traag was."""
        @functools.wraps(fn)
        def gemeten(state: State) -> dict[str, Any]:
            with tracer.start_as_current_span(f"graph_qa.node.{naam}"):
                return fn(state)
        return gemeten

    def add(naam: str, fn) -> None:
        """Registreer een node, altijd met de stopbewaking eromheen."""
        g.add_node(naam, stopbaar(met_span(naam, fn)))

    # De antwoordketen (agent ⇄ tools → (sjabloon) → verify → (correct) → finalize) is van de agentvorm (ADR-016):
    # elke agent van de open laag draait deze ene keten, met zijn eigen profiel. Hier staat alleen waar ze op aansluit.
    if not settings.enable_planning:
        # Zonder ingang: alleen de antwoordketen (geen annotatie-route). Een testvorm.
        voeg_keten_toe(g, add, b, na_finalize=END,
                       na_agent={"tools": "tools", "verify": "verify", "sjabloon": "sjabloon", "agent": "agent"})
        g.add_edge(START, "agent")
        return g
    # De agentnode heeft één uitgang meer: de overdracht van de centrale agent aan een route in code (ADR-016 §A1).
    voeg_keten_toe(g, add, b, na_finalize="advance", na_agent={
        "tools": "tools", "verify": "verify", "annoteer": "annoteer", "sjabloon": "sjabloon", "agent": "agent",
        "overdracht": "overdracht"})

    # Ingang → worker → advance → einde. De ingang kiest zonder model een route in code of de centrale agent (ADR-016 §A7).
    add("ingang", functools.partial(ingang_node, b))
    add("advance", functools.partial(advance_node, b))
    add("afwijzen", functools.partial(afwijs_node, b))
    g.add_edge(START, "ingang")
    g.add_edge("afwijzen", END)

    # De annotatie-worker, `annoteer → emit` (ADR-001): detectie, fusie, kleine classifier, validatie,
    # gerichte review en resolver zitten allemaal in `annoteer` (`jas_pipeline.keten`); `emit` is de
    # enige uitgang, zodat de werkplek nooit tussenversies ziet.
    add("annoteer", functools.partial(annoteer_node, b))
    add("emit", functools.partial(emit_node, b))
    g.add_edge("annoteer", "emit")
    g.add_edge("emit", "advance")

    # De lees- en overzichtsroutes zoeken eerst zelf en geven dan door aan de antwoordketen.
    add("annotaties_zoeken", functools.partial(zoek_annotaties_node, b))
    g.add_edge("annotaties_zoeken", "agent")
    add("bron_lezen", functools.partial(bron_lezen_node, b))
    g.add_conditional_edges("bron_lezen", functools.partial(route_na_bron_lezen, b), {"verify": "verify", "agent": "agent"})
    # Een lijstvraag over een bron naast de wet: de zoektool in code, het blok `stukken`, dan de controle.
    add("bron_lijst", functools.partial(bron_lijst_node, b))
    g.add_conditional_edges("bron_lijst", functools.partial(route_na_bron_lijst, b), {"verify": "verify", "agent": "agent"})
    add("begrippen_zoeken", functools.partial(zoek_begrippen_node, b))
    g.add_edge("begrippen_zoeken", "agent")
    add("regels_zoeken", functools.partial(zoek_regels_node, b))
    g.add_edge("regels_zoeken", "agent")
    # De contenttoets (plan contenttoets, C2): de content in het bronspoor, dan toetst het profiel `contenttoets`.
    add("contenttoets_voorbereiden", functools.partial(bereid_contenttoets_node, b))
    g.add_edge("contenttoets_voorbereiden", "agent")
    add("overzicht_bouwen", functools.partial(bouw_overzicht_node, b))
    g.add_conditional_edges("overzicht_bouwen", functools.partial(route_na_overzicht, b),
                            {"verify": "verify", "agent": "agent"})
    # Een lijstcommando (`/regelingen`, …): de lijst en de tekst in code, dan meteen de uitgifte. Geen `verify`: er is
    # geen modeltekst om te toetsen, en een correctieronde zou het model alsnog laten schrijven (een vaste zin als
    # "13 klassen" is geen bewering uit eigen kennis).
    add("lijst_bouwen", functools.partial(bouw_lijst_node, b))
    g.add_edge("lijst_bouwen", "finalize")
    # De keuzekaart voor open punten (fase 4a): de kaart en de vaste zin in code, dan de uitgifte; de jurist kiest.
    add("keuzekaart_bouwen", functools.partial(bouw_keuzekaart_node, b))
    g.add_edge("keuzekaart_bouwen", "finalize")
    # *Werk dit diagram uit* (fase 4d, G11): per formulering de stand en de volgende stap in code, dan de uitgifte.
    add("diagram_uitwerken", functools.partial(bouw_diagram_node, b))
    g.add_edge("diagram_uitwerken", "finalize")
    # De tekst van een bepaling (ADR-010, laag 2): ophalen en vullen in code, dan de controle.
    add("bepaling_lezen", functools.partial(bepaling_node, b))
    g.add_conditional_edges("bepaling_lezen", functools.partial(route_na_bepaling, b),
                            {"verify": "verify", "agent": "agent"})

    # Eén stap en klaar: het werkgebied samenstellen, de bronselectie, een agenttaak.
    add("werkgebied_intake", functools.partial(werkgebied_intake_node, b))
    g.add_edge("werkgebied_intake", END)
    add("bronselectie", functools.partial(bronselectie_node, b))
    g.add_edge("bronselectie", END)
    add("scenario_aanvullen", functools.partial(scenario_aanvullen_node, b))
    g.add_edge("scenario_aanvullen", END)
    add("agent_taak", functools.partial(agent_taak_node, b))
    g.add_edge("agent_taak", END)

    ingangen: dict[Hashable, str] = {naam: naam for naam in (
        "agent", "annoteer", "annotaties_zoeken", "bron_lezen", "bron_lijst", "begrippen_zoeken", "overzicht_bouwen",
        "bepaling_lezen", "regels_zoeken", "contenttoets_voorbereiden", "lijst_bouwen", "keuzekaart_bouwen", "diagram_uitwerken",
        "werkgebied_intake", "bronselectie", "scenario_aanvullen", "agent_taak", "afwijzen")}
    # De plannen van de centrale agent (ADR-016 §A5): meer subagents, en de regisseur als tool. Eén stap en klaar.
    from .nodes.delegatie_plan import leesronde_plan_node, regie_voorstel_node, subagent_plan_node
    add("subagent_plan", functools.partial(subagent_plan_node, b))
    g.add_edge("subagent_plan", END)
    # De leesronde (G12, fase 5e): het leesplan uit code bij een open punt of begrip, en de bevestiging.
    add("leesronde_plan", functools.partial(leesronde_plan_node, b))
    g.add_edge("leesronde_plan", END)
    ingangen["leesronde_plan"] = "leesronde_plan"
    # Twee of drie subagents die de code zelf herkent (`nodes/subagent_route.py`): ook rechtstreeks vanuit de ingang.
    ingangen["subagent_plan"] = "subagent_plan"
    add("regie_voorstel", functools.partial(regie_voorstel_node, b))
    g.add_edge("regie_voorstel", END)
    voeg_overdracht_toe(g, add, b)
    # Een klik op de vraagkaart van een subagent (ADR-016 §A4): het antwoord in code, dan een kaart of de bundel.
    from .nodes.subagent_vervolg import route_na_vervolg, subagent_vervolg_node
    add("subagent_vervolg", functools.partial(subagent_vervolg_node, b))
    g.add_conditional_edges("subagent_vervolg", functools.partial(route_na_vervolg, b),
                            {"agent": "agent", "einde": END})
    ingangen["subagent_vervolg"] = "subagent_vervolg"
    # "Vat per uitspraak samen …": een subagent in code, daarna vat de centrale agent het rapport samen.
    from .nodes.subagent_route import subagent_route_node
    add("subagent_route", functools.partial(subagent_route_node, b))
    g.add_edge("subagent_route", "agent")
    ingangen["subagent_route"] = "subagent_route"
    g.add_conditional_edges("ingang", functools.partial(_entry_node, b), ingangen)
    g.add_conditional_edges("advance", functools.partial(route_after_advance, b), {**ingangen, "einde": END})
    return g
