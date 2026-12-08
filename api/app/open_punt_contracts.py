"""Wirecontract voor open punten (L-X-1 uit de lessen van Termijnen; ADR-018 §6; skill `afleidingsregels.md`,
*Wat open blijft*).

Een open punt is wat een analyse niet stil mag beslissen: een interpretatiekeuze, ontbrekend uitvoeringsbeleid, een
onderzoekspunt of een gat in de annotatie. Het hoort bij het werkgebied en hangt aan een of meer regels, gevallen,
markeringen, begrippen of deelvragen: één keuze kan meer regels raken (lezing C van art. 72 Mbw raakt er twee).

De vorm komt uit de skill: de soort, waar het aan hangt, de lezingen met hun grondslag, de keuze en wie die maakte, en
wat nog getoetst moet worden. De methode van de keuze (teleologisch, wetshistorisch, systematisch, grammaticaal) komt
uit ADR-018 §6. De codes van de soorten staan hier, hun namen in de skill; `tests/test_open_punten.py` houdt beide
gelijk (zoals de klassennamen in `jas_klassen.py`).

Lex signaleert en legt lezingen voor; de jurist kiest (`Besluit`, een eigen route die het agent-token niet mag).

De onderbouwing van een lezing (G12, plan methode-gaten fase 5, 5d) is wat iemand vond in de wetsgeschiedenis, de
rechtspraak, het beleid of de literatuur: een `Interpretatiebron` met de letterlijke passage en wie het vond. Ze komt er
alleen bij via `OnderbouwingInvoer` (een eigen route die alleen toevoegt, en die het agent-token wel mag): een
onderbouwing is geen beslissing.
"""
from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_serializer, model_validator

from .begrip_contracts import GeciteerdeBron

_ID = r"^[A-Za-z0-9._:#/-]{1,300}$"


class Soort(str, Enum):
    """De vier soorten uit de skill (*Wat open blijft*), in die volgorde."""
    interpretatiekeuze = "interpretatiekeuze"
    ontbrekend_uitvoeringsbeleid = "ontbrekend_uitvoeringsbeleid"
    onderzoekspunt = "onderzoekspunt"
    gat_in_de_annotatie = "gat_in_de_annotatie"


#: De naam van elke soort zoals de skill hem schrijft; de drift-test leest de skill en vergelijkt.
SOORT_NAMEN: dict[Soort, str] = {
    Soort.interpretatiekeuze: "interpretatiekeuze",
    Soort.ontbrekend_uitvoeringsbeleid: "ontbrekend uitvoeringsbeleid",
    Soort.onderzoekspunt: "onderzoekspunt",
    Soort.gat_in_de_annotatie: "gat in de annotatie",
}


class Status(str, Enum):
    open = "open"                  # nog geen keuze
    gekozen = "gekozen"            # de jurist koos een lezing (of: legde vast hoe het verder gaat)
    getoetst = "getoetst"          # gekozen, en alles wat getoetst moest worden is getoetst
    # Bij ontbrekend uitvoeringsbeleid: de jurist stelde vast dat het beleid ontbreekt, en het punt gaat naar de
    # beleidsverantwoordelijken (M01 stap 5). Dat is geen keuze, dus ook niet *gekozen* (e2e-run 20 nov 2026, B5).
    # Bij een interpretatiekeuze: de keuze is gemaakt en gaat naar het beleid of de wetgever, zodat die haar vastlegt
    # of de wet aanpast (M02 §3.5.2a en §3.7; plan lessen Termijnen §10, B9).
    gesignaleerd = "gesignaleerd"


class Uitkomst(str, Enum):
    """Wat het besluit is. `gesignaleerd` kan bij ontbrekend uitvoeringsbeleid en bij een interpretatiekeuze (B9)."""
    gekozen = "gekozen"
    gesignaleerd = "gesignaleerd"


class Methode(str, Enum):
    """De interpretatiemethode van een keuze (ADR-018 §6)."""
    grammaticaal = "grammaticaal"
    systematisch = "systematisch"
    wetshistorisch = "wetshistorisch"
    teleologisch = "teleologisch"


class Bronsoort(str, Enum):
    """Waaraan een punt nog getoetst moet worden ("niet getoetst aan de memorie van toelichting")."""
    wettekst = "wettekst"
    wetsgeschiedenis = "wetsgeschiedenis"          # memorie van toelichting, nota's, Kamerstukken
    jurisprudentie = "jurisprudentie"
    beleid = "beleid"                              # beleidsregels, Leidraad, besluiten
    kennisgroepstandpunt = "kennisgroepstandpunt"
    uitvoeringspraktijk = "uitvoeringspraktijk"
    literatuur = "literatuur"


