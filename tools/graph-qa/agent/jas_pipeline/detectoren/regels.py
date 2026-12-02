"""Declaratieve regeldetectoren: één YAML per detectorfamilie, één regel per patroon.

Schema van een regel (zie `regels/*.yaml`):

    id:         jas.<familie>.<naam>, uniek; verwijst naar `candidate_rules` in het detectieprofiel
    klassen:    mogelijke JAS-klassen (volgorde = voorkeur, geen beslissing)
    code:       bewijscode, bv. TEMPORAL_DURATION
    bron:       waar het patroon vandaan komt: "H2:109", of "adr-001:…" voor een projectregel
    versie:     int; ophogen bij elke gedragswijziging
    patroon:    regex voor de kern; {NAAM} verwijst naar een woordenlijst uit _woordenlijsten.yaml
    links:      optioneel; regex die direct vóór de kern moet eindigen ('$' wordt toegevoegd)
    rechts:     optioneel; regex die direct na de kern moet beginnen
    niet_binnen: maskers waarbinnen de regel niet vuurt (default: [verwijzing])
    zoekvraag:  optioneel, default true; false houdt een voorwaarde- of tijdregel buiten de signalen van zoekvraag b
                in de bronselectie (`agent/zoekvragen.py`): de regel vindt een eis in een bepaling, maar zegt niets
                over de vraag of die bepaling bij een werkgebied hoort.
    alleen_bij: optioneel; regex die in de aanhef van de ouder (`BronTekst.context`) of in de eigen tekst moet staan,
                anders vuurt de regel niet ('met uitzondering van' is alleen in een berekening een operator, en het
                rekenwoord staat vaak in de aanhef). Een testgeval mag daarvoor een `context` meegeven.
    niet_woordsoort: optioneel; woordsoorten (UD, eventueel `VERB:Fin`, of `NOUN:zinsdeel` voor een naamwoord dat
                niet de kern van de zin is: de parser ziet een gezegde soms als naamwoord) die de treffer afkeuren
                als er een parse is. Kijkt naar de groep `(?P<doel>…)` in het patroon, anders naar de hele treffer: 'staat' als
                persoonsvorm is geen rol, 'bedragen' als zelfstandig naamwoord geen berekening. Een voltooid
                deelwoord blijft een rol ('de verzekerde'). Zonder parse vuurt de regel gewoon.
    tests:      positief / negatief / rand / overlap – verplicht, zie tests/test_detectoren.py

Een uitbreiding naar links of rechts maakt de kandidaatspan niet vanzelf langer: de kern en elke
uitbreiding worden spanopties, en de kandidaat krijgt de langste. Welke grens juridisch juist is
('zes weken' of 'zes weken na de dagtekening …') is een latere keuze uit die opties – nooit tekst
die een model zelf typt.
"""
from __future__ import annotations

import re
from datetime import date
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from ...jas_klassen import GELDIGE_JAS_KLASSEN
from ..kandidaten import BronSpan, Candidate, DetectieBijdrage, DetectorResult, Evidence, SpanOption
from ..taal.telwoorden import TELWOORD
from ..taal.verwijzingen import PATRONEN, RANGTELWOORD, VERSIE as VERWIJZING_VERSIE
from ..taal.grenzen import analyseer_grenzen, VERSIE as GRENS_VERSIE
from . import BronTekst, resultaat

MAP = Path(__file__).parent / "regels"
# Wat één treffer over de klasse zegt (audit D06): `sterk` draagt op zichzelf één klasse,
# `zwak` vraagt het model, `generiek` is een grammaticaal signaal dat sterk bewijs niet blokkeert.
BEWIJSSTERKTE = ("sterk", "zwak", "generiek")
_MACRO = re.compile(r"\{([A-Z_]+)\}")
_RAND = " \t\n,:"      # een zinseinde (. en ;) hoort bij de span als het patroon het meeneemt


@cache
def woordenlijsten() -> dict[str, str]:
    lijsten = yaml.safe_load((MAP / "_woordenlijsten.yaml").read_text(encoding="utf-8"))
    return {naam: "|".join(sorted((re.escape(w) if not w.startswith("re:") else w[3:] for w in woorden),
                                  key=len, reverse=True))
            for naam, woorden in lijsten.items()} | {"RANGTELWOORD": RANGTELWOORD, "TELWOORD": TELWOORD}


def _vul_in(patroon: str) -> str:
    lijsten = woordenlijsten()

    def vervang(m: re.Match) -> str:
        if m.group(1) not in lijsten:
            raise ValueError(f"onbekende woordenlijst {{{m.group(1)}}}")
        return f"(?:{lijsten[m.group(1)]})"
    return _MACRO.sub(vervang, patroon)


