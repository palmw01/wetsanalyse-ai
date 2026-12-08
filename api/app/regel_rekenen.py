"""De beperkte evaluator (G16 stap 2, besluit V5; plan methode-gaten fase 5, deel 5a): rekent een voorbeeld van een
afleidingsregel na waar dat kan, en zegt waar het niet kan.

Puur: geen database, geen graaf, geen model. De invoer is de inhoud van een regel, het voorbeeld, de begrippen die de
regel noemt (naam, waardebereik, alternatieve termen) en per markering de begrippen die erop rusten (`begrip_van`, uit
`regel_store._gatgegevens`).

**De evaluator voorspelt, de jurist oordeelt.** Niets van wat hier uitkomt, wordt opgeslagen of verandert een oordeel;
een berekening die afwijkt van de uitkomst die de jurist opschreef, is een signaal (`wijkt_af`). Wat niet te rekenen is,
wordt `niet_te_rekenen` met een reden (of `geen_invoer` als alleen een waarde ontbreekt), nooit een gok.

Wat hij kan:

- **de gevalkeuze**: de gevallen op voorrang (hoogste eerst, bij gelijke voorrang in de volgorde van de regel), het
  eerste geval waarvan de voorwaarden gelden. Een voorwaarde beslist hij als ze naar een geval van een andere regel
  verwijst (`geval_van`, op `van_geval` van het voorbeeld, zoals `regel_store._evalueer`), of als precies één
  invoerbegrip met waardebereik ja/nee haar draagt (de waarde uit `waarden`). `niet` keert om; `alle` en `een_van`
  zijn driewaardig. Is een voorwaarde onbeslisbaar voordat een geval geldt, dan stopt hij;
- **de uitkomst** in drie vormen: vaste tekst, één invoerbegrip, of één operator met twee invoerbegrippen (de operator
  uit `jas_operatoren`, gegenereerd uit de skill). Een lidwoord of "en" tussen de delen telt niet mee.
"""
from __future__ import annotations

import calendar
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from . import jas_operatoren

#: Tekst in een uitkomst die niets zegt over de bewerking.
VULWOORDEN = {"", "de", "het", "een", "en", "van", "dan"}
NUMERIEK = ("bedrag", "aantal", "percentage")
#: eenheid van een duur → (dagen, maanden) per stuk.
EENHEDEN = {"dag": (1, 0), "dagen": (1, 0), "werkdag": None, "werkdagen": None,
            "week": (7, 0), "weken": (7, 0), "maand": (0, 1), "maanden": (0, 1), "jaar": (0, 12), "jaren": (0, 12)}
_DUUR = re.compile(r"(\d+) ?([a-z]*)")  # op tekst uit `_normaal`: geen witruimte aan de randen
_MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
            "november", "december"]
_JA = {"ja", "waar", "true"}
_NEE = {"nee", "onwaar", "false"}


class _NietTeRekenen(Exception):
    pass


