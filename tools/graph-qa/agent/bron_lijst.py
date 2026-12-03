"""Lijstvragen over een bron naast de wet (ADR-013, ADR-010 laag 2): "geef de 10 meest recente Kamerstukken", "wat is
het laatste stuk van dossier 32140", "de laatste vijf moties van de Eerste Kamer".

Op acceptatie (gesprek e906567a, 9 nov 2026) bladerde het model voor "wat is het laatste stuk" door een dossier van 405
stukken: elf rondes, 264k cache-tokens en twee foute antwoorden, want op nummer staan de letters na de cijfers. Wat er
gevraagd wordt, is een zoekvraag met een volgorde, en die leest de code uit de vraag: de volgorde, het aantal, het
dossier, het soort, een periode, de Kamer en een onderwerp. Lukt dat niet volledig (een woord dat de code niet plaatst
in de vraag naar de inhoud van een stuk), dan geen route: de agent heeft dezelfde tool met dezelfde argumenten.

De argumentnamen komen uit de beschrijving (`ConnectorBeschrijving.filters`, `soorten`, `organen`); er staat hier geen
connector met naam.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, NamedTuple

from bronmodel.connectors import CONNECTORS, ConnectorBeschrijving

from .aanwijzing import _ARTIKEL, lees_aanwijzing

_TELWOORDEN = {"een": 1, "één": 1, "twee": 2, "drie": 3, "vier": 4, "vijf": 5, "zes": 6, "zeven": 7, "acht": 8,
               "negen": 9, "tien": 10, "twaalf": 12, "vijftien": 15, "twintig": 20, "vijfentwintig": 25}
_GETAL = r"\d{1,4}|" + "|".join(sorted(_TELWOORDEN, key=len, reverse=True))
#: "recente" hoort erbij (acceptatie 3 dec 2026: "geef mij de 10 recente kamerstukken" las de code niet, en het model
#: verzon in zijn eigen formulering een onderwerp, "invordering belastingen", dat de lijst filterde).
_NIEUWSTE = r"(?:meest\s+)?recente?|recentste|nieuwste|laatste|jongste"
_OUDSTE = r"oudste|eerste"
_VOLGORDE_RE = re.compile(rf"\b(?:(?P<nieuw>{_NIEUWSTE})|(?P<oud>{_OUDSTE}))\b", re.IGNORECASE)
_AANTAL_RE = re.compile(rf"\b(?:(?P<voor>{_GETAL})\s+(?:{_NIEUWSTE}|{_OUDSTE})|(?:{_NIEUWSTE}|{_OUDSTE})\s+(?P<na>{_GETAL}))\b",
                        re.IGNORECASE)
#: Eén stuk: "het laatste stuk", "wat is de nieuwste motie", "de meest recente brief".
_EEN_RE = re.compile(rf"\b(?:het|de)\s+(?:{_NIEUWSTE}|{_OUDSTE})\s+(?!\d)(?!(?:{_GETAL})\b)\w+", re.IGNORECASE)
#: Een vraag naar wat er in een stuk staat, is geen lijstvraag.
_INHOUD_RE = re.compile(r"\b(?:staat\s+er|zegt|zeggen|samenvat\w*|inhoud|uitleg|leg\s+uit|waarom|bedoel\w*|"
                        r"lees|citeer|wat\s+vind|betekent|betekenis|definitie|houdt\b.*\bin)\b", re.IGNORECASE)
#: Een vraag naar wat iets is ("Wat is een inwerkingtredingsbesluit?"): met alleen een soort stuk en verder niets is dat
#: een begripsvraag, geen lijst (meting Staatsblad en Staatscourant, 11 nov 2026). "Wat is het laatste …" en "Wat zijn de
#: moties van de Eerste Kamer?" hebben een volgorde of filter en blijven een lijst.
#: "Geef alle …": een volle pagina, niet de standaard tien (meting Rechtspraak ronde 2, R23: 10 van de 11).
_ALLE_RE = re.compile(r"\balle\b", re.IGNORECASE)
_BEGRIP_RE = re.compile(r"^\s*wat\s+(?:is|zijn|was|waren)\b", re.IGNORECASE)
#: Een dossier met zijn woord ("dossier 33755"), of een kaal nummer van vijf cijfers na "bij", "in", "uit" of "van"
#: ("Hoeveel amendementen zijn er bij 36602?", Kamerstukken ronde 6, K10: zonder het woord ging de telvraag naar het model).
#: Vijf cijfers, want een jaartal heeft er vier; alleen met een streepje een subdossier ("36200-IX"). Het geldt alleen voor
#: een connector met een dossierfilter (`_arg(c, "reeks")`); bij een andere blijft het nummer over en is het geen lijstvraag.
_DOSSIER_RE = re.compile(r"\b(?:(?:dossier(?:nummer)?|kamerstukdossier|kamerdossier)\s+(?P<d>\d{4,6}(?:[- ](?:[IVXLC]{1,6}|[A-Z]))?)"
                         r"|(?<=\b(?:bij|uit|van) )(?:het\s+)?(?P<k>\d{5}(?:-(?:[IVXLC]{1,6}|[A-Z]))?)"
                         r"|(?<=\bin )(?P<i>\d{5}(?:-(?:[IVXLC]{1,6}|[A-Z]))?))\b",
                         re.IGNORECASE)
_JAAR = r"(?:19|20)\d{2}"
#: Een periode: "uit 2023 en 2024", "2023-2024", "tussen 2020 en 2022", "van 2020 tot en met 2022". Vóór de losse jaren,
#: anders werd "uit 2023 en 2024" alleen 2023 (analyse meting bekendmakingen, 10 nov 2026).
_PERIODE_RE = re.compile(rf"\b(?:(?:tussen|in|uit|van)\s+)?(?P<a>{_JAAR})\s*(?:-|–|/|\ben\b|\bt/m\b|\btot\s+en\s+met\b)\s*"
                         rf"(?P<b>{_JAAR})\b", re.IGNORECASE)
#: Eén jaar met een voorzetsel. "van 2018" is "in 2018": "de verbeterbladen in het Staatsblad van 2018" verloor het jaar
#: (meting bekendmakingen B11, 10 nov 2026).
_JAAR_RE = re.compile(rf"\b(?:(?P<sinds>sinds|vanaf|na)\s+(?P<j1>{_JAAR})|(?P<in>in|uit|van)\s+(?P<j2>{_JAAR})"
                      rf"|(?P<tot>tot|voor)\s+(?P<j3>{_JAAR}))\b", re.IGNORECASE)
_MAANDEN = ("januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
            "november", "december")
#: Een maand met jaar: "in maart 2025", "sinds juni 2024", "voor januari 2026". Vóór de periode en de losse jaren, anders
#: bleef "maart" over en ging de vraag naar het model (meting Rechtspraak R04, 11 nov 2026).
_MAAND_RE = re.compile(rf"\b(?:(?P<sinds>sinds|vanaf|na)|(?P<in>in|uit|van)|(?P<tot>tot|voor))?\s*"
                       rf"(?P<maand>{'|'.join(_MAANDEN)})\s+(?P<jaar>{_JAAR})\b", re.IGNORECASE)
#: Een periode tegenover vandaag: "van afgelopen maand", "deze week", "vorig jaar", "de afgelopen 3 maanden", "sinds vorige
#: week", "van gisteren". Acceptatie 24 nov 2026 (gesprek e7e2fb16): "de kamerstukken over invordering van afgelopen maand"
#: werd de zoektekst "invordering afgelopen maand", zonder datumfilter, en gaf 25 stukken uit 1995–2026. De code rekent de
#: datums uit tegenover vandaag; de zoekvraag onder de lijst noemt ze, en de kanttekening zegt hoe de woorden zijn gelezen.
_EENHEID = r"dag|dagen|week|weken|maand|maanden|kwartaal|kwartalen|jaar|jaren"
_RELATIEF_RE = re.compile(
    rf"\b(?:(?P<sinds>sinds|vanaf)\s+|(?:van|uit|in|over|gedurende|tijdens|binnen)\s+)?(?:(?:de|het)\s+)?(?:"
    rf"(?P<dit>deze|dit|huidige)\s+(?P<e1>week|maand|kwartaal|jaar)"
    rf"|(?P<vorig>vorige|vorig)\s+(?P<e2>week|maand|kwartaal|jaar)"
    rf"|(?P<afgelopen>afgelopen|laatste|voorbije|verstreken)\s+(?:(?P<n>{_GETAL})\s+)?(?P<e3>{_EENHEID})"
    rf"|(?P<dag>vandaag|gisteren|eergisteren))\b", re.IGNORECASE)
#: Woorden over tijd die geen zoektekst zijn: blijft er na het lezen zo'n woord over, dan kon de code de periode niet
#: plaatsen ("de recente stukken", "een paar weken geleden") en leest het model de vraag. Nooit als woorden in de tekst
#: zoeken, want dan wordt het een lijst zonder datumfilter (zie `_RELATIEF_RE`).
_TIJDWOORDEN = frozenset("""dag dagen week weken maand maanden kwartaal kwartalen jaar jaren afgelopen vorige vorig
    voorbije verstreken deze dit huidige vandaag gisteren eergisteren morgen recent recente recentelijk onlangs
    kortgeleden geleden binnenkort periode tijdje""".split())
#: Een telvraag: "hoeveel …", "het aantal …", "hoe vaak …". Het antwoord is het totaal van de bron, niet een schatting
#: (Kamerstukken ronde 4, K26; Rechtspraak ronde 3, R22).
_TEL_RE = re.compile(r"^\s*(?:hoeveel|hoe\s+vaak|(?:wat\s+is\s+)?(?:het\s+)?aantal)\b", re.IGNORECASE)
#: Een verdeling: "hoe verdelen de uitspraken zich over de instanties", "hoeveel uitspraken per instantie". Het woord na
#: "over de" of "per" wijst een telling van de bron aan (`per_<woord>` in het resultaat, `Telling.per`).
_VERDELING_RE = re.compile(r"\bhoe\s+(?:verdel\w*|verdeeld|is\s+de\s+verdeling\s+van)\b|\bverdeling\b", re.IGNORECASE)
_PER_RE = re.compile(r"\b(?:zich\s++)?(?:over\s++(?:de|het)|per)\s++(?P<w>[A-Za-zÀ-ÿ]++)\s*+[?.!]?\s*+$|\bper\s++(?P<p>[A-Za-zÀ-ÿ]++)\b",
                     re.IGNORECASE)
#: Woorden in de titel: "hebben de Douanewet in de titel", "met 'invorderingsrente' in hun titel".
_TITEL_RE = re.compile(r"\b(?:met|hebben|heeft|dragen|draagt|staat|staan)\s+(?:de\s+|het\s+|een\s+)?(?P<w>[^?.!,;]+?)\s+"
                       r"in\s+(?:de|hun|zijn|haar|het)\s+titel\b", re.IGNORECASE)
#: Stukken die bij een regeling horen, zonder artikel: "Welke Kamerstukken horen bij de Invorderingswet 1990?"
_HOREN_BIJ_RE = re.compile(r"\b(?:horen|hoort|behoren|behoort)\s+bij\b", re.IGNORECASE)
_VERGADERJAAR_RE = re.compile(r"\bvergaderjaar\s+(?P<a>\d{4})\s*[-/]\s*(?P<b>\d{2,4})\b", re.IGNORECASE)
_OVER_RE = re.compile(r"\bover\s+(?:de\s+|het\s+)?(?P<o>[^?.!,;]+)", re.IGNORECASE)
#: Woorden die in een lijstvraag staan zonder iets te zoeken.
_VULWOORDEN = frozenset("""geef mij me toon noem laat zien lijst wat welke wie is zijn de het een van uit bij in op
    met en of er nu ook alle stuk stukken publicaties staan zit zitten gaan gaat graag alsjeblieft aub kun kan je u
    noemen noemt genoemd over horen hoort hoeveel zoek zoeken vind vinden""".split()) | frozenset(
    w for c in CONNECTORS.values() for w in (*c.verzamelnamen, *c.vulwoorden))
#: Werkwoorden die achter het onderwerp staan zonder iets te zoeken: "memories van toelichting over de inkomstenbelasting
#: die in 2024 zijn verschenen" zocht op "inkomstenbelasting verschenen" en vond niets (meting Kamerstukken K09).
_WERKWOORDEN = frozenset("""werd werden wordt worden zijn is was waren verschenen verschijnt gepubliceerd publiceerde
    ingediend gedaan uitgebracht uitgekomen aangenomen verstuurd gestuurd geschreven gemaakt gewezen uitgesproken
    gegeven genomen vastgesteld deed deden doet gaf gaven die dat""".split())
MAX_ONDERWERP = 4
#: Zo veel stukken toont één pagina van de lijstroute: wat het blok `stukken` draagt (`sjablonen.extern.MAX_LIJST`) en wat
#: de zoektools per pagina geven.
MAX_AANTAL = 25


@dataclass(frozen=True)
class Lijstvraag:
    """De zoekvraag die de code uit een lijstvraag las: de connector en de argumenten van zijn zoektool."""
    connector: str
    tool: str
    args: dict[str, Any] = field(default_factory=dict)
    #: Het aantal dat de vraag noemde als dat boven wat een pagina draagt lag ("de 100 nieuwste"): het antwoord zegt dan
    #: dat het er minder toont, in plaats van stil te kappen (externe review, 10 nov 2026).
    gevraagd: int = 0
    #: Een telvraag: het antwoord begint met het aantal uit de bron (`Telling`).
    tellen: bool = False
    #: Bij een verdeling het woord waarover ("instanties"); de node zoekt de telling van de bron erbij (`per_instantie`).
    verdeling: str = ""
    #: Een zin over de grens van de zoekvraag die de code koos, achter de zoekvraag van het blok ("Kamerstukken koppelt
    #: een stuk niet aan een regeling; …").
    kanttekening: str = ""


def _min_maanden(d: date, n: int) -> date:
    """`d` min `n` maanden, op dezelfde dag of de laatste van die maand (31 maart min een maand is 28 of 29 februari)."""
    j, m = divmod(d.year * 12 + d.month - 1 - n, 12)
    m += 1
    volgende = date(j + (m == 12), m % 12 + 1, 1)
    return date(j, m, min(d.day, (volgende - timedelta(days=1)).day))


def _begin(d: date, eenheid: str) -> date:
    """Het begin van de week (maandag), de maand, het kwartaal of het jaar waarin `d` valt."""
    if eenheid == "week":
        return d - timedelta(days=d.weekday())
    if eenheid == "maand":
        return d.replace(day=1)
    if eenheid == "kwartaal":
        return date(d.year, (d.month - 1) // 3 * 3 + 1, 1)
    return date(d.year, 1, 1)


def _terug(d: date, eenheid: str, n: int) -> date:
    """`d` min `n` dagen, weken, maanden, kwartalen of jaren (enkelvoud of meervoud)."""
    if eenheid.startswith("dag"):
        return d - timedelta(days=n)
    if eenheid.startswith("we"):
        return d - timedelta(weeks=n)
    return _min_maanden(d, n * (1 if eenheid.startswith("maand") else 3 if eenheid.startswith("kwarta") else 12))


def _met_lidwoord(eenheid: str) -> str:
    return ("het " if eenheid in ("jaar", "kwartaal") else "de ") + eenheid


def relatieve_periode(m: re.Match[str], vandaag: date) -> tuple[date | None, date | None, str]:
    """(vanaf, tot, uitleg) van een periode tegenover vandaag (`_RELATIEF_RE`). "Deze maand" loopt van de eerste tot
    vandaag, "vorige maand" is de hele kalendermaand ervoor, "afgelopen maand" (en "de afgelopen 3 maanden") telt terug
    vanaf vandaag. Met "sinds" alleen een begin. De uitleg zegt hoe de woorden zijn gelezen: "afgelopen maand" kan ook
    de vorige kalendermaand zijn, en de jurist moet de keuze zien."""
    if (dag := m.group("dag")) is not None:
        d = vandaag - timedelta(days={"vandaag": 0, "gisteren": 1, "eergisteren": 2}[dag.lower()])
        return d, (None if m.group("sinds") else d), ""
    if m.group("dit"):
        e = m.group("e1").lower()
        woorden, vanaf, tot = f"{m.group('dit').lower()} {e}", _begin(vandaag, e), vandaag
        uitleg = f"vanaf het begin van {woorden} tot en met vandaag"
    elif m.group("vorig"):
        e = m.group("e2").lower()
        woorden = f"{m.group('vorig').lower()} {e}"
        vanaf = _begin(_terug(_begin(vandaag, e), e, 1), e)
        tot = _begin(vandaag, e) - timedelta(days=1)
        uitleg = {"week": "de hele week ervoor, maandag tot en met zondag", "maand": "de hele kalendermaand ervoor",
                  "kwartaal": "het hele kwartaal ervoor", "jaar": "het hele kalenderjaar ervoor"}[e]
    else:
        e = m.group("e3").lower()
        n = _getal(m.group("n")) if m.group("n") else 1
        woorden = " ".join(x for x in (m.group("afgelopen").lower(), m.group("n") or "", e) if x)
        vanaf, tot = _terug(vandaag, e, n), vandaag
        uitleg = f"de {m.group('n')} {e}" if m.group("n") else _met_lidwoord(e)
        uitleg += " tot en met vandaag"
    if m.group("sinds"):
        return vanaf, None, ""
    return vanaf, tot, f"“{woorden}” is gelezen als {uitleg}."


def _relatief(c: ConnectorBeschrijving, tekst: str, args: dict[str, Any], vandaag: date) -> tuple[str, str] | None:
    """Een periode tegenover vandaag in de vraag als datumfilter in `args`: (de gelezen woorden, de uitleg), ("", "")
    zonder zo'n periode, of None als de connector niet op datum filtert (dan leest het model de vraag)."""
    if (r := _RELATIEF_RE.search(tekst)) is None:
        return "", ""
    vanaf_arg, tot_arg = _arg(c, "datum", 0), _arg(c, "datum", 1)
    if not (vanaf_arg and tot_arg):
        return None
    vanaf, tot, uitleg = relatieve_periode(r, vandaag)
    if vanaf is not None:
        args[vanaf_arg] = vanaf.isoformat()
    if tot is not None:
        args[tot_arg] = tot.isoformat()
    return r.group(0), uitleg


