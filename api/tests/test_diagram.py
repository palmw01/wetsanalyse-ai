"""Het diagram rond een centrale klasse (deelactiviteit 2c): buurt, keuze van de diagrammen, ontbrekende rollen en layout."""
from __future__ import annotations

import json

import pytest

from app import diagram
from app.config import PROJECT_ROOT

PAD = PROJECT_ROOT / "frontend" / "lib" / "graaf" / "diagram.vectoren.json"


def _kant(sleutel: str, klassen: dict) -> dict:
    soort, id_ = sleutel.split(":", 1)
    return {"soort": soort, "id": id_, "klasse": klassen.get(id_, "Rechtssubject"), "tekst": id_}


def _relaties(geval: dict) -> list[dict]:
    return [{"id": f"R{i}", "type": t, "lifecycle": lc, "van": _kant(v, geval["klassen"]), "naar": _kant(n, geval["klassen"])}
            for i, (v, n, t, lc) in enumerate(geval["relaties"])]


@pytest.mark.skipif(not PAD.exists(), reason="de vectoren staan in de frontend; niet in het image")
def test_de_buurt_is_gelijk_aan_die_van_de_werkplek():
    VECTOREN = json.loads(PAD.read_text())
    assert VECTOREN["diepte"] == diagram.DIEPTE
    for g in VECTOREN["gevallen"]:
        assert sorted(diagram.buurt(g["centraal"], _relaties(g))) == g["buurt"], g["naam"]


def _m(id_: str, klasse: str, nr: int, lifecycle: str = "human_approved") -> dict:
    return {"id": id_, "klasse": klasse, "tekst": f"tekst van {id_}", "nr": nr, "lifecycle": lifecycle}


def _r(van: dict, naar: dict, type_: str, lifecycle: str = "human_approved", volgorde: int | None = None) -> dict:
    return {"id": f"{van['id']}-{type_}-{naar['id']}", "type": type_, "lifecycle": lifecycle, "volgorde": volgorde,
            "van": {**van, "soort": "element"}, "naar": {**naar, "soort": "element"}}


RB = _m("rb", "Rechtsbetrekking", 1)
ONTV = _m("ontv", "Rechtssubject", 2)
AANSLAG = _m("aanslag", "Rechtsobject", 3)
VW = _m("vw", "Voorwaarde", 4)
AR = _m("ar", "Afleidingsregel", 5)
UIT = _m("uit", "Variabele en variabelewaarde", 6)
LOS = _m("los", "Voorwaarde", 7)
KAAL = _m("kaal", "Voorwaarde", 8)


def test_een_voorwaarde_hoort_bij_haar_drager_en_elke_wortel_krijgt_een_diagram():
    relaties = [_r(ONTV, RB, "plichthebbende"), _r(RB, AANSLAG, "voorwerp"), _r(RB, VW, "voorwaarde"),
                _r(AR, UIT, "uitvoer"), _r(LOS, UIT, "invoer")]
    ds = diagram.diagrammen([RB, ONTV, AANSLAG, VW, AR, UIT, LOS, KAAL], relaties)
    assert [d.centraal for d in ds] == ["rb", "ar"]            # vw hangt bij rb, los bij ar (diepte 2), kaal heeft niets
    rb = ds[0]
    assert {k.id: k.zone for k in rb.knopen} == {"rb": "midden", "ontv": "links", "aanslag": "rechts", "vw": "boven"}
    # De centrale formulering mist een partij; de voorwaarde in haar diagram (uitgewerkt, geen eindpunt) mist wat zij
    # toetst (skill relaties.md §Wanneer is een diagram sluitend).
    assert rb.ontbreekt == ["rechthebbende", "voorwaarde “tekst van vw”: wat zij toetst"]
    assert ds[1].ontbreekt == ["invoer", "variabele en variabelewaarde “tekst van uit”: waarvan zij een kenmerk is",
                               "voorwaarde “tekst van los”: de drager waarvoor zij geldt",
                               "voorwaarde “tekst van los”: wat zij toetst"]
    assert diagram.los([RB, ONTV, AANSLAG, VW, AR, UIT, LOS, KAAL], ds, relaties) == [
        {"id": "kaal", "klasse": "Voorwaarde", "tekst": "tekst van kaal", "nr": 8}]


