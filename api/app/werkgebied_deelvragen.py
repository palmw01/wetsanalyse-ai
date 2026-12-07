"""Deelvragen bij een werkgebied, en de dekkingscheck ertegen (vervolg op spoor D fase F).

Open keuze 4 is besloten op *optioneel*: een werkgebied zonder deelvragen werkt zoals altijd. Met
deelvragen meet de dekkingscheck per vraag of er een bron en een geaccordeerd begrip bij hoort.

- **Een actieve deelvraag hoort bij de scope**, dus elke mutatie loopt door
  `werkgebied_store._gewijzigd` (rij-slot, revisie, audit). De bronnenrun neemt de actieve deelvragen
  mee in zijn invoer (`bronnen_run_store.invoer_van`).
- **De bewerkstand gaat in één keer** (`samen`): één slot, één revisie, alles-of-niets, met per wijziging een
  eigen auditregel (`deelvraag-toegevoegd`, `-gewijzigd`, `-verwijderd`).
- **Een voorstel van Lex** (`stel_voor`, graph-qa) draagt geen revisie: het raakt de scope pas als de
  analist het overneemt. Lex stelt niets opnieuw voor wat er al staat, wat is afgewezen of wat de
  analist weghaalde – vergeleken op de genormaliseerde tekst.
- **Een verbetering vervangt.** Een voorstel van Lex kan een actieve deelvraag verbeteren
  (`vervangt`: herformuleren of splitsen). Overnemen zet die deelvraag op `vervangen`; de opvolger krijgt
  haar plek en haar koppelingen, en een kandidaat die bij de oude gevonden was, landt bij de opvolger.
  Bij een splitsing erft elk overgenomen deel; de eerste overname vervangt.
- **Koppelingen zijn een set** per deelvraag (bronselecties, begrippen en stappen van de scenario's van dit
  werkgebied), zonder foreign key. Een weggehaalde selectie, een verwijderd begrip of een stap die niet meer in een
  scenario staat, valt bij het lezen weg (`_geldig`, één toets voor elke soort).
- **Soort en onderwerp** (G17): `direct` of `begrippenkader`, en een vrij onderwerp om te groeperen
  (`GET …/deelvragen/onderwerpen`). `buiten_scenario` (G10d) zegt waarom een deelvraag geen gebeurtenis nodig heeft.
"""
from __future__ import annotations

import uuid

from bronmodel.taal import normaliseer_vraag as normaliseer  # agent en api delen deze sleutel
from fastapi import HTTPException
from sqlalchemy import delete, func, insert, select, update

from . import db
from .werkgebied_contracts import (
    DeelvraagNieuw, DeelvragenSamen, DeelvraagSoort, DeelvraagStatus, DeelvraagVoorstellen, DeelvraagWijziging,
    StapDeelvragen,
)
from .werkgebied_store import _audit, _gewijzigd, werkgebied_rij

# De dekking van een deelvraag is of er een bron bij hoort (methode 1g). Begrippen horen bij het werkgebied,
# niet bij een deelvraag (spoor K); de stand van het wérk staat in de bronselectie (`bronselectie.py`).
STANDEN = ("geen_bron", "met_bron")


#: De soorten koppeling van een deelvraag: een bronselectie, een begrip, of een stap van een scenario (G10d).
KOPPELSOORTEN = ("bron", "begrip", "stap")


def _deelvraag(row, bronnen: list[str], begrippen: list[str], bron_rollen: dict[str, str] | None = None,
               stappen: list[str] | None = None, stapinfo: dict[str, dict] | None = None) -> dict:
    """`bron_rollen`: de rol van een bron bij díé deelvraag, als die er een eigen heeft (leeg = de rol van de selectie).
    `stappen`: de geldige stappen (`st-…`) waaraan de deelvraag hangt; `stapinfo` (`scenario_store.stappen_in`) geeft
    daarbij `gebeurtenissen`: per stap waar hij staat (S01.2) en de gebeurtenis. Daar zoekt de bronselectie van de
    deelvraag vanuit (2c-3), en het dossier van Lex noemt ze."""
    return {"id": row.id, "vraag": row.vraag, "volgorde": row.volgorde, "status": row.status,
            "herkomst": row.herkomst, "reden": row.reden, "vervangt": row.vervangt or "",
            "soort": row.soort or DeelvraagSoort.direct.value, "onderwerp": row.onderwerp or "",
            "buiten_scenario": row.buiten_scenario or "",
            "aangemaakt_door": row.aangemaakt_door,
            "aangemaakt": db.aware(row.aangemaakt).isoformat(), "bronnen": bronnen, "begrippen": begrippen,
            "bron_rollen": bron_rollen or {}, "stappen": stappen or [],
            "gebeurtenissen": _gebeurtenissen(stappen or [], stapinfo or {})}


