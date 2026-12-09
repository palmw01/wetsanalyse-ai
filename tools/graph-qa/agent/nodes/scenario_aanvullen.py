"""De node `scenario_aanvullen`: Lex vult het juridisch scenario aan uit de analyse (fase 5c, `agent/scenario_aanvullen.py`).

Zonder model leest de code het scenario en het stapvoorstel van 5b en zet het scenario als artefact naast het gesprek: daar
neemt de jurist over wat de analyse zegt. Alleen bij de eerste stap met een gat (`sa.open_gat`) kiest de code de kandidaten uit
de markeringen van de stapbronnen (`sa.kandidaten`, gerangschikt). Precies één sterke: de code zet hem op de kaart. Meer:
één strikte modelstap kiest uit die lijst. Geen: de code stelt de vraag zelf. Alleen de lijst telt (`sa.toets`).

Een klik op die kaart (`intake_id` `sc-<scenario>-t<totaal>`) gaat zonder model terug hierheen: een gekozen markering wordt
opnieuw getoetst en het antwoord een concept in een nieuwe revisie van het scenario (`sa.inhoud_met_antwoord`), nooit een
relatie in de annotatielaag. Daarna de volgende stap met een gat.
"""
from __future__ import annotations

import logging
from typing import Any

from langgraph.config import get_stream_writer

from .. import scenario_aanvullen as sa
from ..agents.uitvoering import draai
from ..narratie import _stap
from ..state import State
from ..werkgebied_context import context_tekst
from ..wetsanalyse_api import WetsanalyseApiFout
from .agent_taak import STORING, ZONDER_API
from .context import met_api, zeg

logger = logging.getLogger(__name__)


def _klik(state: State) -> dict[str, Any]:
    actie = state.get("intake_actie") or {}
    return actie if str(actie.get("intake_id", "")).startswith(sa.INTAKE_PREFIX) else {}


def _scenario_stap(scenario: dict[str, Any], stap_id: str) -> dict[str, Any]:
    return next((s for s in (scenario.get("inhoud") or {}).get("stappen") or [] if s.get("id") == stap_id), {})


def _stapbronnen(werkgebied: dict[str, Any], stap: dict[str, Any]) -> list[tuple[str, str, str]]:
    """De bepalingen (bron_iri, label, herkomst) van een stap: eerst zijn eigen bronselecties (`sa.STAP_BRON`), dan die
    van de deelvragen die eraan hangen (`sa.DEELVRAAG_BRON`). Zonder bronnen is er niets om uit te kiezen."""
    selecties = {s.get("id"): s for s in werkgebied.get("bronnen") or []}
    eigen = [b.get("id") for b in stap.get("bronnen") or [] if b.get("soort") == "bronselectie"]
    stap_id = stap.get("id")
    via = [i for d in werkgebied.get("deelvragen") or [] if stap_id in (d.get("stappen") or [])
           for i in d.get("bronnen") or []]
    uit: dict[str, tuple[str, str]] = {}
    for herkomst, ids in ((sa.STAP_BRON, eigen), (sa.DEELVRAAG_BRON, via)):
        for i in ids:
            if (s := selecties.get(i)) and s.get("bron_iri"):
                uit.setdefault(str(s["bron_iri"]), (str(s.get("label") or s["bron_iri"]), herkomst))
    return [(iri, label, herkomst) for iri, (label, herkomst) in uit.items()]


async def _aanbod(api, werkgebied: dict[str, Any], stap: dict[str, Any]) -> list[dict[str, Any]]:
    """De gerangschikte kandidaten van de stap (`sa.kandidaten`): de code kiest ze, niet het model."""
    weergaven = []
    for iri, label, herkomst in _stapbronnen(werkgebied, stap):
        try:
            weergaven.append({**await api.haal_weergave(iri, "lijst"), "label": label, "bron_iri": iri,
                              "herkomst": herkomst})
        except WetsanalyseApiFout:
            logger.info("scenario aanvullen: weergave niet gelezen", extra={"categorie": "functioneel"})
    rechtsfeit = str((stap.get("rechtsfeit") or {}).get("markering_id") or "")
    return sa.kandidaten(weergaven, (rechtsfeit,) if rechtsfeit else ())


def _antwoord_tekst(actie: dict[str, Any]) -> str:
    delen = [actie.get("tekst") or "", *(actie.get("teksten") or [])]
    return "; ".join(d for x in delen if (d := " ".join(str(x).split())))


def _aangewezen(state: State) -> str:
    """*Vraag Lex* op één scenario: het onderwerp wijst het aan (anders kiest de code het happy scenario)."""
    onderwerp = state.get("onderwerp") or {}
    return str(onderwerp.get("id") or "") if onderwerp.get("soort") == "scenario" else ""