def test_een_losse_voorwaarde_met_een_relatie_krijgt_een_eigen_diagram():
    op = _m("op", "Operator", 9)
    ds = diagram.diagrammen([KAAL, op], [_r(op, KAAL, "operator_in")])
    assert [d.centraal for d in ds] == ["kaal"]
    assert ds[0].ontbreekt == ["de drager waarvoor zij geldt", "wat zij toetst", "operator “tekst van op”: operanden"]


def test_verworpen_en_afgewezen_vallen_weg():
    weg = _m("weg", "Rechtssubject", 9, lifecycle="rejected")
    d = diagram.bouw(RB, [_r(weg, RB, "rechthebbende"), _r(RB, AANSLAG, "voorwerp", lifecycle="rejected")])
    assert [k.id for k in d.knopen] == ["rb"]
    assert d.ontbreekt == ["rechthebbende", "plichthebbende", "voorwerp"]


def test_info_vult_nummer_vindplaats_en_begrip():
    elders = {"aanslag": {"nr": 0, "elders": "art. 9 lid 1", "begrip": "belastingaanslag"}}
    d = diagram.bouw(RB, [_r(RB, AANSLAG, "voorwerp")], info=lambda k: elders.get(k["id"], {}))
    k = next(k for k in d.knopen if k.id == "aanslag")
    assert (k.nr, k.elders, k.begrip) == (0, "art. 9 lid 1", "belastingaanslag")
    kop, regels = diagram.knooptekst(k, "begrippen")
    assert kop == "Rechtsobject · art. 9 lid 1" and regels == ["belastingaanslag"]


def test_een_lang_fragment_wordt_begin_en_eind_nooit_een_parafrase():
    tekst = " ".join(f"woord{i}" for i in range(60))
    kort = diagram.ingekort(tekst)
    assert kort.startswith("woord0 ") and kort.endswith(" woord59") and " … " in kort
    assert all(w in tekst for w in kort.replace(" … ", " ").split())


def test_de_layout_is_vast_en_blijft_binnen_de_breedte():
    relaties = [_r(ONTV, RB, "plichthebbende"), _r(RB, AANSLAG, "voorwerp"), _r(RB, VW, "voorwaarde"),
                _r(RB, UIT, "tijd"), _r(_m("ext", "Rechtssubject", 10), RB, "rechthebbende")]
    d = diagram.bouw(RB, relaties)
    p1, p2 = diagram.plaats(d, 480), diagram.plaats(d, 480)
    assert p1 == p2
    for g in p1.knopen:
        assert 0 <= g.x and g.x + g.b <= 480 + 0.01 and 0 <= g.y and g.y + g.h <= p1.hoogte + 0.01
    pos = {g.knoop.id: g for g in p1.knopen}
    assert pos["vw"].y < pos["rb"].y < pos["uit"].y                                   # boven, midden, onder
    assert pos["ontv"].x < pos["rb"].x < pos["aanslag"].x                             # links, midden, rechts
    # Geen twee knopen over elkaar.
    ks = p1.knopen
    for i, a in enumerate(ks):
        for b in ks[i + 1:]:
            assert a.x + a.b <= b.x or b.x + b.b <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y


def test_een_knoop_in_een_andere_bepaling_krijgt_haar_vindplaats_en_geen_nummer():
    waar = {"rb": ("lid1", 1), "vw": ("lid1", 4), "aanslag": ("onderdeel a", 2)}
    d = diagram.bouw(RB, [_r(RB, VW, "voorwaarde"), _r(RB, AANSLAG, "voorwerp")],
                     info=lambda k: {"nr": waar[k["id"]][1], "waar": waar[k["id"]][0], "waar_label": waar[k["id"]][0]})
    per = {k.id: (k.nr, k.elders) for k in d.knopen}
    assert per == {"rb": (1, ""), "vw": (4, ""), "aanslag": (0, "onderdeel a")}


