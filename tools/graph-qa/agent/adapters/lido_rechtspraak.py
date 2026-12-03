"""Linked Data Overheid en de open data van de Rechtspraak – de transportlaag onder de Rechtspraaktools (ADR-013).

Alleen lezen, alleen vaste hosts:

- **LiDO** (`linkeddata.overheid.nl/service`, KOOP, CC0): welke uitspraken een wetsartikel noemen;
- **de BWB-zoekdienst** (`zoekservice.overheid.nl/sru`): de toestanddatums van een regeling, voor de terugval;
- **de Rechtspraak** (`data.rechtspraak.nl/uitspraken/content`, Public Domain Mark): de tekst van één uitspraak.

De URL's bouwt deze module, nooit het model; `agent/tools/rechtspraak_tools.py` kiest alleen artikel en ECLI.

Wat de spike van 10 nov 2026 liet zien (`docs/architectuur/metingen/lido-spike-2026-11-10/`), en hoe het hier zit:

- **Een link hangt aan een versie van het artikel**, niet aan het artikel: een uitspraak landt op de versie die gold
  op haar eigen datum (art. 9 Iw: 12 uitspraken op de huidige versie, 196 over alle versies). `koppelingen` loopt
  daarom van de nieuwste versie terug: de vorige versie is die op de dag vóór de begindatum.
- **Twee manieren om een versie te vinden**, en geen van beide is overal compleet. `juriconnect-ref` (bwb-id en
  artikel, met een datum) vond bij de Iw de meeste versies, maar geeft bij de Awb niets. De volledige jci met de datum
  van een bestaande BWB-toestand werkt overal, maar vond bij de Iw minder. Dus eerst de ref, en alleen als die niets
  geeft de jci. LiDO kent geen relatie "vorige versie", dus een lijst is altijd "ten minste deze".
- **De nieuwste toestand kent LiDO vaak nog niet**: de jci-route probeert de nieuwste toestanden tot er één bekend is.
- **`get-links` breekt soms stil af**: HTTP 200 met een JSON-foutmelding midden in de XML (4 % van de versies bij de
  Iw). Elk antwoord wordt eerst als XML gelezen; lukt dat niet, dan dezelfde links uit het RDF-formaat. Lukt ook dat
  niet, dan staat die versie in `onvolledig` – nooit stil een kortere lijst.
- **Begrensd**: hoogstens `MAX_AANROEPEN` per artikel en `MAX_PAGINAS` per versie. Wat daarbuiten valt, staat in
  `onvolledig`, met de telling van LiDO zelf (`totaal_lido`).

Gecachet per artikel (`VERS_S`) en per ECLI, begrensd op aantal en (uitspraken) op bytes. Een uitspraak verandert na
publicatie (een inhoudsindicatie of relatie komt erbij): na `VERS_S` vraagt de adapter alleen de metadata
(`return=META`) en haalt de tekst pas opnieuw als `dcterms:modified` verschilt (log `uitspraak_gewijzigd`). Is de
Rechtspraak dan niet bereikbaar, dan de bewaarde versie met `gevalideerd=False`, nooit stil. Een citaat blijft
herleidbaar via de teksthash.
"""
from __future__ import annotations

import datetime as dt
import logging
import html
import re
import threading
import time
import xml.etree.ElementTree as ET
from collections import OrderedDict
from collections.abc import Callable
from typing import Any, TypeVar, cast
from dataclasses import dataclass, field, replace
from urllib.parse import urlparse

import httpx
from bronmodel import tekst_hash

from .http_beleid import HERHAAL_S, POGINGEN, STANDAARD, TIJDELIJKE_CODES, Statusbeleid, met_herhaling
from ..xml_lezen import lees_xml

logger = logging.getLogger("graph_qa.rechtspraak")
_W = TypeVar("_W")

LIDO_URL = "https://linkeddata.overheid.nl/service"
#: De RDF van één uitspraak bij LiDO, met haar metadata maar zonder tekst.
LIDO_TERMS_URL = "https://linkeddata.overheid.nl/terms/jurisprudentie/id"
BWB_SRU_URL = "https://zoekservice.overheid.nl/sru/Search"
RECHTSPRAAK_URL = "https://data.rechtspraak.nl/uitspraken/content"
ZOEK_URL = "https://data.rechtspraak.nl/uitspraken/zoeken"
WAARDELIJST_URL = "https://data.rechtspraak.nl/Waardelijst"
_HOSTS = {"linkeddata.overheid.nl", "zoekservice.overheid.nl", "data.rechtspraak.nl"}