class _GeenInvoer(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------------------
# De vorm van een regel, zonder waarden


def _invoer(inhoud: dict) -> set[str]:
    return {i["begrip_id"] for i in inhoud.get("invoer", [])}


def _naam(begrippen: dict, bid: str) -> str:
    return (begrippen.get(bid) or {}).get("naam") or bid[:8]


def _blad(blad: dict, inhoud: dict, begrippen: dict, begrip_van: dict) -> tuple[str, str]:
    """Hoe dit blad te beslissen is: ("geval_van", "") of ("ja_nee", begrip-id); anders `_NietTeRekenen`."""
    if blad.get("geval_van"):
        return ("geval_van", "")
    invoer = _invoer(inhoud)
    kandidaten = sorted({b for e in blad.get("element_ids", []) for b in begrip_van.get(e, set())
                         if b in invoer and ((begrippen.get(b) or {}).get("waardebereik") or {}).get("soort") == "ja_nee"})
    if len(kandidaten) == 1:
        return ("ja_nee", kandidaten[0])
    tekst = (blad.get("tekst") or "").strip()
    if len(kandidaten) > 1:
        raise _NietTeRekenen(f"de voorwaarde ‘{tekst}’ rust op meer ja/nee-invoer ("
                             + ", ".join(_naam(begrippen, b) for b in kandidaten) + ")")
    raise _NietTeRekenen(f"de voorwaarde ‘{tekst}’ rust niet op een invoer met waarde ja/nee en verwijst niet naar "
                         "een geval van een andere regel")


def _bladen(knoop: dict | None):
    if not knoop:
        return
    if "delen" in knoop:
        for d in knoop["delen"]:
            yield from _bladen(d)
    else:
        yield knoop


def _uitkomstvorm(geval: dict, inhoud: dict, begrippen: dict) -> dict:
    """De vorm van de uitkomst: {vorm: tekst, tekst} | {vorm: begrip, begrip} | {vorm: operator, code, a, b}."""
    termen = geval.get("uitkomst", [])
    zinvol = [t for t in termen if not (t.get("soort") == "tekst" and _normaal(t.get("tekst", "")) in VULWOORDEN)]
    if all(t.get("soort") == "tekst" for t in termen):
        return {"vorm": "tekst", "tekst": " ".join(t.get("tekst", "").strip() for t in termen).strip()}
    vrij = [t for t in zinvol if t.get("soort") == "tekst"]
    if vrij:
        raise _NietTeRekenen(f"de uitkomst heeft tekst om de begrippen heen (‘{vrij[0].get('tekst', '').strip()}’)")
    invoer = _invoer(inhoud)
    begrip = [t["begrip_id"] for t in zinvol if t.get("soort") == "begrip"]
    operator = [t["begrip_id"] for t in zinvol if t.get("soort") == "operator"]
    for b in begrip:
        if b not in invoer:
            raise _NietTeRekenen(f"het begrip {_naam(begrippen, b)} in de uitkomst is geen invoer van de regel")
    if not operator and len(begrip) == 1:
        return {"vorm": "begrip", "begrip": begrip[0]}
    if len(operator) == 1 and len(begrip) == 2:
        o = begrippen.get(operator[0]) or {}
        code = jas_operatoren.herken(o.get("naam", ""), *(o.get("alternatieve_termen") or []))
        if code is None:
            raise _NietTeRekenen(f"de operator ‘{_naam(begrippen, operator[0])}’ kent de evaluator niet")
        return {"vorm": "operator", "code": code, "a": begrip[0], "b": begrip[1]}
    raise _NietTeRekenen("de uitkomst is geen vorm die Lex narekent (vaste tekst, één invoer, of invoer, operator, "
                         "invoer)")


def rekenbaarheid(inhoud: dict, begrippen: dict, begrip_van: dict) -> dict:
    """Kan Lex de voorbeelden van deze regel narekenen? `{kan, redenen}`, de redenen ontdubbeld. Een regel met één geval
    zonder voorwaarden hoeft geen voorwaarde te beslissen."""
    redenen: list[str] = []
    for g in inhoud.get("gevallen", []):
        try:
            _uitkomstvorm(g, inhoud, begrippen)
        except _NietTeRekenen as f:
            redenen.append(_zin(f, g))
        if len(inhoud.get("gevallen", [])) > 1 or g.get("voorwaarden"):
            for blad in _bladen(g.get("voorwaarden")):
                try:
                    _blad(blad, inhoud, begrippen, begrip_van)
                except _NietTeRekenen as f:
                    redenen.append(_zin(f, g))
    redenen = list(dict.fromkeys(redenen))
    return {"kan": not redenen, "redenen": redenen}


def _zin(f: Exception, geval: dict) -> str:
    label = geval.get("label", "")
    return (f"Geval {label}: " if label else "") + str(f)[:1].upper() + str(f)[1:] + "."


# ---------------------------------------------------------------------------------------------------------------------
# Waarden


def _normaal(tekst: str) -> str:
    return " ".join((tekst or "").casefold().split())


def _waarde(voorbeeld: dict, bid: str, begrippen: dict) -> tuple[str, object]:
    """(soort, waarde) van een invoerbegrip in dit voorbeeld, gelezen volgens zijn waardebereik."""
    from .regel_store import _ONBEKEND, past_in   # lazy: regel_store importeert deze module

    naam = _naam(begrippen, bid)
    tekst = next((w["waarde"] for w in voorbeeld.get("waarden") or [] if w.get("begrip_id") == bid), None)
    if tekst is None:
        raise _GeenInvoer(f"het voorbeeld noemt geen waarde voor {naam}")
    if _normaal(tekst) in _ONBEKEND:
        raise _GeenInvoer(f"de waarde van {naam} is onbekend")
    wb = (begrippen.get(bid) or {}).get("waardebereik")
    if not wb:
        raise _NietTeRekenen(f"{naam} heeft geen waardebereik")
    soort = wb.get("soort")
    if past_in(tekst, wb) is False:
        raise _NietTeRekenen(f"de waarde ‘{tekst}’ van {naam} past niet in zijn waardebereik")
    w = re.sub(r"^\s*(?:€|eur(?:o)?)\s*", "", tekst.strip(), flags=re.I).strip()
    if soort == "ja_nee":
        return soort, _normaal(w) in _JA
    if soort == "datum":
        d = _datum(w)
        if d is None:
            raise _NietTeRekenen(f"de datum ‘{tekst}’ van {naam} is niet te lezen")
        return soort, d
    if soort in NUMERIEK:
        g = _getal(w.rstrip("% ") if soort == "percentage" else w)
        if g is None:
            raise _NietTeRekenen(f"het getal ‘{tekst}’ van {naam} is niet te lezen")
        return soort, g
    if soort == "duur":
        m = _DUUR.fullmatch(_normaal(w))
        eenheid = (m.group(2) if m else "") or _normaal(wb.get("eenheid", ""))
        if not m:
            raise _NietTeRekenen(f"de duur ‘{tekst}’ van {naam} is niet te lezen")
        if eenheid not in EENHEDEN:
            raise _NietTeRekenen(f"de duur van {naam} heeft geen eenheid" if not eenheid
                                 else f"de eenheid ‘{eenheid}’ van {naam} rekent Lex niet")
        if EENHEDEN[eenheid] is None:
            raise _NietTeRekenen(f"een duur in {eenheid} rekent Lex niet (dat vraagt een kalender)")
        return soort, (int(m.group(1)), eenheid)
    return soort or "tekst", w


def _datum(w: str) -> date | None:
    m = re.match(r"^(?:(\d{1,2})-(\d{1,2})-(\d{4})|(\d{4})-(\d{1,2})-(\d{1,2}))$", w.strip())
    if not m:
        return None
    d, mnd, j = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(6), m.group(5), m.group(4))
    try:
        return date(int(j), int(mnd), int(d))
    except ValueError:
        return None


