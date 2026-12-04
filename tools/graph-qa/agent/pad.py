"""Het afgelegde pad van een beurt, uit de tool-trace (plan kennis-retrieval X3a).

De jurist moet de redenering als keten kunnen controleren: van welke bron, langs welke verbinding, naar welke bron, met
de rang en de toestand. Dat pad bouwt de code uit de aanroepen van de beurt (de argumenten en de resultaten), nooit uit
de tekst van het model. Een stap telt als de bron waar ze naartoe leidt ook *gebruikt* is: gelezen met een leestool, of
genoemd in de bronnen van het antwoord. Een verbinding die Lex zocht en die niets opleverde, is een *leemte*.

De verbindingen zijn die van plan §3.3, in de woorden van de omgevingstool (`tools/omgeving.SOORTEN`): de losse tools
leggen dezelfde verbindingen (`VERBINDING_VAN_TOOL`). Wat het pad toont:

- `stappen`: per stap `van`, `verbinding`, `naar`, de labels, de `rang` (uit de rij, anders uit `bronmodel.rang`) en de
  `toestand` als die er is (vervallen, niet op de peildatum);
- `leemtes`: een verbinding die gezocht is en niets gaf, met de bron vanwaar;
- `knopen`: de id's op het pad, voor de graaf-tab;
- `route`: één korte regel voor het denkproces ("Iw 1990 art. 25 → Leidraad Invordering 2008 art. 25 → ECLI:…").
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from bronmodel.rang import RANGNAAM, Rang, brontype_van_id, rang

#: Hoeveel stappen het pad hoogstens draagt (de route noemt er minder); daarboven telt `meer`.
MAX_STAPPEN = 24
#: Hoeveel schakels de route in het denkproces noemt.
MAX_ROUTE = 6
#: Hoeveel tekens een label in de route krijgt.
MAX_LABEL = 60

#: De losse verbindingstools → de soort verbinding (de namen van `omgeving`).
VERBINDING_VAN_TOOL = {
    "verwijst_naar_deze": "verwezen_door", "referenced_by": "verwezen_door", "follow_verwijzingen": "verwijst_naar",
    "grondslagen": "grondslag", "zoek_uitspraken": "uitspraken", "zoek_standpunten": "standpunten",
}
#: In woorden, voor de route en de werkplek.
VERBINDING_WOORD = {
    "verwijst_naar": "verwijst naar", "verwezen_door": "wordt genoemd in", "beleidsregels": "uitgewerkt in beleid",
    "grondslag": "grondslag", "wijzigingen": "gewijzigd door", "kamerstukken": "wetsgeschiedenis",
    "uitspraken": "uitspraak", "standpunten": "standpunt", "kennisbank": "genoemd in de kennisbank",
    "documenten": "genoemd in een document", "plaats": "staat in", "noemt": "genoemd in",
}

_BWB_RE = re.compile(r"\b(BWB[RV]\d{7})\b")
_IRI_RE = re.compile(r"urn:bwb:BWB[RV]\d{7}[^\s\"']*")


@dataclass(frozen=True)
class Aanroep:
    """Eén toolaanroep van de beurt: naam, argumenten, de resultaattekst en de modelronde."""

    tool: str
    args: Mapping[str, Any]
    resultaat: str
    ronde: int = 0


def aanroepen_uit(messages: Iterable[Mapping[str, Any]]) -> list[Aanroep]:
    """De aanroepen in `messages` (een beurt) met hun resultaat: een `tool_use` en zijn `tool_result`. Een aanroep die
    de code weigerde of die een fout gaf, telt niet."""
    open_: dict[str, tuple[str, Mapping[str, Any], int]] = {}
    uit: list[Aanroep] = []
    ronde = 0
    for m in messages:
        inhoud = m.get("content")
        if m.get("role") == "assistant" and isinstance(inhoud, list) and any(
                isinstance(b, dict) and b.get("type") == "tool_use" for b in inhoud):
            ronde += 1
        for blok in inhoud if isinstance(inhoud, list) else []:
            if not isinstance(blok, dict):
                continue
            if blok.get("type") == "tool_use":
                open_[str(blok.get("id", ""))] = (str(blok.get("name", "")), blok.get("input") or {}, ronde)
            elif blok.get("type") == "tool_result" and not blok.get("is_error"):
                naam, args, r = open_.pop(str(blok.get("tool_use_id", "")), ("", {}, 0))
                tekst = blok.get("content")
                if naam and isinstance(tekst, str):
                    uit.append(Aanroep(naam, args, tekst, r))
    return uit


def _json(tekst: str) -> dict[str, Any]:
    try:
        data = json.loads(tekst)
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) and data.get("status", "ok") in ("ok", "partial") else {}


def _anker_id(args: Mapping[str, Any]) -> str:
    """De bepaling (of regeling) waarop een aanroep gericht is, als graaf-id."""
    bwb = str(args.get("bwb_id") or "").strip().upper()
    if not _BWB_RE.fullmatch(bwb):
        return str(args.get("bepaling") or "")
    artikel = str(args.get("artikel") or "").strip()
    if not artikel:
        return f"urn:bwb:{bwb}" if not args.get("nummer") else f"urn:bwb:{bwb}#{args['nummer']}"
    iri = f"urn:bwb:{bwb}:artikel:{artikel}"
    return f"{iri}:lid:{args['lid']}" if args.get("lid") else iri


def _rij_id(rij: Mapping[str, Any]) -> str:
    for k in ("id", "bron", "naar", "doel", "regeling", "vindplaats"):
        v = rij.get(k)
        if isinstance(v, str) and v:
            return v
    return ""


def _label(rij: Mapping[str, Any]) -> str:
    label = str(rij.get("label") or rij.get("bronLabel") or rij.get("doelLabel") or "")
    regeling = str(rij.get("regeling") or rij.get("citeertitel") or rij.get("doelRegeling") or "")
    if regeling and label and regeling not in label:
        return f"{regeling}, {label.lower() if label[:1].isupper() and label.split()[0] in ('Artikel', 'Lid') else label}"
    return label or regeling


@dataclass
class _Rand:
    van: str
    verbinding: str
    naar: str
    label: str
    rang: str
    toestand: str
    ronde: int


def _randen(a: Aanroep) -> tuple[list[_Rand], list[tuple[str, str]], dict[str, str]]:
    """De randen die één aanroep legt, de leemtes (van, verbinding) en de labels die ze leert (id → label)."""
    data = _json(a.resultaat)
    if not data:
        return [], [], {}
    labels: dict[str, str] = {}
    randen: list[_Rand] = []
    leemtes: list[tuple[str, str]] = []

    def rand(van: str, soort: str, rij: Mapping[str, Any], *, vaste_rang: str = "") -> None:
        naar = _rij_id(rij)
        if not naar or naar == van:
            return
        label = _label(rij) or naar
        labels.setdefault(naar, label)
        toestand = ("niet op de peildatum" if rij.get("op_peildatum") in ("nee", False) else
                    str(rij.get("status") or "") if str(rij.get("status") or "") in ("vervallen", "ingetrokken") else "")
        randen.append(_Rand(van, soort, naar, label, str(rij.get("rang") or vaste_rang), toestand, a.ronde))

    if a.tool == "omgeving":
        kop = data.get("bepaling") if isinstance(data.get("bepaling"), dict) else {}
        van = str(kop.get("id") or _anker_id(a.args))
        if kop.get("label"):
            labels.setdefault(van, str(kop["label"]))
        if isinstance(data.get("soort"), str):  # één soort: de rijen zelf
            for rij in data.get("resultaten") or []:
                if isinstance(rij, dict):
                    rand(van, data["soort"], rij)
            if not data.get("resultaten") and data.get("telling") == 0:
                leemtes.append((van, data["soort"]))
            return randen, leemtes, labels
        for groep in data.get("resultaten") or []:
            if not isinstance(groep, dict) or groep.get("soort") == "plaats":
                continue
            if groep.get("telling") == 0:
                leemtes.append((van, str(groep.get("soort"))))
            for rij in groep.get("eerste") or []:
                if isinstance(rij, dict):
                    rand(van, str(groep.get("soort")), rij, vaste_rang=str(groep.get("rang") or ""))
        return randen, leemtes, labels
    soort = VERBINDING_VAN_TOOL.get(a.tool)
    if a.tool == "zoek_in_document" and a.args.get("bepaling"):
        soort = "kennisbank" if a.args.get("scope") == "kennisbank" else "documenten"
    if a.tool == "geldigheid":
        van = _anker_id(a.args)
        for rij in data.get("resultaten") or []:
            for ident in rij.get("bekendmakingen") or [] if isinstance(rij, dict) else []:
                rand(van, "wijzigingen", {"id": ident})
            for d in str(rij.get("dossiersBepaling") or "").split(" | ") if isinstance(rij, dict) else []:
                if d.strip():
                    rand(van, "kamerstukken", {"id": f"kst-{d.strip()}", "label": f"Kamerstukken {d.strip()}"})
        return randen, leemtes, labels
    if soort is None or not (a.args.get("bwb_id") or a.args.get("bepaling")):
        return [], [], labels
    van = _anker_id(a.args)
    rijen = [r for r in data.get("resultaten") or [] if isinstance(r, dict)]
    for rij in rijen:
        rand(van, soort, rij)
    if not rijen and data.get("volledig", True):
        leemtes.append((van, soort))
    return randen, leemtes, labels


def _gebruikt(aanroepen: list[Aanroep], bronnen: Iterable[str]) -> set[str]:
    """De id's die de beurt gebruikte: gelezen met een leestool, of genoemd in de bronnen van het antwoord."""
    uit = {b for b in bronnen if b}
    for a in aanroepen:
        if a.tool.startswith(("get_", "lees_")) and a.tool not in ("get_context", "get_regeling_info"):
            uit.add(_anker_id(a.args))
            for k in ("id", "uitspraak", "standpunt", "kenmerk", "document"):
                if isinstance(a.args.get(k), str):
                    uit.add(a.args[k])
            data = _json(a.resultaat)
            stuk = data.get("stuk") if isinstance(data.get("stuk"), dict) else {}
            if stuk.get("id"):
                uit.add(str(stuk["id"]))
            uit.update(_IRI_RE.findall(a.resultaat[:4000]))
    return {u for u in uit if u}