def test_een_tekstuele_relatie_staat_niet_in_het_diagram():
    """Termijnen, art. 9 lid 1 (24 nov 2026): de uitzonderingen uit lid 5–7 en een "vindt toepassing" haalden andere leden
    in het diagram. Die relaties zijn tekstueel (catalogus `methodisch: false`, skill `relaties.md`: geen regelstructuur);
    het diagram van een centrale klasse toont haar structuur (Handleiding §3.4c). Ze blijven in de lijst Relaties."""
    uitz = {"id": "uitz", "klasse": "Rechtsbetrekking", "tekst": "In afwijking van het eerste lid"}
    ta = {"id": "ta", "klasse": "Tijdsaanduiding", "tekst": "zes weken na"}
    ar = {"id": "ar", "klasse": "Afleidingsregel", "tekst": "invorderbaar"}
    d = diagram.bouw(RB, [_r(uitz, RB, "uitzondering_op"), _r(ar, RB, "toepassing"), _r(RB, ta, "tijd"), _r(ar, ta, "uitvoer")])
    assert {k.id for k in d.knopen} == {"rb", "ta", "ar"}
    assert {l.code for l in d.lijnen} == {"tijd", "uitvoer"}


def test_van_een_knoop_in_een_andere_bepaling_gaat_het_niet_verder():
    """Een knoop in een andere bepaling toont de samenhang (een partij of voorwaarde mag elders staan); wat daar weer aan
    hangt, hoort in het diagram van die bepaling. In deze bepaling gaat het wel twee stappen ver."""
    vw5 = {"id": "vw5", "klasse": "Voorwaarde", "tekst": "indien de aanslag"}
    var5 = {"id": "var5", "klasse": "Variabele en variabelewaarde", "tekst": "de aanslag"}
    ta = {"id": "ta", "klasse": "Tijdsaanduiding", "tekst": "zes weken na"}
    ar = {"id": "ar", "klasse": "Afleidingsregel", "tekst": "invorderbaar"}
    waar = {"rb": "lid1", "ta": "lid1", "ar": "lid1", "vw5": "lid5", "var5": "lid5"}
    d = diagram.bouw(RB, [_r(RB, vw5, "voorwaarde"), _r(var5, vw5, "operand"), _r(RB, ta, "tijd"), _r(ar, ta, "uitvoer")],
                     info=lambda k: {"waar": waar[k["id"]], "waar_label": waar[k["id"]]})
    assert {k.id for k in d.knopen} == {"rb", "vw5", "ta", "ar"}
    assert {k.id: k.elders for k in d.knopen}["vw5"] == "lid5"


def test_de_tekenaars_maken_pdf_svg_en_mermaid_uit_hetzelfde_model():
    from app import diagram_teken
    relaties = [_r(ONTV, RB, "plichthebbende"), _r(RB, AANSLAG, "voorwerp", lifecycle="voorgesteld"),
                _r(RB, VW, "voorwaarde"), _r(_m("op", "Operator", 9), VW, "operator_in")]
    d = diagram.bouw({**RB, "tekst": "De ontvanger is bevoegd – met “aanhalingstekens” en <tekens> [1]"}, relaties)
    tekening = diagram_teken.als_drawing(d, 480)
    assert tekening.width == 480 and tekening.height > 0
    kleiner = diagram_teken.als_drawing(d, 480, max_hoogte=50)
    assert kleiner.height == 50
    svg = diagram_teken.als_svg(d)
    assert svg.startswith("<?xml") and "plichthebbende" in svg
    md = diagram_teken.als_mermaid(d)
    assert md.startswith("```mermaid\nflowchart TB") and md.endswith("```")
    assert "#lt;tekens#gt;" in md and "#91;1#93;" in md and "<tekens>" not in md
    assert md.count("classDef") == len({k.klasse for k in d.knopen})


