"""De resolver (ADR-001, opdracht §18): vaste beslisregels op het oordeel van de reviewer.

De reviewer adviseert, deze tabel voert uit. Drie principes, rechtstreeks uit de opdracht:

- *conflict blijft bestaan → menselijke review*: wie het niet eens wordt, gaat naar de jurist;
- *toegestane transitie → wijzig voorstel*, met de oude lezing als alternatief;
- *nooit tegen een JAS-regel in*: een CHANGE die een voorrangsregel schendt (bv. Tijdsaanduiding →
  Parameter) wordt niet uitgevoerd maar voorgelegd.

Er wordt nooit een rood oordeel automatisch uitgevoerd en er verdwijnt niets: een samengevoegde
kandidaat wordt REJECTED met de regel als reden. Elke transitie komt in de meting (`resolutie`).

Aandacht op het voorstel (de werkplek toont die): leeg = niet betwist; `groen` = na review
bevestigd of opgelost; `geel` = de jurist moet kiezen, met de alternatieven erbij.
"""
from __future__ import annotations

from typing import Any, Callable

from pydantic import BaseModel, ConfigDict

from ..jas_klassen import REGELS, RegelType
from .besluit import Beslissing
from .kandidaten import Candidate, CandidateStatus
from .onzekerheid import Twijfel
from .review import Oordeel

# (reden, actie) → (regel-id, uitkomst). Uitkomst: ACCEPT (voorstel blijft/komt, groen),
# CHANGE (klasse wordt het voorstel van de reviewer, oude klasse alternatief, groen),
# HUMAN (geel, alternatieven erbij), MERGE (ZELFDE_SPAN: één klasse blijft, de ander wordt alternatief).
TABEL: dict[tuple[str, str], tuple[str, str]] = {
    ("CENTRALE_NORM_AFGEWEZEN", "KEEP"): ("R-CENTRAAL-KEEP", "HUMAN"),  # de enige norm vervalt niet zonder jurist
    ("CENTRALE_NORM_AFGEWEZEN", "CHANGE"): ("R-CENTRAAL-CHANGE", "CHANGE"),
    ("CENTRALE_NORM_AFGEWEZEN", "HUMAN_REVIEW"): ("R-CENTRAAL-HUMAN", "HUMAN"),
    ("DETECTOR_CONFLICT", "KEEP"): ("R-CONFLICT-KEEP", "HUMAN"),     # conflict met de detectie blijft
    ("DETECTOR_CONFLICT", "CHANGE"): ("R-CONFLICT-CHANGE", "CHANGE"),  # reviewer volgt het sterke bewijs
    ("DETECTOR_CONFLICT", "HUMAN_REVIEW"): ("R-CONFLICT-HUMAN", "HUMAN"),
    ("CLASSIFIER_ABSTAIN", "KEEP"): ("R-ABSTAIN-KEEP", "HUMAN"),      # er is niets om te behouden
    ("CLASSIFIER_ABSTAIN", "CHANGE"): ("R-ABSTAIN-CHANGE", "CHANGE"),
    ("CLASSIFIER_ABSTAIN", "HUMAN_REVIEW"): ("R-ABSTAIN-HUMAN", "HUMAN"),
    ("ZELFDE_SPAN", "KEEP"): ("R-SPAN-KEEP", "ACCEPT"),               # verschillende functies: overlap mag
    ("ZELFDE_SPAN", "CHANGE"): ("R-SPAN-CHANGE", "MERGE"),
    ("ZELFDE_SPAN", "HUMAN_REVIEW"): ("R-SPAN-HUMAN", "HUMAN"),
    ("DEGRADED_PARSE", "-"): ("R-DEGRADED", "HUMAN"),                # geen reviewer: minder signalen
}
ONGELDIG = ("R-ONGELDIG", "HUMAN")
TEGEN_REGEL = "R-PRIORITEIT"


