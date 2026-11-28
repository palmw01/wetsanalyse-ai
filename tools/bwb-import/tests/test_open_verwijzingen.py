"""Verwijzingen die geen doel vonden in de 22 regelingen van acceptatie (28 nov 2026): 187 open, en drie oorzaken.

1. Een divisie van de Leidraad zonder jci heeft een `id:`-sleutel, terwijl de tekst haar "artikel 25.1.4" noemt (156).
2. Een opsomming van structuurdelen: "afdeling 2 of 3 van titel 18 van Boek 1" tagt de leden apart, en alleen het
   laatste anker noemt de titel (BW4 → BW1); in "hoofdstuk V, afdelingen 2 en 4, van de AWR" juist het eerste (4).
3. De tekstuele detector las een artikel van een andere regeling als een artikel van de eigen: "van die richtlijn",
   "van richtlijn (EU) 2017/1132", "sub g) van het Verdrag", "artikel 6A van de Wet loonbelasting BES" (zie
   `test_references.py`).
"""

from __future__ import annotations

from bronmodel.bwb.models import Divisie, Verwijzing, VerwijzingSoort, Wet

from app.collect import (
    Batch,
    _opsommingscontext,
    collect,
    koppel_structuurverwijzingen,
    structuurindex,
)

LEIDRAAD = "BWBR0024096"
BW1 = "BWBR0002656"
BW4 = "BWBR0002761"
AWR = "BWBR0002320"


def _afdelingen(*sleutels: str) -> Batch:
    batch = Batch()
    for sleutel in sleutels:
        segmenten = dict(s.split("=") for s in sleutel.split("#")[1:])
        batch.nodes.setdefault("Afdeling", []).append(
            {"id": sleutel, "ref_key": sleutel, "nummer": segmenten["afdeling"], "soort": "afdeling"}
        )
    return batch


def _ext(bwb: str, afdeling: str, tekst: str) -> Verwijzing:
    return Verwijzing(
        soort=VerwijzingSoort.EXTERN, tekst=tekst, doel_bwb_id=bwb, doc=f"jci1.3:c:{bwb}&afdeling={afdeling}"
    )


def _rij(naar: str, anker: str, context: str | None) -> dict:
    return {"from": f"{BW4}#artikel=40", "to": naar, "doel_soort": "afdeling", "anker_tekst": anker,
            "anker_context": context}


# --------------------------------------------------------------------------------------------- opsommingen


def test_de_titel_achter_de_opsomming_geldt_ook_voor_het_eerste_lid() -> None:
    """BW4 art. 40: "afdeling 2 of 3 van titel 18 van Boek 1"; Boek 1 heeft vele afdelingen 2."""
    tekst = "Indien ten aanzien van de erflater afdeling 2 of 3 van titel 18 van Boek 1 is toegepast, lopen de termijnen"
    refs = [_ext(BW1, "2", "afdeling 2"), _ext(BW1, "3", "3 van titel 18 van Boek 1")]
    context = _opsommingscontext(refs, tekst)
    assert context == {0: "3 van titel 18 van Boek 1", 1: "afdeling 2"}

    doel = _afdelingen(f"{BW1}#titeldeel=18#afdeling=2", f"{BW1}#titeldeel=17#afdeling=2",
                       f"{BW1}#titeldeel=18#afdeling=3", f"{BW1}#titeldeel=9#afdeling=3")
    bron = Batch(verwijzingen=[_rij(f"{BW1}#afdeling=2", "afdeling 2", context[0]),
                               _rij(f"{BW1}#afdeling=3", "3 van titel 18 van Boek 1", context[1])])
    assert koppel_structuurverwijzingen(bron, structuurindex([doel, bron])) == 2
    assert [r["to"] for r in bron.verwijzingen] == [f"{BW1}#titeldeel=18#afdeling=2", f"{BW1}#titeldeel=18#afdeling=3"]


def test_het_hoofdstuk_voor_de_opsomming_geldt_ook_voor_het_laatste_lid() -> None:
    """Mijnbouwwet art. 142 lid 2: "hoofdstuk V, afdelingen 2 en 4, van de Algemene wet inzake rijksbelastingen"."""
    tekst = "is hoofdstuk V, afdelingen 2 en 4, van de Algemene wet inzake rijksbelastingen van overeenkomstige toepassing."
    refs = [_ext(AWR, "2", "hoofdstuk V, afdelingen 2"), _ext(AWR, "4", "4, van de Algemene wet inzake rijksbelastingen")]
    context = _opsommingscontext(refs, tekst)
    doel = _afdelingen(f"{AWR}#hoofdstuk=V#afdeling=4", f"{AWR}#hoofdstuk=VIII#afdeling=4")
    bron = Batch(verwijzingen=[_rij(f"{AWR}#afdeling=4", refs[1].tekst, context[1])])
    assert koppel_structuurverwijzingen(bron, structuurindex([doel, bron])) == 1
    assert bron.verwijzingen[0]["to"] == f"{AWR}#hoofdstuk=V#afdeling=4"


