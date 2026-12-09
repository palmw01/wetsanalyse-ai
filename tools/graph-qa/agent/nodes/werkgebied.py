"""De werkgebied-worker: Lex stelt met de analist een werkgebied samen (activiteit 1).

Eén beurt is één stap van de intake (`agent/werkgebied_intake.py`): de klik op een kaartje verwerken,
het volgende kaartje voorbereiden – voorstellen uit de graaf en, waar het helpt, een modelaanroep,
altijd met het hele dossier, en opnieuw zodra dat veranderde – en het uitsturen als `vraagkaart`-event naast een korte zin. Bij *Aanmaken* stuurt de
node alleen een `werkgebied_aanmaken`-event: het schrijven doet de beurt-driver, aan het eind van de
beurt, zoals bij een annotatie.

**Aanvullen** (`State.intake_modus == "aanvullen"`, door de supervisor gezet): het werkgebied van het
gesprek komt bij de api vandaan, de velden uit de vraag (`dossiervelden_in`) of anders de lege, en daarna
dezelfde kaartjes. Bij *Opslaan* stuurt de node een `werkgebied_wijzigen`-event; ook dat schrijft de
beurt-driver. Een praktijkvoorbeeld verzint Lex niet: die stap heeft geen voorstel en geen modelaanroep.

Geen verify/finalize: er wordt niets over wetgeving beweerd, alleen gevraagd en voorgesteld.
"""
from __future__ import annotations

import logging
from typing import Any

from langgraph.config import get_stream_writer

from .. import scenario_opzet as so
from .. import werkgebied_intake as wi
from ..narratie import _stap
from ..state import State
from .context import met_api, zeg

logger = logging.getLogger("graph_qa.werkgebied")

_ZIN = {
    "naam": "Laten we het werkgebied samen bepalen; ik stel je een paar korte vragen.",
    "aanleiding": "Eerst waarom we analyseren: de aanleiding.",
    "context": "En de situatie eromheen.",
    "doel": "Wat moet de analyse opleveren?",
    "typologie": "En wat voor soort project het is.",
    "activiteiten": "Dan de activiteiten van de methode; het advies bij de aanleiding staat aangevinkt.",
    "analysevraag": "Dan de vraag die het werkgebied moet beantwoorden.",
    "praktijkvoorbeeld": "Een voorbeeld uit de praktijk helpt om scherp te krijgen wat erbij hoort.",
    "scenario": "Uit het praktijkvoorbeeld maak ik een eerste opzet van het juridisch scenario.",
    "deelvragen": "Nu maken we de analysevraag concreet.",
    "buiten": "Is er iets dat je bewust buiten het werkgebied laat?",
    "regelingen": "Dan het zoekbereik: in welke wet- en regelgeving zoeken we?",
    "gebeurtenis": "En de gebeurtenis zoals de wet haar noemt: daarvandaan zoeken we de bronnen.",
    "samenvatting": "Dit is het werkgebied zoals we het hebben samengesteld.",
}


# Bij het aanvullen: dezelfde zinnen, behalve waar het samenstellen een begin of een einde aankondigt.
_ZIN_AANVULLEN = {
    "naam": "Eerst de naam.",
    "thema": "Dan het thema. Ik leid het af uit de rechtsgebieden van de bronnen.",
    "scenario": "Dan het juridisch scenario: ik maak een opzet uit het praktijkvoorbeeld.",
    "regelingen": "Dan het zoekbereik: in welke wet- en regelgeving zoeken we?",
    "gebeurtenis": "Dan de gebeurtenis zoals de wet haar noemt.",
    "samenvatting": "Dit verandert er in het dossier.",
}


def _zin(intake: dict[str, Any]) -> str:
    if wi.is_aanvullen(intake):
        return _ZIN_AANVULLEN.get(intake["stap"]) or _ZIN[intake["stap"]]
    return _ZIN[intake["stap"]]