def _getal(woord: str) -> int:
    return int(woord) if woord.isdigit() else _TELWOORDEN[woord.lower()]


def _arg(c: ConnectorBeschrijving, sleutel: str, index: int = 0) -> str:
    """Het argument van de zoektool dat op dit metadataveld filtert (`MetadataVeld.filters`), of ''."""
    veld = c.veld(sleutel)
    return veld.filters[index] if veld is not None and len(veld.filters) > index else ""


@dataclass
class _Lezing:
    """Wat `lees` stap voor stap uit de vraag haalt: de argumenten van de zoektool en de tekst die nog niet geplaatst is
    (`rest`). Elke stap haalt wat hij plaatst uit `rest`; wat er aan het eind overblijft, moet leeg zijn."""

    c: ConnectorBeschrijving
    tekst: str
    zonder_organen: str
    regelingen: Callable[[str], list[tuple[str, set[str]]]] | None
    vandaag: date
    rest: str = ""
    args: dict[str, Any] = field(default_factory=dict)
    gevraagd: int = 0
    tellen: bool = False
    verdeling: str = ""
    #: (de gelezen woorden, de uitleg) van een periode tegenover vandaag (`_relatief`).
    relatief: tuple[str, str] = ("", "")
    kanttekening: str = ""

    def weg(self, gelezen: str) -> None:
        self.rest = self.rest.replace(gelezen, " ")

    def datumargs(self) -> tuple[str, str]:
        return _arg(self.c, "datum", 0), _arg(self.c, "datum", 1)


