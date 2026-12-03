"""De leesbare logvorm die api en graph-qa delen (`LOG_FORMAT=text`, de stderr-log van graph-qa-mcp).

De standaardvorm is één JSON-regel per gebeurtenis (`JsonFormatter` in elke `observability.py`); `json.dumps` maakt van een
regeleinde `\\n`. Deze formatter doet hetzelfde voor de tekstvorm, zodat invoer van buiten in het bericht nooit een
nagemaakte logregel oplevert (log-injectie, CodeQL `py/log-injection`). De traceback blijft meerregelig.
"""
from __future__ import annotations

import logging

TEKSTVORM = "%(asctime)s %(levelname)-7s %(name)s | %(message)s"


class TekstFormatter(logging.Formatter):
    """Eén regel per gebeurtenis: een regeleinde in het bericht wordt `\\n` (en `\\r`)."""

    def __init__(self, fmt: str = TEKSTVORM) -> None:
        super().__init__(fmt)

    def formatMessage(self, record: logging.LogRecord) -> str:  # noqa: N802 - naam van logging.Formatter
        return super().formatMessage(record).replace("\r", "\\r").replace("\n", "\\n")