def test_boven_en_onder_krijgt_elke_stap_een_eigen_rij_verder_van_het_midden():
    ar = _m("ar", "Afleidingsregel", 1)
    vw, op, ander = _m("vw", "Voorwaarde", 2), _m("op", "Operator", 3), _m("in", "Variabele en variabelewaarde", 4)
    tweede = _m("op2", "Operator", 5)
    d = diagram.bouw(ar, [_r(ar, vw, "voorwaarde"), _r(op, vw, "operator_in"), _r(ander, ar, "invoer"),
                          _r(ander, tweede, "operand")])
    pos = {g.knoop.id: g for g in diagram.plaats(d).knopen}
    assert pos["op"].y < pos["vw"].y < pos["ar"].y < pos["in"].y < pos["op2"].y


def test_een_brede_rij_breekt_niet_af_en_lijnen_en_labels_raken_geen_knoop():
    """Vijf voorwaarden met operatoren (art. 9-achtig): elke stap één rij, de tekening schaalt naar de pagina, geen lijn
    door een andere knoop en geen label op een knoop of op een ander label."""
    from app import diagram_teken
    rb = _m("rb", "Rechtsbetrekking", 1)
    vws = [_m(f"v{i}", "Voorwaarde", i + 2, ) for i in range(5)]
    op, op2 = _m("op", "Operator", 11), _m("op2", "Operator", 12)
    relaties = ([_r(rb, v, "voorwaarde") for v in vws] + [_r(op, vws[3], "operator_in"), _r(op, vws[0], "operator_in"),
                _r(op2, vws[1], "operator_in"), _r(_m("s", "Rechtssubject", 20), rb, "plichthebbende")])
    d = diagram.bouw(rb, relaties)
    p = diagram.plaats(d, 480)
    pos = {g.knoop.id: g for g in p.knopen}
    assert len({pos[v["id"]].y for v in vws}) == 1 and p.breedte > 480                 # één rij, breder dan de pagina
    assert pos["op2"].x < pos["op"].x                                                     # boven zijn eigen voorwaarde
    stukken = diagram_teken.lijnstukken(d, p)
    labels = [(lx - w / 2, ly - h / 2, w, h) for _l, _s, (lx, ly, w, h) in stukken]
    vakken = [(g.x, g.y, g.b, g.h) for g in p.knopen]
    for i, lab in enumerate(labels):
        assert not any(diagram_teken._raakt(lab, v) for v in vakken)
        assert not any(diagram_teken._raakt(lab, ander) for ander in labels[i + 1:])
    for lijn, (x1, y1, x2, y2), _ in stukken:
        for g in p.knopen:
            if g.knoop.id in (lijn.van, lijn.naar):
                continue
            for t in range(1, 100):
                x, y = x1 + (x2 - x1) * t / 100, y1 + (y2 - y1) * t / 100
                assert not (g.x < x < g.x + g.b and g.y < y < g.y + g.h), (lijn.van, lijn.naar, g.knoop.id)
    tekening = diagram_teken.als_drawing(d, 480)
    assert tekening.width == 480


def test_een_afleidingsregel_aan_het_voorwerp_staat_in_het_diagram_van_de_rechtsbetrekking():
    """Handleiding §3.4c (p. 34–35): het vertrekpunt is de rechtsbetrekking; wat aan de niet-centrale formuleringen hangt,
    staat in hetzelfde diagram. Acceptatie 24 nov 2026, art. 9 lid 1 IW: rechtsbetrekking → voorwerp ← kenmerk ←
    uitvoer afleidingsregel, met haar invoer en operator. Met een vaste diepte van twee kreeg de afleidingsregel een eigen
    diagram. Ook als de afleidingsregel een lager nummer heeft: de rechtsbetrekking is de wortel."""
    ar = _m("ar", "Afleidingsregel", 1)
    rb = _m("rb", "Rechtsbetrekking", 2)
    obj, var, par = _m("obj", "Rechtsobject", 3), _m("var", "Variabele en variabelewaarde", 4), _m("par", "Parameter en parameterwaarde", 5)
    tijd, op = _m("tijd", "Tijdsaanduiding", 6), _m("op", "Operator", 7)
    relaties = [_r(rb, obj, "voorwerp"), _r(rb, tijd, "tijd"), _r(var, obj, "kenmerk"), _r(ar, var, "uitvoer"),
                _r(par, ar, "invoer", volgorde=2), _r(tijd, ar, "invoer", volgorde=1), _r(op, ar, "operator_in")]
    ds = diagram.diagrammen([ar, rb, obj, var, par, tijd, op], relaties)
    assert [d.centraal for d in ds] == ["rb"]
    assert {k.id for k in ds[0].knopen} == {"rb", "obj", "var", "ar", "par", "tijd", "op"}
    assert len(ds[0].lijnen) == len(relaties)