def _gebeurtenissen(stappen: list[str], stapinfo: dict[str, dict]) -> list[dict]:
    """De gebeurtenissen van de stappen van een deelvraag, in de volgorde van het koppelen. `buiten_werkgebied` is de
    reden als de stap gemotiveerd buiten het werkgebied staat (dan zoekt de bronselectie er niet vanuit)."""
    return [{"stap": x, "nr": stapinfo[x]["nr"], "gebeurtenis": stapinfo[x]["gebeurtenis"],
             "buiten_werkgebied": stapinfo[x].get("buiten_werkgebied", "")} for x in stappen if x in stapinfo]


async def _actieve_doelen(conn, werkgebied_id: str) -> dict[str, dict | set]:
    """Per koppelsoort wat nu bestaat: de bronselecties, de begrippen en de stappen van de scenario's van dit werkgebied.
    Een koppeling naar iets anders telt niet."""
    from . import scenario_store  # scenario_store leest het werkgebied; hier pas laden
    s, b = db.werkgebied_bronselecties, db.begrippen
    selecties = set((await conn.execute(select(s.c.id).where(
        s.c.werkgebied_id == werkgebied_id, s.c.verwijderd.is_(None)))).scalars())
    begrippen = {r.id: {"id": r.id, "naam": (r.inhoud or {}).get("naam", ""), "status": r.status}
                 for r in (await conn.execute(select(b.c.id, b.c.inhoud, b.c.status).where(
                     b.c.werkgebied_id == werkgebied_id))).all()}
    return {"bron": selecties, "begrip": begrippen, "stap": await scenario_store.stappen_in(conn, werkgebied_id)}


def _geldig(soort: str, doel_id: str, doelen: dict) -> bool:
    """De ene toets of een koppeling telt: het doel bestaat nu, in dit werkgebied. Een stap telt zolang hij in een
    scenario van het werkgebied staat; een stap die uit zijn scenario verdween, of van een gewist scenario, niet meer."""
    return doel_id in doelen.get(soort, ())


async def lijst_in(conn, werkgebied_id: str) -> list[dict]:
    """Actieve deelvragen en open voorstellen, in volgorde; met hun geldige koppelingen."""
    d, k = db.werkgebied_deelvragen, db.werkgebied_deelvraag_koppelingen
    rows = (await conn.execute(select(d).where(
        d.c.werkgebied_id == werkgebied_id, d.c.verwijderd.is_(None),
        d.c.status.in_((DeelvraagStatus.actief.value, DeelvraagStatus.voorgesteld.value)))
        .order_by(d.c.volgorde, d.c.aangemaakt, d.c.id))).all()
    if not rows:
        return []
    doelen = await _actieve_doelen(conn, werkgebied_id)
    kopp = (await conn.execute(select(k).where(k.c.deelvraag_id.in_([r.id for r in rows]))
                               .order_by(k.c.gekoppeld, k.c.doel_id))).all()
    per: dict[str, dict[str, list[str]]] = {r.id: {s: [] for s in KOPPELSOORTEN} for r in rows}
    rollen: dict[str, dict[str, str]] = {r.id: {} for r in rows}
    for x in kopp:
        if _geldig(x.soort, x.doel_id, doelen):
            per[x.deelvraag_id][x.soort].append(x.doel_id)
            if x.soort == "bron" and x.rol:
                rollen[x.deelvraag_id][x.doel_id] = x.rol
    return [_deelvraag(r, per[r.id]["bron"], per[r.id]["begrip"], rollen[r.id], per[r.id]["stap"], doelen["stap"])
            for r in rows]


async def lijst(werkgebied_id: str) -> list[dict]:
    async with db.get_engine().connect() as conn:
        return await lijst_in(conn, werkgebied_id)


async def _onder_slot(conn, werkgebied_id: str, deelvraag_id: str):
    d = db.werkgebied_deelvragen
    row = (await conn.execute(select(d).where(d.c.id == deelvraag_id, d.c.werkgebied_id == werkgebied_id,
                                              d.c.verwijderd.is_(None)))).first()
    if row is None:
        raise HTTPException(404, "Deelvraag bestaat niet.")
    return row


