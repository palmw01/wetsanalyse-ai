"""De leesronde van Lex (plan methode-gaten fase 5, 5e, G12): lezingen en begrippen onderbouwen met wetsgeschiedenis en
rechtspraak.

**Het plan komt uit code.** Bij een open punt komt er per open regel van `te_toetsen` met bronsoort `wetsgeschiedenis` of
`jurisprudentie` één subagent (`wetsgeschiedenis_lezen` of `rechtspraak_lezen`), met de bepalingen uit de grondslag van
de lezingen als vertrekpunt; hoogstens `MAX_PER_PUNT`. Een andere bronsoort (beleid, literatuur, …) valt buiten het plan,
en het plan zegt dat. Bij een begrip (*zoek de interpretatie*) zijn het er twee, met de dragende passages als vertrekpunt.
Het model stelt geen plan op en kiest geen profiel.

**De bevestiging** gaat via de bestaande delegatie (`subagent.plan_klaar`, ADR-016 §A5): de kaart `sa_start` met de
schatting en het plafond. De klik start de subagents (`subagent.voer_plan_uit`); daarna legt `leg_vast` vast wat ze lazen.

**Van rapport naar onderbouwing** (`vondsten`). Alleen een stuk dat een subagent las (een leestool gaf het, `gelezen.py`)
én citeerde (een blok `extern` in zijn rapport, met passages die de code uit de bron nam) wordt een `Interpretatiebron`
met de passage. Een stuk dat alleen gevonden is, telt niet. De vindplaats is het id van het stuk, de instantie komt uit de
metadata van de connector (`orgaan`), nooit uit het model; de connector kent geen stand (onherroepelijk), dus die laat de
code open en de api zet `onbekend`.
- **Bij welke lezing**: de opdracht vraagt de subagent in zijn bevindingen per stuk het id en `lezing <label>` te noemen
  (`toewijzing`). Noemt het stuk precies één bekende lezing, dan hangt de bron daar; anders aan het punt.
- **Lex kiest geen lezing en vinkt niets af**: de enige schrijfroute is `POST …/onderbouwing` (bij een begrip het voorstel
  `interpretatie`), en die raakt de keuze, de status en `te_toetsen` niet.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .models import MAX_DOEL, SubagentOpdracht
from .subagent import getal

#: De bronsoort van een toets → het profiel dat haar leest, en de soort van de interpretatiebron die het oplevert.
LEESPROFIEL: dict[str, str] = {"wetsgeschiedenis": "wetsgeschiedenis_lezen", "jurisprudentie": "rechtspraak_lezen"}
#: Hoeveel subagents één open punt hoogstens krijgt (ADR-018, R6b; gelijk aan `subagent.MAX_SUBAGENTS`).
MAX_PER_PUNT = 3
#: De connector van een gelezen stuk → de soort interpretatiebron. Bekendmakingen (Stb, Stcrt) hebben geen Kamerstukvorm,
#: en de api toetst die vorm bij wetsgeschiedenis: zo'n stuk komt in de tekst, niet in de onderbouwing.
SOORT_VAN_CONNECTOR: dict[str, str] = {"kamerstukken": "wetsgeschiedenis", "rechtspraak": "jurisprudentie"}
#: De grenzen van de api (`begrip_contracts`): de duiding, de passage, en hoeveel bronnen per aanroep.
MAX_DUIDING = 500
MAX_PASSAGE = 4000
MAX_BRONNEN = 20
#: De grens van een veld van de opdracht (`SubagentOpdracht`).
_VELD = 1000

BRONSOORT_LABEL = {"wettekst": "de wettekst", "wetsgeschiedenis": "de wetsgeschiedenis", "jurisprudentie": "de rechtspraak",
                   "beleid": "het beleid", "kennisgroepstandpunt": "een kennisgroepstandpunt",
                   "uitvoeringspraktijk": "de uitvoeringspraktijk", "literatuur": "de literatuur"}


@dataclass
class Taak:
    profiel: str
    opdracht: SubagentOpdracht
    bronsoort: str
    #: Het nummer van de regel in `te_toetsen` (bij een begrip -1).
    toets: int = -1


@dataclass
class Leesplan:
    taken: list[Taak] = field(default_factory=list)
    #: Wat buiten het plan valt, in woorden voor de jurist ("het beleid", "nog een toets aan de rechtspraak").
    buiten: list[str] = field(default_factory=list)
    #: Waarom er geen plan is; leeg als er taken zijn.
    reden: str = ""
    #: Wat `leg_vast` na de ronde nodig heeft (bij de delegatie bewaard, in `plan.leesronde`).
    meta: dict[str, Any] = field(default_factory=dict)


def _kort(tekst: Any, grens: int) -> str:
    t = " ".join(str(tekst or "").split())
    return t if len(t) <= grens else t[:grens - 1].rsplit(" ", 1)[0] + "…"


def _velden(regels: Iterable[str], grens: int = _VELD) -> str:
    """Regels samen in één veld van de opdracht, tot de grens: een regel die er niet meer in past, valt weg."""
    uit: list[str] = []
    for r in regels:
        if not r:
            continue
        if len("\n".join([*uit, r])) > grens:
            break
        uit.append(r)
    return "\n".join(uit)


_BWB = re.compile(r"urn:bwb:(BWB[RV]\d{7})")
_ARTIKEL = re.compile(r":artikel:([^:]+)")
_LID = re.compile(r":lid:([^:]+)")


def bepaling_tekst(iri: str, label: str = "") -> str:
    """Een bepaling als vertrekpunt voor de tools: het label, en het BWB-id en het artikel uit de IRI
    (`urn:bwb:BWBR0004770:artikel:9:lid:5` → "bwb_id BWBR0004770, artikel 9, lid 5")."""
    delen = []
    if (m := _BWB.search(iri or "")) is not None:
        delen.append(f"bwb_id {m.group(1)}")
        if (a := _ARTIKEL.search(iri)) is not None:
            delen.append(f"artikel {a.group(1)}")
            if (lid := _LID.search(iri)) is not None:
                delen.append(f"lid {lid.group(1)}")
    hoe = ", ".join(delen)
    return " – ".join(x for x in (_kort(label, 160), hoe or (iri if iri and not label else "")) if x)


def vertrekpunten(punt: Mapping[str, Any]) -> list[str]:
    """De bepalingen uit de grondslag van de lezingen (een bron, of een markering met haar label), ontdubbeld."""
    uit: list[str] = []
    for lezing in (punt.get("inhoud") or {}).get("lezingen") or []:
        for g in lezing.get("grondslag") or []:
            if g.get("soort") == "bron":
                tekst = bepaling_tekst(str(g.get("id") or ""), str(g.get("label") or ""))
            elif g.get("soort") == "markering" and g.get("label"):
                tekst = _kort(g["label"], 200)
            else:
                continue
            if tekst and tekst not in uit:
                uit.append(tekst)
    return uit


def lezing_regels(punt: Mapping[str, Any], grens: int = 200) -> list[str]:
    return [f"Lezing {lz.get('label', '')}: {_kort(lz.get('omschrijving'), grens)}"
            for lz in (punt.get("inhoud") or {}).get("lezingen") or [] if lz.get("label")]


# --- de ingang in tekst -----------------------------------------------------------------------------------------------

_BRON = r"(?:de\s+)?(?:wetsgeschiedenis|parlementaire\s+geschiedenis|rechtspraak|jurisprudentie)"
_ONDERBOUW = re.compile(r"\bonderbouw\s+(?:de|deze|die)\s+lezing(?:en)?\b|\blezingen\s+onderbouwen\b")
_BIJ_PUNT = re.compile(r"\bzoek\w*\s+" + _BRON + r"\b.*\b(?:bij|voor|over)\s+(?:dit|het|deze)\s+open\s+punt\b")
_ZOEK_BRON = re.compile(r"^(?:kun\s+je\s+|wil\s+je\s+)?zoek\w*\s+" + _BRON + r"\b")
_INTERPRETATIE = re.compile(r"\bzoek\w*\s+(?:de|een)\s+interpretatie\b")


def is_leesrondevraag(vraag: str, onderwerp_soort: str = "") -> bool:
    """De leesronde in tekst: "onderbouw de lezingen", "zoek de wetsgeschiedenis bij dit open punt", en met een
    aangewezen open punt ook "zoek de rechtspraak"; met een aangewezen begrip "zoek de interpretatie". Alleen die vaste
    vormen: een vraag óver de wetsgeschiedenis blijft bij de centrale agent."""
    v = " ".join((vraag or "").casefold().split())
    if _ONDERBOUW.search(v) or _BIJ_PUNT.search(v):
        return True
    if onderwerp_soort == "open_punt" and _ZOEK_BRON.search(v):
        return True
    return onderwerp_soort == "begrip" and bool(_INTERPRETATIE.search(v))


#: Hoe de subagent in zijn bevindingen zegt over welke lezing een stuk gaat. `toewijzing` leest precies deze vorm.
TOEWIJZING_AANWIJZING = (
    "Zet in 'bevindingen' per stuk dat je las en in 'extern' citeert één regel: eerst het id van het stuk, dan 'lezing "
    "<label>' als het stuk een van de lezingen steunt of weerspreekt, of 'geen lezing' als het over het punt gaat en niet "
    "over één lezing, en dan in één zin wat het zegt. Doe dat ook als je niet afrondt (status niet_gelukt): wat je las en "
    "citeert, kan de jurist dan toch bij een lezing zetten. Kies zelf geen lezing: dat doet de jurist.")


def _opdracht(wat: str, vraag: str, onderwerp: list[str], oplevering: str, bronnen: list[str], buiten: str) -> SubagentOpdracht:
    return SubagentOpdracht(doel=_kort(f"Zoek en lees {wat}: {vraag}", MAX_DOEL), onderwerp=_velden(onderwerp),
                            oplevering=_kort(oplevering, _VELD), bronnen=_velden(bronnen), buiten=_kort(buiten, _VELD))


def plan_open_punt(punt: Mapping[str, Any], werkgebied_id: str) -> Leesplan:
    """Het plan bij één open punt: per open toets aan wetsgeschiedenis of rechtspraak één subagent, hoogstens
    `MAX_PER_PUNT`. Zonder zo'n toets geen plan, met de reden."""
    inhoud = punt.get("inhoud") or {}
    vraag = _kort(inhoud.get("vraag"), 600)
    toetsen = list(inhoud.get("te_toetsen") or [])
    open_ = [(i, t) for i, t in enumerate(toetsen) if not t.get("getoetst")]
    passend = [(i, t) for i, t in open_ if t.get("bronsoort") in LEESPROFIEL]
    anders = sorted({BRONSOORT_LABEL.get(t.get("bronsoort", ""), t.get("bronsoort", "")) for _i, t in open_
                     if t.get("bronsoort") not in LEESPROFIEL})
    plan = Leesplan(buiten=[*anders])
    if len(passend) > MAX_PER_PUNT:
        plan.buiten.append(f"{len(passend) - MAX_PER_PUNT} toets(en) boven de grens van {MAX_PER_PUNT} per open punt")
    if not passend:
        if not toetsen:
            plan.reden = ("Bij dit open punt staat niets te toetsen. Zet onder *Te toetsen* wat je wilt laten nalezen "
                          "(de wetsgeschiedenis of de rechtspraak), dan lees ik het.")
        elif not open_:
            plan.reden = "Alles wat bij dit open punt te toetsen stond, is al getoetst. Er is niets meer na te lezen."
        else:
            plan.reden = (f"Bij dit open punt staat alleen nog een toets aan {_of(anders)}. Die bronsoort lees ik in deze "
                          "ronde niet: ik lees de wetsgeschiedenis en de rechtspraak.")
        return plan
    lezingen = lezing_regels(punt)
    labels = [str(lz.get("label")) for lz in inhoud.get("lezingen") or [] if lz.get("label")]
    bronnen = ["Begin bij deze bepalingen (uit de grondslag van de lezingen):", *vertrekpunten(punt)] \
        if vertrekpunten(punt) else []
    buiten = ("Een keuze tussen de lezingen (die maakt de jurist); andere bronsoorten dan de jouwe"
              + (f" ({_of(anders)})" if anders else "") + ".")
    for i, t in passend[:MAX_PER_PUNT]:
        soort = t["bronsoort"]
        wat = BRONSOORT_LABEL[soort] + (f" ({_kort(t.get('omschrijving'), 200)})" if t.get("omschrijving") else "")
        plan.taken.append(Taak(
            profiel=LEESPROFIEL[soort], bronsoort=soort, toets=i,
            opdracht=_opdracht(f"{wat} bij dit open punt", vraag, [f"Het open punt: {vraag}", *lezingen],
                               TOEWIJZING_AANWIJZING, bronnen, buiten)))
    plan.meta = {"soort": "open_punt", "werkgebied_id": werkgebied_id, "punt_id": str(punt.get("id") or ""),
                 "lezingen": labels, "vraag": vraag}
    return plan


