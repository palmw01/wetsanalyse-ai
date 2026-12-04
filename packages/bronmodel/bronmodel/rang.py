"""De normhiërarchie en het tijdsmodel van een bron (ADR-020): de rang en de geldigheid per brontype.

Dit is de enige plek die de rang vastlegt. Elk brontype uit `extern.BRONTYPEN` heeft er een regel; daarnaast staat het
pseudo-brontype `AFGELEID` (annotaties, begrippen, regels, samenvattingen): geen bron, dus geen rang.

- **De rang** (`Rang`, 1–5) zegt wat een bron mag dragen (`DRAAGT`): alleen de beweringsoort van haar eigen rang. Rang 2
  en 3 staan dus niet in een volgorde tegenover elkaar, en tegen de norm wint niets, omdat alleen rang 1 `recht` draagt.
  `rang(brontype, soort=, scope=)` leidt hem af; `soort` is de `bwb:soort` van een regeling (een beleidsregel of circulaire
  is rang 2), `scope` die van een document. Beide komen uit de rij van de tool, nooit uit de tekst van het model.
- **De geldigheid** (`Geldigheid`) heeft drie toestanden: `geldt` (van, tot), `niet_van_toepassing` (de bron verklaart of
  publiceert, ze heeft alleen een `stand`) en `onbekend`. `geldigheid(brontype, rij)` leidt haar af uit de velden die de
  tool al levert; een datum die een model uit een tekst leest, komt er nooit in.

`BRONTYPEN` blijft de weergavevolgorde van de werkplek; hij is niet de rang.
"""
from __future__ import annotations

from collections.abc import Mapping
from enum import IntEnum
from typing import Any, Literal

from pydantic import BaseModel

from .extern import BRONTYPEN, doc_delen, externe_vindplaats

Beweringsoort = Literal["recht", "toepassing", "uitleg", "volgens_beleid", "context"]
Aard = Literal["geldt", "niet_van_toepassing", "onbekend"]
Op = Literal["ja", "nee", "onbekend"]


class Rang(IntEnum):
    NORM = 1
    GEPUBLICEERD_BELEID = 2
    UITLEG = 3
    INTERN_BELEID = 4
    CONTEXT = 5


#: De naam van een rang in de werkplek (R7): zonder getal.
RANGNAAM: dict[Rang, str] = {
    Rang.NORM: "Norm",
    Rang.GEPUBLICEERD_BELEID: "Gepubliceerd beleid",
    Rang.UITLEG: "Uitleg",
    Rang.INTERN_BELEID: "Intern beleid",
    Rang.CONTEXT: "Context",
}

#: Per rang wat hij draagt, in woorden (ADR-020 §5): de regel in de prompt (`BRONSOORTEN`), de omhulsels van de
#: documenttools en de zin bij een blok in de werkplek komen hieruit. Een wijziging verandert het gedrag van Lex en vraagt
#: een meting (ADR-010). Geen naam van een connector: die staan in het variabele promptdeel.
RANGREGEL: dict[Rang, str] = {
    Rang.NORM: "wat de wet zegt",
    Rang.GEPUBLICEERD_BELEID: "hoe de uitvoering de norm toepast",
    Rang.UITLEG: "hoe de norm wordt uitgelegd of tot stand kwam",
    Rang.INTERN_BELEID: "wat volgens het beleid van de organisatie geldt",
    Rang.CONTEXT: "achtergrond; nooit een vindplaats voor de norm",
}

#: Welke bronnen een rang heeft, in woorden voor de prompt, zonder connectornamen.
RANGBRONNEN: dict[Rang, str] = {
    Rang.NORM: "de wettekst, ook een toestand van overheid.nl",
    Rang.GEPUBLICEERD_BELEID: "een beleidsregel of circulaire",
    Rang.UITLEG: "een uitspraak, een stuk van het parlement, een officiële publicatie",
    Rang.INTERN_BELEID: "een standpunt, een stuk uit de kennisbank",
    Rang.CONTEXT: "een eigen document van de gebruiker",
}


def rangzin(r: Rang) -> str:
    """De regel van één rang, zoals de prompt en de omhulsels hem zeggen: "uitleg (…): hoe de norm …"."""
    return f"{RANGNAAM[r].lower()} ({RANGBRONNEN[r]}): {RANGREGEL[r]}"


def rangtekst() -> str:
    """De normhiërarchie in één alinea, uit de tabel (de regel `BRONSOORTEN` van de prompt)."""
    return ("Elke bron heeft een rang en draagt alleen wat bij haar rang hoort: "
            + "; ".join(rangzin(r) for r in Rang) + ". Een bron van lagere rang onderbouwt nooit wat een bron van "
            "hogere rang zegt.")


