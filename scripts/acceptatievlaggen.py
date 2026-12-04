"""De vlaggen die alleen op acceptatie mogen, staan in `azure-infra.yml` achter precies één conditie.

    python3 scripts/acceptatievlaggen.py      (de poort, job `guards`)

Elke regel die een van `VLAGGEN` noemt, moet er zo uitzien:

    [ "${{ inputs.omgeving }}" = "acceptatie" ] && args+=(--api-extern)

met voor de proxy nog `[ "${{ inputs.graphdb_proxy }}" = "true" ] && ` ertussen. Een andere vorm faalt, ook als hij
correct zou zijn: de guard leest geen shell, hij herkent één vorm.

Waarom zo strikt (review ronde 2, 29 nov 2026). De guards toetsten eerst of het woord `acceptatie` in de regel stond.
Dan kwam `[ "${{ inputs.omgeving }}" != "acceptatie" ] && args+=(--api-extern)` er groen door, en die zet de api
juist op productie publiek; net zo een `# niet op acceptatie` achter een vlag zonder conditie, of een `;` ertussen.

Alleen de standaardbibliotheek, zoals de poorttests.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "azure-infra.yml"

#: Wat alleen op acceptatie mag: de publieke api-ingress, inloggen met een accounttoken, de proefvlaggen en de
#: externe GraphDB-proxy. Een nieuwe vlag van die soort hoort hier.
VLAGGEN = ("--api-extern", "--api-token-login", "--relatie-voorstellen", "--contenttoets", "--ankerstap", "--skill-regels",
           "--werkplaats", "--documenten", "--virusscan", "--graphdb-proxy-extern")

_ACC = r'\[ "\$\{\{ inputs\.omgeving \}\}" = "acceptatie" \] && '
_PROXY = r'\[ "\$\{\{ inputs\.graphdb_proxy \}\}" = "true" \] && '
_VORM = {v: re.compile(rf"\s*{_ACC}{_PROXY if v == '--graphdb-proxy-extern' else ''}args\+=\({re.escape(v)}\)\s*")
         for v in VLAGGEN}
_NOEMT = {v: re.compile(rf"{re.escape(v)}(?![\w-])") for v in VLAGGEN}


def fouten(tekst: str) -> list[str]:
    """De regels die een acceptatievlag zetten zonder de vaste acceptatie-conditie."""
    uit = []
    for nr, regel in enumerate(tekst.splitlines(), 1):
        if regel.lstrip().startswith("#"):
            continue
        for vlag in VLAGGEN:
            if _NOEMT[vlag].search(regel) and not _VORM[vlag].fullmatch(regel):
                uit.append(f"azure-infra.yml:{nr}: `{vlag}` zonder de vaste acceptatie-conditie: {regel.strip()}")
    return uit


def main() -> int:
    fout = fouten(WORKFLOW.read_text(encoding="utf-8"))
    if fout:
        print("\n".join(f"  {f}" for f in fout))
        print('\n  Schrijf het als: [ "${{ inputs.omgeving }}" = "acceptatie" ] && args+=(<vlag>)')
        return 1
    print(f"ok - {len(VLAGGEN)} acceptatievlaggen staan alleen achter de acceptatie-conditie")
    return 0


if __name__ == "__main__":
    sys.exit(main())