@dataclass(frozen=True)
class Regel:
    id: str
    detector: str
    klassen: tuple[str, ...]
    code: str
    bron: str
    versie: int
    kern: re.Pattern
    links: re.Pattern | None = None
    rechts: re.Pattern | None = None
    niet_binnen: tuple[str, ...] = ("verwijzing",)
    tests: dict[str, list[dict[str, Any]]] = field(default_factory=dict, compare=False)
    bereik: str = "bron"
    controle: str = ""
    bewijs: str = "zwak"
    niet_woordsoort: tuple[str, ...] = ()
    alleen_na: re.Pattern | None = None     # de treffer telt alleen direct na deze tekst, die zelf buiten de span blijft
    alleen_bij: re.Pattern | None = None    # de regel vuurt alleen als dit in de aanhef of de eigen tekst staat
    zoekvraag: bool = True                  # telt als signaal van zoekvraag b in de bronselectie

    @classmethod
    def van(cls, detector: str, d: dict[str, Any]) -> Regel:
        onbekend = [k for k in d.get("klassen", []) if k not in GELDIGE_JAS_KLASSEN]
        if onbekend or not d.get("klassen"):
            raise ValueError(f"{d.get('id')}: ongeldige klassen {onbekend or '(leeg)'}")
        if not str(d.get("id", "")).startswith("jas."):
            raise ValueError(f"{d.get('id')}: id moet met 'jas.' beginnen")
        if d.get("bereik", "bron") not in {"bron", "segment"} or d.get("controle", "") not in {"", "kalenderdatum"}:
            raise ValueError(f"{d.get('id')}: onbekend bereik of controle")
        if d.get("bewijs") not in BEWIJSSTERKTE:
            raise ValueError(f"{d.get('id')}: bewijs moet een van {BEWIJSSTERKTE} zijn")
        if d["bewijs"] == "sterk" and len(d["klassen"]) != 1:
            raise ValueError(f"{d.get('id')}: sterk bewijs wijst precies één klasse aan")
        vlag = re.IGNORECASE if d.get("hoofdletterongevoelig", True) else 0

        def comp(p: str | None, suffix: str = "") -> re.Pattern | None:
            return re.compile(_vul_in(p) + suffix, vlag) if p else None
        patroon = comp(d["patroon"])
        if patroon is None:
            raise ValueError(f"{d.get('id')}: patroon ontbreekt")
        return cls(d["id"], detector, tuple(d["klassen"]), d["code"], d["bron"], int(d["versie"]),
                   patroon, comp(d.get("links"), "$"), comp(d.get("rechts")),
                   tuple(d.get("niet_binnen", ["verwijzing"])), d.get("tests", {}),
                   d.get("bereik", "bron"), d.get("controle", ""), d["bewijs"], tuple(d.get("niet_woordsoort", ())),
                   comp(d.get("alleen_na"), "$"), comp(d.get("alleen_bij")), bool(d.get("zoekvraag", True)))

    def vind(self, tekst: str, analyse: Any = None) -> list[list[tuple[int, int]]]:
        """Per treffer de mogelijke grenzen: kern, links+kern, kern+rechts, links+kern+rechts."""
        if self.bereik == "segment":
            return [[(g.start + s, g.start + e) for s, e in grenzen]
                    for g in analyseer_grenzen(tekst).segmenten(tekst)
                    for grenzen in self._vind(tekst[g.start:g.eind], analyse, g.start)]
        return self._vind(tekst, analyse)

    def _afgekeurd(self, m: re.Match, analyse: Any, verschuiving: int) -> bool:
        """Is het woord van deze treffer in de parse een woordsoort die de regel uitsluit?"""
        if not self.niet_woordsoort or analyse is None:
            return False
        s, e = m.span("doel") if "doel" in self.kern.groupindex else m.span()
        s, e = s + verschuiving, e + verschuiving
        tokens = [t for t in analyse.tokens if t.start < e and s < t.eind]
        return bool(tokens) and all(t.upos in self.niet_woordsoort
                                    or f"{t.upos}:{t.feat('VerbForm')}" in self.niet_woordsoort
                                    or (t.deprel != "root" and f"{t.upos}:zinsdeel" in self.niet_woordsoort)
                                    for t in tokens)

    def _vind(self, tekst: str, analyse: Any = None, verschuiving: int = 0) -> list[list[tuple[int, int]]]:
        uit = []
        for m in self.kern.finditer(tekst):
            if self.controle == "kalenderdatum" and not _kalenderdatum(m.group()):
                continue
            if self._afgekeurd(m, analyse, verschuiving):
                continue
            if self.alleen_na and not self.alleen_na.search(tekst, 0, m.start()):
                continue
            s, e = _trim(tekst, *m.span())
            if s >= e:
                continue
            ls = s
            if self.links and (lm := self.links.search(tekst, 0, s)):
                ls = lm.start()
            re_ = e
            if self.rechts and (rm := self.rechts.match(tekst, e)):
                re_ = _trim(tekst, e, rm.end())[1]
            uit.append(sorted({(s, e), (ls, e), (s, re_), (ls, re_)}, key=lambda g: g[1] - g[0]))
        return uit


def _kalenderdatum(tekst: str) -> bool:
    dag, maand, *jaar = tekst.lower().split()
    maanden = "januari februari maart april mei juni juli augustus september oktober november december".split()
    try:
        # Schrikkeljaar als validatiehulp, nooit als afgeleid brongegeven.
        date(int(jaar[0]) if jaar else 2000, maanden.index(maand) + 1, int(dag))
    except (ValueError, IndexError):
        return False
    return True


