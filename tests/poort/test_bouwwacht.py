"""De bouwwacht moet echt vaak draaien: voor een merge uit `GITHUB_TOKEN` is hij het enige deploypad.

Met `*/15 * * * *` kwamen er in nov 2026 3 à 5 geplande runs per dag door in plaats van 96, en in dec 2026 één.
GitHub laat geplande runs op drukke minuten het eerst vallen, en is ook daarbuiten onbetrouwbaar. Daarom een cron op
ongewone minuten én een start na elke poort-run. Deze tests houden die vorm vast.
"""
from __future__ import annotations

import re

from routeboek import WORTEL

WACHT = WORTEL / ".github" / "workflows" / "bouwwacht.yml"


def _tekst() -> str:
    return WACHT.read_text(encoding="utf-8")


def _trigger() -> str:
    return re.sub(r"#.*", "", _tekst().partition("\non:\n")[2].partition("\nconcurrency:")[0])


def _job() -> str:
    return _tekst().partition("\n  wacht:\n")[2]


def test_de_cron_mijdt_de_drukke_minuten():
    crons = re.findall(r'cron:\s*"([^"]+)"', _trigger())
    assert crons, "de bouwwacht hoort op een schema te draaien"
    for cron in crons:
        minuten = cron.split()[0]
        assert "*" not in minuten, f"{cron!r}: `*` of `*/n` valt op de drukke minuten (:00, :15, …)"
        getallen = [int(m) for m in re.split(r"[,-]", minuten)]
        assert not {0, 15, 30, 45} & set(getallen), f"{cron!r}: kies ongewone minuten, niet :00/:15/:30/:45"
        assert len(getallen) >= 4, f"{cron!r}: minstens vier keer per uur"


def test_de_wacht_draait_ook_na_elke_poort_run():
    trigger = _trigger()
    assert re.search(r"workflow_run:\s+workflows: \[poort\]\s+types: \[completed\]", trigger)
    assert "workflow_dispatch:" in trigger


def test_de_wacht_leest_alleen_master_en_nooit_de_code_van_de_pr():
    # Een workflow_run draait met schrijfrechten, ook na een PR uit een fork: de checkout mag dus niets van de
    # aanleidende run overnemen. Zonder `ref` haalt checkout de default branch.
    checkout = _job().partition("actions/checkout@")[2].partition("\n      - ")[0]
    assert checkout, "geen checkout-stap gevonden"
    assert "ref:" not in checkout, "de bouwwacht checkt alleen master uit"
    assert "workflow_run.head" not in _tekst()


def test_een_geweigerde_dispatch_na_een_poort_run_is_geen_fout():
    # Na een poort-run van Dependabot is het token alleen-lezen. Geen `if` op de actor (een vervalsbare waarde,
    # Sonar githubactions:S8232): de wacht draait, en een geweigerde dispatch is dan een waarschuwing.
    assert "if:" not in _job().partition("steps:")[0]
    assert 'NA_POORT = os.environ.get("EVENT") == "workflow_run"' in _tekst()
    assert "EVENT: ${{ github.event_name }}" in _tekst()
