"""Kruistest: de ketenset zonder model (X0b) en de herkenning (X1a) op de graaf die de importer echt schrijft.

Plan kennis en retrieval, *Wat verder bij een toptoepassing hoort*: een wijziging aan de importer of het bronmodel die een
schakel breekt, moet rood worden in de poort. Zonder netwerk: de importer (`tools/bwb-import`) zet zijn eigen
XML-fixtures om in RDF (`GraphDbWriter.build_graph`, dezelfde code als de import, zonder HTTP), rdflib voert de echte
queries van graph-qa uit, en `eval.bronketen` voert de aanroepen uit en scoort ze zoals de meting tegen acceptatie.

Twee dingen worden zo samen getoetst:

- **De schakels** die de graaf draagt: verwijst naar (uit en in), berust op (WTI), gewijzigd door (brondata) en de
  beleidsregel die een wetsartikel uitwerkt. Breekt een predicaat, een IRI-vorm of een query, dan is een schakel
  `gemist`.
- **X1a tegen de importer**: elke verwijzing die de importer in zijn eigen tekst koppelt en waarvan de naam bekend is,
  koppelt de herkenning voor documenten (`bronmodel.wetsverwijzingen`) aan dezelfde bronnode. Zo blijft *noemt* in een
  document naar dezelfde knoop wijzen als *verwijst naar* in de wet.

Deze test leest buiten graph-qa (`WORTEL / "tools"`), dus `scripts/kruistests.sh` draait hem bij elke wijziging aan code,
ook als alleen de importer of het bronmodel verandert; de snelle poort draait hem ook bij een wijziging aan de importer.
"""
from __future__ import annotations

import json
import sys
from functools import cache

import pytest

from agent import tools
from eval import bronketen
from eval.wortel import WORTEL
from tests.fakes import make_settings

rdflib = pytest.importorskip("rdflib", reason="rdflib is een dev-only afhankelijkheid")
from rdflib import Dataset, URIRef  # noqa: E402

# rdflib meldt per triple dat `Dataset.default_context` verouderd is; dat zegt niets over deze test.
pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")

IMPORTER = WORTEL / "tools" / "bwb-import"
FIXTURES = IMPORTER / "tests" / "fixtures"
#: Per fixture de toestand die de importer schrijft; de WTI hoort bij de Invorderingswet (grondslagen).
TOESTANDEN = ("verwijzing_iw1990.xml", "brondata_iw1990.xml", "slottekst_leidraad.xml", "verwijzing_awir.xml",
              "verwijzing_ur_awir.xml", "slottekst_awr.xml")
WTI = {"brondata_iw1990.xml": "sample_wti.xml"}


def _schakel(van, naar, verbinding, tool, args, **extra):
    return {"van": van, "naar": naar, "verbinding": verbinding, "label": naar, "aanroepen": [{"tool": tool, "args": args}],
            **extra}


#: De ketens die de fixtures dragen, in het formaat van `docs/lex-bench/bronketen/set.json`. Elke soort verbinding die
#: uit de graaf komt, staat er minstens één keer in.
KETENSET = {"versie": "kruistest-importer-1", "casussen": [
    {"casus_id": "KR-01", "soort": "delegatie", "schakels": [
        _schakel("urn:bwb:BWBR0004770", "urn:bwb:BWBR0002320", "berust_op", "grondslagen", {"bwb_id": "BWBR0004770"})]},
    {"casus_id": "KR-02", "soort": "beleidsregel", "schakels": [
        # De Leidraad werkt art. 48a Iw uit: de verwijzing vanuit de beleidsregel naar het wetsartikel.
        _schakel("urn:bwb:BWBR0024096:artikel:48a", "urn:bwb:BWBR0004770:artikel:48a", "werkt_uit_gepubliceerd",
                 "follow_verwijzingen", {"bwb_id": "BWBR0024096", "artikel": "48a"})]},
    {"casus_id": "KR-03", "soort": "delegatie", "schakels": [
        # Inkomend: welke bepaling van de Uitvoeringsregeling verwijst naar art. 9 Awir (het patroon van BK-20).
        _schakel("urn:bwb:BWBR0018472:artikel:9", "urn:bwb:BWBR0019237:artikel:3", "verwijst_naar",
                 "verwijst_naar_deze", {"bwb_id": "BWBR0018472", "artikel": "9"}),
        # Uitgaand, naar een regeling buiten de fixtures.
        _schakel("urn:bwb:BWBR0018472:artikel:9", "urn:bwb:BWBR0011823:artikel:8", "verwijst_naar",
                 "follow_verwijzingen", {"bwb_id": "BWBR0018472", "artikel": "9"})]},
    {"casus_id": "KR-04", "soort": "peildatum", "schakels": [
        _schakel("urn:bwb:BWBR0004770:artikel:2", "urn:bwb:BWBR0002320:artikel:1", "verwijst_naar",
                 "follow_verwijzingen", {"bwb_id": "BWBR0004770", "artikel": "2"}),
        # Binnen de wet, op het niveau van het onderdeel (verwijzingen hangen aan het lid).
        _schakel("urn:bwb:BWBR0004770:artikel:5", "urn:bwb:BWBR0004770:artikel:2:lid:1:o:i", "verwijst_naar",
                 "follow_verwijzingen", {"bwb_id": "BWBR0004770", "artikel": "5"}),
        _schakel("urn:bwb:BWBR0004770:artikel:2", "urn:bwb:BWBR0004770:artikel:5:lid:2", "verwijst_naar",
                 "verwijst_naar_deze", {"bwb_id": "BWBR0004770", "artikel": "2"})]},
    {"casus_id": "KR-05", "soort": "vervallen", "schakels": [
        # De laatste wijziging van een artikel en haar Kamerdossier, uit de brondata.
        _schakel("urn:bwb:BWBR0004770:artikel:25", "Stb.2025-431", "gewijzigd_door", "geldigheid",
                 {"bwb_id": "BWBR0004770", "artikel": "25"}, kenmerk="36735")]},
]}


