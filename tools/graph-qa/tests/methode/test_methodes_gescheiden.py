"""Geen JRM in de skill wetsanalyse (plan methodes scheiden, S5, test 1).

Wetsanalyse (JAS) en wetsuitvoering (JRM) zijn zuiver gescheiden. De skill wetsanalyse noemt het JRM, de akte en het
juridisch relevante feit alleen in een alinea die naar de skill wetsuitvoering verwijst: zo'n alinea zegt waar de grens
ligt. Woorden die het JAS zelf gebruikt ("rechtsgevolg", "juridische toestand") vallen er niet onder.

Het juridisch scenario valt er sinds 7 dec 2026 ook niet meer onder: het is een stap van de methode Wetsanalyse (1c,
1e, 3c, 4a; P25), zoals boek en Handleiding het beschrijven. Dat herziet het besluit van 13 nov 2026. Een scenario van
wetsanalyse krijgt een S-ID; een rechtsgevolg krijgt geen eigen identiteit, want het is een relatie.

Sinds S6 telt ook de methodetekst per rol (tussen de methodemarkers) mee: die gaat letterlijk naar het model.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.risico("R17", laag=2)

SKILL = Path(__file__).resolve().parents[4] / ".claude" / "skills" / "wetsanalyse"

#: Sinds S6 (methodeversie 3.0) telt ook de methodetekst tussen de markers mee.
MODELTEKST_MEE = True

VERBODEN = re.compile(r"\bjrm|juridisch relevante? feit|\baktes?\b", re.I)
VERWIJST = re.compile(r"wetsuitvoering", re.I)
MARKER = re.compile(r"<!-- methode:(?P<id>[a-z0-9-]+):begin -->.*?<!-- methode:(?P=id):end -->", re.S)

#: Wat mag blijven zonder verwijzing, met de reden. De relatiecatalogus wordt niet herzien (ADR-011, besluit 4).
UITZONDERINGEN = {
    ("relaties.json", "rechtsgevolg en juridisch relevant feit als eigen element (JRM 2-werkversie)"),
}


def _grenseval(pad: Path) -> bool:
    """Een eval die de grens met een andere methode toetst (`evals/grens-…`), noemt die methode in zijn vraag."""
    rel = pad.relative_to(SKILL).parts
    return len(rel) > 1 and rel[0] == "evals" and rel[1].startswith("grens-")


def _bestanden() -> list[Path]:
    return sorted(p for p in SKILL.rglob("*") if p.is_file() and p.suffix in {".md", ".json", ".yaml"}
                  and not _grenseval(p))


def _alineas(tekst: str) -> list[str]:
    """Een alinea is een blok tot de volgende lege regel; een tabelrij telt op zichzelf, want een tabel is geen betoog."""
    uit: list[str] = []
    for blok in re.split(r"\n\s*\n", tekst):
        rijen = [r for r in blok.splitlines() if r.lstrip().startswith("|")]
        rest = "\n".join(r for r in blok.splitlines() if not r.lstrip().startswith("|"))
        uit += rijen + ([rest] if rest.strip() else [])
    return uit


def _vondsten(pad: Path) -> list[str]:
    tekst = pad.read_text(encoding="utf-8")
    if not MODELTEKST_MEE:
        tekst = MARKER.sub("", tekst)
    rel = pad.relative_to(SKILL).as_posix()
    for bestand, zin in UITZONDERINGEN:
        if bestand == rel:
            tekst = tekst.replace(zin, "")
    return [a.strip()[:160] for a in _alineas(tekst) if VERBODEN.search(a) and not VERWIJST.search(a)]


@pytest.mark.parametrize("pad", _bestanden(), ids=lambda p: p.relative_to(SKILL).as_posix())
def test_de_skill_wetsanalyse_noemt_het_jrm_alleen_als_verwijzing(pad):
    assert _vondsten(pad) == []


def test_de_jrm_verrijking_bestaat_niet_meer_in_wetsanalyse():
    assert not (SKILL / "references" / "jrm-verrijking.md").exists()
    # Geen link meer naar het bestand; de historie in het bronregister mag zeggen dat het vervallen is.
    assert not [p for p in _bestanden() if "(jrm-verrijking.md)" in p.read_text(encoding="utf-8")]


def test_het_label_is_wetsanalyse_jas():
    assert 'lex_label: "Wetsanalyse: JAS"' in (SKILL / "SKILL.md").read_text(encoding="utf-8")


def test_het_dossier_van_wetsanalyse_kent_geen_gevolg_als_identiteit():
    """Een rechtsgevolg is een relatie (R), geen eigen element: het krijgt geen G-ID en geen akte-ID."""
    for pad in (SKILL / "assets" / "analysedossier.md", SKILL / "references" / "analyseprotocol.md",
                SKILL / "references" / "juridisch-scenario.md"):
        assert not re.search(r"\bG-ID|\bG01\b|Akte-ID|\bA01\b", pad.read_text(encoding="utf-8")), pad.name


def test_het_juridisch_scenario_hoort_bij_wetsanalyse():
    """Besluit 7 dec 2026: het scenario van de methode staat in de skill, met een S-ID in het dossier."""
    assert (SKILL / "references" / "juridisch-scenario.md").exists()
    assert "(references/juridisch-scenario.md)" in (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert re.search(r"\| S \|", (SKILL / "references" / "analyseprotocol.md").read_text(encoding="utf-8"))
    assert "Juridisch scenario" in (SKILL / "assets" / "analysedossier.md").read_text(encoding="utf-8")


def test_elke_uitzondering_bestaat_nog():
    """Een uitzondering die nergens meer op slaat, hoort weg."""
    for bestand, zin in UITZONDERINGEN:
        assert zin in (SKILL / bestand).read_text(encoding="utf-8")


def test_de_toets_vindt_een_vermenging():
    """De toets zelf: een alinea met JRM zonder verwijzing valt, een verwijzende alinea niet."""
    assert VERBODEN.search("Leg het rechtsgevolg vast volgens JRM 2.") and not VERWIJST.search("volgens JRM 2")
    assert _alineas("a\n\n| x | JRM |\n| y | z |\n\nb") == ["a", "| x | JRM |", "| y | z |", "b"]
    assert not VERBODEN.search("Aan een rechtsfeit zijn rechtsgevolgen verbonden; de juridische toestand wijzigt.")
    assert not VERBODEN.search("Stel het juridisch scenario op, te beginnen met het happy scenario.")
    assert VERBODEN.search("Werk het scenario uit in aktes.")


# De contenttoets (plan contenttoets, C2) is een eigen methode naast wetsanalyse: hij gebruikt alleen de brondata. Zijn
# skill noemt geen JAS-klasse en zijn profiel krijgt geen annotatie-, begrippen- of JAS-tool.
CONTENTTOETS = SKILL.parent / "contenttoets"


def test_de_contenttoets_werkt_niet_met_het_jas():
    """Elke zin van de skill die het JAS, een markering of annoteren noemt, zegt dat de contenttoets dat níét doet."""
    noemt = re.compile(r"\bJAS\b|annot|markering", re.I)
    ontkent = re.compile(r"\b(geen|niet|los van)\b", re.I)
    for pad in sorted(p for p in CONTENTTOETS.rglob("*") if p.is_file() and p.suffix in {".md", ".json", ".yaml"}):
        for zin in re.split(r"(?<=[.!?])\s+|\n\s*\n", pad.read_text(encoding="utf-8")):
            assert not noemt.search(zin) or ontkent.search(zin), f"{pad.name}: {zin.strip()[:120]}"


def test_het_profiel_contenttoets_heeft_geen_tool_van_wetsanalyse():
    from agent import profielen

    assert not set(profielen.PROFIELEN["contenttoets"].tools) & profielen.TOOLS_VAN_WETSANALYSE