def _model(b, intake: dict[str, Any], writer) -> dict[str, Any]:
    """De voorstellen van het model bij het dossier zoals het nu is: één aanroep per stand van het
    dossier, gedeeld door de stappen die hem nodig hebben."""
    h = wi.dossier_hash(intake)
    if intake.get("model_hash") == h:
        return intake
    _stap(writer, "Lex", "stelt voorstellen op bij wat er ligt")
    return {**intake, "model": wi.stel_voor(b.llm, b.model_router, intake), "model_hash": h}


def _met(intake: dict[str, Any], sleutel: str, stap: str, waarde: Any) -> dict[str, Any]:
    return {**intake, sleutel: {**(intake.get(sleutel) or {}), stap: waarde}}


def _deelvragen(b, intake: dict[str, Any], writer) -> dict[str, Any]:
    """Voorstellen voor deelvragen uit het hele dossier (`agent/deelvragen.py`, op het sterke model). Wat
    de analist al koos van Lex blijft kiesbaar; zijn eigen deelvragen staan in het tekstveld. Met een scenario krijgt het
    model zijn stappen, en geeft het per deelvraag de stappen waaraan ze hangt (`scenario_opzet.deelvragen_bij_stappen`)."""
    from .. import deelvragen as dv

    a = intake.get("antwoorden") or {}
    stappen = (a.get("scenario") or {}).get("stappen") or []
    vragen: list[str] = []
    bij: dict[str, list[int]] = {}
    if not (a.get("analysevraag") or "").strip():
        intake = _met(intake, "meldingen", "deelvragen",
                      "Zonder analysevraag stel ik geen deelvragen voor; je kunt ze wel zelf toevoegen.")
    else:
        _stap(writer, "Lex", "stelt deelvragen voor bij de analysevraag" + (" en de stappen van het scenario" if stappen else ""))
        try:
            if stappen:
                lijst = so.deelvragen_bij_stappen(b.llm, b.model, wi.als_werkgebied(intake), stappen, {})
                vragen = [d["vraag"] for d in lijst]
                bij = {wi.normaliseer(d["vraag"]): d["stappen"] for d in lijst if d["stappen"]}
            else:
                vragen = dv.vraag_model(b.llm, b.model, wi.als_werkgebied(intake), {})
        except Exception:  # noqa: BLE001 – een voorstel is een gemak, geen voorwaarde
            logger.warning("intake: geen deelvragen van het model", exc_info=True)
            intake = _met(intake, "meldingen", "deelvragen",
                          "Ik kon nu geen deelvragen voorstellen; voeg ze zelf toe of sla deze stap over.")
    # Wat de analist al koos houdt zijn stappen; een nieuw voorstel krijgt de zijne.
    intake = {**intake, "deelvraag_stappen": {**(intake.get("deelvraag_stappen") or {}), **bij}}
    opties = [{**o, "omschrijving": _bij_stappen(o["waarde"], bij)} for o in wi.tekst_opties(vragen, "voorstel van Lex")]
    nieuw = {wi.normaliseer(v) for v in vragen}
    eerder = [d["vraag"] for d in a.get("deelvragen") or []
              if d["herkomst"] == "lex" and wi.normaliseer(d["vraag"]) not in nieuw]
    return _met(intake, "voorstellen", "deelvragen", wi.tekst_opties(eerder, "eerder gekozen") + opties)


def _bij_stappen(vraag: str, bij: dict[str, list[int]]) -> str:
    """"voorstel van Lex · bij stap 1 en 3" – de omschrijving van een deelvraag bij de stappen van het scenario."""
    nrs = [str(i + 1) for i in bij.get(wi.normaliseer(vraag)) or []]
    if not nrs:
        return "voorstel van Lex"
    return f"voorstel van Lex · bij stap {nrs[0] if len(nrs) == 1 else ', '.join(nrs[:-1]) + ' en ' + nrs[-1]}"