class Aanhaking(BaseModel):
    """Waar het punt aan hangt. `geval` alleen bij een regel: het label van de rij. `werkgebied` is het werkgebied zelf:
    een onderzoekspunt bij de bronselectie van een werkgebied zonder deelvragen (de analysevraag). `rol` alleen bij een
    markering: het verband uit de catalogus (`verwacht`, de rol zoals het diagram haar noemt) dat de tekst volgens dit
    punt niet draagt; een besloten gat in de annotatie met een rol telt in de maat per bepaling niet meer als gat (skill
    relaties.md §Een gat afhandelen). `stap` is een stap van een juridisch scenario (`st-…`, G10e: een stap die bij het
    naspelen niet klopt); `scenario` noemt dan het scenario waarin hij staat, en alleen dan."""
    model_config = ConfigDict(extra="ignore")

    soort: Literal["regel", "geval", "markering", "begrip", "deelvraag", "werkgebied", "stap"]
    id: str = Field(pattern=_ID)
    geval: str = Field(default="", max_length=80)
    rol: str = Field(default="", max_length=200)
    scenario: str = Field(default="", max_length=64)

    @model_validator(mode="after")
    def _geval(self) -> "Aanhaking":
        if self.soort == "geval" and not self.geval.strip():
            raise ValueError("een geval noemt het label van de rij")
        if self.soort != "geval" and self.geval:
            raise ValueError("alleen een geval heeft een label")
        if self.rol and self.soort != "markering":
            raise ValueError("alleen een markering heeft een rol")
        if (self.soort == "stap") != bool(self.scenario):
            raise ValueError("een stap noemt zijn scenario, en alleen een stap")
        return self

    @model_serializer(mode="wrap")
    def _zonder_leeg_scenario(self, handler):
        # Een aanhaking die geen stap is, blijft byte-gelijk aan die van vóór dit veld (geen revisie bij een gelijke PATCH).
        uit = handler(self)
        if not uit.get("scenario"):
            uit.pop("scenario", None)
        return uit


class Grondslag(BaseModel):
    """Waar een lezing op rust: een markering, een bepaling (bron-IRI), een begrip, of een stuk naast de wet."""
    model_config = ConfigDict(extra="ignore")

    soort: Literal["markering", "bron", "begrip", "stuk"]
    id: str = Field(pattern=_ID)
    label: str = Field(default="", max_length=300)


#: Zoveel bronnen draagt één lezing (of het punt zelf) hoogstens.
MAX_ONDERBOUWING = 50


class Onderbouwing(GeciteerdeBron):
    """Eén vondst bij een lezing, zoals ze bewaard is: de bron met haar passage, wie het vond en wanneer. `door` en `op`
    zet de api (`lex` bij het agent-token, anders `jurist`), nooit de client van de route."""
    door: Literal["lex", "jurist"] = "jurist"
    op: str = Field(default="", max_length=40)


def _zonder_lege_onderbouwing(uit: dict) -> dict:
    # Een lezing of punt zonder onderbouwing blijft byte-gelijk aan die van vóór dit veld (geen revisie bij een gelijke PATCH).
    if not uit.get("onderbouwing"):
        uit.pop("onderbouwing", None)
    return uit


class Lezing(BaseModel):
    model_config = ConfigDict(extra="ignore")

    label: str = Field(min_length=1, max_length=20)              # "A", "B", "C"
    omschrijving: str = Field(min_length=1, max_length=4000)
    grondslag: list[Grondslag] = Field(default_factory=list, max_length=20)
    #: Wat de lezing onderbouwt (G12). Alleen de route `…/onderbouwing` zet het; een PATCH neemt het over per label.
    onderbouwing: list[Onderbouwing] = Field(default_factory=list, max_length=MAX_ONDERBOUWING)

    @model_serializer(mode="wrap")
    def _zonder_leeg(self, handler):
        return _zonder_lege_onderbouwing(handler(self))


class TeToetsen(BaseModel):
    model_config = ConfigDict(extra="ignore")

    bronsoort: Bronsoort
    omschrijving: str = Field(default="", max_length=2000)       # "de MvT bij art. 9 lid 5"
    getoetst: bool = False
    uitkomst: str = Field(default="", max_length=4000)           # wat de toets opleverde

    @model_validator(mode="after")
    def _uitkomst(self) -> "TeToetsen":
        if self.getoetst and not self.uitkomst.strip():
            raise ValueError("een getoetst punt zegt wat de toets opleverde")
        return self