def _raakt(naar: str, gebruikt: set[str]) -> bool:
    """Is deze bron gebruikt, of een deel ervan (een lid van het artikel), of zij als deel (het artikel van een lid)?"""
    if naar in gebruikt:
        return True
    return any(g.startswith(naar + ":") or naar.startswith(g + ":") for g in gebruikt if g.startswith("urn:bwb:"))


def _rang(r: _Rand) -> str:
    if r.rang:
        return r.rang
    if r.verbinding == "beleidsregels":
        return RANGNAAM[Rang.GEPUBLICEERD_BELEID]
    try:
        gevonden = rang(brontype_van_id(r.naar), scope="platform" if r.verbinding == "kennisbank" else "")
    except ValueError:
        return ""
    return RANGNAAM[Rang(gevonden)] if gevonden is not None else ""


def _kort(tekst: str) -> str:
    s = " ".join(str(tekst).split())
    return s if len(s) <= MAX_LABEL else s[:MAX_LABEL - 1].rstrip() + "…"


def bouw(aanroepen: list[Aanroep], bronnen: Iterable[str] = (), labels: Mapping[str, str] | None = None,
         tekst: str = "") -> dict[str, Any]:
    """Het pad van de beurt (zie de moduletekst); leeg (`{}`) als de beurt geen verbinding volgde. `tekst` is het
    antwoord: een id dat daar letterlijk staat (een ECLI, een kenmerk, een `kst-`-id), telt als gebruikt."""
    alle_labels: dict[str, str] = dict(labels or {})
    randen: list[_Rand] = []
    leemtes: list[tuple[str, str]] = []
    for a in aanroepen:
        r, l, lab = _randen(a)
        randen += r
        leemtes += [x for x in l if x not in leemtes]
        for k, v in lab.items():
            alle_labels.setdefault(k, v)
    if not randen and not leemtes:
        return {}
    gebruikt = _gebruikt(aanroepen, bronnen)
    stappen: list[dict[str, Any]] = []
    gezien: set[tuple[str, str]] = set()
    for r in randen:
        if not (_raakt(r.naar, gebruikt) or (not r.naar.startswith("urn:") and r.naar in tekst)) or (r.van, r.naar) in gezien:
            continue
        gezien.add((r.van, r.naar))
        stappen.append({k: v for k, v in {
            "van": r.van, "van_label": alle_labels.get(r.van, r.van), "verbinding": r.verbinding, "naar": r.naar,
            "naar_label": r.label, "rang": _rang(r), "toestand": r.toestand, "ronde": r.ronde}.items() if v not in ("", 0)})
    meer = max(0, len(stappen) - MAX_STAPPEN)
    stappen = stappen[:MAX_STAPPEN]
    leemte_rijen = [{"van": v, "van_label": alle_labels.get(v, v), "verbinding": s} for v, s in leemtes]
    knopen = list(dict.fromkeys([s["van"] for s in stappen] + [s["naar"] for s in stappen]))
    pad: dict[str, Any] = {"stappen": stappen, "leemtes": leemte_rijen, "knopen": knopen,
                           "route": route(stappen, leemte_rijen)}
    if meer:
        pad["meer"] = meer
    return pad