#: Wat de opzet van het scenario niet raakt: het scenario zelf en wat erna komt. Terugbladeren daarheen kost geen aanroep.
_NA_SCENARIO = ("scenario", "deelvragen", "buiten", "regelingen", "regelingen_onbekend", "gebeurtenis", "thema")


def _scenario(b, intake: dict[str, Any], writer) -> dict[str, Any]:
    """De opzet van het juridisch scenario uit het praktijkvoorbeeld (`scenario_opzet.stel_op`, G10c). Zonder
    praktijkvoorbeeld geen opzet: een voorbeeld verzint Lex niet. Wat de code uit de opzet haalde, staat in de vragen."""
    doel = intake.get("scenario_doel") or {}
    a = intake.get("antwoorden") or {}
    if doel.get("soort") == "variant":
        voorbeeld = (doel.get("voorbeeld") or {}).get("tekst", "")
    else:
        # Het eerste voorbeeld: het antwoord van deze intake gaat voor wat er stond.
        voorbeeld = a.get("praktijkvoorbeeld") or (doel.get("voorbeeld") or {}).get("tekst", "")
    if not (voorbeeld or "").strip():
        return _met({**intake, "scenario_opzet": {}}, "meldingen", "scenario",
                    "Zonder praktijkvoorbeeld stel ik geen scenario op; ga terug en beschrijf een voorbeeld, of stel de "
                    "stappen zelf op.")
    _stap(writer, "Lex", "zet het praktijkvoorbeeld om in een opzet van het juridisch scenario")
    try:
        opzet = so.stel_op(b.llm, b.model, wi.dossier(intake), voorbeeld,
                           happy=doel.get("happy_stappen") if doel.get("soort") == "variant" else None)
    except Exception:  # noqa: BLE001 – een opzet is een gemak: de analist kan de stappen zelf opstellen
        logger.warning("intake: geen opzet van het scenario", exc_info=True)
        opzet = {"stappen": [], "vragen": [], "geweigerd": "storing"}
    melding = ""
    if opzet.get("geweigerd"):
        melding = ("Ik kon uit het voorbeeld geen bruikbare opzet maken; stel de stappen zelf op, of sla deze vraag "
                   "over.")
    elif opzet.get("geschrapt"):
        n = opzet["geschrapt"]
        melding = (f"Ik liet {n} {'gegeven' if n == 1 else 'gegevens'} weg die niet in het praktijkvoorbeeld "
                   f"{'staat' if n == 1 else 'staan'}; zie de vragen.")
    return _met({**intake, "scenario_opzet": opzet}, "meldingen", "scenario", melding)