#: Per rang de beweringsoort die hij mag onderbouwen: alleen die van zijn eigen rang (ADR-020 §1).
DRAAGT: dict[Rang, frozenset[Beweringsoort]] = {
    Rang.NORM: frozenset({"recht"}),
    Rang.GEPUBLICEERD_BELEID: frozenset({"toepassing"}),
    Rang.UITLEG: frozenset({"uitleg"}),
    Rang.INTERN_BELEID: frozenset({"volgens_beleid"}),
    Rang.CONTEXT: frozenset({"context"}),
}

#: Navigatie en afgeleid werk (annotaties, begrippen, regels, samenvattingen): geen bron, geen rang, draagt niets.
AFGELEID = "afgeleid"

#: De `bwb:soort` van een regeling die gepubliceerd beleid is (rang 2), in kleine letters.
BELEIDSSOORTEN = frozenset({"beleidsregel", "circulaire"})
#: De scope van een document in de kennisbank (rang 4); elke andere scope (`gebruiker`, `werkgebied`) is context.
KENNISBANK = "platform"

#: De rang per brontype zonder uitzondering. `wettekst`/`wettekst_live` (op `soort`) en `document` (op `scope`) staan in
#: `rang()`. `eu` is norm (R8): een verordening is recht, ook al levert nog geen connector een `eu`-blok.
_VAST: dict[str, Rang | None] = {
    "eu": Rang.NORM,
    "uitspraak": Rang.UITLEG,
    "kamerstuk": Rang.UITLEG,
    "bekendmaking": Rang.UITLEG,  # R1: hoe en wanneer de tekst is vastgesteld, niet wat de wet nu zegt
    "standpunt": Rang.INTERN_BELEID,
    AFGELEID: None,
}
_WETTEKST = frozenset({"wettekst", "wettekst_live"})
#: Alle brontypen met een regel in de tabel.
IN_TABEL = frozenset(_VAST) | _WETTEKST | {"document"}


def rang(brontype: str, *, soort: str = "", scope: str = "") -> Rang | None:
    """De rang van een bron, of None voor navigatie en afgeleid werk. Een onbekend brontype is een fout: een nieuwe
    bronsoort krijgt eerst een regel in de tabel.

    Een document zonder bekende scope is context (rang 5): zonder de rij weet de code niet dat het in de kennisbank
    staat, en de laagste rang belooft niets."""
    if brontype in _WETTEKST:
        return Rang.GEPUBLICEERD_BELEID if soort.strip().lower() in BELEIDSSOORTEN else Rang.NORM
    if brontype == "document":
        return Rang.INTERN_BELEID if scope.strip().lower() == KENNISBANK else Rang.CONTEXT
    if brontype in _VAST:
        return _VAST[brontype]
    raise ValueError(f"brontype zonder rang: {brontype!r}")


def draagt(r: Rang | None, soort: Beweringsoort) -> bool:
    """Mag een bron van deze rang een bewering van deze soort onderbouwen? Zonder rang nooit."""
    return r is not None and soort in DRAAGT[r]


def is_vindplaats(r: Rang | None) -> bool:
    """Kan een bron van deze rang een vindplaats in een antwoordblok zijn? Context is nooit een vindplaats (ADR-020 §1),
    en afgeleid werk evenmin."""
    return r is not None and bool(DRAAGT[r] - {"context"})


def brontype_van_id(ident: str) -> str:
    """Het brontype dat een id aanwijst, zonder de rij: een externe vindplaats naar haar vorm, elk `doc:`-id (ook een
    kapot) als document, en de rest als wettekst (een BWB-iri, jci of BWB-id)."""
    s = (ident or "").strip()
    if s.lower().startswith("doc:") or doc_delen(s) is not None:
        return "document"
    vp = externe_vindplaats(s)
    return vp.brontype if vp is not None else "wettekst"


