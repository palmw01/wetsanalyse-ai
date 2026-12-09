"""De keuzekaart voor open punten in het gesprek (plan methode-gaten fase 4a, R3-rest, ADR-016 §A4).

Een open punt (een interpretatiekeuze, ontbrekend beleid, een onderzoekspunt, een gat) beslist de jurist, niet Lex. Op
de regelkaart kon dat al (`OpenPunten.tsx`); hier legt Lex de open punten ook in het gesprek voor, als kaart. Zonder
model: de actie `kies_lezing` (de suggestie en het commando *Kies een lezing*) of een vraag als "welke keuzes staan open
bij regel R4?", die `is_keuzevraag` herkent, net als een lijstcommando.

De kaart draagt alleen wat er openstaat en waar het aan hangt (id's, de vraag, de soort). De lezingen met hun tekst en
grondslag, de methode en de reden toont de werkplek live uit de api, met dezelfde rij als op de regelkaart: één weergave
van een open punt, en geen kopie die achterloopt. Het besluit schrijft de werkplek met het userid van de jurist
(`besluitOpenPunt`); het agent-token mag die route niet, en Lex kiest niets en vult niets voor (K1).
"""
from __future__ import annotations

import re
from typing import Any

#: De actie van de suggestie en het commando *Kies een lezing* (`agent.models.KEUZE_ACTIES`).
ACTIE = "kies_lezing"
#: Hoeveel open punten de kaart hooguit draagt; de rest staat op het artefact *Open punten*.
MAX_PUNTEN = 12

# "Welke keuzes staan open bij regel R4?", "welke open punten zijn er nog?", "kies een lezing", "openstaande keuzes".
_VRAAG = re.compile(
    r"\b(?:keuzes?|interpretatiekeuzes?|lezingen)\s+(?:staan|zijn|liggen)\s+(?:er\s+)?(?:nog\s+)?open\b"
    r"|\bopen\s+punten\b"
    r"|\bopenstaande\s+(?:keuzes?|interpretatiekeuzes?|punten)\b"
    r"|\bkies\s+(?:een|de)\s+lezing\b"
    r"|\b(?:een|de)\s+lezing\s+kiezen\b")
# Een open punt maken of wijzigen is geen vraag om te kiezen; een vraag over wettekst ook niet ("welke lezingen laat
# artikel 9 open").
_SCHRIJVEN = re.compile(r"\b(stel\w*\s+\w+\s+voor|voeg\w*|leg\w*\s+(?:\w+\s+)?vast|maak|maken|verwijder\w*|wijzig\w*"
                        r"|hang\w*\s+\w+\s+om)\b")
_WETTEKST = re.compile(r"\b(artikel\w*|art\.|lid|leden|\w*wet(?:ten|boek)?|bwbr\d+|leidraad|\w*besluit\w*)\b")
# De regel die de vraag noemt: "bij regel R4", "van afleidingsregel 'Vervaldag'", "regel r4-vervaldag".
_REGEL = re.compile(r"\b(?:afleidings|reken|beslis)?regel\s+(?:[\"'‘“](?P<naam>[^\"'’”]{1,120})[\"'’”]|(?P<code>[\w.:\-]{1,60}))",
                    re.IGNORECASE)


def is_keuzevraag(vraag: str) -> bool:
    """Vraagt de jurist welke keuzes er openstaan, of om een lezing te kiezen? Alleen een vaste vorm, zodat een vraag
    over de wettekst of een opdracht om een punt te maken niet hier belandt."""
    q = " ".join((vraag or "").casefold().split())
    return bool(_VRAAG.search(q)) and not _SCHRIJVEN.search(q) and not _WETTEKST.search(q)


def genoemde_regel(vraag: str) -> str:
    """De naam of code van de regel die de vraag noemt, of leeg."""
    m = _REGEL.search(vraag or "")
    if not m:
        return ""
    return (m.group("naam") or m.group("code") or "").strip().rstrip("?.!,;:")


def _past(regel: dict[str, Any], genoemd: str) -> bool:
    g = genoemd.casefold()
    naam = (regel.get("naam") or "").casefold().strip()
    if g in {str(regel.get("id") or "").casefold(), naam, (regel.get("uitvoer") or "").casefold().strip()}:
        return True
    # "R4" past op "R4 Vervaldag van de termijn" en "R4: vervaldag", niet op "R40".
    return bool(naam) and re.match(re.escape(g) + r"(?:[\s:–\-.)]|$)", naam) is not None