def _regelingen(b, intake: dict[str, Any], zoek: str, writer, *, per_deelvraag: bool) -> dict[str, Any]:
    """Regelingen uit de graaf, gezocht met wat er ligt: het onderwerp, de deelvragen, de regelingen die
    het dossier bij naam noemt, en zonder wat buiten het werkgebied valt."""
    from ..zoektermen import onderwerp_van_deelvraag
    from ..zoektermen import onderwerp_van, uitsluitstammen

    a = intake.get("antwoorden") or {}
    wg = wi.als_werkgebied(intake)
    # Waar een regeling bij naam genoemd kan zijn – niet in wat erbuiten valt.
    genoemd_in = " ".join([intake.get("eerste_zin", ""), *(wg[k] for k in ("naam", "aanleiding", "context", "doel",
                                                                        "analysevraag", "praktijkvoorbeeld")),
                           *(d["vraag"] for d in wg["deelvragen"])])
    deelvragen = [(d["vraag"], o) for d in wg["deelvragen"] if (o := onderwerp_van_deelvraag(d["vraag"]))] \
        if per_deelvraag else []
    _stap(writer, "Lex", f"zoekt regelingen bij: {zoek[:80]}" + (
        f" en {len(deelvragen)} {'deelvraag' if len(deelvragen) == 1 else 'deelvragen'}" if deelvragen else "")
          if zoek or deelvragen else "zoekt de genoemde regelingen")
    try:
        opties, voorop, weg = wi.regeling_opties(b.graph, zoek, genoemd_in=genoemd_in, deelvragen=deelvragen,
                                                 buiten=uitsluitstammen(a.get("buiten", ""), onderwerp_van(wg, wg["deelvragen"])))
    except Exception:  # noqa: BLE001 – geen graaf: dan alleen eigen tekst en "weet ik niet"
        logger.warning("intake: regelingen niet opgehaald", exc_info=True)
        opties, voorop, weg = [], [], []
    # Wat de analist al koos, blijft te kiezen: een nieuwe zoekronde vervangt het niet stil.
    gevonden = {o["waarde"] for o in opties}
    opties = [{"label": r["label"], "waarde": r["bwb_id"], "bron": {"bwb_id": r["bwb_id"]}, "omschrijving": "eerder gekozen"}
              for r in a.get("regelingen") or [] if r["bwb_id"] not in gevonden] + opties
    melding = "" if opties else (
        f"Ik vond geen regeling bij ‘{zoek}’." if zoek else "Ik kon nog geen regeling voorstellen.")
    if weg:
        melding = (f"{melding} Ik liet {len(weg)} {'deel' if len(weg) == 1 else 'delen'} weg die raken aan wat buiten "
                   f"het werkgebied valt ({', '.join(weg[:3])}{' …' if len(weg) > 3 else ''}).").strip()
    intake = _met(intake, "meldingen", "regelingen", melding)
    return _met(_met(intake, "voorstellen", "regelingen", opties), "vooringevuld", "regelingen", voorop)


def _gebeurtenis(b, intake: dict[str, Any], writer) -> dict[str, Any]:
    """Het kaartje van de gebeurtenis: dezelfde opbouw als de bronselectie (`bronselectie.gebeurtenis_opties`), met de
    voorstellen uit de koppen van de gekozen regelingen (`zoekvragen.gebeurtenis_opties`, zonder model)."""
    from ..bronselectie import gebeurtenis_opties as kaartopties
    from ..zoekvragen import gebeurtenis_opties

    a = intake.get("antwoorden") or {}
    regelingen = [r["bwb_id"] for r in a.get("regelingen") or [] if r.get("bwb_id")]
    opties: list[dict[str, Any]] = []
    if regelingen and b.graph is not None:
        _stap(writer, "Lex", "zoekt de gebeurtenis in de koppen van de regelingen")
        try:
            opties = gebeurtenis_opties(b.graph, regelingen=regelingen, dossier=wi.als_werkgebied(intake))
        except Exception:  # noqa: BLE001 – zonder voorstel kan de analist de term zelf typen
            logger.warning("intake: geen gebeurtenis voorgesteld", exc_info=True)
    lijst, voor = kaartopties(opties, a.get("gebeurtenis", ""))
    melding = "" if lijst else ("Zonder regeling kan ik geen gebeurtenis voorstellen; typ de term van de wet, of sla over."
                                if not regelingen else "Ik vond geen gebeurtenis in de koppen; typ de term van de wet, of sla over.")
    return _met(_met(_met(intake, "voorstellen", "gebeurtenis", lijst), "vooringevuld", "gebeurtenis", voor),
                "meldingen", "gebeurtenis", melding)