#: Zo lang geldt een opgehaalde lijst of uitspraak zonder nieuwe vraag aan de dienst. LiDO werkt de links per import
#: bij (de laatste was 2 jul 2026), dus een paar uur is ruim veilig.
VERS_S = 6 * 3600
MAX_CACHE = 64
#: Hoogstens zoveel XML aan uitspraken in de cache; een uitspraak van de Raad van State is al gauw een halve MB.
MAX_CACHE_BYTES = 32 * 1024 * 1024
#: Per artikel hoogstens zoveel aanroepen naar LiDO (versies vinden plus links ophalen). Iw art. 36 kostte er 15.
MAX_AANROEPEN = 80
#: Per versie hoogstens zoveel pagina's van `get-links` (50 per pagina). Awb art. 8:57 noemt er meer dan 10.000.
MAX_PAGINAS = 20
RIJEN = 50
#: Het filter op `get-links` dat alleen de inkomende jurisprudentie laat staan (het facet `obj_type`). Zonder filter
#: komen ook wetten en regelingen mee, met per toestand een identifier, en dan breekt LiDO het antwoord halverwege af
#: (HTTP 200 met een JSON-fout in de XML, ook bij tien rijen).
ALLEEN_JURISPRUDENTIE = "obj_type:Jurisprudentie"
#: Hoogstens zoveel verzoeken per seconde per host. De open data van de Rechtspraak vraagt er hoogstens 10 en "houd
#: rekening met andere gebruikers"; LiDO en de BWB-zoekdienst zijn gedeelde diensten van KOOP. Eén artikel kan tot
#: `MAX_AANROEPEN` aanroepen kosten, dus zonder begrenzer gingen die in één ademteug.
PER_SECONDE = 5
#: De herhaling (`http_beleid`): hier, zodat een test de wachttijd op nul zet.
HERHAAL_S = HERHAAL_S
POGINGEN = POGINGEN
#: Bij LiDO is een 400 een hik die een tel later lukt; elders volgt de status het standaardbeleid.
BELEID = {"linkeddata.overheid.nl": Statusbeleid(tijdelijk=frozenset({400}))}
#: Hoe ver terug: het BWB begint in 2002, LiDO ook.
BEGIN = "2002-01-01"
MAX_VERSIES = 40
#: Zo lang geldt een zoekresultaat van de feed (er komen per dag uitspraken bij) en een waardelijst (die verandert bijna
#: nooit: een nieuw gerecht na een herindeling).
VERS_FEED_S = 15 * 60
VERS_WAARDELIJST_S = 24 * 3600
#: Zoveel treffers geeft de feed hoogstens per verzoek (ook de standaard).
FEED_MAX = 1000

#: `onbereikbaar` bij een netwerkfout, een time-out of een status die na de herhalingen tijdelijk bleef (K16, Kamerstukken
#: ronde 4: `get_uitspraak` gaf "niet bereikbaar" terwijl LiDO antwoordde, en zonder status in de log was de oorzaak niet na
#: te gaan); `bezet` bij een 429, `verzoek_geweigerd` bij een status die de host niet als tijdelijk kent (`BELEID`),
#: `geweigerd` bij een antwoord dat niet te lezen is.
FOUTCODES = ("onbereikbaar", "bezet", "verzoek_geweigerd", "geweigerd", "niet_gevonden")

_RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
_RL = "{http://linkeddata.overheid.nl/terms/}"
_ID_RE = re.compile(r"<id>([^<]+)</id>")


def lido_metadata(tekst: str, ecli: str) -> dict[str, str]:
    """{titel, datum, nummer, rechtsgebied} uit de RDF van een uitspraak bij LiDO; {} als die de ECLI niet beschrijft."""
    root = lees_xml(tekst)
    dct, rl = "{http://purl.org/dc/terms/}", _RL
    if not any((e.text or "").strip() == ecli for e in root.iter(f"{dct}identifier")):
        return {}

    def eerste(tag: str) -> str:
        return next(((e.text or "").strip() for e in root.iter(tag) if (e.text or "").strip()), "")

    return {k: v for k, v in {"titel": eerste(f"{dct}title"), "datum": eerste(f"{rl}heeftUitspraakdatum"),
                              "nummer": eerste(f"{rl}heeftZaaknummer"),
                              "rechtsgebied": eerste(f"{rl}heeftRechtsgebied")}.items() if v}


class RechtspraakFout(RuntimeError):
    """LiDO of de Rechtspraak was niet bruikbaar, met de reden (`FOUTCODES`)."""

    def __init__(self, melding: str, *, code: str = "onbereikbaar", status: int | None = None):
        super().__init__(melding)
        self.code = code
        #: De HTTP-status, als er een was (geen bij een netwerkfout).
        self.status = status