class RdflibGraaf:
    """Voert de query uit op een rdflib-dataset en geeft hem terug zoals de MCP van GraphDB: SPARQL-TSV."""

    def __init__(self, ds: Dataset) -> None:
        self.ds = ds

    def sparql(self, query: str) -> str:
        res = self.ds.query(query)
        regels = ["\t".join("?" + str(v) for v in res.vars)]
        for rij in res:
            regels.append("\t".join("" if w is None else f"<{w}>" if isinstance(w, URIRef)
                                    else json.dumps(str(w), ensure_ascii=False) for w in rij))
        return "\n".join(regels)


def importer_modules(*namen: str) -> list:
    """De modules van de importer (`app.<naam>`), los van een ander pakket `app` dat de suite al laadde (de api heet
    ook zo): `app*` gaat even uit `sys.modules`, en daarna komt de oude stand terug."""
    import importlib

    oud = {k: v for k, v in sys.modules.items() if k == "app" or k.startswith("app.")}
    for k in oud:
        del sys.modules[k]
    sys.path.insert(0, str(IMPORTER))
    try:
        return [importlib.import_module(f"app.{n}") for n in namen]
    finally:
        sys.path.remove(str(IMPORTER))
        for k in [k for k in sys.modules if k == "app" or k.startswith("app.")]:
            del sys.modules[k]
        sys.modules.update(oud)


@cache
def _importer():
    from bronmodel.bwb.parser import ToestandParser

    writer, vocab, wti = importer_modules("graphdb_writer", "rdf_vocab", "wti_parser")
    return (writer.GraphDbWriter(url="http://niet-gebruikt", repository="inning", vocab=vocab.Vocab()), ToestandParser(),
            wti.WtiParser())


@cache
def _grafen() -> tuple:
    """Per fixture de graaf die de importer schrijft (zonder HTTP)."""
    writer, parser, wti = _importer()
    uit = []
    for naam in TOESTANDEN:
        wet = parser.parse(FIXTURES / naam)
        info = wti.parse(FIXTURES / WTI[naam]) if naam in WTI else None
        uit.append((wet.bwb_id, writer.build_graph(wet, info)[0]))
    return tuple(uit)


@pytest.fixture(scope="module")
def graaf() -> RdflibGraaf:
    ds = Dataset(default_union=True)
    for bwb_id, g in _grafen():
        named = ds.graph(URIRef(f"urn:bwb:graph:{bwb_id}"))
        for t in g:
            named.add(t)
    return RdflibGraaf(ds)


@pytest.fixture(scope="module")
def uitslagen(graaf):
    settings = make_settings()
    opname = bronketen.voer_uit(KETENSET, lambda tool, args: tools.dispatch(tool, graaf, args, settings), wacht=0)
    return bronketen.scoor(KETENSET, opname)


def test_elke_schakel_die_de_importer_schrijft_is_te_leggen(uitslagen):
    mis = [f"{c['casus_id']}.{s['nr']} {s['verbinding']} → {s['naar']}: {s['uitkomst']} {s.get('reden', '')}".strip()
           for c in uitslagen["casussen"] for s in c["schakels"] if s["uitkomst"] != "bereikt"]
    assert not mis, "de graaf van de importer draagt deze schakels niet meer:\n" + "\n".join(mis)
    assert uitslagen["totaal"]["volledig_pad"] == len(KETENSET["casussen"])


def test_de_set_dekt_elke_verbinding_uit_de_graaf():
    verbindingen = {s["verbinding"] for c in KETENSET["casussen"] for s in c["schakels"]}
    assert verbindingen == {"berust_op", "verwijst_naar", "werkt_uit_gepubliceerd", "gewijzigd_door"}
    gebruikt = {a["tool"] for c in KETENSET["casussen"] for s in c["schakels"] for a in s["aanroepen"]}
    assert gebruikt <= {t["name"] for t in tools.TOOLS}