def plan_begrip(begrip: Mapping[str, Any], werkgebied_id: str) -> Leesplan:
    """Het plan bij een begrip (*zoek de interpretatie*): de wetsgeschiedenis en de rechtspraak, met de dragende passages
    als vertrekpunt. Zonder dragende passage geen plan: de api neemt een interpretatievoorstel dan ook niet aan."""
    inhoud = begrip.get("inhoud") or {}
    naam = _kort(inhoud.get("naam") or "", 200)
    koppelingen = [k for k in begrip.get("koppelingen") or [] if k.get("beoordeling") != "afgewezen"]
    if not koppelingen:
        return Leesplan(reden=f"Het begrip “{naam}” heeft nog geen dragende passage. Koppel eerst een passage uit de wet; "
                              "vanaf die bepaling zoek ik dan de wetsgeschiedenis en de rechtspraak.")
    bepalingen: list[str] = []
    for k in koppelingen:
        bewijs = k.get("bewijs") or {}
        tekst = bepaling_tekst(str(k.get("bron_iri") or bewijs.get("bron_iri") or ""), str(bewijs.get("vindplaats") or ""))
        if tekst and tekst not in bepalingen:
            bepalingen.append(tekst)
    onderwerp = [f"Het begrip: {naam}"]
    if (definitie := (inhoud.get("definitie") or "").strip()):
        onderwerp.append(f"Definitie op de kaart: {_kort(definitie, 400)}")
    onderwerp += [f"Passage: “{_kort((k.get('bewijs') or {}).get('tekst'), 160)}”" for k in koppelingen[:3]]
    oplevering = ("Per stuk dat je las en in 'extern' citeert: wat het over de betekenis van het begrip zegt, in één zin "
                  "in 'bevindingen', beginnend met het id van het stuk. Stel geen definitie vast: de analist beslist.")
    buiten = "Een nieuwe definitie van het begrip; andere bronsoorten dan de jouwe."
    plan = Leesplan(meta={"soort": "begrip", "werkgebied_id": werkgebied_id, "begrip_id": str(begrip.get("id") or ""),
                          "naam": naam})
    for soort in LEESPROFIEL:
        plan.taken.append(Taak(
            profiel=LEESPROFIEL[soort], bronsoort=soort,
            opdracht=_opdracht(f"{BRONSOORT_LABEL[soort]} over de betekenis van het begrip “{naam}”",
                               f"wat zegt {BRONSOORT_LABEL[soort]} over wat “{naam}” betekent?", onderwerp, oplevering,
                               ["Begin bij deze bepalingen (de dragende passages):", *bepalingen] if bepalingen else [],
                               buiten)))
    return plan