#: De codes van een fout die over de bron zegt, niet over het stuk: de bewaarde versie mag dan, en LiDO is de terugval.
TIJDELIJK = TIJDELIJKE_CODES


def foutcode_van_status(status: int, host: str = "") -> str:
    """De code bij een HTTP-status van 400 of hoger, na de herhalingen, volgens het beleid van de host (`BELEID`)."""
    return BELEID.get(host, STANDAARD).foutcode(status)


@dataclass(frozen=True)
class Link:
    """Eén uitspraak die een versie van het artikel noemt."""
    ecli: str
    #: De titel zoals LiDO die van de Rechtspraak overneemt ("ECLI:… - Hoge Raad, 21-01-2022 / 21/00733"); leeg uit RDF.
    titel: str
    #: "Door computer herkende referentie" (LinkExtractor) of "Redactionele referentie".
    soort_link: str
    versie: str


@dataclass(frozen=True)
class Koppelingen:
    """Wat LiDO bij een artikel noemt, over alle gevonden versies."""
    links: tuple[Link, ...]
    versies: tuple[str, ...]
    #: Versies waarvan niet alles binnenkwam (plafond of kapotte antwoorden), met de reden.
    onvolledig: tuple[tuple[str, str], ...] = ()
    #: De route waarlangs de versies gevonden zijn: "ref" of "jci".
    route: str = ""
    #: Per versie hoeveel jurisprudentie LiDO zelf telt (facet van de eerste pagina).
    totaal_lido: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Treffer:
    """Eén uitspraak uit de zoekfeed: de ECLI, de titel ("ECLI:…, Hoge Raad, 02-10-2026, 26/01026") en de ingekorte
    inhoudsindicatie."""
    ecli: str
    titel: str
    samenvatting: str = ""


@dataclass(frozen=True)
class Feed:
    """Een pagina van de zoekfeed en het totaal dat de Rechtspraak noemt ("Aantal gevonden ECLI's")."""
    treffers: tuple[Treffer, ...]
    totaal: int


@dataclass(frozen=True)
class Instantie:
    """Een gerecht uit de waardelijst Instanties: de URI waarop de feed filtert, de naam, de afkorting (de code in de
    ECLI), het type ("Rechtbank", "Gerechtshof", "TypeHr") en of het nog bestaat."""
    uri: str
    naam: str
    afkorting: str
    type: str
    actief: bool


@dataclass(frozen=True)
class Rechtsgebied:
    uri: str
    naam: str
    ouder: str = ""


@dataclass(frozen=True)
class Document:
    id: str
    xml: bytes
    hash: str
    gewijzigd: str = ""
    #: False als de bewaarde versie niet opnieuw getoetst kon worden (de Rechtspraak was niet bereikbaar).
    gevalideerd: bool = True


def _ids(tekst: str) -> list[str]:
    """De versie-id's in een `get-id`-antwoord; LiDO geeft soms een tweede, kapotte zonder BWB-id ("/bwb/id//…")."""
    return [i for i in _ID_RE.findall(tekst or "") if "/bwb/id//" not in i]


def begindatum(versie: str) -> str:
    """`…/bwb/id/BWBR0004770/2910654/2016-05-01/2016-05-01` → 2016-05-01 (de geldigheid; de zichtdatum staat erna)."""
    delen = versie.rstrip("/").split("/")
    return delen[-2] if len(delen) >= 2 else ""


def _dag_ervoor(datum: str) -> str | None:
    try:
        return (dt.date.fromisoformat(datum) - dt.timedelta(days=1)).isoformat()
    except ValueError:
        return None


def _met_datum(jci: str, datum: str) -> str:
    jci = re.sub(r"&z=[0-9-]+", f"&z={datum}", jci)
    jci = re.sub(r"&g=[0-9-]+", f"&g={datum}", jci)
    if "&g=" not in jci:
        jci += f"&z={datum}&g={datum}"
    return jci


def _gewijzigd_in(root: ET.Element) -> str:
    return next(((e.text or "").strip() for e in root.iter() if e.tag.endswith("modified")), "")


def _gewijzigd(tekst: str) -> str:
    """`dcterms:modified` uit een antwoord met alleen de metadata (`return=META`); leeg als het niet te lezen is, en dan
    haalt de adapter de tekst opnieuw – liever een aanroep te veel dan een verouderde uitspraak."""
    try:
        return _gewijzigd_in(lees_xml(tekst))
    except ET.ParseError:
        return ""


_ATOM = "{http://www.w3.org/2005/Atom}"