async def _bestaande(conn, werkgebied_id: str) -> dict[str, str]:
    """Genormaliseerde tekst → status, over alles wat er ooit stond (ook afgewezen en verwijderd)."""
    d = db.werkgebied_deelvragen
    rows = (await conn.execute(select(d.c.vraag, d.c.status, d.c.verwijderd).where(
        d.c.werkgebied_id == werkgebied_id))).all()
    return {normaliseer(r.vraag): ("verwijderd" if r.verwijderd else r.status) for r in rows}


async def _volgende_plek(conn, werkgebied_id: str) -> int:
    d = db.werkgebied_deelvragen
    hoogste = (await conn.execute(select(func.max(d.c.volgorde)).where(
        d.c.werkgebied_id == werkgebied_id, d.c.verwijderd.is_(None)))).scalar()
    return 0 if hoogste is None else hoogste + 1


async def _maak_in(conn, werkgebied_id: str, deelvraag_id: str, nieuw: DeelvraagNieuw, actor: str) -> None:
    d = db.werkgebied_deelvragen
    vraag = nieuw.vraag
    # Niet via `_bestaande`: daar overschrijft een verwijderde rij met dezelfde tekst de levende.
    levend = (await conn.execute(select(d.c.vraag).where(
        d.c.werkgebied_id == werkgebied_id, d.c.verwijderd.is_(None),
        d.c.status.in_((DeelvraagStatus.actief.value, DeelvraagStatus.voorgesteld.value))))).scalars()
    if normaliseer(vraag) in {normaliseer(v) for v in levend}:
        raise HTTPException(409, {"fout": "al_gesteld", "melding": f"Deze deelvraag staat er al: {vraag}"})
    nu = db.utcnow()
    await conn.execute(insert(d).values(
        id=deelvraag_id, werkgebied_id=werkgebied_id, vraag=vraag, volgorde=await _volgende_plek(conn, werkgebied_id),
        status=DeelvraagStatus.actief.value, herkomst="analist", reden="", soort=nieuw.soort.value,
        onderwerp=nieuw.onderwerp, aangemaakt_door=actor, aangemaakt=nu, gewijzigd=nu))


async def samen(werkgebied_id: str, s: DeelvragenSamen, actor: str) -> dict:
    """De bewerkstand: verwijderen, wijzigen en toevoegen in die volgorde, zodat een nieuwe vraag niet botst met
    een die weggaat. Eén mislukte stap rolt alles terug. De auditregels zijn dezelfde als bij de losse routes."""
    async with _gewijzigd(werkgebied_id, s.verwachte_revisie, actor, None, {}) as (conn, row):
        async def audit(actie: str, detail: dict) -> None:
            await _audit(conn, werkgebied_id, actor, actie, {**detail, "revisie": row.revisie + 1})

        for did in s.verwijderen:
            await _verwijder_in(conn, werkgebied_id, did)
            await audit("deelvraag-verwijderd", {"deelvraag": did})
        for t in s.wijzigen:
            velden = {"vraag": t.vraag, **({"soort": t.soort.value} if t.soort is not None else {}),
                      **({"onderwerp": t.onderwerp} if t.onderwerp is not None else {})}
            await _wijzig_in(conn, werkgebied_id, t.id, DeelvraagWijziging(verwachte_revisie=s.verwachte_revisie, vraag=t.vraag),
                             velden, actor)
            await audit("deelvraag-gewijzigd", {"deelvraag": t.id, "velden": sorted(velden)})
        for nieuw in s.nieuw:
            did = str(uuid.uuid4())
            await _maak_in(conn, werkgebied_id, did, nieuw, actor)
            await audit("deelvraag-toegevoegd", {"deelvraag": did, "vraag": nieuw.vraag,
                                                 **({"soort": nieuw.soort.value} if nieuw.soort != DeelvraagSoort.direct else {}),
                                                 **({"onderwerp": nieuw.onderwerp} if nieuw.onderwerp else {})})
    return await _werkgebied(werkgebied_id)