#: Een stap van `lees`: False als de code de vraag niet (helemaal) kan lezen; dan geen lijstvraag.
_Stap = Callable[[_Lezing], bool]


def _stap_relatief(lz: _Lezing) -> bool:
    # Vóór de volgorde ("de laatste 3 maanden" is een periode, geen aantal) en vóór het onderwerp na "over" (anders
    # werden de woorden zoektekst).
    if (relatief := _relatief(lz.c, lz.rest, lz.args, lz.vandaag)) is None:
        return False
    lz.relatief = relatief
    if relatief[0]:
        lz.weg(relatief[0])
        lz.zonder_organen = lz.zonder_organen.replace(relatief[0], " ")
    return True


def _stap_telling(lz: _Lezing) -> bool:
    lz.tellen = bool(_TEL_RE.match(lz.tekst))
    per = _PER_RE.search(lz.tekst)
    if _VERDELING_RE.search(lz.tekst) or (lz.tellen and per is not None and per.group("p")):
        # "Hoe verdelen … zich over de instanties?", "hoeveel uitspraken per instantie": een telling per instantie. Zonder
        # woord waarover geen route.
        if per is None:
            return False
        lz.tellen, lz.verdeling = True, (per.group("w") or per.group("p")).lower()
        lz.rest = _VERDELING_RE.sub(" ", lz.rest.replace(per.group(0), " "))
    if lz.tellen:
        lz.rest = _TEL_RE.sub(" ", lz.rest)
    return True


