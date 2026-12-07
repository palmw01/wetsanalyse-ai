"""Begripsrelaties en opvolging (spoor D, fase F2).

- **Een relatie is een eigen object met type, richting en bewijs.** De typen van de keten
  (kwalificatie, inclusie, uitsluiting, hiërarchie) houden hun juridische betekenis; `verwant` is de
  enige zwakke en vraagt een toelichting. Niets wordt platgeslagen tot "verwant" (ADR-003).
- **Voorstellen worden afgeleid, besluiten opgeslagen.** Een relatie tussen twee elementen uit de laatste
  klare begrippenrun, die elk primair een ander begrip aanduiden, is een voorgestelde begripsrelatie
  (`voorstellen`). Lezen schrijft niets; akkoord en afwijzen schrijven een rij, en een afgewezen voorstel
  (zelfde van, naar en type) komt niet terug.
- **Doorwerking**: een vastgelegde relatie bewaart de stand (definitie + context) van beide kanten. Wijkt
  die af, dan staat de relatie bij het begrip aan de andere kant in de herbeoordeling (`doorwerking`);
  *bevestigen* legt de stand van nu vast.
- **Opvolging** (`nieuwe_betekenis`, `combineer`): het oude begrip wordt `vervangen` (alleen-lezen, houdt
  geen primaire duiding vast), met een relatie `opvolging` naar de opvolger die zijn vorige status
  draagt. Verwijder je de opvolger, dan zet `begrip_store.verwijder` hem terug.
- Sloten: altijd eerst het werkgebied (ook via `begrip_store._gewijzigd_in`), dan de begrippen.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import Row, insert, select, update

from . import begrip_store, begrippen_run_store, db, open_punt_store
from .begrip_relatie_contracts import CombinerenGeneriek,  Combineren, NieuweBetekenis, RelatieInvoer
from .werkgebied_store import _audit as werkgebied_audit, werkgebied_rij


def stand(inhoud: dict) -> str:
    """Wat een relatie over een begrip aanneemt: zijn definitie en context."""
    return hashlib.sha256(json.dumps([inhoud.get("definitie", ""), inhoud.get("context", "")]).encode()).hexdigest()[:32]


def voorstel_id(van: str, naar: str, type_: str) -> str:
    return "R" + hashlib.sha256(f"{van}\x1f{naar}\x1f{type_}".encode()).hexdigest()[:16]


def _relatie(row, namen: dict[str, str]) -> dict:
    return {"id": row.id, "van_begrip": row.van_begrip, "naar_begrip": row.naar_begrip, "type": row.type,
            "van_naam": namen.get(row.van_begrip, ""), "naar_naam": namen.get(row.naar_begrip, ""),
            "herkomst": row.herkomst, "bewijs": row.bewijs, "toelichting": row.toelichting,
            "beoordeling": row.beoordeling, "door": row.door, "op": db.aware(row.op).isoformat()}


async def _begrippen(conn, werkgebied_id: str) -> dict[str, Row[Any]]:
    b = db.begrippen
    return {r.id: r for r in (await conn.execute(select(b).where(begrip_store.in_werkgebied(werkgebied_id)))).all()}


async def _rijen(conn, werkgebied_id: str):
    r = db.begrip_relaties
    return (await conn.execute(select(r).where(r.c.werkgebied_id == werkgebied_id, r.c.verwijderd.is_(None))
                               .order_by(r.c.op, r.c.id))).all()


async def _voorstellen(conn, werkgebied_id: str, begrippen: dict, rijen) -> list[dict]:
    """De relaties van de laatste klare run, op begrippen gezet. Alleen tussen twee verschillende, niet
    vervangen begrippen, en niet wat er al ligt (vastgelegd of afgewezen)."""
    run = await begrippen_run_store._laatste_klare(conn, werkgebied_id)
    if run is None or not run.uitkomst.get("relaties"):
        return []
    primair = await begrip_store.primaire_duidingen(werkgebied_id)
    passages = {f["element_id"]: f for f in run.manifest.get("formuleringen", [])}
    labels = {x["bron_iri"]: x["label"] for x in run.manifest.get("bronnen", [])}
    bekend = {(x.van_begrip, x.naar_begrip, x.type) for x in rijen}
    uit, gezien = [], set()
    for rel in run.uitkomst["relaties"]:
        van, naar = primair.get(rel["van"]), primair.get(rel["naar"])
        if not van or not naar or van["begrip_id"] == naar["begrip_id"]:
            continue
        sleutel = (van["begrip_id"], naar["begrip_id"], rel["hypothese"])
        if sleutel in bekend or sleutel in gezien or any(
                begrippen.get(i) is None or begrippen[i].status == "vervangen" for i in sleutel[:2]):
            continue
        gezien.add(sleutel)
        uit.append({"id": voorstel_id(*sleutel), "van_begrip": sleutel[0], "naar_begrip": sleutel[1],
                    "type": sleutel[2], "van_naam": van["naam"], "naar_naam": naar["naam"], "herkomst": "lex",
                    "beoordeling": "voorgesteld", "toelichting": "",
                    "bewijs": {"run_id": run.id, "kandidaat_id": rel["kandidaat_id"], "aandacht": rel["aandacht"],
                               "uitleg": rel.get("uitleg", []),
                               "van": begrippen_run_store._passage(passages[rel["van"]], labels) if rel["van"] in passages else None,
                               "naar": begrippen_run_store._passage(passages[rel["naar"]], labels) if rel["naar"] in passages else None}})
    return uit


def doorwerking(rijen, begrippen: dict) -> dict[str, list[dict]]:
    """Per begrip de vastgelegde relaties waarvan de andere kant veranderde sinds het vastleggen."""
    uit: dict[str, list[dict]] = {}
    for x in rijen:
        if x.beoordeling != "akkoord" or x.type == "opvolging":
            continue
        van, naar = begrippen.get(x.van_begrip), begrippen.get(x.naar_begrip)
        if van is None or naar is None:
            continue
        for wie, ander, opgeslagen in ((x.naar_begrip, van, x.stand_van), (x.van_begrip, naar, x.stand_naar)):
            if stand(ander.inhoud) != opgeslagen and begrippen[wie].status != "vervangen":
                uit.setdefault(wie, []).append({
                    "relatie_id": x.id, "type": x.type, "ander": {"begrip_id": ander.id, "naam": ander.inhoud.get("naam", "")},
                    "reden": f"De definitie of context van “{ander.inhoud.get('naam', '')}” veranderde nadat deze "
                             f"relatie werd vastgelegd."})
    return uit


async def lijst(werkgebied_id: str, begrip_id: str | None = None) -> dict:
    async with db.get_engine().connect() as conn:
        await werkgebied_rij(conn, werkgebied_id)
        begrippen = await _begrippen(conn, werkgebied_id)
        rijen = await _rijen(conn, werkgebied_id)
        voorstellen = await _voorstellen(conn, werkgebied_id, begrippen, rijen)
    namen = {i: r.inhoud.get("naam", "") for i, r in begrippen.items()}
    raakt = (lambda x: begrip_id in (x["van_begrip"], x["naar_begrip"])) if begrip_id else (lambda x: True)
    door = doorwerking(rijen, begrippen)
    veranderd = {d["relatie_id"] for ds in door.values() for d in ds}
    relaties = [{**_relatie(x, namen), "veranderd": x.id in veranderd} for x in rijen]
    return {"relaties": [x for x in relaties if raakt(x)], "voorstellen": [x for x in voorstellen if raakt(x)]}


async def van_begrip(begrip_id: str) -> list[dict]:
    """De vastgelegde relaties van één begrip, in welk werkgebied ook: wat een generiek begrip overal draagt."""
    r, b = db.begrip_relaties, db.begrippen
    async with db.get_engine().connect() as conn:
        rijen = (await conn.execute(select(r).where(r.c.verwijderd.is_(None), r.c.beoordeling == "akkoord",
                                                    (r.c.van_begrip == begrip_id) | (r.c.naar_begrip == begrip_id))
                                    .order_by(r.c.op, r.c.id))).all()
        namen = {x.id: x.inhoud.get("naam", "") for x in (await conn.execute(select(b.c.id, b.c.inhoud).where(
            b.c.id.in_({x.van_begrip for x in rijen} | {x.naar_begrip for x in rijen})))).all()} if rijen else {}
    return [_relatie(x, namen) for x in rijen]


def _niet_vervangen(begrippen: dict, *ids: str) -> None:
    for i in ids:
        if i not in begrippen:
            raise HTTPException(404, "Begrip bestaat niet.")
        if begrippen[i].status == "vervangen":
            raise HTTPException(409, {"fout": "vervangen", "melding": f"“{begrippen[i].inhoud.get('naam', '')}” is "
                                      "vervangen; leg de relatie bij de opvolger."})


def _geen_verwant_naast_hierarchie(rijen, van: str, naar: str, type_: str, begrippen: dict) -> None:
    """NL-SBB: twee begrippen zijn verwant (`skos:related`) óf het ene is een soort van het andere (`skos:broader`),
    niet allebei (Termijnen e2e, 20 nov 2026: jaar ↔ tijdvak stond er als hiërarchie én verwant). In beide richtingen."""
    tegen = {"verwant": "hierarchie", "hierarchie": "verwant"}.get(type_)
    if tegen and any({x.van_begrip, x.naar_begrip} == {van, naar} and x.type == tegen and x.beoordeling != "afgewezen"
                     for x in rijen):
        namen = " en ".join(f"“{begrippen[i].inhoud.get('naam', '')}”" for i in (van, naar))
        raise HTTPException(409, {"fout": "verwant_en_hierarchie",
                                  "melding": f"Tussen {namen} ligt al een {'hiërarchie' if tegen == 'hierarchie' else 'verwant-relatie'}"
                                             ". NL-SBB kent niet allebei: haal die eerst weg, of laat deze."})


def _geen_kring(rijen, van: str, naar: str, begrippen: dict) -> None:
    """Een hiërarchie van `van` (breder) naar `naar` mag geen kring sluiten: is `van` al een soort van `naar` (langs
    vastgelegde hiërarchieën, ook via tussenstappen), dan staat de richting verkeerd om (Termijnen e2e, 20 nov 2026)."""
    soorten: dict[str, set[str]] = {}
    for x in rijen:
        if x.type == "hierarchie" and x.beoordeling != "afgewezen":
            soorten.setdefault(x.van_begrip, set()).add(x.naar_begrip)
    gezien, rand = set(), [naar]
    while rand:
        b = rand.pop()
        if b == van:
            namen = [begrippen[i].inhoud.get("naam", "") for i in (van, naar)]
            raise HTTPException(409, {"fout": "hierarchie_kring",
                                      "melding": f"“{namen[0]}” is al een soort van “{namen[1]}”: deze hiërarchie sluit "
                                                 "een kring. Bij een hiërarchie is ‘van’ het bredere begrip."})
        if b not in gezien:
            gezien.add(b)
            rand.extend(soorten.get(b, ()))


async def maak(werkgebied_id: str, inv: RelatieInvoer, actor: str) -> dict:
    r = db.begrip_relaties
    async with db.get_engine().begin() as conn:
        await werkgebied_rij(conn, werkgebied_id, slot=True)
        begrippen = await _begrippen(conn, werkgebied_id)
        rijen = await _rijen(conn, werkgebied_id)
        if inv.voorstel_id:
            voorstel = next((v for v in await _voorstellen(conn, werkgebied_id, begrippen, rijen)
                             if v["id"] == inv.voorstel_id), None)
            if voorstel is None:
                raise HTTPException(409, {"fout": "voorstel_weg", "melding": "Dit voorstel staat er niet meer; "
                                          "laad de relaties opnieuw."})
            van, naar, type_, herkomst, bewijs = (voorstel["van_begrip"], voorstel["naar_begrip"], voorstel["type"],
                                                  "lex", voorstel["bewijs"])
        else:
            van, naar, type_, herkomst, bewijs = inv.van_begrip, inv.naar_begrip, inv.type, "analist", {}
        if van == naar:
            raise HTTPException(422, {"fout": "zelfde_begrip", "melding": "Een relatie gaat tussen twee begrippen."})
        _niet_vervangen(begrippen, van, naar)
        if any((x.van_begrip, x.naar_begrip, x.type) == (van, naar, type_) and x.beoordeling == "akkoord" for x in rijen):
            raise HTTPException(409, {"fout": "al_vastgelegd", "melding": "Deze relatie is al vastgelegd."})
        _geen_verwant_naast_hierarchie(rijen, van, naar, type_, begrippen)
        if type_ == "hierarchie":
            _geen_kring(rijen, van, naar, begrippen)
        # Een eerder afwijzen wordt door een eigen besluit van de analist vervangen, niet naast gezet.
        for x in rijen:
            if (x.van_begrip, x.naar_begrip, x.type) == (van, naar, type_):
                await conn.execute(update(r).where(r.c.id == x.id).values(verwijderd=db.utcnow()))
        rid = str(uuid.uuid4())
        await conn.execute(insert(r).values(
            id=rid, werkgebied_id=werkgebied_id, van_begrip=van, naar_begrip=naar, type=type_, herkomst=herkomst,
            bewijs=bewijs, toelichting=inv.toelichting.strip(), beoordeling="akkoord",
            stand_van=stand(begrippen[van].inhoud), stand_naar=stand(begrippen[naar].inhoud), door=actor, op=db.utcnow()))
        await werkgebied_audit(conn, werkgebied_id, actor, "relatie-vastgelegd",
                               {"relatie_id": rid, "type": type_, "van": van, "naar": naar, "herkomst": herkomst})
    return {**await lijst(werkgebied_id), "relatie_id": rid}


async def wijs_af(werkgebied_id: str, vid: str, reden: str, actor: str) -> dict:
    r = db.begrip_relaties
    async with db.get_engine().begin() as conn:
        await werkgebied_rij(conn, werkgebied_id, slot=True)
        begrippen = await _begrippen(conn, werkgebied_id)
        voorstel = next((v for v in await _voorstellen(conn, werkgebied_id, begrippen, await _rijen(conn, werkgebied_id))
                         if v["id"] == vid), None)
        if voorstel is None:
            raise HTTPException(409, {"fout": "voorstel_weg", "melding": "Dit voorstel staat er niet meer."})
        rid = str(uuid.uuid4())
        await conn.execute(insert(r).values(
            id=rid, werkgebied_id=werkgebied_id, van_begrip=voorstel["van_begrip"], naar_begrip=voorstel["naar_begrip"],
            type=voorstel["type"], herkomst="lex", bewijs=voorstel["bewijs"], toelichting=reden, beoordeling="afgewezen",
            door=actor, op=db.utcnow()))
        await werkgebied_audit(conn, werkgebied_id, actor, "relatie-afgewezen",
                               {"relatie_id": rid, "type": voorstel["type"], "reden": reden})
    return {**await lijst(werkgebied_id), "relatie_id": rid}


async def _rij(conn, werkgebied_id: str, rid: str):
    r = db.begrip_relaties
    x = (await conn.execute(select(r).where(r.c.id == rid, r.c.werkgebied_id == werkgebied_id,
                                            r.c.verwijderd.is_(None)))).first()
    if x is None:
        raise HTTPException(404, "Relatie bestaat niet.")
    return x


async def wijs_vastgelegd_af(werkgebied_id: str, rid: str, reden: str, actor: str) -> dict:
    """Een vastgelegde relatie afwijzen in plaats van haar te verwijderen (Termijnen e2e, 20 nov 2026): in een gedeeld
    werkgebied blijft zo staan dat ze er was, wie haar afwees en waarom. Ze gaat uit de projectie (alleen `akkoord`
    telt) en blokkeert niets meer; een nieuwe relatie tussen hetzelfde paar vervangt haar zoals elk afgewezen voorstel.
    Een opvolging wijs je niet af: die volgt uit het vervangen begrip."""
    r = db.begrip_relaties
    async with db.get_engine().begin() as conn:
        await werkgebied_rij(conn, werkgebied_id, slot=True)
        x = await _rij(conn, werkgebied_id, rid)
        if x.type == "opvolging":
            raise HTTPException(409, {"fout": "opvolging", "melding": "Een opvolging haal je weg door de opvolger "
                                      "te verwijderen; dan krijgt het oude begrip zijn status terug."})
        if x.beoordeling != "akkoord":
            raise HTTPException(409, {"fout": "niet_vastgelegd", "melding": "Deze relatie is al afgewezen."})
        nu = db.utcnow()
        afwijzing = {"reden": reden, "door": actor, "op": nu.isoformat(), "was_door": x.door,
                     "was_op": db.aware(x.op).isoformat()}
        await conn.execute(update(r).where(r.c.id == rid).values(
            beoordeling="afgewezen", bewijs={**(x.bewijs or {}), "afwijzing": afwijzing}, door=actor, op=nu))
        await werkgebied_audit(conn, werkgebied_id, actor, "relatie-afgewezen",
                               {"relatie_id": rid, "type": x.type, "reden": reden, "was": "akkoord"})
    return await lijst(werkgebied_id)


async def verwijder(werkgebied_id: str, rid: str, actor: str) -> dict:
    r = db.begrip_relaties
    async with db.get_engine().begin() as conn:
        await werkgebied_rij(conn, werkgebied_id, slot=True)
        x = await _rij(conn, werkgebied_id, rid)
        if x.type == "opvolging":
            raise HTTPException(409, {"fout": "opvolging", "melding": "Een opvolging haal je weg door de opvolger "
                                      "te verwijderen; dan krijgt het oude begrip zijn status terug."})
        await conn.execute(update(r).where(r.c.id == rid).values(verwijderd=db.utcnow()))
        await werkgebied_audit(conn, werkgebied_id, actor, "relatie-verwijderd", {"relatie_id": rid, "type": x.type})
    return await lijst(werkgebied_id)


async def bevestig(werkgebied_id: str, rid: str, actor: str) -> dict:
    """De relatie klopt nog na een wijziging aan één kant: de stand van nu wordt de nieuwe basis."""
    r = db.begrip_relaties
    async with db.get_engine().begin() as conn:
        await werkgebied_rij(conn, werkgebied_id, slot=True)
        x = await _rij(conn, werkgebied_id, rid)
        if x.beoordeling != "akkoord" or x.type == "opvolging":
            raise HTTPException(409, {"fout": "niet_te_bevestigen", "melding": "Alleen een vastgelegde relatie bevestig je."})
        begrippen = await _begrippen(conn, werkgebied_id)
        await conn.execute(update(r).where(r.c.id == rid).values(
            stand_van=stand(begrippen[x.van_begrip].inhoud), stand_naar=stand(begrippen[x.naar_begrip].inhoud),
            door=actor, op=db.utcnow()))
        await werkgebied_audit(conn, werkgebied_id, actor, "relatie-bevestigd", {"relatie_id": rid, "type": x.type})
    return await lijst(werkgebied_id)


# --- opvolging -------------------------------------------------------------------------------------

async def _kopieer_koppelingen(conn, werkgebied_id: str, van: str, naar: str, actor: str) -> list[str]:
    """De niet-afgewezen koppelingen van `van` bij `naar`, met hun bewaarde bewijsstand en opnieuw open
    ter beoordeling. Wat `naar` al met dezelfde rol heeft, slaat hij over."""
    k = db.begrip_koppelingen
    bron = (await conn.execute(select(k).where(k.c.begrip_id == van, k.c.werkgebied_id == werkgebied_id,
                                               k.c.verwijderd.is_(None), k.c.beoordeling != "afgewezen"))).all()
    al = {(x.element_id, x.rol) for x in (await conn.execute(select(k).where(
        k.c.begrip_id == naar, k.c.verwijderd.is_(None)))).all()}
    nu, nieuw = db.utcnow(), []
    for x in bron:
        if (x.element_id, x.rol) in al:
            continue
        await conn.execute(insert(k).values(
            id=str(uuid.uuid4()), begrip_id=naar, werkgebied_id=werkgebied_id, element_id=x.element_id, rol=x.rol,
            motivatie=x.motivatie, bewijs=x.bewijs, bevestigingen=x.bevestigingen, beoordeling="open",
            toegevoegd_door=actor, toegevoegd=nu))
        nieuw.append(x.element_id)
    return nieuw


async def _opvolging(conn, werkgebied_id: str | None, oud, nieuw_id: str, reden: str, soort: str, actor: str) -> None:
    await conn.execute(insert(db.begrip_relaties).values(
        id=str(uuid.uuid4()), werkgebied_id=werkgebied_id, van_begrip=oud.id, naar_begrip=nieuw_id, type="opvolging",
        herkomst="systeem", bewijs={"soort": soort, "vorige_status": oud.status}, toelichting=reden,
        beoordeling="akkoord", door=actor, op=db.utcnow()))


def _geldigheid(oud_inhoud: dict, vanaf: str) -> tuple[dict, dict]:
    """B8: de inhoud van het oude begrip en die van de opvolger bij een nieuwe betekenis per `vanaf`. Het oude begrip
    geldt tot en met de dag ervoor; de opvolger vanaf die dag, zonder einddatum. Zonder `vanaf` verandert er niets."""
    if not vanaf:
        return dict(oud_inhoud), {k: v for k, v in oud_inhoud.items() if k != "geldig_tot"}
    begin = oud_inhoud.get("geldig_vanaf") or ""
    if begin and vanaf <= begin:
        raise HTTPException(422, {"fout": "geldig_vanaf", "melding": f"De nieuwe betekenis moet ingaan na {begin}, "
                                  "de dag waarop het oude begrip ging gelden."})
    tot = (date.fromisoformat(vanaf) - timedelta(days=1)).isoformat()
    return {**oud_inhoud, "geldig_tot": tot}, {**oud_inhoud, "geldig_vanaf": vanaf, "geldig_tot": ""}


async def nieuwe_betekenis_generiek(begrip_id: str, nb: NieuweBetekenis, actor: str) -> dict:
    """Een generiek begrip krijgt een nieuwe betekenis in één werkgebied dat het gebruikt (`nb.werkgebied_id`): de
    opvolger krijgt de passages van dat werkgebied (opnieuw ter beoordeling) en dat werkgebied gaat erop over. Elk
    ander werkgebied beslist zelf of het hem overneemt (ADR-006); tot die tijd staat het oude begrip bij zijn
    herbeoordeling. Zonder werkgebied, of een werkgebied zonder passages bij dit begrip, kan het niet: een begrip rust
    altijd op een annotatie."""
    if not nb.werkgebied_id:
        raise HTTPException(422, {"fout": "werkgebied_nodig", "melding": "Een nieuwe betekenis ontstaat in een "
                                  "werkgebied dat het begrip gebruikt: daar komen de passages van de opvolger vandaan."})
    async with db.get_engine().begin() as conn:
        # Eerst het werkgebied, dan het begrip: de vaste volgorde van de sloten.
        await werkgebied_rij(conn, nb.werkgebied_id, slot=True)
        async with begrip_store._gewijzigd_in(conn, None, begrip_id, nb.verwachte_revisie, actor, "begrip-vervangen",
                                              {"reden": nb.reden}) as (_, oud, stand_):
            stand_["status"] = "vervangen"
            stand_["inhoud"], opvolger = _geldigheid(oud.inhoud, nb.geldig_vanaf)
        nieuw_id = await begrip_store.maak_generiek_in(conn, opvolger, nb.werkgebied_id, actor)
        await _opvolging(conn, None, oud, nieuw_id, nb.reden, "nieuwe_betekenis", actor)
        gekopieerd = await _neem_opvolger_over_in(conn, nb.werkgebied_id, begrip_id, nieuw_id, actor)
        if not gekopieerd:
            raise HTTPException(409, {"fout": "laatste_passage", "melding": "Dit werkgebied heeft geen passages bij dit "
                                      "begrip. Een begrip rust altijd op een annotatie: kies een werkgebied met passages."})
        await begrip_store.toets_passage(conn, nieuw_id)
    return await begrip_store.haal_generiek(nieuw_id)


async def _neem_opvolger_over_in(conn, werkgebied_id: str, begrip_id: str, opv: str, actor: str) -> list[str]:
    """Het werkgebied gaat over op de opvolger, binnen de transactie van de aanroeper (die het werkgebiedslot heeft):
    het gebruik en de passages (opnieuw ter beoordeling) gaan mee. 409 `geen_opvolger` als het werkgebied het oude
    begrip niet gebruikt."""
    g, k = db.werkgebied_begrippen, db.begrip_koppelingen
    rij = (await conn.execute(select(g.c.id).where(g.c.werkgebied_id == werkgebied_id, g.c.begrip_id == begrip_id,
                                                   g.c.verwijderd.is_(None)))).first()
    if rij is None:
        raise HTTPException(409, {"fout": "geen_opvolger", "melding": "Dit werkgebied gebruikt dit begrip niet."})
    await begrip_store.gebruik_in(conn, werkgebied_id, opv, actor)
    gekopieerd = await _kopieer_koppelingen(conn, werkgebied_id, begrip_id, opv, actor)
    nu = db.utcnow()
    await conn.execute(update(g).where(g.c.id == rij.id).values(verwijderd=nu))
    await conn.execute(update(k).where(k.c.begrip_id == begrip_id, k.c.werkgebied_id == werkgebied_id,
                                       k.c.verwijderd.is_(None)).values(verwijderd=nu))
    await werkgebied_audit(conn, werkgebied_id, actor, "begrip-opvolger-overgenomen",
                           {"begrip_id": opv, "vervangt": begrip_id, "element_ids": gekopieerd})
    return gekopieerd


async def opvolger_overnemen(werkgebied_id: str, begrip_id: str, actor: str) -> dict:
    """Dit werkgebied gaat over op de opvolger: het gebruik en de passages (opnieuw ter beoordeling) gaan mee."""
    r = db.begrip_relaties
    async with db.get_engine().begin() as conn:
        await werkgebied_rij(conn, werkgebied_id, slot=True)
        opv = (await conn.execute(select(r.c.naar_begrip).where(
            r.c.van_begrip == begrip_id, r.c.type == "opvolging", r.c.verwijderd.is_(None),
            r.c.werkgebied_id.is_(None)))).scalar()
        if opv is None:
            raise HTTPException(409, {"fout": "geen_opvolger", "melding": "Dit begrip heeft geen opvolger om over te nemen."})
        await _neem_opvolger_over_in(conn, werkgebied_id, begrip_id, opv, actor)
    return await begrip_store.haal(werkgebied_id, opv)


async def combineer_met_generiek(werkgebied_id: str, begrip_id: str, c: CombinerenGeneriek, actor: str) -> dict:
    """Een lokaal begrip gaat op in een generiek begrip (ADR-006): het lokale wordt vervangen en blijft vindbaar, zijn
    passages gaan mee (opnieuw ter beoordeling), en het werkgebied gebruikt voortaan het generieke. De inhoud van het
    generieke begrip verandert niet: dat raakt andere werkgebieden."""
    detail: dict = {"reden": c.reden, "opvolger": c.generiek_id}
    async with db.get_engine().begin() as conn:
        async with begrip_store._gewijzigd_in(conn, werkgebied_id, begrip_id, c.verwachte_revisie, actor,
                                              "begrip-vervangen", detail) as (_, oud, stand_):
            if oud.werkgebied_id is None:
                raise HTTPException(409, {"fout": "generiek", "melding": "Dit begrip is al generiek."})
            stand_["status"] = "vervangen"
        await begrip_store.gebruik_in(conn, werkgebied_id, c.generiek_id, actor)
        gekopieerd = await _kopieer_koppelingen(conn, werkgebied_id, begrip_id, c.generiek_id, actor)
        await _opvolging(conn, werkgebied_id, oud, c.generiek_id, c.reden, "combineren_generiek", actor)
        await werkgebied_audit(conn, werkgebied_id, actor, "begrip-gecombineerd",
                               {"begrip_id": c.generiek_id, "vervangt": begrip_id, "element_ids": gekopieerd})
    return await begrip_store.haal(werkgebied_id, c.generiek_id)


async def nieuwe_betekenis(werkgebied_id: str, begrip_id: str, nb: NieuweBetekenis, actor: str) -> dict:
    """Eén transactie: het oude begrip wordt vervangen, de opvolger krijgt inhoud en passages (open)."""
    detail: dict = {"reden": nb.reden}
    async with db.get_engine().begin() as conn:
        async with begrip_store._gewijzigd_in(conn, werkgebied_id, begrip_id, nb.verwachte_revisie, actor,
                                              "begrip-vervangen", detail) as (_, oud, stand_):
            stand_["status"] = "vervangen"
            stand_["inhoud"], opvolger = _geldigheid(oud.inhoud, nb.geldig_vanaf)
        # Pas nu is het oude begrip vervangen en zijn de primaire duidingen vrij.
        nieuw_id = await begrip_store.maak_in(conn, werkgebied_id, {**opvolger, "definitie_door": oud.inhoud.get(
            "definitie_door", "")}, {}, "duiding", actor)
        gekopieerd = await _kopieer_koppelingen(conn, werkgebied_id, begrip_id, nieuw_id, actor)
        await begrip_store.toets_passage(conn, nieuw_id)
        await _opvolging(conn, werkgebied_id, oud, nieuw_id, nb.reden, "nieuwe_betekenis", actor)
        await werkgebied_audit(conn, werkgebied_id, actor, "begrip-opgevolgd",
                               {"begrip_id": nieuw_id, "vervangt": begrip_id, "element_ids": gekopieerd, "reden": nb.reden})
    return await begrip_store.haal(werkgebied_id, nieuw_id)


async def combineer(werkgebied_id: str, begrip_id: str, c: Combineren, actor: str) -> dict:
    """Eén transactie: `ander_begrip_id` wordt vervangen door `begrip_id`, dat zijn passages (open) en, als
    `naam_als_alternatieve_term`, zijn naam en alternatieve termen meekrijgt."""
    if c.ander_begrip_id == begrip_id:
        raise HTTPException(422, {"fout": "zelfde_begrip", "melding": "Kies een ander begrip om mee te combineren."})
    detail_ander: dict = {"reden": c.reden, "opvolger": begrip_id}
    detail: dict = {"reden": c.reden, "vervangt": c.ander_begrip_id}
    async with db.get_engine().begin() as conn:
        async with begrip_store._gewijzigd_in(conn, werkgebied_id, c.ander_begrip_id, c.ander_revisie, actor,
                                              "begrip-vervangen", detail_ander) as (_, ander, stand_):
            stand_["status"] = "vervangen"
        async with begrip_store._gewijzigd_in(conn, werkgebied_id, begrip_id, c.verwachte_revisie, actor,
                                              "begrip-gecombineerd", detail) as (_, row, stand_):
            inhoud = dict(row.inhoud)
            naam = ander.inhoud.get("naam", "")
            termen = list(inhoud.get("alternatieve_termen", []))
            for t in [naam, *ander.inhoud.get("alternatieve_termen", [])] if c.naam_als_alternatieve_term else []:
                if t and t != inhoud.get("naam") and t not in termen:
                    termen.append(t)
            inhoud["alternatieve_termen"] = termen
            stand_["inhoud"] = inhoud
            detail["element_ids"] = await _kopieer_koppelingen(conn, werkgebied_id, c.ander_begrip_id, begrip_id, actor)
        await _opvolging(conn, werkgebied_id, ander, begrip_id, c.reden, "combineren", actor)
        # G13: de formuleringen van beide begrippen staan nu onder één begrip; verschillen ze, dan een signaal.
        await open_punt_store.stel_synoniemen_voor(conn, werkgebied_id, begrip_id, actor)
    return await begrip_store.haal(werkgebied_id, begrip_id)