async def wijzig(werkgebied_id: str, deelvraag_id: str, w: DeelvraagWijziging, actor: str) -> dict:
    velden: dict = {}
    if w.vraag is not None:
        velden["vraag"] = w.vraag
    if w.volgorde is not None:
        velden["volgorde"] = w.volgorde
    if w.status is not None:
        velden["status"] = w.status.value
        velden["reden"] = w.reden.strip() if w.status == DeelvraagStatus.afgewezen else ""
    if w.reden.strip() and w.status != DeelvraagStatus.afgewezen:
        # Waarom de analist een voorstel aanpaste of overnam: staat er, in plaats van leeg (Termijnen e2e, 20 nov 2026).
        velden["reden"] = w.reden.strip()
    if w.soort is not None:
        velden["soort"] = w.soort.value
    if w.onderwerp is not None:
        velden["onderwerp"] = w.onderwerp
    if w.buiten_scenario is not None:
        velden["buiten_scenario"] = w.buiten_scenario
    actie = {"actief": "deelvraag-overgenomen", "afgewezen": "deelvraag-afgewezen"}.get(
        velden.get("status", ""), "deelvraag-gewijzigd")
    detail: dict = {"deelvraag": deelvraag_id, "velden": sorted([*velden, *(["stappen"] if w.stappen is not None else [])])}
    async with _gewijzigd(werkgebied_id, w.verwachte_revisie, actor, actie, detail) as (conn, _):
        await _wijzig_in(conn, werkgebied_id, deelvraag_id, w, velden, actor)
        if w.stappen is not None:
            erbij, eraf = await _zet_stappen(conn, werkgebied_id, deelvraag_id, w.stappen, actor)
            detail.update(stappen=w.stappen, stappen_erbij=erbij, stappen_eraf=eraf)
    return await _werkgebied(werkgebied_id)


async def _zet_stappen(conn, werkgebied_id: str, deelvraag_id: str, stappen: list[str], actor: str
                       ) -> tuple[list[str], list[str]]:
    """De stappen van een deelvraag vervangen (G10d). Elke stap staat in een scenario van dit werkgebied (422
    `stap_onbekend`). Een koppeling met een stap die er niet meer is, gaat mee weg."""
    k = db.werkgebied_deelvraag_koppelingen
    doelen = await _actieve_doelen(conn, werkgebied_id)
    if onbekend := [x for x in stappen if not _geldig("stap", x, doelen)]:
        raise HTTPException(422, {"fout": "stap_onbekend", "stappen": onbekend,
                                  "melding": "Deze stap staat in geen scenario van dit werkgebied: " + ", ".join(onbekend) + "."})
    nu = set((await conn.execute(select(k.c.doel_id).where(k.c.deelvraag_id == deelvraag_id, k.c.soort == "stap"))).scalars())
    eraf = sorted(nu - set(stappen))
    erbij = [x for x in stappen if x not in nu]
    if eraf:
        await conn.execute(delete(k).where(k.c.deelvraag_id == deelvraag_id, k.c.soort == "stap", k.c.doel_id.in_(eraf)))
    for x in erbij:
        await conn.execute(insert(k).values(deelvraag_id=deelvraag_id, soort="stap", doel_id=x, rol="", reden="",
                                            gekoppeld_door=actor, gekoppeld=db.utcnow()))
    return erbij, eraf


async def koppel_stap(werkgebied_id: str, scenario_id: str, stap_id: str, s: StapDeelvragen, actor: str) -> dict:
    """G10d, van de kant van het scenario: de actieve deelvragen waaraan deze stap hangt (de lijst vervangt). Het
    werkgebiedslot en een auditregel `scenario-stap-gekoppeld`; geen revisie van het scenario of het werkgebied, en de
    status van het scenario blijft (dezelfde regel als de volgorde). Niets veranderd: geen auditregel."""
    from . import scenario_store
    d, k = db.werkgebied_deelvragen, db.werkgebied_deelvraag_koppelingen
    async with db.get_engine().begin() as conn:
        await werkgebied_rij(conn, werkgebied_id, slot=True)
        stap = await scenario_store.stap_van(conn, werkgebied_id, scenario_id, stap_id)
        actief = {r.id: r.vraag for r in (await conn.execute(select(d.c.id, d.c.vraag).where(
            d.c.werkgebied_id == werkgebied_id, d.c.verwijderd.is_(None),
            d.c.status == DeelvraagStatus.actief.value))).all()}
        if onbekend := [x for x in s.deelvragen if x not in actief]:
            raise HTTPException(422, {"fout": "deelvraag_onbekend", "deelvragen": onbekend,
                                      "melding": "Koppel een stap alleen aan een actieve deelvraag van dit werkgebied."})
        nu = set((await conn.execute(select(k.c.deelvraag_id).where(k.c.soort == "stap", k.c.doel_id == stap_id))).scalars())
        eraf = sorted(nu - set(s.deelvragen))
        erbij = [x for x in s.deelvragen if x not in nu]
        if eraf:
            await conn.execute(delete(k).where(k.c.soort == "stap", k.c.doel_id == stap_id, k.c.deelvraag_id.in_(eraf)))
        for x in erbij:
            await conn.execute(insert(k).values(deelvraag_id=x, soort="stap", doel_id=stap_id, rol="", reden="",
                                                gekoppeld_door=actor, gekoppeld=db.utcnow()))
        if erbij or eraf:
            await _audit(conn, werkgebied_id, actor, "scenario-stap-gekoppeld",
                         {"scenario_id": scenario_id, "sid": stap["sid"], "stap": stap_id, "nr": stap["nr"],
                          "deelvragen": s.deelvragen, "erbij": erbij, "eraf": eraf})
    return {"stap_id": stap_id, "nr": stap["nr"], "scenario_id": scenario_id,
            "deelvragen": [{"id": x, "vraag": actief[x]} for x in s.deelvragen]}


