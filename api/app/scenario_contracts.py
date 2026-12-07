"""Wirecontract voor juridische scenario's (G10b, plan methode-gaten fase 2b; skill wetsanalyse
`references/juridisch-scenario.md`).

Een juridisch scenario volgt één burger of bedrijf door de juridische gebeurtenissen, in de tijd: het happy scenario
eerst, daarna de varianten van gangbaar naar zeldzaam. Het komt uit één praktijkvoorbeeld van het werkgebied (G7).
Elke stap heeft dezelfde vorm: de gebeurtenis in de term van de wet, het moment en de soort; zodra ze er zijn het
rechtsfeit (een markering of begrip), de toestand ervoor en erna (rechtsbetrekkingen), de rechtsgevolgen en de bronnen.

Alles staat in de klassen van het JAS. Een rechtsbetrekking is een verwijzing naar een begrip of markering, of nog vrije
tekst (dan *nog niet geanalyseerd*). Een rechtsgevolg is geen eigen element: het zegt welke rechtsbetrekking ontstaat,
wijzigt of eindigt, met als grondslag een relatie *creëert*, *wijzigt* of *beëindigt* uit de catalogus (ADR-011).

Wat later komt en hier op past: de koppeling stap ↔ deelvraag (2c, op `Stap.id`), het opstellen door Lex (2d, herkomst
`lex`) en het naspelen met een oordeel per stap (2e).
"""
from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

_ID = r"^[A-Za-z0-9._:#/-]{1,300}$"
_OPTIONEEL_ID = r"^(|[A-Za-z0-9._:#/-]{1,300})$"
_KORT_ID = r"^(|[A-Za-z0-9-]{1,64})$"
_KORT = 300
_LANG = 2000
MAX_STAPPEN = 60
MAX_LIJST = 30


