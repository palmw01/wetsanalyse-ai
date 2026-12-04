"""Welke bronconnectors een beurt aanbiedt: alleen die de vraag of het gesprek noemt (ronde 6, 12 nov 2026).

Elke aangezette connector kost per modelronde ~2k tokens aan toolschema's en een regel in BRONNEN IN DEZE BEURT, ook als
de vraag maar over één bron gaat (Staatsblad ronde 5: +7k per leesbeurt met alle vier aan). De keuze is in code, zonder
model, en generiek: alles komt uit de `ConnectorBeschrijving`.

- **Wat beperkt** (de vraag noemt de bron): een signaalwoord of een id van zijn soort (`ConnectorBeschrijving.noemt`;
  een *aanwijzing* als "wat bedoelde de wetgever" telt niet, K16), een van zijn `organen`, of een route die de supervisor
  in code koos (`van_route`: een genoemd stuk lezen, een lijstvraag). Dan krijgen alleen die bronnen hun tools.
- **Wat erbij komt maar niet beperkt**: een filterwaarde die de vraag draagt (`filters_in`: een dossier, een
  vergaderjaar, een waarde uit `MetadataVeld.waarden`), een regeling die niet bij naam in de graaf staat
  (`buiten_graaf.regelingen_in_graaf` is False), een vraag naar een andere tekst dan de huidige (`vraagt_andere_tekst`:
  de bron buiten de graaf, voor de tekst op een peildatum, X4c) en een aanwijzing van een connector (`aangewezen`). Zo'n waarde zegt wat er gezocht wordt, niet in welke bron: "Welke
  publicaties horen bij Kamerdossier 36602?" noemt het Staatsblad, maar het dossier is ook een filter van Kamerstukken
  (B18). Een artikel of een datum telt niet: daar gaat elke vraag aan Lex over.
- Noemt de vraag geen bron, dan houdt een vervolgvraag de keuze van het gesprek (`State.bronkeuze`); zonder keuze blijft
  alles aan wat aanstaat, zoals voorheen.
- **Eén uitzondering, voor de bron buiten de graaf** (`zonder`, `buiten_graaf_niet_nodig`): noemt de vraag regelingen en
  staan die allemaal in de kennisgraaf, en vraagt ze niet naar een andere tekst dan de huidige (een datum, een eerdere
  versie), dan doet `wetgeving_live` niet mee. Wat die bron dekt, staat dan niet in de vraag: de huidige tekst van een
  regeling in de graaf komt altijd uit de graaf (eval D01, acceptatie 3 dec 2026: "artikel 25 van de Invorderingswet 1990"
  liet het model eerst `zoek_regelingen` aanroepen; vragenset W08). Noemt de jurist de bron zelf, of hoort ze bij de keuze
  van het gesprek, dan blijft ze.
- Wat zo buiten de beurt valt, krijgt in de bronstand de reden `niet_nodig` ("niet nodig voor deze vraag"), niet "uit":
  de bron staat aan, de jurist neemt hem erbij door hem te noemen. Het event, het promptblok en een statusregel in het
  denkproces zeggen het.
"""
from __future__ import annotations

import re
from collections.abc import Set as AbstractSet
from typing import Any, Iterable

from bronmodel.connectors import CONNECTORS, genoemde as _genoemde

#: De connector die een regeling buiten de kennisgraaf leest (geen signaalwoord: elke wetsnaam zou er een zijn).
BUITEN_GRAAF = "wetgeving_live"

#: De reden in de bronstand voor een bron die aanstaat maar deze beurt niet meedoet.
NIET_NODIG = "niet_nodig"


def _filtervormen() -> dict[str, re.Pattern[str]]:
    """Zoekargumenten met een vaste vorm in de vraag: een dossiernummer, een vergaderjaar. Dezelfde patronen als de
    lijstroute (`bron_lijst`), zodat wat de lijstroute als filter leest, hier ook als filter telt."""
    from .bron_lijst import _DOSSIER_RE, _VERGADERJAAR_RE

    return {"dossier": _DOSSIER_RE, "vergaderjaar": _VERGADERJAAR_RE}