def _getal(w: str) -> Decimal | None:
    w = w.strip()
    if re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+(?:,\d+)?", w):
        w = w.replace(".", "").replace(",", ".")
    else:
        w = w.replace(",", ".")
    try:
        return Decimal(w)
    except InvalidOperation:
        return None


def _toon(soort: str, waarde) -> str:
    if soort == "ja_nee":
        return "ja" if waarde else "nee"
    if soort == "datum":
        return waarde.strftime("%d-%m-%Y")
    if soort == "duur":
        return f"{waarde[0]} {waarde[1]}"
    if soort in NUMERIEK:
        d = waarde.normalize() if waarde == waarde.to_integral() else waarde
        tekst = f"{d:,f}".replace(",", "_").replace(".", ",").replace("_", ".")
        return tekst + ("%" if soort == "percentage" else "")
    return str(waarde)


# ---------------------------------------------------------------------------------------------------------------------
# Rekenen


def _bewerk(code: str, a: tuple[str, object], b: tuple[str, object], begrippen: dict, ids: tuple[str, str]) -> tuple[str, object, str]:
    """(soort, waarde, stap) van de bewerking van operator `code` op twee waarden."""
    bewerking = jas_operatoren.OPERATOREN[code]["bewerking"]
    (sa, va), (sb, vb) = a, b
    na, nb = _naam(begrippen, ids[0]), _naam(begrippen, ids[1])
    if bewerking == "termijn_na":
        if {sa, sb} != {"datum", "duur"}:
            raise _NietTeRekenen(f"‘{code}’ telt een duur bij een datum; {na} en {nb} zijn dat niet")
        (dag, _), (duur, _) = sorted([(va, sa), (vb, sb)], key=lambda x: x[1] != "datum")
        n, eenheid = duur
        dagen, maanden = EENHEDEN[eenheid]
        try:
            if maanden:
                totaal = dag.month - 1 + n * maanden
                jaar, maand = dag.year + totaal // 12, totaal % 12 + 1
                if jaar > date.max.year:
                    raise OverflowError
                if dag.day > calendar.monthrange(jaar, maand)[1]:
                    raise _NietTeRekenen(f"{n} {eenheid} na {_toon('datum', dag)} valt op een dag die in die maand "
                                         "niet bestaat; Lex kort de termijn niet zelf in")
                uit = date(jaar, maand, dag.day)
            else:
                uit = dag + timedelta(days=n * dagen)
        except (OverflowError, ValueError):
            raise _NietTeRekenen(f"{n} {eenheid} na {_toon('datum', dag)} valt na het jaar {date.max.year}; zo ver "
                                 "rekent Lex niet") from None
        return "datum", uit, f"{_toon('datum', dag)} + {n} {eenheid} = {_toon('datum', uit)}"
    if sa != sb or not (sa in NUMERIEK or (sa == "datum" and bewerking not in ("som", "verschil"))):
        raise _NietTeRekenen(f"‘{code}’ vraagt twee waarden van dezelfde soort; {na} is {sa} en {nb} is {sb}")
    teken = {"som": "+", "verschil": "−", "groter_dan": ">", "ten_minste": "≥", "kleiner_dan": "<",
             "ten_hoogste": "≤"}[bewerking]
    if bewerking in ("som", "verschil"):
        uit = va + vb if bewerking == "som" else va - vb
        return sa, uit, f"{_toon(sa, va)} {teken} {_toon(sb, vb)} = {_toon(sa, uit)}"
    waar = {"groter_dan": va > vb, "ten_minste": va >= vb, "kleiner_dan": va < vb, "ten_hoogste": va <= vb}[bewerking]
    return "ja_nee", waar, f"{_toon(sa, va)} {teken} {_toon(sb, vb)}: {'ja' if waar else 'nee'}"