def _thema(b, intake: dict[str, Any], writer, user_id: str) -> dict[str, Any]:
    """Het kaartje van het thema (spoor I7): de voorstellen van de api (zonder model, uit de rechtsgebieden van de
    bronnen), plus het huidige thema; het eerste voorstel staat aangevinkt als er nog geen thema is."""
    from ..agents.uitvoering import draai

    async def haal(_stuur):
        async with met_api(b, user_id) as api:
            return await api.haal_thema_voorstel(intake["werkgebied_id"])

    try:
        voorstel = draai(haal, loop=b.loop, schrijf=writer) if b.settings.legt_zelf_vast else {}
    except Exception:  # noqa: BLE001 – zonder voorstel blijft het huidige thema te kiezen
        logger.warning("aanvullen: thema-voorstel niet opgehaald", extra={"categorie": "technisch"}, exc_info=True)
        voorstel = {}
    gebieden = ", ".join(voorstel.get("rechtsgebieden") or [])
    opties = [{"label": t["label"], "waarde": t["thema"], "bron": {},
               "omschrijving": f"voorstel van Lex, uit {gebieden}" if gebieden else "voorstel van Lex"}
              for t in voorstel.get("voorstel") or []][:3]
    huidig = ((intake.get("antwoorden") or {}).get("thema") or {})
    if huidig.get("uri") and huidig["uri"] not in {o["waarde"] for o in opties}:
        opties.append({"label": huidig.get("label") or huidig["uri"], "waarde": huidig["uri"], "bron": {},
                       "omschrijving": "het huidige thema"})
    melding = "" if opties else "Ik vond geen thema in de rechtsgebieden van de bronnen; kies het in Gegevens bewerken."
    intake = _met(_met(intake, "voorstellen", "thema", opties), "meldingen", "thema", melding)
    if not huidig.get("uri") and opties:
        intake = _met(intake, "vooringevuld", "thema", [opties[0]["waarde"]])
    return intake


def _bereid_voor(b, intake: dict[str, Any], writer, user_id: str = "") -> dict[str, Any]:
    """Wat het kaartje van de huidige stap nodig heeft – opnieuw zodra het dossier veranderde, anders
    niet (terugbladeren zonder iets te wijzigen kost geen aanroep)."""
    stap, sleutel = intake["stap"], wi.kaartsleutel(intake)
    h = wi.dossier_hash(intake, zonder=_NA_SCENARIO) if stap == "scenario" else wi.dossier_hash(intake)
    if stap not in (*wi.STAPPEN, "thema") or (intake.get("voorbereid") or {}).get(sleutel) == h:
        return intake
    intake = _met(_met(intake, "voorbereid", sleutel, h), "meldingen", sleutel, "")
    a = intake.get("antwoorden") or {}
    # Een naam stelt Lex voor bij een startzin met inhoud, of bij het aanvullen: dan ligt er een dossier.
    if stap == "naam" and (wi.is_aanvullen(intake) or wi.inhoud(intake.get("eerste_zin", ""))):
        intake = _model(b, intake, writer)
        if (namen := intake["model"].get("naam")):
            intake = _met(_met(intake, "voorstellen", "naam", wi.tekst_opties(namen)), "vooringevuld", "naam", namen[:1])
    elif stap in ("aanleiding", "doel"):
        intake = _model(b, intake, writer)
        intake = _met(intake, "vooringevuld", stap, list(intake["model"].get(stap) or []))
    elif stap == "analysevraag":
        intake = _model(b, intake, writer)
        intake = _met(intake, "voorstellen", "analysevraag", wi.tekst_opties(intake["model"].get("analysevraag") or []))
    elif stap == "scenario":
        intake = _scenario(b, intake, writer)
    elif stap == "deelvragen":
        intake = _deelvragen(b, intake, writer)
    elif stap == "regelingen":
        intake = _model(b, intake, writer)
        intake = _regelingen(b, intake, intake["model"].get("onderwerp") or a.get("naam", ""), writer, per_deelvraag=True)
    elif stap == "gebeurtenis":
        intake = _gebeurtenis(b, intake, writer)
    elif stap == "thema" and wi.is_aanvullen(intake):
        intake = _thema(b, intake, writer, user_id)
    return intake


ZONDER_WERKGEBIED = ("Het dossier vul ik aan in een werkgebied. Open het gesprek vanuit het werkgebied (Vraag Lex "
                     "in de kop), dan vraag ik wat er ontbreekt.")