def _trim(tekst: str, s: int, e: int) -> tuple[int, int]:
    while s < e and tekst[s] in _RAND:
        s += 1
    while e > s and tekst[e - 1] in _RAND:
        e -= 1
    return s, e


@dataclass(frozen=True)
class Masker:
    """Een negatief patroon: bereiken waarbinnen een regel niet mag vuren. Geen JAS-kandidaat."""

    id: str
    masker: str               # naam waarnaar `niet_binnen` verwijst, bv. "verwijzing"
    bron: str
    patroon: re.Pattern
    tests: dict[str, list[dict[str, Any]]] = field(default_factory=dict, compare=False)


@cache
def maskerregels() -> tuple[Masker, ...]:
    d = yaml.safe_load((MAP / "_maskers.yaml").read_text(encoding="utf-8"))
    return tuple(Masker(m["id"], m["masker"], m["bron"], PATRONEN[m["herkenner"]],
                        m.get("tests", {})) for m in d)


def maskers(tekst: str) -> dict[str, list[tuple[int, int]]]:
    """Per maskernaam de bereiken in de tekst (bv. 'verwijzing' → [(12, 30), …])."""
    uit: dict[str, list[tuple[int, int]]] = {}
    for m in maskerregels():
        for treffer in m.patroon.finditer(tekst):
            uit.setdefault(m.masker, []).append(_trim(tekst, *treffer.span()))
    return uit


def _binnen(grens: tuple[int, int], bereiken: list[tuple[int, int]]) -> bool:
    s, e = grens
    return any(ms <= s and e <= me for ms, me in bereiken)


class RegelDetector:
    """Alle regels van één familie (één YAML-bestand)."""

    def __init__(self, naam: str, regels: tuple[Regel, ...]):
        self.naam = naam
        self.familie = regels  # de Regel-objecten; `REGELS` (de id's) is de conventie van elke detector
        self.versie = ".".join(str(r.versie) for r in regels)
        if any("verwijzing" in r.niet_binnen for r in regels):
            self.versie += f"+verwijzing.{VERWIJZING_VERSIE}"
        if any(r.bereik == "segment" for r in regels):
            self.versie += f"+grenzen.{GRENS_VERSIE}"
        self.REGELS = tuple(r.id for r in regels)

    def detecteer(self, bron: BronTekst) -> DetectorResult:
        masker = maskers(bron.tekst)
        kandidaten: dict[str, Candidate] = {}
        bijdragen = []
        for regel in self.familie:
            if regel.alleen_bij and not regel.alleen_bij.search(f"{bron.context}\n{bron.tekst}"):
                continue
            weg = [b for naam in regel.niet_binnen for b in masker.get(naam, [])]
            for grenzen in regel.vind(bron.tekst, bron.analyse):
                if _binnen(grenzen[0], weg):
                    continue
                langste = grenzen[-1]
                opties = [SpanOption(soort="regel" if g != grenzen[0] else "kern",
                                     span=BronSpan.van(bron.span(*g))) for g in grenzen if g != langste]
                bewijs = Evidence(detector=self.naam, code=regel.code, regel=regel.id,
                                  detail=bron.tekst[grenzen[0][0]:grenzen[0][1]])
                k = Candidate.maak(bron.span(*langste), regel.klassen, [bewijs], opties)
                bijdragen.append(DetectieBijdrage.van(k, self.naam, self.versie, str(regel.versie)))
                if k.id in kandidaten:           # zelfde span via twee regels: bewijs samenvoegen
                    oud = kandidaten[k.id]
                    k = oud.model_copy(update={
                        "possible_classes": tuple(dict.fromkeys((*oud.possible_classes, *k.possible_classes))),
                        "evidence": (*oud.evidence, bewijs),
                        "span_options": tuple(dict.fromkeys((*oud.span_options, *opties)))})
                kandidaten[k.id] = k
        return resultaat(self, bron, kandidaten.values(), bijdragen=bijdragen)


@cache
def alle_regels() -> tuple[Regel, ...]:
    regels = []
    for pad in sorted(MAP.glob("[!_]*.yaml")):
        for d in yaml.safe_load(pad.read_text(encoding="utf-8")):
            regels.append(Regel.van(pad.stem, d))
    # Regels uit een methode-skill (ADR-014 §7), alleen met de proefvlag `SKILL_REGELS`; een eigen detector per regelset.
    from ... import skill_regels
    for naam, items in skill_regels.actief("jas").items():
        regels.extend(Regel.van(naam, d) for d in items)
    ids = [r.id for r in regels]
    if len(ids) != len(set(ids)):
        raise ValueError("dubbele regel-id's")
    return tuple(regels)


def regeldetectoren() -> list[RegelDetector]:
    per: dict[str, list[Regel]] = {}
    for r in alle_regels():
        per.setdefault(r.detector, []).append(r)
    return [RegelDetector(naam, tuple(rs)) for naam, rs in per.items()]