def _beslis(knoop: dict | None, voorbeeld: dict, inhoud: dict, begrippen: dict, begrip_van: dict,
            stappen: list[str]) -> bool | None:
    """De voorwaardenboom, driewaardig: `alle` is onwaar zodra één deel onwaar is, `een_van` waar zodra één deel waar is,
    ook als een ander deel niet te beslissen is. Anders gooit een onbeslisbaar deel `_NietTeRekenen` of `_GeenInvoer`
    met de reden."""
    if not knoop:
        return True
    if "delen" in knoop:
        uit: list[bool | None] = []
        fout: Exception | None = None
        for d in knoop["delen"]:
            try:
                uit.append(_beslis(d, voorbeeld, inhoud, begrippen, begrip_van, stappen))
            except (_NietTeRekenen, _GeenInvoer) as f:
                uit.append(None)
                fout = fout or f
        beslist = True if knoop.get("verband", "alle") == "een_van" else False   # wat het verband beslist
        if beslist in uit:
            return beslist
        if fout is not None:
            raise fout
        return not beslist
    soort, bid = _blad(knoop, inhoud, begrippen, begrip_van)
    if soort == "geval_van":
        v = knoop["geval_van"]
        gelden = {x["regel_id"]: x.get("geval", "") for x in voorbeeld.get("van_geval") or []}
        if v["regel_id"] not in gelden:
            raise _GeenInvoer(f"het voorbeeld zegt niet welk geval geldt van de regel onder ‘{knoop.get('tekst', '')}’")
        waar = not v.get("geval") or gelden[v["regel_id"]] == v["geval"]
    else:
        waar = bool(_waarde(voorbeeld, bid, begrippen)[1])
    if knoop.get("niet"):
        waar = not waar
    stappen.append(f"{'Wel' if waar else 'Niet'}: {knoop.get('tekst', '').strip()}")
    return waar


