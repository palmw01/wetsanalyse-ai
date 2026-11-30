"""Beslissingen over kandidaten: welke kunnen zonder taalmodel, en de vorm van élke beslissing.

Opdracht §4: *kan het deterministisch, doe het zonder LLM.* Een kandidaat wordt hier zonder
modelaanroep voorgesteld als hij precies één mogelijke klasse heeft en al zijn bewijs uit een
hoog-deterministische regel komt (datum, termijn, definitieonderdeel, delegatieformule, rekenkundige
of vergelijkende operator, gebiedsnaam). Dat is een **voorstel**, geen vaststelling: de jurist
beoordeelt het zoals elk ander, en `deterministisch_accepteren=false` zet het uit.

Alles wat meer dan één klasse toelaat, of een signaal uit de parse of een lexicon draagt, gaat naar
de classifier. Een grammaticaal signaal is geen classificatie (ADR-001 §4).
"""
from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .bewijssterkte import generiek_bewijs, klasse_van_bewijs
from .kandidaten import GEEN_ANNOTATIE, Candidate, CandidateStatus
from .subtype import DUURCODES, VERBIJZONDERT_PARAMETER, VERBIJZONDERT_VARIABELE, codes_van

# De reden van een modelafwijzing; ook de herbeoordeling van centrale normen herkent haar hieraan.
GEEN_ANNOTATIE_REDEN = "geen annotatie"

# Bewijscodes die op zichzelf één klasse dragen: afgeleid uit de regeldefinities (bewijssterkte.py).
STERK_BEWIJS = frozenset(klasse_van_bewijs())
KLASSE_VAN_STERK = klasse_van_bewijs()
STERK_BOVEN_GENERIEK = "STERK_BOVEN_GENERIEK"
# Bewijs dat niets over de klasse zegt maar over wat er al mee gebeurde.
# Ook het kenmerk van een rekenvoorbeeld (`voorbeeld.py`): het zegt waar de kandidaat staat, niet welke klasse hij heeft.
# En de hoofdzin van een regel (`hoofdzin.py`): het zegt waar de kandidaat staat.
_ADMINISTRATIEF = frozenset({"PRIORITY_APPLIED", "IN_VOORBEELD", "VOORBEELD_GEEN_NORM", "HOOFDZIN_VAN_REGEL"})
# De codes waarmee een stap vóór het besluit een kandidaat afwees; de regel ervan is de reden.
_AFGEWEZEN_DOOR = frozenset({"PRIORITY_APPLIED", "VOORBEELD_WAARDE", "VOORBEELD_GEEN_NORM", "HOOFDZIN_VAN_REGEL"})


