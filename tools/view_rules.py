"""OCR rules that tell apart the views the router family check merges: Elenco 1/2 and Gestione Fidi 5-8.

A measurement aid for ADR 0049 (controllo only). Each rule reads the shipped OCR's lines of one screenshot, as
{"text": str, "box": [x0, y0, x1, y1]} in image pixels, and returns the router label of the view.

The Gestione Fidi rule is the desktop's own (src/edge-agent/text_views.py, ADR 0050), imported so that the measurement
and the app read the same rule; it returns OTHER_GUARANTEE for a guarantee tooltip that fills no field. The Elenco
rule is a measurement aid only.

Rules written on a sample of training screenshots (outputs/emulator-shapes-train-v1/ocr-lines-addestramento.json) and
frozen before the control practices are read.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

EDGE_AGENT = str(Path(__file__).resolve().parents[1] / "src" / "edge-agent")
if EDGE_AGENT not in sys.path:
    sys.path.append(EDGE_AGENT)

from text_views import OTHER_GUARANTEE, fidi_view  # noqa: E402

__all__ = ["OTHER_GUARANTEE", "elenco_view", "fidi_view"]

Line = dict[str, Any]

LIST_NAME_HEADER = re.compile(r"Denom")
# The first columns that scroll under the pinned ones, N° and Tipo, as the OCR reads them: "N" without its degree sign
# and "ipo" without its T are common.
UNSCROLLED_HEADERS = re.compile(r"^N\s*[°º]?(\s|$)|\bT?ipo\b")


def _centre(line: Line) -> float:
    return (line["box"][1] + line["box"][3]) / 2


def elenco_view(lines: list[Line]) -> str:
    """View 2 (scrolled to the last columns) when the header row shows none of the first columns that scroll under the
    pinned NDG and Denom.; view 1 otherwise, also when no header row is read."""
    names = [line for line in lines if LIST_NAME_HEADER.search(line["text"])]
    if not names:
        return "1"
    name = min(names, key=lambda line: line["box"][1])
    header = [line for line in lines if name["box"][1] <= _centre(line) <= name["box"][3]]
    return "1" if any(UNSCROLLED_HEADERS.search(line["text"]) for line in header) else "2"
