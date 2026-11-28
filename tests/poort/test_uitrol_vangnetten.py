"""Twee vangnetten van de uitrol, gedraaid met een nep-`az` en nep-`docker` op het PATH (review ronde 2, 29 nov 2026).

- `promote.yml` zet op productie een digest, nooit een tag. Draaide acceptatie op `:latest` (de bicep-default na een
  infra-deploy op een verse straat), dan kreeg productie die meeschuivende tag: elke herstart haalde de nieuwste
  master-build op. `op_digest` (`.github/scripts/image_digest.sh`) pint hem eerst.
- De uitrolpoort (`wacht.sh`) slaat met `zonder-revisie: overslaan` alleen een app over die niet bestaat. Eerst gold
  elke fout van `az` zo, en dan was de poort groen zonder naar die app te kijken.

Alleen stdlib en bash.
"""
from __future__ import annotations

import os
import stat
import subprocess

import pytest

from routeboek import WORTEL

DIGEST = "sha256:" + "ab" * 32


def _nep(map_, naam: str, script: str) -> None:
    pad = map_ / naam
    pad.write_text("#!/usr/bin/env bash\n" + script, encoding="utf-8")
    pad.chmod(pad.stat().st_mode | stat.S_IEXEC)


def _omgeving(tmp_path) -> dict[str, str]:
    return {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}


# --- promote: altijd een digest -------------------------------------------------------------------------------------

def _op_digest(tmp_path, ref: str) -> subprocess.CompletedProcess:
    script = WORTEL / ".github" / "scripts" / "image_digest.sh"
    return subprocess.run(["bash", "-c", f'source "{script}"; op_digest "$1"', "_", ref],
                          capture_output=True, text=True, env=_omgeving(tmp_path), check=False)


@pytest.fixture
def register(tmp_path):
    """Een register dat elke ref kent en er één digest voor geeft."""
    _nep(tmp_path, "docker", f'[ "$1 $2 $3" = "buildx imagetools inspect" ] && echo "{DIGEST}"\n')
    return tmp_path


@pytest.mark.parametrize(("ref", "verwacht"), [
    ("ghcr.io/eigenaar/wetsanalyse-api:latest", f"ghcr.io/eigenaar/wetsanalyse-api@{DIGEST}"),
    ("ghcr.io/eigenaar/graph-qa:sha-1234567", f"ghcr.io/eigenaar/graph-qa@{DIGEST}"),
    ("register.example:5000/bwb-import", f"register.example:5000/bwb-import@{DIGEST}"),
    (f"ghcr.io/eigenaar/frontend@{DIGEST}", f"ghcr.io/eigenaar/frontend@{DIGEST}"),
])
def test_een_tag_wordt_een_digest(register, ref, verwacht):
    r = _op_digest(register, ref)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == verwacht


def test_een_onbekend_image_faalt(tmp_path):
    _nep(tmp_path, "docker", "echo 'ERROR: not found' >&2; exit 1\n")
    assert _op_digest(tmp_path, "ghcr.io/eigenaar/api:latest").returncode == 1


def test_promote_pint_voor_hij_toetst_en_uitrolt():
    tekst = (WORTEL / ".github" / "workflows" / "promote.yml").read_text(encoding="utf-8")
    controleer = tekst[tekst.index("controleer() {"):tekst.index("controleer api ")]
    assert "source .github/scripts/image_digest.sh" in tekst
    pin, label = controleer.find("op_digest"), controleer.find("org.opencontainers.image.revision")
    assert 0 <= pin < label, "pin de digest vóór het revisielabel getoetst en het image uitgerold wordt"


# --- de uitrolpoort: alleen "bestaat niet" slaat over -------------------------------------------------------------

def _wacht(tmp_path, az_fout: str) -> subprocess.CompletedProcess:
    _nep(tmp_path, "az", f'echo "{az_fout}" >&2; exit 1\n')
    env = {**_omgeving(tmp_path), "WACHT_APPS": "straat-api", "WACHT_RG": "rg", "WACHT_KETEN": "",
           "WACHT_ZONDER_REVISIE": "overslaan"}
    return subprocess.run(["bash", str(WORTEL / ".github" / "actions" / "wacht-op-revisie" / "wacht.sh")],
                          capture_output=True, text=True, env=env, check=False, timeout=60)


def test_een_app_die_niet_bestaat_wordt_overgeslagen(tmp_path):
    r = _wacht(tmp_path, "ERROR: (ResourceNotFound) The Resource 'straat-api' was not found.")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "overgeslagen" in r.stdout


def test_een_andere_fout_van_az_laat_de_poort_falen(tmp_path):
    r = _wacht(tmp_path, "ERROR: (AuthorizationFailed) The client does not have authorization to perform action.")
    assert r.returncode != 0, "de poort was groen zonder de app te toetsen"
    assert "niet op te vragen" in r.stdout