def test_een_andere_rechtsbetrekking_is_een_eindpunt_en_krijgt_haar_eigen_diagram():
    rb1, rb2 = _m("rb1", "Rechtsbetrekking", 1), _m("rb2", "Rechtsbetrekking", 2)
    obj, vw = _m("obj", "Rechtsobject", 3), _m("vw2", "Voorwaarde", 4)
    relaties = [_r(rb1, obj, "voorwerp"), _r(rb2, obj, "voorwerp"), _r(rb2, vw, "voorwaarde")]
    ds = diagram.diagrammen([rb1, rb2, obj, vw], relaties)
    assert [d.centraal for d in ds] == ["rb1", "rb2"]
    assert {k.id for k in ds[0].knopen} == {"rb1", "obj", "rb2"}      # rb2 als eindpunt, zonder haar voorwaarde
    assert {k.id for k in ds[1].knopen} == {"rb2", "obj", "vw2", "rb1"}


def test_de_buurt_van_de_graaf_blijft_twee_relaties_ver():
    a, b, c, d_ = (_m(x, "Rechtsobject", i) for i, x in enumerate("abcd", 1))
    relaties = [_r(a, b, "onderdeel"), _r(b, c, "onderdeel"), _r(c, d_, "onderdeel")]
    assert sorted(diagram.buurt("a", relaties)) == ["element:a", "element:b", "element:c"]
    assert sorted(diagram.buurt("a", relaties, None)) == ["element:a", "element:b", "element:c", "element:d"]


def test_het_diagram_toont_alles_behalve_afgewezen():
    """Besluit eigenaar 24 nov 2026: graaf en diagram tonen voorstellen, goedgekeurde en aangepaste markeringen, maar
    geen afgewezen. Een voorgestelde centrale formulering krijgt dus ook een diagram."""
    rb = _m("rb", "Rechtsbetrekking", 1, lifecycle="voorgesteld")
    obj = _m("obj", "Rechtsobject", 2)
    ta = _m("ta", "Tijdsaanduiding", 3, lifecycle="edited")
    weg = _m("weg", "Rechtssubject", 4, lifecycle="rejected")
    vw = _m("vw", "Voorwaarde", 5)
    relaties = [_r(rb, obj, "voorwerp", lifecycle="voorgesteld"), _r(rb, ta, "tijd"), _r(weg, rb, "rechthebbende"),
                _r(rb, vw, "voorwaarde", lifecycle="rejected")]
    ds = diagram.diagrammen([rb, obj, ta, weg, vw], relaties)
    assert [d.centraal for d in ds] == ["rb"]
    assert {k.id for k in ds[0].knopen} == {"rb", "obj", "ta"}
    assert {l.code for l in ds[0].lijnen} == {"voorwerp", "tijd"}