def test_het_eigen_nummer_van_een_ander_lid_telt_niet() -> None:
    """De context levert de hogere segmenten, niet "afdeling 3": anders past afdeling 2 nergens meer."""
    doel = _afdelingen(f"{BW1}#titeldeel=18#afdeling=2", f"{BW1}#titeldeel=17#afdeling=2")
    bron = Batch(verwijzingen=[_rij(f"{BW1}#afdeling=2", "afdeling 2", "afdeling 3 van titel 18")])
    assert koppel_structuurverwijzingen(bron, structuurindex([doel, bron])) == 1
    assert bron.verwijzingen[0]["to"] == f"{BW1}#titeldeel=18#afdeling=2"


def test_geen_opsomming_zonder_scheidingsteken_of_met_een_andere_regeling() -> None:
    tekst = "afdeling 2 is van toepassing; voor afdeling 3 van titel 18 van Boek 1 geldt"
    refs = [_ext(BW1, "2", "afdeling 2"), _ext(BW1, "3", "afdeling 3 van titel 18 van Boek 1")]
    assert _opsommingscontext(refs, tekst) == {}
    # Twee regelingen in één zin vormen samen geen opsomming.
    tekst = "afdeling 2 of afdeling 3 van titel 18 van Boek 1"
    refs = [_ext(BW4, "2", "afdeling 2"), _ext(BW1, "3", "afdeling 3 van titel 18 van Boek 1")]
    assert _opsommingscontext(refs, tekst) == {}


def test_zonder_eenduidige_context_blijft_de_verwijzing_open() -> None:
    doel = _afdelingen(f"{BW1}#titeldeel=18#afdeling=2", f"{BW1}#titeldeel=17#afdeling=2")
    bron = Batch(verwijzingen=[_rij(f"{BW1}#afdeling=2", "afdeling 2", None)])
    assert koppel_structuurverwijzingen(bron, structuurindex([doel, bron])) == 0
    assert bron.verwijzingen[0]["to"] == f"{BW1}#afdeling=2"


# --------------------------------------------------------------------------------------- divisies zonder jci


def _divisie(nummer: str, jci: str | None = None, **kw) -> Divisie:
    return Divisie(id=f"{LEIDRAAD}/Circulaire.divisie{nummer}", nummer=nummer, label=nummer, titel="", tekst="",
                   jci=jci, **kw)


def _leidraad(*divisies: Divisie, bijlagen=()) -> Wet:
    return Wet(bwb_id=LEIDRAAD, citeertitel="Leidraad", opschrift="", soort="circulaire", divisies=list(divisies),
               bijlagen=list(bijlagen))


def _naar(nummer: str) -> dict:
    return {"from": f"{LEIDRAAD}#artikel=1", "to": f"{LEIDRAAD}#artikel={nummer}", "doel_soort": "artikel"}


def test_een_divisie_zonder_jci_is_bereikbaar_onder_haar_nummer() -> None:
    """"artikel 25.1.4" in de Leidraad: de divisie heeft geen jci en dus een `id:`-sleutel."""
    zonder = _divisie("25.1.4")
    met = _divisie("25b.1", jci=f"jci1.3:c:{LEIDRAAD}&artikel=25b&artikel=25b.1")
    batch, _ = collect(_leidraad(zonder, met))
    bron = Batch(verwijzingen=[_naar("25.1.4"), _naar("25b.1"), _naar("99")])
    assert koppel_structuurverwijzingen(bron, structuurindex([batch, bron])) == 1
    assert [r["to"] for r in bron.verwijzingen] == [
        f"{LEIDRAAD}#id={LEIDRAAD}/Circulaire.divisie25.1.4", f"{LEIDRAAD}#artikel=25b.1", f"{LEIDRAAD}#artikel=99"
    ]


def test_een_dubbel_nummer_wijst_niets_aan() -> None:
    batch, _ = collect(_leidraad(_divisie("7.8"), Divisie(id="ander", nummer="7.8", label="", titel="", tekst="")))
    bron = Batch(verwijzingen=[_naar("7.8")])
    assert koppel_structuurverwijzingen(bron, structuurindex([batch, bron])) == 0
    assert bron.verwijzingen[0]["to"] == f"{LEIDRAAD}#artikel=7.8"


def test_een_getagde_verwijzing_met_kleine_letter_ontdubbelt_de_tekst() -> None:
    """BW7 art. 666: de jci schrijft `3a:2`, de tekst "artikel 3A:2 … van de Wet op het financieel toezicht"."""
    wft = "BWBR0020368"
    tekst = "een entiteit als bedoeld in artikel 3A:2 of artikel 3A:78 van de Wet op het financieel toezicht"
    divisie = _divisie("1")
    divisie.tekst = tekst
    divisie.verwijzingen = [
        Verwijzing(soort=VerwijzingSoort.EXTERN, tekst="artikel 3A:2", doel_bwb_id=wft,
                   doc=f"jci1.3:c:{wft}&artikel=3a:2"),
    ]
    batch, _ = collect(_leidraad(divisie))
    assert [r["to"] for r in batch.verwijzingen] == [f"{wft}#artikel=3a:2"]
