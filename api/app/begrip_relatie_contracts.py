"""Wirecontract voor begripsrelaties en opvolging (spoor D, fase F2)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# De vier relaties van de keten (`begrippen_pipeline.model.Hypothese`, zonder zelfde betekenis) en
# `verwant`, de enige zwakke: die vraagt een toelichting. `opvolging` maakt alleen de api zelf
# (nieuwe betekenis, combineren).
RelatieType = Literal["kwalificatie", "inclusie", "uitsluiting", "hierarchie", "verwant"]
TYPEN = ("kwalificatie", "inclusie", "uitsluiting", "hierarchie", "verwant", "opvolging")


class RelatieInvoer(BaseModel):
    """Een relatie vastleggen: zelf (van, naar, type) of als akkoord op een voorstel van Lex (`voorstel_id`).

    Bij `hierarchie` is `van_begrip` het bredere begrip en `naar_begrip` de soort ervan ("termijn" → "voorlopige
    teruggaaf"-termijn): de projectie zet `naar skos:broader van`. Een hiërarchie die een kring sluit, weigert de api."""

    voorstel_id: str | None = Field(default=None, max_length=64)
    van_begrip: str | None = Field(default=None, max_length=64)
    naar_begrip: str | None = Field(default=None, max_length=64)
    type: RelatieType | None = None
    toelichting: str = Field(default="", max_length=4000)

    @model_validator(mode="after")
    def _vorm(self):
        if self.voorstel_id is None and not (self.van_begrip and self.naar_begrip and self.type):
            raise ValueError("geef een voorstel_id, of van_begrip, naar_begrip en type")
        if self.voorstel_id is None and self.type == "verwant" and not self.toelichting.strip():
            raise ValueError("een relatie 'verwant' vraagt een toelichting")
        return self


class Reden(BaseModel):
    """Een optionele reden (besluit gebruiker 10 dec 2026); ze staat in de audit als ze er is."""
    reden: str = Field(default="", max_length=2000)

    @field_validator("reden")
    @classmethod
    def _reden(cls, v: str) -> str:
        return v.strip()


class NieuweBetekenis(Reden):
    verwachte_revisie: int = Field(ge=1)
    # Alleen bij een generiek begrip: het werkgebied waar de nieuwe betekenis ontstaat. Zijn passages gaan mee naar de
    # opvolger, want een begrip rust altijd op een annotatie; elk ander werkgebied neemt de opvolger zelf over (ADR-006).
    werkgebied_id: str = Field(default="", max_length=64)
    # B8: per wanneer de nieuwe betekenis geldt (JJJJ-MM-DD). Het oude begrip geldt dan tot en met de dag ervoor.
    geldig_vanaf: str = ""

    @field_validator("geldig_vanaf")
    @classmethod
    def _geldig(cls, v: str) -> str:
        from .begrip_contracts import datum_of_leeg
        return datum_of_leeg(v)


class CombinerenGeneriek(Reden):
    """Het lokale begrip in de url gaat op in `generiek_id` (ADR-006)."""

    verwachte_revisie: int = Field(ge=1)
    generiek_id: str = Field(min_length=1, max_length=64)


class Combineren(Reden):
    """Het begrip in de url blijft; `ander_begrip_id` wordt vervangen. Een onbekend veld (een nieuwe inhoud, zoals in
    Termijnen e2e, 20 nov 2026) is een fout: combineren neemt geen inhoud mee, die wijzig je daarna op het begrip."""

    model_config = ConfigDict(extra="forbid")

    verwachte_revisie: int = Field(ge=1)
    ander_begrip_id: str = Field(min_length=1, max_length=64)
    ander_revisie: int = Field(ge=1)
    #: De naam van het vervangen begrip als alternatieve term. Bij synoniemen klopt dat (de standaard); gaat een smaller
    #: begrip op in een ruimer, of twee regels in één regelbegrip, dan is die naam geen synoniem en zet je dit uit.
    naam_als_alternatieve_term: bool = True