def reken(inhoud: dict, voorbeeld: dict, begrippen: dict, begrip_van: dict) -> dict:
    """Reken één voorbeeld na. `{stand, geval, uitkomst, waarde, stappen, reden?}`; `stand` is `berekend`,
    `niet_te_rekenen` of `geen_invoer`. `uitkomst` is de tekst die Lex uitrekent (None als hij niets uitrekent)."""
    stappen: list[str] = []
    gevallen = inhoud.get("gevallen", [])
    volgorde = sorted(range(len(gevallen)), key=lambda i: -int(gevallen[i].get("voorrang", 0) or 0))
    geval = None
    try:
        for i in volgorde:
            g = gevallen[i]
            if len(gevallen) == 1 and not g.get("voorwaarden"):
                geval = g
                break
            if _beslis(g.get("voorwaarden"), voorbeeld, inhoud, begrippen, begrip_van, stappen):
                geval = g
                stappen.append(f"Geval {g.get('label', '')} geldt." if g.get("label") else "Het geval geldt.")
                break
            stappen.append(f"Geval {g.get('label', '')} geldt niet." if g.get("label") else "Het geval geldt niet.")
        if geval is None:
            return {"stand": "berekend", "geval": None, "uitkomst": None, "waarde": None, "stappen": stappen + [
                "Geen geval geldt."]}
        vorm = _uitkomstvorm(geval, inhoud, begrippen)
        if vorm["vorm"] == "tekst":
            soort, waarde, tekst = "tekst", vorm["tekst"], vorm["tekst"]
        elif vorm["vorm"] == "begrip":
            soort, waarde = _waarde(voorbeeld, vorm["begrip"], begrippen)
            tekst = _toon(soort, waarde)
            stappen.append(f"{_naam(begrippen, vorm['begrip'])} = {tekst}")
        else:
            a = _waarde(voorbeeld, vorm["a"], begrippen)
            b = _waarde(voorbeeld, vorm["b"], begrippen)
            soort, waarde, stap = _bewerk(vorm["code"], a, b, begrippen, (vorm["a"], vorm["b"]))
            tekst = _toon(soort, waarde)
            stappen.append(stap)
        return {"stand": "berekend", "geval": geval.get("label", ""), "uitkomst": tekst,
                "waarde": {"soort": soort, "waarde": tekst}, "stappen": stappen}
    except _GeenInvoer as f:
        return {"stand": "geen_invoer", "geval": (geval or {}).get("label") if geval else None, "uitkomst": None,
                "waarde": None, "stappen": stappen, "reden": _zin(f, geval or {})}
    except _NietTeRekenen as f:
        return {"stand": "niet_te_rekenen", "geval": (geval or {}).get("label") if geval else None, "uitkomst": None,
                "waarde": None, "stappen": stappen, "reden": _zin(f, geval or {})}
    except (ArithmeticError, ValueError):
        # Vangnet (review api, 8 dec 2026): een waarde die buiten wat Python kan rekenen valt (een datum na 9999, een
        # getal dat overloopt), maakt van één voorbeeld `niet_te_rekenen`, nooit een 500 op elke leesroute.
        return {"stand": "niet_te_rekenen", "geval": (geval or {}).get("label") if geval else None, "uitkomst": None,
                "waarde": None, "stappen": stappen,
                "reden": _zin(_NietTeRekenen("een waarde in dit voorbeeld valt buiten wat Lex kan rekenen"), geval or {})}