def test_geen_label_op_een_lijn_valt_onder_een_blok():
    """Melding gebruiker 24 nov 2026: "is invoer van (1)" is breder dan de vaste ruimte tussen twee kolommen en viel
    onder de blokken. De ruimte tussen de kolommen draagt nu het breedste label."""
    from app.diagram_teken import lijnstukken
    rb, obj = _m("rb", "Rechtsbetrekking", 1), _m("obj", "Rechtsobject", 2)
    var, ar = _m("var", "Variabele en variabelewaarde", 3), _m("ar", "Afleidingsregel", 4)
    t1, t2, op = _m("t1", "Tijdsaanduiding", 5), _m("t2", "Tijdsaanduiding", 6), _m("op", "Operator", 7)
    p1 = {"id": "p1", "soort": "impliciet", "klasse": "Rechtssubject", "tekst": "de ontvanger"}
    relaties = [_r(rb, obj, "voorwerp"), _r(var, obj, "kenmerk"), _r(ar, var, "uitvoer"), _r(t1, ar, "invoer", volgorde=1),
                _r(t2, ar, "invoer", volgorde=2), _r(op, ar, "operator_in"),
                {"id": "r", "type": "rechthebbende", "lifecycle": "human_approved", "volgorde": None,
                 "van": p1, "naar": {**rb, "soort": "element"}}]
    d = diagram.diagrammen([rb, obj, var, ar, t1, t2, op], relaties)[0]
    p = diagram.plaats(d)
    vakken = [(k.x, k.y, k.b, k.h) for k in p.knopen]
    for lijn, _, (lx, ly, w, h) in lijnstukken(d, p):
        x, y = lx - w / 2, ly - h / 2
        assert not any(x < vx + vb and vx < x + w and y < vy + vh and vy < y + h for vx, vy, vb, vh in vakken), lijn.leesvorm


@pytest.mark.parametrize("kant", ["rechts", "links"])
def test_elke_knoop_van_het_model_krijgt_een_plaats_en_elke_lijn_wordt_getekend(kant):
    """Acceptatie 29 nov 2026, art. 9 lid 1 IW: rechtsfeit → voorwerp → kenmerk, zonder partij links. Dat zijn drie banden
    (midden, rechts-1, rechts-2); de oude verdeling bouwde er twee posities voor en de kenmerk-knoop viel uit de plaatsing,
    met haar lijn. Hetzelfde aan de linkerkant: twee stappen links, niets rechts."""
    from app.diagram_teken import lijnstukken
    rf = _m("rf", "Rechtsfeit", 1)
    if kant == "rechts":
        obj, var = _m("obj", "Rechtsobject", 2), _m("var", "Variabele en variabelewaarde", 3)
        relaties = [_r(rf, obj, "voorwerp"), _r(var, obj, "kenmerk")]
    else:
        obj, var = _m("subj", "Rechtssubject", 2), _m("var", "Variabele en variabelewaarde", 3)
        relaties = [_r(obj, rf, "verricht"), _r(var, obj, "kenmerk")]
    d = diagram.bouw(rf, relaties)
    assert {k.zone for k in d.knopen if k.id != "rf"} == {kant}
    assert max(k.diepte for k in d.knopen) == 2
    p = diagram.plaats(d)
    assert {(g.knoop.soort, g.knoop.id) for g in p.knopen} == {(k.soort, k.id) for k in d.knopen}
    assert len(lijnstukken(d, p)) == len(d.lijnen) == 2
    pos = {g.knoop.id: g for g in p.knopen}
    volgorde = [pos["rf"].x, pos[obj["id"]].x, pos["var"].x]
    assert volgorde == (sorted(volgorde) if kant == "rechts" else sorted(volgorde, reverse=True))


