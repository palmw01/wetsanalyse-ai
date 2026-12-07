"""Eén uitvoeringsgrens voor werkelijke tool-calls en hun zichtbare levenscyclus."""
from __future__ import annotations

import json
from time import monotonic
from uuid import uuid4

import logging

from bronmodel.connectors import CONNECTORS

from . import id_herkomst
from .annotatie_read import AnnotatieReadApi
from .begrip_read import BegripReadApi
from .tools import dispatch, tekstfoutcode
from .tools.annotatie_tools import ANNOTATIE_TOOL_NAMEN
from .tools.begrip_tools import AFGELEIDE_TOOL_NAMEN, BEGRIP_TOOL_NAMEN
from .tools.regel_tools import REGEL_TOOL_NAMEN
from .tools.scenario_tools import SCENARIO_TOOL_NAMEN
from .tools.document_tools import BUDGET as DOCUMENT_BUDGET, DOCUMENT_TOOL_NAMEN, LEZEN as DOCUMENT_LEZEN
from .narratie import _stap
from .peildatum import label as label_peildatum, met_peildatum, van_beurt
from .resultaat import BUDGET, fout, is_contract
from .spoorbronnen import bron_van, uitkomstregel

logger = logging.getLogger(__name__)


def read_port(b, state):
    return b.annotaties or AnnotatieReadApi(b.settings, state.get("user_id", "") or b.settings.annotatie_read_user_id)


def begrip_port(b, state):
    """De leespoort voor begrippen: de rungebruiker als actor, het werkgebied van het gesprek vooraan."""
    return getattr(b, "begrippen", None) or BegripReadApi(
        b.settings, state.get("user_id", "") or b.settings.annotatie_read_user_id, state.get("werkgebied_id", "") or "")


def regel_port(b, state):
    """De leespoort voor afleidingsregels: de rungebruiker als actor, het werkgebied van het gesprek vooraf gekozen."""
    from .regel_read import RegelReadApi
    return getattr(b, "regels", None) or RegelReadApi(
        b.settings, state.get("user_id", "") or b.settings.annotatie_read_user_id, state.get("werkgebied_id", "") or "")


def gelezen_documenttekst(trace) -> int:
    """Hoeveel documenttekst deze beurt al las (`lees_document`): de begroting per beurt (ADR-019 D7)."""
    totaal = 0
    for naam, tekst in trace or []:
        if naam != DOCUMENT_LEZEN or not tekst:
            continue
        try:
            data = json.loads(tekst)
        except ValueError:
            continue
        if isinstance(data, dict):
            totaal += sum(len(str(r.get("tekst") or "")) for r in data.get("resultaten") or [] if isinstance(r, dict))
    return totaal


def bekeken_beelden(trace) -> int:
    """Hoeveel paginabeelden deze beurt al bekeek (`bekijk_pagina`, ADR-019 fase 6)."""
    from .tools.document_tools import BEKIJKEN

    aantal = 0
    for naam, tekst in trace or []:
        if naam == BEKIJKEN and tekst:
            try:
                aantal += 1 if (json.loads(tekst) or {}).get("status") == "ok" else 0
            except (ValueError, AttributeError):
                continue
    return aantal


def document_port(b, state):
    """De leespoort voor eigen documenten (ADR-019): de rungebruiker als actor, het gesprek van de beurt voor de bijlagen,
    en wat de beurt al las en bekeek voor de begroting per beurt."""
    from .document_read import DocumentReadApi
    poort = getattr(b, "documenten", None)
    if poort is None:
        poort = DocumentReadApi(b.settings, state.get("user_id", "") or "", state.get("gesprek_id", "") or "")
    # De contenttoets leest alleen de kennisbank (plan contenttoets-bronnen, P1): geen eigen of gedeelde documenten.
    poort.alleen_kennisbank = state.get("specialist") == "contenttoets"
    # De peildatum van de beurt (ADR-020 §7): de kennisbank vindt dan ook een ingetrokken versie die toen gold.
    poort.peildatum = van_beurt(state)[0]
    poort.al_gelezen = gelezen_documenttekst(state.get("source_trace"))
    poort.al_bekeken = bekeken_beelden(state.get("source_trace"))
    return poort