def _of(delen: list[str]) -> str:
    return delen[0] if len(delen) == 1 else ", ".join(delen[:-1]) + " of " + delen[-1] if delen else ""


# --- de bevestiging ------------------------------------------------------------------------------------------------

def toelichting(plan: Leesplan, budgetten: Mapping[str, int]) -> list[str]:
    """Wat de kaart boven het plafond zegt: de schatting uit de grenzen van de profielen, en wat buiten het plan valt."""
    som = sum(int(budgetten.get(t.profiel) or 0) for t in plan.taken)
    regels = []
    if som:
        regels.append(f"Elke subagent stopt bij de grens van zijn profiel: samen hoogstens ~{getal(som)} tokens. Meestal "
                      "is het minder.")
    if plan.buiten:
        regels.append("Buiten dit plan: " + _of(plan.buiten) + ".")
    regels.append("Wat ze lezen en citeren, zet ik bij de lezingen als onderbouwing; ik kies geen lezing en vink niets af."
                  if plan.meta.get("soort") == "open_punt" else
                  "Wat ze lezen en citeren, komt als voorstel op de begripskaart; jij neemt het over of wijst het af.")
    return regels


# --- van rapport naar onderbouwing -----------------------------------------------------------------------------------

def _bevindingen(kind: Mapping[str, Any]) -> str:
    """De bevindingen van het rapport zoals de subagent ze schreef (zonder de opmaak van de code)."""
    ruw = (kind.get("rapport") or {}).get("bevindingen") if isinstance(kind.get("rapport"), dict) else ""
    if ruw:
        return str(ruw)
    for blok in (kind.get("antwoord") or {}).get("blokken") or []:
        if blok.get("soort") == "toelichting" and blok.get("kop") == "Bevindingen":
            return str(blok.get("tekst") or "")
    return ""


