"""Tests voor de GraphDB-writer: bouw de RDF-graaf en assert triples (geen HTTP).

``build_graph`` is puur offline; alleen ``ensure_constraints``/``vervang_wet`` doen
netwerk-I/O. We controleren klassen, het ref_key-afgeleide IRI-schema, de
structuur-/volg-/verwijs-relaties en dat een cross-referentie exact op de
doel-artikel-IRI uitkomt (open-world, geen stubs).
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
import requests
from bronmodel.bwb.models import (
    Artikel,
    Divisie,
    Lid,
    Onderdeel,
    Structuurdeel,
    Verwijzing,
    VerwijzingSoort,
    Wet,
)
from bronmodel.bwb.parser import ToestandParser
from rdflib import OWL, RDF, RDFS, XSD, Literal, URIRef

from app.collect import collect, structuurindex
from app.dekking import Stand
from app.graphdb_writer import (
    GraphDbWriter,
    _fts_connector_config,
    _similarity_index_config,
)
from app.rdf_vocab import Vocab

FIXTURES = Path(__file__).parent / "fixtures"
V = Vocab()


def _echte_wet() -> Wet:
    return ToestandParser().parse(FIXTURES / "sample_toestand.xml")


def _writer() -> GraphDbWriter:
    return GraphDbWriter(url="http://graphdb:7200", repository="inning", vocab=V)


def _kleine_wet() -> Wet:
    lid1 = Lid(id="W#a1#l1", nummer="1", tekst="tekst", verwijzingen=[])
    lid2 = Lid(
        id="W#a1#l2",
        nummer="2",
        tekst="zie awb",
        verwijzingen=[
            Verwijzing(
                soort=VerwijzingSoort.EXTERN,
                tekst="artikel 3:40",
                doel_bwb_id="BWBR0005537",
                doc="jci1.3:c:BWBR0005537&artikel=3:40",
            )
        ],
    )
    art1 = Artikel(
        id="W#a1",
        nummer="1",
        label="Artikel 1",
        tekst="",
        jci="jci1.3:c:BWBR0000001&artikel=1",
        leden=[lid1, lid2],
    )
    art2 = Artikel(
        id="W#a2",
        nummer="2",
        label="Artikel 2",
        tekst="x",
        jci="jci1.3:c:BWBR0000001&artikel=2",
        inwerking="2016-05-01",
        bron="Stb.2016-163",
        onderdelen=[
            Onderdeel(
                id="W#a2#o-a",
                nummer="a.",
                tekst="definitie met verwijzing",
                verwijzingen=[
                    Verwijzing(
                        soort=VerwijzingSoort.EXTERN,
                        tekst="artikel 1 Awr",
                        doel_bwb_id="BWBR0002320",
                        doc="jci1.3:c:BWBR0002320&artikel=1",
                    )
                ],
            )
        ],
    )
    hoofdstuk = Structuurdeel(
        id="W#hI",
        soort="hoofdstuk",
        nummer="I",
        label="Hoofdstuk",
        titel="Algemeen",
        artikelen=[art1, art2],
    )
    return Wet(
        bwb_id="BWBR0000001",
        citeertitel="Testwet",
        opschrift="Wet test",
        soort="wet",
        structuurdelen=[hoofdstuk],
    )


def _kleine_circulaire() -> Wet:
    sub = Divisie(
        id="C#d1#d1.1",
        nummer="1.1",
        label="Artikel 1.1",
        titel="Nader",
        tekst="subtekst",
        jci="jci1.3:c:BWBR0099999&artikel=1.1",
        verwijzingen=[
            Verwijzing(
                soort=VerwijzingSoort.EXTERN,
                tekst="artikel 19",
                doel_bwb_id="BWBR0004770",
                doc="jci1.3:c:BWBR0004770&artikel=19",
            )
        ],
    )
    top = Divisie(
        id="C#d1",
        nummer="1",
        label="Artikel 1",
        titel="Inleiding",
        tekst="hoofdtekst",
        jci="jci1.3:c:BWBR0099999&artikel=1",
        verwijzingen=[
            Verwijzing(
                soort=VerwijzingSoort.EXTERN,
                tekst="artikel 4",
                doel_bwb_id="BWBR0004770",
                doc="jci1.3:c:BWBR0004770&artikel=4",
            )
        ],
        subdivisies=[sub],
    )
    return Wet(
        bwb_id="BWBR0099999",
        citeertitel="Testleidraad",
        opschrift="Test-circulaire",
        soort="circulaire",
        divisies=[top],
    )


def test_telling_klopt() -> None:
    _, summary = _writer().build_graph(_kleine_wet())
    assert summary.wetten == 1
    assert summary.hoofdstukken == 1
    assert summary.artikelen == 2
    assert summary.leden == 2
    assert summary.onderdelen == 1
    assert summary.relaties > 0


def test_klassen_en_ref_key_iri() -> None:
    g, _ = _writer().build_graph(_kleine_wet())
    wet = V.wet("BWBR0000001")
    art1 = V.by_ref_key("BWBR0000001#artikel=1")
    # Hoofdstuk zonder jci maar mét nummer: ref_key-afgeleide IRI (citeerbaar).
    hoofdstuk = V.by_ref_key("BWBR0000001#hoofdstuk=I")

    # De wet draagt het generieke Regeling-type, de soort-subklasse én Citeerbaar.
    assert (wet, RDF.type, V.klasse("Regeling")) in g
    assert (wet, RDF.type, V.klasse("Wet")) in g
    assert (wet, RDF.type, V.klasse("Citeerbaar")) in g
    # Artikel draagt zowel de eigen klasse als het gedeelde Citeerbaar-type.
    assert (art1, RDF.type, V.klasse("Artikel")) in g
    assert (art1, RDF.type, V.klasse("Citeerbaar")) in g
    assert (hoofdstuk, RDF.type, V.klasse("Citeerbaar")) in g
    # Structuur- en volgrelaties.
    assert (wet, V.ns.heeftHoofdstuk, hoofdstuk) in g
    assert (hoofdstuk, V.ns.heeftArtikel, art1) in g
    art2 = V.by_ref_key("BWBR0000001#artikel=2")
    assert (art2, V.ns.volgtOp, art1) in g
    # Literals: nummer + refKey op het artikel.
    assert (art1, V.ns.nummer, Literal("1")) in g
    assert (art1, V.ns.refKey, Literal("BWBR0000001#artikel=1")) in g
    # Skip-props: geen id/stub als literal.
    assert (art1, V.ns.id, Literal("W#a1")) not in g


def test_rdfs_labels() -> None:
    g, _ = _writer().build_graph(_kleine_wet())
    # Wet -> citeertitel; Artikel -> label-prop. Labels dragen @nl.
    assert (V.wet("BWBR0000001"), RDFS.label, Literal("Testwet", lang="nl")) in g
    art1 = V.by_ref_key("BWBR0000001#artikel=1")
    assert (art1, RDFS.label, Literal("Artikel 1", lang="nl")) in g
    # Extern verwijs-doel krijgt een leesbaar fallback-label — op `bwb:doelLabel`, NIET op
    # rdfs:label. Elke wet staat in een eigen named graph, dus een fallback op rdfs:label komt
    # naast het echte label te staan zodra die wet ook wordt geïmporteerd, en dan verdubbelt elke
    # query die een label ophaalt haar rijen. Lees het als COALESCE(rdfs:label, bwb:doelLabel).
    doel = V.by_ref_key("BWBR0005537#artikel=3:40")
    assert (doel, V.ns.doelLabel, Literal("art. 3:40 (BWBR0005537)", lang="nl")) in g
    assert (doel, RDFS.label, None) not in g


def test_datums_zijn_xsd_date() -> None:
    g, _ = _writer().build_graph(_kleine_wet())
    art2 = V.by_ref_key("BWBR0000001#artikel=2")
    assert (art2, V.ns.inwerking, Literal("2016-05-01", datatype=XSD.date)) in g


def test_tekst_heeft_nl_tag() -> None:
    g, _ = _writer().build_graph(_kleine_wet())
    art2 = V.by_ref_key("BWBR0000001#artikel=2")
    assert (art2, V.ns.tekst, Literal("x", lang="nl")) in g
    assert (V.wet("BWBR0000001"), V.ns.citeertitel, Literal("Testwet", lang="nl")) in g


def test_ongeldige_datum_valt_terug_op_string() -> None:
    assert Vocab.literal("inwerking", "onbekend") == Literal("onbekend")
    assert Vocab.literal("publicatienr", "163a") == Literal("163a")
    assert Vocab.literal("publicatiejaar", "1990") == Literal("1990", datatype=XSD.gYear)
    assert Vocab.literal("publicatienr", "163") == Literal("163", datatype=XSD.integer)


def test_verwijzing_wijst_naar_doel_artikel_iri() -> None:
    g, _ = _writer().build_graph(_kleine_wet())
    art1 = V.by_ref_key("BWBR0000001#artikel=1")
    doel = V.by_ref_key("BWBR0005537#artikel=3:40")  # uit lid 2 van artikel 1
    # Directe edge + tussenresource met soort/doc.
    assert (art1, V.ns.verwijstNaar, doel) in g
    vw = V.verwijzing(art1, doel, "extref")
    assert (art1, V.ns.heeftVerwijzing, vw) in g
    assert (vw, RDF.type, V.klasse("Verwijzing")) in g
    assert (vw, V.ns.naar, doel) in g
    assert (vw, V.ns.soort, Literal("extref")) in g
    assert (vw, V.ns.doc, Literal("jci1.3:c:BWBR0005537&artikel=3:40")) in g


def test_circulaire_divisies_en_cross_ref() -> None:
    g, summary = _writer().build_graph(_kleine_circulaire())
    assert summary.divisies == 2
    assert summary.artikelen == 0

    top = V.by_ref_key("BWBR0099999#artikel=1")
    sub = V.by_ref_key("BWBR0099999#artikel=1.1")
    assert (top, RDF.type, V.klasse("Divisie")) in g
    assert (top, RDF.type, V.klasse("Citeerbaar")) in g
    assert (top, V.ns.heeftDivisie, sub) in g

    # Cross-refs komen exact op de doelwet-artikel-IRI uit (determinisme).
    assert (top, V.ns.verwijstNaar, V.by_ref_key("BWBR0004770#artikel=4")) in g
    assert (sub, V.ns.verwijstNaar, V.by_ref_key("BWBR0004770#artikel=19")) in g


def test_divisie_met_eigen_artikelen() -> None:
    """Een divisie kan eigen artikelen dragen; die hangen met ``heeftArtikel``, net als bij een
    bijlage. Zonder deze tak vielen elf Leidraad-artikelen (10.052 tekens) uit de graaf."""
    wet = _kleine_circulaire()
    artikel = Artikel(
        id="C#d1#a2bis.1",
        nummer="2bis.1",
        label="Artikel 2bis.1",
        tekst="artikeltekst in een divisie",
        jci="jci1.3:c:BWBR0099999&artikel=2&artikel=2bis.1",
    )
    wet.divisies[0].artikelen.append(artikel)

    g, summary = _writer().build_graph(wet)
    assert summary.artikelen == 1
    top = V.by_ref_key("BWBR0099999#artikel=1")
    art = V.by_ref_key("BWBR0099999#artikel=2bis.1")
    assert (top, V.ns.heeftArtikel, art) in g
    assert (art, RDF.type, V.klasse("Artikel")) in g
    assert (art, V.ns.tekst, Literal("artikeltekst in een divisie", lang="nl")) in g


def test_bron_url_ook_zonder_jci() -> None:
    """Elke citeerbare node krijgt een werkende vindplaats, ook waar de bron geen jci toekent.

    Een jci verzinnen mag niet: `&artikel=25.1` resolvet op wetten.overheid.nl stil naar de hele
    regeling in plaats van naar de bepaling. De anker-URL uit het documentpad werkt wél – de vier
    ankers hieronder zijn tegen de live HTML van de toestandspagina geverifieerd.
    """
    zonder_jci = Divisie(
        id="BWBR0024096/Circulaire.divisie25/Circulaire.divisie25.1",
        nummer="25.1",
        label="25.1",
        titel="Algemene uitgangspunten",
        tekst="tekst",
    )
    wet = replace(
        _kleine_circulaire(),
        bwb_id="BWBR0024096",
        geldig_vanaf="2026-07-01",
        divisies=[zonder_jci],
    )
    g, _ = _writer().build_graph(wet)

    iri = V.by_ref_key("BWBR0024096#id=BWBR0024096/Circulaire.divisie25/Circulaire.divisie25.1")
    verwacht = URIRef(
        "https://wetten.overheid.nl/BWBR0024096/2026-07-01"
        "#Circulaire.divisie25_Circulaire.divisie25.1"
    )
    assert (iri, V.ns.bronUrl, verwacht) in g
    # Geen identiteitsclaim: zonder bron-jci mag er geen owl:sameAs staan, en al helemaal geen
    # verzonnen jci-URL. Dat is de regressietest op de schijnzekerheid.
    assert not list(g.objects(iri, OWL.sameAs))


def test_bron_url_naast_sameas_bij_echte_jci() -> None:
    """Mét een bron-jci staan beide er: sameAs is de identiteit, bronUrl de vindplaats."""
    wet = replace(_kleine_circulaire(), geldig_vanaf="2026-07-01")
    g, _ = _writer().build_graph(wet)
    top = V.by_ref_key("BWBR0099999#artikel=1")
    jci_url = URIRef("https://wetten.overheid.nl/jci1.3:c:BWBR0099999&artikel=1")
    assert (top, OWL.sameAs, jci_url) in g
    assert (top, V.ns.bronUrl, jci_url) in g


def _regeling_met_soort(soort: str) -> Wet:
    wet = _kleine_wet()
    return replace(wet, soort=soort)


def test_soort_subklassen() -> None:
    # Elke bekende soort levert de subklasse + het generieke Regeling-type.
    for soort, subklasse in (
        ("wet", "Wet"),
        ("ministeriele-regeling", "MinisterieleRegeling"),
        ("beleidsregel", "Beleidsregel"),
        ("circulaire", "Circulaire"),
        ("AMvB", "AMvB"),
        ("KB", "KoninklijkBesluit"),
    ):
        g, _ = _writer().build_graph(_regeling_met_soort(soort))
        node = V.wet("BWBR0000001")
        assert (node, RDF.type, V.klasse("Regeling")) in g, soort
        assert (node, RDF.type, V.klasse(subklasse)) in g, soort


def test_onbekende_soort_alleen_regeling() -> None:
    g, _ = _writer().build_graph(_regeling_met_soort("verdrag"))
    node = V.wet("BWBR0000001")
    typen = {o for o in g.objects(node, RDF.type)}
    assert typen == {V.klasse("Regeling"), V.klasse("Citeerbaar")}
    # rdfs:label blijft de citeertitel (regressie op de _rdfs_label-branch).
    assert (node, RDFS.label, Literal("Testwet", lang="nl")) in g


def test_hele_structuur_verwijzingen_niet_gedropt() -> None:
    """Verwijzingen naar titeldelen/hoofdstukken/afdelingen/hele wetten blijven."""
    g, _ = _writer().build_graph(_echte_wet())
    lid2 = V.by_ref_key("BWBR0004770#artikel=1#lid=2")
    assert (lid2, V.ns.verwijstNaar, V.by_ref_key("BWBR0005537#titeldeel=4.1")) in g
    assert (lid2, V.ns.verwijstNaar, V.by_ref_key("BWBR0005537#hoofdstuk=6")) in g
    assert (lid2, V.ns.verwijstNaar, V.by_ref_key("BWBR0005537#afdeling=10.2.1")) in g
    # Hele-wet-doel: de wet-IRI zelf.
    assert (None, V.ns.verwijstNaar, V.wet("BWBR0002471")) in g
    # Fallback-label voor het externe structuurdoel (op bwb:doelLabel, zie test_rdfs_labels).
    doel = V.by_ref_key("BWBR0005537#hoofdstuk=6")
    assert (doel, V.ns.doelLabel, Literal("hoofdstuk 6 (BWBR0005537)", lang="nl")) in g


def test_onderdeel_heeft_ref_key_iri() -> None:
    """Onderdelen met een &o=-jci zijn citeerbaar (genest: herhaalde #o=)."""
    g, _ = _writer().build_graph(_echte_wet())
    onderdeel = V.by_ref_key("BWBR0004770#artikel=2#lid=1#o=aa#o=1")
    assert (onderdeel, RDF.type, V.klasse("Onderdeel")) in g
    assert (onderdeel, RDF.type, V.klasse("Citeerbaar")) in g
    # Structuurdeel eveneens citeerbaar op zijn jci.
    hoofdstuk = V.by_ref_key("BWBR0004770#hoofdstuk=I")
    assert (hoofdstuk, RDF.type, V.klasse("Hoofdstuk")) in g
    assert (hoofdstuk, RDF.type, V.klasse("Citeerbaar")) in g


def test_verwijzing_vanaf_onderdeel_blijft_op_onderdeel() -> None:
    """Onderdeel-refs hangen aan het onderdeel zelf, niet meer aan het artikel."""
    g, _ = _writer().build_graph(_echte_wet())
    onderdeel_a = V.by_ref_key("BWBR0004770#artikel=2#lid=1#o=a")
    awr_art1 = V.by_ref_key("BWBR0002320#artikel=1")
    assert (onderdeel_a, V.ns.verwijstNaar, awr_art1) in g
    artikel2 = V.by_ref_key("BWBR0004770#artikel=2")
    assert (artikel2, V.ns.verwijstNaar, awr_art1) not in g


def test_doel_pad_en_ankertekst_op_verwijzing() -> None:
    g, _ = _writer().build_graph(_echte_wet())
    bron = V.by_ref_key("BWBR0004770#artikel=2#lid=1#o=g")
    doel = V.by_ref_key("BWBR0004770#hoofdstuk=VIIa")
    vw = V.verwijzing(bron, doel, "intref")
    assert (vw, V.ns.doelPad, Literal("/HoofdstukVIIa")) in g
    assert (vw, V.ns.doelSoort, Literal("hoofdstuk")) in g
    assert (vw, V.ns.ankerTekst, Literal("hoofdstuk VIIA", lang="nl")) in g
    assert (vw, V.ns.verwijzingId, Literal("2386592")) in g


def _wet_met_losse_verwijzing(tekst: str = "zie artikel 1, tweede lid") -> Wet:
    wet = _kleine_wet()
    wet.structuurdelen[0].artikelen[1].tekst = tekst
    return wet


def test_tekstuele_fallback_verwijzing() -> None:
    """Ongetagde tekstverwijzingen worden gedetecteerd, gemarkeerd 'laag'."""
    g, _ = _writer().build_graph(_wet_met_losse_verwijzing())
    bron = V.by_ref_key("BWBR0000001#artikel=2")
    doel = V.by_ref_key("BWBR0000001#artikel=1")
    assert (bron, V.ns.verwijstNaar, doel) in g
    vw = V.verwijzing(bron, doel, "tekstueel")
    assert (vw, V.ns.soort, Literal("tekstueel")) in g
    assert (vw, V.ns.betrouwbaarheid, Literal("laag")) in g


def test_tekstuele_verwijzing_naar_een_eigen_artikel_dat_niet_bestaat_vervalt() -> None:
    """"artikel 3, onder 10, van Verordening (EU) nr. 910/2014" (Awb art. 2:18 lid 2) is geen artikel 3 van de Awb.

    De eigen regeling is bij het schrijven volledig bekend: een tekstueel doel dat er niet in staat is een misdetectie,
    en geen edge naar een lege knoop."""
    g, _ = _writer().build_graph(_wet_met_losse_verwijzing("als bedoeld in artikel 9, onder 10, van Verordening X"))
    bron = V.by_ref_key("BWBR0000001#artikel=2")
    assert (bron, V.ns.verwijstNaar, V.by_ref_key("BWBR0000001#artikel=9")) not in g
    assert (None, V.ns.soort, Literal("tekstueel")) not in g


def test_tekstuele_verwijzing_naar_een_andere_regeling_blijft_staan() -> None:
    """Een andere regeling staat niet in deze graph: of het doel bestaat, beslist deze import niet."""
    g, _ = _writer().build_graph(_wet_met_losse_verwijzing("zie artikel 3:40 Awb"))
    bron = V.by_ref_key("BWBR0000001#artikel=2")
    assert (bron, V.ns.verwijstNaar, V.by_ref_key("BWBR0005537#artikel=3:40")) in g


def test_verwijzing_naar_het_douanewetboek_landt_niet_in_de_eigen_wet() -> None:
    """Art. 2 lid 1 onderdeel t IW 1990 noemt "artikel 112, tweede lid, van het Douanewetboek"."""
    g, _ = _writer().build_graph(_echte_wet())
    bron = V.by_ref_key("BWBR0004770#artikel=2#lid=1#o=t")
    assert (bron, V.ns.verwijstNaar, V.by_ref_key("BWBR0004770#artikel=112")) not in g


def test_tekstuele_fallback_uitschakelbaar() -> None:
    writer = GraphDbWriter(
        url="http://graphdb:7200", repository="inning", vocab=V, tekstuele_refs=False
    )
    g, _ = writer.build_graph(_wet_met_losse_verwijzing())
    assert (None, V.ns.soort, Literal("tekstueel")) not in g


def test_named_graph_per_wet() -> None:
    # De graaf-IRI hangt aan het bwb-id (idempotente re-import per wet).
    assert str(V.graph("BWBR0000001")) == "urn:bwb:graph:BWBR0000001"


def test_serialiseert_naar_turtle() -> None:
    g, _ = _writer().build_graph(_kleine_wet())
    turtle = g.serialize(format="turtle")
    assert "bwb:" in turtle and "BWBR0000001" in turtle


# ------------------------------------------------------------- FTS-connector
class _StubResponse:
    def __init__(self, payload: dict | None = None) -> None:
        self._payload = payload or {}

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return self._payload


class _StubSession:
    """Minimale requests.Session-vervanger die SPARQL-calls opneemt.

    ``bestaande_config`` bepaalt het antwoord op de listConnectors-SELECT.
    """

    def __init__(self, bestaande_config: dict | None = None, rauw: str | None = None) -> None:
        self.updates: list[str] = []
        self._bestaand = bestaande_config
        # `rauw` bootst de GraphDB-versies na die géén JSON-config teruggeven maar
        # bijvoorbeeld alleen de connectornaam.
        self._rauw = rauw

    def post(self, url: str, *, data=None, **_kw) -> _StubResponse:
        data = data or {}
        if "query" in data:
            bindings = []
            if self._rauw is not None:
                bindings = [{"createString": {"value": self._rauw}}]
            elif self._bestaand is not None:
                bindings = [{"createString": {"value": json.dumps(self._bestaand)}}]
            return _StubResponse({"results": {"bindings": bindings}})
        self.updates.append(data["update"])
        return _StubResponse()


def _fts_writer(session: _StubSession) -> GraphDbWriter:
    return GraphDbWriter(url="http://graphdb:7200", repository="inning", vocab=V, session=session)


def test_fts_config_dekt_tekstvelden_en_typen() -> None:
    config = _fts_connector_config(V)
    assert str(V.klasse("Artikel")) in config["types"]
    assert str(V.klasse("Onderdeel")) in config["types"]
    # Het generieke Regeling-type (elke wet/regeling draagt het) i.p.v. Wet.
    assert str(V.klasse("Regeling")) in config["types"]
    assert str(V.klasse("Wet")) not in config["types"]
    veldnamen = {veld["fieldName"] for veld in config["fields"]}
    assert {"tekst", "titel", "citeertitel", "voetnoot", "definieertBegrip", "label"} <= veldnamen
    assert config["languages"] == ["nl", ""]
    assert config["analyzer"].endswith("DutchAnalyzer")


def test_ensure_fts_maakt_connector_aan_wanneer_afwezig() -> None:
    session = _StubSession(bestaande_config=None)
    _fts_writer(session).ensure_fts_connector()
    assert len(session.updates) == 1
    assert "createConnector" in session.updates[0]
    assert "DutchAnalyzer" in session.updates[0]


def test_ensure_fts_is_idempotent_bij_actuele_config() -> None:
    # GraphDB geeft de config terug aangevuld met defaults; dat mag geen
    # herindexering triggeren.
    bestaand = json.loads(json.dumps(_fts_connector_config(V)))
    bestaand["readonly"] = False
    for veld in bestaand["fields"]:
        veld["indexed"] = True
    session = _StubSession(bestaande_config=bestaand)
    _fts_writer(session).ensure_fts_connector()
    assert session.updates == []


def test_ensure_fts_hermaakt_wanneer_de_config_onleesbaar_is() -> None:
    """Onleesbare config betekent: we weten niet waarop hij indexeert – dus opnieuw bouwen.

    Dit gedrag is er na een echte storing gekomen. Bij de overgang naar de URN-namespace gaf
    listConnectors alleen de connectornaam terug; de code nam toen aan dat de config actueel was
    en liet de connector staan. Die bleef op de oude predicaten indexeren, waarna full-text
    zoeken stil nul treffers gaf – geen foutmelding, alleen lege antwoorden. Een herindexering
    van enkele seconden is dat risico niet waard.
    """
    session = _StubSession(rauw="bwb_tekst")
    _fts_writer(session).ensure_fts_connector()
    assert len(session.updates) == 2
    assert "dropConnector" in session.updates[0]
    assert "createConnector" in session.updates[1]


def test_ensure_fts_hermaakt_bij_gewijzigde_config() -> None:
    verouderd = _fts_connector_config(V)
    verouderd["fields"] = verouderd["fields"][:2]  # oude index met minder velden
    session = _StubSession(bestaande_config=verouderd)
    _fts_writer(session).ensure_fts_connector()
    assert len(session.updates) == 2
    assert "dropConnector" in session.updates[0]
    assert "createConnector" in session.updates[1]


def _bijlage_wet() -> Wet:
    return ToestandParser().parse(FIXTURES / "sample_bijlage.xml")


def test_bijlage_en_illustratie_nodes() -> None:
    wet = _bijlage_wet()
    g, summary = _writer().build_graph(wet)
    assert summary.bijlagen == 1
    assert summary.illustraties == 1
    # Bijlage-node met het gedeelde Citeerbaar-type + HEEFT_BIJLAGE vanaf de wet.
    bijlagen = list(g.subjects(RDF.type, V.ns.Bijlage))
    assert len(bijlagen) == 1
    bijlage = bijlagen[0]
    assert (bijlage, RDF.type, V.ns.Citeerbaar) in g
    assert (V.wet("BWBR0005537"), V.ns.heeftBijlage, bijlage) in g
    # De illustratie hangt via BEVAT_ILLUSTRATIE aan de tekstdrager (het lid).
    illustraties = list(g.subjects(RDF.type, V.ns.Illustratie))
    assert len(illustraties) == 1
    assert (illustraties[0], V.ns.naam, Literal("123954.png")) in g
    assert any(g.subjects(V.ns.bevatIllustratie, illustraties[0]))


def test_onderdeel_van_bijlage_krijgt_niet_de_regeling_iri() -> None:
    """`&bijlage=1&o=a` heeft geen artikel; de jci-sleutel zou dan de hele regeling zijn.

    Zo landden alle onderdelen van bijlage 1 van de Awb op `urn:bwb:BWBR0005537`, en weigerde de
    werkplek de hele regeling ("Dubbelzinnige bronnode").
    """
    g, _ = _writer().build_graph(_bijlage_wet())
    wet = V.wet("BWBR0005537")
    assert (wet, RDF.type, V.klasse("Onderdeel")) not in g
    assert (wet, V.ns.nummer, None) not in g
    bijlage = next(g.subjects(RDF.type, V.ns.Bijlage))
    onderdelen = list(g.objects(bijlage, V.ns.heeftOnderdeel))
    assert len(onderdelen) == 1
    assert onderdelen[0] != wet
    assert (onderdelen[0], V.ns.nummer, Literal("a.")) in g


def test_deel_op_de_regeling_iri_faalt_hard() -> None:
    wet = _bijlage_wet()
    batch, summary = collect(wet)
    batch.nodes["Onderdeel"][0]["ref_key"] = wet.bwb_id
    with pytest.raises(ValueError, match="IRI van de regeling"):
        _writer().build_graph(wet, verzameld=(batch, summary))


def test_ondertekenaar_iri_valt_over_wetten_samen() -> None:
    # De ondertekenaar krijgt een wet-overstijgende slug-IRI, niet een wet-lokale
    # by_id-IRI: dezelfde persoon in een andere wet valt samen op dezelfde node.
    g, _ = _writer().build_graph(_bijlage_wet())
    ondertekenaars = list(g.subjects(RDF.type, V.ns.Ondertekenaar))
    assert len(ondertekenaars) == 1
    verwacht = V.entiteit("ondertekenaar", "De Minister van Justitie, E. M. H. Hirsch Ballin")
    assert ondertekenaars[0] == verwacht
    assert (V.wet("BWBR0005537"), V.ns.ondertekendDoor, verwacht) in g


# ---------------------------------------------------------------------------
# Structuurcollisie: twee keer "afdeling 1" in verschillende hoofdstukken
# ---------------------------------------------------------------------------

def _wet_met_twee_keer_afdeling_1() -> Wet:
    """De vorm die de collisie veroorzaakte, nagebouwd uit de Invorderingswet.

    Daar was `urn:bwb:BWBR0004770:afdeling:1` tegelijk *Aansprakelijkheid* (hoofdstuk VI) en
    *Verhaalsrechten* (hoofdstuk IV): één node met drie labels, twee titels, twee ouders en de
    artikelen van beide afdelingen op één hoop.
    """
    def _afdeling(hoofdstuk: str, titel: str, artikelnr: str) -> Structuurdeel:
        return Structuurdeel(
            id=f"W#h{hoofdstuk}#a1",
            soort="afdeling",
            nummer="1",
            label="Afdeling 1",
            titel=titel,
            jci=f"jci1.3:c:BWBR0000001&hoofdstuk={hoofdstuk}&afdeling=1",
            artikelen=[
                Artikel(
                    id=f"W#art{artikelnr}",
                    nummer=artikelnr,
                    label=f"Artikel {artikelnr}",
                    tekst="x",
                    jci=f"jci1.3:c:BWBR0000001&hoofdstuk={hoofdstuk}&afdeling=1&artikel={artikelnr}",
                )
            ],
        )

    return Wet(
        bwb_id="BWBR0000001",
        citeertitel="Testwet",
        opschrift="Wet test",
        soort="wet",
        structuurdelen=[
            Structuurdeel(
                id="W#hIV", soort="hoofdstuk", nummer="IV", label="Hoofdstuk IV",
                titel="Bijzondere bepalingen",
                jci="jci1.3:c:BWBR0000001&hoofdstuk=IV",
                subdelen=[_afdeling("IV", "Verhaalsrechten", "10")],
            ),
            Structuurdeel(
                id="W#hVI", soort="hoofdstuk", nummer="VI", label="Hoofdstuk VI",
                titel="Aansprakelijkheid",
                jci="jci1.3:c:BWBR0000001&hoofdstuk=VI",
                subdelen=[_afdeling("VI", "Aansprakelijkheid", "36")],
            ),
        ],
    )


def test_gelijk_genummerde_afdelingen_blijven_gescheiden() -> None:
    """Zonder het pad in de sleutel vielen ze samen — met alle gevolgen van dien.

    De harde assertie is niet "er zijn twee nodes" maar **"geen structuurdeel heeft twee ouders"**:
    dat is precies wat er in de graaf te meten viel (16 van de 93 afdelingen) en wat een verkeerde
    inhoudsopgave oplevert.
    """
    g, _ = _writer().build_graph(_wet_met_twee_keer_afdeling_1())

    afd_iv = V.by_ref_key("BWBR0000001#hoofdstuk=IV#afdeling=1")
    afd_vi = V.by_ref_key("BWBR0000001#hoofdstuk=VI#afdeling=1")
    assert afd_iv != afd_vi
    assert (V.by_ref_key("BWBR0000001#hoofdstuk=IV"), V.ns.heeftAfdeling, afd_iv) in g
    assert (V.by_ref_key("BWBR0000001#hoofdstuk=VI"), V.ns.heeftAfdeling, afd_vi) in g

    # Elke afdeling houdt haar eigen titel en haar eigen artikel.
    assert (afd_iv, V.ns.titel, Literal("Verhaalsrechten", lang="nl")) in g
    assert (afd_vi, V.ns.titel, Literal("Aansprakelijkheid", lang="nl")) in g
    assert (afd_vi, V.ns.heeftArtikel, V.by_ref_key("BWBR0000001#artikel=36")) in g
    assert (afd_vi, V.ns.heeftArtikel, V.by_ref_key("BWBR0000001#artikel=10")) not in g

    # De eigenschap die in de graaf gemeten kan worden: één ouder per structuurdeel.
    for afdeling in (afd_iv, afd_vi):
        ouders = set(g.subjects(V.ns.heeftAfdeling, afdeling))
        assert len(ouders) == 1, f"{afdeling} heeft {len(ouders)} ouders"


def test_verwijzing_zonder_hoofdstuk_komt_toch_op_de_juiste_afdeling_uit() -> None:
    """De keerzijde van het pad in de sleutel, en waarom er een resolve-pas is.

    Een verwijzing schrijft vaak alleen `&afdeling=10.2.1` zonder het hoofdstuk erbij; in de graaf
    droeg ongeveer de helft van de 80 afdelingsverwijzingen het pad niet mee. Zonder deze pas zouden
    die na de sleutelwijziging allemaal naar een lege stub wijzen — een collisie ingeruild voor een
    breuk.

    Is de verwijzing wél ambigu (twee afdelingen met hetzelfde nummer), dan blijft ze bewust
    onopgelost: een open stub is eerlijker dan een gok.
    """
    wet = _wet_met_twee_keer_afdeling_1()
    # Eén afdeling hernummeren, zodat "afdeling 2" uniek is en de pas hem kan koppelen.
    wet.structuurdelen[0].subdelen[0].nummer = "2"
    wet.structuurdelen[0].subdelen[0].jci = "jci1.3:c:BWBR0000001&hoofdstuk=IV&afdeling=2"
    wet.structuurdelen[1].subdelen[0].artikelen[0].verwijzingen = [
        Verwijzing(
            soort=VerwijzingSoort.INTERN,
            tekst="afdeling 2",
            doel_bwb_id="BWBR0000001",
            doc="jci1.3:c:BWBR0000001&afdeling=2",
        )
    ]
    g, _ = _writer().build_graph(wet)

    bron = V.by_ref_key("BWBR0000001#artikel=36")
    doel = V.by_ref_key("BWBR0000001#hoofdstuk=IV#afdeling=2")
    assert (bron, V.ns.verwijstNaar, doel) in g
    # En niet naar de padloze stub.
    assert (bron, V.ns.verwijstNaar, V.by_ref_key("BWBR0000001#afdeling=2")) not in g


def test_verwijzing_met_pad_in_de_jci_matcht_rechtstreeks() -> None:
    """Draagt de verwijzing zélf het structuurpad, dan hoeft er niets geraden te worden.

    Dit ging in de eerste opzet mis: het doel werd met de PLATTE sleutel gebouwd
    (`jci_doel_ref_key`, alleen het laatste segment) terwijl het pad gewoon in de `doc` stond.
    `_koppel_structuurverwijzingen` moest daarna kiezen tussen tien "afdeling 2"-kandidaten en
    weigerde dat terecht — 45 verwijzingen belandden zo op een lege stub, met de informatie om het
    goed te doen binnen handbereik.

    De ambigue verwijzing (zónder pad) blijft het geval waarvoor die pas bestaat; deze test bewaakt
    dat hij er voor een ondubbelzinnige verwijzing niet aan te pas komt.
    """
    wet = _wet_met_twee_keer_afdeling_1()
    wet.structuurdelen[1].subdelen[0].artikelen[0].verwijzingen = [
        Verwijzing(
            soort=VerwijzingSoort.INTERN,
            tekst="afdeling 1 van hoofdstuk IV",
            doel_bwb_id="BWBR0000001",
            doc="jci1.3:c:BWBR0000001&hoofdstuk=IV&afdeling=1",
        )
    ]
    g, _ = _writer().build_graph(wet)

    bron = V.by_ref_key("BWBR0000001#artikel=36")
    assert (bron, V.ns.verwijstNaar, V.by_ref_key("BWBR0000001#hoofdstuk=IV#afdeling=1")) in g
    # Niet naar de afdeling 1 van het ándere hoofdstuk, en niet naar een padloze stub.
    assert (bron, V.ns.verwijstNaar, V.by_ref_key("BWBR0000001#hoofdstuk=VI#afdeling=1")) not in g
    assert (bron, V.ns.verwijstNaar, V.by_ref_key("BWBR0000001#afdeling=1")) not in g


# ---------------------------------------------------------------------------
# Cross-wet: een verwijzing die haar doel onvolledig aanduidt
# ---------------------------------------------------------------------------

def _wet_met_titeldeel(bwb_id: str = "BWBR0000002") -> Wet:
    """Een doelwet waarvan het titeldeel onder een hoofdstuk hangt.

    De jci van de node draagt het volledige pad (`&hoofdstuk=5&titeldeel=5.1`), zoals de BWB-bron
    dat doet; een verwijzing ernaartoe schrijft vaak alleen `&titeldeel=5.1`.
    """
    return Wet(
        bwb_id=bwb_id,
        citeertitel="Doelwet",
        opschrift="Doelwet",
        soort="wet",
        structuurdelen=[
            Structuurdeel(
                id="D#h5", soort="hoofdstuk", nummer="5", label="Hoofdstuk 5", titel="Rechtsgang",
                jci=f"jci1.3:c:{bwb_id}&hoofdstuk=5",
                subdelen=[
                    Structuurdeel(
                        id="D#h5#t5.1", soort="titeldeel", nummer="5.1", label="Titeldeel 5.1",
                        titel="Bezwaar en beroep",
                        jci=f"jci1.3:c:{bwb_id}&hoofdstuk=5&titeldeel=5.1",
                    )
                ],
            )
        ],
    )


def _wet_die_verwijst(doel_bwb: str = "BWBR0000002") -> Wet:
    """Een citerende wet met precies de verwijzing die vandaag op een lege node uitkomt."""
    return Wet(
        bwb_id="BWBR0000001",
        citeertitel="Bronwet",
        opschrift="Bronwet",
        soort="wet",
        losse_artikelen=[
            Artikel(
                id="B#art1", nummer="1", label="Artikel 1", tekst="x",
                jci="jci1.3:c:BWBR0000001&artikel=1",
                verwijzingen=[
                    Verwijzing(
                        soort=VerwijzingSoort.EXTERN,
                        tekst="titeldeel 5.1 van de Doelwet",
                        doel_bwb_id=doel_bwb,
                        doc=f"jci1.3:c:{doel_bwb}&titeldeel=5.1",
                    )
                ],
            )
        ],
    )


def test_cross_wet_verwijzing_zonder_pad_komt_op_de_juiste_node_uit() -> None:
    """Het geval dat per definitie niet op te lossen was tijdens één wet-import.

    De bron schrijft `&titeldeel=5.1`, de doelnode heet `#hoofdstuk=5#titeldeel=5.1`. Los je dat op
    tijdens de import van de CITERENDE wet, dan is de doelwet nog niet gezien en blijft de
    verwijzing op een lege node staan — 26 keer, live gemeten na de collisie-fix.

    De structuurindex wordt daarom over álle wetten van de run gebouwd, vóórdat er geschreven wordt.
    """
    doel_batch, _ = collect(_wet_met_titeldeel())
    bron_batch, bron_summary = collect(_wet_die_verwijst())
    index = structuurindex([doel_batch, bron_batch])

    g, _ = _writer().build_graph(
        _wet_die_verwijst(), verzameld=(bron_batch, bron_summary), structuurindex=index
    )

    bron = V.by_ref_key("BWBR0000001#artikel=1")
    assert (bron, V.ns.verwijstNaar, V.by_ref_key("BWBR0000002#hoofdstuk=5#titeldeel=5.1")) in g
    # En niet meer op de padloze stub.
    assert (bron, V.ns.verwijstNaar, V.by_ref_key("BWBR0000002#titeldeel=5.1")) not in g


def test_zonder_de_doelwet_blijft_het_een_open_stub() -> None:
    """Staat de doelwet niet in de run, dan is er niets om naar te wijzen — en dat is correct.

    Open-world: de doel-IRI krijgt inhoud zodra die wet wél wordt geïmporteerd. Een gok zou hier
    een verwijzing naar de verkeerde bepaling opleveren.
    """
    bron_batch, bron_summary = collect(_wet_die_verwijst())
    index = structuurindex([bron_batch])

    g, _ = _writer().build_graph(
        _wet_die_verwijst(), verzameld=(bron_batch, bron_summary), structuurindex=index
    )
    bron = V.by_ref_key("BWBR0000001#artikel=1")
    assert (bron, V.ns.verwijstNaar, V.by_ref_key("BWBR0000002#titeldeel=5.1")) in g


def test_een_echt_ambigue_verwijzing_blijft_onopgelost() -> None:
    """Twee gelijk genummerde afdelingen in de doelwet: de index neemt het nummer niet op.

    Dit is de guard tegen het terugsluipen van de collisie via een omweg. De verwijzing is hier
    zélf ambigu; een keuze maken zou schijnzekerheid zijn en precies de fout herhalen die de
    padsleutel net heeft opgeheven.
    """
    doel_batch, _ = collect(_wet_met_twee_keer_afdeling_1())
    index = structuurindex([doel_batch])
    assert "BWBR0000001#afdeling=1" not in index
    # En de index blijft hier zelfs helemaal leeg: de hoofdstukken dragen géén pad in hun sleutel
    # (`{bwb}#hoofdstuk=IV` ís de padloze vorm), dus daar valt niets op te lossen.
    assert index == {}


# ------------------------------------------------- graafwacht: is de graaf compleet?
class _GraafStub:
    """requests.Session-vervanger die de named-graph-SELECT beantwoordt.

    ``graven`` zijn de BWB-id's die als gevulde named graph in de repository staan; ``fout`` laat de
    SELECT klappen zoals GraphDB doet wanneer de repository niet bestaat.
    """

    def __init__(
        self,
        graven: list[str] | None = None,
        fout: Exception | None = None,
        tekens: int = 1000,
    ) -> None:
        self._graven = graven or []
        self._fout = fout
        self._tekens = tekens
        self.queries: list[str] = []

    def post(self, url: str, *, data=None, **_kw) -> _StubResponse:
        if self._fout is not None:
            raise self._fout
        self.queries.append(data["query"])
        bindings = [
            {
                "g": {"value": str(V.graph(b))},
                "tekens": {"value": str(self._tekens)},
                "wti": {"value": "1"},
            }
            for b in self._graven
        ]
        return _StubResponse({"results": {"bindings": bindings}})


def _graaf_writer(session: _GraafStub) -> GraphDbWriter:
    return GraphDbWriter(url="http://graphdb:7200", repository="inning", vocab=V, session=session)


def test_graaf_is_compleet_bij_alle_regelingen() -> None:
    session = _GraafStub(graven=["BWBR0004770", "BWBR0005537"])
    assert _graaf_writer(session).graaf_is_compleet(["BWBR0004770", "BWBR0005537"]) is True


def test_graaf_is_incompleet_wanneer_er_een_regeling_ontbreekt() -> None:
    session = _GraafStub(graven=["BWBR0004770"])
    assert _graaf_writer(session).graaf_is_compleet(["BWBR0004770", "BWBR0005537"]) is False


def test_graaf_is_incompleet_bij_een_lege_graaf() -> None:
    """De toestand ná een GraphDB-herstart: de repository bestaat, maar er staat niets in."""
    assert _graaf_writer(_GraafStub(graven=[])).graaf_is_compleet(["BWBR0004770"]) is False


def test_ontbrekende_repository_telt_als_incompleet_en_werpt_niet() -> None:
    """`Repository inning doesn't exist` is precies waarvoor de graafwacht bestaat.

    Een uitzondering hier zou de job rood maken zonder iets te herstellen, precies wanneer de graaf
    leeg is en hersteld moet worden.
    """
    session = _GraafStub(fout=requests.HTTPError("404 Repository inning doesn't exist"))
    assert _graaf_writer(session).graaf_is_compleet(["BWBR0004770"]) is False


def test_graph_zonder_tekst_telt_als_verlies() -> None:
    """Triples zonder wettekst: de oude peiling zag alleen dat de graph er was."""
    session = _GraafStub(graven=["BWBR0004770"], tekens=0)
    assert _graaf_writer(session).graaf_is_compleet(["BWBR0004770"]) is False


def test_graaf_stand_noemt_tekens_en_wti_per_regeling() -> None:
    session = _GraafStub(graven=["BWBR0004770"], tekens=42)
    stand = _graaf_writer(session).graaf_stand(["BWBR0004770", "BWBR0005537"])
    assert stand["BWBR0004770"] == Stand(tekens=42, wti=True)
    # Geen rij: geen graph, of een zonder tekst.
    assert stand["BWBR0005537"] == Stand()
    assert str(V.graph("BWBR0005537")) in session.queries[0]


def test_graaf_stand_geeft_een_fout_door() -> None:
    """De poort mag een onleesbare stand niet voor een lege graaf aanzien."""
    session = _GraafStub(fout=requests.HTTPError("503"))
    with pytest.raises(requests.HTTPError):
        _graaf_writer(session).graaf_stand(["BWBR0004770"])


# ------------------------------------------------- similarity-index
def test_similarity_config_indexeert_de_eigen_iri_ruimte() -> None:
    config = _similarity_index_config(V)
    assert config["name"] == "bwb_similarity"
    assert config["type"] == "text"
    assert f"<{V.ns}tekst>" in config["selectQuery"]
    assert f'STRSTARTS(STR(?documentID), "{V.base}")' in config["selectQuery"]
    # SemanticVectors kent `-dimension`, niet `-vectorsize`; zie de embeddings-runbook.
    assert "-dimension" in config["options"] and "-vectorsize" not in config["options"]


class _SimilarityStub:
    """Vervangt de REST-calls van de similarity-plugin."""

    def __init__(self, bestaand: list[str] | None = None, post_fout: Exception | None = None):
        self.aangemaakt: list[dict] = []
        self.gewist: list[dict] = []
        self._bestaand = bestaand or []
        self._post_fout = post_fout

    def get(self, url: str, **_kw) -> _StubResponse:
        return _StubResponse([{"name": n} for n in self._bestaand])

    def post(self, url: str, *, json=None, **_kw) -> _StubResponse:
        if self._post_fout is not None:
            raise self._post_fout
        self.aangemaakt.append(json)
        return _StubResponse()

    def delete(self, url: str, *, params=None, **_kw) -> _StubResponse:
        self.gewist.append(params)
        return _StubResponse()


def test_similarity_index_wordt_aangemaakt_wanneer_hij_ontbreekt() -> None:
    session = _SimilarityStub(bestaand=[])
    _graaf_writer(session).ensure_similarity_index()
    assert [c["name"] for c in session.aangemaakt] == ["bwb_similarity"]


def test_similarity_index_is_idempotent() -> None:
    session = _SimilarityStub(bestaand=["bwb_similarity"])
    _graaf_writer(session).ensure_similarity_index()
    assert session.aangemaakt == []


def test_similarity_index_wordt_herbouwd_als_er_een_wet_bijkwam() -> None:
    session = _SimilarityStub(bestaand=["bwb_similarity"])
    _graaf_writer(session).ensure_similarity_index(herbouw=True)
    assert session.gewist == [{"name": "bwb_similarity"}]
    assert [c["name"] for c in session.aangemaakt] == ["bwb_similarity"]


def test_herbouwen_zonder_bestaande_index_wist_niets() -> None:
    session = _SimilarityStub(bestaand=[])
    _graaf_writer(session).ensure_similarity_index(herbouw=True)
    assert session.gewist == [] and len(session.aangemaakt) == 1


def test_falende_similarity_index_maakt_de_import_niet_rood() -> None:
    """De wettekst staat dan al in de graaf; alleen semantic_search degradeert."""
    session = _SimilarityStub(bestaand=[], post_fout=requests.HTTPError("500"))
    _graaf_writer(session).ensure_similarity_index()  # werpt niet


# --- vindplaats en inBepaling: de naam en de bepaling uit de echte boom ---------------------------


def _vindplaats(g, iri) -> str:
    return str(g.value(iri, V.ns.vindplaats))


def test_een_wet_krijgt_dezelfde_vindplaats_als_bronmodel() -> None:
    """Voor een wet zegt de IRI genoeg; `bronmodel.vindplaats` en de importer moeten dan hetzelfde
    zeggen, anders noemen werkplek en graaf dezelfde bepaling anders."""
    wet = _kleine_wet()
    lid1 = wet.structuurdelen[0].artikelen[0].leden[0]
    lid1.onderdelen.append(Onderdeel(id="W#a1#l1#o-a", nummer="a.", tekst="x", jci="jci1.3:c:BWBR0000001&artikel=1&lid=1&o=a",
                                     subonderdelen=[Onderdeel(id="W#a1#l1#o-a-1", nummer="1°", tekst="y",
                                                              jci="jci1.3:c:BWBR0000001&artikel=1&lid=1&o=a&o=1°")]))
    g, _ = _writer().build_graph(wet)
    art1, art2 = V.by_ref_key("BWBR0000001#artikel=1"), V.by_ref_key("BWBR0000001#artikel=2")
    assert _vindplaats(g, art1) == "Artikel 1"
    vindplaatsen = {_vindplaats(g, s) for s in g.subjects(RDF.type, V.klasse("Onderdeel"))}
    assert vindplaatsen == {"Artikel 2, onderdeel a", "Artikel 1, lid 1, onderdeel a",
                            "Artikel 1, lid 1, onderdeel a, 1°"}
    # Elk onderdeel kent zijn bepaling: het lid of het artikel, ook een genest onderdeel.
    for onderdeel in g.subjects(RDF.type, V.klasse("Onderdeel")):
        bepaling = g.value(onderdeel, V.ns.inBepaling)
        assert (bepaling, RDF.type, V.klasse("Lid")) in g or bepaling == art2


def test_een_onderdeel_van_een_divisie_heet_naar_zijn_echte_plek() -> None:
    """De Leidraad: een onderdeel in divisie 1.1 draagt een jci op `artikel=1`, dus de IRI zegt
    "artikel 1". De vindplaats en de bepaling komen uit de boom: divisie 1.1. Een ongenummerd
    opsommingsteken ("–") heeft geen eigen naam: het heet zoals de divisie, en telt voor haar."""
    wet = _kleine_circulaire()
    sub = wet.divisies[0].subdivisies[0]
    sub.onderdelen += [
        Onderdeel(id="C#d1.1#o-d", nummer="d.", tekst="genummerd", jci="jci1.3:c:BWBR0099999&artikel=1&o=d"),
        Onderdeel(id="C#d1.1#o-streep", nummer="–", tekst="opsommingsteken"),
    ]
    g, _ = _writer().build_graph(wet)
    top, subdivisie = V.by_ref_key("BWBR0099999#artikel=1"), V.by_ref_key("BWBR0099999#artikel=1.1")
    assert (_vindplaats(g, top), _vindplaats(g, subdivisie)) == ("Artikel 1", "Artikel 1.1")
    genummerd = V.by_ref_key("BWBR0099999#artikel=1#o=d")
    assert _vindplaats(g, genummerd) == "Artikel 1.1, onderdeel d"
    assert g.value(genummerd, V.ns.inBepaling) == subdivisie
    streep = V.by_id("BWBR0099999", "C#d1.1#o-streep")
    assert _vindplaats(g, streep) == "Artikel 1.1"
    assert g.value(streep, V.ns.inBepaling) == subdivisie


@pytest.mark.parametrize("nummer, verwacht", [("a.", "a"), ("1.", "1"), ("1°", "1°"), ("–", ""), ("", ""), (" • ", "")])
def test_nummer_van(nummer, verwacht) -> None:
    from app.collect import nummer_van

    assert nummer_van(nummer) == verwacht


def test_de_regeling_draagt_een_inhoudshash() -> None:
    """De api cachet de bronboom op deze hash (F4): dezelfde inhoud geeft dezelfde hash, andere tekst een andere."""
    from rdflib import Literal

    g, _ = _writer().build_graph(_kleine_wet())
    hashes = list(g.objects(None, V.ns.inhoudHash))
    assert len(hashes) == 1 and len(str(hashes[0])) == 64
    assert list(_writer().build_graph(_kleine_wet())[0].objects(None, V.ns.inhoudHash)) == hashes
    wet = _kleine_wet()
    wet.citeertitel += " (anders)"
    assert list(_writer().build_graph(wet)[0].objects(None, V.ns.inhoudHash)) != hashes
    assert isinstance(hashes[0], Literal)


def test_brondata_per_artikel_in_de_graaf() -> None:
    """Dossier (meerwaardig), inwerkingtredingsbron en opmerking komen als `bwb:`-predicaten op het artikel."""
    g, _ = _writer().build_graph(ToestandParser().parse(FIXTURES / "brondata_iw1990.xml"))
    art9 = URIRef("urn:bwb:BWBR0004770:artikel:9")
    art7d = URIRef("urn:bwb:BWBR0004770:artikel:7d")
    assert {str(o) for o in g.objects(art9, V.ns.dossier)} == {"35910"}
    assert {str(o) for o in g.objects(art7d, V.ns.dossier)} == {"35303", "36735"}
    assert str(g.value(art9, V.ns.inwerkingtredingsbron)) == "Stb.2026-119"
    assert "overgangsrecht" in str(g.value(art9, V.ns.opmerking))
    assert str(g.value(art9, V.ns.labelId)) == "2910654"


@pytest.mark.parametrize("wet", [_echte_wet, lambda: replace(_kleine_circulaire(), geldig_vanaf="2026-07-01")])
def test_elke_citeerbare_node_heeft_een_weg_naar_de_wettekst(wet) -> None:
    """Elke citeerbare node heeft een vindplaats-URL (`bwb:bronUrl`): de jci waar de bron er een toekent, anders het
    anker op de toestandspagina. Daarop rust de herleidbaarheid van een markering, begrip of afleidingsregel naar de
    wettekst (regels herleidbaar, 20 nov 2026); op acceptatie heeft elke citeerbare node er een."""
    g, _ = _writer().build_graph(wet())
    citeerbaar = set(g.subjects(RDF.type, V.klasse("Citeerbaar")))
    assert citeerbaar
    zonder = [s for s in citeerbaar if not list(g.objects(s, V.ns.bronUrl))]
    assert zonder == []


def test_een_mislukte_put_noemt_de_melding_van_graphdb() -> None:
    """Zonder de melding van GraphDB zei de log alleen "400 Client Error" (acceptatie 29 nov 2026)."""
    import requests

    class _Fout:
        ok, status_code, text = False, 400, "  MALFORMED DATA: Illegal character in IRI  " + "x" * 2000

    class _Sessie:
        def put(self, *_a, **_kw):
            return _Fout()

    writer = GraphDbWriter(url="http://graphdb:7200", repository="inning", vocab=V, session=_Sessie())
    g, _ = writer.build_graph(_kleine_wet())
    with pytest.raises(requests.HTTPError) as fout:
        writer._put_graph(V.graph("BWBR0000001"), g)
    melding = str(fout.value)
    assert "HTTP 400" in melding and "MALFORMED DATA: Illegal character in IRI" in melding
    assert "urn:bwb:graph:BWBR0000001" in melding and len(melding) < 700
