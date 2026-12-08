"""De node `subagent_vervolg`: een klik op de vraagkaart van een subagent (ADR-016 §A4, §A5), zonder model.

De bevestiging vóór meer subagents (`sa_start`) start ze (`subagent.voer_plan_uit`); daarna zoals hieronder.

De kaart (`subagent.vraagkaart`, `intake_id` `sa-<delegatie>`) stelt de vragen van een subagent één voor één. Een klik:

1. leest de delegatie bij de api. Staat ze niet meer op `wacht`, dan zegt een vaste zin dat de vraag niet meer openstaat;
2. *Laat maar* (`afbreken`) sluit de delegatie af (`gestopt`), en de subagent gaat niet verder;
3. een antwoord komt bij de delegatie (`uitkomst.antwoorden`). Staat er nog een vraag open, dan komt de volgende kaart;
4. na de laatste vraag hervat de code de subagent in zijn deelgesprek (`subagent.hervat`), met de antwoorden van de jurist.
   Heeft hij daarna weer een vraag, dan komt die als kaart. Anders gaat de beurt naar de centrale agent, met het rapport
   als gegeven in de context van de beurt (`State.rapporten`), en schrijft die de bundel. Zijn toolresultaten gaan in de
   trace, zodat `verify` de samenvatting ertegen toetst.

De volgorde en de antwoorden staan bij de api, niet in het gesprek: herladen of een tussenvraag breekt niets.
"""
from __future__ import annotations

import logging
from typing import Any

from langgraph.config import get_stream_writer

from .. import subagent as sub
from ..agents.uitvoering import draai
from ..agentvorm import CENTRAAL
from ..narratie import _stap
from ..state import State
from ..wetsanalyse_api import WetsanalyseApiFout
from .context import Bouw, met_api

logger = logging.getLogger("graph_qa.subagent")

PREFIX = "sa-"
GESTOPT = "Dan laat ik deze vraag rusten; de subagent gaat niet verder. Wat hij al vond, staat in zijn deelgesprek."
VOLGENDE = "Dank je. De subagent heeft nog een vraag."
#: Na de bevestiging van meer subagents, als er een een vraag heeft: de andere zijn klaar, en hun rapport wacht.
EEN_VRAAG = ("De subagents zijn aan het werk geweest; een ervan heeft eerst een vraag. Wat de andere opleverden, vat ik "
             "samen zodra die vraag beantwoord is.")

#: Wat van een kind nodig is om hem later te bundelen: het rapport, wat de controle vond, en de toolresultaten voor `verify`.
_KIND_VELDEN = ("rapport", "answer", "antwoord", "source_trace", "onbevestigd", "niet_onderbouwd", "afbakening", "periode")


def _wachtend(paren: list[tuple[sub.Afloop, dict[str, Any]]], delegatie_id: str) -> list[dict[str, Any]]:
    """De kinderen met een rapport (niet die met een vraag) om in het checkpoint te bewaren tot de bundel."""
    return [{"delegatie_id": delegatie_id, "afloop": a.als_dict(), "kind": {k: kind[k] for k in _KIND_VELDEN if k in kind}}
            for a, kind in paren if a.uitkomst != "vraag"]


def _terug(wacht: list[dict[str, Any]], delegatie_id: str, al: set[str]) -> list[tuple[sub.Afloop, dict[str, Any]]]:
    """De bewaarde kinderen van deze delegatie als paren, behalve die nu opnieuw liepen (`al`: hun gesprek)."""
    uit = []
    for w in wacht:
        if w.get("delegatie_id") != delegatie_id or (w.get("afloop") or {}).get("gesprek_id") in al:
            continue
        velden = {k: v for k, v in (w.get("afloop") or {}).items() if k in sub.Afloop.__dataclass_fields__}
        uit.append((sub.Afloop(**velden), dict(w.get("kind") or {})))
    return uit
NIET_GESTART = "Dan begin ik er niet aan; er is niets gestart."
AANBOD_AFGESLAGEN = "Goed, dan blijft het bij het antwoord hierboven."
STORING = "Dat lukte nu niet: de wetsanalyse-api haperde. Probeer het zo opnieuw; je antwoord is niet verloren gegaan."


