"""Het annotatieoverzicht van één werkgebied (plan annotaties-en-begrippen-scheiden, A1).

Wat bij een werkgebied hoort, rekent deze module uit de bronboom, zoals de werkvoorraad: `werkgebied_store.omvat` is
niet genoeg, want een selectie op een structuurdeel draagt de artikelen niet in haar pad. Daarom:

- de eenheden komen uit `werkgebied_werkvoorraad.eenheden`, met de contextbronnen erbij (keuze 4 van het plan);
- een laag hoort bij het werkgebied als haar bronnode in of boven een eenheid ligt (een laag op het artikel hoort bij de
  eenheden van zijn leden);
- een laag draagt de naam van het werkgebied (`werkgebied`) en de rol van haar eenheid (`rol`: `analyseren` of
  `context`);
- de eenheden gaan mee met hun stand, zodat het overzicht ook laat zien wat nog niet geannoteerd is. Een contextbron
  die niet geannoteerd is, staat er niet: die hoef je niet te annoteren;
- een onbereikbare regeling maakt het antwoord `volledig: false` met een open punt; nooit stil een kortere lijst;
- `lagen` is één bladzijde (`limit`, `offset`), `totaal` het aantal lagen van het werkgebied: wie minder kreeg dan
  `totaal`, haalt de volgende bladzijde (`lijstWerkgebiedLagen`). De eenheden komen altijd helemaal mee.
"""
from __future__ import annotations

from . import annotatie_v2_store as store
from .werkgebied_inventaris import Resolver
from .werkgebied_werkvoorraad import eenheden, met_deelvraagrol

ALLE = 10 ** 9


async def overzicht(werkgebied: dict, resolve: Resolver, actor: str | None, bwb_id: str,
                    limit: int, offset: int) -> dict:
    selecties = met_deelvraagrol(werkgebied["bronnen"], werkgebied["deelvragen"])
    e = await eenheden(selecties, resolve, met_context=True)
    lagen = await store.overzicht(actor, bwb_id, ALLE, 0)

    per_laag: dict[str, list[dict]] = {}
    for eenheid in e["eenheden"]:
        for iri in eenheid["_bereik"] | eenheid["_boven"]:
            per_laag.setdefault(iri, []).append(eenheid)

    binnen = []
    gevonden: dict[str, list[str]] = {}
    for laag in lagen:
        bij = per_laag.get(laag["laag_sleutel"])
        if not bij:
            continue
        rol = "analyseren" if any(x["rol"] == "analyseren" for x in bij) else "context"
        binnen.append({**laag, "werkgebied": werkgebied["naam"], "rol": rol})
        for x in bij:
            gevonden.setdefault(x["bron_iri"], []).append(laag["laag_sleutel"])

    lijst = [{**{k: v for k, v in x.items() if not k.startswith("_")}, "lagen": gevonden.get(x["bron_iri"], [])}
             for x in e["eenheden"]
             if (not bwb_id or x["bwb_id"] == bwb_id)
             and (x["rol"] == "analyseren" or x["bron_iri"] in gevonden)]
    return {"werkgebied_id": werkgebied["id"], "naam": werkgebied["naam"],
            "lagen": binnen[offset:offset + limit], "totaal": len(binnen), "eenheden": lijst,
            "volledig": not e["open_punten"], "open_punten": e["open_punten"]}