def _stap_titel(lz: _Lezing) -> bool:
    if (t := _TITEL_RE.search(lz.rest)) is None:
        return True
    # Woorden in de titel zijn het titelfilter van de connector (`MetadataVeld("titel", filters=…)`).
    woorden = [w for w in re.findall(r"[0-9A-Za-zÀ-ÿ'-]+", t.group("w")) if w.lower() not in _VULWOORDEN]
    if not woorden or len(woorden) > MAX_ONDERWERP or not (arg := _arg(lz.c, "titel")):
        return False
    lz.args[arg] = " ".join(woorden)
    lz.weg(t.group(0))
    return True


def _stap_volgorde(lz: _Lezing) -> bool:
    c, args = lz.c, lz.args
    if (m := _VOLGORDE_RE.search(lz.zonder_organen)) is None:
        if _ALLE_RE.search(lz.tekst) and "aantal" in _zoekargumenten(c):
            args["aantal"] = MAX_AANTAL
        return True
    volgorde = "nieuwste" if m.group("nieuw") else "oudste"
    if volgorde not in c.volgordes:
        return False
    args["volgorde"] = volgorde
    if (a := _AANTAL_RE.search(lz.zonder_organen)) is not None:
        lz.gevraagd = _getal(a.group("voor") or a.group("na"))
        args["aantal"] = min(max(lz.gevraagd, 1), MAX_AANTAL)
        lz.weg(a.group(0))
    elif (een := _EEN_RE.search(lz.zonder_organen)) and not _meervoud(c, een.group(0).split()[-1]):
        args["aantal"] = 1
    args.setdefault("aantal", MAX_AANTAL if _ALLE_RE.search(lz.tekst) else 10)
    return True


