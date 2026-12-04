"""De toets `rang_draagt_niet` (ADR-020 §4, F4): een vindplaats in een blok draagt alleen de soort bewering van haar rang.

Elk veld met vindplaatsen zegt welke beweringsoort het draagt (`VELDEN`). Bij het vullen bepaalt de code per aangewezen id
de rang (`bronmodel.rang`, uit het id en de rij die de tool teruggaf) en toetst ze tegen `DRAAGT`. Past het niet, dan
weigert het sjabloon met `Onvulbaar`, code `rang_draagt_niet`, en een tekst die zegt waar de bron wél hoort (R6: weigeren,
het model rondt opnieuw af; de code verzint geen plek).

Wat de toets niet ziet:

- een document: in de blokken weigert `document_in_bron` het al eerder, met zijn eigen code (`document_als_wettekst`,
  F3), en in de contenttoets beslist T4 (`contenttoets.kennisbank_paginas`: een gelezen pagina uit de kennisbank draagt
  een oordeel volgens beleid, een eigen document of ongelezen pagina is "niet in de bron");
- of een bepaling uit de graaf norm (1) of gepubliceerd beleid (2) is: de rij draagt de `bwb:soort` niet (ADR-020 *Stand*,
  F2). Beide mogen in de onderbouwing staan (R2), dus voor de toets maakt het niet uit;
- een bewering in de eigen woorden van Lex: die heeft geen vindplaats. Daar draagt de prompt de regel (F5).
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any

from bronmodel.extern import doc_delen, externe_vindplaats
from bronmodel.rang import AFGELEID, KENNISBANK, RANGNAAM, Beweringsoort, Rang, brontype_van_id, draagt, rang

from ..tools.document_tools import DOCUMENT_TOOL_NAMEN, HERKOMST_KENNISBANK
from .vullen import Onvulbaar, Trace

CODE = "rang_draagt_niet"

#: Wat de vindplaatsen in een veld dragen (ADR-020 §4, de tabel). `onderbouwing` (en de bepalingen van het sjabloon
#: `antwoord_bepaling`) draagt wat de wet zegt, en bij een bepaling van rang 2 hoe de uitvoering haar toepast (R2).
#: `extern` en `stukken` dragen elk stuk naar zijn eigen rang: alles behalve context. Een bron van de contenttoets draagt
#: een oordeel over de wet, of een oordeel *volgens beleid* (plan contenttoets-bronnen, P1).
ONDERBOUWING: frozenset[Beweringsoort] = frozenset({"recht", "toepassing"})
NAAST_DE_WET: frozenset[Beweringsoort] = frozenset({"recht", "toepassing", "uitleg", "volgens_beleid"})
TOETSBRON: frozenset[Beweringsoort] = frozenset({"recht", "toepassing", "volgens_beleid"})

#: Per veld van een sjabloonaanroep: wat het draagt. Een pad met `[]` loopt een lijst af.
VELDEN: dict[str, frozenset[Beweringsoort]] = {
    "onderbouwing[].bepaling": ONDERBOUWING,
    "bepalingen[]": ONDERBOUWING,
    "extern[].id": NAAST_DE_WET,
    "stukken[]": NAAST_DE_WET,
    "bevindingen[].bron[].bepaling": TOETSBRON,
    "ontbreekt[].bron[].bepaling": TOETSBRON,
}

#: Een id van afgeleid werk (een annotatie, een begrip of een regel in de graaf): geen bron, geen rang.
_AFGELEID = re.compile(r"^urn:(?:jas|wa)(?::|-)", re.I)

#: De velden waarin `document_in_bron` een eigen document al weigert (`document_als_wettekst`, F3).
_AL_GEWEIGERD = frozenset({"onderbouwing", "extern", "stukken"})

#: Hoe een bron heet in een weigering, per brontype (de rangnaam staat erachter).
_SOORT = {"uitspraak": "een uitspraak", "kamerstuk": "een Kamerstuk", "bekendmaking": "een publicatie in het Staatsblad "
          "of de Staatscourant", "standpunt": "een kennisgroepstandpunt", "document": "een stuk uit de kennisbank",
          "wettekst": "wettekst", "wettekst_live": "wettekst", "eu": "EU-recht"}


def _waarden(x: Any, pad: list[str]) -> Iterator[str]:
    if not pad:
        if isinstance(x, str) and x.strip():
            yield x.strip()
        return
    stap, rest = pad[0], pad[1:]
    if stap.endswith("[]"):
        lijst = x.get(stap[:-2]) if isinstance(x, dict) else None
        for v in lijst if isinstance(lijst, list) else []:
            yield from _waarden(v, rest)
    elif isinstance(x, dict):
        yield from _waarden(x.get(stap), rest)


def aanwijzingen(invoer: dict[str, Any]) -> Iterator[tuple[str, str, frozenset[Beweringsoort]]]:
    """(veld, id, wat het veld draagt) voor elke vindplaats die de aanroep aanwijst."""
    for veld, soorten in VELDEN.items():
        for ident in _waarden(invoer, veld.split(".")):
            yield veld.split("[", 1)[0], ident, soorten


def kennisbankstukken(trace: Trace) -> set[str]:
    """De documenten (kaal id) die een documenttool in deze beurt als stuk uit de kennisbank gaf: hun scope staat in de
    rij, niet in het id (ADR-020 §1, rang 4)."""
    uit: set[str] = set()
    for naam, tekst in trace:
        if naam not in DOCUMENT_TOOL_NAMEN:
            continue
        try:
            data = json.loads(tekst)
        except (TypeError, ValueError):
            continue
        doc = data.get("document") if isinstance(data, dict) else None
        if not isinstance(data, dict) or not (data.get("herkomst") == HERKOMST_KENNISBANK
                                              or (isinstance(doc, dict) and doc.get("kennisbank"))):
            continue
        for m in re.finditer(r"doc:([0-9A-Za-z-]+)", tekst):
            uit.add(m.group(1).lower())
    return uit


def brontype_en_rang(ident: str, kennisbank: set[str]) -> tuple[str, Rang | None]:
    """Het brontype en de rang van een aangewezen id, met de scope van een document uit de trace."""
    if _AFGELEID.match(ident):
        return AFGELEID, None
    brontype = brontype_van_id(ident)
    if brontype == "document":
        delen = doc_delen(ident)
        scope = KENNISBANK if delen is not None and str(delen[0]).lower() in kennisbank else ""
        return brontype, rang(brontype, scope=scope)
    return brontype, rang(brontype)


def _waar_wel(ident: str, brontype: str, r: Rang | None, veld: str, trace: Trace) -> str:
    if r is None:
        return ("is afgeleid werk (een annotatie, begrip of regel), geen bron: het draagt niets. Wijs de passage van de "
                "wettekst aan waarop het rust, of noem het in je eigen tekst")
    soort = "een eigen document" if brontype == "document" and r == Rang.CONTEXT else _SOORT.get(brontype, brontype)
    naam = f"{soort} ({RANGNAAM[r].lower()})"
    if veld in ("onderbouwing", "bepalingen"):
        from .duiding import _stuk_naast_de_wet  # de aanwijzing gelezen → 'extern', niet gelezen → de leestool

        if naast := _stuk_naast_de_wet(ident, trace):
            return f"is {naam}, geen wettekst: het onderbouwt niet wat de wet zegt ({naast.removeprefix(ident + ' ')})"
        return (f"is {naam}, geen wettekst: het onderbouwt niet wat de wet zegt. Noem het in 'extern' als "
                f"{RANGNAAM[r].lower()}, of in je eigen tekst")
    if veld in ("bevindingen", "ontbreekt"):
        return (f"is {naam}: het draagt geen oordeel over de content. Wijs een bepaling uit de wet- en regelgeving aan, "
                "of noem het in de toelichting")
    return f"is {naam} en draagt in '{veld}' niets: noem het in je eigen tekst"


def toets(invoer: dict[str, Any], trace: Trace) -> None:
    """Weiger de aanroep als een vindplaats een bewering draagt die haar rang niet mag dragen. Alle fouten in één
    weigering: per fout een weigering kostte per fout een ronde (B16)."""
    kennisbank = kennisbankstukken(trace)
    fouten: list[str] = []
    for veld, ident, soorten in aanwijzingen(invoer):
        brontype, r = brontype_en_rang(ident, kennisbank)
        if brontype == "document" and (r == Rang.CONTEXT or veld in _AL_GEWEIGERD):
            # Een document heeft zijn eigen weg: in de blokken weigert `document_in_bron` het (F3, `document_als_wettekst`),
            # en in de contenttoets beslist `contenttoets.kennisbank_paginas` (T4): alleen een gelezen pagina uit de
            # kennisbank draagt een oordeel volgens beleid, een eigen document is daar "niet in de bron".
            continue
        if not any(draagt(r, s) for s in soorten):
            vp = externe_vindplaats(ident)
            fouten.append(f"{vp.id if vp else ident} {_waar_wel(ident, brontype, r, veld, trace)}")
    if fouten:
        raise Onvulbaar("Een bron van lagere rang onderbouwt niet wat een bron van hogere rang zegt. "
                        + "; ".join(dict.fromkeys(fouten)) + ". Rond daarna opnieuw af.", code=CODE)


__all__ = ["CODE", "NAAST_DE_WET", "ONDERBOUWING", "TOETSBRON", "VELDEN", "aanwijzingen", "brontype_en_rang",
           "kennisbankstukken", "toets"]
