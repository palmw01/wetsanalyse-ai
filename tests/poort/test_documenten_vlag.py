"""De proefvlag `documenten` (ADR-019 D10): standaard uit, alleen op acceptatie aan.

Eigen documenten kunnen persoonsgegevens bevatten, en de virusscan (K6: verplicht vóór productie) staat apart. Een
productie-deploy mag de vlag dus niet aanzetten. Dezelfde keten als de andere proefvlaggen: de bicep-default, de env van
de api uit de parameter, `gen-deploy.py`, de vaste acceptatie-conditie in `azure-infra.yml` (`scripts/acceptatievlaggen.py`)
en de guard in `poort.yml`. Alleen de standaardbibliotheek.
"""
from __future__ import annotations

import re

from routeboek import WORTEL

BICEP = (WORTEL / "deploy/azure/main.bicep").read_text("utf-8")
INFRA = (WORTEL / ".github/workflows/azure-infra.yml").read_text("utf-8")
POORT = (WORTEL / ".github/workflows/poort.yml").read_text("utf-8")
GEN = (WORTEL / "deploy/azure/gen-deploy.py").read_text("utf-8")
VLAGGEN = (WORTEL / "scripts/acceptatievlaggen.py").read_text("utf-8")
CONFIG = (WORTEL / "api/app/config.py").read_text("utf-8")
GRAPH_QA_CONFIG = (WORTEL / "tools/graph-qa/agent/config.py").read_text("utf-8")


def test_de_bicep_zet_hem_standaard_uit_en_alleen_bij_de_api():
    assert re.search(r"^param documenten bool = false$", BICEP, re.M)
    regels = re.findall(r".*name: 'DOCUMENTEN'.*", BICEP)
    assert len(regels) == 2 and all("value: documenten ? 'true' : 'false'" in r for r in regels)
    # De ene regel staat in de env van de api, naast de werkplaats; de andere in die van graph-qa (fase 2), naast
    # SKILL_REGELS. De eval-job krijgt hem niet: die heeft geen gebruiker en dus geen documenten.
    plekken = [m.start() for m in re.finditer(r"\{ name: 'DOCUMENTEN'", BICEP)]
    api = BICEP.index("{ name: 'WERKPLAATS'")
    assert abs(plekken[0] - api) < 200
    graph_qa = BICEP.index("{ name: 'SKILL_REGELS'")
    assert 0 < plekken[1] - graph_qa < 300


def test_alleen_acceptatie_zet_hem_aan_in_beide_takken():
    regel = '[ "${{ inputs.omgeving }}" = "acceptatie" ] && args+=(--documenten)'
    assert INFRA.count(regel) == 2  # wat-if en uitrollen valideren dezelfde template
    assert '"--documenten"' in VLAGGEN
    assert '(args.documenten, "documenten")' in GEN


def test_de_poort_bewaakt_de_bicep():
    assert "param documenten bool = (\\w+)" in POORT and "name: 'DOCUMENTEN'" in POORT


def test_de_api_leest_de_vlag_en_staat_zonder_uit():
    assert 'os.environ.get("DOCUMENTEN", "").lower() in {"1", "true"}' in CONFIG


def test_graph_qa_leest_de_vlag_en_staat_zonder_uit():
    assert '"documenten": e.get("DOCUMENTEN")' in GRAPH_QA_CONFIG
    assert re.search(r"^    documenten: bool = False$", GRAPH_QA_CONFIG, re.M)