def _stap_dossier(lz: _Lezing) -> bool:
    # Zonder volgorde ("Kamerstukken uit vergaderjaar 2025-2026 over invorderingsrente") kiest de zoektool de volgorde en
    # de pagina: relevantie bij woorden of tekst, een dossier op nummer, anders de nieuwste. Dan moet er wel een filter
    # zijn.
    if (d := _DOSSIER_RE.search(lz.tekst)) and (arg := _arg(lz.c, "reeks")):
        lz.args[arg] = re.sub(r"\s+", "-", d.group("d") or d.group("k") or d.group("i")).upper()
        lz.weg(d.group(0))
    return True


def _stap_soort(lz: _Lezing) -> bool:
    for label, patroon in lz.c.soorten:
        if (s := re.search(patroon, lz.rest, re.IGNORECASE)) and (arg := _arg(lz.c, "soort")):
            # De soort die het brontype zelf is ("uitspraken" bij Rechtspraak) is de algemene naam van een stuk, geen
            # filter: anders sloot "de nieuwste uitspraken van de Hoge Raad" de conclusies stil uit (meting 10 nov 2026).
            if label != lz.c.brontype:
                lz.args[arg] = label
            lz.weg(s.group(0))
            break
    return True


def _stap_regeling(lz: _Lezing) -> bool:
    """Een genoemd artikel (`_wetsverwijzing`), anders een regeling (`_bij_regeling`), anders een naam (`_bij_naam`)."""
    if (wv := _wetsverwijzing(lz.c, lz.rest, lz.regelingen)) is not None:
        if wv is _NIET_EENDUIDIG:
            return False
        lz.args.update(wv[0])
        lz.rest = wv[1]
        return True
    if (rg := _bij_regeling(lz.c, lz.rest, lz.regelingen)) is not None:
        if rg is _NIET_EENDUIDIG:
            return False
        lz.args.update(rg[0])
        lz.rest, lz.kanttekening = rg[1], rg[2]
    elif (bn := _bij_naam(lz.c, lz.rest)) is not None and bn is not _NIET_EENDUIDIG:
        lz.args.update(bn[0])
        lz.rest, lz.kanttekening = bn[1], bn[2]
    return True


def _stap_orgaan(lz: _Lezing) -> bool:
    for orgaan in lz.c.organen:
        # Het eerste dat past: een gerecht bij naam ("Rechtbank Gelderland") staat vóór de soort gerecht erin.
        if re.search(rf"\b{re.escape(orgaan)}\b", lz.rest, re.IGNORECASE) and (arg := _arg(lz.c, "orgaan")):
            lz.args[arg] = orgaan
            lz.rest = re.sub(rf"\b{re.escape(orgaan)}\b", " ", lz.rest, flags=re.IGNORECASE)
            break
    return True


def _stap_vaste_waarden(lz: _Lezing) -> bool:
    for veld in lz.c.metadata:
        # Een veld met vaste waarden ("in het belastingrecht"): het filter krijgt de waarde.
        for waarde, patroon in veld.waarden:
            if veld.filters and (w := re.search(patroon, lz.rest, re.IGNORECASE)):
                lz.args[veld.filters[0]] = waarde
                lz.weg(w.group(0))
                break
    return True


def _stap_vergaderjaar(lz: _Lezing) -> bool:
    if (v := _VERGADERJAAR_RE.search(lz.rest)) and (arg := _arg(lz.c, "jaar")):
        lz.args[arg] = f"{v.group('a')}-{v.group('b')}"
        lz.weg(v.group(0))
    return True


