"""Scenario-API (G10b, plan methode-gaten fase 2b), onder `/v1/werkgebieden/{id}/scenarios`.

Gedeeld zoals het werkgebied; elke route vraagt een actieve gebruiker, die als actor in de revisies en de audit komt.
Lex leest de scenario's (de lijst en één scenario staan in `agent_toegang.TOEGESTAAN`) en stelt ze op in de intake
(G10c): het agent-token maakt alleen een scenario met herkomst `lex`, en dat is altijd een concept. Accorderen en heropenen
zijn van de jurist, dus een geaccordeerd scenario wijzigt het agent-token niet (409 `geaccordeerd`). Stijl C: de store gooit de fouten, de router is dun.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from . import scenario_controle, scenario_naspelen, scenario_store as store, werkgebied_deelvragen
from .agent_toegang import AGENT_CLIENT
from .auth import huidige_client, require_client
from .grenzen import INT4_MAX
from .routers.auth import actieve_userid
from .scenario_contracts import (
    Besluit,
    Herkomst,
    ScenarioAanmaak,
    ScenarioWijziging,
    SignaalBesluit,
    StapOordeel,
    Volgorde,
)
from .werkgebied_contracts import StapDeelvragen

router = APIRouter(prefix="/werkgebieden/{werkgebied_id}", tags=["scenario's"], dependencies=[Depends(require_client)])


@router.get("/scenarios")
async def get_lijst(werkgebied_id: str, actor: str = Depends(actieve_userid)):
    """Het happy scenario eerst, dan de varianten van gangbaar naar zeldzaam."""
    return {"scenarios": await store.lijst(werkgebied_id)}


@router.post("/scenarios", status_code=201)
async def post_scenario(werkgebied_id: str, req: ScenarioAanmaak, actor: str = Depends(actieve_userid)):
    if huidige_client.get() == AGENT_CLIENT and req.herkomst != Herkomst.lex:
        # Wat Lex opstelt, heet zo: een scenario van de jurist maakt het agent-token niet.
        raise HTTPException(403, {"fout": "herkomst", "melding": "Lex maakt alleen een scenario met herkomst lex."})
    return await store.maak(werkgebied_id, req, actor)


@router.post("/scenarios/volgorde")
async def post_volgorde(werkgebied_id: str, req: Volgorde, actor: str = Depends(actieve_userid)):
    return {"scenarios": await store.zet_volgorde(werkgebied_id, req, actor)}


# Vóór `/scenarios/{scenario_id}`, anders leest de router "controle" als een id.
@router.get("/scenarios/controle")
async def get_controle(werkgebied_id: str, actor: str = Depends(actieve_userid)):
    """De controle van 1e (G10d): deelvragen zonder stap, stappen zonder deelvraag, scenario's zonder happy scenario."""
    return await scenario_controle.controle(werkgebied_id)


@router.get("/scenarios/{scenario_id}")
async def get_scenario(werkgebied_id: str, scenario_id: str, actor: str = Depends(actieve_userid)):
    return await store.haal(werkgebied_id, scenario_id)


@router.patch("/scenarios/{scenario_id}")
async def patch_scenario(werkgebied_id: str, scenario_id: str, req: ScenarioWijziging,
                         actor: str = Depends(actieve_userid)):
    return await store.wijzig(werkgebied_id, scenario_id, req, actor, agent=huidige_client.get() == AGENT_CLIENT)


@router.post("/scenarios/{scenario_id}/accorderen")
async def post_accorderen(werkgebied_id: str, scenario_id: str, req: Besluit, actor: str = Depends(actieve_userid)):
    return await store.accordeer(werkgebied_id, scenario_id, req, actor)


@router.post("/scenarios/{scenario_id}/heropenen")
async def post_heropenen(werkgebied_id: str, scenario_id: str, req: Besluit, actor: str = Depends(actieve_userid)):
    return await store.heropen(werkgebied_id, scenario_id, req, actor)


@router.delete("/scenarios/{scenario_id}")
async def delete_scenario(werkgebied_id: str, scenario_id: str, verwachte_revisie: int = Query(ge=1, le=INT4_MAX),
                          actor: str = Depends(actieve_userid)):
    return await store.verwijder(werkgebied_id, scenario_id, verwachte_revisie, actor)


