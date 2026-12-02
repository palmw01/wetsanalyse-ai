"""Lex denkt mee over de begripsvoorstellen (spoor D, fase C): het model op twijfelparen en kaarten.

Bovenop de laatste klare begrippenrun van het werkgebied (`begrippen_run.py`, levering 3a). De
model-laag zelf is zuiver (`begrippen_pipeline/verdieping.py`, `classificatie.py`, `kaart.py`); deze
module voert hem uit in batches, met de api als geheugen:

1. **Zonder `bevestigd`** noemt Lex wat er te doen is – twijfelpunten en begrippen zonder
   definitie –, de schatting en het budget, en de uitkomst draagt een `bevestiging`. Kost het
   model niets (geen twijfelpunten, elke definitie letterlijk), dan rekent hij meteen, zonder model.
2. **Met `bevestigd: n`** alleen als `n` de actuele werkvoorraad van de api is.
3. **Per batch**: stop- en budgetcontrole, het model in een thread, het verbruik geboekt op
   `<run>.v<n>`, en de batch naar de api (`PUT …/batches/{id}`), die de garanties opnieuw toetst.
   Een batch die al klaar is (dezelfde inhoudelijke id) slaat hij over: zo **hervat** een nieuwe run
   waar een vorige stopte, en geeft hij dezelfde uitkomst.
4. **Als alle batches klaar zijn**: hergroeperen, de kaarten, en de uitkomst naar de api
   (`PUT …/verdieping`). Een fout in één batch stopt de rest niet, maar dan blijft de verdieping
   open: Lex zegt hoeveel er klaar is, en een volgende run doet de rest.

De keten draait hier opnieuw op het bewaarde manifest (deterministisch); wijken de groepen of vragen af
van wat de api bewaarde – andere code sinds de voorstellen –, dan stopt hij met die melding.

Sinds F3c is dit de taak `meedenken` van de begrippen-agent (`verdieping_kern`, `agents/begrippen.py`):
de supervisor kiest hem, of een klik op de suggestie of de bevestigingsknop. Er is geen tekstpatroon meer.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any

from .agents import Context, Uitkomst, geweigerd
from .begrippen_beurt import begrippen_artefact
from .begrippen_pipeline import classificatie, kaart as kaart_mod, verdieping as vd
from .begrippen_pipeline.keten import analyseer
from .begrippen_pipeline.model import Aandacht, Kaart, ModelOordeel, Oordeel
from .begrippen_run import manifest_uit, onderzoek_uit, voorstel
from .verbruik import boek, budget_poort
from .wetsanalyse_api import WetsanalyseApiFout

logger = logging.getLogger("graph_qa.begrippen_verdieping")


def _getal(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _meervoud(n: int, een: str, meer: str) -> str:
    return f"{n} {een if n == 1 else meer}"


def werkvoorraad_id(wv: dict[str, Any], model: str) -> str:
    """De inhoud van de werkvoorraad die een bevestiging dekt (spoor M): de twijfelvragen en de groepen
    zonder definitie, de onderzoeksstand, het model en de promptversies. Bevestigt de analist een
    aantal, dan begint Lex alleen als ook dit gelijk is – anders zou een gelijk aantal een andere
    werkvoorraad (of een duurder model) kunnen starten."""
    run = wv.get("run") or {}
    delen = ["vraag", *sorted(wv.get("vragen") or []), "kaart", *sorted(wv.get("kaarten") or []),
             str(run.get("onderzoek_id") or ""), model, classificatie.promptversie(), kaart_mod.promptversie()]
    return "W" + vd._hash(*delen)[:16]


def voorstel_tekst(naam: str, wv: dict[str, Any], wid: str = "") -> tuple[str, dict[str, Any] | None]:
    """De tekst vóór de bevestiging, en de bevestiging zelf."""
    vragen, kaarten, n = len(wv.get("vragen") or []), len(wv.get("kaarten") or []), int(wv.get("aantal") or 0)
    delen = [x for x in (_meervoud(vragen, "twijfelpunt", "twijfelpunten") if vragen else "",
                         _meervoud(kaarten, "begrip zonder definitie", "begrippen zonder definitie") if kaarten else "") if x]
    zinnen = [f"In werkgebied *{naam}* kan ik meedenken over {' en '.join(delen)}."]
    if wv.get("batches"):
        zinnen.append(f"{_meervoud(len(wv['batches']), 'batch is', 'batches zijn')} al klaar; ik ga verder waar ik bleef.")
    schat, budget = wv.get("schatting"), wv.get("budget") or {}
    marge = f" (tot ~{_getal(schat['hoog'])}, gemeten over je laatste {schat['basis']} batches)" \
        if schat and schat.get("hoog", 0) > schat["totaal"] else ""
    zin = (f"Naar schatting kost dat ~{_getal(schat['totaal'])} tokens{marge}" if schat else
           "Een schatting kan ik nog niet geven: er is nog geen eerdere verdieping van jou om op te baseren")
    zin += f"; je hebt nog {_getal(int(budget.get('resterend') or 0))} tokens." if budget.get("actief") else "."
    zinnen.append(zin)
    zinnen.append("Ik beslis niets: bij een twijfelpunt geef ik advies, en een definitie die ik formuleer staat "
                  "geel, met de passages waarop ze rust. Bevestig om te starten.")
    return " ".join(zinnen), {"soort": "begrippen_verdiepen", "werkgebied_id": str(wv.get("werkgebied_id") or ""),
                              "aantal": n, "schatting": schat["totaal"] if schat else None,
                              **({"werkvoorraad_id": wid} if wid else {})}


def brondefinitie_eerst(graph: Any, selecties: list[dict[str, Any]], opdrachten: list[Any]) -> tuple[list[Any], dict[str, Any]]:
    """De groepen waarvoor de graaf een brondefinitie heeft, gaan niet naar het model (S2): 153.504 tokens leverden in
    de e2e-test één onbruikbare definitie op, terwijl de zoekactie zonder model er daarna drie vond. Die groepen houden
    hun kaart zonder definitie, met de vindplaats; overnemen doet de analist op de begripskaart. Alleen wat binnen het
    werkgebied of zijn regelingen valt, of via een verwijzing: een treffer elders is een homoniem tot het tegendeel
    blijkt. Hapert de graaf, dan gaat alles naar het model."""
    from .begrip_kaart import zoek_brondefinities

    rest, gevonden = [], {}
    for o in opdrachten:
        try:
            uit = zoek_brondefinities(graph, {"begrip": {"inhoud": {"naam": o.kaart.naam, "alternatieve_termen": list(o.kaart.alternatieve_termen)}},
                                              "selecties": selecties})
        except Exception:  # noqa: BLE001 – geen graaf is geen reden om niet mee te denken
            logger.warning("verdieping: brondefinitie niet opgehaald", exc_info=True)
            return list(opdrachten), {}
        beste = next((v for v in uit.voorstellen if v["definitie"]["vindplaats_soort"] != "elders"
                      and "DEFINITIE_VERWIJST_DOOR" not in v["aandachtspunten"]), None)
        if beste is None:
            rest.append(o)
            continue
        plek = beste["definitie"]["definitie_vindplaats"]
        gevonden[o.kaart.groep_id] = o.kaart.model_copy(
            update={"motivatie": f"De wet definieert dit in {plek}. Kies *Zoek de brondefinitie* op de begripskaart."})
    return rest, gevonden


def samenvatting(naam: str, her: vd.Hergroepering, kaarten: dict[str, Any], *, brondefinities: int = 0,
                 tokens: int = 0, geschat: int | None = None) -> str:
    """Uit de getallen, geen model."""
    tel = {o: sum(1 for x in her.oordelen if x.oordeel is o) for o in Oordeel}
    model_groepen = sum(1 for g in her.groepen if g.aandacht is Aandacht.GEEL)
    herkomst = {h: sum(1 for k in kaarten.values() if (k.herkomst.value if k.herkomst else "") == h)
                for h in ("letterlijk", "samengesteld", "geformuleerd")}
    zonder = sum(1 for k in kaarten.values() if not k.definitie)
    zinnen = [f"Klaar met meedenken in werkgebied *{naam}*."]
    if her.oordelen:
        zinnen.append(f"Van {_meervoud(len(her.oordelen), 'twijfelpunt', 'twijfelpunten')} lijken er volgens mij "
                      f"{tel[Oordeel.ZELFDE_BETEKENIS]} hetzelfde begrip; bij de rest staat mijn advies bij de vraag.")
    if kaarten:
        zinnen.append(f"Definities: {herkomst['letterlijk']} letterlijk uit de wet, {herkomst['samengesteld']} "
                      f"samengesteld uit de bron, {herkomst['geformuleerd']} door mij geformuleerd, {zonder} zonder.")
    if brondefinities:
        zinnen.append(f"Voor {_meervoud(brondefinities, 'begrip', 'begrippen')} staat de definitie in de wet; daar heb "
                      "ik geen model voor gebruikt. De vindplaats staat op de kaart.")
    if model_groepen:
        zinnen.append(f"{_meervoud(model_groepen, 'voorstel staat', 'voorstellen staan')} geel: beoordeel die eerst.")
    if tokens:
        zinnen.append(f"Dit kostte {_getal(tokens)} tokens" + (f" (geschat ~{_getal(geschat)})." if geschat else "."))
    return " ".join(zinnen) + " Open de voorstellen om ze te beoordelen."


def _groep_contract(g, manifest, uitkomst, model_links: set[str], onderzoek=None) -> dict[str, Any]:
    return {"id": g.id, "leden": list(g.leden), "aandacht": g.aandacht.value, "uitleg": list(g.uitleg),
            "conflicten": list(g.conflicten), "voorstel": voorstel(manifest, uitkomst, g.leden, onderzoek),
            "door": "model" if set(g.kandidaten) & model_links else "regel"}


class _Batches:
    """De batches van één verdieping: uit de api als ze klaar zijn, anders rekenen, boeken en bewaren."""

    def __init__(self, ctx: Context, werkgebied_id: str, api_run_id: str, wv: dict[str, Any], onderzoek: Any,
                 met_model: bool) -> None:
        self.ctx, self.werkgebied_id, self.api_run_id, self.onderzoek = ctx, werkgebied_id, api_run_id, onderzoek
        self.met_model = met_model
        self.model = ctx.settings.llm_model
        self.klaar = {b["id"]: b for b in wv.get("batches") or []}
        self.budget_toegestaan = ctx.budget_toegestaan
        if self.budget_toegestaan is None and ctx.settings.legt_zelf_vast and ctx.user_id:
            self.budget_toegestaan = budget_poort(ctx.settings, ctx.user_id)
        self.teller: dict[str, Any] = {"n": len(self.klaar), "fout": 0, "gestopt": "", "nieuw": 0, "tokens": 0}

    async def _mag_rekenen(self) -> bool:
        if not self.met_model or self.teller["gestopt"]:
            return False
        if self.ctx.gestopt():
            self.teller["gestopt"] = "gestopt"
            return False
        if self.budget_toegestaan is not None and not await self.budget_toegestaan():
            self.teller["gestopt"] = "budget_op"
            return False
        return True

    async def batch(self, soort: str, ids: list[str], versie: str, reken: Callable[[Any], Any],
                    bewaar: Callable[[Any], dict[str, Any]], lees: Callable[[dict], Any]) -> Any | None:
        """Eén batch: uit de api als hij klaar is, anders rekenen, boeken en bewaren. None = niet gedaan."""
        ctx, teller, model = self.ctx, self.teller, self.model
        bid = vd.batch_id(soort, ids, versie, model, self.onderzoek.id if self.onderzoek else "")
        if bid in self.klaar:
            return lees(self.klaar[bid]["resultaat"])
        if not await self._mag_rekenen():
            return None
        llm = (ctx.maak_llm or _anthropic)(ctx.settings)
        try:
            uit = await asyncio.to_thread(reken, llm)
        except Exception:  # noqa: BLE001 – een fout in één batch stopt de rest niet
            logger.exception("verdieping: batch faalde", extra={"categorie": "technisch", "run_id": ctx.run_id})
            teller["fout"] += 1
            await boek(ctx.api, llm, model, ctx.gesprek_id, f"{ctx.run_id}.v{teller['n']}")
            teller["n"] += 1
            return None
        tokens = await boek(ctx.api, llm, model, ctx.gesprek_id, f"{ctx.run_id}.v{teller['n']}")
        teller["n"] += 1
        teller["tokens"] += tokens
        await ctx.api.zet_begrippen_batch(self.werkgebied_id, self.api_run_id, bid,
                                          {"soort": soort, "ids": ids, "model": model, "promptversie": versie,
                                           "tokens": tokens, **bewaar(uit)})
        teller["nieuw"] += 1
        return uit


async def _werkvoorraad(ctx: Context, werkgebied_id: str) -> Uitkomst | tuple[str, list[Any], dict[str, Any]]:
    """(naam, selecties, werkvoorraad) van het werkgebied, of een weigering als het niet bestaat."""
    try:
        werkgebied = await ctx.api.haal_werkgebied(werkgebied_id)
        naam = str(werkgebied.get("naam") or "zonder naam")
        selecties = list(werkgebied.get("bronnen") or [])
        ctx.melding(f"Werkgebied {naam}: wat er te verdiepen is")
        wv = {"werkgebied_id": werkgebied_id, **await ctx.api.haal_verdieping(werkgebied_id)}
    except WetsanalyseApiFout as fout:
        if fout.status != 404:
            raise
        return geweigerd("meedenken", "Dit werkgebied bestaat niet (meer).")
    return naam, selecties, wv


def _om_bevestiging(naam: str, wv: dict[str, Any], wid: str, aantal: int, bevestigd: int | None) -> Uitkomst:
    """Het voorstel met een bevestiging; na een bevestiging van een andere werkvoorraad met de reden erbij."""
    tekst, bevestiging = voorstel_tekst(naam, wv, wid)
    if bevestigd is not None and bevestigd != aantal:
        tekst = f"De werkvoorraad veranderde: nu {aantal} in plaats van {bevestigd}. Ik ben niet begonnen. " + tekst
    elif bevestigd is not None:
        tekst = ("De werkvoorraad is even groot, maar niet meer dezelfde (andere voorstellen, onderzoek of model). "
                 "Ik ben niet begonnen. " + tekst)
    return Uitkomst(taak="meedenken", status="bevestiging", tekst=tekst, bevestiging=bevestiging,
                    meting={"aantal": aantal, "model": False})


def _keten_veranderd(uitkomst: Any, bewaard: dict[str, Any]) -> bool:
    """Geeft de begrippenketen nu andere groepen of vragen dan toen de voorstellen werden gemaakt?"""
    return sorted(g.id for g in uitkomst.groepen) != sorted(bewaard.get("groep_ids", [])) or \
        sorted(v.kandidaat_id for v in uitkomst.vragen) != sorted(v["kandidaat_id"] for v in bewaard.get("vragen", []))


async def _oordelen(ctx: Context, batches: _Batches, manifest: Any, uitkomst: Any) -> tuple[list[ModelOordeel], bool]:
    """De oordelen over de twijfelpunten, en of ze compleet zijn."""
    oordelen: list[ModelOordeel] = []
    compleet = True
    model = batches.model
    vbatches = classificatie.batches(vd.te_vergelijken(uitkomst))
    for i, b in enumerate(vbatches, 1):
        if batches.met_model:
            ctx.melding(f"Twijfelpunten {i}/{len(vbatches)}")
        def vergelijk(llm: Any, b: Any = b) -> Any:
            return classificatie.vergelijk(llm, model, manifest, b)

        uit = await batches.batch("vraag", [v.kandidaat_id for v in b], classificatie.promptversie(), vergelijk,
                                  lambda os_: {"oordelen": [o.model_dump(mode="json") for o in os_]},
                                  lambda r: [ModelOordeel(**o) for o in r["oordelen"]])
        if uit is not None:
            oordelen += uit
        elif batches.met_model:
            compleet = False
    return oordelen, compleet


async def _kaarten(ctx: Context, batches: _Batches, manifest: Any, uitkomst: Any, her: Any, onderzoek: Any,
                   selecties: list[Any]) -> tuple[dict[str, Any], dict[str, Any], bool]:
    """(de begripskaarten, de kaarten met een brondefinitie uit de wet, of alle kaarten er zijn)."""
    model = batches.model
    compleet = True
    kaarten, opdrachten = vd.kaartopdrachten(manifest, uitkomst, her.groepen, onderzoek)
    met_brondefinitie: dict[str, Any] = {}
    geel = {g.id: g.aandacht is Aandacht.GEEL for g in her.groepen}
    if ctx.graph is not None and opdrachten:
        ctx.melding(f"Eerst de brondefinities van {len(opdrachten)} begrippen, zonder model")
        opdrachten, met_brondefinitie = await asyncio.to_thread(brondefinitie_eerst, ctx.graph, selecties, opdrachten)
        kaarten.update(met_brondefinitie)
    kbatches = kaart_mod.batches(opdrachten)
    for i, b in enumerate(kbatches, 1):
        if batches.met_model:
            ctx.melding(f"Begripskaarten {i}/{len(kbatches)}")
        def vul(llm: Any, b: Any = b) -> Any:
            return kaart_mod.vul(llm, model, manifest, b, geel)

        uit = await batches.batch("kaart", [o.kaart.groep_id for o in b], kaart_mod.promptversie(), vul,
                                  lambda ks: {"kaarten": [k.model_dump(mode="json") for k in ks]},
                                  lambda r: [Kaart(**k) for k in r["kaarten"]])
        if uit is not None:
            kaarten.update({k.groep_id: k for k in uit})
        elif batches.met_model:
            compleet = False
    return kaarten, met_brondefinitie, compleet


def _niet_klaar(artefact: Any, meting: dict[str, Any], teller: dict[str, Any]) -> Uitkomst:
    waarom = {"budget_op": " – je tokenbudget is op", "gestopt": " – gestopt op verzoek"}.get(teller["gestopt"], "")
    fout = f" {_meervoud(teller['fout'], 'batch mislukte', 'batches mislukten')}." if teller["fout"] else ""
    return Uitkomst(taak="meedenken", artefact=artefact, meting=meting,
                    tekst=(f"Ik ben niet helemaal klaar{waarom}: {teller['nieuw']} nieuwe batches bewaard.{fout} "
                           "Vraag het opnieuw; ik ga verder waar ik bleef."))


async def verdieping_kern(ctx: Context, werkgebied_id: str, bevestigd: int | None = None,
                          bevestigd_id: str = "") -> Uitkomst:
    """Meedenken (taak `meedenken` van de begrippen-agent). Zonder `bevestigd` het voorstel met een
    bevestiging; met `bevestigd` gelijk aan de werkvoorraad de batches. Is er niets voor het model, dan
    rekent hij meteen, zonder model."""
    api, taak, settings = ctx.api, "meedenken", ctx.settings
    if isinstance(gelezen := await _werkvoorraad(ctx, werkgebied_id), Uitkomst):
        return gelezen
    naam, selecties, wv = gelezen
    api_run = wv.get("run")
    if not api_run:
        return geweigerd(taak, f"In werkgebied *{naam}* zijn nog geen begripsvoorstellen om over mee te denken. "
                               "Vraag eerst om begrippen.")
    artefact = begrippen_artefact(werkgebied_id, str(api_run["id"]))
    if wv.get("verdiept"):
        return Uitkomst(taak=taak, artefact=artefact, tekst=f"Over de voorstellen in werkgebied *{naam}* heb ik al "
                                                            "meegedacht; open ze om ze te beoordelen.")
    aantal = int(wv.get("aantal") or 0)
    wid = werkvoorraad_id(wv, settings.llm_model)
    met_model = bevestigd is not None and bevestigd == aantal and bevestigd_id == wid
    if aantal and not met_model:
        return _om_bevestiging(naam, wv, wid, aantal, bevestigd)

    # -- rekenen ------------------------------------------------------------------------------
    data = await api.haal_begrippen_run(werkgebied_id, str(api_run["id"]))
    manifest = manifest_uit(data["manifest"])
    onderzoek = onderzoek_uit(data.get("onderzoek"), manifest)
    ctx.melding(f"De keten opnieuw op {len(manifest.formuleringen)} passages"
                + (f" en {len(onderzoek.bronnen)} bepalingen als context" if onderzoek else ""))
    uitkomst = await asyncio.to_thread(analyseer, manifest, ctx.provider, None, onderzoek)
    if _keten_veranderd(uitkomst, data.get("uitkomst") or {}):
        return Uitkomst(taak=taak, status="fout", reden="De begrippenketen geeft nu andere voorstellen dan toen ze "
                        "werden gemaakt. Vraag eerst opnieuw om begrippen; daarna kan ik meedenken.")

    # Klare batches leest hij altijd terug; nieuw rekenen alleen na bevestiging. Zonder model blijft
    # een vraag zonder oordeel en een kaart zoals de keten haar gaf – dat is dan geen onvolledigheid.
    batches = _Batches(ctx, werkgebied_id, str(api_run["id"]), wv, onderzoek, met_model)
    model, teller = batches.model, batches.teller
    oordelen, compleet = await _oordelen(ctx, batches, manifest, uitkomst)
    her = vd.hergroepeer(manifest, uitkomst, oordelen) if compleet else None
    kaarten: dict[str, Any] = {}
    met_brondefinitie: dict[str, Any] = {}
    if her is not None:
        kaarten, met_brondefinitie, compleet = await _kaarten(ctx, batches, manifest, uitkomst, her, onderzoek,
                                                              selecties)

    meting = {"batches": teller["n"], "nieuw": teller["nieuw"], "model": met_model, "tokens": teller["tokens"],
              "brondefinities": len(met_brondefinitie)}
    if not compleet or her is None:
        return _niet_klaar(artefact, meting, teller)

    model_links = {o.kandidaat_id for o in oordelen if o.oordeel is Oordeel.ZELFDE_BETEKENIS}
    await api.zet_verdieping(werkgebied_id, str(api_run["id"]), {
        "manifest_id": manifest.id, "model": model,
        "groepen": [_groep_contract(g, manifest, uitkomst, model_links, onderzoek) for g in her.groepen],
        "kaarten": [k.model_dump(mode="json") for k in kaarten.values()],
        "oordelen": [o.model_dump(mode="json") for o in her.oordelen],
        "vragen": [v.kandidaat_id for v in her.vragen],
        "meting": {"batches": teller["n"], "nieuw": teller["nieuw"], "met_model": met_model,
                   "promptversie": {"vraag": classificatie.promptversie(), "kaart": kaart_mod.promptversie()}}})
    return Uitkomst(taak=taak, artefact=artefact, tekst=samenvatting(naam, her, kaarten, brondefinities=len(met_brondefinitie), tokens=teller["tokens"],
                                       geschat=(wv.get("schatting") or {}).get("totaal")), meting=meting,
                    voorstellen=[g.id for g in her.groepen])


def _anthropic(settings) -> Any:
    from .adapters.anthropic_llm import AnthropicLLM
    return AnthropicLLM(settings)