async def _wijzig_in(conn, werkgebied_id: str, deelvraag_id: str, w: DeelvraagWijziging, velden: dict, actor: str) -> None:
    row = await _onder_slot(conn, werkgebied_id, deelvraag_id)
    if w.status == DeelvraagStatus.voorgesteld and row.status != DeelvraagStatus.voorgesteld.value:
        raise HTTPException(422, "Een deelvraag wordt alleen door Lex voorgesteld.")
    if row.status == DeelvraagStatus.vervangen.value:
        raise HTTPException(409, {"fout": "vervangen", "melding": "Deze deelvraag is vervangen."})
    if (w.status == DeelvraagStatus.actief and row.status == DeelvraagStatus.voorgesteld.value
            and row.vervangt):
        velden.update(await _vervang(conn, werkgebied_id, row, actor))
    if row.herkomst == "lex" and "vraag" in velden and normaliseer(velden["vraag"]) != normaliseer(row.vraag):
        # De tekst is niet meer die van Lex: de herkomst zegt dat, anders liegt ze over wie hem schreef.
        velden["herkomst"] = "lex_aangepast"
    if velden:
        await conn.execute(update(db.werkgebied_deelvragen).where(db.werkgebied_deelvragen.c.id == deelvraag_id)
                           .values(**velden, gewijzigd=db.utcnow()))


async def _vervang(conn, werkgebied_id: str, voorstel, actor: str) -> dict:
    """Een verbetering overnemen: de oude deelvraag wordt `vervangen` (als ze nog actief is), de opvolger
    krijgt haar plek, en de geldige koppelingen van de oude gaan mee. Geeft de velden voor de opvolger."""
    d, k = db.werkgebied_deelvragen, db.werkgebied_deelvraag_koppelingen
    oud = (await conn.execute(select(d).where(d.c.id == voorstel.vervangt, d.c.werkgebied_id == werkgebied_id,
                                              d.c.verwijderd.is_(None)))).first()
    if oud is None:
        return {}   # weggehaald intussen: het voorstel wordt een gewone deelvraag
    if oud.status == DeelvraagStatus.actief.value:
        await conn.execute(update(d).where(d.c.id == oud.id).values(
            status=DeelvraagStatus.vervangen.value, gewijzigd=db.utcnow()))
        await _audit(conn, werkgebied_id, actor, "deelvraag-vervangen", {"deelvraag": oud.id, "door": voorstel.id})
    elif oud.status != DeelvraagStatus.vervangen.value:
        return {}
    doelen = await _actieve_doelen(conn, werkgebied_id)
    al = {(x.soort, x.doel_id) for x in (await conn.execute(select(k).where(k.c.deelvraag_id == voorstel.id))).all()}
    for x in (await conn.execute(select(k).where(k.c.deelvraag_id == oud.id))).all():
        if _geldig(x.soort, x.doel_id, doelen) and (x.soort, x.doel_id) not in al:
            await conn.execute(insert(k).values(deelvraag_id=voorstel.id, soort=x.soort, doel_id=x.doel_id,
                                                rol=x.rol or "", gekoppeld_door=actor, gekoppeld=db.utcnow()))
    from . import bronselectie  # leest deze module zelf; dus hier, niet bovenaan
    await bronselectie.erf_in(conn, werkgebied_id, oud.id, voorstel.id)
    await _op_de_plek_van(conn, werkgebied_id, oud, voorstel.id)
    return {}