WERKGEBIED_WEG = "Dat werkgebied bestaat niet meer, dus er valt niets aan te vullen."


def _haal_werkgebied(b, state: State, writer) -> tuple[dict[str, Any] | None, str]:
    """Het werkgebied van het gesprek, vers bij de api; anders (None, wat Lex zegt)."""
    from ..agents.uitvoering import draai
    from ..wetsanalyse_api import WetsanalyseApiFout
    from .agent_taak import STORING, ZONDER_API

    wid = state.get("werkgebied_id", "")
    if not wid:
        return None, ZONDER_WERKGEBIED
    if not b.settings.legt_zelf_vast:
        return None, ZONDER_API

    async def haal(_stuur):
        async with met_api(b, state.get("user_id", "")) as api:
            return await api.haal_werkgebied(wid)

    try:
        return draai(haal, loop=b.loop, schrijf=writer), ""
    except WetsanalyseApiFout as fout:
        if fout.status == 404:
            return None, WERKGEBIED_WEG
        logger.warning("aanvullen: werkgebied niet opgehaald", extra={"categorie": "technisch",
                                                                      "http_status": fout.status})
    except Exception:  # noqa: BLE001 – een storing is een zin in het gesprek
        logger.warning("aanvullen: werkgebied niet opgehaald", extra={"categorie": "technisch"}, exc_info=True)
    return None, STORING


def _haal_scenarios(b, state: State, writer) -> list[dict[str, Any]] | None:
    """De scenario's van het werkgebied van het gesprek (G10c); `None` bij een storing of zonder api."""
    from ..agents.uitvoering import draai

    if not b.settings.legt_zelf_vast:
        return None

    async def haal(_stuur):
        async with met_api(b, state.get("user_id", "")) as api:
            return await api.lijst_scenarios(state.get("werkgebied_id", ""))

    try:
        return draai(haal, loop=b.loop, schrijf=writer)
    except Exception:  # noqa: BLE001 – zonder scenario's vraagt Lex de stap niet uit zichzelf
        logger.warning("aanvullen: scenario's niet opgehaald", extra={"categorie": "technisch"}, exc_info=True)
        return None


def _wat_er_staat(werkgebied: dict[str, Any]) -> str:
    """"Naam: Box 3; Analysevraag: Wie …?" – wat het dossier al heeft, kort."""
    delen = []
    for stap, veld in wi.DOSSIERVELD.items():
        waarde = " ".join(str(werkgebied.get(veld) or "").split())
        if waarde:
            delen.append(f"{wi.VELD_LABEL[stap]}: {waarde[:80]}{'…' if len(waarde) > 80 else ''}")
    return "; ".join(delen)


def _begin_aanvullen(b, state: State, writer) -> tuple[dict[str, Any] | None, str]:
    """De aanvul-intake op het werkgebied van het gesprek, met de zin waarmee Lex begint; of (None, wat Lex
    zegt) als er niets te vragen is."""
    vraag = state.get("question", "")
    werkgebied, melding = _haal_werkgebied(b, state, writer)
    if werkgebied is None:
        return None, melding
    genoemd = wi.dossiervelden_in(vraag)
    scenarios = _haal_scenarios(b, state, writer)
    if "scenario" in genoemd and scenarios is None:
        from .agent_taak import STORING
        return None, STORING
    velden = genoemd or wi.lege_velden(werkgebied, scenarios)
    if not velden:
        return None, (f"In het dossier van *{werkgebied.get('naam', '')}* staat alles al ingevuld – {_wat_er_staat(werkgebied)}. "
                      "Wil je iets wijzigen, noem dan het veld, bijvoorbeeld ‘pas de analysevraag aan’.")
    _stap(writer, "Lex", f"vult het dossier aan: {', '.join(wi.VELD_LABEL[s].lower() for s in velden)}")
    intake = wi.aanvul_intake(werkgebied, velden, vraag, scenarios)
    if genoemd:
        return intake, "Laten we het dossier aanvullen."
    namen = [wi.VELD_LABEL[s].lower() for s in velden]
    lijst = namen[0] if len(namen) == 1 else ", ".join(namen[:-1]) + " en " + namen[-1]
    return intake, f"Laten we het dossier aanvullen. Er ontbreekt nog: {lijst}."