# ---------------------------------------------------------------------------------------------------------------------
# Het signaal

_DATUM_IN_TEKST = re.compile(r"\b(\d{1,2}-\d{1,2}-\d{4}|\d{4}-\d{1,2}-\d{1,2})\b|\b(\d{1,2}) (" + "|".join(_MAANDEN)
                             + r") (\d{4})\b", re.I)
_GETAL_IN_TEKST = re.compile(r"-?\d{1,3}(?:\.\d{3})+(?:,\d+)?|-?\d+(?:,\d+)?")


def _datums_in(tekst: str) -> list[date]:
    uit = []
    for m in _DATUM_IN_TEKST.finditer(tekst or ""):
        if m.group(1):
            d = _datum(m.group(1))
        else:
            try:
                d = date(int(m.group(4)), _MAANDEN.index(m.group(3).lower()) + 1, int(m.group(2)))
            except ValueError:
                d = None
        if d:
            uit.append(d)
    return uit


def wijkt_af(berekend: dict, voorbeeld: dict) -> str | None:
    """Een zin als wat Lex uitrekent afwijkt van wat het voorbeeld zegt, anders None. Alleen bij een berekening en niet
    bij een voorbeeld op `kan_niet` (een invoer die zich niet voordoet). Een signaal, geen oordeel: zonder vergelijkbare
    waarde in de uitkomsttekst zegt het niets."""
    if berekend.get("stand") != "berekend" or voorbeeld.get("oordeel") == "kan_niet":
        return None
    gekozen = voorbeeld.get("geval") or ""
    if berekend.get("geval") is None:
        return f"Lex vindt dat geen geval geldt; het voorbeeld kiest geval {gekozen}." if gekozen else None
    if gekozen and berekend["geval"] and gekozen != berekend["geval"]:
        return f"Lex komt uit op geval {berekend['geval']}, het voorbeeld kiest geval {gekozen}."
    w = berekend.get("waarde") or {}
    soort, tekst = w.get("soort"), voorbeeld.get("uitkomst") or ""
    if soort == "datum":
        verwacht = _datums_in(tekst)
        if verwacht and _datum(w["waarde"]) not in verwacht:
            return f"Lex rekent {w['waarde']}; de uitkomst van het voorbeeld noemt een andere datum."
    elif soort in NUMERIEK:
        zonder = _DATUM_IN_TEKST.sub(" ", tekst)
        verwacht = [g for m in _GETAL_IN_TEKST.finditer(zonder) if (g := _getal(m.group(0))) is not None]
        mijn = _getal(w["waarde"].rstrip("%"))
        if verwacht and mijn not in verwacht:
            return f"Lex rekent {w['waarde']}; de uitkomst van het voorbeeld noemt een ander getal."
    elif soort == "ja_nee":
        woorden = set(re.findall(r"[a-z]+", tekst.casefold()))
        gezegd = {x for x in ("ja", "nee") if x in woorden}
        if len(gezegd) == 1 and w["waarde"] not in gezegd:
            return f"Lex rekent {w['waarde']}; de uitkomst van het voorbeeld zegt {gezegd.pop()}."
    return None


def rekenen(inhoud: dict, begrippen: dict, begrip_van: dict) -> dict:
    """Alles voor de kaart: `{kan, redenen, voorbeelden: [{nr, berekend, berekend_wijkt_af}]}`. Niets wordt bewaard."""
    uit = rekenbaarheid(inhoud, begrippen, begrip_van)
    vb = []
    for nr, v in enumerate(inhoud.get("voorbeelden", []), start=1):
        b = reken(inhoud, v, begrippen, begrip_van)
        vb.append({"nr": nr, "berekend": b, "berekend_wijkt_af": wijkt_af(b, v)})
    return {**uit, "voorbeelden": vb}