def feed_van(tekst: str) -> Feed:
    """De treffers en het totaal uit een Atom-antwoord van de zoekfeed."""
    root = lees_xml(tekst.lstrip("\ufeff"))
    m = re.search(r"(\d+)", root.findtext(f"{_ATOM}subtitle") or "")
    treffers = tuple(Treffer((e.findtext(f"{_ATOM}id") or "").strip(), " ".join((e.findtext(f"{_ATOM}title") or "").split()),
                             " ".join((e.findtext(f"{_ATOM}summary") or "").split()))
                     for e in root.iter(f"{_ATOM}entry"))
    return Feed(tuple(t for t in treffers if t.ecli and t.ecli != "-"), int(m.group(1)) if m else len(treffers))


def instanties_van(tekst: str) -> tuple[Instantie, ...]:
    root = lees_xml(tekst.lstrip("\ufeff"))
    return tuple(Instantie((i.findtext("Identifier") or "").strip(), (i.findtext("Naam") or "").strip(),
                           (i.findtext("Afkorting") or "").strip(), (i.findtext("Type") or "").strip(),
                           not (i.findtext("EndDate") or "").strip())
                 for i in root.iter("Instantie") if (i.findtext("Identifier") or "").strip())


def rechtsgebieden_van(tekst: str) -> tuple[Rechtsgebied, ...]:
    """De rechtsgebieden, plat: een deelgebied ("Belastingrecht") noemt zijn ouder ("Bestuursrecht")."""
    uit: list[Rechtsgebied] = []

    def loop(e: ET.Element, ouder: str) -> None:
        for r in e.findall("Rechtsgebied"):
            naam = (r.findtext("Naam") or "").strip()
            uit.append(Rechtsgebied((r.findtext("Identifier") or "").strip(), naam, ouder))
            loop(r, naam)

    loop(lees_xml(tekst.lstrip("\ufeff")), "")
    return tuple(r for r in uit if r.uri)


def _groep(uri: str) -> str:
    if "/jurisprudentie/id/" in uri:
        return "Jurisprudentie"
    return "Wet" if "/bwb/id/" in uri else "Overig"


def nieuwste_titel(tekst: str) -> str:
    """De `dcterms:title` van het record met de nieuwste toestand (de datum in de url van de toestand) uit een antwoord
    van de BWB-zoekdienst; '' als er geen is."""
    beste: tuple[str, str] = ("", "")
    for rec in re.findall(r"<(?:\w+:)?record>(.*?)</(?:\w+:)?record>", tekst, re.S) or [tekst]:
        titel = re.search(r"<dcterms:title>([^<]+)</dcterms:title>", rec)
        datum = max(re.findall(r"/(\d{4}-\d{2}-\d{2})_\d+/xml/", rec), default="")
        if titel and (datum, titel.group(1)) > beste:
            beste = (datum, titel.group(1))
    return html.unescape(beste[1]).strip()


def links_xml(tekst: str, versie: str) -> tuple[list[Link], int, int | None]:
    """(links, aantal items op de pagina, telling van LiDO) uit één pagina van `get-links` als XML. Een ongeldig
    antwoord is een `ET.ParseError`; de aanroeper valt dan terug op RDF."""
    root = lees_xml(tekst)
    subjecten = [x for x in root if x.tag == "subject"]
    if not subjecten:
        return [], 0, None
    titels = {x.get("id"): next((c.text or "" for c in x if c.tag.endswith("title")), "") for x in subjecten[1:]}
    uit: list[Link] = []
    for el in subjecten[0]:
        if not el.tag.endswith("inkomende-links"):
            continue
        for ln in el:
            doel = ln.get("idref") or ""
            if ln.get("groep") == "Jurisprudentie" or _groep(doel) == "Jurisprudentie":
                uit.append(Link(doel.rstrip("/").rsplit("/", 1)[-1], (titels.get(doel) or "").strip(),
                                ln.get("label") or "", versie))
    telling = None
    for facet in root.iter("facet"):
        if facet.get("name") == "obj_type":
            for i in facet:
                if i.get("name") == "Jurisprudentie":
                    telling = int(i.text or 0)
            telling = telling or 0
    return uit, len(subjecten) - 1, telling


def links_rdf(tekst: str, versie: str) -> list[Link]:
    """Dezelfde inkomende jurisprudentielinks uit het RDF-formaat (`get-links` zonder `output=xml`), zonder titel."""
    uit: list[Link] = []
    for d in lees_xml(tekst).iter(f"{_RDF}Description"):
        typ = d.find(f"{_RDF}type")
        if typ is None or not typ.get(f"{_RDF}resource", "").endswith("/LinkAct"):
            continue
        van, naar, lt = (d.find(f"{_RL}{n}") for n in ("linktVan", "linktNaar", "heeftLinktype"))
        if van is None or naar is None or naar.get(f"{_RDF}resource") != versie:
            continue
        bron = van.get(f"{_RDF}resource", "")
        if _groep(bron) != "Jurisprudentie":
            continue
        soort = (lt.get(f"{_RDF}resource", "") if lt is not None else "")
        label = "Door computer herkende referentie" if soort.endswith("lx-referentie") else "Redactionele referentie"
        uit.append(Link(bron.rstrip("/").rsplit("/", 1)[-1], "", label, versie))
    return uit