def route(stappen: list[dict[str, Any]], leemtes: list[dict[str, Any]]) -> str:
    """De korte route voor het denkproces: het begin, dan per stap de bron waar ze naartoe leidt, met de rang als die
    lager is dan de norm, en de leemtes erachter."""
    delen: list[str] = []
    if stappen:
        delen.append(_kort(stappen[0].get("van_label") or stappen[0]["van"]))
        for s in stappen[:MAX_ROUTE]:
            rang_ = f" ({s['rang'].lower()})" if s.get("rang") and s["rang"] != RANGNAAM[Rang.NORM] else ""
            toestand = f", {s['toestand']}" if s.get("toestand") else ""
            delen.append(f"{_kort(s.get('naar_label') or s['naar'])}{rang_}{toestand}")
        if len(stappen) > MAX_ROUTE:
            delen.append(f"… (+{len(stappen) - MAX_ROUTE})")
    tekst = " → ".join(delen)
    if leemtes:
        niets = ", ".join(dict.fromkeys(VERBINDING_WOORD.get(l["verbinding"], l["verbinding"]) for l in leemtes))
        tekst = f"{tekst}; niets gevonden: {niets}" if tekst else f"niets gevonden: {niets}"
    return tekst


__all__ = ["Aanroep", "MAX_ROUTE", "MAX_STAPPEN", "VERBINDING_WOORD", "aanroepen_uit", "bouw", "route"]