_LEZING = re.compile(r"\blezing\s+[\"'“‘(]?([A-Za-z0-9]{1,20})\b", re.IGNORECASE)
_GEEN = re.compile(r"\bgeen\s+(?:enkele\s+)?lezing\b", re.IGNORECASE)
#: Wat vóór het id op zijn regel mag staan als het id de regel opent: een opsommingsteken, een nummer, opmaak.
_REGELBEGIN = re.compile(r"[\s\-*•·#>\d.)(\[\]]*")
#: Een zinsgrens: een punt, uitroep- of vraagteken met daarna wit en een hoofdletter (niet "nr. 3" of "1998/99.").
_ZINSGRENS = re.compile(r"[.!?](?=\s+[\"'“‘(]?[A-ZÀ-Ý])")


def _zin_rond(tekst: str, begin: int, eind: int) -> str:
    """De hele zin waarin tekst[begin:eind] staat, binnen zijn regel."""
    regel_begin = tekst.rfind("\n", 0, begin) + 1
    regel_eind = len(tekst) if (j := tekst.find("\n", eind)) < 0 else j
    regel = tekst[regel_begin:regel_eind]
    van, tot = begin - regel_begin, eind - regel_begin
    start = 0
    for m in _ZINSGRENS.finditer(regel):
        if m.end() <= van:
            start = m.end()
        elif m.start() >= tot:
            return regel[start:m.end()].strip()
    return regel[start:].strip()