def delegatie_van(state: State) -> str:
    return str((state.get("intake_actie") or {}).get("intake_id", "")).removeprefix(PREFIX)


def _antwoord(actie: dict[str, Any]) -> str:
    """Het antwoord van de jurist: de gekozen optie en wat hij typte."""
    delen = [*(actie.get("keuzes") or []), actie.get("tekst") or "", *(actie.get("teksten") or [])]
    return "; ".join(d for x in delen if (d := " ".join(str(x).split())))


async def _verwerk(b: Bouw, state: State, stuur) -> dict[str, Any]:
    actie = state.get("intake_actie") or {}
    delegatie_id = delegatie_van(state)
    async with met_api(b, state.get("user_id", "")) as api:
        try:
            delegatie = await api.haal_delegatie(delegatie_id)
        except WetsanalyseApiFout:
            return {"tekst": sub.AL_BEANTWOORD}
        kinderen = list((delegatie.get("uitkomst") or {}).get("kinderen") or [])
        # Een plan van de leesronde (5e): na afloop legt de code de uitkomst vast in plaats van een bundel.
        leesronde = (delegatie.get("plan") or {}).get("leesronde")
        if delegatie.get("soort") == "subagent" and delegatie.get("status") == "wacht" and not kinderen:
            # De bevestiging vóór meer subagents (ADR-016 §A5): nog niets gestart.
            if actie.get("actie") == "afbreken":
                await api.wijzig_delegatie(delegatie_id, {"status": "gestopt", "uitkomst": {"door": "gebruiker"}})
                return {"tekst": NIET_GESTART}
            paren, weigering = await sub.voer_plan_uit(
                state, delegatie_id, stuur, settings=b.settings, kinderen=b.kinderen, api=api,
                gestopt=lambda: bool(b.stop_check and b.stop_check()))
            if weigering:
                return {"tekst": weigering}
            # Alleen een vraag van een kind houdt de bundel op; een aanbod uit code komt onder het antwoord
            # (`finalize_node`).
            j = next((k for k, (a, _) in enumerate(paren) if a.uitkomst == "vraag" and a.vragen), None)
            if j is not None:
                return {"paren": paren, "kaart": sub.vraagkaart(delegatie_id, paren[j][0].vragen, 1)}
            return {"paren": paren, "leesronde": leesronde}
        i = sub.eerste_vraag(kinderen)
        if i is None or not sub.kan_vervolgen(delegatie, kinderen[i]):
            return {"tekst": sub.AL_BEANTWOORD}
        if kinderen[i].get("aanbod") and kinderen[i].get("uitkomst") != "vraag" and (
                actie.get("actie") in ("overslaan", "afbreken") or _antwoord(actie) == sub.NIET_LEZEN):
            # Nee op een aanbod: het antwoord staat al, dus er is niets te hervatten. Het aanbod vervalt.
            kinderen[i] = {k: v for k, v in kinderen[i].items() if k not in ("aanbod", "vragen", "antwoorden")}
            await api.wijzig_delegatie(delegatie_id, {"status": sub.eindstand(kinderen), "uitkomst": {"kinderen": kinderen}})
            if leesronde:
                # De leesronde is afgerond: de toewijzing deed de code bij het vastleggen (`leesronde.wijs_toe`), dus er
                # is niets te hervatten (nameting leesronde 9 dec 2026: de vaste zin klonk alsof er niets gebeurde).
                from .. import leesronde as lr
                return {"tekst": lr.AFGEROND}
            return {"tekst": AANBOD_AFGESLAGEN}
        if actie.get("actie") == "afbreken":
            await api.wijzig_delegatie(delegatie_id, {"status": "gestopt", "uitkomst": {"kinderen": kinderen,
                                                                                         "door": "gebruiker"}})
            return {"tekst": GESTOPT}
        vragen = list(kinderen[i].get("vragen") or [])
        antwoorden = [*(kinderen[i].get("antwoorden") or []),
                      _antwoord(actie) if actie.get("actie") != "overslaan" else "(geen antwoord)"]
        if len(antwoorden) < len(vragen):
            kinderen[i] = {**kinderen[i], "antwoorden": antwoorden}
            await api.wijzig_delegatie(delegatie_id, {"status": "wacht", "uitkomst": {"kinderen": kinderen}})
            return {"tekst": VOLGENDE, "kaart": sub.vraagkaart(delegatie_id, vragen, len(antwoorden) + 1,
                                                               aanbod=bool(kinderen[i].get("aanbod")))}
        afloop, kind, weigering = await sub.hervat(
            state, delegatie_id, antwoorden, stuur, settings=b.settings, kinderen=b.kinderen, api=api,
            van="van de gebruiker", gestopt=lambda: bool(b.stop_check and b.stop_check()))
        if weigering:
            return {"tekst": weigering}
        # Wacht er nog een kind (dit kind met een nieuwe vraag, of een ander), dan de kaart voor de eerste.
        na = list(((await api.haal_delegatie(delegatie_id)).get("uitkomst") or {}).get("kinderen") or [])
        # Alleen een vraag van een kind houdt de bundel op; een aanbod uit code niet.
        j = next((k for k, x in enumerate(na) if x.get("uitkomst") == "vraag" and x.get("vragen")), None)
        kaart = sub.vraagkaart(delegatie_id, na[j]["vragen"], 1) if j is not None else None
        return {"paren": [(afloop, kind)], "kaart": kaart, "leesronde": leesronde}