def _toon(writer, intake: dict[str, Any], tekst: str) -> dict[str, Any]:
    """De zin van Lex en het kaartje van de huidige stap."""
    kaart = wi.kaart(intake)
    writer({"type": "token", "content": tekst})
    writer({"type": "vraagkaart", "vraagkaart": kaart})
    return {"intake": intake, "answer": tekst,
            "messages": [{"role": "assistant", "content": f"{tekst}\n\n[Vraag: {kaart['vraag']}]".strip()}]}


def _opslaan(b, state: State, writer, intake: dict[str, Any]) -> dict[str, Any]:
    """*Opslaan* bij het aanvullen: het wijzigverzoek voor de beurt-driver, of de reden waarom er nog niets is opgeslagen.

    Eerst de stand van nu: veranderde het werkgebied terwijl de analist aanvulde, dan legt Lex zijn antwoorden naast de
    nieuwe stand in plaats van een wijziging op een oude stand te sturen. Zo is ook een tweede klik na een geslaagde
    opslag geen dubbele wijziging."""
    werkgebied, melding = _haal_werkgebied(b, {**state, "werkgebied_id": intake.get("werkgebied_id", "")}, writer)
    if werkgebied is None and melding == WERKGEBIED_WEG:
        return zeg(writer, melding, intake=intake)
    if werkgebied is None:
        # Een storing: het kaartje blijft, opnieuw klikken mag.
        return _toon(writer, {**intake, "stap": "samenvatting"}, f"{melding} Er is nog niets opgeslagen.")
    if int(werkgebied.get("revisie") or 0) != int(intake.get("revisie") or 0):
        intake = wi.op_nieuwe_stand(intake, werkgebied)
        return _toon(writer, intake, "Het werkgebied is intussen gewijzigd; er is nog niets opgeslagen. "
                     + ("Hieronder je antwoorden naast de stand van nu." if wi.wijzigingen(intake)
                        else "Het staat al zoals je het wilde."))
    _stap(writer, "Lex", "past het dossier van het werkgebied aan")
    writer({"type": "werkgebied_wijzigen", **wi.wijzigverzoek(intake)})
    # De tekst schrijft de beurt-driver, die weet wat de api ervan maakte.
    return {"intake": intake, "answer": "",
            "messages": [{"role": "assistant", "content": "Het dossier van het werkgebied aangepast."}]}


def _al_klaar(writer, intake: dict[str, Any], aanvullen: bool) -> dict[str, Any]:
    """Een kaartje van een aanvulling of samenstelling die al klaar is (afgerond of afgebroken)."""
    if aanvullen:
        return zeg(writer, "Dit aanvullen is al afgerond." if not intake.get("afgebroken") else
                   "Dit aanvullen is afgebroken. Vraag me opnieuw het dossier aan te vullen.", intake=intake)
    tekst = ("Deze samenstelling is al afgerond." if not intake.get("afgebroken") else
             "Deze samenstelling is afgebroken. Vraag me opnieuw een werkgebied samen te stellen.")
    writer({"type": "token", "content": tekst})
    return {"intake": intake, "answer": tekst, "messages": [{"role": "assistant", "content": tekst}]}