def _vind(tekst: str, ident: str, vanaf: int = 0) -> int:
    """Waar het id als heel id staat, of -1: `kst-35925-3` is niet het begin van `kst-35925-30` (review graph-qa
    punt 10)."""
    m = re.compile(rf"(?<![\w-]){re.escape(ident)}(?![\w-])", re.IGNORECASE).search(tekst, vanaf)
    return m.start() if m else -1


def toewijzing(bevindingen: str, ident: str, andere: Iterable[str], labels: Iterable[str]) -> tuple[str, str]:
    """Over welke lezing het stuk iets zegt, uit de bevindingen: (label of leeg, het stuk tekst erover). Opent het id zijn
    regel (de vorm van `TOEWIJZING_AANWIJZING`), dan is het stuk tekst de rest van die regel tot het id van een ander stuk.
    Staat het id midden in een zin (een subagent die de vorm niet volgde), dan de hele zin waarin het staat: nooit een
    staart die midden in een zin begint (meting leesronde 8 dec 2026: ", dossier 26219, datum …"). Noemt het precies één
    bekende lezing, dan die; 'geen lezing', geen of meer lezingen: leeg (de bron hangt dan aan het punt)."""
    tekst = bevindingen or ""
    begin = _vind(tekst, ident)
    if begin < 0:
        return "", ""
    regel_begin = tekst.rfind("\n", 0, begin) + 1
    if _REGELBEGIN.fullmatch(tekst[regel_begin:begin]):
        eind = len(tekst)
        for ander in andere:
            if ander and ander.lower() != ident.lower() and (j := _vind(tekst, ander, begin + len(ident))) >= 0:
                eind = min(eind, j)
        regel = tekst[begin:eind].split("\n", 1)[0]
        rest = regel[len(ident):]
        duiding = _kort(re.sub(r"^[\s:–—*-]*", "", rest), MAX_DUIDING)
    else:
        regel = _zin_rond(tekst, begin, begin + len(ident))
        duiding = _kort(re.sub(r"^[\s\-*•·#>]*", "", regel), MAX_DUIDING)
    bekend = {str(lab).upper(): str(lab) for lab in labels}
    genoemd = {bekend[m.group(1).upper()] for m in _LEZING.finditer(regel) if m.group(1).upper() in bekend}
    if _GEEN.search(regel) or len(genoemd) != 1:
        return "", duiding
    return genoemd.pop(), duiding