def subagent_vervolg_node(b: Bouw, state: State) -> dict[str, Any]:
    writer = get_stream_writer()
    # Wat de klik was (E2E 16 nov 2026, D-7): een bevestiging van het plan start de subagents, een afwijzing niets, en
    # alleen een antwoord op een vraag naar boven gaat naar een subagent.
    actie = state.get("intake_actie") or {}
    _stap(writer, "Lex", ("start niets: je wees het plan af" if actie.get("actie") == "afbreken"
                          else "start de subagents uit het plan") if actie.get("stap") == "sa_start"
          else "stopt de subagent op je verzoek" if actie.get("actie") == "afbreken"
          else "geeft je antwoord aan de subagent", route="subagent")
    if b.kinderen is None or not b.settings.legt_zelf_vast:
        uit: dict[str, Any] = {"tekst": "Een subagent kan hier niet verder. Stel je vraag opnieuw."}
    else:
        try:
            uit = draai(lambda stuur: _verwerk(b, state, stuur), loop=b.loop, schrijf=writer)
        except WetsanalyseApiFout:
            logger.warning("subagent_vervolg: api-fout", extra={"categorie": "technisch"})
            uit = {"tekst": STORING}
    paren = uit.get("paren")
    delegatie_id = delegatie_van(state)
    wacht = list(state.get("wachtende_rapporten") or [])
    if paren:
        if uit.get("kaart"):
            # Een ander kind heeft nog een vraag: de rapporten die er al zijn, wachten in het checkpoint tot de bundel
            # (bugonderzoek ADR-016, B1: ze vielen hier weg, en de centrale agent vatte alleen het laatste kind samen).
            klaar = _wachtend(paren, delegatie_id)
            nu = {(w["afloop"].get("gesprek_id")) for w in klaar}
            wacht = [w for w in wacht if (w.get("afloop") or {}).get("gesprek_id") not in nu] + klaar
            tekst = EEN_VRAAG if klaar and len(paren) > 1 else VOLGENDE
            writer({"type": "token", "content": tekst})
            writer({"type": "vraagkaart", "vraagkaart": uit["kaart"]})
            return {"answer": tekst, "messages": [{"role": "assistant", "content": tekst}], "wachtende_rapporten": wacht}
        else:
            # Klaar of niet gelukt: de centrale agent schrijft de bundel met de rapporten als gegeven, ook die van
            # kinderen die al klaar waren terwijl een ander een vraag had. Hun toolresultaten gaan in de trace, zodat
            # `verify` de samenvatting ertegen toetst.
            paren = _terug(wacht, delegatie_id, {a.gesprek_id for a, _ in paren}) + list(paren)
            if uit.get("leesronde"):
                return _leesronde_vast(b, state, writer, uit["leesronde"], paren,
                                       [w for w in wacht if w.get("delegatie_id") != delegatie_id])
            trace = list(state.get("source_trace") or [])
            for _a, kind in paren:
                trace += [tuple(x) for x in kind.get("source_trace") or []]
            return {"specialist": CENTRAAL, "source_trace": trace, "subagenten": [a.als_dict() for a, _ in paren],
                    "wachtende_rapporten": [w for w in wacht if w.get("delegatie_id") != delegatie_id],
                    "rapport_steun": sub.steun_van(kind for _a, kind in paren),
                    "rapport_citaten": sub.citaten_van(kind for _a, kind in paren),
                    "rapporten": ("RAPPORTEN VAN DE SUBAGENTS (de gebruiker bevestigde het plan of beantwoordde hun "
                                  "vragen; vat ze samen voor de gebruiker):\n" + sub.bundel_rapporten(paren) + "\n\n")}
    tekst = uit.get("tekst") or sub.AL_BEANTWOORD
    writer({"type": "token", "content": tekst})
    if uit.get("kaart"):
        writer({"type": "vraagkaart", "vraagkaart": uit["kaart"]})
    return {"answer": tekst, "messages": [{"role": "assistant", "content": tekst}]}