def _stap_maand(lz: _Lezing) -> bool:
    if (mnd := _MAAND_RE.search(lz.rest)) is None:
        return True
    vanaf, tot = lz.datumargs()
    if not (vanaf and tot):
        return False
    j, nr = int(mnd.group("jaar")), _MAANDEN.index(mnd.group("maand").lower()) + 1
    if mnd.group("sinds"):
        lz.args[vanaf] = f"{j}-{nr:02d}"
    elif mnd.group("tot"):
        # "voor maart 2025": tot en met februari.
        vj, vm = (j, nr - 1) if nr > 1 else (j - 1, 12)
        lz.args[tot] = f"{vj}-{vm:02d}"
    else:
        lz.args[vanaf] = lz.args[tot] = f"{j}-{nr:02d}"
    lz.weg(mnd.group(0))
    return True


def _stap_periode(lz: _Lezing) -> bool:
    if (p := _PERIODE_RE.search(lz.rest)) and int(p.group("a")) <= int(p.group("b")):
        vanaf, tot = lz.datumargs()
        if not (vanaf and tot):
            return False
        lz.args[vanaf], lz.args[tot] = p.group("a"), p.group("b")
        lz.weg(p.group(0))
    return True


def _stap_jaren(lz: _Lezing) -> bool:
    for j in _JAAR_RE.finditer(lz.rest):
        vanaf, tot = lz.datumargs()
        if j.group("sinds") and vanaf:
            lz.args[vanaf] = j.group("j1")
        elif j.group("in") and vanaf and tot:
            lz.args[vanaf] = lz.args[tot] = j.group("j2")
        elif j.group("tot") and tot:
            lz.args[tot] = str(int(j.group("j3")) - 1)
        lz.weg(j.group(0))
    return True


def _stap_onderwerp(lz: _Lezing) -> bool:
    if (o := _OVER_RE.search(lz.rest)) is None:
        return True
    woorden = [w for w in re.findall(r"[0-9A-Za-zÀ-ÿ'-]+", o.group("o"))
               if w.lower() not in _VULWOORDEN and w.lower() not in _WERKWOORDEN]
    if any(w.lower() in _TIJDWOORDEN for w in woorden):
        # Een tijdwoord dat de code niet als periode las, is geen zoektekst (zie `_TIJDWOORDEN`).
        return False
    if woorden and (len(woorden) > MAX_ONDERWERP or "tekst" not in _zoekargumenten(lz.c)):
        return False
    if woorden:
        lz.args["tekst"] = f'"{" ".join(woorden)}"' if len(woorden) > 1 else woorden[0]
    # Zonder woorden ging het "over" iets dat de code al plaatste ("gaan over artikel 36 Iw").
    lz.weg(o.group(0))
    return True


def _stap_alles_geplaatst(lz: _Lezing) -> bool:
    lz.rest = _VOLGORDE_RE.sub(" ", lz.rest)
    # Een woord dat de bron aanwijst ("jurisprudentie", "rechtspraak") zoekt niets.
    lz.rest = " ".join(w for w in lz.rest.split() if not _bronwoord(lz.c, w))
    if not lz.args:
        return False
    if _BEGRIP_RE.match(lz.tekst) and set(lz.args) <= {_arg(lz.c, "soort")}:
        return False
    # Wat er overblijft, moet leeg zijn: een woord dat de code niet plaatst, is een vraag die het model beter leest.
    # Ook een getal: een jaartal of nummer dat de code niet plaatste, is een filter dat anders stil wegvalt ("uit 2023 en
    # 2024" werd alleen 2023, meting bekendmakingen 10 nov 2026). Aantal, dossier en vergaderjaar zijn al uit `rest`.
    over = [w for w in re.findall(r"[0-9A-Za-zÀ-ÿ]+", lz.rest)
            if w.lower() not in _VULWOORDEN and w.lower() not in _WERKWOORDEN]
    return not over


def _stap_recent_eerst(lz: _Lezing) -> bool:
    if lz.relatief[0] and "volgorde" not in lz.args and "nieuwste" in lz.c.volgordes and not lz.tellen:
        # "Van afgelopen maand" vraagt wat er recent is: de nieuwste eerst, niet de meest relevante (acceptatie 24 nov
        # 2026). Een eigen volgorde in de vraag gaat voor; een telvraag heeft geen volgorde nodig.
        lz.args["volgorde"] = "nieuwste"
    return True


#: De stappen van `lees`, in deze volgorde: wat een stap uit `rest` haalt, ziet de volgende niet meer.
_STAPPEN: tuple[_Stap, ...] = (
    _stap_relatief, _stap_telling, _stap_titel, _stap_volgorde, _stap_dossier, _stap_soort, _stap_regeling,
    _stap_orgaan, _stap_vaste_waarden, _stap_vergaderjaar, _stap_maand, _stap_periode, _stap_jaren, _stap_onderwerp,
    _stap_alles_geplaatst, _stap_recent_eerst,
)