def kies_regel(regels: list[dict[str, Any]], genoemd: str) -> dict[str, Any] | None:
    """De regel die de jurist noemt, of None als er geen of meer dan één past."""
    passend = [r for r in regels if _past(r, genoemd)]
    return passend[0] if len(passend) == 1 else None


def _hangt_aan_regel(punt: dict[str, Any], regel_id: str) -> bool:
    return any(a.get("soort") in {"regel", "geval"} and a.get("id") == regel_id for a in punt.get("hangt_aan") or [])


def bouw(werkgebied: dict[str, Any], vraag: str, regel_id: str = "") -> dict[str, Any]:
    """De kaart uit het werkgebied zoals de api het geeft (`open_punten` en `regels` in het kort). Noemt de vraag een
    regel die er niet (eenduidig) is, dan draagt de kaart geen punten en zegt `melding` waarom. `regel_id`: de regel die
    het onderwerp van *Vraag Lex* aanwijst; die gaat voor wat de vraag noemt."""
    regels = (werkgebied.get("regels") or {}).get("regels") or []
    alle = (werkgebied.get("open_punten") or {}).get("punten") or []
    kaart: dict[str, Any] = {"werkgebied_id": werkgebied.get("id", ""), "werkgebied_naam": werkgebied.get("naam", ""),
                             "regel": None, "punten": [], "open": 0, "melding": ""}
    if regel_id and (regel := next((r for r in regels if r.get("id") == regel_id), None)):
        kaart["regel"] = {"id": regel.get("id", ""), "naam": regel.get("naam") or regel.get("uitvoer") or ""}
        alle = [p for p in alle if _hangt_aan_regel(p, regel_id)]
    elif genoemd := genoemde_regel(vraag):
        regel = kies_regel(regels, genoemd)
        if regel is None:
            namen = ", ".join(r.get("naam") or r.get("id", "") for r in regels[:12])
            kaart["melding"] = (f"Een regel '{genoemd}' vind ik niet eenduidig in dit werkgebied."
                                + (f" De regels zijn: {namen}." if namen else " Er zijn nog geen regels."))
            return kaart
        kaart["regel"] = {"id": regel.get("id", ""), "naam": regel.get("naam") or regel.get("uitvoer") or ""}
        alle = [p for p in alle if _hangt_aan_regel(p, regel["id"])]
    open_ = [p for p in alle if p.get("status") == "open"]
    kaart["open"] = len(open_)
    kaart["punten"] = [{"id": p.get("id", ""), "soort": p.get("soort", ""), "soort_naam": p.get("soort_naam", ""),
                        "vraag": p.get("vraag", "")} for p in open_[:MAX_PUNTEN]]
    return kaart


def samenvatting(kaart: dict[str, Any]) -> str:
    """De vaste zin bij de kaart. Lex kiest niets: de zin zegt wie kiest."""
    if kaart.get("melding"):
        return kaart["melding"]
    waar = f"regel *{kaart['regel']['naam']}*" if kaart.get("regel") else f"*{kaart.get('werkgebied_naam') or 'dit werkgebied'}*"
    n = kaart.get("open", 0)
    if not n:
        return f"Bij {waar} staan geen keuzes open."
    meer = f" De eerste {len(kaart['punten'])} staan hieronder; de rest staat op het artefact *Open punten*." \
        if n > len(kaart["punten"]) else ""
    kop = "staat 1 keuze open" if n == 1 else f"staan {n} keuzes open"
    return (f"Bij {waar} {kop}.{meer} Kies per punt een lezing, de methode en je reden; ik kies niet voor je. "
            "Je besluit geldt meteen voor de regel.")


def voor_model(kaart: dict[str, Any]) -> str:
    """Het toolresultaat in de historie: een vervolgvraag kent de punten, zonder de lezingen te verzinnen."""
    import json

    return json.dumps({"bewijssoort": "open_punten", "status": "ok", **{k: kaart[k] for k in ("regel", "open", "punten")},
                       "toelichting": "De jurist kiest een lezing in de werkplek; leg voor, kies niet zelf."},
                      ensure_ascii=False)