class _Vorm(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Status(str, Enum):
    concept = "concept"              # nog niet beoordeeld, of gewijzigd na het accorderen
    geaccordeerd = "geaccordeerd"    # de jurist is akkoord met dit scenario


class Soort(str, Enum):
    """De soort van een stap: iemand doet iets, er gebeurt iets, of er verstrijkt tijd."""
    handeling = "handeling"
    gebeurtenis = "gebeurtenis"
    tijdsverloop = "tijdsverloop"


class Effect(str, Enum):
    """Wat een rechtsfeit met een rechtsbetrekking doet; de grondslag is de relatie met dezelfde naam."""
    ontstaat = "ontstaat"
    wijzigt = "wijzigt"
    eindigt = "eindigt"


#: Het type uit de relatiecatalogus (`jas_relaties.RELATIETYPEN`) dat bij elk effect hoort.
RELATIETYPE: dict[Effect, str] = {Effect.ontstaat: "creeert", Effect.wijzigt: "wijzigt", Effect.eindigt: "beeindigt"}


class Herkomst(str, Enum):
    jurist = "jurist"
    lex = "lex"


class Verwijzing(_Vorm):
    """Een begrip of markering van de analyse."""
    soort: Literal["begrip", "markering"]
    id: str = Field(pattern=_ID)


class Bron(_Vorm):
    """Een bron bij een stap of rechtsbetrekking: een bronselectie van het werkgebied, of een markering."""
    soort: Literal["bronselectie", "markering"]
    id: str = Field(pattern=_ID)


class Rechtsbetrekking(_Vorm):
    """Een rechtsbetrekking die in een toestand geldt. Met een `verwijzing` is ze geanalyseerd; zonder is ze vrije tekst,
    met de stand *nog niet geanalyseerd*. De stand leidt de api af, de client zet hem niet."""
    tekst: str = Field(default="", max_length=_KORT)
    verwijzing: Verwijzing | None = None
    bronnen: list[Bron] = Field(default_factory=list, max_length=MAX_LIJST)

    @model_validator(mode="after")
    def _iets(self) -> "Rechtsbetrekking":
        self.tekst = self.tekst.strip()
        if not self.tekst and self.verwijzing is None:
            raise ValueError("een rechtsbetrekking heeft tekst of een verwijzing naar een begrip of markering")
        return self


class Grondslag(_Vorm):
    """De relatie uit de catalogus die het rechtsgevolg draagt (`R…`, uit de annotatie)."""
    relatie_id: str = Field(pattern=r"^R[0-9a-f]{16}$")


class Rechtsgevolg(_Vorm):
    effect: Effect
    rechtsbetrekking: Rechtsbetrekking
    grondslag: Grondslag | None = None


class Rechtsfeit(_Vorm):
    """De gebeurtenis als rechtsfeit, zodra de analyse het heeft: de markering, het begrip, of allebei."""
    markering_id: str = Field(default="", pattern=_OPTIONEEL_ID)
    begrip_id: str = Field(default="", pattern=_OPTIONEEL_ID)


class Buiten(_Vorm):
    """Deze gebeurtenis valt buiten het werkgebied: een expliciete keuze, met de reden (M02 §3.3.4)."""
    reden: str = Field(min_length=1, max_length=_LANG)


class Stap(_Vorm):
    """Eén stap van het scenario. Zonder `id` is hij nieuw; met het id van een bestaande stap blijft hij die stap
    (de koppeling met een deelvraag hangt eraan)."""
    id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9-]{1,64}$")
    gebeurtenis: str = Field(min_length=1, max_length=_KORT)
    moment: str = Field(default="", max_length=_KORT)
    soort: Soort = Soort.gebeurtenis
    rechtsfeit: Rechtsfeit | None = None
    toestand_voor: list[Rechtsbetrekking] = Field(default_factory=list, max_length=MAX_LIJST)
    toestand_na: list[Rechtsbetrekking] = Field(default_factory=list, max_length=MAX_LIJST)
    rechtsgevolgen: list[Rechtsgevolg] = Field(default_factory=list, max_length=MAX_LIJST)
    bronnen: list[Bron] = Field(default_factory=list, max_length=MAX_LIJST)
    buiten_werkgebied: Buiten | None = None
    toelichting: str = Field(default="", max_length=_LANG)

    @field_validator("gebeurtenis")
    @classmethod
    def _g(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("een stap heeft een gebeurtenis")
        return " ".join(v.split())


class Rechtssubject(_Vorm):
    """Vanuit wie het scenario geschreven is: de rol ("de aanvrager"), met een verzonnen naam die als voorbeeld
    herkenbaar is."""
    rol: str = Field(default="", max_length=200)
    naam: str = Field(default="", max_length=200)


class ScenarioInhoud(_Vorm):
    naam: str = Field(min_length=1, max_length=200)
    #: Het praktijkvoorbeeld van het werkgebied waaruit het scenario komt (G7); leeg = nog niet gekozen.
    praktijkvoorbeeld_id: str = Field(default="", pattern=_KORT_ID)
    happy: bool = False
    #: Bij een variant: het scenario waarvan het afwijkt, en wat er anders is.
    variant_van: str = Field(default="", pattern=_KORT_ID)
    afwijking: str = Field(default="", max_length=_LANG)
    rechtssubject: Rechtssubject = Field(default_factory=Rechtssubject)
    stappen: list[Stap] = Field(default_factory=list, max_length=MAX_STAPPEN)
    toelichting: str = Field(default="", max_length=_LANG)

    @field_validator("naam")
    @classmethod
    def _naam(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("een scenario heeft een naam")
        return v.strip()

    @model_validator(mode="after")
    def _vorm(self) -> "ScenarioInhoud":
        if self.happy and self.variant_van:
            raise ValueError("het happy scenario is geen variant van een ander scenario")
        ids = [s.id for s in self.stappen if s.id]
        if len(ids) != len(set(ids)):
            raise ValueError("elke stap komt één keer voor")
        return self


class ScenarioAanmaak(_Vorm):
    inhoud: ScenarioInhoud
    herkomst: Herkomst = Herkomst.jurist


class ScenarioWijziging(_Vorm):
    verwachte_revisie: int = Field(ge=1)
    inhoud: ScenarioInhoud


class Volgorde(_Vorm):
    """De scenario's van gangbaar naar zeldzaam: alle ids van het werkgebied, in de nieuwe volgorde. De volgorde is
    geen inhoud van een scenario: ze verandert geen revisie en geen status, wel de audit."""
    ids: list[str] = Field(min_length=1, max_length=200)


class Besluit(_Vorm):
    verwachte_revisie: int = Field(ge=1)
    reden: str = Field(default="", max_length=_LANG, validation_alias=AliasChoices("reden", "motivering"))


# --- 3c en 4a: de signalen en het naspelen (G10e, plan methode-gaten fase 2e) ------------------------------------

class SignaalSoort(str, Enum):
    """De signalen van 3c (`scenario_controle.signalen`), en *opnieuw naspelen* (K4)."""
    begrip_zonder_stap = "begrip_zonder_stap"            # een begrip op een rechtsbetrekking of rechtsfeit, in geen stap
    vervangen_begrip = "vervangen_begrip"                # een stap noemt een begrip dat vervangen is
    rechtsfeit_zonder_bron = "rechtsfeit_zonder_bron"    # een stap met een rechtsfeit, maar zonder bron
    opnieuw_naspelen = "opnieuw_naspelen"                # het scenario veranderde na de laatste naspeling


#: Over deze signalen beslist de jurist (*hoort er niet in*); *opnieuw naspelen* verdwijnt alleen door na te spelen.
BESLISBAAR = frozenset({SignaalSoort.begrip_zonder_stap, SignaalSoort.vervangen_begrip,
                        SignaalSoort.rechtsfeit_zonder_bron})


class SignaalBesluit(_Vorm):
    """*Hoort er niet in*: het signaal met deze sleutel verdwijnt, met de reden."""
    sleutel: str = Field(min_length=3, max_length=200, pattern=r"^[a-z_]+:[A-Za-z0-9._:#/-]{1,190}$")
    reden: str = Field(min_length=1, max_length=_LANG)

    @field_validator("reden")
    @classmethod
    def _reden(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("een besluit heeft een reden")
        return v.strip()


class Oordeel(str, Enum):
    klopt = "klopt"
    klopt_niet = "klopt_niet"
    onduidelijk = "onduidelijk"


class StapOordeel(_Vorm):
    """Het oordeel over één stap bij het naspelen. `onduidelijk` vraagt een reden (een twijfel zonder reden is niets om
    op te pakken); `klopt_niet` maakt een open punt aan de stap, met de reden in de vraag. De stap staat in de body: zo
    blijft het pad kort genoeg voor de allowlist van de werkplek (`isWerkgebiedRoute`, hoogstens zes segmenten)."""
    stap_id: str = Field(min_length=1, max_length=64)
    oordeel: Oordeel
    reden: str = Field(default="", max_length=_LANG)

    @model_validator(mode="after")
    def _reden(self) -> "StapOordeel":
        self.reden = self.reden.strip()
        if self.oordeel is Oordeel.onduidelijk and not self.reden:
            raise ValueError("bij onduidelijk hoort een reden")
        return self