#: Tussen twee passages die in het stuk niet op elkaar volgen: de jurist ziet dat er tekst tussenuit is.
SPRONG = " … "


def passage_met_sprongen(passages: Iterable[Mapping[str, Any]]) -> str:
    """De passages van een blok `extern` als één tekst voor de onderbouwing: elke alinea letterlijk, en tussen alinea's
    die in het stuk niet op elkaar volgen (hun `nr` sluit niet aan) `SPRONG`. Een kopregel draagt niets en valt weg, zoals
    in `subagent.passagetekst`; valt er een tussen twee alinea's weg, dan is dat ook een sprong (meting leesronde 8 dec
    2026: de alinea's 189–193, 476 en het begin van 562 stonden als één aaneengesloten citaat)."""
    from .sjablonen.extern import is_kopregel

    delen: list[str] = []
    vorige: int | None = None
    for p in passages:
        tekst, nr = str(p.get("tekst") or ""), p.get("nr")
        if is_kopregel(tekst, str(p.get("kop") or "")) or not tekst.strip():
            vorige = None
            continue
        if delen:
            volgt = isinstance(nr, int) and isinstance(vorige, int) and nr == vorige + 1
            delen.append(" " if volgt else SPRONG)
        delen.append(tekst.strip())
        vorige = nr if isinstance(nr, int) else None
    return "".join(delen)


def _stuk_metadata(trace: list[Any], ident: str) -> dict[str, Any]:
    """De metadata van het gelezen stuk (de laatste lezing), uit het resultaat van de leestool van zijn connector."""
    from bronmodel.connectors import van_id

    from .sjablonen.vullen import resultaten

    c = van_id(ident)
    if c is None:
        return {}
    stuk: dict[str, Any] = {}
    for data in resultaten([tuple(x) for x in trace], [c.leestool]):
        s = data.get("stuk") or {}
        if str(s.get("id") or "").lower() == ident.lower():
            stuk = s
    return stuk