async def _verwerk(api, state: State, wid: str) -> dict[str, Any]:
    actie = _klik(state)
    scenarios = await api.lijst_scenarios(wid)
    scenario_id, start_totaal = sa.lees_intake(str(actie.get("intake_id", ""))) if actie else ("", 0)
    scenario = sa.kies_scenario(scenarios, state.get("question", ""), scenario_id=scenario_id or _aangewezen(state))
    if not scenario:
        return {"zin": sa.GEEN_SCENARIO}
    if actie.get("actie") == "afbreken":
        return {"zin": sa.GESTOPT, "scenario": scenario}
    werkgebied = await api.haal_werkgebied(wid)
    zin, na, opnieuw = "", "", ""
    if actie:
        na = str(actie.get("deelvraag_id") or "")
        keuze = next(iter(actie.get("keuzes") or []), "")
        tekst = _antwoord_tekst(actie)
        antwoord = actie.get("actie") == "antwoord" and bool(keuze or tekst)
        if antwoord and not na:
            # Een antwoord zonder stap: alleen af te leiden als er precies één stap openstaat. Anders raadt de code niet
            # en zegt ze dat er niets is opgeslagen (nameting 4: "opgeslagen" terwijl er niets geschreven was).
            na = sa.stap_van_antwoord(await api.scenario_voorstel(wid, scenario["id"]))
            if not na:
                zin, antwoord = sa.STAP_ONBEKEND, False
        elif antwoord and not _scenario_stap(scenario, na):
            zin, antwoord = sa.NIET_OPGESLAGEN, False
        if antwoord and keuze:
            aanbod = await _aanbod(api, werkgebied, _scenario_stap(scenario, na))
            if (k := next((x for x in aanbod if x["id"] == keuze), None)) is None:
                zin, opnieuw, keuze = sa.NIET_TOEGEPAST, na, ""
            else:
                tekst = tekst or k["tekst"]
        if antwoord and tekst and not opnieuw:
            revisie = int(scenario.get("revisie") or 0)
            try:
                nieuw = await api.wijzig_scenario(
                    wid, scenario["id"], revisie,
                    sa.inhoud_met_antwoord(scenario.get("inhoud") or {}, na, tekst=tekst, markering_id=keuze))
            except WetsanalyseApiFout as fout:
                if fout.status == 412:
                    return {"zin": sa.CONFLICT, "scenario": scenario}
                raise
            # Opgeslagen is pas opgeslagen als er een nieuwe revisie staat.
            if int((nieuw or {}).get("revisie") or 0) > revisie:
                scenario, zin = nieuw, sa.OPGESLAGEN
            else:
                zin, opnieuw = sa.NIET_OPGESLAGEN, na
        elif not opnieuw and not zin:
            zin = sa.OVERGESLAGEN
    voorstel = await api.scenario_voorstel(wid, scenario["id"])
    if opnieuw:
        gat = next((s for s in voorstel.get("stappen") or [] if s.get("stap_id") == opnieuw), None)
    else:
        gat = sa.open_gat(voorstel, na)
    aanbod = await _aanbod(api, werkgebied, _scenario_stap(scenario, gat["stap_id"])) if gat else []
    return {"zin": zin, "scenario": scenario, "voorstel": voorstel, "werkgebied": werkgebied, "gat": gat,
            "aanbod": aanbod, "klik": bool(actie), "start_totaal": start_totaal}


def _vervolg(uit: dict[str, Any]) -> str:
    if uit.get("gat"):
        return "Bij de volgende stap vraag ik je wat er juridisch ontstaat."
    if uit.get("klik"):
        return "Er staat geen stap meer open waar de analyse niets over zegt."
    return ""


def scenario_aanvullen_node(b, state: State) -> dict[str, Any]:
    writer = get_stream_writer()
    wid = state.get("werkgebied_id", "") or ""
    if not wid:
        return zeg(writer, sa.GEEN_WERKGEBIED)
    if not b.settings.legt_zelf_vast:
        return zeg(writer, ZONDER_API)

    async def stap(_stuur) -> dict[str, Any]:
        async with met_api(b, state.get("user_id", "")) as api:
            return await _verwerk(api, state, wid)

    try:
        uit = draai(stap, loop=b.loop, schrijf=writer)
    except Exception:  # noqa: BLE001 – een storing is een zin in het gesprek, de oorzaak staat in het log
        logger.exception("scenario aanvullen mislukt", extra={"categorie": "technisch"})
        return zeg(writer, STORING)

    scenario, gat, kaart = uit.get("scenario"), uit.get("gat"), None
    if gat:
        voorstel = uit["voorstel"]
        if sterk := sa.enige_sterke(uit["aanbod"]):
            _stap(writer, "Lex", f"vond bij stap {gat.get('nr')} één markering die past: {sterk['reden']}",
                  route="scenario_aanvullen")
            vraag = {"vraag": sa.vaste_vraag(gat), "kandidaten": [sterk]}
        elif uit["aanbod"]:
            _stap(writer, "Lex", f"zoekt bij stap {gat.get('nr')} de rechtsbetrekking die er ontstaat",
                  route="scenario_aanvullen")
            dossier = context_tekst(uit.get("werkgebied") or {}, bronnen=False, open_punten=False,
                                    afleidingsregels=False, scenarios=False)
            vraag = sa.stel_vraag(b.llm, b.model, gat, dossier, uit["aanbod"],
                                  rechtssubject=(scenario.get("inhoud") or {}).get("rechtssubject"))
        else:
            vraag = {"vraag": sa.vaste_vraag(gat), "kandidaten": []}
        nr, totaal = sa.teller(voorstel, gat, int(uit.get("start_totaal") or 0))
        kaart = sa.vraagkaart(scenario["id"], gat, vraag["vraag"], vraag["kandidaten"], nr=nr, totaal=totaal)
    if uit.get("klik"):
        zinnen = [uit.get("zin", ""), _vervolg(uit)]
    elif uit.get("voorstel"):
        zinnen = [sa.samenvatting(uit["voorstel"]), _vervolg(uit)]
    else:
        zinnen = [uit.get("zin", "")]
    tekst = " ".join(z for z in zinnen if z).strip()
    writer({"type": "token", "content": tekst})
    if kaart:
        writer({"type": "vraagkaart", "vraagkaart": kaart})
    if scenario:
        writer({"type": "artefact", "artefact": {"soort": "scenario", "titel": sa.naam_van(scenario),
                                                 "ref": {"werkgebied_id": wid, "scenario_id": scenario["id"]}}})
    inhoud = tekst + (f"\n\n[Vraag: {kaart['vraag']}]" if kaart else "")
    return {"answer": tekst, "messages": [{"role": "assistant", "content": inhoud.strip()}]}