_WOORD = re.compile(r"[\w-]+")


def _woorden(tekst: str) -> str:
    return " " + " ".join(_WOORD.findall((tekst or "").casefold())) + " "


def _organen(tekst: str) -> set[str]:
    """De connectors waarvan de tekst een orgaan noemt (`ConnectorBeschrijving.organen`: "de Eerste Kamer", "de Hoge
    Raad", "het Ministerie van Financiën"), als hele woordgroep."""
    woorden = _woorden(tekst)
    return {n for n, c in CONNECTORS.items() if any(_woorden(o) in woorden for o in c.organen if o.strip())}


def genoemd(teksten: Iterable[str]) -> set[str]:
    """De connectors die deze teksten zelf noemen: een signaal of id (`noemt`, geen aanwijzing), of een orgaan."""
    return {n for t in teksten if t for n in (*_genoemde(t), *_organen(t))}


def filters_in(teksten: Iterable[str]) -> set[str]:
    """De connectors waarvan een zoekfilter een waarde in de tekst vindt: een filter met een vaste vorm
    (`_filtervormen`) of een veld met `waarden` ("belastingrecht"). Alleen als aanvulling op wat genoemd is."""
    vormen = _filtervormen()
    uit: set[str] = set()
    for t in (t for t in teksten if t):
        for n, c in CONNECTORS.items():
            for v in c.metadata:
                if any(f in vormen and vormen[f].search(t) for f in v.filters) or any(
                        re.search(p, t, re.IGNORECASE) for _, p in v.waarden):
                    uit.add(n)
    return uit


def van_route(upd: dict[str, Any]) -> set[str]:
    """De connectors waarvan de route die de supervisor in code koos al een tool aanroept: een genoemd stuk lezen
    (`bron_lezen`) of een lijstvraag (`bron_lijst`). Die horen altijd bij de keuze; anders liep de aanroep van de code zelf
    tegen een vernauwde stand aan (meting ronde 6, B18: "Welke publicaties horen bij Kamerdossier 36602?" noemt het
    Staatsblad, de lijstroute koos `zoek_kamerstukken {dossier}`, en Lex zei dat Kamerstukken uit stond)."""
    tools = {str(a.get("name", "")) for a in upd.get("bron_lezen") or [] if isinstance(a, dict)}
    lijst = upd.get("bron_lijst") or {}
    uit = {n for n, c in CONNECTORS.items() if tools & set(c.tools)}
    if isinstance(lijst, dict) and lijst.get("connector") in CONNECTORS:
        uit.add(lijst["connector"])
    return uit


def kies(stand: dict[str, dict[str, Any]], genoemde: set[str], vorige: list[str] | None,
         erbij: AbstractSet[str] = frozenset(), zonder: AbstractSet[str] = frozenset(),
         ) -> tuple[dict[str, dict[str, Any]], list[str] | None]:
    """(de bronstand van deze beurt, de keuze van het gesprek). `genoemde` beperkt, `erbij` komt alleen bij een keuze
    (een filter, een regeling buiten de graaf). De keuze is None als er niets te kiezen valt: dan blijft alles aan wat
    aanstaat. `zonder` doet deze beurt niet mee, ook zonder keuze, tenzij de vraag of het gesprek die bron noemt (de bron
    buiten de graaf bij een vraag over regelingen in de graaf). Een bron die uit stond, gaat hier nooit aan."""
    aan = [n for n, s in stand.items() if s.get("aan")]
    weg = {n for n in zonder if n in aan and n not in genoemde and n not in (vorige or [])}
    keuze = [n for n in aan if n in genoemde] or [n for n in aan if n in (vorige or [])]
    if not keuze:
        gekozen = vorige if not genoemde else None
        actief_ = [n for n in aan if n not in weg]
    else:
        gekozen = actief_ = [n for n in aan if (n in keuze or n in erbij) and n not in weg]
    if len(actief_) == len(aan):
        return stand, gekozen
    return {n: ({**s, "aan": False, "reden": NIET_NODIG} if n in aan and n not in actief_ else s)
            for n, s in stand.items()}, gekozen


