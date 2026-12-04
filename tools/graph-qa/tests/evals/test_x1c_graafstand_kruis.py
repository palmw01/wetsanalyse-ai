"""Kruistest X1c: ziet de api een graafimport aan de graaf die de importer schrijft?

Plan kennis en retrieval, *Wat verder bij een toptoepassing hoort*, actualiteit: na elke import van de graaf toetst de
api de verwijzingen in de documenten en de kennisbank opnieuw (X1c). Dat zit in `api/app/document_verwijzingen.py`: elk
document onthoudt de graafstand (een hash over de regelingen en hun `toestandUrl`, uit `_regelingen_query`), en de
bewaartaak (`herken_open`, in `documenten_store.lus`) toetst opnieuw als die afwijkt. De api-tests toetsen dat met een
nagebootste lijst regelingen; deze test toetst de schakel ertussen: de query van de api, uitgevoerd op de RDF die de
importer echt schrijft, vindt elke regeling met haar citeertitel, en een andere toestand geeft een andere stand.

De api en de importer heten allebei `app`, dus de query komt uit de broncode van de api (`ast`), niet uit een import.
Geen netwerk; de test leest buiten graph-qa, dus `scripts/kruistests.sh` draait hem bij elke wijziging aan code.
"""
from __future__ import annotations

import ast
import hashlib
import importlib
import sys
from functools import cache

import pytest

from eval.wortel import WORTEL

rdflib = pytest.importorskip("rdflib", reason="rdflib is een dev-only afhankelijkheid")
from rdflib import Dataset, URIRef  # noqa: E402

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")

API_BRON = WORTEL / "api" / "app" / "document_verwijzingen.py"
IMPORTER = WORTEL / "tools" / "bwb-import"
FIXTURES = IMPORTER / "tests" / "fixtures"
IW = "BWBR0004770"
#: Twee toestanden van de Invorderingswet (1 januari en 1 oktober 2026) en een andere regeling.
OUD, NIEUW, ANDER = "sample_toestand.xml", "verwijzing_iw1990.xml", "verwijzing_awir.xml"


@cache
def _api_query() -> str:
    """`_regelingen_query()` van de api, uitgevoerd uit zijn broncode met `_PREFIX` erbij."""
    boom = ast.parse(API_BRON.read_text(encoding="utf-8"))
    delen = [n for n in boom.body if (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "_PREFIX" for t in n.targets))
             or (isinstance(n, ast.FunctionDef) and n.name == "_regelingen_query")]
    assert len(delen) == 2, "de api heeft geen _PREFIX of _regelingen_query meer: pas deze kruistest aan"
    ns: dict = {}
    exec(compile(ast.Module(body=delen, type_ignores=[]), str(API_BRON), "exec"), ns)  # noqa: S102 – eigen broncode
    return ns["_regelingen_query"]()


def _importer_modules(*namen: str) -> list:
    """De modules van de importer (`app.<naam>`), los van een ander pakket `app` dat de suite al laadde (de api heet
    ook zo): `app*` gaat even uit `sys.modules`, en daarna komt de oude stand terug."""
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
def _graaf(*toestanden: str) -> Dataset:
    from bronmodel.bwb.parser import ToestandParser

    schrijver, vocab = _importer_modules("graphdb_writer", "rdf_vocab")
    writer = schrijver.GraphDbWriter(url="http://niet-gebruikt", repository="inning", vocab=vocab.Vocab())
    ds = Dataset(default_union=True)
    for naam in toestanden:
        wet = ToestandParser().parse(FIXTURES / naam)
        named = ds.graph(URIRef(f"urn:bwb:graph:{wet.bwb_id}"))  # per wet een named graph, zoals de import (PUT)
        named.remove((None, None, None))
        for t in writer.build_graph(wet)[0]:
            named.add(t)
    return ds


#: rdflib geeft een fout op `GROUP_CONCAT` over een variabele die nergens gebonden is (een regeling zonder afkorting);
#: GraphDB geeft dan "". De afkortingen tellen niet mee in de graafstand, dus de test laat alleen dat aggregaat weg.
_AFKORTINGEN = '(GROUP_CONCAT(DISTINCT ?a; separator="|") AS ?afkortingen) '


def _rijen(ds: Dataset) -> dict[str, dict[str, str]]:
    query = _api_query()
    assert _AFKORTINGEN in query, "de query van de api is veranderd: pas deze kruistest aan"
    return {str(r["r"]): {k: str(r[k]) if r[k] is not None else "" for k in ("citeertitel", "toestand")}
            for r in ds.query(query.replace(_AFKORTINGEN, ""))}


def _stand(rijen: dict[str, dict[str, str]]) -> str:
    """Dezelfde rekenregel als `graafstand_uit` van de api: de hash over regeling|toestand."""
    return hashlib.sha256("\n".join(sorted(f"{r}|{v['toestand']}" for r, v in rijen.items())).encode()).hexdigest()


def test_de_query_van_de_api_vindt_elke_regeling_die_de_importer_schrijft():
    rijen = _rijen(_graaf(NIEUW, ANDER))
    assert set(rijen) == {f"urn:bwb:{IW}", "urn:bwb:BWBR0018472"}
    for iri, rij in rijen.items():
        assert rij["citeertitel"], f"{iri}: geen citeertitel, dan herkent X1a de naam niet"
        assert rij["toestand"], f"{iri}: geen toestandUrl, dan ziet X1c geen import"


def test_een_nieuwe_toestand_geeft_een_andere_graafstand():
    oud, nieuw = _rijen(_graaf(OUD, ANDER)), _rijen(_graaf(NIEUW, ANDER))
    assert oud[f"urn:bwb:{IW}"]["toestand"] != nieuw[f"urn:bwb:{IW}"]["toestand"]
    assert _stand(oud) != _stand(nieuw)


def test_dezelfde_toestand_opnieuw_importeren_geeft_dezelfde_graafstand():
    """De graafwacht zet na verlies dezelfde toestanden terug: dan hoeft er niets opnieuw getoetst te worden."""
    assert _stand(_rijen(_graaf(NIEUW, ANDER))) == _stand(_rijen(_graaf(ANDER, NIEUW)))


def test_de_rekenregel_is_die_van_de_api():
    bron = API_BRON.read_text(encoding="utf-8")
    assert 'toestanden = sorted(f"{r[\'r\']}|{r.get(\'toestand\') or \'\'}" for r in rijen)' in bron
    assert 'hashlib.sha256("\\n".join(toestanden).encode())' in bron
