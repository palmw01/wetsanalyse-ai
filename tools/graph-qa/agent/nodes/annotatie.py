"""De annotatieketen: van bepaling naar voorgestelde JAS-markeringen (ADR-001).

`annoteer → emit`. `annoteer` haalt de bron gericht op, toetst hergebruik en afronding, en draait
daarna `jas_pipeline.keten.analyseer`: taalanalyse, deterministische detectoren, fusie met de
JAS-voorrangsregels, één kleine classifier-call op kandidaat-labels, validatie, een gerichte
reviewer op twijfelgevallen en een resolver met een vaste tabel. `emit` is de enige uitgang, zodat
de werkplek nooit tussenversies ziet.

Er is geen generatieve annotatieroute naast deze keten; de A/B-meting die daartoe besliste staat
in `docs/architectuur/metingen/`, de onderbouwing in ADR-001.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from langgraph.config import get_stream_writer
from bronmodel import BronFout, BronKeuze, onderdelen_om_te_kiezen

from ..annotatie import aanduiding_in_woorden
from ..bron_annotatie import (controleer_hergebruik, doel_event, lees_bron, lokale_elementen, lokale_relaties,
                              stand_per_optie, telling_tekst)
from ..aanwijzing import lees_aanwijzing, melding_meerdere
from ..bronregister import bij
from ..focus import na_annotatie
from ..doel import _bepaal_doel, _heeft_opgegeven_doel, _kandidaten_uit_json, _meerdere_artikelen, kandidaten_uit_graaf
from ..jas_klassen import methode_versie
from ..jas_pipeline.classificatie import promptversie
from ..jas_pipeline.verwijzingen import verwijzingen_van
from ..jas_pipeline.beslisregister import compact as beslisregister
from ..jas_pipeline.keten import analyseer
from ..jas_pipeline.broncontext import BronContext
from ..models import AgentRun
from ..narratie import _stap
from ..state import State
from .annotatie_samenvatting import aantal_bekend, samenvatting as annotatie_samenvatting
from .context import Bouw
from .. import modelkeuze
from ..skill_regels import aan as skill_regels_aan

logger = logging.getLogger("graph_qa.orchestrator")


def _hergebruikte_leden(leden: list[str]) -> str:
    """Welke leden, in woorden. Een ongenummerd onderdeel (een opsommingsstreepje: "–", "•") heeft
    geen nummer om te noemen – "leden –, –, –" zegt niets –, dus dat telt mee als aantal."""
    leden = [ld.strip() for ld in leden if ld.strip()]
    genummerd = [ld for ld in leden if any(c.isalnum() for c in ld)]
    ongenummerd = len(leden) - len(genummerd)
    if not leden:
        return "het artikel"
    if not genummerd:
        return "het onderdeel" if ongenummerd == 1 else f"{ongenummerd} onderdelen"
    nummers = f"lid {genummerd[0]}" if len(genummerd) == 1 else "leden " + ", ".join(genummerd)
    if not ongenummerd:
        return nummers
    return f"{nummers} en {ongenummerd} ongenummerd{' onderdeel' if ongenummerd == 1 else 'e onderdelen'}"


def _hergebruik_melding(hergebruik: dict[str, Any]) -> str:
    wat = _hergebruikte_leden([str(ld.get("lid", "")) for ld in hergebruik["leden"]])
    t = hergebruik["telling"]
    return (f"{wat} ongewijzigd sinds de vorige annotatie · {t['markeringen']} markeringen uit de "
            f"graaf ({telling_tekst(t)})")


# Een artikel kan veel leden hebben (IW 1990 art. 9: twaalf); de keuze is dan de hele lijst. Het
# plafond voorkomt alleen dat een ontspoorde bronboom de thread overspoelt.
MAX_OPTIES = 60


def _keuzekaart(writer, opties: list[dict], *, bwb_id: str, citeertitel: str, ouder: str,
                melding: str, soort: str) -> dict[str, Any]:
    """De jurist kiest welke bronnode de werkvoorraad in gaat; wij annoteren nog niets.

    Zelfde `kandidaten`-event als bij een onderwerpvraag, additief verrijkt: elke optie draagt haar
    `bron_iri`, zodat de gekozen beurt de supervisor en het ophalen overslaat. `keuze.soort` is
    "onderdeel" (leden of subbepalingen van één bepaling; "alles" = elk als eigen laag) of
    "bepaling" (een dubbelzinnig nummer). Alle opties komen uit de brongraaf.
    """
    kandidaten = [{"bwbId": bwb_id, "artikel": o["artikel"], "lid": o["lid"], "citeertitel": citeertitel,
                   "fragment": o["fragment"], "bron_iri": o["bron_iri"], "nummer": o["nummer"],
                   "soort": o["type"], "label": o["label"], **({"stand": o["stand"]} if "stand" in o else {}),
                   **({"gekozen": True} if o.get("gekozen") else {})}
                  for o in opties[:MAX_OPTIES]]
    writer({"type": "kandidaten", "kandidaten": kandidaten,
            "keuze": {"soort": soort, "ouder": ouder, "alles": soort == "onderdeel"}})
    writer({"type": "token", "content": melding})
    return {"klaar": {"answer": melding, "voorstellen": [], "messages": [{"role": "assistant", "content": melding}]}}


def _opties_melding(ouder: str, opties: list[dict]) -> str:
    wat = "leden" if all(o["type"] == "Lid" for o in opties) else "onderdelen"
    return f"{ouder} heeft {len(opties)} {wat}. Welk deel wil je annoteren?"


#: De melding als de ophaalstap geen bepaling opleverde.
GEEN_DOEL = ("Ik heb de bepaling niet gevonden om te annoteren. Noem de regeling en het artikel, bijvoorbeeld "
             "“annoteer artikel 9 lid 1 van de Invorderingswet 1990” of “annoteer Leidraad Invordering 2008, 1.1.2”.")


def _bereid_voor(b: Bouw, state: State, writer) -> dict[str, Any]:
    """De bron gericht ophalen, hergebruik en afronding toetsen, het `doel`-event bij volledig
    hergebruik. Geeft `{"klaar": update}` als de beurt hier eindigt, anders doel, bron, hergebruik,
    soort en aanduiding."""
    doel = _bepaal_doel(state)
    if not (str(doel.get("bwbId") or "").strip() or str(doel.get("bron_iri") or "").strip()):
        # Geen doel uit de ophaalstap (hij haalde niets op): geen aanroep met een leeg doel, die alleen "Ongeldig BWB-id"
        # gaf (acceptatie 23 nov 2026), maar een melding die zegt wat er nodig is.
        _stap(writer, "Klaar", "niet geannoteerd – de bepaling is niet gevonden")
        writer({"type": "token", "content": GEEN_DOEL})
        return {"klaar": {"answer": GEEN_DOEL, "voorstellen": [], "messages": [{"role": "assistant", "content": GEEN_DOEL}]}}
    geheel = bool((state.get("opgegeven_doel") or {}).get("geheel"))
    # "artikel 9 lid 1 en 3" of "9.1 en 9.5": één artikel, meerdere leden. Dan wordt het artikel
    # het doel en staan de genoemde leden vooraf aangevinkt op de kaart. Een meegestuurd doel (een
    # keuze op de kaart zelf) blijft precies wat de jurist aanwees.
    aanwijzing = None if _heeft_opgegeven_doel(state) else lees_aanwijzing(state.get("zelfstandige_vraag") or state.get("question", ""))
    genoemd = aanwijzing.leden if aanwijzing else ()
    if (len(genoemd) == 1 and not geheel and aanwijzing and len(aanwijzing.artikelen) == 1
            and not str(doel.get("lid") or "").strip() and not str(doel.get("bron_iri") or "").strip()
            and str(doel.get("artikel") or "").strip().lower() == aanwijzing.artikelen[0]):
        # "artikel 274d lid 2" terwijl de ophaalstap eindigde op het hele artikel: dan is het genoemde lid het doel, geen
        # keuzekaart met alle leden. Alleen als het artikel van het doel precies het genoemde is: bij een beleidsregel is
        # "9.1" het doel en "1" geen lid (ronde 1 annotatie-iteraties, 29 nov 2026).
        doel = {**doel, "lid": genoemd[0]}
    if len(genoemd) > 1 and not geheel:
        # Het artikel zoals de vraag het noemt ("3.57" bij "artikel 3.57 leden 1 en 4"), niet de stam van het doel: een
        # wet als de Wet IB 2001 nummert haar artikelen decimaal.
        stam = (aanwijzing.artikelen[0] if aanwijzing and len(aanwijzing.artikelen) == 1
                else str(doel.get("artikel") or doel.get("nummer") or "").split(".", 1)[0])
        doel = {"bwbId": doel.get("bwbId", ""), "artikel": stam, "lid": "", "nummer": "",
                "citeertitel": doel.get("citeertitel", "")}
    try:
        bron = lees_bron(b, state, doel, writer)
        snapshot = bron["bron_snapshot"]
        opties = [] if geheel else onderdelen_om_te_kiezen(snapshot)
        if opties:
            ouder = snapshot["doel"]["label"]
            if len(genoemd) > 1:
                stam = snapshot["doel"]["nummer"]
                opties = [{**o, "gekozen": o["lid"] in genoemd or o["nummer"] in {f"{stam}.{x}" for x in genoemd}}
                          for o in opties]
            met_stand = stand_per_optie(b, state, writer, snapshot, opties)
            melding = _opties_melding(ouder, opties)
            if met_stand is None:
                melding += " De stand per onderdeel kon ik nu niet ophalen."
            return _keuzekaart(writer, met_stand or opties, bwb_id=snapshot["doel"]["bwb_id"],
                               citeertitel=snapshot["doel"]["citeertitel"], ouder=ouder,
                               melding=melding, soort="onderdeel")
        if doel.get("lid") and snapshot["doel"]["type"] != "Lid" and not snapshot["doel"]["lid"]:
            # "artikel 9 lid 1" van een beleidsregel is bepaling 9.1 (`bronmodel._kies_lid`).
            _stap(writer, "Bron", f"{snapshot['doel']['citeertitel']} kent bij {doel.get('artikel')} geen "
                                  f"leden; ik neem bepaling {snapshot['doel']['nummer']}")
        bron, hergebruik = controleer_hergebruik(b, state, bron, writer)
    except BronKeuze as keuze:
        melding = f"{keuze}. Welke bedoel je?"
        return _keuzekaart(writer, keuze.opties, bwb_id=str(doel.get("bwbId") or ""),
                           citeertitel=str(doel.get("citeertitel") or ""), ouder=keuze.ouder,
                           melding=melding, soort="onderdeel" if keuze.ouder else "bepaling")
    except BronFout as fout:
        # De beurt eindigt hier, en dat is de bedoeling. Doorgaan zou markeringen opleveren onder een
        # aanduiding die de werkplek niet kan openen – de jurist ziet dan pas bij het openen dat er
        # iets mis is, en heeft ondertussen een document in zijn werkvoorraad dat nergens bij hoort.
        melding = f"Ik kan de gevraagde bepaling nu niet annoteren: {fout}."
        if "bestaat niet" in str(fout) and (buiten := _niet_in_graaf(b, doel)) is not None:
            # Een regeling buiten de kennisgraaf (ADR-013, fase 1e): annoteren vraagt een bronnode in de graaf.
            melding = (f"Ik kan deze bepaling niet annoteren: {buiten} staat niet in de kennisgraaf, en annoteren kan pas "
                       "na een import in de graaf. Lezen kan wel, via de bron Wetgeving buiten de kennisgraaf.")
        writer({"type": "token", "content": melding})
        return {"klaar": {"answer": melding, "voorstellen": [], "messages": [{"role": "assistant", "content": melding}]}}

    soort = bron["bron_snapshot"]["doel"]["type"]
    doel = _bepaal_doel({**state, **bron})
    aanduiding = doel.get("artikel") or doel.get("nummer") or ""
    if not bron["corpus"].strip():
        melding = ("Ik kon de gevraagde bepaling niet ophalen om te annoteren – controleer de wet en het "
                   "artikel/lid (bij een beleidsregel bv. '9.1').")
        writer({"type": "token", "content": melding})
        return {"klaar": {"answer": melding, "voorstellen": [], "messages": [{"role": "assistant", "content": melding}]}}

    if hergebruik:
        _stap(writer, "Hergebruik", _hergebruik_melding(hergebruik))
        if hergebruik["volledig"]:
            # Geen modelaanroep: de laag staat er, met de oordelen van de juristen erbij. `emit` meldt
            # het en de driver legt vast dát er hergebruikt is.
            writer({"type": "doel", "doel": doel_event(doel, bron)})
            return {"klaar": {**bron, "hergebruik": hergebruik, "voorstellen": [], "answer": ""}}
    return {"doel": doel, "bron": bron, "hergebruik": hergebruik, "soort": soort, "aanduiding": aanduiding}


def annoteer_node(b: Bouw, state: State) -> dict[str, Any]:
    writer = get_stream_writer()
    if state.get("annotaties_lezen"):
        raise ValueError("Een leesroute mag geen annotatie produceren")
    # Een ONDERWERP in plaats van een bepaling: de ophaal-agent legt kandidaten voor en wij
    # annoteren nog niets. Welke bepaling de werkvoorraad in gaat is een keuze van de jurist.
    if not _heeft_opgegeven_doel(state):
        meerdere = _meerdere_artikelen(state)
        if meerdere:
            melding = melding_meerdere(meerdere)
            writer({"type": "token", "content": melding})
            _stap(writer, "Klaar", "niet geannoteerd – vraag opnieuw voor één artikel")
            return {"answer": melding, "voorstellen": [], "messages": [{"role": "assistant", "content": melding}]}
    kandidaten = kandidaten_uit_graaf(b.graph, _kandidaten_uit_json(state.get("answer", "")))
    if kandidaten:
        writer({"type": "kandidaten", "kandidaten": kandidaten})
        melding = f"Ik vond {len(kandidaten)} bepalingen over dit onderwerp. Kies welke je wilt laten annoteren."
        writer({"type": "token", "content": melding})
        return {"answer": melding, "voorstellen": [], "messages": [{"role": "assistant", "content": melding}]}

    voorbereid = _bereid_voor(b, state, writer)
    if "klaar" in voorbereid:
        return voorbereid["klaar"]
    doel, bron, hergebruik = voorbereid["doel"], voorbereid["bron"], voorbereid["hergebruik"]
    soort, aanduiding, lid = voorbereid["soort"], voorbereid["aanduiding"], doel.get("lid", "")
    plek = aanduiding_in_woorden(aanduiding, lid, soort)
    # Met de regeling: "art. 7a lid 1" zonder naam zei niet uit welke regeling de bron kwam (E2E 16 nov 2026, D-1).
    titel = str(((bron.get("bron_snapshot") or {}).get("doel") or {}).get("citeertitel") or doel.get("citeertitel") or "")
    _stap(writer, "Bron", f"{plek}{f' ({titel})' if titel else ''}, {len(bron['corpus'])} tekens")

    uitkomst = analyseer(
        snapshot=bron["bron_snapshot"], corpus_segmenten=bron["corpus_segmenten"], corpus=bron["corpus"],
        llm=b.llm, model=b.model, settings=b.settings, lid=lid,
        vindplaats=f"{doel.get('bwbId', '')} {plek}",
        hergebruikte_nodes=frozenset(bron.get("hergebruikte_nodes") or []),
        context=BronContext.ouders(bron["bron_snapshot"]) if b.settings.broncontext else None,
        melding=lambda fase, samenvatting, ms: _stap(writer, fase, samenvatting, duur_ms=ms),
        # De verwijzingen van de bepaling (anker en doel), voor `uitzondering_op` en `toepassing` met een hele bepaling
        # als eindpunt (M-1-1). Alleen met de proefvlag: zonder blijft de beurt bitgelijk.
        verwijzingen=verwijzingen_van(b.graph, [s["bron_iri"] for s in bron["bron_snapshot"]["segmenten"]])
        if b.settings.relatie_voorstellen else None,
    )
    if uitkomst.meting.get("gedegradeerd"):
        # De beurt slaagt, maar zonder zinsontleding ontbraken subject-, object- en bijzindetectie.
        # Dat hoort de jurist te weten, niet alleen in een ingeklapte statusregel.
        writer({"type": "waarschuwing", "message": (
            f"De zinsontleding was niet beschikbaar voor {len(uitkomst.meting['gedegradeerd'])} "
            "bronnode(s). Alleen vaste patronen (termijnen, bedragen, verwijzingen, formules) zijn "
            "gezocht; onderwerpen, voorwerpen en bijzinnen kunnen ontbreken.")})
    writer({"type": "doel", "doel": doel_event(doel, bron)})

    analyse = {"meting": uitkomst.meting,
               # Per kandidaat de uitkomst, óók als die "niets" was (validatieplan V4). Reist met de
               # dekking mee naar de batch; zie `jas_pipeline/beslisregister.py`.
               "beslissingen": beslisregister(uitkomst.fusie.kandidaten, uitkomst.beslissingen,
                                              uitkomst.voorstellen, uitkomst.fusie.bijdragen),
               "detectoren": [list(d) for d in uitkomst.fusie.detectoren],
               "overgeslagen": [o.model_dump() for o in uitkomst.fusie.overgeslagen]}
    if b.settings.relatie_voorstellen:
        # Proefvlag (ADR-011): de voorstellen tussen de voorstellen, met ankers als eindpunten. Alleen met de vlag
        # een veld, zodat de analyse zonder vlag bitgelijk blijft.
        analyse["relaties"] = uitkomst.relaties
    if not uitkomst.voorstellen:
        leeg = f"Ik vond geen JAS-elementen om te markeren in {plek}."
        writer({"type": "token", "content": leeg})
        return {"answer": leeg, "voorstellen": [], **bron, "hergebruik": hergebruik or {}, "analyse": analyse,
                "messages": [{"role": "assistant", "content": leeg}]}
    return {"voorstellen": uitkomst.voorstellen, **bron, "hergebruik": hergebruik or {},
            "analyse": analyse, "answer": ""}


def _instellingen(b: Bouw, state: State) -> dict[str, Any]:
    """Wat de uitkomst van deze beurt stuurt, plus wat er gemeten is – voor de run-provenance."""
    s = b.settings
    return {"taal_provider": s.taal_provider, "classifier_granulariteit": s.classifier_granulariteit,
            "classifier_temperature": s.classifier_temperature, "classifier_spankeuze": s.classifier_spankeuze,
            "classifier_parallel": s.classifier_parallel,
            # Het model per stap van de keten, zoals het beheer het koos (`agent/modelkeuze.py`): de run noemt het
            # model van de classifier, en de reviewer kan een ander hebben.
            "reviewer_model": modelkeuze.model_voor(["stap:jas_reviewer"], b.model),
            "deterministisch_accepteren": s.deterministisch_accepteren, "gerichte_review": s.gerichte_review,
            "relatie_voorstellen": s.relatie_voorstellen,
            "skill_regels": skill_regels_aan(),
            "meting": (state.get("analyse") or {}).get("meting", {})}


def emit_node(b: Bouw, state: State) -> dict[str, Any]:
    """De enige plek die annotatie-events uitstuurt: één `run`, een `element` per voorstel en de
    samenvattings-`token`."""
    writer = get_stream_writer()
    if state.get("annotaties_lezen"):
        raise ValueError("Een leesroute mag geen annotatie opslaan")
    voorstellen = list(state.get("voorstellen") or [])
    hergebruik = state.get("hergebruik") or {}
    if not voorstellen and not hergebruik and not state.get("bron_snapshot"):
        return {}
    doel = _bepaal_doel(state)
    if hergebruik:
        # Vóór alles: de werkplek toont "hergebruikt uit een eerdere annotatie", en de driver legt
        # vast dát er hergebruikt is. Het event draagt geen elementen: de laag komt bij de api
        # vandaan (Postgres is de waarheid).
        writer({"type": "hergebruik", "hergebruik": {
            k: hergebruik[k] for k in ("slug", "status", "bijgewerkt", "leden", "telling", "volledig")
        }})
    if hergebruik.get("volledig"):
        return _emit_hergebruik(b, state, doel, hergebruik, writer)
    aanduiding = doel.get("artikel") or doel.get("nummer") or ""
    voorstellen = lokale_elementen(voorstellen, state)

    # Vóór de elementen: waarmee deze voorstellen zijn gemaakt. De werkplek legt het vast bij de api
    # en de export draagt het als herkomst; per element staat het spoor in `trace`.
    writer({"type": "run", "run": AgentRun(
        model=modelkeuze.model_voor(["stap:jas_classifier"], b.model), provider=b.settings.llm_provider,
        agent_versie=b.settings.agent_versie,
        modus="opnieuw" if state.get("hergebruik_modus") == "opnieuw" else "nieuw",
        prompt_hash=promptversie(b.settings.classifier_spankeuze), methode_versie=methode_versie(),
        instellingen=_instellingen(b, state), tijd=datetime.now(timezone.utc),
    ).model_dump(mode="json")})

    meting = (state.get("analyse") or {}).get("meting") or {}
    if meting.get("dekking") is not None:
        # Vóór de elementen: wat de keten wel en niet heeft kunnen bekijken. Vervangt de vervallen
        # `ontbrekend`-lijst – geen gok van een model over wat mist, maar een meting van welke tekst
        # geen enkele detector raakte. Nooit te lezen als recall.
        writer({"type": "dekking", "dekking": {
            "per_bron": meting["dekking"], "proces": meting.get("per_status", {}),
            "gedegradeerd": meting.get("gedegradeerd", []), "taal_model": meting.get("taal_model", ""),
            "fasen": meting.get("fasen", []),
            "beslissingen": (state.get("analyse") or {}).get("beslissingen", []),
        }})

    for v in voorstellen:
        writer({"type": "element", "element": v})
    # Relatievoorstellen (ADR-011, proefvlag): na de elementen, met de ankers van beide eindpunten. Alleen wat naar
    # een uitgestuurd element wijst gaat mee; de api zet de ankers na het opslaan om naar element-id's.
    relaties = lokale_relaties((state.get("analyse") or {}).get("relaties") or [], voorstellen, state)
    if relaties:
        writer({"type": "relaties", "relaties": relaties})

    plek = f"artikel {aanduiding}" + (f" lid {doel['lid']}" if doel.get("lid") else "")
    # Hoogstens vier zinnen, alles uit de voorstellen zelf – geen modelaanroep, niets verzonnen.
    samenvatting = annotatie_samenvatting(voorstellen, doel, aantal_bekend(voorstellen, state.get("annotatie_weergave")))
    _stap(writer, "Klaar", f"{len(voorstellen)} elementen ter beoordeling")
    writer({"type": "token", "content": samenvatting})

    # Geheugen: een leesbaar spoor in de historie én de focus als gestructureerde toestand, zodat een
    # vervolgvraag ("waarom Rechtssubject?") weet welke bepaling en welke markering bedoeld is.
    snapshot = state.get("bron_snapshot") or {}
    focus = na_annotatie(snapshot, plek, str(doel.get("citeertitel") or ""), voorstellen)
    # De geannoteerde tekst kwam letterlijk uit de graaf (`bronmodel.resolve`); een vervolgvraag die
    # eruit citeert ("waarom is 'zes weken na de dagtekening' een Tijdsaanduiding?") is daarmee
    # onderbouwd, ook als de antwoordbeurt hem niet opnieuw ophaalt.
    return {"answer": samenvatting, "focus": focus, "bronregister": _register(state, focus),
            "entities_seen": [focus["bron_iri"]] if focus["bron_iri"] else [],
            "messages": [{"role": "assistant", "content": _geheugenregel(focus, "")}]}


def _register(state: State, focus: dict[str, Any]) -> Any:
    """De geannoteerde tekst kwam letterlijk uit de graaf (`bronmodel.resolve`). In het register is een vervolgvraag die
    eruit citeert onderbouwd, ook als de antwoordbeurt hem niet opnieuw ophaalt. Voor beide uitgangen van emit."""
    return bij(state.get("bronregister"), [("get_bronnode", f"{focus['bron_iri']}\n{state.get('corpus', '')}")]
               if state.get("corpus") else [])


def _geheugenregel(focus: dict[str, Any], extra: str) -> str:
    """Wat er van een annotatie in de historie blijft: bepaling, bronnode en per markering id ·
    klasse · tekst. Het id maakt `get_annotatie` bruikbaar; zonder kon het model een markering
    alleen bij naam noemen."""
    elems = "; ".join(f"{e.get('id', '?')} · {e.get('klasse', '')} · '{e.get('tekst', '')}'"
                      for e in focus["elementen"][:12])
    meer = " (…)" if focus["aantal"] > 12 else "."
    return (f"[Annotatie {focus['label']}{extra} – bronnode {focus['bron_iri']}] "
            f"{focus['aantal']} JAS-elementen: {elems}{meer}")


def _emit_hergebruik(
    b: Bouw, state: State, doel: dict[str, Any], hergebruik: dict[str, Any], writer,
) -> dict[str, Any]:
    """De uitgang zonder nieuwe voorstellen: alles kwam uit de laag."""
    aanduiding = doel.get("artikel") or doel.get("nummer") or ""
    plek = f"artikel {aanduiding}" + (f" lid {doel['lid']}" if doel.get("lid") else "")
    writer({"type": "run", "run": AgentRun(
        model=modelkeuze.model_voor(["stap:jas_classifier"], b.model), provider=b.settings.llm_provider,
        agent_versie=b.settings.agent_versie,
        stop_reden="hergebruikt", modus="hergebruik",
        leden=[str(ld.get("lid", "")) for ld in hergebruik["leden"]],
        prompt_hash=promptversie(b.settings.classifier_spankeuze), methode_versie=methode_versie(),
        tijd=datetime.now(timezone.utc),
    ).model_dump(mode="json")})
    t = hergebruik["telling"]
    samenvatting = (
        f"{plek[0].upper()}{plek[1:]} is al geannoteerd en de wettekst is sindsdien niet veranderd. "
        f"Ik heb de bestaande annotatie hergebruikt: {t['markeringen']} markeringen, waarvan "
        f"{telling_tekst(t, nog=True)}."
        " Wil je toch een nieuwe ronde, vraag dan om opnieuw annoteren – wat al beoordeeld is "
        "blijft staan."
    )
    _stap(writer, "Klaar", f"hergebruikt · {t['markeringen']} markeringen uit de laag")
    writer({"type": "token", "content": samenvatting})
    markeringen = hergebruik.get("markeringen") or []
    focus = na_annotatie(state.get("bron_snapshot") or {}, plek, str(doel.get("citeertitel") or ""),
                         markeringen, hergebruikt=True)
    return {"answer": samenvatting, "focus": focus, "bronregister": _register(state, focus),
            "entities_seen": [focus["bron_iri"]] if focus["bron_iri"] else [],
            "messages": [{"role": "assistant", "content": _geheugenregel(focus, ", hergebruikt")}]}


def _niet_in_graaf(b: Bouw, doel: dict[str, Any]) -> str | None:
    """De regeling van het doel als die zeker niet in de kennisgraaf staat, anders None (ook bij een storing)."""
    from ..tools.wetgeving_tools import GraafOnbekend, graaftoestanden

    bwb_id = str(doel.get("bwbId") or "")
    if not bwb_id:
        return None
    try:
        if graaftoestanden(b.graph, [bwb_id]).get(bwb_id) is not None:
            return None
    except GraafOnbekend:
        return None
    return str(doel.get("citeertitel") or "") or bwb_id