class Beslissing(BaseModel):
    """Eén beslissing over één kandidaat, met wie of wat hem nam en op grond waarvan."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kandidaat_id: str
    label: str
    status: CandidateStatus
    klasse: str = ""                      # leeg bij REJECTED/UNCERTAIN
    optie: str = ""                       # gekozen spanoptie-id, leeg = de kandidaatspan
    # `terugval`: het model koos niets bruikbaars en de review besliste niet; de resolver zette de
    # eerste mogelijke klasse voorlopig neer. Geen keuze van het model, dus ook niet zo genoemd.
    door: Literal["regel", "model", "specificiteit", "terugval"]
    reden: str = ""                       # waarom deze uitkomst; bij UNCERTAIN een code


def deterministisch(k: Candidate) -> Beslissing | None:
    """Een beslissing zonder model, of None als de kandidaat naar de classifier moet."""
    if k.status is CandidateStatus.REJECTED:
        regel = next((e.regel for e in reversed(k.evidence) if e.code in _AFGEWEZEN_DOOR), "")
        return Beslissing(kandidaat_id=k.id, label=k.label, status=CandidateStatus.REJECTED,
                          door="specificiteit", reden=regel)
    codes = {e.code for e in k.evidence} - _ADMINISTRATIEF
    if len(k.possible_classes) == 1 and codes and codes <= STERK_BEWIJS:
        return Beslissing(kandidaat_id=k.id, label=k.label, status=CandidateStatus.ACCEPTED,
                          klasse=k.possible_classes[0], door="regel", reden=",".join(sorted(codes)))
    # Audit D05: een generiek grammaticaal signaal (onderwerp, object, opsomming) mag sterk
    # patroonbewijs niet blokkeren. Alle sterke codes wijzen één klasse aan en er is geen ander
    # zwak bewijs; de overige klassen blijven als alternatief in het voorstel zichtbaar.
    sterk = codes & STERK_BEWIJS
    klassen = {KLASSE_VAN_STERK[c] for c in sterk}
    if (sterk and len(klassen) == 1 and (klasse := klassen.pop()) in k.possible_classes
            and codes - sterk and codes - sterk <= generiek_bewijs()):
        return Beslissing(kandidaat_id=k.id, label=k.label, status=CandidateStatus.ACCEPTED, klasse=klasse,
                          door="regel", reden=f"{STERK_BOVEN_GENERIEK}:{','.join(sorted(sterk))}"
                          f"|{','.join(sorted(codes - sterk))}")
    return None


def uit_modelkeuze(k: Candidate, keuze: str, optie: str) -> Beslissing:
    if keuze == GEEN_ANNOTATIE:
        return Beslissing(kandidaat_id=k.id, label=k.label, status=CandidateStatus.REJECTED,
                          door="model", reden=GEEN_ANNOTATIE_REDEN)
    return Beslissing(kandidaat_id=k.id, label=k.label, status=CandidateStatus.ACCEPTED,
                      klasse=keuze, optie=optie, door="model")


def onzeker(k: Candidate, reden: str) -> Beslissing:
    return Beslissing(kandidaat_id=k.id, label=k.label, status=CandidateStatus.UNCERTAIN,
                      door="model", reden=reden)


def kernouder(e) -> str:
    """De langere kandidaat waarvan dit TEMPORAL_KERNEL-bewijs de kern registreert."""
    return json.loads(e.detail)["ouder"]


#: Waarom een geregistreerde tijdkern toch blijft staan (skill, markeren-fragmentgrenzen *Overlap en alternatieven*;
#: besluit van de eigenaar 29 nov 2026). Binnen een afleidingsregel is de duur een vaste waarde van de regel (H2:71):
#: invoer en operand van de operator 'na'/'voor'/'later'. Staat er een geaccepteerde operator tussen de duur en het
#: startmoment, dan is de duur diens operand: zonder de kern mist de bewerking haar operand.
KERN_IN_AFLEIDINGSREGEL = "DUUR_IN_AFLEIDINGSREGEL"
KERN_ALS_OPERAND = "DUUR_ALS_OPERAND"


def _grens(k, optie: str) -> tuple[int, int]:
    if not optie:
        return k.span.start, k.span.eind
    from .classificatie import optie_ids              # pas hier: classificatie hoort niet bij elke import van besluit
    return optie_ids(k)[optie]


def _waarom_kern_blijft(kort, lang, geaccepteerd: list[tuple[str, str, int, int]]) -> str:
    """De reden om de kern `kort` van termijn `lang` te bewaren, of "" (dan is hij een dubbele tijdgrens).

    Alleen een duur ('zes weken', 'een maand'): de kern van een periode met een rangtelwoord ('de eerste maand van het
    jaar', Iw 9 lid 7) is geen vaste waarde van de regel (hermeting 30 nov 2026).
    `geaccepteerd`: (klasse, bron_iri, start, eind) van elke geaccepteerde beslissing met een voorstel."""
    if not set(codes_van(kort.evidence)) & DUURCODES:
        return ""
    bron = lang.span.bron_iri
    if any(klasse == "Afleidingsregel" and iri == bron and s <= lang.span.start and lang.span.eind <= e
           for klasse, iri, s, e in geaccepteerd):
        return KERN_IN_AFLEIDINGSREGEL
    if any(klasse == "Operator" and iri == bron and kort.span.eind <= s and e <= lang.span.eind
           for klasse, iri, s, e in geaccepteerd):
        return KERN_ALS_OPERAND
    return ""


def ontdubbel_tijd(voorstellen, beslissingen, kandidaten):
    """Alleen expliciete kernalternatieven van dezelfde geaccepteerde T-functie ontdubbelen.

    Een kern met een eigen functie – de duur in een afleidingsregel, of de operand van een operator in de termijn –
    blijft staan (`_waarom_kern_blijft`), met de reden in zijn spoor (`trace.tijdkern`). Valt de termijn binnen een
    afleidingsregel, dan is zij het afgeleide tijdstip: dat verschilt per geval, dus *verbijzondert variabele*."""
    bs = {b.kandidaat_id: b for b in beslissingen}
    vs = {}
    for v in voorstellen:
        kid = v["trace"]["kandidaat"]["id"]
        if kid in vs:
            raise ValueError(f"meer dan één voorstel voor kandidaat {kid}; ontdubbelen zou er een verliezen")
        vs[kid] = v

    def t_geaccepteerd(kid):
        b = bs.get(kid)
        return bool(b and b.status is CandidateStatus.ACCEPTED and b.klasse == "Tijdsaanduiding" and not b.optie)

    geaccepteerd = [(b.klasse, kandidaten[b.kandidaat_id].span.bron_iri, *_grens(kandidaten[b.kandidaat_id], b.optie))
                    for b in beslissingen if b.status is CandidateStatus.ACCEPTED and b.kandidaat_id in vs
                    and b.kandidaat_id in kandidaten]
    vervangen = {}
    for kort in kandidaten.values():
        if not t_geaccepteerd(kort.id):
            continue
        ouders = [kandidaten[o] for o in (kernouder(e) for e in kort.evidence if e.code == "TEMPORAL_KERNEL")
                  if o in kandidaten and o in vs and t_geaccepteerd(o)]
        if ouders:
            lang = max(ouders, key=lambda k: (k.span.eind - k.span.start, k.id))
            if reden := _waarom_kern_blijft(kort, lang, geaccepteerd):
                vs[kort.id]["trace"]["tijdkern"] = {"ouder": lang.id, "bewaard": reden}
                if reden == KERN_IN_AFLEIDINGSREGEL and vs[lang.id].get("jas_subtype") == VERBIJZONDERT_PARAMETER:
                    vs[lang.id]["jas_subtype"] = VERBIJZONDERT_VARIABELE
                continue
            vervangen[kort.id] = lang.id
    for kid in vervangen:
        gezien = {kid}
        while vervangen[kid] in vervangen:
            if vervangen[kid] in gezien:
                raise ValueError(f"cyclische tijdkern bij {kid}")
            gezien.add(vervangen[kid])
            vervangen[kid] = vervangen[vervangen[kid]]
    uit = [b.model_copy(update={"status": CandidateStatus.REJECTED, "klasse": "",
                                "reden": "DUBBELE_TIJD_FUNCTIE:" + vervangen[b.kandidaat_id]})
           if b.kandidaat_id in vervangen else b for b in beslissingen]
    return [v for kid, v in vs.items() if kid not in vervangen], uit, vervangen


#: Waarom een tijds- of plaatsaanduiding *verbijzondert variabele* kreeg: ze is een eigenschap van een rechtsobject.
MOMENT_VAN_OBJECT = "MOMENT_VAN_OBJECT"


def is_van(tussen: str) -> bool:
    """Staat er tussen twee markeringen alleen het woord "van", met witruimte eromheen? Een stringcheck, geen regex."""
    return len(tussen) > 4 and tussen[0].isspace() and tussen[-1].isspace() and tussen.strip().lower() == "van"


def eindigt_op_van(tekst: str) -> bool:
    """Eindigt `tekst` op witruimte, "van" en witruimte ('de dagtekening van ')? Een stringcheck, geen regex."""
    kern = tekst.rstrip()
    return (len(kern) < len(tekst) and len(kern) > 3 and kern[-3:].lower() == "van" and kern[-4].isspace())


def moment_van_object(voorstellen: list[dict], teksten: dict[str, str]) -> list[dict]:
    """Een tijds- of plaatsaanduiding zonder subtype met "van <rechtsobject>" erachter of aan haar eind ('de dagtekening
    van het aanslagbiljet') is een eigenschap van dat object: zij verschilt per object en verbijzondert dus een variabele
    (M01 h.4 §12; skill voorbeelden E05). Het object moet zelf als rechtsobject zijn voorgesteld; anders blijft het
    subtype leeg (`subtype.py`: zonder context zegt een moment het niet). Wijzigt de voorstellen ter plekke."""
    def anker(v):
        a = (v.get("ankers") or [None])[0]
        return (a["bron_iri"], a["start"], a["eind"]) if a and len(v["ankers"]) == 1 else None
    alle = [x for v in voorstellen if (x := anker(v))]
    objecten = [x for v in voorstellen if v.get("klasse") == "Rechtsobject" and (x := anker(v))]
    for v in voorstellen:
        if v.get("klasse") not in ("Tijdsaanduiding", "Plaatsaanduiding") or v.get("jas_subtype") or not (x := anker(v)):
            continue
        tekst = teksten.get(x[0]) or ""
        iri, s, e = x
        # "van" hoort bij wat er direct voor staat; is dat een eigen markering binnen dit moment, dan niet bij dit moment.
        binnen = any(i == iri and s < os_ and oe == e and eindigt_op_van(tekst[s:os_])
                     and not any(j == iri and s <= ys and (ys, ye) != (s, e)
                                 and (ye < os_ and is_van(tekst[ye:os_])
                                      or ys < os_ and ye == oe and eindigt_op_van(tekst[ys:os_]))
                                 for j, ys, ye in alle if (j, ys, ye) != (i, os_, oe))
                     for i, os_, oe in objecten)
        erna = any(i == iri and os_ > e and is_van(tekst[e:os_]) for i, os_, oe in objecten)
        if tekst and (binnen or erna):
            v["jas_subtype"] = VERBIJZONDERT_VARIABELE
            v.setdefault("trace", {})["subtype"] = {"reden": MOMENT_VAN_OBJECT}
    return voorstellen