def werkgebied_intake_node(b, state: State) -> dict[str, Any]:
    writer = get_stream_writer()
    vraag = state.get("question", "")
    actie = dict(state.get("intake_actie") or {})
    intake = dict(state.get("intake") or {})
    zinnen: list[str] = []

    if not actie and state.get("intake_modus") == "aanvullen":
        nieuw, zin = _begin_aanvullen(b, state, writer)
        if nieuw is None:
            return zeg(writer, zin)
        intake = nieuw
        zinnen.append(zin)
        uitkomst = "begin"
    elif not actie and (wi.is_werkgebiedvraag(vraag) or not wi.is_open(intake)):
        intake = wi.nieuwe_intake(vraag)
        # Geen eigen regel: de route zei al "stelt met je een werkgebied samen" (E2E 16 nov 2026, D-11).
        if wi.is_wetsanalysevraag(vraag):
            zinnen.append(wi.UITLEG)
        uitkomst = "verder"
    else:
        if not actie:
            # De supervisor herkende een getypt antwoord op het open kaartje.
            actie = {"intake_id": intake.get("id"), "stap": intake.get("stap"),
                     "actie": "antwoord", "tekst": vraag}
        if not intake.get("id") or actie.get("intake_id") != intake.get("id"):
            tekst = ("Dit kaartje hoort bij een samenstelling die niet meer loopt. Vraag me opnieuw een "
                     "werkgebied samen te stellen om te beginnen.")
            writer({"type": "token", "content": tekst})
            return {"answer": tekst, "messages": [{"role": "assistant", "content": tekst}]}
        intake, uitkomst = wi.verwerk(intake, actie)

    aanvullen = wi.is_aanvullen(intake)
    if uitkomst == "afgebroken":
        return zeg(writer, "Ik stop met aanvullen; er is niets gewijzigd." if aanvullen
                    else "Ik stop met samenstellen; er is geen werkgebied aangemaakt.", intake=intake)
    if uitkomst == "opslaan":
        return _opslaan(b, state, writer, intake)
    if uitkomst == "aanmaken":
        _stap(writer, "Lex", "maakt het werkgebied aan")
        writer({"type": "werkgebied_aanmaken", **wi.aanmaakverzoek(intake)})
        # De tekst schrijft de beurt-driver, die weet wat de api ervan maakte.
        return {"intake": intake, "answer": "",
                "messages": [{"role": "assistant",
                              "content": f"Werkgebied ‘{intake['antwoorden'].get('naam', '')}’ aangemaakt."}]}
    if uitkomst == "verouderd" and intake.get("stap") == "klaar":
        return _al_klaar(writer, intake, aanvullen)
    return _volgende_kaart(b, state, writer, intake, uitkomst, zinnen)


def _volgende_kaart(b, state: State, writer, intake: dict[str, Any], uitkomst: str, zinnen: list[str]) -> dict[str, Any]:
    """Het kaartje van de volgende stap van de intake, met de zinnen van Lex erboven."""
    if uitkomst == "verouderd":
        zinnen.append("Dat kaartje is al beantwoord. Hier waren we gebleven:")
    elif uitkomst == "naam_nodig":
        zinnen.append("Een werkgebied heeft een naam nodig; die kan ik niet overslaan.")
    elif uitkomst == "reden_nodig":
        zinnen.append("Je wijkt af van het advies. Zeg in het tekstveld waarom; die reden komt bij elke afwijking te staan.")
    elif uitkomst == "scenario_leeg":
        zinnen.append("Een scenario heeft minstens één stap met een gebeurtenis. Wil je geen scenario, kies dan Sla over.")
    elif uitkomst == "zoek":
        intake = _regelingen(b, intake, intake.get("zoekterm", ""), writer, per_deelvraag=False)
        zinnen.append(f"Dit vond ik bij ‘{intake.get('zoekterm', '')}’." if intake["voorstellen"]["regelingen"]
                      else "Probeer een andere naam of een ander onderwerp, of kies ‘Weet ik (nog) niet’.")

    if uitkomst != "zoek":
        intake = _bereid_voor(b, intake, writer, state.get("user_id", ""))
        if uitkomst in ("verder", "begin"):
            zinnen.append(_zin(intake))
    return _toon(writer, intake, " ".join(zinnen))
