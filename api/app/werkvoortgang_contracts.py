"""Wirecontract van de stand van het werk per werkgebied (ADR-018 bijlage A §5.4, besluit 7.12).

Eén generieke stand: een soort (`regels`, `regie`; later `bronselectie`, K3 van het bouwplan fase 4), een onderwerp
(bij regels het uitvoerbegrip, bij de regie een fase van een eenheid van de werkvolgorde), een stand, en wie die zette
en wanneer. De standen zijn voor elke soort gelijk. De agent zet *in
behandeling* en *voorlopig afgerond* met de stap-route; *beoordeeld* en *opnieuw bekijken* zijn een besluit van de
jurist (de besluitroute staat nooit in `agent_toegang.TOEGESTAAN`). Bij regels volgt *beoordeeld* uit het accorderen
van de regel en is er geen besluit voor nodig.
"""
from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Soort(str, Enum):
    regels = "regels"                  # de afleidingsregels (3b); onderwerp = het uitvoerbegrip
    # De regie langs het scenario (G11, bouwplan fase 4 §6): onderwerp = `<fase>:<eenheid>`, zoals `2:st-0a1b2c3d4e`
    # (fase 2 van een scenariostap) of `3a:basis` (de basisformuleringen). Zie graph-qa `agent/regie/werkvolgorde.py`.
    regie = "regie"


class Stand(str, Enum):
    niet_gestart = "niet_gestart"      # geen rij
    in_behandeling = "in_behandeling"
    voorlopig_afgerond = "voorlopig_afgerond"
    beoordeeld = "beoordeeld"
    opnieuw_bekijken = "opnieuw_bekijken"


#: Het onderwerp in het pad: een begrip-id, deelvraag-id of een element-id met voorvoegsel (`el:<id>`).
ONDERWERP = r"^[A-Za-z0-9._:-]{1,64}$"

#: Per soort: volgt *beoordeeld* uit een besluit elders (bij regels het accorderen)? Dan weigert de besluitroute het.
BEOORDEELD_AFGELEID: dict[Soort, bool] = {Soort.regels: True}


class Stap(BaseModel):
    """Wat de agent (of de werkplek) zet: beginnen aan een onderwerp, of het voorlopig afronden. `verwachte_revisie` is de
    revisie van de rij; bij de eerste start is er nog geen rij en dus geen revisie."""
    model_config = ConfigDict(extra="forbid")
    actie: Literal["starten", "afronden"]
    verwachte_revisie: int | None = Field(default=None, ge=1)
    # Wat het onderwerp is, voor wie de stand leest ("termijnbedrag"); niet de sleutel.
    label: str = Field(default="", max_length=200)


class Besluit(BaseModel):
    """Het besluit van de jurist over de stand: `beoordelen` (bij een soort waarvan *beoordeeld* niet afgeleid wordt) of
    `heropenen` (naar *opnieuw bekijken*)."""
    model_config = ConfigDict(extra="forbid")
    actie: Literal["beoordelen", "heropenen"]
    verwachte_revisie: int = Field(ge=1)
    reden: str = Field(default="", max_length=2000)