def vondsten(kind: Mapping[str, Any], labels: Iterable[str]) -> tuple[list[dict[str, Any]], list[str]]:
    """Wat één subagent las én citeerde, als bronnen voor `POST …/onderbouwing`, elk met `lezing` (leeg = het punt). En
    wat niet als onderbouwing kon, met de reden (gevonden maar niet gelezen telt niet en staat er niet in)."""
    from bronmodel.connectors import van_id

    from .gelezen import gelezen_en_gevonden

    labels = list(labels)
    trace = list(kind.get("source_trace") or [])
    gelezen = {str(i).lower() for i, _ in gelezen_en_gevonden(trace)[0]}
    blokken = [b for b in (kind.get("antwoord") or {}).get("blokken") or [] if b.get("soort") == "extern" and b.get("id")]
    ids = [str(b["id"]) for b in blokken]
    bevindingen = _bevindingen(kind)
    uit: list[dict[str, Any]] = []
    niet: list[str] = []
    for blok in blokken:
        ident = str(blok["id"])
        if ident.lower() not in gelezen:
            niet.append(f"{ident}: niet gelezen, alleen aangewezen")
            continue
        c = van_id(ident)
        soort = SOORT_VAN_CONNECTOR.get(c.naam if c else "", "")
        if not soort:
            niet.append(f"{blok.get('label') or ident}: geen Kamerstuk of uitspraak, dus geen vindplaats die de "
                        "onderbouwing aanneemt")
            continue
        passage = passage_met_sprongen(blok.get("passages") or [])
        if not passage.strip():
            niet.append(f"{ident}: geen passage met inhoud (alleen een kopregel)")
            continue
        lezing, duiding = toewijzing(bevindingen, ident, ids, labels)
        bron: dict[str, Any] = {"soort": soort, "vindplaats": ident.upper() if soort == "jurisprudentie" else ident,
                                "duiding": duiding or _kort(blok.get("kern"), MAX_DUIDING),
                                "passage": _kort(passage, MAX_PASSAGE)}
        if soort == "jurisprudentie" and (instantie := _kort(_stuk_metadata(trace, ident).get("orgaan"), 200)):
            bron["instantie"] = instantie
        uit.append({"lezing": lezing, "bron": bron})
    return uit, niet