async def _op_de_plek_van(conn, werkgebied_id: str, oud, nieuw_id: str) -> None:
    """Zet de opvolger op de plek van de oude deelvraag, ná een eerder overgenomen deel van dezelfde
    splitsing, en nummer de actieve deelvragen opnieuw – twee delen op één `volgorde` hadden geen vaste
    volgorde."""
    d = db.werkgebied_deelvragen
    rows = (await conn.execute(select(d.c.id, d.c.vervangt).where(
        d.c.werkgebied_id == werkgebied_id, d.c.verwijderd.is_(None), d.c.id != nieuw_id,
        (d.c.status == DeelvraagStatus.actief.value) | (d.c.id == oud.id))
        .order_by(d.c.volgorde, d.c.aangemaakt, d.c.id))).all()
    ids = [r.id for r in rows]
    plek = ids.index(oud.id) + 1
    while plek < len(rows) and rows[plek].vervangt == oud.id:
        plek += 1
    ids.insert(plek, nieuw_id)
    for i, did in enumerate(ids):
        await conn.execute(update(d).where(d.c.id == did).values(volgorde=i))


async def voorgangers_in(conn, werkgebied_id: str) -> dict[str, set[str]]:
    """Per deelvraag de ids die ze (via een keten van verbeteringen) vervangt: een kandidaat die bij een
    vervangen deelvraag gevonden was, hoort bij haar opvolger."""
    d = db.werkgebied_deelvragen
    rows = (await conn.execute(select(d.c.id, d.c.vervangt).where(d.c.werkgebied_id == werkgebied_id))).all()
    ouder = {r.id: r.vervangt for r in rows if r.vervangt}
    uit: dict[str, set[str]] = {}
    for did in {r.id for r in rows}:
        keten, x = set(), ouder.get(did)
        while x and x not in keten:
            keten.add(x)
            x = ouder.get(x)
        uit[did] = keten
    return uit


async def opvolgers_in(conn, werkgebied_id: str, deelvraag_ids: list[str]) -> dict[str, list[str]]:
    """Per vervangen deelvraag de actieve deelvragen die haar plek innamen."""
    d = db.werkgebied_deelvragen
    rows = (await conn.execute(select(d.c.id, d.c.vervangt).where(
        d.c.werkgebied_id == werkgebied_id, d.c.vervangt.in_(deelvraag_ids), d.c.verwijderd.is_(None),
        d.c.status == DeelvraagStatus.actief.value).order_by(d.c.volgorde, d.c.aangemaakt, d.c.id))).all()
    uit: dict[str, list[str]] = {}
    for r in rows:
        uit.setdefault(r.vervangt, []).append(r.id)
    return uit


async def haal(werkgebied_id: str, deelvraag_id: str) -> dict:
    """Eén deelvraag in elke stand (ook vervangen of afgewezen), met haar opvolgers en de open voorstellen
    die haar zouden vervangen – voor het paneel van één deelvraag."""
    d, k = db.werkgebied_deelvragen, db.werkgebied_deelvraag_koppelingen
    async with db.get_engine().connect() as conn:
        await werkgebied_rij(conn, werkgebied_id)
        row = await _onder_slot(conn, werkgebied_id, deelvraag_id)
        doelen = await _actieve_doelen(conn, werkgebied_id)
        per: dict[str, list[str]] = {s: [] for s in KOPPELSOORTEN}
        for x in (await conn.execute(select(k).where(k.c.deelvraag_id == deelvraag_id)
                                     .order_by(k.c.gekoppeld, k.c.doel_id))).all():
            if _geldig(x.soort, x.doel_id, doelen):
                per[x.soort].append(x.doel_id)
        verwant = (await conn.execute(select(d).where(
            d.c.werkgebied_id == werkgebied_id, d.c.vervangt == deelvraag_id, d.c.verwijderd.is_(None),
            d.c.status.in_((DeelvraagStatus.actief.value, DeelvraagStatus.voorgesteld.value)))
            .order_by(d.c.volgorde, d.c.aangemaakt, d.c.id))).all()
    uit = _deelvraag(row, per["bron"], per["begrip"], stappen=per["stap"], stapinfo=doelen["stap"])
    uit["opvolgers"] = [{"id": r.id, "vraag": r.vraag} for r in verwant if r.status == DeelvraagStatus.actief.value]
    uit["voorstellen"] = [_deelvraag(r, [], []) for r in verwant if r.status == DeelvraagStatus.voorgesteld.value]
    return uit


async def _verwijder_in(conn, werkgebied_id: str, deelvraag_id: str) -> None:
    await _onder_slot(conn, werkgebied_id, deelvraag_id)
    await conn.execute(update(db.werkgebied_deelvragen).where(db.werkgebied_deelvragen.c.id == deelvraag_id)
                       .values(verwijderd=db.utcnow()))


