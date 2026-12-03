"""Relatievoorstellen tussen markeringen (ADR-011 §*Voorstellen komen later, en eerst zonder model*).

Uit wat de keten van één bepaling al weet – de voorstellen, de kandidaten met hun bewijs, de nesting uit de fusie en
de UD-parse – volgen relaties tussen voorstellen. Geen model, geen geraden offset: een eindpunt is de lijst ankers van
een voorstel, precies zoals het naar de api gaat. De api zet die na het opslaan om naar het element-id
(`annotatie_v2_store.batch`).

Vier regels, in de volgorde van ADR-011, elk met een eigen code (verklaard in `verklaringen.yaml`, sectie `relatie`):

1. **`uitvoer`/`invoer` uit de functiedetector** (`REL_UITVOER_FUNCTIE`, `REL_INVOER_FUNCTIE`). Een afleidingsregel
   met bewijs `CALCULATION_QUANTITY` noemt in `Evidence.detail` de spans `uitkomst` en `invoer`. Een voorstel binnen de
   regel dat zo'n span overlapt (en de andere niet), hoort erbij; bij de uitvoer telt van geneste voorstellen het
   binnenste, `uitvoer` alleen als het er dan precies één is. **De invoer is een waarde** (L-2-2, Termijnen 19 nov 2026):
   draagt de invoerspan een variabele, parameter of tijdsaanduiding, dan is de grootste daarvan de invoer, en een
   rechtsobject erbinnen niet ('de dagtekening van het aanslagbiljet': de dagtekening). Dat rechtsobject krijgt een
   `kenmerk` van de variabele (`REL_KENMERK_INVOER`). Zonder waarde blijft het binnenste voorstel de invoer. De invoer
   krijgt de woordvolgorde als `volgorde` (1 = de eerste). Een datumregel (`DATE_ASSIGNMENT`, "invorderbaar zes weken
   na de dagtekening van …") noemt als invoer het tijdstip: de invoer is wat daarbinnen ligt, niet de termijn eromheen
   (meting bundel 3, 20 nov 2026). Daarna komt de duur: de tijdsaanduiding tussen de toestand en het tijdstip ('zes
   weken'), die binnen een afleidingsregel een eigen element is (`besluit.ontdubbel_tijd`; skill, markeren-fragmentgrenzen,
   besluit eigenaar 29 nov 2026). De datum zelf heeft geen formulering; de uitvoer is de toestand die op die datum
   intreedt ('invorderbaar'), als variabele gemarkeerd (`uitkomst`, voorbeelden.md E03; meting keten-termijnpatroon,
   24 nov 2026).
2. **`waarde` uit de nesting** (`REL_WAARDE_NESTING`): een parameterwaarde binnen een tijdsaanduiding die een parameter
   verbijzondert, of een parameter- of variabelewaarde binnen een parameter of variabele. De binnenste ouder telt.
3. **`operator_in` en `operand`** (`REL_OPERATOR_IN_NESTING`, `REL_OPERAND_WOORDVOLGORDE`): een operator in een
   voorwaarde of afleidingsregel; de naaste voorstellen links en rechts binnen die ouder zijn de operanden, met de
   woordvolgorde als `volgorde` (1 = links). Een andere operator ertussen breekt de reeks. Een ontkenning ('niet',
   'geen'; `EEN_OPERAND`) heeft één operand, de naaste rechts, op plek 1; ze breekt de reeks van een andere operator
   niet en is zelf nooit diens linkeroperand (M04 H2 *Operator*; Termijnen: "'niet' heeft één operand").
   De uitvoer van een afleidingsregel is nooit operand van een operator in die regel: een operator verbindt invoer
   (M01 h.4 §11; meting keten-termijnpatroon, 24 nov 2026: 'invorderbaar' werd operand van 'na').
   Wat een operator in een afleidingsregel of voorwaarde verbindt, is daarvan ook `invoer` (`REL_INVOER_OPERAND`): wat
   een voorwaarde vergelijkt, is wat zij toetst (M04 H2:62; skill relaties.md §*Wanneer is een diagram sluitend*).
4. **`voorwaarde` uit de aanhechting** (`REL_VOORWAARDE_AANHECHTING`): een voorwaardelijke bijzin (`advcl` met een
   voorwaardelijk `mark`) aan het hoofdpredicaat (`root`) hangt aan de enige rechtsbetrekking of afleidingsregel die dat
   predicaat draagt. Dragen precies één rechtsbetrekking en één afleidingsregel het predicaat samen (een bepaling met
   een recht én een rekenregel, M-2-1), dan gaat het voorstel naar beide, met `twee_dragers` in het spoor.

5. **Rollen via onderwerp en modaliteit** (`REL_ROL_ONDERWERP`, ADR-011 stap 7): binnen een rechtsbetrekking zegt de
   modaliteit wie het onderwerp is – rechthebbende bij een bevoegdheid ("kan", "mag", "is bevoegd"), plichthebbende
   bij een plicht ("moet", "is verplicht"). Het onderwerp is het rechtssubject dat het `nsubj`-token draagt. Een
   rechtsfeit: wie het onderwerp is, verricht het. Een zin met beide soorten woorden is twijfel.
   Ook `nsubj:pass` bij een naamwoordelijk modaal gezegde ("De belastingschuldige is gehouden …"), en zonder onderwerp in
   de ontleding het ene rechtssubject waarmee de normzin begint (`zinsbegin` in het spoor). De modaliteit leest lemma én
   woordvorm.
6. **De tegenpartij via het voorzetsel** (`REL_ROL_VOORZETSEL`): een rechtssubject na "aan", "ten aanzien van",
   "jegens" of "tegenover" heeft de andere rol dan het onderwerp; na "op verzoek van" is het rechthebbende van een
   plicht; na "van" bij een heffing of invordering ("wordt geheven van") plichthebbende.
   Zonder voorzetsel: het meewerkend voorwerp (`REL_ROL_MEEWERKEND`): een `iobj`, of het eerste van twee lijdende
   voorwerpen bij hetzelfde werkwoord ("de ontvanger mededeling te doen").
7. **Het voorwerp** (`REL_VOORWERP_ZINSDEEL`): het rechtsobject dat het lijdend voorwerp (`obj`) draagt, of in een
   lijdende of naamwoordelijke zin het onderwerp ("Winstaandeel wordt geheven", "is een aanslag invorderbaar"),
   met wat daarmee is nevengeschikt.

Wat in een voorwaarde binnen de rechtsbetrekking staat, telt voor de regels 5 tot en met 7 niet mee: dat is het
onderwerp van de voorwaarde, niet van de betrekking.

Overal geldt: **bij twijfel geen voorstel.** Twee even goede kandidaten voor één plek, een gedegradeerde parse, een
eindpunt zonder klasse: dan komt er niets. En elk voorstel moet door de catalogus (`jas_relaties.toegestaan`: klassen,
richting, subtype), dezelfde regels die de api daarna nog eens toetst. Een kenmerk alleen binnen de invoer van een
regel (regel 1).

8. **Uitzondering en toepassing naar een hele bepaling** (`REL_UITZONDERING_VERWIJZING`, `REL_TOEPASSING_VERWIJZING`,
   M-1-1): "In afwijking van <verwijzing>" maakt de kleinste afleidingsregel, rechtsbetrekking of voorwaarde om die
   woorden tot `uitzondering_op` naar het doel van de verwijzing; "vindt <verwijzing> toepassing" (de toepassingskeuze
   van de functiedetector) maakt de afleidingsregel tot `toepassing` naar dat doel. Het doel komt uit de graaf
   (`verwijzingen`, anker en `bwb:naar`), en is een hele bepaling (`naar_bron`): ook als niemand haar annoteerde.
9. **Tijd uit de nesting** (`REL_TIJD_NESTING`): de buitenste tijdsaanduiding binnen een rechtsbetrekking of
   rechtsfeit is daarvan de `tijd`, tenzij ze er al invoer of operand is. Valt een afleidingsregel binnen die drager, dan
   hoort de tijd bij de drager en niet bij de regel; alleen zonder drager is de regel de ouder (Handleiding §3.4c: de
   regel levert het tijdstip, de drager heeft het). Een tijdsaanduiding binnen een variabele of parameter hoort bij die
   waarde en krijgt geen `tijd`.
10. **Kenmerk van een object** (`REL_KENMERK_VAN`, `REL_KENMERK_GEZEGDE`, M01 h.4 §12): een variabele, of een tijds- of
   plaatsaanduiding die een variabele verbijzondert, met "van <rechtsobject>" erachter of aan haar eind ('de dagtekening
   van het aanslagbiljet') is een kenmerk van dat object; dat object is dan geen eigen invoer. En een variabele als
   naamwoordelijk deel van het gezegde ('Een belastingaanslag is invorderbaar') is een kenmerk van het onderwerp.

11. **Voorwaarde bij het antecedent** (`REL_VOORWAARDE_ANTECEDENT`): een voorwaarde in de vorm van een beperkende
   bijzin ("een voorlopige aanslag waarvan het aanslagbiljet …") stelt een eis aan het rechtssubject of rechtsobject
   waarmee zij begint. Dat antecedent hoort voor de regels 5–7 bij de drager, niet bij de voorwaarde.

14. **Het object van een subject** (`REL_OBJECT_VAN_SUBJECT`): een rechtsobject direct na een rechtssubject en "van"
   ("De gebruiker van het gebouw"), en wat daarmee met "of" of "en" is nevengeschikt ("of de grond"), krijgt
   `betrokken_object` vanaf dat subject (M01 h.4 §1: een rechtssubject staat in relatie tot rechtsobjecten, als eigenaar
   of houder). Alleen tekst ertussen die precies "van" (of "of"/"en") is.

13. **Kenmerk via de drager** (`REL_KENMERK_DRAGER`, na de andere regels): een variabele zonder kenmerk die de uitvoer is
   van een afleidingsregel binnen een rechtsbetrekking of rechtsfeit ('zoveel gelijke termijnen' in 'is een aanslag …
   invorderbaar in zoveel gelijke termijnen …'), of een eigenschap als bijvoeglijk woord zonder relatie ('invorderbaar'),
   is een kenmerk van het voorwerp van die drager (M01 h.4 §7–8: een variabele is een kenmerk van een rechtsobject of
   rechtssubject). Alleen bij één voorwerp, of bij voorwerpen die nevengeschikt zijn (dan van elk); anders niets.

12. **De enige passende kandidaat** (`REL_ENIGE_KANDIDAAT`, na alle andere regels): mist een verband dat de catalogus
   altijd verwacht (`verwacht`, skill relaties.md §Wanneer is een diagram sluitend), en is er binnen de formulering precies
   één markering die past, dan legt de keten het. Alleen voor verbanden waar *binnen* een vaste betekenis heeft: het
   voorwerp van een rechtsbetrekking of rechtsfeit (een rechtsobject erin, niet in een voorwaarde of regel erin), de
   drager van een voorwaarde (alleen in een bepaling met precies één centrale formulering, die haar omvat) en de invoer
   van een voorwaarde (de enige waarde erin die nog niets is). Partijen niet: welke rol een subject heeft, zegt de plek
   niet; de invoer van een afleidingsregel niet: de enige waarde erin is vaak haar uitvoer. Een rechtsobject direct na een
   voorzetsel is geen voorwerp, en een markering met dezelfde span als een andere (twee klassen) krijgt niets.

Binnen een rechtsbetrekking of rechtsfeit horen voorwerp, tijd en partijen bij die drager; een afleidingsregel erin
krijgt alleen haar invoer, uitvoer, operator en voorwaarde.

Deterministisch: dezelfde invoer geeft dezelfde lijst, in dezelfde volgorde.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Any, TypeGuard, TypeVar

from ..jas_relaties import BRON, als_klassen, toegestaan
from ..jas_relaties import VERWACHT as _VERWACHT
from .besluit import eindigt_op_van, is_van
from .detectoren.syntactisch import _VOORWAARDELIJK
from .fusie import Fusie
from .kandidaten import Candidate
from .taal import LinguisticAnalysis

_T = TypeVar("_T")
# De gegenereerde catalogus is JSON-vormig; mypy leidt er `object`-waarden uit af.
VERWACHT: dict[str, list[dict[str, Any]]] = _VERWACHT

# 9: "ten behoeve van" wijst de tegenpartij aan; `toepassing` vanuit een toepasselijkheidsregel ("is van overeenkomstige toepassing"; ronde 2 annotatie-iteraties)
# 8: een norm in de tegenwoordige tijd zonder modaal woord is een plicht (H2:46), en in een lijdende zin is de partij na
#    "door" de handelende partij (ronde 1 annotatie-iteraties: "wordt door de inspecteur toegewezen")
# 10: in een datumregel is ook de duur vóór het tijdstip invoer, na het tijdstip ('invorderbaar zes weken na de
#     dagtekening': de dagtekening 1, zes weken 2; besluit eigenaar 29 nov 2026, skill markeren-fragmentgrenzen)
# 11: de operanden van een operator in een afleidingsregel zijn ook invoer van die regel, als de functiedetector geen
#     invoerspan gaf ('De eerste termijn vervalt één maand na de dagtekening …', Iw 9 lid 5; hermeting 30 nov 2026)
# 12: bij een tijdoperator gaat een tijdsaanduiding als operand voor
# 13: tijd en voorwerp bij de drager (ook een rechtsfeit met een naamwoordelijk gezegde), niet bij de regel erin; kenmerk
#     via "van <rechtsobject>" en via het gezegde (bevinding eigenaar bij Iw 9 lid 1, 30 nov 2026)
# 14: van geneste eigenschappen met hetzelfde object is alleen de binnenste het kenmerk; een tijdsaanduiding binnen een
#     waarde is geen tijd van de uitspraak (nameting 30 nov 2026)
# 15: een voorwaarde krijgt de operanden van haar operatoren als invoer (wat zij toetst); het voorwerp van een lange
#     naamwoordelijke zin die de ontleding verkeerd ophangt; een beperkende bijzin is een voorwaarde bij haar antecedent,
#     dat zelf bij de drager blijft (diagram sluitend, Iw 9 lid 5 en 7, 30 nov 2026)
# 16: een verband dat de catalogus altijd verwacht (`verwacht`) en dat geen regel legde, met precies één passende
#     kandidaat binnen de formulering (voorwerp, voorwaarde bij haar drager, invoer); bij twijfel niets
# 17: partijen: `nsubj:pass` bij "is gehouden/verplicht", het rechtssubject waarmee de normzin begint als de ontleding geen
#     onderwerp vond, het meewerkend voorwerp als tegenpartij, en de modaliteit ook op de woordvorm (meting diagram
#     sluitend, 30 nov 2026: 12 van de 35 gaten waren partijen)
# 18: kenmerk via de drager: de uitvoer van een regel in een rechtsbetrekking of rechtsfeit, of een eigenschap als
#     bijvoeglijk woord zonder relatie, is een kenmerk van het voorwerp van die drager (één, of nevengeschikte)
# 19: een rechtssubject staat in relatie tot het rechtsobject na "van" ("de gebruiker van het gebouw of de grond"),
#     nieuw type `betrokken_object` (M01 h.4 §1)
VERSIE = "19"

REL_UITVOER_FUNCTIE = "REL_UITVOER_FUNCTIE"
REL_INVOER_FUNCTIE = "REL_INVOER_FUNCTIE"
REL_WAARDE_NESTING = "REL_WAARDE_NESTING"
REL_OPERATOR_IN_NESTING = "REL_OPERATOR_IN_NESTING"
REL_OPERAND_WOORDVOLGORDE = "REL_OPERAND_WOORDVOLGORDE"
REL_VOORWAARDE_AANHECHTING = "REL_VOORWAARDE_AANHECHTING"
REL_ROL_ONDERWERP = "REL_ROL_ONDERWERP"
REL_ROL_VOORZETSEL = "REL_ROL_VOORZETSEL"
REL_VOORWERP_ZINSDEEL = "REL_VOORWERP_ZINSDEEL"
REL_KENMERK_INVOER = "REL_KENMERK_INVOER"
REL_UITZONDERING_VERWIJZING = "REL_UITZONDERING_VERWIJZING"
REL_TOEPASSING_VERWIJZING = "REL_TOEPASSING_VERWIJZING"
REL_TIJD_NESTING = "REL_TIJD_NESTING"
REL_INVOER_OPERAND = "REL_INVOER_OPERAND"
REL_KENMERK_VAN = "REL_KENMERK_VAN"
REL_KENMERK_GEZEGDE = "REL_KENMERK_GEZEGDE"
REL_VOORWAARDE_ANTECEDENT = "REL_VOORWAARDE_ANTECEDENT"
REL_ENIGE_KANDIDAAT = "REL_ENIGE_KANDIDAAT"
REL_ROL_MEEWERKEND = "REL_ROL_MEEWERKEND"
REL_KENMERK_DRAGER = "REL_KENMERK_DRAGER"
REL_OBJECT_VAN_SUBJECT = "REL_OBJECT_VAN_SUBJECT"
#: Alle codes die deze module kan uitgeven; `tests/test_verklaringen.py` eist voor elk een verklaring.
CODES = (REL_UITVOER_FUNCTIE, REL_INVOER_FUNCTIE, REL_WAARDE_NESTING, REL_OPERATOR_IN_NESTING,
         REL_OPERAND_WOORDVOLGORDE, REL_VOORWAARDE_AANHECHTING, REL_ROL_ONDERWERP, REL_ROL_VOORZETSEL,
         REL_VOORWERP_ZINSDEEL, REL_KENMERK_INVOER, REL_UITZONDERING_VERWIJZING, REL_TOEPASSING_VERWIJZING,
         REL_TIJD_NESTING, REL_INVOER_OPERAND, REL_KENMERK_VAN, REL_KENMERK_GEZEGDE, REL_VOORWAARDE_ANTECEDENT,
         REL_ENIGE_KANDIDAAT, REL_ROL_MEEWERKEND, REL_KENMERK_DRAGER, REL_OBJECT_VAN_SUBJECT)

AR, VW, OP, RB, RF = "Afleidingsregel", "Voorwaarde", "Operator", "Rechtsbetrekking", "Rechtsfeit"
RS, RO = "Rechtssubject", "Rechtsobject"
VAR, PAR, TIJD = "Variabele en variabelewaarde", "Parameter en parameterwaarde", "Tijdsaanduiding"
#: De bewijscodes van de functiedetector die een uitkomst- en een invoerspan noemen (`detectoren/functies.py`).
_FUNCTIE_SPANS = frozenset({"CALCULATION_QUANTITY", "DATE_ASSIGNMENT"})
#: De datumregel ('invorderbaar zes weken na de dagtekening van …'): de invoer is wat binnen het tijdstip ligt, niet de
#: duur eromheen, en de uitvoer is precies de toestand ('invorderbaar'), als die een variabele is.
_ALLEEN_INVOER = frozenset({"DATE_ASSIGNMENT"})
#: Klassen die een waarde dragen: daarmee rekent een regel (de invoer), een rechtsobject niet.
WAARDEN = (VAR, PAR, TIJD)
#: Operatoren met één operand: de ontkenning (M04 H2 *Operator*). Op de tekst van de markering, zonder hoofdletters.
EEN_OPERAND = frozenset({"niet", "geen"})


@dataclass(frozen=True)
class _El:
    """Eén voorstel als eindpunt: klasse, subtype en het ene lokale anker."""

    id: str
    klasse: str
    subtype: str
    bron_iri: str
    start: int
    eind: int
    ankers: tuple
    kandidaat: Candidate | None

    def bevat(self, ander: _El) -> bool:
        return (self.bron_iri == ander.bron_iri and self.start <= ander.start and ander.eind <= self.eind
                and (self.start, self.eind) != (ander.start, ander.eind))

    def overlapt(self, start: int, eind: int) -> bool:
        return self.start < eind and start < self.eind

    @property
    def lengte(self) -> int:
        return self.eind - self.start


def _elementen(voorstellen: list[dict[str, Any]], fusie: Fusie) -> list[_El]:
    """De voorstellen die een eindpunt kunnen zijn: met een klasse en één anker (zo levert de keten ze)."""
    per_id = fusie.per_id()
    uit = []
    for v in voorstellen:
        ankers = v.get("ankers") or []
        if not v.get("klasse") or len(ankers) != 1:
            continue
        a = ankers[0]
        kid = ((v.get("trace") or {}).get("kandidaat") or {}).get("id", "")
        uit.append(_El(id=str(v.get("id", "")), klasse=v["klasse"], subtype=v.get("jas_subtype") or "",
                       bron_iri=a["bron_iri"], start=a["start"], eind=a["eind"], ankers=tuple(ankers),
                       kandidaat=per_id.get(kid)))
    return sorted(uit, key=lambda e: (e.bron_iri, e.start, -e.eind, e.klasse, e.id))


def _voorstel(type_: str, van: _El, naar: _El, code: str, volgorde: int | None = None, **detail) -> dict[str, Any]:
    return {"van_ankers": [dict(a) for a in van.ankers], "naar_ankers": [dict(a) for a in naar.ankers],
            "type": type_, "volgorde": volgorde,
            "spoor": {"door": "regel", "regel": code, "versie": VERSIE, "van_element": van.id,
                      "naar_element": naar.id, **({"detail": detail} if detail else {})}}


def _voorstel_bron(type_: str, van: _El, bron_iri: str, code: str, **detail) -> dict[str, Any]:
    """Een relatie naar een hele bepaling (M-1-1): aan de kant naar geen ankers maar de bron-IRI."""
    return {"van_ankers": [dict(a) for a in van.ankers], "naar_bron": bron_iri, "type": type_, "volgorde": None,
            "spoor": {"door": "regel", "regel": code, "versie": VERSIE, "van_element": van.id,
                      "naar_element": bron_iri, **({"detail": detail} if detail else {})}}


def _enige(kandidaten: list[_T]) -> _T | None:
    return kandidaten[0] if len(kandidaten) == 1 else None


def _minimaal(kandidaten: list[_El]) -> list[_El]:
    """Zonder wat een ander omvat: de markering die de span het scherpst raakt ('volle maanden', niet ook de
    bijzin eromheen). Geneste markeringen zijn zo geen twijfel; twee naast elkaar wel."""
    return [k for k in kandidaten if not any(k.bevat(o) for o in kandidaten)]


def _binnenste(ouders: list[_El]) -> _El | None:
    """De kleinste ouder; twee even kleine (zelfde span, andere klasse) is twijfel."""
    if not ouders:
        return None
    kleinst = min(o.lengte for o in ouders)
    return _enige([o for o in ouders if o.lengte == kleinst])


def _past(type_: str, van: _El, naar: _El) -> bool:
    return van.id != naar.id and toegestaan(type_, van.klasse, naar.klasse, van.subtype, naar.subtype)


# --- 1. uitvoer en invoer uit de functiedetector -------------------------------------------------------------------

def _span(x: object) -> TypeGuard[dict[str, Any]]:
    return isinstance(x, dict) and isinstance(x.get("start"), int) and isinstance(x.get("eind"), int)


def _functiespans(k: Candidate) -> list[tuple[dict | None, dict]]:
    uit = []
    for e in k.evidence:
        if e.code not in _FUNCTIE_SPANS:
            continue
        try:
            d = json.loads(e.detail or "{}")
        except ValueError:
            continue
        u, i = d.get("uitkomst"), d.get("invoer")
        if e.code in _ALLEEN_INVOER and _span(i):
            uit.append(({**u, "precies": True} if _span(u) else None, i))
        elif _span(u) and _span(i):
            uit.append((u, i))
    return uit


def _functie(els: list[_El], eigendom: frozenset[str] = frozenset()) -> list[dict[str, Any]]:
    """`eigendom`: de rechtsobjecten die een kenmerk dragen ("de dagtekening van het aanslagbiljet", `_kenmerk_van`);
    die zijn geen eigen invoer."""
    uit = []
    for regel in els:
        if regel.klasse != AR or regel.kandidaat is None:
            continue
        for u, i in _functiespans(regel.kandidaat):
            binnen = [x for x in els if regel.bevat(x)]
            if u is None or u.get("precies"):
                # Een datumregel: de invoer is wat binnen het tijdstip ligt, niet de duur die het omvat; de uitvoer is
                # de variabele precies op de toestand.
                kandidaten = [x for x in binnen if i["start"] <= x.start and x.eind <= i["eind"]]
                uitkomst = [x for x in els if u and (x.start, x.eind) == (u["start"], u["eind"]) and x.klasse == VAR
                            and x.bron_iri == regel.bron_iri and _past("uitvoer", regel, x)]
                if (x := _enige(uitkomst)) is not None:
                    uit.append(_voorstel("uitvoer", regel, x, REL_UITVOER_FUNCTIE, span=(u or {}).get("tekst", "")))
            else:
                uitkomst = _minimaal([x for x in binnen if x.overlapt(u["start"], u["eind"])
                                      and not x.overlapt(i["start"], i["eind"]) and _past("uitvoer", regel, x)])
                if (x := _enige(uitkomst)) is not None:
                    uit.append(_voorstel("uitvoer", regel, x, REL_UITVOER_FUNCTIE, span=u.get("tekst", "")))
                kandidaten = [x for x in binnen if x.overlapt(i["start"], i["eind"])
                              and not x.overlapt(u["start"], u["eind"])]
            invoer, kenmerken = _invoer([x for x in kandidaten if x.id not in eigendom], regel)
            invoer = sorted(invoer, key=lambda e: (e.start, e.eind))
            if u is None or u.get("precies"):
                invoer += [x for x in [_duur(binnen, regel, u, i)] if x is not None and x not in invoer]
            for volgorde, x in enumerate(invoer, start=1):
                uit.append(_voorstel("invoer", x, regel, REL_INVOER_FUNCTIE, volgorde, span=i.get("tekst", "")))
            for var, obj in kenmerken:
                uit.append(_voorstel("kenmerk", var, obj, REL_KENMERK_INVOER))
    return uit


def _duur(binnen: list[_El], regel: _El, u: dict | None, i: dict) -> _El | None:
    """De duur van een datumregel: de tijdsaanduiding tussen de toestand en het tijdstip ('zes weken' in 'invorderbaar
    zes weken na de dagtekening'). Niet de termijn die het tijdstip omvat, en alleen als er precies één is."""
    na_toestand = u["eind"] if _span(u) else regel.start
    return _enige([x for x in binnen if x.klasse == TIJD and na_toestand <= x.start and x.eind <= i["start"]
                   and _past("invoer", x, regel)])


def _invoer(kandidaten: list[_El], regel: _El) -> tuple[list[_El], list[tuple[_El, _El]]]:
    """De invoer binnen de invoerspan, en de kenmerken die een waarde aan haar rechtsobject geven.

    Een waarde is de invoer, de grootste als ze genest zijn ('de dagtekening van het aanslagbiljet', niet ook 'het
    aanslagbiljet'); wat erbinnen ligt, is geen invoer meer. Een rechtsobject binnen een variabele is daarvan het
    kenmerk. Buiten de waarden blijft het binnenste voorstel, zoals altijd."""
    waarden = [x for x in kandidaten if x.klasse in WAARDEN and _past("invoer", x, regel)]
    groot = [w for w in waarden if not any(o.bevat(w) for o in waarden)]
    binnen_waarde = [x for x in kandidaten if any(w.bevat(x) for w in groot)]
    # Wat een waarde omvat ('als er volle maanden overblijven' om 'volle maanden') is evenmin invoer.
    rest = _minimaal([x for x in kandidaten if x not in groot and x not in binnen_waarde
                      and not any(x.bevat(w) for w in groot) and _past("invoer", x, regel)])
    kenmerken = [(_binnenste([w for w in groot if w.bevat(x)]), x) for x in binnen_waarde if x.klasse == RO]
    return [*groot, *rest], [(w, x) for w, x in kenmerken if w is not None and _past("kenmerk", w, x)]


# --- nesting uit de fusie ------------------------------------------------------------------------------------------

def _genest(fusie: Fusie) -> set[tuple[str, str]]:
    """(buiten, binnen) per kandidaat-id: de `bevat`-relaties van de fusie."""
    return {(r.van, r.naar) for r in fusie.relaties if r.soort == "bevat"}


def _in(ouder: _El, kind: _El, genest: set[tuple[str, str]]) -> bool:
    """Genest volgens de fusie én volgens de ankers van de voorstellen (die een spanoptie kunnen dragen)."""
    return (ouder.kandidaat is not None and kind.kandidaat is not None
            and (ouder.kandidaat.id, kind.kandidaat.id) in genest and ouder.bevat(kind))


# --- 2. waarde -----------------------------------------------------------------------------------------------------

def _waardeouder(waarde: _El, ouder: _El) -> bool:
    """Een parameterwaarde hoort bij een parameter, een variabelewaarde bij een variabele; een tijdsaanduiding die er
    een verbijzondert telt als die klasse (`als_klassen`, de catalogus)."""
    if waarde.subtype == "parameterwaarde" and waarde.klasse == PAR:
        soort = (PAR, "parameter")
    elif waarde.subtype == "variabelewaarde" and waarde.klasse == VAR:
        soort = (VAR, "variabele")
    else:
        return False
    return any(k == soort[0] and s in (soort[1], "") for k, s in als_klassen(ouder.klasse, ouder.subtype))


def _waarde(els: list[_El], genest: set[tuple[str, str]]) -> list[dict[str, Any]]:
    uit = []
    for w in els:
        ouder = _binnenste([o for o in els if _in(o, w, genest) and _waardeouder(w, o)])
        if ouder is not None and _past("waarde", w, ouder):
            uit.append(_voorstel("waarde", w, ouder, REL_WAARDE_NESTING))
    return uit


# --- 3. operator en operanden --------------------------------------------------------------------------------------

def _een_operand(op: _El) -> bool:
    return op.klasse == OP and str(op.ankers[0].get("tekst", "")).strip().lower() in EEN_OPERAND


def _operand(op: _El, ouder: _El, els: list[_El], links: bool, unair: AbstractSet[str] = frozenset(),
             uitvoer: frozenset[tuple[str, str]] = frozenset()) -> _El | None:
    # Een ontkenning breekt de reeks niet: 'de toepassing … niet leidt tot meer dan één termijn' heeft links van
    # 'meer dan' de toepassing, niet de ontkenning.
    andere_ops = [o for o in els if o.klasse == OP and o.id != op.id and o.bron_iri == op.bron_iri and o.id not in unair]
    kandidaten = []
    for x in els:
        if x.id in (op.id, ouder.id) or not ouder.bevat(x) or x.overlapt(op.start, op.eind):
            continue
        if (ouder.id, x.id) in uitvoer:                # de uitvoer van de regel is geen invoer van zijn bewerking
            continue
        if links and x.id in unair:
            continue
        if links and x.eind > op.start or not links and x.start < op.eind:
            continue
        tussen = (x.eind, op.start) if links else (op.eind, x.start)
        if any(tussen[0] <= o.start and o.eind <= tussen[1] for o in andere_ops):
            continue                                   # een andere operator ertussen: niet meer de naaste
        if _past("operand", x, op):
            kandidaten.append(x)
    if not kandidaten:
        return None
    naast = max(x.eind for x in kandidaten) if links else min(x.start for x in kandidaten)
    dichtst = [x for x in kandidaten if (x.eind if links else x.start) == naast]
    # Bij een tijdoperator ('na', 'later') is de operand een tijdsaanduiding: de duur 'een maand', niet een groep
    # 'telkens een maand' van een andere klasse (hermeting 30 nov 2026, Iw 9 lid 5 en 6).
    if str(op.ankers[0].get("tekst", "")).strip().lower() in TIJDOPERATOREN and any(x.klasse == TIJD for x in dichtst):
        dichtst = [x for x in dichtst if x.klasse == TIJD]
    # Van de groepen die even dicht staan, de volle: 'het bedrag van de aanslag', niet ook 'de aanslag'.
    grootst = max(x.lengte for x in dichtst)
    return _enige([x for x in dichtst if x.lengte == grootst])


def _operator(els: list[_El], genest: set[tuple[str, str]],
              uitvoer: frozenset[tuple[str, str]] = frozenset()) -> list[dict[str, Any]]:
    """`uitvoer`: (regel, uitvoer) per `uitvoer`-voorstel; die uitvoer is geen operand binnen de regel."""
    uit = []
    unair = {e.id for e in els if _een_operand(e)}
    for op in (e for e in els if e.klasse == OP):
        ouder = _binnenste([o for o in els if o.klasse in (VW, AR) and _in(o, op, genest)])
        if ouder is None or not _past("operator_in", op, ouder):
            continue
        uit.append(_voorstel("operator_in", op, ouder, REL_OPERATOR_IN_NESTING))
        plekken = ((1, False),) if op.id in unair else ((1, True), (2, False))
        for volgorde, links in plekken:
            x = _operand(op, ouder, els, links, unair, uitvoer)
            if x is not None:
                uit.append(_voorstel("operand", x, op, REL_OPERAND_WOORDVOLGORDE, volgorde))
    return uit


#: Operatoren die een duur bij een moment tellen: het moment is de eerste invoer, de duur de tweede (skill,
#: voorbeelden.md vb. 1: invoer 1 de dagtekening, 2 zes weken).
TIJDOPERATOREN = frozenset({"na", "vóór", "voor", "later", "eerder"})


def _invoer_uit_operanden(els: list[_El], functie: list[dict[str, Any]], operatoren: list[dict[str, Any]],
                          uitvoer: frozenset[tuple[str, str]]) -> list[dict[str, Any]]:
    """`invoer` (`REL_INVOER_OPERAND`): wat een operator in een afleidingsregel of voorwaarde verbindt, is invoer van die
    regel of voorwaarde (skill, relaties.md: 'een voorwaarde en een afleidingsregel bestaan uit operanden en operatoren';
    wat een voorwaarde vergelijkt, is haar invoer, M04 H2:62; M01 h.4 §6). Alleen een waarde (variabele, parameter,
    tijdsaanduiding), alleen wat nog geen invoer of uitvoer van de regel is, en na de invoer die de functiedetector al
    gaf. Bij een tijdoperator ('na', 'later') eerst het moment, dan de duur."""
    per_id = {e.id: e for e in els}
    al = {(r["spoor"]["van_element"], r["spoor"]["naar_element"]) for r in functie if r["type"] == "invoer"}
    volgnr: dict[str, int] = {}
    for r in functie:
        if r["type"] == "invoer":
            regel = r["spoor"]["naar_element"]
            volgnr[regel] = max(volgnr.get(regel, 0), r["volgorde"] or 0)
    operanden: dict[str, list[tuple[int, str]]] = {}
    for r in operatoren:
        if r["type"] == "operand":
            operanden.setdefault(r["spoor"]["naar_element"], []).append((r["volgorde"] or 0, r["spoor"]["van_element"]))
    uit = []
    for r in (x for x in operatoren if x["type"] == "operator_in"):
        op, regel = per_id.get(r["spoor"]["van_element"]), per_id.get(r["spoor"]["naar_element"])
        if op is None or regel is None or regel.klasse not in (AR, VW):
            continue
        tijd = str(op.ankers[0].get("tekst", "")).strip().lower() in TIJDOPERATOREN
        for _, x_id in sorted(operanden.get(op.id, []), reverse=tijd):
            x = per_id.get(x_id)
            if (x is None or x.klasse not in WAARDEN or (x.id, regel.id) in al or (regel.id, x.id) in uitvoer
                    or not _past("invoer", x, regel)):
                continue
            al.add((x.id, regel.id))
            volgnr[regel.id] = volgnr.get(regel.id, 0) + 1
            uit.append(_voorstel("invoer", x, regel, REL_INVOER_OPERAND, volgnr[regel.id]))
    return uit


# --- 4. voorwaarde -------------------------------------------------------------------------------------------------

def _aanhechting(v: _El, a: LinguisticAnalysis) -> int | None:
    """Het hoofdpredicaat (`root`) waaraan de voorwaardelijke bijzin van `v` hangt, of None."""
    binnen = [t for t in a.tokens if v.start <= t.start and t.eind <= v.eind]
    koppen = [t for t in binnen if t.deprel == "advcl" and 0 <= t.head < len(a.tokens)
              and not (v.start <= a.tokens[t.head].start and a.tokens[t.head].eind <= v.eind)]
    if len(koppen) != 1:
        return None
    kop = koppen[0]
    if not any(a.tokens[m].deprel == "mark" and a.tokens[m].tekst.lower() in _VOORWAARDELIJK
               and v.start <= a.tokens[m].start for m in a.subboom(kop.i)):
        return None
    hoofd = a.tokens[kop.head]
    return hoofd.i if hoofd.deprel == "root" else None


def _voorwaarde(els: list[_El], analyses: Mapping[str, LinguisticAnalysis | None]) -> list[dict[str, Any]]:
    uit = []
    for v in (e for e in els if e.klasse == VW):
        a = analyses.get(v.bron_iri)
        if a is None or a.gedegradeerd:
            continue
        hoofd = _aanhechting(v, a)
        if hoofd is None:
            continue
        t = a.tokens[hoofd]
        dragers = [d for d in els if d.klasse in (RB, AR) and d.id != v.id and d.bron_iri == v.bron_iri
                   and d.start <= t.start and t.eind <= d.eind]
        twee = len(dragers) == 2 and {d.klasse for d in dragers} == {RB, AR}
        for drager in (dragers if twee else [d for d in [_enige(dragers)] if d is not None]):
            if _past("voorwaarde", drager, v):
                uit.append(_voorstel("voorwaarde", drager, v, REL_VOORWAARDE_AANHECHTING, ud_pad="advcl+mark→root",
                                     predicaat=t.tekst, **({"twee_dragers": True} if twee else {})))
    return uit


#: Het begin van een beperkende bijzin, direct na zijn antecedent ("een aanslag waarvan het aanslagbiljet …").
_BETREKKELIJK = re.compile(r"\s*,?\s*(?:waar(?:van|op|in|bij|aan|mee|voor|uit|over|door|naar|tegen|onder)|die|dat|wiens|"
                           r"wier|welke|wie)\b", re.IGNORECASE)


def _antecedent(v: _El, els: list[_El], tekst: str) -> _El | None:
    """Het rechtssubject of rechtsobject waarmee een voorwaarde begint en waarop de beperkende bijzin erna slaat
    ("een voorlopige aanslag waarvan het aanslagbiljet een dagtekening heeft die ligt voor het jaar …"), of None. Het
    grootste dat op het begin van de voorwaarde staat, en direct erna een betrekkelijk voornaamwoord."""
    kandidaten = [x for x in els if x.klasse in (RS, RO) and v.bevat(x) and x.start == v.start]
    if not kandidaten or not tekst:
        return None
    x = max(kandidaten, key=lambda e: e.lengte)
    return x if _BETREKKELIJK.match(tekst, x.eind) else None


def _voorwaarde_antecedent(els: list[_El], teksten: Mapping[str, str]) -> list[dict[str, Any]]:
    """`voorwaarde` (`REL_VOORWAARDE_ANTECEDENT`): een voorwaarde in de vorm van een beperkende bijzin stelt een eis aan
    haar antecedent (M01 h.4 §5: voorwaarden worden gesteld aan rechtssubjecten en rechtsobjecten; de catalogus laat
    `voorwaarde` vanaf beide toe). Diagram sluitend, Iw 1990 art. 9 lid 7 (30 nov 2026): zo'n voorwaarde had geen drager."""
    uit = []
    for v in (e for e in els if e.klasse == VW):
        x = _antecedent(v, els, teksten.get(v.bron_iri, ""))
        if x is not None and _past("voorwaarde", x, v):
            uit.append(_voorstel("voorwaarde", x, v, REL_VOORWAARDE_ANTECEDENT))
    return uit


# --- 5–7. rollen en voorwerp (ADR-011 stap 7: een lexicon van predicaten) ------------------------------------------

#: Lemma's die een bevoegdheid of recht maken van de betrekking: het onderwerp is rechthebbende.
RECHT = frozenset({"kunnen", "mogen", "bevoegd", "gerechtigd", "aanspraak", "recht"})
#: Lemma's die een plicht maken van de betrekking: het onderwerp is plichthebbende.
PLICHT = frozenset({"moeten", "verplichten", "verplicht", "gehouden", "dienen", "verschuldigd"})
#: Woorden vlak voor een rechtssubject die de tegenpartij aanwijzen: de andere rol dan het onderwerp.
#: "ten behoeve van" (ronde 2 annotatie-iteraties, BW 4:229 lid 1: "verplicht ten behoeve van hun mede-erfgenamen").
TEGENPARTIJ = ("ten aanzien van", "ten behoeve van", "tegenover", "jegens", "aan")
#: Werkwoorden (deelwoord) waarbij "van X" de plichtige noemt: "wordt geheven van de houder".
HEFFEN = ("geheven", "ingevorderd", "geïnd", "gevorderd")


def _woorden(tekst: str) -> str:
    return " ".join(tekst.lower().split())


def _modaliteit(drager: _El, a: LinguisticAnalysis, uitgezonderd: list[_El]) -> str | None:
    """`recht`, `plicht` of None (geen van beide, of beide: twijfel), uit de lemma's binnen de drager buiten de voorwaarden.

    Zonder modaal woord is een norm in de tegenwoordige tijd een plicht ("wordt … toegewezen", "stelt … in kennis"; H2:46,
    jas-klassen-referentie §3), maar alleen als de detector haar zo aanbood (`NORM_IN_PRESENT_TENSE`): een gevolg of een
    toestand in de tegenwoordige tijd is geen plicht."""
    # Lemma én woordvorm: spaCy maakt van "gehouden" het lemma "houden" (Iw 1990 art. 22bis lid 3, 30 nov 2026).
    lemmas = {w for t in a.tokens if drager.start <= t.start and t.eind <= drager.eind
              and not any(u.start <= t.start and t.eind <= u.eind for u in uitgezonderd)
              for w in (t.lemma.lower(), t.tekst.lower())}
    recht, plicht = bool(lemmas & RECHT), bool(lemmas & PLICHT)
    if not recht and not plicht and drager.kandidaat is not None \
            and any(e.code == "NORM_IN_PRESENT_TENSE" for e in drager.kandidaat.evidence):
        return "plicht"
    return "recht" if recht and not plicht else "plicht" if plicht and not recht else None


def _meewerkend(s: _El, tokens: list, a: LinguisticAnalysis) -> bool:
    """Draagt rechtssubject `s` het meewerkend voorwerp: een `iobj`, of een `obj` naast een tweede `obj` van hetzelfde
    werkwoord ("de ontvanger mededeling te doen"). Eén lijdend voorwerp alleen is het voorwerp, geen partij."""
    for t in tokens:
        if not (s.start <= t.start and t.eind <= s.eind) or t.deprel not in ("iobj", "obj"):
            continue
        if t.deprel == "iobj":
            return True
        broers = [x for x in tokens if x.deprel == "obj" and x.head == t.head and x.i != t.i]
        if broers and all(not (s.start <= x.start and x.eind <= s.eind) for x in broers) and t.i < min(x.i for x in broers):
            return True
    return False


def _drager_van(token, kandidaten: list[_El]) -> _El | None:
    """De kleinste markering die het token draagt; twee even kleine is twijfel."""
    return _binnenste([k for k in kandidaten if k.start <= token.start and token.eind <= k.eind])


def _voor(tekst: str, el: _El, drager: _El, woorden: tuple[str, ...]) -> str | None:
    """Welk van `woorden` vlak vóór de markering staat, binnen de drager (op woordgrens)."""
    voor = _woorden(tekst[drager.start:el.start])
    return next((w for w in woorden if voor == w or voor.endswith(" " + w)), None)


def _rollen(els: list[_El], analyses: Mapping[str, LinguisticAnalysis | None]) -> list[dict[str, Any]]:
    uit = []
    for drager in (e for e in els if e.klasse in (RB, RF)):
        a = analyses.get(drager.bron_iri)
        if a is None or a.gedegradeerd:
            continue
        voorwaarden, binnen = _zonder_voorwaarden(drager, els, a.tekst)
        subjecten = [x for x in binnen if x.klasse == RS]
        objecten = [x for x in binnen if x.klasse == RO]
        tokens = [t for t in a.tokens if drager.start <= t.start and t.eind <= drager.eind
                  and not any(v.start <= t.start and t.eind <= v.eind for v in voorwaarden)]
        modaliteit = _modaliteit(drager, a, voorwaarden) if drager.klasse == RB else None
        onderwerp, zinsbegin = _onderwerp(drager, a, tokens, subjecten, modaliteit)
        rol_onderwerp = ("verricht" if drager.klasse == RF else
                         "rechthebbende" if modaliteit == "recht" else "plichthebbende" if modaliteit == "plicht" else None)
        if onderwerp is not None and rol_onderwerp and _past(rol_onderwerp, onderwerp, drager):
            uit.append(_voorstel(rol_onderwerp, onderwerp, drager, REL_ROL_ONDERWERP, modaliteit=modaliteit or "feit",
                                 **({"zinsbegin": True} if zinsbegin else {})))
        # 6. De tegenpartij en de plichtige van een heffing.
        if drager.klasse == RB:
            uit += _tegenpartijen(drager, a, tokens, subjecten, onderwerp, modaliteit)
        # 7. Het voorwerp: het lijdend voorwerp, of het onderwerp van een lijdende of naamwoordelijke zin.
        uit += _voorwerpen(drager, a, _lijdend(a, tokens, subjecten, objecten), objecten)
    return uit


def _zonder_voorwaarden(drager: _El, els: list[_El], tekst: str) -> tuple[list[_El], list[_El]]:
    """De voorwaarden binnen de drager, en wat er binnen de drager buiten die voorwaarden valt."""
    binnen = [x for x in els if drager.bevat(x) and x.bron_iri == drager.bron_iri]
    voorwaarden = [x for x in binnen if x.klasse == VW]
    # Het antecedent van een beperkende bijzin hoort bij de drager, niet bij de voorwaarde: de voorwaarde begint
    # pas erna ("is een voorlopige aanslag waarvan … invorderbaar": de aanslag is het voorwerp).
    antecedenten = {v.id: x for v in voorwaarden if (x := _antecedent(v, binnen, tekst)) is not None}
    voorwaarden = [_El(v.id, v.klasse, v.subtype, v.bron_iri, antecedenten[v.id].eind, v.eind, v.ankers, v.kandidaat)
                   if v.id in antecedenten else v for v in voorwaarden]
    binnen = [x for x in binnen if not any(v.bevat(x) or v.id == x.id for v in voorwaarden)]
    return voorwaarden, binnen


def _onderwerp(drager: _El, a: LinguisticAnalysis, tokens: list, subjecten: list[_El],
               modaliteit: str | None) -> tuple[_El | None, bool]:
    """5. Het onderwerp: `nsubj`, of `nsubj:pass` bij een naamwoordelijk modaal gezegde ("is gehouden", "is verplicht":
    geen lijdende vorm, het onderwerp is de partij). Met of het van het zinsbegin komt."""
    tekst = a.tekst
    modaal = RECHT | PLICHT
    onderwerp = _enige(list({d.id: d for t in tokens if (t.deprel == "nsubj" or (
        t.deprel == "nsubj:pass" and 0 <= t.head < len(a.tokens) and a.tokens[t.head].tekst.lower() in modaal))
        and (d := _drager_van(t, subjecten)) is not None}.values()))
    zinsbegin = False
    lijdende_zin = any(t.deprel == "aux:pass" for t in tokens)
    if onderwerp is None and modaliteit and not lijdende_zin:
        # De ontleding vond geen onderwerp (AWR 50 lid 4: "De gebruiker van het gebouw … is verplicht …" maakte
        # 'gebruiker' tot kern van de zin): het ene rechtssubject waarmee de normzin begint.
        begin = tekst[drager.start:].lstrip()
        eerste = drager.start + (len(tekst[drager.start:]) - len(begin))
        onderwerp = _enige([s for s in subjecten if s.start == eerste])
        zinsbegin = onderwerp is not None
    if onderwerp is None and lijdende_zin:
        # Een lijdende zin: de partij na "door" handelt ("wordt door de inspecteur toegewezen"), niet het onderwerp.
        onderwerp = _enige([s for s in subjecten if _voor(tekst, s, drager, ("door",))])
    return onderwerp, zinsbegin


def _tegenpartij_rol(tekst: str, s: _El, drager: _El, modaliteit: str | None, heffing: bool) -> str | None:
    """De rol die het voorzetsel vóór het rechtssubject geeft, of None."""
    if _voor(tekst, s, drager, ("op verzoek van",)) and modaliteit == "plicht":
        return "rechthebbende"
    if _voor(tekst, s, drager, TEGENPARTIJ) and modaliteit:
        return "plichthebbende" if modaliteit == "recht" else "rechthebbende"
    if heffing and _voor(tekst, s, drager, ("van",)):
        return "plichthebbende"
    return None


def _tegenpartijen(drager: _El, a: LinguisticAnalysis, tokens: list, subjecten: list[_El], onderwerp: _El | None,
                   modaliteit: str | None) -> list[dict[str, Any]]:
    """6. De tegenpartij en de plichtige van een heffing, bij een rechtsbetrekking."""
    uit = []
    tekst = a.tekst
    heffing = any(w in _woorden(tekst[drager.start:drager.eind]).split() for w in HEFFEN)
    for s in subjecten:
        if onderwerp is not None and s.id == onderwerp.id:
            continue
        rol = _tegenpartij_rol(tekst, s, drager, modaliteit, heffing)
        if rol and _past(rol, s, drager):
            uit.append(_voorstel(rol, s, drager, REL_ROL_VOORZETSEL,
                                 voorzetsel=_voor(tekst, s, drager, ("op verzoek van", *TEGENPARTIJ, "van")) or ""))
        elif modaliteit and _meewerkend(s, tokens, a):
            # Het meewerkend voorwerp zonder "aan" ("de ontvanger mededeling te doen"): de tegenpartij.
            rol = "plichthebbende" if modaliteit == "recht" else "rechthebbende"
            if _past(rol, s, drager):
                uit.append(_voorstel(rol, s, drager, REL_ROL_MEEWERKEND))
    return uit


def _met_koppelwerkwoord(a: LinguisticAnalysis, i: int) -> bool:
    """Draagt token `i` een koppelwerkwoord?"""
    return any(a.tokens[k].deprel == "cop" for k in a.kinderen(i))


def _lijdend(a: LinguisticAnalysis, tokens: list, subjecten: list[_El], objecten: list[_El]) -> set[int]:
    """7. De tokens die het voorwerp kunnen dragen: het lijdend voorwerp, of het onderwerp van een lijdende of
    naamwoordelijke zin."""
    lijdend = {t.i for t in tokens if t.deprel == "obj"}
    lijdend |= {t.i for t in tokens if t.deprel == "nsubj:pass"}
    if not subjecten:
        # Een naamwoordelijke zin (een rechtsbetrekking, of een rechtsfeit: 'Een belastingaanslag is invorderbaar …'):
        # het onderwerp van het koppelwerkwoord, of – als de ontleding het zelfstandig naamwoord tot kern maakt ("is een
        # aanslag … invorderbaar") – die kern zelf.
        lijdend |= {t.i for t in tokens if t.deprel == "nsubj" and t.head >= 0 and _met_koppelwerkwoord(a, t.head)}
        lijdend |= {t.i for t in tokens if t.deprel == "root" and t.upos in ("NOUN", "PROPN")
                    and _met_koppelwerkwoord(a, t.i)}
    lijdend |= {t.i for t in tokens if t.deprel == "conj" and t.head in lijdend}
    if not subjecten and not any(_drager_van(a.tokens[i], objecten) for i in lijdend):
        # Een lange naamwoordelijke zin die de ontleding verkeerd ophangt (Iw 1990 art. 9 lid 5, 30 nov 2026: "is een
        # voorlopige aanslag …, invorderbaar in …" maakte 'aanslag' onderwerp van een bijzin, met het koppelwerkwoord
        # eronder): het ene zelfstandig naamwoord dat het koppelwerkwoord draagt, met wat daarmee is nevengeschikt.
        # Bij twee of meer: twijfel, dus niets.
        kern = _enige([t for t in tokens if t.upos in ("NOUN", "PROPN") and _met_koppelwerkwoord(a, t.i)])
        if kern is not None:
            lijdend = {kern.i} | {t.i for t in tokens if t.deprel == "conj" and t.head == kern.i}
    return lijdend


def _voorwerpen(drager: _El, a: LinguisticAnalysis, lijdend: set[int], objecten: list[_El]) -> list[dict[str, Any]]:
    """Per lijdend token het rechtsobject dat het draagt, elk object één keer."""
    uit = []
    gezien: set[str] = set()
    for i in sorted(lijdend):
        o = _drager_van(a.tokens[i], objecten)
        if o is not None and o.id not in gezien and _past("voorwerp", drager, o):
            gezien.add(o.id)
            uit.append(_voorstel("voorwerp", drager, o, REL_VOORWERP_ZINSDEEL, zinsdeel=a.tokens[i].deprel))
    return uit


# --- 10. kenmerk van een object ---------------------------------------------------------------------------------------

def _eigenschap(x: _El) -> bool:
    """Wat een kenmerk kan zijn: een variabele, of wat er een verbijzondert (de catalogus beslist)."""
    return any(k == VAR for k, _ in als_klassen(x.klasse, x.subtype))


def _kenmerk_van(els: list[_El], teksten: Mapping[str, str]) -> list[dict[str, Any]]:
    """`kenmerk` (`REL_KENMERK_VAN`): een eigenschap gevolgd door "van <rechtsobject>", met het object erin aan het eind
    of er direct na. "van" hoort bij wat er direct voor staat: van geneste eigenschappen die hetzelfde object noemen
    ('zes weken na de dagtekening van het aanslagbiljet' om 'de dagtekening van het aanslagbiljet') is alleen de binnenste
    het kenmerk (nameting 30 nov 2026). Per eigenschap het naaste object; twee even goede is twijfel."""
    paren: list[tuple[_El, _El]] = []
    objecten = [x for x in els if x.klasse == RO]
    for x in (e for e in els if _eigenschap(e)):
        tekst = teksten.get(x.bron_iri)
        if not tekst:
            continue
        binnen = [o for o in objecten if x.bevat(o) and o.eind == x.eind and eindigt_op_van(tekst[x.start:o.start])
                  and not any(x.bevat(y) and y.id != o.id and not y.bevat(o)
                              and is_van(tekst[y.eind:o.start]) for y in els)]
        erna = [o for o in objecten if o.bron_iri == x.bron_iri and o.start > x.eind
                and is_van(tekst[x.eind:o.start])]
        o = _enige(_grootste(binnen)) or _enige(_grootste(erna))
        if o is not None and _past("kenmerk", x, o):
            paren.append((x, o))
    return [_voorstel("kenmerk", x, o, REL_KENMERK_VAN) for x, o in paren
            if not any(o2.id == o.id and x.bevat(y) for y, o2 in paren)]


def _grootste(kandidaten: list[_El]) -> list[_El]:
    return [k for k in kandidaten if not any(o.bevat(k) for o in kandidaten)]


def _kenmerk_gezegde(els: list[_El], analyses: Mapping[str, LinguisticAnalysis | None]) -> list[dict[str, Any]]:
    """`kenmerk` (`REL_KENMERK_GEZEGDE`): een variabele die de kern is van een naamwoordelijk gezegde (een kind `cop`)
    hoort bij het onderwerp (`nsubj`) als dat een rechtsobject of rechtssubject is."""
    uit = []
    dragers = [x for x in els if x.klasse in (RO, RS)]
    for x in (e for e in els if _eigenschap(e)):
        a = analyses.get(x.bron_iri)
        if a is None or a.gedegradeerd:
            continue
        kernen = [t for t in a.tokens if x.start <= t.start and t.eind <= x.eind and t.deprel != "punct"
                  and not (t.head >= 0 and x.start <= a.tokens[t.head].start and a.tokens[t.head].eind <= x.eind)]
        if len(kernen) != 1:
            continue
        kinderen = [a.tokens[k] for k in a.kinderen(kernen[0].i)]
        if not any(k.deprel == "cop" for k in kinderen):
            continue
        onderwerp = _enige(list({d.id: d for k in kinderen if k.deprel in ("nsubj", "nsubj:pass")
                                 and (d := _drager_van(k, dragers)) is not None}.values()))
        if onderwerp is not None and _past("kenmerk", x, onderwerp):
            uit.append(_voorstel("kenmerk", x, onderwerp, REL_KENMERK_GEZEGDE))
    return uit


# --- 8. uitzondering en toepassing naar een hele bepaling (M-1-1) -----------------------------------------------------

_AFWIJKING = re.compile(r"\bin\s+afwijking\s+(?:in\s+zoverre\s+)?van\s+", re.IGNORECASE)
#: Hoeveel tekens tussen de formule en het anker mogen staan ("In afwijking van het bepaalde in artikel 9").
_TUSSEN = 40


def _doel_na(tekst: str, positie: int, verwijzingen: list[dict[str, str]]) -> str | None:
    """Het doel van de verwijzing waarvan het anker het eerst na `positie` begint (binnen `_TUSSEN` tekens)."""
    beste: tuple[int, str] | None = None
    for v in verwijzingen:
        i = tekst.find(v["anker"], positie, positie + _TUSSEN + len(v["anker"]))
        if i >= 0 and (beste is None or i < beste[0]):
            beste = (i, v["naar"])
    return beste[1] if beste else None


def _uitzondering(els: list[_El], verwijzingen: Mapping[str, list[dict[str, str]]],
                  teksten: Mapping[str, str]) -> list[dict[str, Any]]:
    uit = []
    for iri, tekst in teksten.items():
        for m in _AFWIJKING.finditer(tekst):
            doel = _doel_na(tekst, m.end(), verwijzingen.get(iri, []))
            if doel is None:
                continue
            om = [e for e in els if e.bron_iri == iri and e.klasse in (AR, RB, VW)
                  and e.start <= m.start() and m.end() <= e.eind]
            drager = _enige(_minimaal(om))
            if drager is not None and toegestaan("uitzondering_op", drager.klasse, BRON, drager.subtype, ""):
                uit.append(_voorstel_bron("uitzondering_op", drager, doel, REL_UITZONDERING_VERWIJZING,
                                          formule=m.group(0).strip()))
    return uit


def _toepassing(els: list[_El], verwijzingen: Mapping[str, list[dict[str, str]]]) -> list[dict[str, Any]]:
    """De toepassingskeuze ("vindt het eerste lid toepassing") noemt de span van de regel die toepassing vindt."""
    uit = []
    for regel in els:
        if regel.klasse != AR or regel.kandidaat is None:
            continue
        for ev in regel.kandidaat.evidence:
            if ev.code != "CALCULATION_APPLICABILITY":
                continue
            try:
                span = (json.loads(ev.detail or "{}") or {}).get("toepasselijke_regel") or {}
            except ValueError:
                continue
            if not _span(span):
                continue
            tekst = span.get("tekst", "")
            doel = next((v["naar"] for v in verwijzingen.get(regel.bron_iri, []) if v["anker"] and v["anker"] in tekst),
                        None)
            if doel and toegestaan("toepassing", regel.klasse, BRON, regel.subtype, ""):
                uit.append(_voorstel_bron("toepassing", regel, doel, REL_TOEPASSING_VERWIJZING, regel=tekst))
    return uit


#: "is (niet / overeenkomstig) van toepassing": waar de toepasselijkheid staat.
_VAN_TOEPASSING = re.compile(r"\bvan\s+(?:overeenkomstige\s+)?toepassing\b", re.IGNORECASE)
#: Een verwijzing direct na deze woorden wijst een begrip aan ("een omissie als bedoeld in lid 2"), niet de regel die geldt.
_BEDOELD = re.compile(r"\bbedoeld\s+in\s*$", re.IGNORECASE)


def _van_toepassing(els: list[_El], verwijzingen: Mapping[str, list[dict[str, str]]],
                    teksten: Mapping[str, str]) -> list[dict[str, Any]]:
    """De toepasselijkheidsregel ("<bepaling> is van (overeenkomstige) toepassing", "zijn <bepalingen> van overeenkomstige
    toepassing"): `toepassing` naar elke bepaling die vóór "van … toepassing" in de regel staat, behalve een verwijzing na "bedoeld in" (relaties.md §6–7; ronde 2
    annotatie-iteraties, BW 6:194 lid 4)."""
    uit = []
    for regel in (e for e in els if e.klasse == AR and e.kandidaat is not None
                  and any(ev.code == "APPLICABILITY_RULE" for ev in e.kandidaat.evidence)):
        tekst = teksten.get(regel.bron_iri, "")
        m = _VAN_TOEPASSING.search(tekst, regel.start, regel.eind)
        if not m:
            continue
        gezien: set[str] = set()
        for v in verwijzingen.get(regel.bron_iri, []):
            anker = v.get("anker") or ""
            i = tekst.find(anker, regel.start, m.start()) if anker else -1
            if i < 0 or _BEDOELD.search(tekst[max(regel.start, i - 30):i]) or v["naar"] in gezien:
                continue
            if toegestaan("toepassing", regel.klasse, BRON, regel.subtype, ""):
                gezien.add(v["naar"])
                uit.append(_voorstel_bron("toepassing", regel, v["naar"], REL_TOEPASSING_VERWIJZING, regel=anker))
    return uit


# --- 9. tijd uit de nesting ----------------------------------------------------------------------------------------

def _tijd(els: list[_El], genest: set[tuple[str, str]], al: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """De buitenste tijdsaanduiding in een rechtsbetrekking of rechtsfeit, en zonder zo'n drager in een afleidingsregel.
    Een tijdsaanduiding die al invoer of operand is (de datumregel, een vergelijking), krijgt geen `tijd` erbij."""
    bezet = {r["spoor"]["van_element"] for r in al if r["type"] in ("invoer", "operand")}
    tijden = [e for e in els if e.klasse == TIJD]
    uit = []
    for t in tijden:
        # Binnen een waarde ('er met inbegrip van de maand … nog maanden van het jaar overblijven') hoort een
        # tijdsaanduiding bij die waarde, niet bij de uitspraak (nameting Iw 9 lid 6, 30 nov 2026).
        if t.id in bezet or any(o.bevat(t) for o in tijden) or any(w.klasse in (VAR, PAR) and w.bevat(t) for w in els):
            continue
        ouder = (_binnenste([o for o in els if o.klasse in (RB, RF) and _in(o, t, genest)])
                 or _binnenste([o for o in els if o.klasse == AR and _in(o, t, genest)]))
        if ouder is not None and _past("tijd", ouder, t):
            uit.append(_voorstel("tijd", ouder, t, REL_TIJD_NESTING))
    return uit


# --- 12. de enige passende kandidaat ---------------------------------------------------------------------------------

#: Per verwacht verband (type, richting vanuit de markering) waar "binnen de formulering" een vaste betekenis heeft.
ENIGE_KANDIDAAT = frozenset({("voorwerp", "uit"), ("voorwaarde", "in"), ("invoer", "in")})


def _zonder_genest(drager: _El, kandidaten: list[_El], els: list[_El]) -> list[_El]:
    """De kandidaten die niet in een voorwaarde of afleidingsregel binnen `drager` liggen: die horen daarbij."""
    binnen = [x for x in els if drager.bevat(x) and x.klasse in (VW, AR)]
    return [k for k in kandidaten if not any(b.bevat(k) or b.id == k.id for b in binnen)]


#: Een rechtsobject direct na een voorzetsel staat in een voorzetselgroep ("bij de aanslag"): geen voorwerp.
_VOORZETSEL = re.compile(r"\b(?:bij|in|op|aan|van|voor|met|door|over|uit|tot|naar|onder|tegen|om|na|binnen|zonder|"
                         r"wegens|ingevolge|krachtens|volgens)\s*$", re.IGNORECASE)


def _kandidaten(e: _El, type_: str, els: list[_El], bezet: set[str], tekst: str) -> list[_El]:
    """De markeringen die het verband `type_` van `e` kunnen dragen, volgens de catalogus en de plek."""
    if type_ == "voorwerp":
        objecten = [x for x in els if e.bevat(x) and _past("voorwerp", e, x)
                    and not (tekst and _VOORZETSEL.search(tekst[max(0, x.start - 20):x.start]))]
        return _zonder_genest(e, objecten, els)
    if type_ == "voorwaarde":
        # Alleen als de bepaling precies één centrale formulering heeft en die de voorwaarde omvat: bij meer kiest de
        # zinsontleding (regel 4), en die zegt hier niets.
        centraal = [x for x in els if x.bron_iri == e.bron_iri and x.klasse in (RB, RF, AR)]
        return [d for d in centraal if len(centraal) == 1 and d.bevat(e) and _past("voorwaarde", d, e)]
    if type_ == "invoer" and e.klasse == VW:        # bij een afleidingsregel is de enige waarde vaak haar uitvoer
        waarden = [x for x in els if e.bevat(x) and x.klasse in WAARDEN and x.id not in bezet and _past("invoer", x, e)]
        binnen = [x for x in els if e.bevat(x) and x.klasse in (VW, AR)]
        return [w for w in waarden if not any(b.bevat(w) for b in binnen)
                and not any(o.bevat(w) for o in waarden)]   # de buitenste waarde, niet wat erin ligt
    return []


def _enige_kandidaat(els: list[_El], al: list[dict[str, Any]], teksten: Mapping[str, str]) -> list[dict[str, Any]]:
    """`REL_ENIGE_KANDIDAAT`: per markering de verbanden uit `VERWACHT` die altijd gelden, in `ENIGE_KANDIDAAT` staan en
    nog niet gelegd zijn; precies één kandidaat legt het verband, anders niets."""
    gelegd = {(r["spoor"]["van_element"], r["spoor"]["naar_element"], r["type"]) for r in al}
    per_kant = {(r["spoor"]["van_element"] if k == "uit" else r["spoor"]["naar_element"], r["type"], k)
                for r in al for k in ("uit", "in")}
    # Wat al een rol in een regel of vergelijking heeft (invoer, uitvoer, operand, waarde), is geen nieuwe invoer.
    bezet = {r["spoor"]["van_element"] for r in al if r["type"] in ("invoer", "operand", "waarde")} \
        | {r["spoor"]["naar_element"] for r in al if r["type"] == "uitvoer"}
    uit = []
    for e in els:
        if any(x.id != e.id and (x.bron_iri, x.start, x.eind) == (e.bron_iri, e.start, e.eind) for x in els):
            continue                                 # dezelfde span met een tweede klasse: twijfel over wat zij is
        for v in VERWACHT.get(e.klasse, []):
            if not v["altijd"] or (v["subtypen"] and (e.subtype or "") not in v["subtypen"]):
                continue
            for type_ in v["typen"]:
                if (type_, v["richting"]) not in ENIGE_KANDIDAAT:
                    continue
                if any((e.id, t, v["richting"]) in per_kant for t in v["typen"]):
                    break                            # het verband ligt er al (met een van de typen van de rol)
                k = _enige(_kandidaten(e, type_, els, bezet, teksten.get(e.bron_iri, "")))
                if k is None:
                    break
                van, naar = (e, k) if v["richting"] == "uit" else (k, e)
                if (van.id, naar.id, type_) not in gelegd:
                    volgorde = 1 if type_ == "invoer" else None
                    uit.append(_voorstel(type_, van, naar, REL_ENIGE_KANDIDAAT, volgorde, rol=v["rol"]))
                break
    return uit


# --- 14. het object van een subject ---------------------------------------------------------------------------------

_VAN = re.compile(r"\s+van\s+$", re.IGNORECASE)
# Lineair: de witruimte vóór de komma hoort alleen bij de komma, dus twee witruimtereeksen lopen nooit in elkaar over.
_NEVEN = re.compile(r"(?:\s*,)?\s+(?:of|en)\s+$", re.IGNORECASE)


def _object_van_subject(els: list[_El], teksten: Mapping[str, str]) -> list[dict[str, Any]]:
    """`REL_OBJECT_VAN_SUBJECT`: zie regel 14 in de moduledocstring."""
    uit = []
    for s in (e for e in els if e.klasse == RS):
        tekst = teksten.get(s.bron_iri, "")
        objecten = sorted((o for o in els if o.klasse == RO and o.bron_iri == s.bron_iri and o.start >= s.eind),
                          key=lambda o: (o.start, -o.eind))
        vorige, patroon = s, _VAN
        for o in objecten:
            if not tekst or o.start < vorige.eind or not patroon.fullmatch(" " + tekst[vorige.eind:o.start]):
                if o.start >= vorige.eind:
                    break
                continue
            if _past("betrokken_object", s, o):
                uit.append(_voorstel("betrokken_object", s, o, REL_OBJECT_VAN_SUBJECT))
            vorige, patroon = o, _NEVEN
    return uit


# --- 13. kenmerk via de drager ------------------------------------------------------------------------------------

def _kenmerk_drager(els: list[_El], al: list[dict[str, Any]],
                    analyses: Mapping[str, LinguisticAnalysis | None]) -> list[dict[str, Any]]:
    """`REL_KENMERK_DRAGER`: zie regel 13 in de moduledocstring."""
    per_id = {e.id: e for e in els}
    met_kenmerk = {r["spoor"]["van_element"] for r in al if r["type"] == "kenmerk"}
    met_relatie = {r["spoor"][k] for r in al for k in ("van_element", "naar_element")}
    uitvoer_van = {r["spoor"]["naar_element"]: r["spoor"]["van_element"] for r in al if r["type"] == "uitvoer"}
    voorwerpen: dict[str, list[dict[str, Any]]] = {}
    for r in al:
        if r["type"] == "voorwerp":
            voorwerpen.setdefault(r["spoor"]["van_element"], []).append(r)
    uit = []
    for x in els:
        if x.klasse != VAR or (x.subtype or "variabele") != "variabele" or x.id in met_kenmerk:
            continue
        drager = _binnenste([d for d in els if d.klasse in (RB, RF) and d.bevat(x)])
        if drager is None or any(v.klasse == VW and drager.bevat(v) and (v.bevat(x) or v.id == x.id) for v in els):
            continue
        regel = per_id.get(uitvoer_van.get(x.id, ""))
        if regel is not None:
            if not drager.bevat(regel):
                continue
        else:
            # Een eigenschap zonder relatie: alleen een bijvoeglijk woord ('invorderbaar'), geen naamwoordgroep
            # ('een dagtekening' hoort bij het aanslagbiljet, niet bij het voorwerp van de zin).
            a = analyses.get(x.bron_iri)
            kern = [tk for tk in (a.tokens if a and not a.gedegradeerd else []) if x.start <= tk.start and tk.eind <= x.eind]
            if x.id in met_relatie or len(kern) != 1 or kern[0].upos != "ADJ" \
                    or any(o.klasse == AR and o.bevat(x) for o in els):
                continue
        rs = voorwerpen.get(drager.id, [])
        doelen = [per_id[r["spoor"]["naar_element"]] for r in rs if r["spoor"]["naar_element"] in per_id]
        nevengeschikt = len(rs) > 1 and sum((r["spoor"].get("detail") or {}).get("zinsdeel") == "conj" for r in rs) == len(rs) - 1
        if len(doelen) == 1 or (doelen and nevengeschikt):
            uit += [_voorstel("kenmerk", x, o, REL_KENMERK_DRAGER, drager=drager.id) for o in doelen if _past("kenmerk", x, o)]
    return uit


def stel_voor(voorstellen: list[dict[str, Any]], fusie: Fusie,
              analyses: Mapping[str, LinguisticAnalysis | None] | None = None, *,
              verwijzingen: Mapping[str, list[dict[str, str]]] | None = None,
              teksten: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    """De relatievoorstellen tussen `voorstellen` (de uitkomst van `keten.analyseer`), ontdubbeld en geordend.
    `verwijzingen` (per bronnode `{anker, naar}`, uit de graaf) en `teksten` (per bronnode de tekst) zijn nodig voor de
    relaties naar een hele bepaling; zonder komen die niet."""
    els = _elementen(voorstellen, fusie)
    genest = _genest(fusie)
    kenmerk_van = _kenmerk_van(els, {**{i: a.tekst for i, a in (analyses or {}).items() if a is not None},
                                     **(teksten or {})})
    functie = _functie(els, frozenset(r["spoor"]["naar_element"] for r in kenmerk_van))
    uitvoer = frozenset((r["spoor"]["van_element"], r["spoor"]["naar_element"]) for r in functie
                        if r["type"] == "uitvoer")
    operatoren = _operator(els, genest, uitvoer)
    alle = [*functie, *_waarde(els, genest), *operatoren, *_invoer_uit_operanden(els, functie, operatoren, uitvoer),
            *_voorwaarde(els, analyses or {}), *_rollen(els, analyses or {}), *kenmerk_van,
            *_voorwaarde_antecedent(els, {**{i: a.tekst for i, a in (analyses or {}).items() if a is not None},
                                          **(teksten or {})}),
            *_kenmerk_gezegde(els, analyses or {})]
    if verwijzingen and teksten:
        alle += [*_uitzondering(els, verwijzingen, teksten), *_toepassing(els, verwijzingen),
                 *_van_toepassing(els, verwijzingen, teksten)]
    alle += _tijd(els, genest, alle)
    alle += _enige_kandidaat(els, alle, {**{i: a.tekst for i, a in (analyses or {}).items() if a is not None},
                                         **(teksten or {})})
    alle += _object_van_subject(els, {**{i: a.tekst for i, a in (analyses or {}).items() if a is not None},
                                      **(teksten or {})})
    alle += _kenmerk_drager(els, alle, analyses or {})
    uniek: dict[tuple, dict[str, Any]] = {}
    for r in alle:
        sleutel = (r["spoor"]["van_element"], r["spoor"]["naar_element"], r["type"], r["volgorde"])
        uniek.setdefault(sleutel, r)
    return [uniek[k] for k in sorted(uniek, key=lambda k: (k[2], k[0], k[1], k[3] or 0))]


def telling(relaties: list[dict[str, Any]]) -> dict[str, Any]:
    """Voor de meting: hoeveel voorstellen per regel."""
    per_regel: dict[str, int] = {}
    for r in relaties:
        per_regel[r["spoor"]["regel"]] = per_regel.get(r["spoor"]["regel"], 0) + 1
    return {"versie": VERSIE, "voorgesteld": len(relaties), "per_regel": dict(sorted(per_regel.items()))}