@router.get("/scenarios/{scenario_id}/revisies")
async def get_revisies(werkgebied_id: str, scenario_id: str, limit: int = Query(100, ge=1, le=500),
                       actor: str = Depends(actieve_userid)):
    return {"revisies": await store.revisies(werkgebied_id, scenario_id, limit)}


@router.post("/scenarios/{scenario_id}/stappen/{stap_id}/deelvragen")
async def post_stap_deelvragen(werkgebied_id: str, scenario_id: str, stap_id: str, req: StapDeelvragen,
                               actor: str = Depends(actieve_userid)):
    """De deelvragen van één stap (G10d): de lijst vervangt. Geen revisie of status van het scenario, wel de audit."""
    return await werkgebied_deelvragen.koppel_stap(werkgebied_id, scenario_id, stap_id, req, actor)


# --- G10e (plan methode-gaten fase 2e): de signalen van 3c en het naspelen (4a), zonder Lex -------------------------

@router.get("/scenarios/{scenario_id}/signalen")
async def get_signalen(werkgebied_id: str, scenario_id: str, actor: str = Depends(actieve_userid)):
    """De signalen van 3c en *opnieuw naspelen*: `open` en `besloten` (met het besluit)."""
    return await scenario_controle.signalen(werkgebied_id, scenario_id)


@router.post("/scenarios/{scenario_id}/signalen/besluiten")
async def post_signaalbesluit(werkgebied_id: str, scenario_id: str, req: SignaalBesluit,
                              actor: str = Depends(actieve_userid)):
    """*Hoort er niet in*, met een reden. Geen revisie van het scenario, wel de audit."""
    return await scenario_naspelen.besluit(werkgebied_id, scenario_id, req, actor)


@router.delete("/scenarios/{scenario_id}/signalen/besluiten")
async def delete_signaalbesluit(werkgebied_id: str, scenario_id: str, sleutel: str = Query(min_length=3, max_length=200),
                                actor: str = Depends(actieve_userid)):
    return await scenario_naspelen.neem_terug(werkgebied_id, scenario_id, sleutel, actor)


@router.get("/scenarios/{scenario_id}/voorstel")
async def get_voorstel(werkgebied_id: str, scenario_id: str, actor: str = Depends(actieve_userid)):
    """Het stapvoorstel uit de relaties (G10e, fase 5b): per stap `toen`, `voorstel`, `overnemen`, de verschillen en de
    gaten, zonder model. Alleen lezen; overnemen is de gewone PATCH met een revisie (`scenario_voorstel`)."""
    return await store.voorstel(werkgebied_id, scenario_id)


@router.get("/scenarios/{scenario_id}/naspelen")
async def get_naspelen(werkgebied_id: str, scenario_id: str, actor: str = Depends(actieve_userid)):
    """De modus naspelen: per stap de begrippen en regels die erbij horen, met hun status."""
    return await scenario_naspelen.context(werkgebied_id, scenario_id)


@router.get("/scenarios/{scenario_id}/naspelingen")
async def get_naspelingen(werkgebied_id: str, scenario_id: str, actor: str = Depends(actieve_userid)):
    return {"naspelingen": await scenario_naspelen.lijst(werkgebied_id, scenario_id)}


@router.post("/scenarios/{scenario_id}/naspelingen", status_code=201)
async def post_naspeling(werkgebied_id: str, scenario_id: str, response: Response,
                         actor: str = Depends(actieve_userid)):
    """Een naspeling op de revisie van nu; loopt er al een op dezelfde inhoud, dan die (200)."""
    naspeling, nieuw = await scenario_naspelen.begin(werkgebied_id, scenario_id, actor)
    if not nieuw:
        response.status_code = 200
    return naspeling


@router.get("/scenarios/{scenario_id}/naspelingen/{naspeling_id}")
async def get_naspeling(werkgebied_id: str, scenario_id: str, naspeling_id: str, actor: str = Depends(actieve_userid)):
    return await scenario_naspelen.haal(werkgebied_id, scenario_id, naspeling_id)


@router.post("/scenarios/{scenario_id}/naspelingen/{naspeling_id}/oordelen")
async def post_oordeel(werkgebied_id: str, scenario_id: str, naspeling_id: str, req: StapOordeel,
                       actor: str = Depends(actieve_userid)):
    """Klopt, klopt niet (een open punt aan de stap) of onduidelijk (met een reden)."""
    return await scenario_naspelen.oordeel(werkgebied_id, scenario_id, naspeling_id, req.stap_id, req, actor)
