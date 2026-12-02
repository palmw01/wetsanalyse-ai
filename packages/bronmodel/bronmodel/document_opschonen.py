"""Wat er van een verwijderd eigen document in een gesprek overblijft (ADR-019 D8.2, plan fase 4, stap 4a).

Na het verwijderen staat de tekst van een document nog op vier plekken: de checkpoints van graph-qa, het bronregister in
de state, de events van de runs en de bewaarde berichten in de api. Deze ene regel ontdoet een waarde daarvan. De api
past hem toe op de berichten en graph-qa op zijn checkpoints en events, zodat beide kanten hetzelfde weghalen.

- Een toolresultaat van de documenttools draagt per pagina de kop `[document <id> · p. <n>]`: de hele tekst wordt
  `VERWIJDERD`.
- Een tekst die het document als vindplaats noemt (`doc:<id>`, `doc:<id>:p<n>` of `doc:<id>:b<n>`), zoals een antwoord van Lex: elke
  alinea die over het document gaat wordt `PASSAGE_WEG` (besluit gebruiker 2 dec 2026: de hele alinea, want een
  parafrase rond een citaat draagt de inhoud ook). Een alinea zonder eigen vindplaats hoort bij de alinea ervoor; een
  alinea met een andere vindplaats (een ander document, een BWB-id, een jci of een artikel) niet meer.
- De verwijzing naar een paginabeeld (`{"type": "image", "source": {"type": "documentpagina", "document": <id>}}`)
  wordt een tekstblok.

Wat niet over het document gaat, blijft byte-gelijk; ook de vorm (lijsten, sleutels, aantal berichten) blijft, zodat een
gesprek gewoon doorloopt.
"""
from __future__ import annotations

import re
from typing import Any

#: Wat er overblijft van een toolresultaat met tekst uit het document.
VERWIJDERD = "[document verwijderd]"
#: Wat er overblijft van een alinea die over het document ging.
PASSAGE_WEG = "[passage uit een verwijderd document]"
#: De soort van de verwijzing naar een paginabeeld (graph-qa `documenten.BEELDVERWIJZING`).
BEELDVERWIJZING = "documentpagina"

_ALINEA = re.compile(r"(\n[ \t]*\n)")
#: Een andere vindplaats beëindigt de alinea's die van het document erven.
_ANDERE_VINDPLAATS = re.compile(
    r"(?<![0-9A-Za-z:])doc:[0-9a-f-]{36}|BWB[RV]\d{7}|jci1\.\d|(?<![a-z])(?:artikel|art\.)\s*\d", re.IGNORECASE)


def _doc(document_id: str) -> re.Pattern[str]:
    return re.compile(r"(?<![0-9A-Za-z:])doc:" + re.escape(document_id) + r"(?::[pb]\d+)?(?![0-9A-Za-z_-])")


def kop(document_id: str) -> str:
    """Het begin van de kop die de documenttools boven elke pagina zetten (graph-qa `document_tools.kop`)."""
    return f"[document {document_id}"


def zonder_alineas(tekst: str, document_id: str) -> str:
    """De tekst met elke alinea over het document vervangen door `PASSAGE_WEG`. Opeenvolgende weggehaalde alinea's worden
    één `PASSAGE_WEG`. Zonder vindplaats van het document: de tekst zelf, ongewijzigd.

    Over het document gaat: een alinea die het document noemt, de alinea's erna tot er een andere vindplaats komt, én de
    alinea's zonder eigen vindplaats direct ervoor. Een antwoord zet de inhoud vaak eerst en de vindplaats pas bij het
    citaat ("Het memo noemt de codenaam X …" en daarna "De zin luidt (doc:…:p1): …"; nameting acceptatie 2 dec 2026:
    die eerste alinea bleef na verwijderen staan)."""
    eigen = _doc(document_id)
    if not eigen.search(tekst):
        return tekst
    delen = _ALINEA.split(tekst)
    alineas = [(delen[i], delen[i + 1] if i + 1 < len(delen) else "") for i in range(0, len(delen), 2)]
    weg = [False] * len(alineas)
    erft = False
    for i, (alinea, _) in enumerate(alineas):  # vooruit: het document en wat ervan erft
        if eigen.search(alinea):
            erft = True
        elif _ANDERE_VINDPLAATS.search(alinea):
            erft = False
        weg[i] = erft and bool(alinea.strip())
    for i in range(len(alineas) - 1, -1, -1):  # terug: wat zonder eigen vindplaats direct voor een weggehaalde alinea staat
        if weg[i]:
            j = i - 1
            while j >= 0 and not weg[j] and (not alineas[j][0].strip() or not _ANDERE_VINDPLAATS.search(alineas[j][0])):
                weg[j] = bool(alineas[j][0].strip())
                j -= 1
    uit: list[list[str]] = []  # [alinea, scheiding erna]
    for (alinea, scheiding), wegdoen in zip(alineas, weg, strict=True):
        if wegdoen:
            if uit and uit[-1][0] == PASSAGE_WEG:
                uit[-1][1] = scheiding  # één melding voor opeenvolgende alinea's
                continue
            alinea = PASSAGE_WEG
        uit.append([alinea, scheiding])
    return "".join(a + s for a, s in uit)


def schoon(waarde: Any, document_id: str) -> Any:
    """De waarde zonder wat het document droeg, recursief door lijsten, tuples en dicts. Ongewijzigd wat er niet over
    gaat."""
    if isinstance(waarde, str):
        if kop(document_id) in waarde:
            return VERWIJDERD
        return zonder_alineas(waarde, document_id)
    if isinstance(waarde, dict):
        bron = waarde.get("source")
        if (waarde.get("type") == "image" and isinstance(bron, dict) and bron.get("type") == BEELDVERWIJZING
                and bron.get("document") == document_id):
            return {"type": "text", "text": VERWIJDERD}
        return {k: schoon(v, document_id) for k, v in waarde.items()}
    if isinstance(waarde, list):
        return [schoon(v, document_id) for v in waarde]
    if isinstance(waarde, tuple):
        return tuple(schoon(v, document_id) for v in waarde)
    return waarde


def raakt(waarde: Any, document_id: str) -> bool:
    """Of de waarde iets van het document draagt (de kop, een vindplaats of een beeldverwijzing)."""
    return schoon(waarde, document_id) != waarde
