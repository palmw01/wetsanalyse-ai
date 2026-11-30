"""De lijstcommando's (`/regelingen`, `/klassen`, `/werkgebieden`, `/connectors`, `/graaf`): een lijst in code.

Welke commando's er zijn, staat in `bronmodel.lijsten` (de enige bron); hier staat per commando hoe de lijst gebouwd
wordt. Elke bouwer levert hetzelfde contract (`bronmodel.lijsten.Lijst`): kenmerken en rijen, en de werkplek toont elke
lijst met dezelfde component. Geen model, geen weergave per commando: dezelfde vraag geeft dezelfde lijst en dezelfde
tekst (`samenvatting`).

De route staat in `nodes/lijst.py`; de bouwers krijgen de `Bouw` en de state, zodat ze de graaf, de api of de bronstand
van de beurt kunnen lezen.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date
from typing import Any

from bronmodel.connectors import CONNECTORS
from bronmodel.lijsten import Kenmerk, Lijst, LijstRij, RijDoel, RijLabel, eenheid_bij, soort

from .graph import queries
from .graph.results import parse_select

#: Een lijst draagt hoogstens zoveel rijen; daarboven zegt de toelichting het (nu ruim: 22 regelingen op acceptatie).
MAX_RIJEN = 200

Bouwer = Callable[[Any, dict[str, Any]], tuple[list[Kenmerk], list[LijstRij], str]]


def _bwb_id(iri: str) -> str:
    return iri.removeprefix(queries.NS).split(":")[0]


def _datum(waarde: str) -> str:
    return (waarde or "")[:10]


def _regelingen(b, state) -> tuple[list[Kenmerk], list[LijstRij], str]:
    rijen = parse_select(b.graph.sparql(queries.regelingen_overzicht()))
    artikelen = {r["regeling"]: int(r.get("artikelen") or 0)
                 for r in parse_select(b.graph.sparql(queries.artikelen_per_regeling()))}
    # Een regeling zonder artikelen (een beleidsregel als circulaire) telt haar paragrafen, anders lijkt ze leeg.
    paragrafen = ({r["regeling"]: int(r.get("paragrafen") or 0)
                   for r in parse_select(b.graph.sparql(queries.paragrafen_per_regeling()))}
                  if any(artikelen.get(r["regeling"], 0) == 0 for r in rijen) else {})
    uit: list[LijstRij] = []
    for r in rijen:
        iri = r["regeling"]
        bwb = _bwb_id(iri)
        afk = [a for a in (r.get("afkortingen") or "").split(" | ") if a]
        vanaf, tot = _datum(r.get("vanaf", "")), _datum(r.get("tot", ""))
        geldig = f"{vanaf} t/m {tot}" if vanaf and tot and not tot.startswith("9999") else vanaf
        n_art = artikelen.get(iri, 0)
        n_par = paragrafen.get(iri, 0) if n_art == 0 else 0
        uit.append(LijstRij(
            id=bwb, titel=r.get("citeertitel") or r.get("opschrift") or bwb, sub=", ".join(afk),
            waarden={k: v for k, v in {"bwb_id": bwb, "soort": r.get("soort", ""), "artikelen": n_art,
                                        "paragrafen": n_par or "", "geldig": geldig}.items() if v != ""},
            doel=RijDoel(soort="bron", id=iri)))
    kenmerken = [Kenmerk(sleutel="bwb_id", label="BWB-id"), Kenmerk(sleutel="soort", label="Soort"),
                 Kenmerk(sleutel="artikelen", label="Artikelen")]
    if any("paragrafen" in r.waarden for r in uit):
        kenmerken.append(Kenmerk(sleutel="paragrafen", label="Paragrafen"))
    kenmerken.append(Kenmerk(sleutel="geldig", label="Geldende versie vanaf"))
    toelichting = "De geldende versie is de toestand die de importer heeft opgehaald. Vervallen artikelen tellen niet mee."
    if len(kenmerken) == 5:
        toelichting += (" Een regeling zonder artikelen, zoals een beleidsregel in de vorm van een circulaire, is "
                        "ingedeeld in paragrafen; die staan in de kolom Paragrafen.")
    return kenmerken, uit, toelichting


def _klassen(b, state) -> tuple[list[Kenmerk], list[LijstRij], str]:
    from .jas_klassen import JAS_KLASSEN

    rijen = [LijstRij(id=k.naam, titel=k.naam, sub=k.omschrijving, waarden={"vraag": k.vraag},
                      label=RijLabel(klasse=k.naam)) for k in JAS_KLASSEN]
    return [Kenmerk(sleutel="vraag", label="Herkenningsvraag")], rijen, ""


def _werkgebieden(b, state) -> tuple[list[Kenmerk], list[LijstRij], str]:
    from .agents.uitvoering import draai
    from .nodes.context import met_api

    async def lees(_stuur) -> list[dict[str, Any]]:
        async with met_api(b, state.get("user_id", "")) as api:
            return await api.lijst_werkgebieden()

    gebieden = draai(lees, loop=b.loop, schrijf=lambda _e: None)
    rijen = [LijstRij(
        id=w["id"], titel=w.get("naam") or w["id"], sub=w.get("analysevraag") or "",
        waarden={k: v for k, v in {"status": w.get("status") or "", "bronnen": int(w.get("aantal_bronnen") or 0),
                                    "peildatum": _datum(w.get("peildatum") or ""),
                                    "gewijzigd": _datum(w.get("gewijzigd") or "")}.items() if v != ""},
        doel=RijDoel(soort="werkgebied", id=w["id"])) for w in gebieden]
    kenmerken = [Kenmerk(sleutel="status", label="Status"), Kenmerk(sleutel="bronnen", label="Bronnen"),
                 Kenmerk(sleutel="peildatum", label="Peildatum"), Kenmerk(sleutel="gewijzigd", label="Gewijzigd")]
    return kenmerken, rijen, ""


#: De stand van een connector in een paar woorden; de volle zin staat in `bronstand.WIE_ZET_AAN`.
STAND: dict[str, tuple[str, str]] = {
    "aan": ("staat aan", "groen"),
    "niet_nodig": ("staat aan", "groen"),
    "werkwijze": ("staat aan", "groen"),
    "gesprek": ("uit in dit gesprek", "neutraal"),
    "werkgebied": ("uit in dit werkgebied", "neutraal"),
    "beheerder": ("uitgezet door de beheerder", "neutraal"),
    "register_onleesbaar": ("onbekend", "geel"),
    "straat": ("niet op deze omgeving", "neutraal"),
}


def _connectors(b, state) -> tuple[list[Kenmerk], list[LijstRij], str]:
    """Uit de bronstand van de beurt (`agent/bronstand.py`): wat de straat, de beheerder en het gesprek aanzetten. Een
    connector zonder stand telt als niet aangeboden door de straat."""
    stand = state.get("bronstand") or {}
    rijen = []
    for naam, c in CONNECTORS.items():
        tekst, toon = STAND[(stand.get(naam) or {}).get("reden", "straat")]
        rijen.append(LijstRij(id=naam, titel=c.label, sub=c.dekt, waarden={"groep": c.groep},
                              label=RijLabel(toon=toon, tekst=tekst)))
    return ([Kenmerk(sleutel="groep", label="Soort bron")], rijen,
            "De kennisgraaf met de wetten staat altijd aan; een bron zet je aan of uit bij *Bronnen en tools*.")


#: Wat de GraphDB-MCP zegt als een query een IRI noemt die nergens in de data staat: er is dan niets te tellen.
_ONGEBRUIKT = "not used in the data"
ONBEKEND = "onbekend"


def _telling(b, naam: str) -> int | str:
    """Eén telling apart. Een register dat (nog) niet bestaat telt 0; een andere fout is `onbekend`, nooit een stille 0."""
    antwoord = b.graph.sparql(queries.graafstand_telling(naam))
    rijen = parse_select(antwoord)
    if rijen and naam in rijen[0]:
        return int(rijen[0][naam] or 0)
    return 0 if _ONGEBRUIKT in (antwoord or "") else ONBEKEND


def _graaf(b, state) -> tuple[list[Kenmerk], list[LijstRij], str]:
    rij = (parse_select(b.graph.sparql(queries.graafstand())) or [{}])[0]
    tellingen = (("regelingen", "Regelingen"), ("artikelen", "Artikelen"), ("vervallen", "Vervallen artikelen"),
                 ("lagen", "Annotatielagen"), ("kaders", "Begrippenkaders"))
    # De ene query faalt als één register ontbreekt (acceptatie, 30 nov 2026: zonder werkgebied geen begrippenregister,
    # en de lijst toonde overal 0). Dan elke telling apart.
    waarden = ({s: int(rij.get(s) or 0) for s, _ in tellingen} if all(s in rij for s, _ in tellingen)
               else {s: _telling(b, s) for s, _ in tellingen})
    rijen = [LijstRij(id=sleutel, titel=label, waarden={"aantal": waarden[sleutel]}) for sleutel, label in tellingen]
    return ([Kenmerk(sleutel="aantal", label="Aantal")], rijen,
            "Artikelen zijn de geldende en de nog niet in werking getreden artikelen; de vervallen staan apart. "
            "Een annotatielaag hoort bij één bepaling, een begrippenkader bij één werkgebied. Wanneer een wet is "
            "geïmporteerd, staat niet in de graaf: de importer draait elke week en na een lege graaf.")


LIJSTEN: dict[str, Bouwer] = {
    "regelingen": _regelingen,
    "klassen": _klassen,
    "werkgebieden": _werkgebieden,
    "connectors": _connectors,
    "graaf": _graaf,
}


def bouw(b, state: dict[str, Any], naam: str, *, vandaag: date | None = None) -> Lijst:
    """De lijst van commando `naam`, volgens het contract. Een fout van de graaf of de api gaat naar de aanroeper."""
    s = soort(naam)
    if s is None or naam not in LIJSTEN:
        raise ValueError(f"onbekende lijst: {naam}")
    kenmerken, rijen, toelichting = LIJSTEN[naam](b, state)
    if len(rijen) > MAX_RIJEN:
        toelichting = f"{toelichting} Alleen de eerste {MAX_RIJEN} staan erin.".strip()
        rijen = rijen[:MAX_RIJEN]
    return Lijst(soort=naam, titel=s.titel, eenheid=s.eenheid, bron=s.bron,
                 peildatum=(vandaag or date.today()).isoformat(), kenmerken=kenmerken, rijen=rijen,
                 toelichting=toelichting, graaf=s.graaf)


def samenvatting(lijst: Lijst) -> str:
    """De tekst in het gesprek, uit de lijst: één vaste zin, dus dezelfde vraag geeft dezelfde tekst."""
    n = len(lijst.rijen)
    if not n:
        return f"{lijst.titel}: er is niets te tonen."
    return f"{lijst.titel}: {n} {eenheid_bij(lijst, n)}. De lijst staat naast het gesprek."


def voor_model(lijst: Lijst) -> str:
    """Het resultaat in de historie (en het bronspoor): het resultaatcontract met de rijen, zodat een vervolgvraag
    ("welke daarvan hebben de meeste artikelen?") de lijst kent en de controle het aantal terugvindt."""
    rijen = [{"id": r.id, "titel": r.titel, **({"sub": r.sub} if r.sub else {}), **r.waarden,
              **({"stand": r.label.tekst} if r.label and r.label.tekst else {}),
              **({"node": r.doel.id} if r.doel and r.doel.soort == "bron" else {})} for r in lijst.rijen]
    return json.dumps({"status": "ok", "volledig": True, "aantal": len(rijen), "lijst": lijst.titel,
                       "resultaten": rijen}, ensure_ascii=False, separators=(",", ":"))