#: De argumenten die het spoor als filter toont. Naast die van de annotatie- en begriptools de filters van elke
#: bronconnector uit haar beschrijving (`MetadataVeld.filters`): eerst stonden alleen `tekst` en `offset` erin, en was niet
#: te zien op welk blad, soort of jaar er gezocht was (meting bekendmakingen, bevinding 6).
FILTERS = frozenset({"klasse", "jas_klassen", "tekst", "lifecycle", "laagstatus", "tekstveld", "match", "scope",
                     "bronversie", "inclusief_verouderd", "limit", "offset", "cursor", "herkomst", "aandacht", "subtype",
                     "beslist_door", "met_twijfel", "zoekterm", "status", "werkgebied_id", "volgorde", "aantal",
                     "regeling", "tabel", "inhoud", "lid", "onderdeel"}) | frozenset(
    f for c in CONNECTORS.values() for veld in c.metadata for f in veld.filters) - {"bwb_id", "artikel", "id"}


def execute_tool(b, state, writer, tool, *, operation=None, van_model=False):
    """Voer één aanroep uit, met de events eromheen. `van_model`: de aanroep komt van het model (`tools_node`), en dan moet
    elk id erin uit het gesprek komen (`id_herkomst.toets`); code die zelf een tool aanroept, leidt haar ids zelf af."""
    name, args = tool["name"], tool.get("input") or {}
    leesroute = ("annotaties_lezen" if state.get("annotaties_lezen") else "begrippen_lezen" if state.get("begrippen_lezen")
                 else "regels_lezen" if state.get("regels_lezen") else "")
    if leesroute and not operation:
        from .specialists import SPECIALISTS
        if name not in SPECIALISTS[leesroute].tools:
            return json.dumps({"status": "unavailable", "volledig": False,
                               "reden": "tool_niet_toegestaan_in_leesroute"})
    event = {"type": "tool_execution", "run_id": state.get("run_id", ""),
             "call_id": tool.get("id") or uuid4().hex, "tool": name,
             "actie": ("annotaties_lezen" if name in ANNOTATIE_TOOL_NAMEN or name == "get_annotatieweergave" else
                       "begrippen_lezen" if name in BEGRIP_TOOL_NAMEN else
                       "regels_lezen" if name in REGEL_TOOL_NAMEN else
                       "scenarios_lezen" if name in SCENARIO_TOOL_NAMEN else
                       "document_lezen" if name in DOCUMENT_TOOL_NAMEN else "bron_lezen"),
             "filters": {k: v for k, v in args.items() if k in FILTERS},
             "doel": {k: v for k, v in args.items() if k in {"bron_iri", "bwb_id", "artikel", "lid", "id"}},
             # De modelronde die om deze aanroep vroeg (1 = de eerste van de beurt); 0 als de code hem zelf deed (een
             # route, een sjabloon dat een artikel ophaalt). Twee aanroepen met dezelfde ronde liepen naast elkaar: zo
             # is te tellen of het model samen ophaalt wat het samen nodig heeft (ADR-016 §A6).
             "ronde": int(state.get("turns", 0) or 0) if van_model and not operation else 0}
    bron = bron_van(name)
    if bron is not None:
        event["bron"] = bron.naam
    writer({**event, "phase": "start", "status": "running"})
    start = monotonic()
    try:
        weigering = id_herkomst.toets(name, args, state, graph=b.graph) if van_model and not operation else None
        if weigering:
            logger.info("id_niet_uit_gesprek", extra={"categorie": "functioneel", "tool": name,
                                                       "run_id": state.get("run_id", "")})
            raw = fout("id_niet_uit_gesprek", weigering)
        elif operation:
            raw = operation()
        else:
            # De peildatum van de beurt op elke tool die tijd kent (X4c): de code geeft hem mee, niet het model.
            args = met_peildatum(name, args, state, van_model=van_model)
            raw = dispatch(name, b.graph, args, b.settings, annotaties=read_port(b, state),
                           begrippen=begrip_port(b, state),
                           regels=regel_port(b, state) if name in REGEL_TOOL_NAMEN | SCENARIO_TOOL_NAMEN else None,
                           **({"documenten": document_port(b, state)} if name in DOCUMENT_TOOL_NAMEN | {"omgeving"} else {}),
                           bronnen=state.get("bronnen"))
        if not isinstance(raw, str):
            raw = json.dumps(raw, ensure_ascii=False)
        if not weigering and not operation:
            # Een graaftool filtert niet, ze labelt (ADR-020 §6): tekst die op de peildatum niet gold, zegt dat.
            raw = label_peildatum(name, raw, state, b.graph, b.settings)
        try:
            data = json.loads(raw)
        except ValueError:
            data = {}
        if not isinstance(data, dict):
            data = {}
        status = data.get("status", "error" if raw.startswith("Fout bij tool") else "ok")
        contract = is_contract(raw) is not None and name not in AFGELEIDE_TOOL_NAMEN
        # Een documenttool heeft een eigen begroting (ADR-019 D7): een pagina van een document is groter dan één rij.
        budget = DOCUMENT_BUDGET if name in DOCUMENT_TOOL_NAMEN else BUDGET
        te_groot = contract and len(raw) > budget
        omvang = len(raw)
        if te_groot:
            # Een graaftool begrenst zijn eigen resultaat (`agent/resultaat.py`); lukt dat niet, dan is
            # dat een fout in die tool. Het model krijgt het NIET – ook niet ingekort: liever zichtbaar
            # geen resultaat dan onzichtbaar halve juridische informatie.
            logger.error("tool_resultaat_te_groot", extra={"tool": name, "omvang": omvang, "budget": budget})
            raw = fout("resultaatcontract_overschreden",
                       f"Het resultaat van {name} past niet binnen de begroting; dit is een fout in de tool.",
                       omvang=omvang, budget=budget)
            status = "error"
        results = data.get("resultaten") or ([] if not data.get("element") else [data["element"]])
        eind = {**event, "phase": "end", "status": status,
                # Alleen een antwoord dat een lijst of een element dráágt heeft een aantal. De dekking
                # heeft geen van beide, en toonde daardoor altijd "0 resultaten".
                "aantal": len(results) if ((name in AFGELEIDE_TOOL_NAMEN or contract) and status in ("ok", "partial")
                                           and ("resultaten" in data or "element" in data)) else None,
                # Bij een contract is er één waarheid: `volledig`. has_more is er een afleiding van.
                "has_more": (not data.get("volledig", True)) if contract else
                            data.get("has_more", bool(data.get("cursor") or data.get("volgende_offset")))
                            if status in ("ok", "partial") else None,
                "duur_ms": round((monotonic() - start) * 1000),
                "actualiteit": {k: data[k] for k in ("snapshot_id", "peilmoment", "volledig") if k in data},
                "foutcode": ("tool_resultaat_te_groot" if te_groot else data.get("reden") or tekstfoutcode(raw)
                             or "tool_fout")
                            if status not in ("ok", "partial") else "",
                **({"omvang": omvang, "budget": budget} if te_groot else {})}
        writer(eind)
        _meld_uitkomst(writer, name, args, eind, data)
        # Toolresultaten worden nooit afgeknipt: elke graaftool begrenst zelf (`agent/resultaat.py`),
        # een te groot resultaat is hierboven al een foutresultaat geworden.
        return raw
    except Exception:
        eind = {**event, "phase": "end", "status": "unavailable",
                "duur_ms": round((monotonic() - start) * 1000), "foutcode": "tool_mislukt"}
        writer(eind)
        _meld_uitkomst(writer, name, args, eind, {})
        raise


def _meld_uitkomst(writer, name, args, eind, data) -> None:
    """Wat de bron opleverde, als regel in het denkproces, als er iets te melden is ("Kamerstukken · 16 gevonden",
    "Begrippen · niets gevonden"). De actor is de bron, uit het register (`agent/spoorbronnen.py`). Het
    `tool_execution`-event blijft het contract voor eval, meting en audit; dit is wat de jurist ervan leest."""
    regel = uitkomstregel(name, args, eind, data)
    bron = bron_van(name)
    if regel:
        _stap(writer, bron.label if bron else "Kennisgraaf", regel, bron=bron.naam if bron else "")
