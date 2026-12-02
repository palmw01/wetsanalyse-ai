"""De virusscan van eigen documenten (ADR-019 D6.3, plan fase 4, stap 4b): clamd als interne app, alleen op acceptatie.

Dezelfde keten als de andere proefvlaggen: de bicep-default, de env van de api uit de parameter, `gen-deploy.py`, de
vaste acceptatie-conditie in `azure-infra.yml` (`scripts/acceptatievlaggen.py`) en de guard in `poort.yml`. Daarbij:
clamd staat nooit naar buiten open, en de uitrolpoort wacht op hem waar hij bestaat. Alleen de standaardbibliotheek.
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
CLAMAV = BICEP.partition("resource clamavApp ")[2].partition("\nresource ")[0]


def test_de_bicep_zet_hem_standaard_uit_en_geeft_alleen_de_api_het_adres():
    assert re.search(r"^param virusscan bool = false$", BICEP, re.M)
    regels = re.findall(r".*name: 'CLAMAV_ADRES'.*", BICEP)
    assert regels == ["            { name: 'CLAMAV_ADRES', value: virusscan ? '${appName}-clamav:3310' : '' }"]
    assert abs(BICEP.index("{ name: 'CLAMAV_ADRES'") - BICEP.index("{ name: 'DOCUMENTEN'")) < 300  # de env van de api


def test_clamd_is_een_interne_tcp_app_die_blijft_staan():
    assert "= if (virusscan) {" in CLAMAV and "name: '${appName}-clamav'" in CLAMAV
    assert "external: false" in CLAMAV and "external: true" not in CLAMAV
    assert "transport: 'tcp'" in CLAMAV and "targetPort: 3310" in CLAMAV and "exposedPort: 3310" in CLAMAV
    # De definities zitten in het image; de `_base`-variant zou bij elke start alles van de mirror halen.
    image = re.search(r"image: '([^']+)'", CLAMAV).group(1)
    assert re.fullmatch(r"docker\.io/clamav/clamav:\d+\.\d+", image), image
    assert "minReplicas: 1" in CLAMAV


def test_alleen_acceptatie_zet_hem_aan_en_de_uitrolpoort_wacht_erop():
    regel = '[ "${{ inputs.omgeving }}" = "acceptatie" ] && args+=(--virusscan)'
    assert INFRA.count(regel) == 2  # wat-if en uitrollen valideren dezelfde template
    assert "${{ inputs.omgeving == 'acceptatie' && format('{0}-clamav', env.APP_NAME) || '' }}" in INFRA
    assert '"--virusscan"' in VLAGGEN
    assert '(args.virusscan, "virusscan")' in GEN


def test_de_poort_bewaakt_de_bicep():
    assert "param virusscan bool = (\\w+)" in POORT and "name: 'CLAMAV_ADRES'" in POORT
    assert "resource clamavApp " in POORT


def test_de_api_leest_het_adres_en_staat_zonder_op_overgeslagen():
    assert 'os.environ.get("CLAMAV_ADRES", "").strip()' in CONFIG