def lees(vraag: str, aan: frozenset[str],
         regelingen: Callable[[str], list[tuple[str, set[str]]]] | None = None,
         vandaag: date | None = None) -> Lijstvraag | None:
    """De lijstvraag in de vraag, voor een connector die aanstaat en de vraag herkent; None als het geen lijstvraag is
    of de code haar niet helemaal kan lezen. `vandaag` is voor een periode als "afgelopen maand" (standaard de dag zelf)."""
    tekst = " ".join((vraag or "").split())
    if _INHOUD_RE.search(tekst):
        return None
    c = next((c for c in CONNECTORS.values() if c.naam in aan and c.volgordes and _herkent(c, tekst)), None)
    if c is None or c.geciteerd(tekst) or not (zoektool := sorted(c.tools - {c.leestool})):
        return None
    # Een orgaan is geen volgorde: "Eerste Kamer" las als "eerste", dus oudste eerst (acceptatie 9 nov 2026).
    lz = _Lezing(c, tekst, _zonder_organen(c, tekst), regelingen, vandaag or date.today(), rest=tekst)
    if not all(stap(lz) for stap in _STAPPEN):
        return None
    kanttekening = " ".join(filter(None, [lz.relatief[1], lz.kanttekening]))
    return Lijstvraag(c.naam, zoektool[0], lz.args, lz.gevraagd if lz.gevraagd > MAX_AANTAL else 0, lz.tellen,
                      lz.verdeling, kanttekening)


class _Filter(NamedTuple):
    """Wat een vraag aan filters oplevert: de argumenten, de rest van de tekst en een kanttekening voor de lezer."""

    args: dict[str, Any]
    rest: str
    kanttekening: str = ""


#: De vraag noemt wel iets (een artikel, een regeling), maar de code kan het niet eenduidig plaatsen: de agent leest hem.
_NIET_EENDUIDIG = _Filter({}, "")


def _wetsverwijzing(c: ConnectorBeschrijving, tekst: str,
                    regelingen: Callable[[str], list[tuple[str, set[str]]]] | None):
    """Een genoemde bepaling als filter, voor een connector met het metadataveld `wetsverwijzing` (Rechtspraak: de
    uitspraken die een artikel noemen): (argumenten, de rest van de tekst). None als de tekst geen artikel noemt; een lege
    tuple als hij er een noemt dat de code niet eenduidig kan plaatsen (meer artikelen, geen of meer regelingen, of geen
    graaf): dan leest de agent de vraag."""
    veld = c.veld("wetsverwijzing")
    aw = lees_aanwijzing(tekst)
    if veld is None or len(veld.filters) < 2 or not aw.artikelen:
        return None
    if len(aw.artikelen) != 1 or aw.leden or regelingen is None:
        return _NIET_EENDUIDIG
    genoemd = _zonder_ingesloten(regelingen(tekst), tekst)
    if len(genoemd) != 1:
        return _NIET_EENDUIDIG
    bwb_id, namen = genoemd[0]
    rest = _ARTIKEL.sub(" ", tekst)
    for naam in sorted(namen, key=len, reverse=True):
        rest = re.sub(rf"(?<![\w.]){re.escape(naam)}(?![\w])", " ", rest, flags=re.IGNORECASE)
    return _Filter({veld.filters[0]: bwb_id, veld.filters[1]: aw.artikelen[0]}, rest)


def _bij_regeling(c: ConnectorBeschrijving, tekst: str,
                  regelingen: Callable[[str], list[tuple[str, set[str]]]] | None):
    """Stukken die bij een regeling horen, zonder artikel ("Welke Kamerstukken horen bij de Invorderingswet 1990?"):
    (argumenten, de rest van de tekst, een kanttekening). Een connector die stukken aan een regeling koppelt (het veld
    `wetsverwijzing`) zoekt op het bwb-id; een andere zoekt op de naam in de titel (`MetadataVeld("titel")`), en dat zegt
    de kanttekening. None als de vraag dit niet vraagt of geen regeling noemt; een lege tuple als de code de regeling niet
    eenduidig plaatst (meer dan één, of zonder graaf).

    Ronde 4 Kamerstukken, K17: het model zocht zelf, noemde een dossier 20588 dat KOOP niet kent en zette een
    intrekking bij het verkeerde dossier. Deze vraag is een zoekvraag die de code helemaal leest."""
    if not (h := _HOREN_BIJ_RE.search(tekst)) or lees_aanwijzing(tekst).artikelen:
        return None
    if regelingen is None:
        return _NIET_EENDUIDIG
    genoemd = _zonder_ingesloten(regelingen(tekst), tekst)
    if not genoemd:
        # Geen regeling bij naam: dan is het dit patroon niet ("Welke publicaties horen bij Kamerdossier 36602?" leest het
        # dossierfilter). Wat er overblijft, beslist de rest van `lees`; een naam die de graaf niet kent, blijft over en
        # gaat naar het model (meting Staatsblad ronde 5, B18: de lege tuple brak de hele lijstvraag af, 0 -> 184k).
        return None
    if len(genoemd) != 1 or not (plekken := _plekken(genoemd[0][1], tekst)):
        return _NIET_EENDUIDIG
    bwb_id, _ = genoemd[0]
    a, b = max(plekken, key=lambda p: p[1] - p[0])
    naam = tekst[a:b]
    rest = (tekst[:a] + " " + tekst[b:]).replace(h.group(0), " ")
    if (veld := c.veld("wetsverwijzing")) is not None and veld.filters:
        return _Filter({veld.filters[0]: bwb_id}, rest)
    return _op_naam(c, naam, rest)