def test_de_tools_van_de_ketenset_tegen_acceptatie_staan_hier_ook():
    """De graaftools die de echte ketenset gebruikt (zonder connector, document of tekst die rdflib niet kent), toetst
    deze kruistest allemaal: een nieuwe graaftool in de set hoort hier een schakel te krijgen."""
    echt = bronketen.laad_set()
    graaftools = {"grondslagen", "verwijst_naar_deze", "follow_verwijzingen", "geldigheid"}
    in_set = {a["tool"] for c in echt["casussen"] for s in c["schakels"] for a in s["aanroepen"]} & graaftools
    hier = {a["tool"] for c in KETENSET["casussen"] for s in c["schakels"] for a in s["aanroepen"]}
    assert in_set <= hier


# --- X1a: de herkenning in documenten wijst dezelfde knoop aan als de importer ---------------------------------------

#: De regelingen die de fixtures noemen, met de citeertitel zoals de graaf haar kent: de namen die de api uit de graaf
#: haalt (`document_verwijzingen`). Een naam die hier niet staat, herkent X1a terecht zonder BWB-id.
NAMEN = (
    ("BWBR0002320", "Algemene wet inzake rijksbelastingen", ("AWR",)),
    ("BWBR0023746", "Algemene douanewet", ()),
    ("BWBR0010480", "Rijkswet instelling exclusieve economische zone", ()),
    ("BWBR0004770", "Invorderingswet 1990", ("IW 1990",)),
    ("BWBR0018472", "Algemene wet inkomensafhankelijke regelingen", ("Awir",)),
    ("BWBR0005537", "Algemene wet bestuursrecht", ("Awb",)),
    ("BWBR0011823", "Vreemdelingenwet 2000", ()),
    ("BWBR0011353", "Wet inkomstenbelasting 2001", ("Wet IB 2001",)),
    ("BWBR0002226", "Successiewet 1956", ()),
    ("BWBR0034306", "Besluit basisregistratie personen", ()),
    ("BWBR0033715", "Wet basisregistratie personen", ()),
    ("BWBR0002471", "Wet op de loonbelasting 1964", ()),
    ("BWBR0018450", "Zorgverzekeringswet", ()),
    ("BWBR0002448", "Algemene termijnenwet", ()),
)
_VERWIJZINGEN = """PREFIX bwb: <urn:bwb-ns:>
SELECT ?anker ?naar ?soort WHERE { ?v bwb:ankerTekst ?anker ; bwb:naar ?naar ; bwb:doelSoort ?soort }"""


def _koppelingen() -> list[tuple[str, str, str]]:
    return sorted({(str(a), str(n), str(s)) for _, g in _grafen() for a, n, s in g.query(_VERWIJZINGEN)})


def test_x1a_koppelt_een_verwijzing_aan_dezelfde_bronnode_als_de_importer():
    from bronmodel import wetsverwijzingen as wv

    namen = wv.Namen([wv.Regeling(b, t, a) for b, t, a in NAMEN])
    vergeleken, anders = 0, []
    for anker, naar, soort in _koppelingen():
        if soort not in {"artikel", "wet"}:
            continue  # een hoofdstuk of onderdeel kent X1a niet als eigen knoop: het wijst de regeling aan
        # Een artikel alleen tegen een artikel: een anker uit een opsomming ("4.16, eerste lid, van de Wet IB 2001", het
        # woord "artikelen" stond eerder) leest X1a los als een vermelding van de regeling, en dat is juist.
        gevonden = [v for v in wv.herken(anker, namen)
                    if v.bwb_id and (soort == "wet" or v.soort == wv.ARTIKEL)]
        if not gevonden:
            continue  # een naam die de graaf niet kent, of "van die wet": X1a raadt niet
        vergeleken += 1
        iri = gevonden[0].artikel_iri if soort == "artikel" else gevonden[0].bron_iri
        if iri != naar:
            anders.append(f"{anker!r}: importer {naar}, X1a {iri}")
    assert not anders, "X1a en de importer wijzen een andere knoop aan:\n" + "\n".join(anders)
    assert vergeleken >= 20, f"te weinig verwijzingen vergeleken ({vergeleken}): klopt de fixture nog?"


def test_x1a_herkent_elke_regeling_bij_haar_naam_met_het_bwb_id_van_de_importer():
    from bronmodel import wetsverwijzingen as wv

    namen = wv.Namen([wv.Regeling(b, t, a) for b, t, a in NAMEN])
    wetten = [(a, n) for a, n, s in _koppelingen() if s == "wet" and namen.bwb(a)]
    assert wetten, "geen verwijzing naar een regeling bij naam in de fixtures"
    for anker, naar in wetten:
        assert f"urn:bwb:{namen.bwb(anker)}" == naar, anker