def test_voorbeeld_1_een_diagram_rond_het_rechtsfeit_met_de_regel_erin():
    """Skill voorbeelden.md, voorbeeld 1 (Iw 1990 art. 9 lid 1), Handleiding §3.4c: het rechtsfeit is het vertrekpunt;
    de afleidingsregel levert zijn uitvoer ('invorderbaar', kenmerk van het voorwerp) en hangt daarom in zijn diagram,
    niet als eigen wortel. Bevinding eigenaar 30 nov 2026: zonder voorwerp en kenmerk (R01, R02) kreeg de regel een
    eigen diagram en stond het rechtsfeit alleen."""
    rf, aanslag = _m("E01", "Rechtsfeit", 1), _m("E02", "Rechtsobject", 2)
    invorderbaar, termijn = _m("E03", "Variabele en variabelewaarde", 3), _m("E04", "Tijdsaanduiding", 4)
    dagtekening, biljet = _m("E05", "Tijdsaanduiding", 5), _m("E06", "Rechtsobject", 6)
    ar, duur, na = _m("E24", "Afleidingsregel", 7), _m("E25", "Tijdsaanduiding", 8), _m("E26", "Operator", 9)
    alle = [rf, aanslag, invorderbaar, termijn, dagtekening, biljet, ar, duur, na]
    skelet = [_r(ar, invorderbaar, "uitvoer"), _r(dagtekening, ar, "invoer", volgorde=1),
              _r(duur, ar, "invoer", volgorde=2), _r(na, ar, "operator_in"), _r(duur, na, "operand", volgorde=1),
              _r(dagtekening, na, "operand", volgorde=2)]
    relaties = [_r(rf, aanslag, "voorwerp"), _r(invorderbaar, aanslag, "kenmerk"), _r(rf, termijn, "tijd"),
                _r(dagtekening, biljet, "kenmerk"), *skelet]
    ds = diagram.diagrammen(alle, relaties)
    assert [d.centraal for d in ds] == ["E01"]
    assert {k.id for k in ds[0].knopen} == {m["id"] for m in alle}
    assert len(ds[0].lijnen) == len(relaties)
    # Sluitend binnen de bepaling: alleen de rechtsbetrekking die het rechtsfeit raakt, staat in een andere bepaling
    # (de invorderingsbevoegdheid); wie het verricht is bij een tijdsverloop alleen na te gaan.
    assert ds[0].ontbreekt == ["de rechtsbetrekking die het creëert, wijzigt of beëindigt"]
    assert [(o.rol, o.altijd) for o in ds[0].open] == [
        ("de rechtsbetrekking die het creëert, wijzigt of beëindigt", True), ("wie het verricht (bij een handeling)", False)]
    assert diagram.los(alle, ds, relaties) == []
    # Zonder R01–R04 (de tijd bij de regel, zoals vóór relatieregels v13): twee diagrammen, het rechtsfeit alleen.
    oud = diagram.diagrammen(alle, [_r(ar, termijn, "tijd"), *skelet])
    assert [d.centraal for d in oud] == ["E01", "E24"] and len(oud[0].knopen) == 1


def test_het_rechtsfeit_van_de_gebeurtenis_staat_uitgewerkt_in_het_diagram_van_de_rechtsbetrekking():
    """Handleiding p. 33: het vertrekpunt is de rechtsbetrekking bij een gebeurtenis. Het rechtsfeit dat haar creëert,
    staat in haar diagram met wat eraan hangt, en krijgt geen los diagram ernaast."""
    rf, tijd, wie = _m("rf", "Rechtsfeit", 9), _m("t", "Tijdsaanduiding", 10), _m("wie", "Rechtssubject", 11)
    relaties = [_r(ONTV, RB, "plichthebbende"), _r(RB, AANSLAG, "voorwerp"), _r(rf, RB, "creeert"), _r(rf, tijd, "tijd"),
                _r(wie, rf, "verricht"), _r(rf, AANSLAG, "voorwerp")]
    ds = diagram.diagrammen([RB, ONTV, AANSLAG, rf, tijd, wie], relaties)
    assert [d.centraal for d in ds] == ["rb"]
    knopen = {k.id: k for k in ds[0].knopen}
    assert set(knopen) == {"rb", "ontv", "aanslag", "rf", "t", "wie"} and not knopen["rf"].eindpunt
    assert ds[0].ontbreekt == ["rechthebbende"]                     # het rechtsfeit is compleet
    # Vanuit het rechtsfeit bekeken is de rechtsbetrekking een eindpunt met een eigen diagram.
    vanuit = diagram.bouw(rf, relaties)
    assert {k.id: k.eindpunt for k in vanuit.knopen}["rb"] is True


