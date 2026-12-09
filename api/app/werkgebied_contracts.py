"""Wirecontract voor werkgebieden (spoor D, levering 1)."""
from __future__ import annotations

import re
from enum import Enum
from typing import Literal

from bronmodel.connectors import NAMEN as CONNECTOR_NAMEN
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import jas_startactiviteiten as startactiviteiten, tooi


class Status(str, Enum):
    in_voorbereiding = "in_voorbereiding"
    actief = "actief"
    afgerond = "afgerond"


class Bereik(str, Enum):
    node = "node"                      # alleen deze bronnode
    onderliggend = "onderliggend"      # deze bronnode met alles eronder (standaard: het hele artikel)


class Rol(str, Enum):
    analyseren = "analyseren"          # de elementen horen bij de werkvoorraad
    context = "context"                # ondersteunt (bv. een definitie), geen werkvoorraad


_DATUM = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _peildatum(v: str | None) -> str | None:
    if v in (None, ""):
        return None
    if not _DATUM.match(v):
        raise ValueError("peildatum als JJJJ-MM-DD")
    return v


class DeelvraagSoort(str, Enum):
    """G17 (M02 §3.3.2 d): draagt de deelvraag direct bij aan de analysevraag, of gaat ze over het begrippenkader
    eromheen? Een deelvraag over het begrippenkader hoeft geen gebeurtenis uit een scenario te hebben (K5)."""
    direct = "direct"
    begrippenkader = "begrippenkader"


MAX_ONDERWERP = 100
_STAP_ID = r"^st-[0-9a-f]{1,61}$"


def _onderwerp(v: str | None) -> str | None:
    return None if v is None else " ".join(v.split())


class DeelvraagBijAanmaken(BaseModel):
    """Een deelvraag die bij het samenstellen al gekozen is: actief, met wie hem bedacht."""

    vraag: str = Field(min_length=1, max_length=1000)
    herkomst: Literal["analist", "lex"] = "analist"
    soort: DeelvraagSoort = DeelvraagSoort.direct
    onderwerp: str = Field(default="", max_length=MAX_ONDERWERP)

    @field_validator("onderwerp")
    @classmethod
    def _o(cls, v: str) -> str:
        return _onderwerp(v) or ""

    @field_validator("vraag")
    @classmethod
    def _v(cls, v: str) -> str:
        return _vraag(v)


class RegelingKeuze(BaseModel):
    """Eén regeling van het zoekbereik van een werkgebied."""
    bwb_id: str = Field(pattern=r"^BWB[RV]\d+$")
    label: str = Field(default="", max_length=300)


def _regelingen(v: list[RegelingKeuze] | None) -> list[RegelingKeuze] | None:
    """Elke regeling één keer, in de volgorde van de keuze."""
    if v is None:
        return None
    uniek: dict[str, RegelingKeuze] = {}
    for r in v:
        uniek.setdefault(r.bwb_id, r)
    return list(uniek.values())