#: Woorden waarmee een vraag naar een andere tekst dan de huidige vraagt: een datum, een jaar als moment, een eerdere of
#: latere versie. Dan kan de bron buiten de graaf (andere peildatums) nodig zijn, ook voor een regeling in de graaf (W07).
_ANDERE_TEKST = re.compile(
    r"\b\d{1,2}\s+(?:januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december)\b"
    r"|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}-\d{1,2}-\d{4}\b"
    r"|\b(?:in|op|per|tot|sinds|vanaf|vóór|voor|na|rond|uit)\s+(?:19|20)\d{2}\b"
    r"|\b(?:destijds|vroeger|toen|oorspronkelijk|oorspronkelijke|gold|golden|stond|stonden|zei|luidde|"
    r"gewijzigd|wijziging|wijzigingen|versie|versies|toestand|toestanden|peildatum|historie|historisch|historische|"
    r"eerder|eerdere|vorige|oude|toekomstig|toekomstige|straks|binnenkort|inwerkingtreding)\b",
    re.IGNORECASE)


def vraagt_andere_tekst(teksten: Iterable[str]) -> bool:
    """Vraagt een van de teksten naar een andere tekst dan de huidige (een datum, een eerdere versie: `_ANDERE_TEKST`)?
    Dan hoort de bron buiten de graaf erbij, ook als de vraag een andere bron noemt (hermeting spoor X, BK-17: "op 1 juni
    2009" naast "uitspraken van de Hoge Raad" beperkte de beurt tot de rechtspraak, en het label van X4c kon de tekst van
    toen niet aanbieden)."""
    return any(_ANDERE_TEKST.search(t or "") for t in teksten)


def aangewezen(teksten: Iterable[str]) -> set[str]:
    """De connectors waar een tekst naar wijst zonder ze te noemen: een aanwijzing (`ConnectorBeschrijving.aanwijzingen`,
    "wat bedoelde de wetgever", "waarom is het gewijzigd"). Ze komen erbij, maar beperken niet (K16): een aanwijzing zegt
    waar een deel van het antwoord staat, niet dat de vraag alleen daarover gaat."""
    lijst = list(teksten)
    return {n for n, c in CONNECTORS.items() if any(c.herkent(t) and not c.noemt(t) for t in lijst)}


def buiten_graaf_niet_nodig(teksten: Iterable[str], in_graaf: Iterable[bool | None]) -> bool:
    """Is de bron buiten de graaf (`BUITEN_GRAAF`) deze beurt overbodig? Ja als de teksten regelingen noemen die allemaal
    in de kennisgraaf staan (`buiten_graaf.regelingen_in_graaf` per tekst: geen enkele False, minstens één True), en
    geen ervan naar een andere tekst dan de huidige vraagt (`_ANDERE_TEKST`). Een vraag zonder regeling bij naam ("welke
    wet gaat over de langdurige zorg?") houdt de bron: die kan juist buiten de graaf liggen."""
    oordelen = list(in_graaf)
    if False in oordelen or True not in oordelen:
        return False
    return not any(_ANDERE_TEKST.search(t or "") for t in teksten)


def heropend(stand: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """De stand met elke bron die alleen deze beurt buiten de keuze viel (`niet_nodig`) weer aan. Voor een route die de
    code pas na het model kiest (ADR-016 A2-3c, `toon_stukken`): de keuze vóór de eerste ronde viel op de getypte vraag,
    en "Wat is het laatste?" noemt geen bron. Een bron die uit staat, blijft uit."""
    return {n: ({**s, "aan": True, "reden": "aan"} if s.get("reden") == NIET_NODIG else s) for n, s in stand.items()}


def actief(stand: dict[str, dict[str, Any]]) -> list[str]:
    return [n for n, s in stand.items() if s.get("aan")]