def _op_naam(c: ConnectorBeschrijving, naam: str, rest: str):
    """Stukken bij een regeling of wetsvoorstel op naam, bij een connector die ze er niet aan koppelt: de dossiers die zo
    heten (`MetadataVeld("reekstitel")`, als woordgroep), anders de titel van het stuk. De kanttekening zegt wat dat
    betekent; de zoekvraag zegt al waar gezocht is (Kamerstukken ronde 5, K17: de zin stond er twee keer)."""
    if (arg := _arg(c, "reekstitel")):
        return _Filter({arg: naam}, rest, (f"{c.label} koppelt een stuk niet aan een regeling of wetsvoorstel, dus een dossier "
                                   "met een andere titel staat er niet bij."))
    if not (arg := _arg(c, "titel")):
        return _NIET_EENDUIDIG
    return _Filter({arg: naam}, rest, (f"{c.label} koppelt een stuk niet aan een regeling, dus een stuk over de regeling met een "
                               "andere titel staat er niet bij."))


#: "de amendementen bij het Belastingplan 2025": een naam met een hoofdletter aan het eind van de vraag, na "bij het/de".
#: Een regeling uit de graaf gaat via `_bij_regeling`; dit is de naam van een wetsvoorstel of dossier (Kamerstukken ronde 6,
#: K10: het model telde de amendementen zelf, 90 of 92 tegen 88).
_BIJ_NAAM_RE = re.compile(r"(?:\b(?:horen|hoort|behoren|behoort)\s++)?\bbij\s++(?:het|de)\s++(?P<naam>[A-ZÀ-Ý][\wÀ-ÿ-]*+(?:\s++[\wÀ-ÿ-]++){0,5}+)\s*+[?.!]?\s*+$")


def _bij_naam(c: ConnectorBeschrijving, tekst: str):
    """(argumenten, rest, kanttekening) voor "bij het <Naam>", alleen bij een connector met een dossiertitel als filter;
    None als het patroon niet geldt."""
    if not _arg(c, "reekstitel") or not (m := _BIJ_NAAM_RE.search(tekst)):
        return None
    return _op_naam(c, m.group("naam"), tekst[:m.start()] + " " + tekst[m.end():])


def _plekken(namen: set[str], tekst: str) -> list[tuple[int, int]]:
    return [m.span() for n in namen for m in re.finditer(rf"(?<![\w.]){re.escape(n)}(?![\w])", tekst, re.IGNORECASE)]


def _zonder_ingesloten(genoemd: list[tuple[str, set[str]]], tekst: str) -> list[tuple[str, set[str]]]:
    """De regelingen die de tekst zelf noemt: een naam die alleen binnen de naam van een andere staat, telt niet
    ("Uitvoeringsregeling Invorderingswet 1990" noemt de Invorderingswet 1990 niet; meting Rechtspraak R23, 11 nov 2026).
    Een regeling zonder namen (de graaf gaf er geen) blijft staan."""
    if len(genoemd) < 2:
        return genoemd
    plekken = {b: _plekken(n, tekst) for b, n in genoemd}

    def ingesloten(b: str, p: tuple[int, int]) -> bool:
        return any(q != p and q[0] <= p[0] and p[1] <= q[1] for a, qs in plekken.items() if a != b for q in qs)
    return [(b, n) for b, n in genoemd if not plekken[b] or any(not ingesloten(b, p) for p in plekken[b])]


def _bronwoord(c: ConnectorBeschrijving, woord: str) -> bool:
    """Een los woord dat de bron zelf aanwijst ("jurisprudentie", "rechtspraak", "kamerstukken"): een verzamelnaam."""
    w = re.sub(r"[^\w-]", "", woord)
    return bool(w) and any(re.search(p, w, re.IGNORECASE) for p in c.signalen)


def _meervoud(c: ConnectorBeschrijving, woord: str) -> bool:
    """Is het woord na "de laatste" een meervoud ("de laatste moties", "de nieuwste uitspraken")? Dan geen aantal 1. Een
    woord op -en of -s dat een soort van de connector is, maar niet de soort zelf; en "stukken"."""
    w = woord.lower()
    if w == "stukken" or w in c.verzamelnamen:  # meervoud of verzamelnaam
        return True
    return w.endswith(("en", "s")) and any(re.search(p, w, re.IGNORECASE) for _, p in c.soorten) and all(
        w != label.lower() for label, _ in c.soorten)


def _zonder_organen(c: ConnectorBeschrijving, tekst: str) -> str:
    for orgaan in c.organen:
        tekst = re.sub(rf"\b{re.escape(orgaan)}\b", " ", tekst, flags=re.IGNORECASE)
    return tekst


def _herkent(c: ConnectorBeschrijving, tekst: str) -> bool:
    """De connector, een soort stuk van de connector ("de laatste vijf moties") of een dossiernummer ("het laatste stuk
    van dossier 32140"): in een lijstvraag wijst elk daarvan de bron aan."""
    return (c.herkent(tekst) or any(re.search(p, tekst, re.IGNORECASE) for _, p in c.soorten)
            or (bool(_DOSSIER_RE.search(tekst)) and bool(_arg(c, "reeks"))))


def _zoekargumenten(c: ConnectorBeschrijving) -> set[str]:
    from .tools import TOOLS

    return {a for t in TOOLS if t["name"] in c.tools - {c.leestool} for a in t["input_schema"]["properties"]}