class OpenPuntInhoud(BaseModel):
    """Wat de jurist (of Lex als voorstel) vastlegt. De keuze zelf staat hier niet: die gaat via `Besluit`."""
    model_config = ConfigDict(extra="ignore")

    soort: Soort
    vraag: str = Field(min_length=1, max_length=2000)            # wat open is, als vraag of in één zin
    hangt_aan: list[Aanhaking] = Field(min_length=1, max_length=40)
    lezingen: list[Lezing] = Field(default_factory=list, max_length=10)
    te_toetsen: list[TeToetsen] = Field(default_factory=list, max_length=20)
    toelichting: str = Field(default="", max_length=8000)
    #: Een vondst die over het punt gaat maar niet over één lezing (G12), en de onderbouwing van een lezing die verdween.
    onderbouwing: list[Onderbouwing] = Field(default_factory=list, max_length=MAX_ONDERBOUWING)

    @model_serializer(mode="wrap")
    def _zonder_leeg(self, handler):
        return _zonder_lege_onderbouwing(handler(self))

    @field_validator("lezingen")
    @classmethod
    def _labels(cls, v: list[Lezing]) -> list[Lezing]:
        labels = [x.label.strip() for x in v]
        if len(set(labels)) != len(labels):
            raise ValueError("de labels van de lezingen zijn uniek")
        return v

    @model_validator(mode="after")
    def _keuze_heeft_lezingen(self) -> "OpenPuntInhoud":
        if self.soort == Soort.interpretatiekeuze and len(self.lezingen) < 2:
            raise ValueError("een interpretatiekeuze heeft ten minste twee lezingen")
        return self


class OpenPuntAanmaak(BaseModel):
    inhoud: OpenPuntInhoud
    herkomst: Literal["lex", "import", "jurist", "regelspecialist"] = "jurist"


class Revisie(BaseModel):
    """De basis van elke wijziging. Een onbekend veld is een 422: een besluit met `besluit` en `reden` in plaats van
    `gekozen` en `motivering` deed anders stil niets (e2e-run 20 nov 2026, B5)."""
    model_config = ConfigDict(extra="forbid")

    verwachte_revisie: int = Field(ge=1)


class OpenPuntWijziging(Revisie):
    inhoud: OpenPuntInhoud


class Besluit(Revisie):
    """De keuze van de jurist. Bij een punt met lezingen is `gekozen` het label van een lezing; zonder lezingen (een
    onderzoekspunt, een gat) is de `motivering` hoe het verder gaat. `gekozen` leeg en `motivering` leeg heropent een
    besloten punt; op een punt dat open is, is dat een 422. Bij ontbrekend uitvoeringsbeleid zegt `uitkomst` of het
    beleid gevonden is (`gekozen`) of ontbreekt (`gesignaleerd`)."""
    gekozen: str = Field(default="", max_length=20)
    motivering: str = Field(default="", max_length=4000)
    methode: Methode | None = None
    uitkomst: Uitkomst | None = None
    #: Aan wie een gesignaleerd punt gaat (B9): de beleidsverantwoordelijken of de wetgever. Bij ontbrekend
    #: uitvoeringsbeleid is dat het beleid; bij een gesignaleerde interpretatiekeuze is het verplicht.
    geadresseerde: Literal["", "beleid", "wetgever"] = ""
    #: De vorm die het ontbrekende beleid nodig heeft (G2; M01 h.5 §5.5.3): een beleidsregel of een intern document. Een
    #: werkinstructie is uitdrukkelijk geen beleid en dus geen keuze. Alleen bij ontbrekend uitvoeringsbeleid dat je
    #: signaleert; leeg is "nog niet gezegd".
    vorm: Literal["", "beleidsregel", "intern_document"] = ""


#: Aan wie een open punt wordt opgeleverd (G2): het beleid, de wetgever, of niemand buiten het team (`intern`).
GEADRESSEERDEN = ("beleid", "wetgever", "intern")


class Omhangen(Revisie):
    """Waar het punt aan hangt, en verder niets (A2): na een vervanging naar de opvolger, per geval. De rest van de
    inhoud en de keuze blijven staan."""
    hangt_aan: list[Aanhaking] = Field(min_length=1, max_length=40)


class OnderbouwingInvoer(BaseModel):
    """Wat de route `…/onderbouwing` toevoegt (G12): bronnen met hun passage bij één lezing, of met `lezing` leeg bij
    het punt zelf. Zonder `verwachte_revisie`: toevoegen gaat niet verloren als er intussen iets anders veranderde, en
    Lex hoeft niet op een revisie te wachten. Geeft de client er wel een, dan geldt hij (412). De keuze, de status en
    `te_toetsen` raakt dit niet: afvinken blijft de PATCH van de jurist."""
    model_config = ConfigDict(extra="forbid")

    lezing: str = Field(default="", max_length=20)
    bronnen: list[GeciteerdeBron] = Field(min_length=1, max_length=20)
    verwachte_revisie: int | None = Field(default=None, ge=1)