async def koppel_bron_in(conn, werkgebied_id: str, selectie_id: str, deelvraag_ids: list[str], actor: str,
                         rol: str = "", reden: str = "") -> None:
    """Binnen een lopende transactie (opnemen van een kandidaat): de nieuwe selectie hoort bij de
    deelvragen waarvoor Lex haar vond. Alleen actieve deelvragen van dit werkgebied. `rol` is de rol bij
    die deelvragen (leeg = de rol van de selectie)."""
    if not deelvraag_ids:
        return
    d, k = db.werkgebied_deelvragen, db.werkgebied_deelvraag_koppelingen
    actief = set((await conn.execute(select(d.c.id).where(
        d.c.werkgebied_id == werkgebied_id, d.c.id.in_(deelvraag_ids), d.c.verwijderd.is_(None),
        d.c.status == DeelvraagStatus.actief.value))).scalars())
    # Gevonden bij een deelvraag die intussen vervangen is: dan hoort de bron bij haar opvolger(s).
    for ids in (await opvolgers_in(conn, werkgebied_id, [x for x in deelvraag_ids if x not in actief])).values():
        actief.update(ids)
    for did in sorted(actief):
        bestaat = (await conn.execute(select(k.c.doel_id).where(
            k.c.deelvraag_id == did, k.c.soort == "bron", k.c.doel_id == selectie_id))).first()
        if bestaat is None:
            await conn.execute(insert(k).values(deelvraag_id=did, soort="bron", doel_id=selectie_id, rol=rol,
                                                reden=reden, gekoppeld_door=actor, gekoppeld=db.utcnow()))


async def stel_voor(werkgebied_id: str, v: DeelvraagVoorstellen, actor: str) -> dict:
    """De voorstellen van Lex: alleen wat nieuw is. Geeft `{nieuw, overgeslagen, deelvragen}`."""
    nieuw: list[str] = []
    overgeslagen: list[dict] = []
    async with db.get_engine().begin() as conn:
        await werkgebied_rij(conn, werkgebied_id, slot=True)
        if v.vervangt:
            d = db.werkgebied_deelvragen
            oud = (await conn.execute(select(d.c.status).where(
                d.c.id == v.vervangt, d.c.werkgebied_id == werkgebied_id, d.c.verwijderd.is_(None)))).first()
            if oud is None or oud.status != DeelvraagStatus.actief.value:
                raise HTTPException(422, {"fout": "vervangt_onbekend",
                                          "melding": "Een verbetering hoort bij een actieve deelvraag van dit werkgebied."})
        bestaand = await _bestaande(conn, werkgebied_id)
        plek = await _volgende_plek(conn, werkgebied_id)
        nu = db.utcnow()
        for item in v.items():
            vraag = item.vraag
            n = normaliseer(vraag)
            if n in bestaand:
                overgeslagen.append({"vraag": vraag, "reden": bestaand[n]})
                continue
            bestaand[n] = DeelvraagStatus.voorgesteld.value
            did = str(uuid.uuid4())
            await conn.execute(insert(db.werkgebied_deelvragen).values(
                id=did, werkgebied_id=werkgebied_id, vraag=vraag, volgorde=plek, status=DeelvraagStatus.voorgesteld.value,
                herkomst="lex", reden="", vervangt=v.vervangt, soort=item.soort.value, onderwerp=item.onderwerp,
                aangemaakt_door=actor, aangemaakt=nu, gewijzigd=nu))
            plek += 1
            nieuw.append(did)
        await _audit(conn, werkgebied_id, actor, "deelvragen-voorgesteld",
                     {"nieuw": nieuw, "overgeslagen": len(overgeslagen), "model": v.model,
                      **({"vervangt": v.vervangt} if v.vervangt else {})})
    return {"nieuw": nieuw, "overgeslagen": overgeslagen, "deelvragen": await lijst(werkgebied_id)}


async def dekking(werkgebied_id: str) -> dict:
    """Per actieve deelvraag: `geen_bron` (niets gekoppeld) of `met_bron`, met de gekoppelde bronnen. Uit
    Postgres, zonder graaf. Daarnaast (G10d, 1g) `stappen`: het aantal stappen waaraan de deelvraag hangt, en per stap
    of er een bron bij is (een bron op de stap, of een bron van de deelvraag): deelvraag ↔ gebeurtenis ↔ bron."""
    async with db.get_engine().connect() as conn:
        await werkgebied_rij(conn, werkgebied_id)
        vragen = [d for d in await lijst_in(conn, werkgebied_id) if d["status"] == DeelvraagStatus.actief.value]
        s = db.werkgebied_bronselecties
        labels = {r.id: r.label for r in (await conn.execute(select(s.c.id, s.c.label).where(
            s.c.werkgebied_id == werkgebied_id, s.c.verwijderd.is_(None)))).all()}
        signalen = await contextsignalen(conn, werkgebied_id)
        stappen = (await _actieve_doelen(conn, werkgebied_id))["stap"] if any(d["stappen"] for d in vragen) else {}
    uit = [{"id": d["id"], "vraag": d["vraag"], "stand": "met_bron" if d["bronnen"] else "geen_bron",
            "bronnen": [{"id": x, "label": labels.get(x, "")} for x in d["bronnen"]],
            "stappen": _stapdekking(d, stappen)} for d in vragen]
    telling = {st: sum(1 for x in uit if x["stand"] == st) for st in STANDEN}
    return {"deelvragen": uit, "telling": telling, "totaal": len(uit), "contextsignalen": signalen}