class Geldigheid(BaseModel):
    """Wanneer een bron geldt of gold (ADR-020 §2). Alle datums zijn ISO (`JJJJ-MM-DD`); leeg is niet bekend of open."""

    aard: Aard = "onbekend"
    #: Het begin van de gelding; leeg bij `onbekend`, bij `niet_van_toepassing` en bij een open begin.
    van: str = ""
    #: Het einde van de gelding (de laatste dag); leeg = loopt nog (of tot de volgende import, bij de graaf).
    tot: str = ""
    #: De datum van het stuk, als die er is (kamerstuk, bekendmaking, uitspraak, upload).
    stand: str = ""
    #: Het veld waar `van`/`tot` vandaan komen ("geldigVanaf", "tekst_vanaf", "geldig_vanaf", …).
    herkomst: str = ""

    def op(self, peildatum: str) -> Op:
        """Gold de bron op de peildatum? `niet_van_toepassing`: ja vanaf de `stand` (het stuk bestond toen)."""
        p = _iso(peildatum)
        if not p or self.aard == "onbekend":
            return "onbekend"
        if self.aard == "niet_van_toepassing":
            return "onbekend" if not self.stand else ("ja" if p >= _iso(self.stand) else "nee")
        if self.van and p < _iso(self.van):
            return "nee"
        if self.tot and p > _iso(self.tot):
            return "nee"
        return "ja"


def _iso(datum: Any) -> str:
    s = str(datum or "").strip()
    return s[:10] if len(s) >= 10 and s[4:5] == "-" and s[7:8] == "-" else ""


def _veld(rij: Mapping[str, Any], *namen: str) -> tuple[str, str]:
    """De eerste ISO-datum uit deze velden, met de naam van het veld."""
    for naam in namen:
        if d := _iso(rij.get(naam)):
            return d, naam
    return "", ""


def _gelding(van: tuple[str, str], tot: tuple[str, str], stand: str = "") -> Geldigheid:
    """`geldt` met een begin of een einde, anders `onbekend` (met de stand als die er is)."""
    if not (van[0] or tot[0]):
        return Geldigheid(aard="onbekend", stand=stand)
    return Geldigheid(aard="geldt", van=van[0], tot=tot[0], stand=stand,
                      herkomst=", ".join(n for n in (van[1], tot[1]) if n))


#: Wat een gebeurtenis van een standpunt het einde van zijn gelding maakt (`bronmodel.kennisgroepen.Gebeurtenis.soort`).
_EINDE_STANDPUNT = frozenset({"ingetrokken", "vervallen"})


def _einde_standpunt(rij: Mapping[str, Any]) -> tuple[str, str]:
    data = sorted(d for g in rij.get("gebeurtenissen") or [] if isinstance(g, Mapping)
                  and str(g.get("soort", "")).lower() in _EINDE_STANDPUNT and (d := _iso(g.get("datum"))))
    return (data[0], "gebeurtenissen") if data else ("", "")


def geldigheid(brontype: str, rij: Mapping[str, Any] | None = None) -> Geldigheid:
    """De geldigheid van een bron uit de rij die haar tool teruggaf (ADR-020 §2, de tabel per brontype)."""
    r: Mapping[str, Any] = rij or {}
    stand = _iso(r.get("datum"))
    if brontype == "wettekst":
        return _gelding(_veld(r, "geldigVanaf", "geldig_vanaf"), _veld(r, "geldigTot", "geldig_tot"))
    if brontype == "wettekst_live":
        return _gelding(_veld(r, "tekst_vanaf"), _veld(r, "tekst_tot"))
    if brontype in ("uitspraak", "kamerstuk", "bekendmaking"):  # R5: verklaart of publiceert, geldt niet
        return Geldigheid(aard="niet_van_toepassing", stand=stand)
    if brontype == "standpunt":  # R4: geldt van de vaststelling tot de intrekking of het verval
        return _gelding(_veld(r, "vastgesteld"), _einde_standpunt(r), stand)
    if brontype == "document":
        if str(r.get("scope", "")).strip().lower() != KENNISBANK and not r.get("kennisbank"):
            return Geldigheid(aard="onbekend", stand=_iso(r.get("aangemaakt_op")) or stand)  # eigen document
        van = _veld(r, "geldig_vanaf")  # R3: `datum` is geen terugval
        return _gelding(van, _veld(r, "geldig_tot", "ingetrokken_op"), stand) if van[0] else Geldigheid(stand=stand)
    if brontype == "eu":
        return Geldigheid()
    raise ValueError(f"brontype zonder geldigheid: {brontype!r}")


__all__ = ["AFGELEID", "BELEIDSSOORTEN", "BRONTYPEN", "Beweringsoort", "DRAAGT", "Geldigheid", "IN_TABEL", "KENNISBANK",
           "RANGBRONNEN", "RANGNAAM", "RANGREGEL", "Rang", "brontype_van_id", "draagt", "geldigheid", "is_vindplaats",
           "rang", "rangtekst", "rangzin"]