def per_lezing(alle: Iterable[Mapping[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """De bronnen per lezing ("" = het punt), ontdubbeld op soort, vindplaats en passage, hoogstens `MAX_BRONNEN` per lezing."""
    uit: dict[str, list[dict[str, Any]]] = {}
    gezien: set[tuple[str, str, str, str]] = set()
    for v in alle:
        b = v["bron"]
        sleutel = (v["lezing"], b["soort"], b["vindplaats"], " ".join(b["passage"].split()))
        if sleutel in gezien or len(uit.get(v["lezing"], [])) >= MAX_BRONNEN:
            continue
        gezien.add(sleutel)
        uit.setdefault(v["lezing"], []).append(dict(b))
    return uit


async def leg_vast(api: Any, meta: Mapping[str, Any], kinderen: Iterable[Mapping[str, Any]]) -> str:
    """Na de ronde: wat de subagents lazen en citeerden bij de lezingen (of het punt), of als voorstel `interpretatie`
    bij het begrip. Geeft de tekst voor het gesprek, uit code."""
    from .wetsanalyse_api import WetsanalyseApiFout

    labels = list(meta.get("lezingen") or [])
    alle: list[dict[str, Any]] = []
    niet: list[str] = []
    for kind in kinderen:
        v, n = vondsten(kind, labels)
        alle += v
        niet += n
    groepen = per_lezing(alle)
    wid = str(meta.get("werkgebied_id") or "")
    if not groepen:
        regels = ["De subagents lazen niets dat ik met een letterlijke passage kan vastleggen. Er is niets toegevoegd."]
        return "\n".join([*regels, *_niet_regels(niet)])
    if meta.get("soort") == "begrip":
        return await _als_voorstel(api, meta, [b for bs in groepen.values() for b in bs], niet)
    gelukt: dict[str, list[dict[str, Any]]] = {}
    fouten: list[str] = []
    for lezing, bronnen in groepen.items():
        try:
            await api.onderbouw_open_punt(wid, str(meta.get("punt_id") or ""), {"lezing": lezing, "bronnen": bronnen})
            gelukt[lezing] = bronnen
        except WetsanalyseApiFout as fout:
            fouten.append(f"{'lezing ' + lezing if lezing else 'het punt'}: de api weigerde ({fout.status}"
                          + (f", {fout.reden}" if fout.reden else "") + ")")
    return samenvatting(gelukt, niet, fouten)


def _vindplaatsen(bronnen: list[dict[str, Any]]) -> str:
    return ", ".join(b["vindplaats"] + (f" ({b['instantie']})" if b.get("instantie") else "") for b in bronnen)


def _niet_regels(niet: list[str]) -> list[str]:
    return ["", "Niet als onderbouwing vastgelegd:", *(f"- {n}" for n in niet[:10])] if niet else []


def samenvatting(gelukt: Mapping[str, list[dict[str, Any]]], niet: list[str], fouten: list[str]) -> str:
    regels = ["Ik heb bij het open punt vastgelegd wat de subagents lazen en citeerden, elk met een letterlijke passage:"]
    for lezing in sorted(k for k in gelukt if k):
        regels.append(f"- bij lezing {lezing}: {_vindplaatsen(gelukt[lezing])}")
    if gelukt.get(""):
        regels.append(f"- bij het punt (niet over één lezing): {_vindplaatsen(gelukt[''])}")
    if not gelukt:
        regels = ["Vastleggen lukte niet."]
    regels += [f"- {f}" for f in fouten]
    regels += _niet_regels(niet)
    regels += ["", "Je ziet ze naast de lezingen bij het open punt. Welke lezing het wordt, en of de toets daarmee "
                   "gedaan is, beslis jij."]
    return "\n".join(regels)


async def _als_voorstel(api: Any, meta: Mapping[str, Any], bronnen: list[dict[str, Any]], niet: list[str]) -> str:
    """Bij een begrip: één kaartrun `interpretatie` met een voorstel per bron (5d). Het voorstel wijzigt niets."""
    from .wetsanalyse_api import WetsanalyseApiFout

    wid, bid = str(meta.get("werkgebied_id") or ""), str(meta.get("begrip_id") or "")
    try:
        run = await api.start_kaart_run(wid, bid, "interpretatie")
        if run.get("status") not in ("klaar", "mislukt") and run.get("nieuw", True):
            data = await api.haal_kaartrun(wid, bid, run["id"])
            await api.meld_kaart_loopt(wid, bid, run["id"])
            await api.zet_kaart_uitkomst(wid, bid, run["id"], {
                "invoer_id": data.get("invoer_id") or run.get("invoer_id"),
                "voorstellen": [{"veld": "interpretatie", "interpretatiebron": b, "aandacht": "geel",
                                 "motivatie": _kort(b.get("duiding"), 2000)} for b in bronnen[:MAX_BRONNEN]],
                "melding": "", "model": "", "promptversie": "leesronde-1", "tokens": 0,
                "meting": {"leesronde": True}})
        else:
            return ("Er loopt al een zoektocht naar de interpretatie van dit begrip, of er staan nog voorstellen open. "
                    "Beoordeel die eerst op de begripskaart.")
    except WetsanalyseApiFout as fout:
        return f"De voorstellen kon ik niet bewaren: de api weigerde ({fout.status}). Er is niets toegevoegd."
    return "\n".join([f"Op de kaart van “{meta.get('naam', '')}” staan {len(bronnen[:MAX_BRONNEN])} voorstellen voor de "
                      f"interpretatie, elk met een letterlijke passage: {_vindplaatsen(bronnen[:MAX_BRONNEN])}.",
                      *_niet_regels(niet), "", "Je neemt ze over of wijst ze af op de begripskaart."])