class Transitie(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    label: str
    reden: str
    actie: str
    regel: str
    van: str
    naar: str
    # Alleen rapportage (V5): bij R-ONGELDIG het ruwe reviewer-antwoord en waarom het niet deugde.
    ongeldig_omdat: str = ""
    oordeel_ruw: dict | None = None
    motivering: str = ""


def _schendt_prioriteit(van: str, naar: str) -> str:
    for r in REGELS:
        if r.type is RegelType.PRIORITEIT and van in r.applies_to and naar in r.applies_to:
            rang = dict(r.priority)
            if rang.get(van, 0) > rang.get(naar, 0):
                return r.id
    return ""


def _alt(v: dict[str, Any], klassen, motivatie: str) -> None:
    bestaand = {a["klasse"] for a in v.get("alternatieven", [])}
    for k in klassen:
        if k and k != v["klasse"] and k not in bestaand:
            v.setdefault("alternatieven", []).append({"klasse": k, "motivatie": motivatie})
            bestaand.add(k)


def los_op(voorstellen: list[dict[str, Any]], beslissingen: list[Beslissing], twijfels: list[Twijfel],
           oordelen: list[Oordeel], kandidaten_per_label: dict[str, Candidate],
           maak_voorstel: Callable[[Candidate, Beslissing], dict[str, Any]],
           ) -> tuple[list[dict[str, Any]], list[Beslissing], list[Transitie]]:
    per_oordeel = {o.label: o for o in oordelen}
    per_label_b = {b.label: b for b in beslissingen}
    uit = [dict(v) for v in voorstellen]
    voorstel_van = _voorstellen_per_label(uit, twijfels)
    transities: list[Transitie] = []

    for t in twijfels:
        o = per_oordeel.get(t.label)
        actie = "-" if t.reden == "DEGRADED_PARSE" else (o.actie if o else "HUMAN_REVIEW")
        regel, uitkomst = TABEL.get((t.reden, actie), ONGELDIG) if (o is None or o.geldig or actie == "-") else ONGELDIG
        b = per_label_b[t.label]
        k = kandidaten_per_label[t.label]
        naar = o.klasse if (o and o.actie == "CHANGE") else ""
        if uitkomst in {"CHANGE", "MERGE"} and t.huidig and (schending := _schendt_prioriteit(t.huidig, naar)):
            regel, uitkomst = TEGEN_REGEL + ":" + schending, "HUMAN"
        vs = voorstel_van.get(t.label, [])

        if uitkomst == "REJECT":
            per_label_b[t.label] = b.model_copy(update={"status": CandidateStatus.REJECTED, "klasse": "", "reden": regel})
        elif uitkomst == "ACCEPT":
            for v in vs:
                v.update(aandacht="groen", review_uitleg="Gerichte review: beide functies blijven.")
        elif uitkomst == "CHANGE":
            _verander(t, b, k, vs, naar, regel, uit, per_label_b, maak_voorstel)
        elif uitkomst == "MERGE":
            _voeg_samen(vs, naar, regel, uit, per_label_b)
        else:                                            # HUMAN
            _leg_voor(t, o, b, k, vs, regel, uit, per_label_b, maak_voorstel)
        transities.append(Transitie(label=t.label, reden=t.reden, actie=actie, regel=regel,
                                    van=b.status.value, naar=per_label_b[t.label].status.value,
                                    ongeldig_omdat=o.ongeldig_omdat if o and regel == ONGELDIG[0] else "",
                                    oordeel_ruw=o.ruw if o and regel == ONGELDIG[0] else None))
        if o:
            transities[-1] = transities[-1].model_copy(update={"motivering": o.motivering})
    return uit, [per_label_b[b.label] for b in beslissingen], transities


def _voorstellen_per_label(uit: list[dict[str, Any]], twijfels: list[Twijfel]) -> dict[str, list[dict[str, Any]]]:
    """Label → voorstellen (ZELFDE_SPAN: meerdere). Bij ZELFDE_SPAN hangt de twijfel aan één label, maar gaat hij over
    alle voorstellen op die grens – ook die van een andere kandidaat."""
    voorstel_van: dict[str, list[dict[str, Any]]] = {}
    for v in uit:
        voorstel_van.setdefault(v["_label"], []).append(v)
    per_grens: dict[tuple, list[dict[str, Any]]] = {}
    for v in uit:
        per_grens.setdefault(tuple((a["bron_iri"], a["start"], a["eind"]) for a in v["ankers"]), []).append(v)
    for t in twijfels:
        if t.reden == "ZELFDE_SPAN" and voorstel_van.get(t.label):
            grens = tuple((a["bron_iri"], a["start"], a["eind"]) for a in voorstel_van[t.label][0]["ankers"])
            voorstel_van[t.label] = per_grens[grens]
    return voorstel_van


def _verander(t: Twijfel, b: Beslissing, k: Candidate, vs: list[dict[str, Any]], naar: str, regel: str,
              uit: list[dict[str, Any]], per_label_b: dict[str, Beslissing],
              maak_voorstel: Callable[[Candidate, Beslissing], dict[str, Any]]) -> None:
    """CHANGE: de klasse wordt die van de reviewer, de oude lezing een alternatief."""
    if vs:
        v = vs[0]
        oud = v["klasse"]
        v.update(klasse=naar, aandacht="groen", review_uitleg=f"Gerichte review: {oud} → {naar}.")
        _alt(v, [oud], "eerdere keuze van de classifier")
    else:                                        # abstain: de reviewer kiest de eerste klasse
        nb = b.model_copy(update={"status": CandidateStatus.ACCEPTED, "klasse": naar, "door": "model",
                                  "reden": regel})
        nv = {**maak_voorstel(k, nb), "_label": t.label, "aandacht": "groen",
              "review_uitleg": ("Gekozen in de gerichte review na eerdere afwijzing." if t.reden == "CENTRALE_NORM_AFGEWEZEN"
                         else "Gekozen in de gerichte review; de classifier gaf geen beslissing.")}
        uit.append(nv)
        per_label_b[t.label] = nb
    per_label_b[t.label] = per_label_b[t.label].model_copy(update={"klasse": naar, "reden": regel})


def _voeg_samen(vs: list[dict[str, Any]], naar: str, regel: str, uit: list[dict[str, Any]],
                per_label_b: dict[str, Beslissing]) -> None:
    """MERGE (ZELFDE_SPAN): het voorstel met de klasse van de reviewer blijft, de andere worden alternatief."""
    houden = next((v for v in vs if v["klasse"] == naar), None)
    if houden is None:
        return
    for v in vs:
        if v is not houden:
            uit.remove(v)
            _alt(houden, [v["klasse"]], "zelfde fragment, andere lezing")
            weg = per_label_b[v["_label"]]
            per_label_b[v["_label"]] = weg.model_copy(
                update={"status": CandidateStatus.REJECTED, "reden": regel})
    houden.update(aandacht="groen", review_uitleg=f"Gerichte review: één functie ({naar}).")


def _leg_voor(t: Twijfel, o: Oordeel | None, b: Beslissing, k: Candidate, vs: list[dict[str, Any]], regel: str,
              uit: list[dict[str, Any]], per_label_b: dict[str, Beslissing],
              maak_voorstel: Callable[[Candidate, Beslissing], dict[str, Any]]) -> None:
    """HUMAN: geel, met de alternatieven erbij; de jurist kiest."""
    if vs:
        for v in vs:
            v.update(aandacht="geel", review_uitleg=_uitleg(t, regel))
            _alt(v, t.alternatieven, "ook mogelijk; kies in de review")
    else:                                        # geen klasse gekozen: leg het voor, met alle opties
        # Zonder klasse: een voorlopige klasse las in graaf, export en zoeken als een echte
        # keuze. De mogelijke klassen staan allemaal als alternatief; de jurist kiest.
        nb = b.model_copy(update={"status": CandidateStatus.HUMAN_REVIEW, "klasse": "", "reden": regel,
                                  "door": "terugval"})
        nv = {**maak_voorstel(k, nb), "_label": t.label, "aandacht": "geel",
              "review_uitleg": _uitleg(t, regel, o.motivering if o else "")}
        _alt(nv, k.possible_classes, "ook mogelijk; kies in de review")
        uit.append(nv)
        per_label_b[t.label] = nb
    if per_label_b[t.label].status is CandidateStatus.ACCEPTED:
        per_label_b[t.label] = per_label_b[t.label].model_copy(
            update={"status": CandidateStatus.HUMAN_REVIEW, "reden": regel})


def _uitleg(t: Twijfel, regel: str = "", motivering: str = "") -> str:
    """De tekst op de gele kaart. Een technische storing heet ook zo (V5): anders leest de jurist
    een contractfout van het model als juridische twijfel."""
    if regel == "R-CENTRAAL-KEEP":
        return f"De reviewer ziet hier geen norm: {motivering} Dit is de enige normkandidaat, dus jij beslist."
    if t.reden == "CLASSIFIER_ABSTAIN" and t.categorie == "CLASSIFIER_CONTRACT_ERROR":
        gekozen = t.detail.split(":", 1)[1] if ":" in t.detail else ""
        tekst = ("Technische storing, geen juridische twijfel: het model koos een klasse die hier niet was "
                 f"toegestaan{f' ({gekozen})' if gekozen else ''}. De eerste klasse is een voorstel; kies zelf.")
    elif t.reden == "CLASSIFIER_ABSTAIN":
        tekst = ("Technische storing, geen juridische twijfel: het model gaf voor dit fragment geen "
                 "bruikbare beslissing. De eerste klasse is een voorstel; kies zelf.")
    else:
        tekst = {
            "CENTRALE_NORM_AFGEWEZEN": "De centrale norm is afgewezen terwijl objecten of tijdsaanduidingen overblijven. "
                "De getoonde klasse is voorlopig; beoordeel de norm en de beschikbare context.",
            "DETECTOR_CONFLICT": f"De gekozen klasse botst met een vast herkenningspatroon ({t.detail}). Kies zelf.",
            "ZELFDE_SPAN": "Hetzelfde fragment kreeg twee klassen; overlap mag alleen bij verschillende functies.",
            "DEGRADED_PARSE": "Zonder zinsontleding geclassificeerd; minder signalen dan normaal.",
        }[t.reden]
    if regel == ONGELDIG[0] and t.reden != "CLASSIFIER_ABSTAIN":
        tekst += " De gerichte review gaf geen bruikbaar oordeel (technische storing)."
    return tekst