#: Lukte het vastleggen na de leesronde niet: de rapporten staan in de deelgesprekken.
LEESRONDE_STORING = ("De subagents zijn klaar, maar vastleggen bij de lezingen lukte niet: de wetsanalyse-api haperde. "
                     "Wat ze lazen, staat in hun deelgesprekken.")


def _leesronde_vast(b: Bouw, state: State, writer, meta: dict[str, Any], paren: list[tuple[sub.Afloop, dict[str, Any]]],
                    wacht: list[dict[str, Any]]) -> dict[str, Any]:
    """Na de leesronde (5e): wat gelezen én geciteerd is, legt de code vast als onderbouwing bij de lezing (of als
    voorstel op de begripskaart), en de beurt eindigt met tekst uit code. Geen bundel van de centrale agent: er is niets
    te kiezen, en een samenvatting door een model zou een lezing kunnen kiezen."""
    from .. import leesronde

    _stap(writer, "Lex", "legt vast wat de subagents lazen en citeerden", route="leesronde")

    def wijs(stukken: list[dict[str, Any]]) -> dict[str, str]:
        # Alleen als een subagent de vorm van de toewijzing niet volgde: één strikte stap kiest per stuk de lezing.
        _stap(writer, "Lex", "zet de gelezen stukken bij de lezingen", route="leesronde")
        return leesronde.wijs_toe(b.llm, b.model, meta, stukken)

    async def vast(_stuur) -> str:
        async with met_api(b, state.get("user_id", "")) as api:
            return await leesronde.leg_vast(api, meta, [kind for _a, kind in paren], wijs=wijs)

    try:
        tekst = draai(vast, loop=b.loop, schrijf=writer)
    except WetsanalyseApiFout:
        logger.warning("leesronde: vastleggen mislukt", extra={"categorie": "technisch"})
        tekst = LEESRONDE_STORING
    writer({"type": "token", "content": tekst})
    subagenten = [a.als_dict() for a, _ in paren]
    if aanbod := sub.open_aanbod(subagenten):
        # Een kind dat op zijn grens stopte met iets open: het aanbod "Zal ik verder lezen?" onder de tekst, zoals
        # `finalize_node` het na een bundel zet (meting leesronde 8 dec 2026: het viel hier weg).
        writer({"type": "vraagkaart", "vraagkaart": sub.vraagkaart(aanbod["delegatie_id"], aanbod["vragen"], 1,
                                                                    aanbod=True)})
    return {"answer": tekst, "messages": [{"role": "assistant", "content": tekst}], "wachtende_rapporten": wacht,
            "subagenten": subagenten}


def route_na_vervolg(_b: Bouw, state: State) -> str:
    """Met een rapport schrijft de centrale agent de bundel; anders is de beurt klaar (een kaart of een vaste zin)."""
    return "agent" if state.get("rapporten") else "einde"
