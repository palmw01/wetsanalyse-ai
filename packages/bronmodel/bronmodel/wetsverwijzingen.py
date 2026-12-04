"""Welke wetsverwijzingen noemt een tekst? Voor de documenten van de api (plan kennis-retrieval, X1a: *noemt*).

Geen tweede herkenning naast de bestaande (§6a.4): de vormen komen uit de importer (`bwb.references`: "artikel 25, eerste
lid, van de Invorderingswet 1990", "artikel 6:7 Awb", de afkortingen) en uit `regelingnamen` (de vormen van graph-qa:
"6:162 BW", een titel als "Participatiewet" of "Wet langdurige zorg"). Wat hier bij komt, is wat een document anders maakt
dan een wettekst: er is geen eigen regeling waar een kale "artikel 4" naar wijst, en welke regeling een naam aanwijst
beslissen de namen in de graaf (`Namen`), niet een vaste lijst.

Herkennen is nooit raden. Een naam die de graaf en de afkortingen niet kennen, levert een verwijzing zonder BWB-id; een
woord na "van de" dat geen regeling is ("artikel 5 van de arbeidsovereenkomst"), "van die notitie" en een verwijzing
binnen het document zelf leveren niets. Een kale "artikel 4" krijgt alleen een regeling als de titel of de kop van het
document precies één regeling noemt (`regeling_uit`), en dan heet dat *afgeleid*. Wat de graaf over een artikel weet (in
de graaf, vervallen), beslist de api: deze module leest geen graaf.

Offsets zijn Unicode-codepoints in de tekst, zoals de tekstankers en de chunks.

**De toestand** van een verwijzing (`toestand`, `te_vragen`, `knoopstanden_query`) is één regel voor wie de graaf wel
leest: de api voor een document (X1a) en graph-qa voor de vraag van een beurt (X2a, de ankerstap). De module leest zelf
geen graaf; de lezer voert de query uit en geeft de knopen terug.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from . import regelingnamen
from .bwb.afkortingen import AFKORTING_BWB, zoek_bwb_id
from .bwb.references import _BW_NA_BOEK, _NAAM_NA_ARTIKEL, _TEXT_REF, _WOORD, deeldoelen
from .vindplaats import vindplaats

ARTIKEL, REGELING = "artikel", "regeling"
#: "art. 49 Iw 1990": de vorm van de importer, met "art." als afkorting van "artikel" (de vorm van `regelingnamen.AFK_RE`).
if r"\b[Aa]rtikel(?:en)?\s+" not in _TEXT_REF.pattern:  # pragma: no cover – een wijziging aan de importer
    raise RuntimeError("de vorm van references._TEXT_REF is veranderd: pas _TEXT_REF_ART aan")
#: Een beleidsregel als de Leidraad Invordering 2008 is ingedeeld in divisies, en de praktijk noemt ze ook zo: "divisie 25",
#: "onderdeel 25.1.3" (eindmeting spoor X, BK-05). "Onderdeel" alleen met een nummer met een punt: "onderdeel a" en
#: "onderdeel 2" zijn delen van een artikel, geen vindplaats.
_VINDPLAATSWOORD = r"(?:[Aa]rtikel(?:en)?\s+|[Aa]rt\.\s*|[Dd]ivisie\s+|[Oo]nderdeel\s+(?=\d+[a-z]*\.\d))"
_TEXT_REF_ART = re.compile(_TEXT_REF.pattern.replace(r"\b[Aa]rtikel(?:en)?\s+", rf"\b{_VINDPLAATSWOORD}"))
#: De vindplaats ná de naam van een regeling: "Leidraad Invordering 2008, artikel 25", "Leidraad Invordering 2008
#: (divisie 25)", "Leidraad Invordering 2008, onderdeel 25.1.3" (X1a miste die vorm; eindmeting spoor X, BK-05).
_PLEK_NA_NAAM = re.compile(rf"(?:,[^\S\n]*|[^\S\n]*\([^\S\n]*){_VINDPLAATSWOORD}"
                           r"(?P<nummer>\d+[a-z]*(?:[.:]\d+[a-z]*)*)(?!\w|[.:]\d)")
#: Wat na zo'n nummer een andere regeling aanwijst ("…, artikel 3 van de Awb", "…, artikel 3 Awb"): dan hoort het nummer
#: niet bij de naam ervoor.
_ANDERE_NAAM = re.compile(r"(?:[\s,]+(?:\w+\s+lid,?\s*)?(?:van|uit)\s|\s+[A-Z])")
_SLUITHAAK = re.compile(r"[^\S\n]*\)")
#: Een lid achter een kaal artikelnummer: "artikel 25, derde lid", "artikel 9 lid 2".
_LID_ERNA = re.compile(rf"(?:,\s*|\s+)(?:(?:{_WOORD})\s+lid|lid\s+\d+[a-z]?)\b", re.IGNORECASE)
#: Wat aan het eind van een stuk opsomming niet bij het artikel hoort: ", of", " en", " tot en met".
_VOEGWOORD_EIND = re.compile(r"(?:[\s,;]+(?:en|of|tot en met|dan wel))*[\s,;]*$")
_NAAM_NA_LID = re.compile(r",?[^\S\n]+")
#: Wat vóór "6:162 BW" bij de verwijzing hoort.
_ARTIKEL_ERVOOR = re.compile(r"\b(?:[Aa]rtikel|[Aa]rt\.)\s*$")
#: Een naam direct achter een woord als dit hoort bij de titel van een andere regeling ("Uitvoeringsbesluit Algemene wet
#: …" is niet de Awb): dan telt de naam niet als vermelding.
_TITELWOORD_ERVOOR = re.compile(r"(?<![\w-])[A-Za-z]*(?:besluit|regeling|beschikking|reglement|wijzigingswet|"
                                r"invoeringswet)\s+$", re.IGNORECASE)
_JAARTAL = re.compile(r"\s+(?:18|19|20)\d{2}$")
#: Titels korter dan dit zoekt de code niet los in de tekst: te gewoon.
MIN_TITEL = 8


def _norm(naam: str) -> str:
    return " ".join(naam.split())


def _patroon(naam: str) -> str:
    """Een naam als patroon: witruimte mag een regeleinde zijn (een PDF breekt een titel over twee regels)."""
    return r"\s+".join(re.escape(d) for d in naam.split())


@dataclass(frozen=True)
class Regeling:
    """Een regeling zoals de graaf haar kent: het BWB-id, de citeertitel en de afkortingen."""

    bwb_id: str
    citeertitel: str = ""
    afkortingen: tuple[str, ...] = ()


class Namen:
    """Welke regeling een naam aanwijst. Een titel (citeertitel, en zonder jaartal: "Invorderingswet") telt zonder
    hoofdletters; een afkorting alleen zoals ze geschreven is ("IW" en "Iw", maar geen "wa" voor de Wet op de accijns).
    Daarnaast de afkortingen van de importer (`AFKORTING_BWB`), ook van regelingen buiten de graaf. Een naam die bij meer
    regelingen hoort, wijst er geen aan; het Burgerlijk Wetboek kiest zijn boek uit het artikelnummer ("6:162")."""

    def __init__(self, regelingen: Iterable[Regeling] = ()):
        self.titels: dict[str, set[str]] = {}
        self.afkortingen: dict[str, set[str]] = {}
        for afk, bwb in AFKORTING_BWB.items():
            self.afkortingen.setdefault(afk, set()).add(bwb)
        for r in regelingen:
            if r.citeertitel:
                for t in {_norm(r.citeertitel), _JAARTAL.sub("", _norm(r.citeertitel))}:
                    self.titels.setdefault(t.casefold(), set()).add(r.bwb_id)
            for a in r.afkortingen:
                for t in {_norm(a), _JAARTAL.sub("", _norm(a))}:
                    if len(t) >= 2:
                        self.afkortingen.setdefault(t, set()).add(r.bwb_id)
        titels = sorted(self.titels, key=len, reverse=True)
        afk = sorted(self.afkortingen, key=len, reverse=True)
        alles = [f"(?i:{_patroon(t)})" for t in titels] + [_patroon(a) for a in afk]
        alles.sort(key=len, reverse=True)
        self._op_plek = re.compile(rf"(?:{'|'.join(alles)})(?![\w-])") if alles else None
        los = [_patroon(t) for t in titels if len(t) >= MIN_TITEL]
        self._los = re.compile(rf"(?<![\w-])(?:{'|'.join(los)})(?![\w-])", re.IGNORECASE) if los else None

    def bwb(self, naam: str, artikel: str | None = None) -> str | None:
        """Het BWB-id bij een naam zoals de tekst hem schrijft, of None (onbekend of dubbelzinnig)."""
        naam = _norm(naam)
        if naam.upper() == "BW" or naam.casefold() == "burgerlijk wetboek":
            return zoek_bwb_id("BW", artikel or "")
        ids = self.afkortingen.get(naam) or self.titels.get(naam.casefold()) or set()
        return next(iter(ids)) if len(ids) == 1 else None

    def op_plek(self, tekst: str, pos: int) -> re.Match[str] | None:
        """De langste bekende naam die op `pos` begint."""
        return self._op_plek.match(tekst, pos) if self._op_plek else None

    def vermeldingen(self, tekst: str) -> Iterable[re.Match[str]]:
        """Elke titel van een bekende regeling in de tekst."""
        return self._los.finditer(tekst) if self._los else ()


@dataclass(frozen=True)
class Wetsverwijzing:
    """Eén verwijzing in een tekst: een artikel (`soort` artikel) of een regeling bij naam (`soort` regeling).

    `naam` is de regeling zoals de tekst haar schrijft (leeg bij een kale "artikel 4"); `bwb_id` is leeg als de naam
    geen bekende regeling aanwijst. `afgeleid`: de tekst noemt de regeling niet, de titel of de kop wel."""

    start: int
    eind: int
    soort: str
    naam: str = ""
    bwb_id: str = ""
    artikel: str = ""
    lid: str = ""
    afgeleid: bool = False

    @property
    def bron_iri(self) -> str:
        """De bronnode (`bronmodel.vindplaats`): het lid, het artikel of de regeling. Leeg zonder BWB-id."""
        if not self.bwb_id:
            return ""
        if not self.artikel:
            return f"urn:bwb:{self.bwb_id}"
        jci = f"jci1.3:c:{self.bwb_id}&artikel={self.artikel}" + (f"&lid={self.lid}" if self.lid else "")
        v = vindplaats(jci)
        return v.bron_iri if v else ""

    @property
    def artikel_iri(self) -> str:
        """De bronnode van het artikel zelf, zonder lid."""
        return Wetsverwijzing(self.start, self.eind, self.soort, bwb_id=self.bwb_id, artikel=self.artikel).bron_iri


def _lid(tekst: str, artikel: str) -> str:
    """Het lid dat de tekst van de verwijzing aanwijst, als dat er precies één is (`references.deeldoelen`)."""
    doelen = deeldoelen(tekst, artikel)
    leden = {d.lid for d in doelen}
    return (next(iter(leden)) or "") if len(leden) == 1 else ""


def _bw_artikel(bwb: str, artikel: str) -> str:
    """"6:162" binnen Boek 6 is artikel 162: het boeknummer koos de regeling al (zoals `detect_textual_references`)."""
    return artikel.partition(":")[2] if bwb and ":" in artikel and zoek_bwb_id("BW", artikel) == bwb else artikel


def _met_naam(tekst: str, namen: Namen, start: int, pos: int, nummer: str) -> Wetsverwijzing | None:
    """Een artikel gevolgd door een naam op `pos`: de langste bekende naam, anders een titel in een vaste vorm (een
    regeling buiten de graaf, zonder BWB-id), anders een afkorting van de importer. Geen van drieën: geen regeling."""
    if m := namen.op_plek(tekst, pos):
        bwb = namen.bwb(m.group(), nummer)
        eind = m.end()
        if bwb:
            return _artikel(tekst, start, eind, m.group(), bwb, nummer)
        return Wetsverwijzing(start, eind, ARTIKEL, _norm(m.group()), artikel=nummer)
    for vorm in regelingnamen.TITELVORMEN:
        if (t := vorm.match(tekst, pos)) and regelingnamen.titel(t.group("naam")).casefold() not in regelingnamen.GEEN:
            naam = regelingnamen.titel(t.group("naam"))
            return Wetsverwijzing(start, pos + len(naam), ARTIKEL, _norm(naam), artikel=nummer,
                                  lid=_lid(tekst[start:pos + len(naam)], nummer))
    return None


def _artikel(tekst: str, start: int, eind: int, naam: str, bwb: str, nummer: str) -> Wetsverwijzing:
    return Wetsverwijzing(start, eind, ARTIKEL, _norm(naam), bwb, _bw_artikel(bwb, nummer),
                          _lid(tekst[start:eind], nummer))


def _kaal(tekst: str, namen: Namen, start: int, nummer_eind: int, nummer: str) -> Wetsverwijzing:
    """Een artikel zonder regeling ervoor ("artikel 4", "artikel 25, derde lid"): het lid erachter hoort erbij, en staat
    daarna een bekende naam ("artikel 7:10, eerste lid, Awb"), dan is dat de regeling."""
    eind = (m.end() if (m := _LID_ERNA.match(tekst, nummer_eind)) else nummer_eind)
    if eind > nummer_eind and (sep := _NAAM_NA_LID.match(tekst, eind)) and (naam := namen.op_plek(tekst, sep.end())):
        if bwb := namen.bwb(naam.group(), nummer):
            return _artikel(tekst, start, naam.end(), naam.group(), bwb, nummer)
    return Wetsverwijzing(start, eind, ARTIKEL, artikel=nummer, lid=_lid(tekst[start:eind], nummer))


def _artikelen(tekst: str, namen: Namen) -> Iterable[Wetsverwijzing]:
    """De verwijzingen naar een artikel, met de vormen van de importer (`references._TEXT_REF`, `_NAAM_NA_ARTIKEL`)."""
    for m in _TEXT_REF_ART.finditer(tekst):
        nummer, start = m.group("nummer"), m.start()
        if m.group("wet"):
            v = _met_naam(tekst, namen, start, m.start("wet"), nummer)
            yield v if v and v.bwb_id else _kaal(tekst, namen, start, m.end("nummer"), nummer)
            continue
        nm = _NAAM_NA_ARTIKEL.match(tekst, m.end("nummer"))
        if nm is None:
            yield _kaal(tekst, namen, start, m.end("nummer"), nummer)
            continue
        if nm.group("verwijzend") or nm.group("soortnaam"):
            # "van die wet", "van richtlijn (EU) …": een regeling die de tekst niet bij naam noemt.
            continue
        if nm.group("boeknr"):
            if bw := _BW_NA_BOEK.match(tekst, nm.end()):
                boek_nummer = f"{nm.group('boeknr')}:{nummer}"
                if bwb := zoek_bwb_id("BW", boek_nummer):
                    yield Wetsverwijzing(start, bw.end(), ARTIKEL, "BW", bwb, nummer, _lid(tekst[start:bw.end()], nummer))
            continue
        groep = next(g for g in ("naam", "eigennaam", "losse_naam", "afkorting") if nm.group(g))
        # "van de Invorderingswet": de naam begint bij het woord na het lidwoord (de groep), en loopt zo ver als de
        # langste bekende naam.
        if v := _met_naam(tekst, namen, start, nm.start(groep), nummer):
            yield v


def _bw(tekst: str) -> Iterable[Wetsverwijzing]:
    """"6:162 BW", "art. 3:236 BW" (de vorm van `regelingnamen.BW_RE`)."""
    for m in regelingnamen.BW_RE.finditer(tekst):
        boek_nummer = f"{m.group('boek')}:{m.group('artikel')}"
        if not (bwb := zoek_bwb_id("BW", boek_nummer)):
            continue
        voor = _ARTIKEL_ERVOOR.search(tekst, max(0, m.start() - 10), m.start())
        start = voor.start() if voor else m.start()
        yield Wetsverwijzing(start, m.end(), ARTIKEL, "BW", bwb, m.group("artikel"),
                             _lid(tekst[m.start():m.end()], m.group("artikel")))


def _regelingen(tekst: str, namen: Namen) -> Iterable[Wetsverwijzing]:
    """Een regeling bij haar volle naam: een titel die de graaf kent, en anders een titel in een vaste vorm."""
    for m in namen.vermeldingen(tekst):
        yield _vermelding(tekst, namen, m.start(), m.end())
    for vorm in regelingnamen.TITELVORMEN:
        for m in vorm.finditer(tekst):
            naam = regelingnamen.titel(m.group("naam"))
            if naam.casefold() not in regelingnamen.GEEN:
                yield _vermelding(tekst, namen, m.start("naam"), m.start("naam") + len(naam))


def _naam_dan_plek(regelingen: Iterable[Wetsverwijzing], tekst: str) -> Iterable[Wetsverwijzing]:
    """Een bekende regeling met haar vindplaats erachter (`_PLEK_NA_NAAM`): één verwijzing naar dat artikel of die
    divisie, van de naam tot en met het nummer (en het lid of de sluithaak erachter)."""
    for v in regelingen:
        if not v.bwb_id or not (m := _PLEK_NA_NAAM.match(tekst, v.eind)) or _ANDERE_NAAM.match(tekst, m.end()):
            continue
        nummer, eind = m.group("nummer"), m.end()
        if lid := _LID_ERNA.match(tekst, eind):
            eind = lid.end()
        if "(" in m.group() and (haak := _SLUITHAAK.match(tekst, eind)):
            eind = haak.end()
        yield Wetsverwijzing(v.start, eind, ARTIKEL, v.naam, v.bwb_id, _bw_artikel(v.bwb_id, nummer),
                             _lid("artikel " + tekst[m.start("nummer"):eind], nummer))


def _vermelding(tekst: str, namen: Namen, start: int, eind: int) -> Wetsverwijzing:
    """Een regeling bij naam. Staat er een woord als "Uitvoeringsbesluit" vlak voor, dan noemt de tekst een andere
    regeling, die naar deze heet: die naam telt, en kent de graaf hem niet, dan heeft hij geen BWB-id."""
    if voor := _TITELWOORD_ERVOOR.search(tekst, max(0, start - 40), start):
        start = voor.start()
    naam = _norm(tekst[start:eind])
    return Wetsverwijzing(start, eind, REGELING, naam, namen.bwb(naam) or "")


#: Een woord dat een PDF aan het eind van een regel afbreekt, staat in de tekstlaag met dit teken op de plek van het
#: streepje ("jonggehandi\ufffecapten"; `documenten_store.AFBREEKTEKEN`, meting 4d). Voor de herkenning hoort het woord
#: aaneen; de offsets blijven die van de tekst.
AFBREEKTEKEN = "\ufffe"


def herken(tekst: str, namen: Namen | None = None) -> list[Wetsverwijzing]:
    """De wetsverwijzingen in `tekst`, in volgorde en zonder overlap: een verwijzing naar een artikel gaat voor een
    vermelding van een regeling op dezelfde plek, en bij gelijke soort de eerste en dan de langste."""
    if AFBREEKTEKEN not in tekst:
        return _herken(tekst, namen or Namen())
    plek = [i for i, teken in enumerate(tekst) if teken != AFBREEKTEKEN]
    plek.append(len(tekst))
    return [Wetsverwijzing(plek[v.start], plek[v.eind - 1] + 1, v.soort, v.naam, v.bwb_id, v.artikel, v.lid, v.afgeleid)
            for v in _herken(tekst.replace(AFBREEKTEKEN, ""), namen or Namen())]


def _herken(tekst: str, namen: Namen) -> list[Wetsverwijzing]:
    regelingen = sorted(_regelingen(tekst, namen), key=lambda v: (v.start, -v.eind, not v.bwb_id))
    artikelen = sorted([*_artikelen(tekst, namen), *_bw(tekst), *_naam_dan_plek(regelingen, tekst)],
                       key=lambda v: (v.start, -v.eind))
    uit: list[Wetsverwijzing] = []
    for v in artikelen:
        u = uit[-1] if uit else None
        if u and u.start < v.start < u.eind and u.bwb_id == v.bwb_id and u.naam == v.naam:
            # "artikel 6a of artikel 28 van de Wet …": de naam hoort bij allebei, en elk houdt zijn eigen stuk tekst.
            eigen = _VOEGWOORD_EIND.sub("", tekst[u.start:v.start])
            uit[-1] = Wetsverwijzing(u.start, u.start + len(eigen), u.soort, u.naam, u.bwb_id, u.artikel, u.lid,
                                     u.afgeleid)
        if not uit or v.start >= uit[-1].eind:
            uit.append(v)
    for v in regelingen:
        if not any(v.start < u.eind and u.start < v.eind for u in uit):
            uit.append(v)
    return sorted(uit, key=lambda v: v.start)


def regeling_uit(teksten: Iterable[str | None], namen: Namen) -> str:
    """De regeling die de titel of de kop noemt, als dat er precies één is; anders leeg."""
    ids = {v.bwb_id for t in teksten if t for v in herken(t, namen)}
    ids.discard("")
    return next(iter(ids)) if len(ids) == 1 else ""


def met_context(verwijzingen: list[Wetsverwijzing], regeling: str) -> list[Wetsverwijzing]:
    """Een kale "artikel 4" krijgt de regeling uit de titel of de kop (`regeling_uit`), met `afgeleid`."""
    if not regeling:
        return verwijzingen
    return [Wetsverwijzing(v.start, v.eind, v.soort, v.naam, regeling, _bw_artikel(regeling, v.artikel), v.lid, True)
            if v.soort == ARTIKEL and not v.naam and not v.bwb_id else v for v in verwijzingen]


# --- de toestand van een verwijzing (X1a, X1c, X2a) -------------------------------------------------------------------

IN_GRAAF, BUITEN_GRAAF, VERVALLEN, ONBEKEND, AFGELEID = "in_graaf", "buiten_graaf", "vervallen", "onbekend", "afgeleid"
NIET_IN_REGELING = "niet_in_regeling"
STATUSSEN = (IN_GRAAF, BUITEN_GRAAF, VERVALLEN, NIET_IN_REGELING, ONBEKEND, AFGELEID)
#: Zoveel bronnodes per graafvraag.
PER_VRAAG = 200
#: Alleen een bronnode in deze vorm gaat een query in (hij komt uit `vindplaats`, maar de graaf is de grens).
_IRI = re.compile(r"urn:bwb:BWB[RV]\d+(?::[a-z]+:[A-Za-z0-9%._~-]+)*")
_PREFIX = "PREFIX bwb: <urn:bwb-ns:>\n"


def te_vragen(verwijzingen: Iterable[Wetsverwijzing]) -> set[str]:
    """De bronnodes waarvan de status de graaf moet zeggen: van elk artikel het artikel en, met een lid, het lid."""
    uit: set[str] = set()
    for v in verwijzingen:
        if v.soort == ARTIKEL and v.bwb_id:
            uit |= {v.artikel_iri, v.bron_iri} - {""}
    return uit


#: Een artikel met een punt in zijn nummer ("25.1.3"): in een beleidsregel een divisie, die de importer op haar `id:`-iri
#: schrijft (`…:id:BWBR0024096%2FCirculaire.divisie25%2F…`), niet op `…:artikel:25.1.3`.
_DECIMAAL = re.compile(r"(?P<regeling>urn:bwb:BWB[RV]\d+:)artikel:(?P<nummer>\d+[a-z]*(?:\.\d+[a-z]*)+)")


class Knopen(dict[str, str]):
    """Per bronnode die de graaf kent zijn `bwb:status` (`knoopstanden_query`), en in `echt` per gevraagde iri van een
    divisie de knoop die de graaf voor haar nummer heeft (`_DECIMAAL`)."""

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.echt: dict[str, str] = {}

    @classmethod
    def uit(cls, rijen: Iterable[Mapping[str, str]]) -> Knopen:
        """De knopen uit de rijen van `knoopstanden_query` (`n`, `status`, `echt`)."""
        uit = cls()
        for r in rijen:
            if r.get("n"):
                uit[r["n"]] = r.get("status") or ""
                if r.get("echt") and r["echt"] != r["n"]:
                    uit.echt[r["n"]] = r["echt"]
        return uit


def knoopstanden_query(iris: Iterable[str], per_vraag: int = PER_VRAAG) -> list[str]:
    """De SELECT-queries (per `per_vraag` knopen) die per bronnode die de graaf kent zijn `bwb:status` geven (kolommen
    `n`, `status` en `echt`). Een iri buiten de vaste vorm gaat geen query in. Een artikel met een decimaal nummer zoekt de
    graaf ook op `bwb:nummer` binnen de regeling (`echt`): anders was elke divisie van de Leidraad "niet in de regeling"."""
    geldig = sorted({i for i in iris if _IRI.fullmatch(i)})
    queries = []
    for i in range(0, len(geldig), per_vraag):
        deel = geldig[i:i + per_vraag]
        waarden = " ".join(f"<{iri}>" for iri in deel)
        decimaal = " ".join(f'(<{m.group()}> "{m["regeling"]}" "{m["nummer"]}")'
                            for iri in deel if (m := _DECIMAAL.fullmatch(iri)))
        op_nummer = ("UNION { VALUES (?n ?r ?nr) { " + decimaal + " } FILTER NOT EXISTS { ?n a ?t2 } ?e bwb:nummer ?nr . FILTER(STRSTARTS(STR(?e), ?r)) "
                     "OPTIONAL { ?e bwb:status ?s } }") if decimaal else ""
        queries.append(_PREFIX + (f"SELECT ?n (SAMPLE(?s) AS ?status) (SAMPLE(?e) AS ?echt) WHERE {{ VALUES ?n {{ {waarden} }} "
                                  "{ ?n a ?t . BIND(?n AS ?e) OPTIONAL { ?n bwb:status ?s } } " + op_nummer
                                  + " } GROUP BY ?n"))
    return queries


def toestand(v: Wetsverwijzing, regelingen: frozenset[str] | set[str],
             knopen: Mapping[str, str]) -> tuple[str, str, str]:
    """(status, bronnode, graafstatus) van één verwijzing, uit de regelingen in de graaf en de knopen die de graaf kent
    (bronnode → `bwb:status`, `knoopstanden_query`).

    - `in_graaf`: de regeling staat in de graaf en het artikel (of lid) ook;
    - `buiten_graaf`: het BWB-id is bekend, maar de regeling staat niet in de graaf;
    - `vervallen`: het artikel staat in de graaf met de status vervallen (KR4: melden, niet weigeren);
    - `niet_in_regeling`: de regeling staat in de graaf, dit artikel niet: vernummerd, of geschrapt (X1c);
    - `onbekend`: de regeling is niet te bepalen, of de graaf kent dit artikel van die regeling niet;
    - `afgeleid`: de verwijzing noemt geen regeling, de titel of de kop wel, en de graaf kent het artikel daarin.

    Een lid dat de graaf niet kent, wijst naar zijn artikel: minder precies, niet verkeerd."""
    if not v.bwb_id:
        return ONBEKEND, "", ""
    if v.bwb_id not in regelingen:
        return (ONBEKEND if v.afgeleid else BUITEN_GRAAF), ("" if v.afgeleid else v.bron_iri), ""
    if v.soort != ARTIKEL:
        return IN_GRAAF, v.bron_iri, ""
    artikel = v.artikel_iri
    if artikel not in knopen:
        # Bij een afgeleide regeling is een onbekend artikel eerder een teken dat de keuze uit de titel niet klopte.
        return (ONBEKEND if v.afgeleid else NIET_IN_REGELING), "", ""
    graafstatus = knopen[artikel]
    bron = v.bron_iri if v.bron_iri in knopen else artikel
    # Een divisie met een decimaal nummer staat op haar `id:`-iri (`Knopen.echt`); haar lid kent de graaf niet zo.
    bron = getattr(knopen, "echt", {}).get(artikel, bron) if bron == artikel else bron
    if v.afgeleid:
        return AFGELEID, bron, graafstatus
    return (VERVALLEN if graafstatus == "vervallen" else IN_GRAAF), bron, graafstatus