class Praktijkvoorbeeld(BaseModel):
    """Eén praktijkvoorbeeld (G7, activiteit 1b). Zonder `id` is het nieuw; met het id van een bestaand voorbeeld blijft
    het dat voorbeeld (een scenario verwijst ernaar). De volgorde van de lijst is die van gangbaar naar zeldzaam."""
    model_config = ConfigDict(extra="forbid")
    id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9-]{1,64}$")
    tekst: str = Field(min_length=1, max_length=4000)

    @field_validator("tekst")
    @classmethod
    def _tekst(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("een praktijkvoorbeeld heeft tekst")
        return v.strip()


def _voorbeelden(v: list[Praktijkvoorbeeld] | None) -> list[Praktijkvoorbeeld] | None:
    if v is not None and len({x.id for x in v if x.id}) != len([x for x in v if x.id]):
        raise ValueError("elk praktijkvoorbeeld komt één keer voor")
    return v


class ActiviteitenKeuze(BaseModel):
    """Startactiviteit c (G8): de set activiteiten die de jurist koos, met per afwijking van het advies een reden.
    Het advies volgt uit de aanleiding (`jas_startactiviteiten.advies`); Lex kiest niet."""
    model_config = ConfigDict(extra="forbid")
    gekozen: list[str] = Field(default_factory=list, max_length=len(startactiviteiten.ACTIVITEIT_CODES))
    redenen: dict[str, str] = Field(default_factory=dict)

    @field_validator("gekozen")
    @classmethod
    def _bekend(cls, v: list[str]) -> list[str]:
        onbekend = [c for c in v if c not in startactiviteiten.ACTIVITEIT_CODES]
        if onbekend:
            raise ValueError(f"onbekende activiteit: {', '.join(onbekend)}")
        return [c for c in startactiviteiten.ACTIVITEIT_CODES if c in v]

    @field_validator("redenen")
    @classmethod
    def _redenen(cls, v: dict[str, str]) -> dict[str, str]:
        if any(c not in startactiviteiten.ACTIVITEIT_CODES for c in v):
            raise ValueError("een reden hoort bij een activiteit van de methode")
        if any(len(r) > 1000 for r in v.values()):
            raise ValueError("een reden is hoogstens 1000 tekens")
        return {c: " ".join(r.split()) for c, r in v.items() if r.strip()}


def _aanleiding_code(v: str) -> str:
    v = v.strip()
    if v and v not in {a["code"] for a in startactiviteiten.AANLEIDINGEN}:
        raise ValueError("onbekende aanleiding: kies een code uit de startactiviteiten")
    return v


def _doel_codes(v: list[str]) -> list[str]:
    codes = [d["code"] for d in startactiviteiten.DOELEN]
    onbekend = [c for c in v if c not in codes]
    if onbekend:
        raise ValueError(f"onbekend doel: {', '.join(onbekend)}")
    return [c for c in codes if c in v]


def _typologie(v: str) -> str:
    v = v.strip()
    if v and v not in {t["code"] for t in startactiviteiten.TYPOLOGIEEN}:
        raise ValueError("onbekende typologie: kies een code uit de startactiviteiten")
    return v


def toets_activiteiten(keuze: "ActiviteitenKeuze | None", aanleiding_code: str) -> None:
    """Elke afwijking van het advies bij deze aanleiding draagt een reden (422 anders). Zonder advies geen eis."""
    if keuze is None:
        return
    zonder = [c for c in startactiviteiten.afwijkingen(keuze.gekozen, aanleiding_code) if not keuze.redenen.get(c)]
    if zonder:
        raise ValueError(f"geef een reden bij de afwijking van het advies: {', '.join(zonder)}")


class WerkgebiedInvoer(BaseModel):
    naam: str = Field(min_length=1, max_length=200)
    analysevraag: str = Field(default="", max_length=4000)
    afbakening: str = Field(default="", max_length=4000)
    # Startactiviteit a (Leidraad §2.2) en een praktijkvoorbeeld (activiteit 1b); vrije tekst – een keuze
    # uit de vaste lijst staat er als haar omschrijving in.
    aanleiding: str = Field(default="", max_length=4000)
    context: str = Field(default="", max_length=4000)
    doel: str = Field(default="", max_length=4000)
    praktijkvoorbeeld: str = Field(default="", max_length=4000)
    # G7: meer voorbeelden, van gangbaar naar zeldzaam. Gaat voor `praktijkvoorbeeld` als beide er zijn.
    praktijkvoorbeelden: list[Praktijkvoorbeeld] = Field(default_factory=list, max_length=20)
    # De gebeurtenis in de term van de wet (zoekvragen a–d); leeg = nog niet gekozen.
    gebeurtenis: str = Field(default="", max_length=200)
    # Het zoekbereik: de regelingen waarin de bronselectie zoekt.
    regelingen: list[RegelingKeuze] = Field(default_factory=list, max_length=20)
    # Spoor I6: een TOOI-thema uit tooitop (`tooi.themas`), of leeg.
    thema: str = Field(default="", max_length=200)
    # G8: de codes van startactiviteit a en b naast de tekst; leeg = niet gekozen.
    aanleiding_code: str = Field(default="", max_length=64)
    doel_codes: list[str] = Field(default_factory=list, max_length=20)
    typologie: str = Field(default="", max_length=64)
    # Startactiviteit c, gekozen op de vraagkaart van het samenstellen (9 dec 2026); een afwijking van het advies bij
    # de aanleiding draagt een reden, net als bij een wijziging.
    activiteiten: ActiviteitenKeuze | None = None
    peildatum: str | None = None
    # Gezet door graph-qa bij het samenstellen in het gesprek: maak is dan idempotent op deze id.
    intake_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9-]{1,64}$")
    # Het gesprek waarin Lex het werkgebied samenstelde: de api koppelt het eraan, als het van de aanmaker is en nog los
    # staat (15 nov 2026). Zo hangt het niet af van de werkplek in de browser. Wordt niet bij het werkgebied bewaard.
    gesprek_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9-]{1,64}$")
    deelvragen: list[DeelvraagBijAanmaken] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _activiteiten(self) -> "WerkgebiedInvoer":
        toets_activiteiten(self.activiteiten, self.aanleiding_code)
        return self

    @field_validator("peildatum")
    @classmethod
    def _p(cls, v: str | None) -> str | None:
        return _peildatum(v)

    @field_validator("gebeurtenis")
    @classmethod
    def _g(cls, v: str) -> str:
        return _gebeurtenis(v) or ""

    @field_validator("regelingen")
    @classmethod
    def _r(cls, v: list[RegelingKeuze]) -> list[RegelingKeuze]:
        return _regelingen(v) or []

    @field_validator("naam")
    @classmethod
    def _naam(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("naam is verplicht")
        return v.strip()

    @field_validator("thema")
    @classmethod
    def _t(cls, v: str) -> str:
        return _thema(v)

    @field_validator("aanleiding_code")
    @classmethod
    def _ac(cls, v: str) -> str:
        return _aanleiding_code(v)

    @field_validator("doel_codes")
    @classmethod
    def _dc(cls, v: list[str]) -> list[str]:
        return _doel_codes(v)

    @field_validator("typologie")
    @classmethod
    def _ty(cls, v: str) -> str:
        return _typologie(v)


def _gebeurtenis(v: str | None) -> str | None:
    """Eén term of korte woordgroep, op één regel ("kwijtschelding", "uitstel van betaling")."""
    return " ".join(v.split()) if v is not None else None


def _thema(v: str) -> str:
    v = v.strip()
    if v and v not in tooi.themas():
        raise ValueError("onbekend thema: kies een thema uit de TOOI-thesaurus tooitop")
    return v


class WerkgebiedWijziging(BaseModel):
    verwachte_revisie: int = Field(ge=1)
    naam: str | None = Field(default=None, min_length=1, max_length=200)
    analysevraag: str | None = Field(default=None, max_length=4000)
    afbakening: str | None = Field(default=None, max_length=4000)
    aanleiding: str | None = Field(default=None, max_length=4000)
    context: str | None = Field(default=None, max_length=4000)
    doel: str | None = Field(default=None, max_length=4000)
    praktijkvoorbeeld: str | None = Field(default=None, max_length=4000)
    # G7: de hele lijst in de nieuwe volgorde (vervangt hem); `praktijkvoorbeeld` alleen zet de tekst van de eerste.
    praktijkvoorbeelden: list[Praktijkvoorbeeld] | None = Field(default=None, max_length=20)
    gebeurtenis: str | None = Field(default=None, max_length=200)
    regelingen: list[RegelingKeuze] | None = Field(default=None, max_length=20)
    thema: str | None = Field(default=None, max_length=200)
    aanleiding_code: str | None = Field(default=None, max_length=64)
    doel_codes: list[str] | None = Field(default=None, max_length=20)
    typologie: str | None = Field(default=None, max_length=64)
    # Startactiviteit c: de set van de jurist; `null` haalt haar weg (dan geldt weer alleen het advies).
    activiteiten: ActiviteitenKeuze | None = None
    peildatum: str | None = None
    status: Status | None = None
    # ADR-013: de standaard van het menu *Bronnen en tools* voor gesprekken in dit werkgebied; `null` = de beheerder.
    standaard_connectors: list[Literal[CONNECTOR_NAMEN]] | None = Field(default=None, max_length=8)  # type: ignore[valid-type]

    @field_validator("regelingen")
    @classmethod
    def _r(cls, v: list[RegelingKeuze] | None) -> list[RegelingKeuze] | None:
        return _regelingen(v)

    @field_validator("thema")
    @classmethod
    def _t(cls, v: str | None) -> str | None:
        return _thema(v) if v is not None else None

    @field_validator("aanleiding_code")
    @classmethod
    def _ac(cls, v: str | None) -> str | None:
        return _aanleiding_code(v) if v is not None else None

    @field_validator("doel_codes")
    @classmethod
    def _dc(cls, v: list[str] | None) -> list[str] | None:
        return _doel_codes(v) if v is not None else None

    @field_validator("typologie")
    @classmethod
    def _ty(cls, v: str | None) -> str | None:
        return _typologie(v) if v is not None else None

    @field_validator("praktijkvoorbeelden")
    @classmethod
    def _pv(cls, v: list[Praktijkvoorbeeld] | None) -> list[Praktijkvoorbeeld] | None:
        return _voorbeelden(v)

    @model_validator(mode="after")
    def _een_van_beide(self) -> "WerkgebiedWijziging":
        if self.praktijkvoorbeeld is not None and self.praktijkvoorbeelden is not None:
            raise ValueError("geef praktijkvoorbeeld of praktijkvoorbeelden, niet allebei")
        return self

    @field_validator("gebeurtenis")
    @classmethod
    def _g(cls, v: str | None) -> str | None:
        return _gebeurtenis(v)

    @field_validator("peildatum")
    @classmethod
    def _p(cls, v: str | None) -> str | None:
        return _peildatum(v)


class BronselectieInvoer(BaseModel):
    """Een bepaling toevoegen: via de bron-IRI, of via regeling + artikel (+ lid)."""

    verwachte_revisie: int = Field(ge=1)
    bron_iri: str = ""
    bwb_id: str = ""
    artikel: str = ""
    lid: str = ""
    bereik: Bereik = Bereik.onderliggend
    rol: Rol = Rol.analyseren
    reden: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def _doel(self) -> BronselectieInvoer:
        if not self.bron_iri and not (self.bwb_id and self.artikel):
            raise ValueError("geef een bron_iri, of een bwb_id met artikel")
        return self


class BronselectieWijziging(BaseModel):
    verwachte_revisie: int = Field(ge=1)
    rol: Rol | None = None
    reden: str | None = Field(default=None, max_length=2000)


# --- Deelvragen (vervolg op F, open keuze 4: optioneel) ---------------------------------------------

class DeelvraagStatus(str, Enum):
    actief = "actief"                  # hoort bij de analyse; de dekkingscheck meet ertegen
    voorgesteld = "voorgesteld"        # een voorstel van Lex, nog niet overgenomen
    afgewezen = "afgewezen"            # Lex stelt hem niet opnieuw voor
    vervangen = "vervangen"            # een overgenomen verbetering van Lex nam haar plek in (`vervangt`)


def _vraag(v: str) -> str:
    v = " ".join(v.split())
    if not v:
        raise ValueError("vraag is verplicht")
    return v


class DeelvraagNieuw(BaseModel):
    """Een nieuwe deelvraag met haar soort en onderwerp (G17). Een kale tekst mag ook: dan is ze `direct`, zonder
    onderwerp."""
    model_config = ConfigDict(extra="forbid")

    vraag: str = Field(min_length=1, max_length=1000)
    soort: DeelvraagSoort = DeelvraagSoort.direct
    onderwerp: str = Field(default="", max_length=MAX_ONDERWERP)

    @field_validator("vraag")
    @classmethod
    def _v(cls, v: str) -> str:
        return _vraag(v)

    @field_validator("onderwerp")
    @classmethod
    def _o(cls, v: str) -> str:
        return _onderwerp(v) or ""


def _nieuw(v: str | DeelvraagNieuw) -> DeelvraagNieuw:
    return v if isinstance(v, DeelvraagNieuw) else DeelvraagNieuw(vraag=v)


class DeelvraagTekst(BaseModel):
    """Een wijziging in de bewerkstand: de tekst, en (G17) de soort en het onderwerp als ze meekomen."""
    id: str = Field(min_length=1, max_length=64)
    vraag: str = Field(min_length=1, max_length=1000)
    soort: DeelvraagSoort | None = None
    onderwerp: str | None = Field(default=None, max_length=MAX_ONDERWERP)

    @field_validator("vraag")
    @classmethod
    def _v(cls, v: str) -> str:
        return _vraag(v)

    @field_validator("onderwerp")
    @classmethod
    def _o(cls, v: str | None) -> str | None:
        return _onderwerp(v)


class DeelvragenSamen(BaseModel):
    """De bewerkstand opslaan: alles-of-niets, in één revisie. De volgorde ligt vast: verwijderen, wijzigen, nieuw."""

    verwachte_revisie: int = Field(ge=1)
    verwijderen: list[str] = Field(default_factory=list, max_length=100)
    wijzigen: list[DeelvraagTekst] = Field(default_factory=list, max_length=100)
    nieuw: list[str | DeelvraagNieuw] = Field(default_factory=list, max_length=100)

    @field_validator("nieuw")
    @classmethod
    def _n(cls, v: list[str | DeelvraagNieuw]) -> list[DeelvraagNieuw]:
        return [_nieuw(x) for x in v]

    @model_validator(mode="after")
    def _iets(self) -> DeelvragenSamen:
        if not (self.verwijderen or self.wijzigen or self.nieuw):
            raise ValueError("er is niets om op te slaan")
        return self


class DeelvraagWijziging(BaseModel):
    """Tekst of volgorde aanpassen, een voorstel overnemen (`status: actief`) of afwijzen (met reden)."""

    verwachte_revisie: int = Field(ge=1)
    vraag: str | None = Field(default=None, min_length=1, max_length=1000)
    volgorde: int | None = Field(default=None, ge=0, le=1000)
    status: DeelvraagStatus | None = None
    reden: str = Field(default="", max_length=2000)
    #: G17: de soort en het onderwerp (leeg haalt het onderwerp weg).
    soort: DeelvraagSoort | None = None
    onderwerp: str | None = Field(default=None, max_length=MAX_ONDERWERP)
    #: G10d: de stappen (`st-…`) van de scenario's van dit werkgebied waaraan de deelvraag hangt; de lijst vervangt de
    #: koppelingen met stappen. Elke stap staat in een scenario van dit werkgebied (422 `stap_onbekend`).
    stappen: list[str] | None = Field(default=None, max_length=200)
    #: G10d: waarom deze deelvraag geen gebeurtenis nodig heeft; leeg haalt de uitzondering weg.
    buiten_scenario: str | None = Field(default=None, max_length=2000)

    @field_validator("vraag")
    @classmethod
    def _v(cls, v: str | None) -> str | None:
        return None if v is None else _vraag(v)

    @field_validator("onderwerp")
    @classmethod
    def _o(cls, v: str | None) -> str | None:
        return _onderwerp(v)

    @field_validator("buiten_scenario")
    @classmethod
    def _b(cls, v: str | None) -> str | None:
        return None if v is None else v.strip()

    @field_validator("stappen")
    @classmethod
    def _st(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        if any(not re.match(_STAP_ID, x) for x in v):
            raise ValueError("een stap heet st-…")
        return list(dict.fromkeys(v))

    @model_validator(mode="after")
    def _afwijzen(self) -> DeelvraagWijziging:
        if self.status == DeelvraagStatus.afgewezen and not self.reden.strip():
            raise ValueError("afwijzen vraagt een reden")
        if self.status == DeelvraagStatus.vervangen:
            raise ValueError("een deelvraag wordt alleen vervangen door een voorstel over te nemen")
        return self


class DeelvraagVoorstellen(BaseModel):
    """Van graph-qa: Lex splitst de analysevraag. Een voorstel draagt geen revisie; het raakt de scope pas
    als de analist het overneemt."""

    #: Een tekst, of (G17) een tekst met de soort en het onderwerp die Lex voorstelt.
    vragen: list[str | DeelvraagNieuw] = Field(min_length=1, max_length=12)
    model: str = Field(default="", max_length=200)
    # Een verbetering (herformulering of splitsing) van deze actieve deelvraag: overnemen vervangt haar.
    vervangt: str = Field(default="", pattern=r"^[A-Za-z0-9-]{0,64}$")

    @field_validator("vragen", mode="before")
    @classmethod
    def _v(cls, v):
        if not isinstance(v, list):
            return v
        uit = []
        for x in v:
            if isinstance(x, str):
                x = " ".join(x.split())[:1000]
                if x:
                    uit.append(x)
            else:
                uit.append(x)
        return uit

    def items(self) -> list[DeelvraagNieuw]:
        return [_nieuw(x) for x in self.vragen]


class StapDeelvragen(BaseModel):
    """G10d, van de kant van het scenario: de actieve deelvragen waaraan deze stap hangt. De lijst vervangt de
    koppelingen van de stap. De inhoud van het scenario verandert niet: geen revisie, geen status, wel de audit."""
    model_config = ConfigDict(extra="forbid")

    deelvragen: list[str] = Field(default_factory=list, max_length=200)

    @field_validator("deelvragen")
    @classmethod
    def _d(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))