def test_een_knoop_elders_telt_haar_relaties_daar_en_een_relatie_zonder_drager_valt_weg():
    """Een variabele in een andere bepaling is hier een eindpunt (wat eraan hangt, staat in haar eigen bepaling), maar ze
    wordt wel getoetst, op al haar relaties: haar kenmerk daar telt. Een rechtsbetrekking als eindpunt wordt niet
    getoetst: die heeft een eigen diagram."""
    var = {**_m("var", "Variabele en variabelewaarde", 9), "subtype": "variabele"}
    obj, rb = _m("obj", "Rechtsobject", 10), _m("rb2", "Rechtsbetrekking", 11)
    waar = {"var": "elders", "obj": "elders"}
    d = diagram.bouw(AR, [_r(AR, var, "uitvoer"), _r(var, obj, "kenmerk"), _r(rb, AR, "invoer")],
                     info=lambda k: {"waar": waar.get(k["id"], "hier"), "waar_label": k["id"]})
    assert {k.id for k in d.knopen} == {"ar", "var", "rb2"}            # obj hangt aan var, en var staat elders
    assert d.open == [] and d.ontbreekt == []
    zonder = diagram.bouw(AR, [_r(AR, var, "uitvoer")], info=lambda k: {"waar": waar.get(k["id"], "hier")})
    assert [o.knoop for o in zonder.open] == ["ar", "var"]
    weg = _r(UIT, AR, "invoer")
    weg["van"]["bestaat"] = False
    assert [k.id for k in diagram.bouw(AR, [weg]).knopen] == ["ar"]


def test_een_variabelewaarde_vraagt_haar_variabele_en_geen_kenmerk():
    waarde = {**_m("w", "Variabele en variabelewaarde", 10), "subtype": "variabelewaarde"}
    assert [v["rol"] for v in diagram.verwacht_bij("Variabele en variabelewaarde", "variabelewaarde")] == [
        "de variabele waarvan zij een waarde is"]
    assert [v["rol"] for v in diagram.verwacht_bij("Variabele en variabelewaarde")] == ["waarvan zij een kenmerk is"]
    d = diagram.bouw(AR, [_r(AR, waarde, "uitvoer")])
    assert "variabele en variabelewaarde “tekst van w”: de variabele waarvan zij een waarde is" in d.ontbreekt


def test_de_maat_per_bepaling_telt_gaten_en_losse_markeringen_en_een_besluit_sluit_een_gat():
    """Skill relaties.md §De maat per bepaling en §Een gat afhandelen: gaten zijn wat de bron altijd verwacht en niet is
    vastgelegd; los is zonder relatie (en geen rechtsbetrekking, rechtsfeit of afleidingsregel); een besloten gat telt
    niet; wat je nagaat ook niet. Een gat bij een knoop in een andere bepaling hoort bij die bepaling."""
    rf, tijd, ro = _m("rf", "Rechtsfeit", 1), _m("t", "Tijdsaanduiding", 2), _m("ro", "Rechtsobject", 3)
    losse = _m("v", "Variabele en variabelewaarde", 4)
    relaties = [_r(rf, tijd, "tijd"), _r(rf, ro, "voorwerp")]
    alle = [rf, tijd, ro, losse]
    ds = diagram.diagrammen(alle, relaties)
    s = diagram.sluitendheid(alle, ds, relaties)
    assert not s.sluitend and [(o.knoop, o.rol) for o in s.gaten] == [
        ("rf", "de rechtsbetrekking die het creëert, wijzigt of beëindigt")]
    assert [m["id"] for m in s.los] == ["v"] and s.na_te_gaan == 1 and (s.markeringen, s.verbonden) == (4, 3)
    besloten = diagram.sluitendheid([rf, tijd, ro], ds, relaties,
                                    {("rf", "de rechtsbetrekking die het creëert, wijzigt of beëindigt")})
    assert besloten.sluitend and [o.knoop for o in besloten.besloten] == ["rf"]
    # Een rechtsfeit zonder relaties is niet los (het is een leeg diagram), een voorwaarde zonder relaties wel.
    alleen = diagram.sluitendheid([rf, _m("vw", "Voorwaarde", 5)], diagram.diagrammen([rf], []), [])
    assert [m["id"] for m in alleen.los] == ["vw"] and {o.rol for o in alleen.gaten} >= {"voorwerp", "tijdstip of periode"}