@dataclass
class _Plek:
    waarde: object
    gezien: float


class LidoRechtspraak:
    """De echte bron; tests gebruiken een nep met dezelfde twee methoden (`koppelingen`, `document`)."""

    def __init__(self, *, lido_url: str = LIDO_URL, bwb_sru_url: str = BWB_SRU_URL,
                 rechtspraak_url: str = RECHTSPRAAK_URL, timeout: float = 20.0, client: httpx.Client | None = None,
                 klok: Callable[[], float] = time.monotonic, slaap: Callable[[float], None] = time.sleep):
        self._lido, self._sru, self._rs = lido_url.rstrip("/"), bwb_sru_url, rechtspraak_url
        self._client = client or httpx.Client(timeout=timeout, follow_redirects=False,
                                              headers={"User-Agent": "wetsanalyse-graph-qa (alleen lezen)"})
        self._cache: OrderedDict[str, _Plek] = OrderedDict()
        self._lock = threading.Lock()
        self._klok = klok
        self._slaap = slaap
        self._beurt: dict[str, float] = {}
        self._beurt_lock = threading.Lock()

    # --- transport -------------------------------------------------------------------------------------------------

    def _wacht(self, host: str) -> None:
        """Hoogstens `PER_SECONDE` verzoeken per host, over threads heen: elk verzoek krijgt een eigen tijdvak."""
        with self._beurt_lock:
            nu = self._klok()
            start = max(nu, self._beurt.get(host, 0.0))
            self._beurt[host] = start + 1.0 / PER_SECONDE
        if start > nu:
            self._slaap(start - nu)

    def _get(self, url: str, _lijst: list[tuple[str, Any]] | None = None, /, **params: Any) -> str:
        """GET op een vaste host. `_lijst` voor een parameter die vaker voorkomt (de feed: twee keer `date` voor een
        periode, meer `creator`s voor "of"); anders de gewone `params`."""
        u = urlparse(url)
        host = u.hostname
        if u.scheme != "https" or host is None or host not in _HOSTS:
            raise RechtspraakFout(f"host buiten de allowlist: {host}", code="geweigerd")
        # Welke status bij welke host tijdelijk is, staat in `BELEID`: bij LiDO ook een 400, een hik die een tel later lukt
        # (live, 10 nov 2026; ronde 4, R08: drie keer 400 heette "weigerde het verzoek").
        beleid = BELEID.get(host, STANDAARD)
        try:
            r = met_herhaling(
                lambda: self._client.get(url, params=_lijst if _lijst is not None else (params or None)),
                beleid=beleid, host=host, slaap=self._slaap, logger=logger,
                gebeurtenis="rechtspraak_verzoek_mislukt", voor_poging=lambda: self._wacht(host),
                pogingen=POGINGEN, wacht_s=HERHAAL_S)
        except httpx.HTTPError as exc:
            raise RechtspraakFout(f"{u.hostname} is niet bereikbaar: {type(exc).__name__}") from exc
        if r.status_code == 404:
            raise RechtspraakFout(f"{u.hostname} kent het niet (404)", code="niet_gevonden", status=404)
        # De BWB-zoekdienst geeft soms HTTP 406 met een geldig antwoord (zoals de importer weet): de inhoud telt.
        if r.status_code == 406 and u.hostname == "zoekservice.overheid.nl" and "searchRetrieveResponse" in r.text:
            return r.text
        if r.status_code >= 400:
            code = beleid.foutcode(r.status_code)
            uitleg = {"onbereikbaar": "had een storing", "bezet": "was te druk",
                      "verzoek_geweigerd": "weigerde het verzoek"}[code]
            raise RechtspraakFout(f"{u.hostname} {uitleg} (HTTP {r.status_code})", code=code, status=r.status_code)
        return r.text

    def _uit_cache(self, sleutel: str):
        with self._lock:
            plek = self._cache.get(sleutel)
            if plek is not None and self._klok() - plek.gezien < VERS_S:
                self._cache.move_to_end(sleutel)
                return plek.waarde
        return None

    def _in_cache(self, sleutel: str, waarde: object) -> None:
        with self._lock:
            self._cache[sleutel] = _Plek(waarde, self._klok())
            self._cache.move_to_end(sleutel)
            while len(self._cache) > MAX_CACHE or (len(self._cache) > 1 and sum(
                    len(p.waarde.xml) for p in self._cache.values() if isinstance(p.waarde, Document)) > MAX_CACHE_BYTES):
                self._cache.popitem(last=False)

    # --- versies ---------------------------------------------------------------------------------------------------

    def _toestanden(self, bwb_id: str) -> list[str]:
        tekst = self._get(self._sru, operation="searchRetrieve", version="2.0", **{"x-connection": "BWB"},
                          maximumRecords="1000", query=f"dcterms.identifier={bwb_id}")
        return sorted(set(re.findall(r"/(\d{4}-\d{2}-\d{2})_\d+/xml/", tekst)))

    def titel(self, bwb_id: str) -> str:
        """De titel van een regeling uit de BWB-zoekdienst (`dcterms:title`), voor een regeling die niet in de
        kennisgraaf staat (meting Rechtspraak ronde 2: "artikel 3.111 van BWBR0011353"). Gecachet als de waardelijsten;
        een storing of een onbekend id is '' (dan het BWB-id)."""
        if not re.fullmatch(r"BWB[RV]\d{7}", bwb_id or ""):
            return ""

        def haal() -> str:
            # De titel van de nieuwste toestand: de zoekdienst geeft de toestanden van oud naar nieuw, en een regeling
            # kan van naam veranderen (BWBR0015703: "Wet werk en bijstand", nu de Participatiewet; meting
            # wetgeving_live ronde 3, I02).
            tekst = self._get(self._sru, operation="searchRetrieve", version="2.0", **{"x-connection": "BWB"},
                              maximumRecords="1000", query=f"dcterms.identifier={bwb_id}")
            if not (titel := nieuwste_titel(tekst)):
                # Geen titel bewaren we niet (ronde 4, R09: "BWBR0011353" in plaats van de naam, de hele dag).
                raise RechtspraakFout(f"de zoekdienst gaf geen titel voor {bwb_id}", code="niet_gevonden")
            return titel
        try:
            return str(self._bewaard(f"t|{bwb_id}", VERS_WAARDELIJST_S, haal))
        except RechtspraakFout:
            return ""

    def _versies(self, bwb_id: str, artikel: str, jci: str, teller: list[int]) -> tuple[list[str], str]:
        def get_id(**params) -> str | None:
            # Onder belasting gaf LiDO een antwoord zonder bruikbaar id voor een versie die hij kent (ronde 4: R09, art.
            # 3.111 Wet IB 2001 "niets gevonden" waar er honderden zijn; R06, art. 67f AWR 358 in plaats van 487, omdat
            # de keten van versies stil afbrak). Een leeg antwoord gaat daarom één keer opnieuw, na een tel.
            for poging in range(2):
                if teller[0] >= MAX_AANROEPEN:
                    return None
                teller[0] += 1
                if gevonden := _ids(self._get(f"{self._lido}/get-id", **params)):
                    return gevonden[0]
                if poging == 0:
                    self._slaap(HERHAAL_S)
            return None

        def loop(eerste: str | None, vorige: Callable[[str], str | None]) -> list[str]:
            uit: list[str] = []
            vid = eerste
            while vid and vid not in uit and len(uit) < MAX_VERSIES:
                uit.append(vid)
                begin = begindatum(vid)
                if not begin or begin <= BEGIN:
                    break
                vid = vorige(begin)
            return uit

        # Zonder artikel de regeling als geheel (een uitspraak die de regeling noemt, niet een artikel ervan).
        ref = f"{bwb_id}&artikel={artikel}" if artikel else bwb_id
        eerste = get_id(**{"juriconnect-ref": ref})
        if eerste:
            def via_ref(begin: str) -> str | None:
                dag = _dag_ervoor(begin)
                return get_id(**{"juriconnect-ref": f"{ref}&g={dag}&z={dag}"}) if dag else None
            return loop(eerste, via_ref), "ref"
        if not jci:
            return [], ""
        toestanden = self._toestanden(bwb_id)
        # De nieuwste toestand kent LiDO vaak nog niet (de import loopt achter): de nieuwste die hij wel kent.
        eerste = next((v for d in reversed(toestanden[-6:]) if (v := get_id(juriconnect=_met_datum(jci, d)))), None)

        def via_jci(begin: str) -> str | None:
            eerder = [d for d in toestanden if d < begin]
            return get_id(juriconnect=_met_datum(jci, eerder[-1])) if eerder else None
        return loop(eerste, via_jci), "jci"

    # --- koppelingen -----------------------------------------------------------------------------------------------

    def koppelingen(self, bwb_id: str, artikel: str, jci: str = "") -> Koppelingen:
        """De uitspraken die LiDO bij dit artikel noemt, over alle versies die te vinden zijn."""
        sleutel = f"k|{bwb_id}|{artikel}"
        if (bewaard := self._uit_cache(sleutel)) is not None:
            return bewaard  # type: ignore[return-value]
        teller = [0]
        versies, route = self._versies(bwb_id, artikel, jci, teller)
        links: list[Link] = []
        onvolledig: list[tuple[str, str]] = []
        totaal: dict[str, int] = {}
        for v in versies:
            start, paginas = 0, 0
            while True:
                if teller[0] >= MAX_AANROEPEN or paginas >= MAX_PAGINAS:
                    onvolledig.append((v, "plafond"))
                    break
                teller[0] += 1
                paginas += 1
                # Alleen jurisprudentie (`ALLEEN_JURISPRUDENTIE`): een veelgebruikt artikel noemt ook wetten met
                # honderden identifiers, en daarop brak het antwoord af (Awb 6:7, meting 11 nov 2026: 0 van 6772).
                tekst = self._get(f"{self._lido}/get-links", id=v, output="xml", rows=str(RIJEN), start=str(start),
                                  fq=ALLEEN_JURISPRUDENTIE)
                try:
                    deel, items, telling = links_xml(tekst, v)
                except ET.ParseError:
                    # Afgebroken XML (een JSON-fout midden in het antwoord): dezelfde links uit RDF.
                    logger.warning("lido_xml_afgebroken", extra={"versie": v, "start": start})
                    teller[0] += 1
                    try:
                        links += links_rdf(self._get(f"{self._lido}/get-links", id=v, max="5000"), v)
                    except (ET.ParseError, RechtspraakFout):
                        onvolledig.append((v, "onleesbaar"))
                    break
                if telling is not None and start == 0:
                    totaal[v] = telling
                links += deel
                if items < RIJEN:
                    break
                start += RIJEN
        uit = Koppelingen(tuple(links), tuple(versies), tuple(onvolledig), route, totaal)
        logger.info("lido_koppelingen", extra={"bwb_id": bwb_id, "artikel": artikel, "versies": len(versies),
                                                "links": len(links), "aanroepen": teller[0], "route": route,
                                                "onvolledig": len(onvolledig)})
        # Alleen een uitkomst uit geslaagde bevragingen bewaren: geen versie gevonden of een afgebroken antwoord is geen
        # "geen uitspraken", en bewaard bleef het een dag zo (ronde 4, R09). Het plafond is wel vast.
        if versies and not any(reden != "plafond" for _, reden in onvolledig):
            self._in_cache(sleutel, uit)
        return uit

    # --- de zoekfeed en de waardelijsten -------------------------------------------------------------------------

    def _bewaard(self, sleutel: str, vers_s: float, haal: Callable[[], _W]) -> _W:
        with self._lock:
            plek = self._cache.get(sleutel)
            if plek is not None and self._klok() - plek.gezien < vers_s:
                self._cache.move_to_end(sleutel)
                # Onder deze sleutel bewaart alleen deze `haal` iets: het voorvoegsel van de sleutel kiest de soort.
                return cast(_W, plek.waarde)
        waarde = haal()
        self._in_cache(sleutel, waarde)
        return waarde

    def zoek(self, *, instanties: tuple[str, ...] = (), rechtsgebieden: tuple[str, ...] = (), soort: str = "",
             vanaf: str = "", tot: str = "", maximum: int = FEED_MAX) -> Feed:
        """De zoekfeed van de Rechtspraak, altijd met `return=DOC` (alleen uitspraken met tekst). Meer instanties of
        rechtsgebieden zijn "of" (zo werkt de feed), verschillende filters "en". Een periode is twee keer `date`."""
        lijst: list[tuple[str, str]] = [("return", "DOC"), ("max", str(max(1, min(maximum, FEED_MAX))))]
        lijst += [("creator", i) for i in instanties] + [("subject", r) for r in rechtsgebieden]
        if soort:
            lijst.append(("type", soort))
        if vanaf or tot:
            lijst += [("date", vanaf or "1913-01-01"), ("date", tot or dt.date.today().isoformat())]
        sleutel = "f|" + "&".join(f"{k}={v}" for k, v in lijst)

        def haal() -> Feed:
            tekst = self._get(ZOEK_URL, lijst)
            try:
                return feed_van(tekst)
            except ET.ParseError as exc:
                raise RechtspraakFout("de zoekfeed van de Rechtspraak gaf geen leesbare XML", code="geweigerd") from exc
        uit = self._bewaard(sleutel, VERS_FEED_S, haal)
        logger.info("rechtspraak_feed", extra={"filters": sleutel[2:], "totaal": uit.totaal})
        return uit

    def instanties(self) -> tuple[Instantie, ...]:
        return self._bewaard("w|instanties", VERS_WAARDELIJST_S,
                             lambda: instanties_van(self._get(f"{WAARDELIJST_URL}/Instanties")))

    def rechtsgebieden(self) -> tuple[Rechtsgebied, ...]:
        return self._bewaard("w|rechtsgebieden", VERS_WAARDELIJST_S,
                             lambda: rechtsgebieden_van(self._get(f"{WAARDELIJST_URL}/Rechtsgebieden")))

    # --- de uitspraak zelf -----------------------------------------------------------------------------------------

    def metadata(self, ecli: str) -> bytes:
        """Alleen de metadata van een uitspraak (`return=META`): titel, gerecht, datum, zaaknummer. Voor een koppeling
        die LiDO alleen in RDF gaf, zonder titel (meting 11 nov 2026: bij een oudere versie stond er alleen het jaar).
        Gecachet als de waardelijsten: de metadata van een uitspraak verandert zelden, en de lijst vraagt er veel."""
        return self._bewaard(f"m|{ecli}", VERS_WAARDELIJST_S,
                             lambda: self._get(self._rs, id=ecli, **{"return": "META"}).encode("utf-8"))

    def metadata_lido(self, ecli: str) -> dict[str, str]:
        """Wat LiDO van een uitspraak weet (titel, datum, zaaknummer, rechtsgebied), uit haar RDF bij LiDO zelf. De terugval
        als de Rechtspraak de tekst niet geeft: LiDO heeft de tekst niet, maar wel de uitspraak (K16, Kamerstukken
        ronde 4). Gecachet als de metadata; een storing of een onbekende ECLI geeft {}."""
        def haal() -> dict[str, str]:
            gevonden = lido_metadata(self._get(f"{LIDO_TERMS_URL}/{ecli}"), ecli)
            if not gevonden:
                # Een leeg antwoord bewaren we niet: het kan een hik zijn (zoals `koppelingen`).
                raise RechtspraakFout(f"LiDO beschrijft {ecli} niet", code="niet_gevonden")
            return gevonden
        try:
            return dict(self._bewaard(f"l|{ecli}", VERS_WAARDELIJST_S, haal))
        except (RechtspraakFout, ET.ParseError):
            return {}

    def document(self, ecli: str) -> Document:
        sleutel = f"d|{ecli}"
        with self._lock:
            plek = self._cache.get(sleutel)
            if plek is not None:
                self._cache.move_to_end(sleutel)
                if self._klok() - plek.gezien < VERS_S:
                    return plek.waarde  # type: ignore[return-value]
        bewaard: Document | None = plek.waarde if plek is not None else None  # type: ignore[assignment]
        if bewaard is not None:
            try:
                gewijzigd = _gewijzigd(self._get(self._rs, id=ecli, **{"return": "META"}))
            except RechtspraakFout as exc:
                # Alleen een storing mag de bewaarde versie geven; een uitspraak die er niet meer is, is geen storing.
                if exc.code not in TIJDELIJK:
                    raise
                logger.warning("uitspraak niet gevalideerd", extra={"ecli": ecli, "bron_hash": bewaard.hash})
                return replace(bewaard, gevalideerd=False)
            if gewijzigd and gewijzigd == bewaard.gewijzigd:
                with self._lock:
                    plek.gezien = self._klok()  # type: ignore[union-attr]
                return bewaard
        tekst = self._get(self._rs, id=ecli)
        try:
            root = lees_xml(tekst)
        except ET.ParseError as exc:
            raise RechtspraakFout(f"de Rechtspraak gaf geen leesbare XML voor {ecli}", code="geweigerd") from exc
        if not any(e.tag.endswith("identifier") and (e.text or "").strip() == ecli for e in root.iter()):
            raise RechtspraakFout(f"{ecli} staat niet in de open data van de Rechtspraak", code="niet_gevonden")
        doc = Document(ecli, tekst.encode("utf-8"), tekst_hash(tekst), _gewijzigd_in(root))
        if bewaard is not None and bewaard.hash != doc.hash:
            logger.info("uitspraak_gewijzigd", extra={"ecli": ecli, "oude_hash": bewaard.hash, "bron_hash": doc.hash,
                                                      "gewijzigd": doc.gewijzigd})
        logger.info("uitspraak opgehaald", extra={"ecli": ecli, "bron_hash": doc.hash, "omvang": len(doc.xml)})
        self._in_cache(sleutel, doc)
        return doc

    def close(self) -> None:
        try:
            self._client.close()
        except Exception:  # noqa: BLE001 – best-effort, zoals MCPClient.close
            logger.debug("rechtspraak-client niet netjes gesloten", exc_info=True)