def _stapdekking(d: dict, stappen: dict[str, dict]) -> dict:
    per = [{"id": x, "nr": stappen[x]["nr"], "gebeurtenis": stappen[x]["gebeurtenis"],
            "met_bron": stappen[x]["met_bron"] or bool(d["bronnen"])} for x in d["stappen"] if x in stappen]
    return {"aantal": len(per), "met_bron": sum(1 for x in per if x["met_bron"]), "per_stap": per}


async def onderwerpen(werkgebied_id: str) -> dict:
    """G17: de onderwerpen die er al zijn bij de actieve en voorgestelde deelvragen, als keuze; met hoe vaak."""
    d = db.werkgebied_deelvragen
    async with db.get_engine().connect() as conn:
        await werkgebied_rij(conn, werkgebied_id)
        rows = (await conn.execute(select(d.c.onderwerp, func.count()).where(
            d.c.werkgebied_id == werkgebied_id, d.c.verwijderd.is_(None), d.c.onderwerp != "",
            d.c.status.in_((DeelvraagStatus.actief.value, DeelvraagStatus.voorgesteld.value)))
            .group_by(d.c.onderwerp))).all()
    return {"onderwerpen": [{"onderwerp": r[0], "aantal": r[1]} for r in sorted(rows, key=lambda r: r[0].casefold())]}


def _onder(iri: str, selectie: str) -> bool:
    return iri == selectie or iri.startswith(selectie + ":")


async def contextsignalen(conn, werkgebied_id: str) -> list[dict]:
    """L-1-2: een contextbron waarnaar een beoordeelde relatie wijst (M-1-1: `uitzondering_op` of `toepassing` naar een
    hele bepaling), is kandidaat om te analyseren. De rol van een bron verandert niet vanzelf: dit is een signaal, de
    jurist beslist. Alleen de relaties in de lagen van de bronnen die het werkgebied analyseert (op `laag_id`)."""
    from .annotatie_v2_contracts import BEOORDEELD
    s = db.werkgebied_bronselecties
    selecties = (await conn.execute(select(s.c.bron_iri, s.c.label, s.c.rol).where(
        s.c.werkgebied_id == werkgebied_id, s.c.verwijderd.is_(None)))).all()
    context = [x for x in selecties if x.rol == "context"]
    analyse = [x.bron_iri for x in selecties if x.rol != "context"]
    if not context or not analyse:
        return []
    lg = db.annotatie_v2_lagen
    lagen = [r.id for r in (await conn.execute(select(lg.c.id, lg.c.bron_iri))).all()
             if any(_onder(r.bron_iri, a) for a in analyse)]
    if not lagen:
        return []
    rel = db.annotatie_v2_relaties
    per: dict[str, dict] = {}
    for row in (await conn.execute(select(rel.c.inhoud).where(rel.c.laag_id.in_(lagen)))).all():
        r = row.inhoud or {}
        naar = r.get("naar") or {}
        if naar.get("soort") != "bron" or r.get("lifecycle") not in BEOORDEELD:
            continue
        for c in context:
            if _onder(naar["id"], c.bron_iri):
                p = per.setdefault(c.bron_iri, {"bron_iri": c.bron_iri, "label": c.label or c.bron_iri, "relaties": [],
                                                "melding": ""})
                p["relaties"].append({"id": r["id"], "type": r["type"], "naar": naar["id"]})
    for p in per.values():
        n = len(p["relaties"])
        p["melding"] = (f"{p['label']} staat als context, maar {n} beoordeelde "
                        f"{'relatie wijst' if n == 1 else 'relaties wijzen'} ernaar. Wordt dit een bron om te analyseren?")
    return sorted(per.values(), key=lambda p: p["bron_iri"])


async def _werkgebied(werkgebied_id: str) -> dict:
    from . import werkgebied_store
    return await werkgebied_store.haal(werkgebied_id)
