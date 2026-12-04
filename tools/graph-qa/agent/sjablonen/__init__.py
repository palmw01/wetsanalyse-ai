"""Antwoordsjablonen: het antwoord is de laatste toolaanroep (ADR-008).

Een sjabloon is een tool waarmee een specialist zijn beurt afrondt. Het model levert alleen wat een oordeel
of formulering vraagt; `vul` haalt de feiten uit wat de graaf in deze beurt teruggaf. Zo typt het model
nooit een citaat of vindplaats over, en krijgt de werkplek vaste blokken.

Dit zijn geen graaftools: ze staan niet in `TOOLS`, komen niet op de MCP-server en doen niets met de graaf.
Alleen deze tools zijn `strict`, en ze zijn klein en plat: voor een strict tool gelden per verzoek harde
grenzen op optionele en union-parameters, dus het model stelt geen blokken samen.

`tool_choice` blijft `auto` (geforceerd geeft een 400 op de nieuwste modellen). Schrijft het model toch
tekst, dan is dat een geldig vrij antwoord; de log zegt het (`sjabloon_gemist`).
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from bronmodel.antwoord import Antwoord, Leemte
from bronmodel.rang import brontype_van_id, is_vindplaats, rang

from .annotaties import SCHEMA as _ANNOTATIES, vul as _vul_annotaties
from .begrip import SCHEMA as _BEGRIP, vooraf as _vooraf_begrip, vul as _vul_begrip
from .bepaling import SCHEMA as _BEPALING, vul as _vul_bepaling
from .contenttoets import SCHEMA as _CONTENTTOETS, vooraf as _vooraf_contenttoets, vul as _vul_contenttoets
from .duiding import SCHEMA as _DUIDING, vul as _vul_duiding
from .rapport import SCHEMA as _RAPPORT, vul as _vul_rapport
from .regels import SCHEMA as _REGELS, vul as _vul_regels
from . import duiding as _duiding
from . import extern as _extern
from . import rapport as _rapport
from . import rangtoets as _rangtoets
from .vullen import Onvulbaar, Trace

__all__ = ["EXTERN", "Onvulbaar", "Sjabloon", "SJABLONEN", "sjabloon_schemas", "sjabloon_uit_tekst", "vooraf", "vul"]


@dataclass(frozen=True)
class Sjabloon:
    schema: dict[str, Any]
    vul: Callable[[dict[str, Any], Trace], Antwoord]
    #: Wat de code zelf opzoekt vóór het vullen: tool-aanroepen (`{"name", "input"}`; een graaftool, of bij de contenttoets een pagina
    #: uit de kennisbank) uit de aanroep en de trace.
    #: Zo hangt een vast blok niet af van of het model (of zijn profiel) de tool kent (`nodes/sjabloon.vul_aanroep`).
    vooraf: Callable[[dict[str, Any], Trace], list[dict[str, Any]]] | None = None


SJABLONEN: dict[str, Sjabloon] = {
    _ANNOTATIES["name"]: Sjabloon(_ANNOTATIES, _vul_annotaties),
    _BEGRIP["name"]: Sjabloon(_BEGRIP, _vul_begrip, _vooraf_begrip),
    _BEPALING["name"]: Sjabloon(_BEPALING, _vul_bepaling),
    _DUIDING["name"]: Sjabloon(_DUIDING, _vul_duiding),
    _REGELS["name"]: Sjabloon(_REGELS, _vul_regels),
    # Het toetsrapport van de contenttoets (plan contenttoets, C1): alleen het profiel `contenttoets` noemt het.
    _CONTENTTOETS["name"]: Sjabloon(_CONTENTTOETS, _vul_contenttoets, _vooraf_contenttoets),
    # De uitgang van een subagent (ADR-016 §A4): geen profiel noemt hem, de agentvorm `Subagent` geeft hem.
    _RAPPORT["name"]: Sjabloon(_RAPPORT, _vul_rapport),
    _extern.SCHEMA["name"]: Sjabloon(_extern.SCHEMA, _extern.vul),
}

#: Het eigen sjabloon voor een vraag die alleen over een bron naast de wet gaat (ADR-013). Een specialist krijgt het
#: alleen als een connector aanstaat die zijn rol bedient (`nodes/antwoord.py`).
EXTERN = _extern.SCHEMA["name"]


def sjabloon_schemas(namen: frozenset[str], *, extern: Any = False) -> list[dict[str, Any]]:
    """De schema's voor het model. Met `extern` (True, of de namen van de connectors die aanstaan) krijgt elk sjabloon
    het veld voor bronnen naast de wet (het subsjabloon, `sjablonen/extern.py`), met de voorbeelden van die connectors;
    zonder is het schema gelijk aan vóór ADR-013."""
    if not extern:
        return [SJABLONEN[n].schema for n in sorted(namen)]
    return [_extern.schema(extern) if n == EXTERN else _extern.met_veld(SJABLONEN[n].schema, extern)
            for n in sorted(namen)]


def vooraf(naam: str, invoer: dict[str, Any], trace: Trace) -> list[dict[str, Any]]:
    """De aanroepen die de code vóór het vullen van dit sjabloon zelf doet (leeg als er niets op te zoeken is)."""
    s = SJABLONEN.get(naam)
    return list(s.vooraf(invoer, trace)) if s is not None and s.vooraf is not None else []


def document_in_bron(invoer: dict[str, Any]) -> str:
    """Het eerste id in een veld met vindplaatsen ('onderbouwing', 'extern', 'stukken') dat volgens de tabel in
    `bronmodel.rang` geen vindplaats kan zijn, of leeg. Uit het id alleen is een document context (rang 5, de scope staat
    in de rij), en context is nooit een vindplaats: dat zijn precies de `doc:`-id's (ADR-020 §4). Alleen de waarden die
    een vindplaats aanwijzen (een bepaling, een iri, een id): een uitleg in 'waarom' mag een document noemen."""
    def ids(x: Any) -> Any:
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("bepaling", "iri", "id", "bron") and isinstance(v, str):
                    yield v
                else:
                    yield from ids(v)
        elif isinstance(x, list):
            for v in x:
                yield v if isinstance(v, str) else None
                yield from ids(v)

    for veld in ("onderbouwing", _extern.VELD, _extern.STUKKEN):
        for waarde in ids(invoer.get(veld)):
            if isinstance(waarde, str) and not is_vindplaats(rang(brontype_van_id(waarde))):
                return waarde.strip()
    return ""


def vul(naam: str, invoer: dict[str, Any], trace: Trace, *, max_stukken: int | None = None) -> Antwoord:
    """Vul het sjabloon uit de trace. Draagt de aanroep het veld `extern` (het subsjabloon), dan komen de blokken met
    de bronnen naast de wet ná de wettekst en de uitleg, vóór de twijfel.

    `max_stukken` is de grens van een antwoord op stukken naast de wet, als die anders is dan `extern.MAX_STUKKEN`: na een
    rapport het aantal stukken uit de rapporten (`subagent.stukkengrens`; meting F02 na #1629). Een rapport zelf houdt
    `MAX_STUKKEN_RAPPORT`."""
    if doc := document_in_bron(invoer):
        # Een eigen document is nooit wettekst en geen stuk naast de wet (ADR-019 D4): het hoort niet in een blok met
        # vindplaatsen ('onderbouwing', 'extern', 'stukken'). Hard geweigerd, ook als er andere passages zijn.
        raise Onvulbaar(f"{doc} is een eigen document van de gebruiker, geen wettekst en geen bron naast de wet: zet het "
                        "niet in 'onderbouwing', 'extern' of 'stukken'. Citeer het document in je eigen tekst, letterlijk "
                        "tussen aanhalingstekens met de vindplaats erachter. Gaat de vraag alleen over het document, "
                        "antwoord dan in tekst zonder sjabloon; anders rond je opnieuw af.",
                        code="document_als_wettekst")
    # De harde regel van de normhiërarchie (ADR-020 §4, F4): elke vindplaats draagt alleen de beweringsoort van haar rang.
    _rangtoets.toets(invoer, trace)
    if naam == _rapport.NAAM and _extern.VELD not in invoer and invoer.get("bevindingen") \
            and _extern.aanvulling(str(invoer.get("bevindingen")), [], trace)[0]:
        # Een rapport dat gelezen stukken samenvat zonder 'extern': de code wijst hun passages aan (hieronder).
        invoer = {**invoer, _extern.VELD: []}
    uitleg = ""
    if naam != _rapport.NAAM and isinstance(invoer.get(_extern.VELD), list) and invoer[_extern.VELD]:
        # Een antwoord: per stuk de passages die de uitleg dragen in plaats van het procesverloop (A6 na de meting,
        # S01/F02), ook in `antwoord_extern` zelf.
        # De kern per stuk telt mee (plan centrale agent na A6, PR A): daarop rust wat het antwoord over dat stuk zegt.
        uitleg = "\n\n".join(d for d in ("\n".join(str(v) for k, v in invoer.items()
                                                  if k not in {_extern.VELD, _extern.STUKKEN} and isinstance(v, str)),
                                        _extern.kern_tekst(invoer[_extern.VELD])) if d)
        invoer = {**invoer, _extern.VELD: _extern.herkies(uitleg, invoer[_extern.VELD], trace)}
    if naam == EXTERN:
        return _extern.vul(invoer, trace, max_stukken=max_stukken or _extern.MAX_STUKKEN)
    if not ({_extern.VELD, _extern.STUKKEN} & set(invoer)):
        return SJABLONEN[naam].vul(invoer, trace)
    rest = {k: v for k, v in invoer.items() if k not in {_extern.VELD, _extern.STUKKEN}}
    # Wat het subsjabloon aanwijst, telt in de uitleg als onderbouwd (een artikel van overheid.nl, `duiding.EXTERN_IDS`).
    # Een aanwijzing die niet klopt, laat de code weg als er iets anders te tonen is (`rapport.vul`, en sinds de meting van
    # bundel 114 ook een antwoord: P01 kreeg twee weigeringen op `extern.blokken`). De code toont wat te tonen is en zegt wat
    # niet. Alleen als er niets te tonen is, geldt de weigering, zodat het model kan herstellen.
    overgeslagen: list[str] = []
    items = invoer.get(_extern.VELD)
    max_stukken = max_stukken or _extern.MAX_STUKKEN
    voorkeur = None
    if naam == _rapport.NAAM:
        # Een rapport: elk samengevat stuk draagt een passage met inhoud, en de grens is ruimer (meting bundel 122).
        bij, regels = _extern.aanvulling(str(invoer.get("bevindingen") or ""), items, trace)
        items = [*(items if isinstance(items, list) else []), *bij] if bij else items
        overgeslagen += regels
        max_stukken = _extern.MAX_STUKKEN_RAPPORT
        voorkeur = _extern.samenvatting(str(invoer.get("bevindingen") or ""), trace)
    elif uitleg:
        voorkeur = _extern.samenvatting(uitleg, trace)
    # Een lijst gevonden stukken vóór de passages: eerst wat er is, dan wat erin staat.
    extra = [*_extern.lijsten(invoer.get(_extern.STUKKEN), trace),
             *_extern.blokken(items, trace, overgeslagen=overgeslagen, max_stukken=max_stukken,
                              zonder_kopregels=naam == _rapport.NAAM, voorkeur=voorkeur)]
    getoond = sum(1 for b in extra if b.soort == "extern")
    # Wat het subsjabloon toont, telt in de uitleg als onderbouwd (een artikel van overheid.nl, `duiding.EXTERN_IDS`); een
    # weggelaten aanwijzing niet.
    ids = {b.id for b in extra if b.soort == "extern"}
    rest[_duiding.EXTERN_IDS] = [i for x in (items if isinstance(items, list) else []) if isinstance(x, dict)
                                 and (vp := _extern.externe_vindplaats(i := str(x.get("id") or ""))) and vp.id in ids]
    if naam == _rapport.NAAM:
        rest[_rapport.NIET_GETOOND] = overgeslagen
        rest[_rapport.EXTERN_GETOOND] = getoond
        overgeslagen = []
    else:
        rest[_duiding.GETOOND_EXTERN] = getoond
    antwoord = SJABLONEN[naam].vul(rest, trace)
    if overgeslagen:
        if not getoond and not any(b.soort == "citaten" for b in antwoord.blokken):
            _extern.blokken(items, trace)   # niets anders te tonen: de weigering zoals altijd
        extra.append(Leemte(tekst=_extern.niet_getoond_tekst(overgeslagen)))
    if extra:
        plek = next((i for i, b in enumerate(antwoord.blokken) if b.soort in ("twijfel", "leemte")), len(antwoord.blokken))
        antwoord.blokken[plek:plek] = extra
    return antwoord


_AANROEP = re.compile(r'<invoke name="([\w-]+)">(.*?)</invoke>', re.S)
_PARAMETER = re.compile(r'<parameter name="([\w-]+)">(.*?)</parameter>', re.S)


def _invoer(naam: str, binnen: str) -> dict[str, Any] | None:
    """De argumenten van een als tekst geschreven aanroep, of None als ze niet bij het schema passen."""
    schema = SJABLONEN[naam].schema["input_schema"]
    invoer: dict[str, Any] = {}
    for sleutel, waarde in _PARAMETER.findall(binnen):
        soort = schema["properties"].get(sleutel, {}).get("type")
        if soort is None:
            return None
        if soort == "string":
            invoer[sleutel] = waarde.strip()
            continue
        try:
            invoer[sleutel] = json.loads(waarde)
        except ValueError:
            return None
    return invoer if all(k in invoer for k in schema.get("required", [])) else None


def sjabloon_uit_tekst(tekst: list[str], namen: frozenset[str]) -> dict[str, Any] | None:
    """Een sjabloonaanroep die het model als tekst schreef, als echte aanroep.

    Soms schrijft het model de aanroep uit (`<invoke name="antwoord_annotaties">…`) in plaats van de tool aan te
    roepen. Die tekst is geen antwoord: de jurist kreeg markup te zien en geen blokken. Wat niet bij het schema past,
    blijft gewoon tekst."""
    for naam, binnen in _AANROEP.findall("\n".join(tekst)):
        if naam in namen and (invoer := _invoer(naam, binnen)) is not None:
            return {"id": f"toolu_tekst_{uuid4().hex}", "name": naam, "input": invoer}
    return None
