"""OCR rules that tell apart the views the router family check merges: Elenco 1-3 and Gestione Fidi 5-8.

A measurement aid for ADR 0049 (controllo only). Each rule reads the shipped OCR's lines of one screenshot, as
{"text": str, "box": [x0, y0, x1, y1]} in image pixels, and returns the router label of the view.

Both rules are the desktop's own (src/edge-agent/text_views.py, ADR 0050 and 0065), imported so that the measurement
and the app read the same rule. The Gestione Fidi rule returns OTHER_GUARANTEE for a guarantee tooltip that fills no
field.

Rules written on a sample of training screenshots (outputs/emulator-shapes-train-v1/ocr-lines-addestramento.json) and
frozen before the control practices are read. The Elenco rule changed with ADR 0065 (the tooltip of evidence B is view
"3", the header row is found by its column labels, a Tipo cut by the pinned columns is a scrolled table) and has not
been measured on the control lot since.
"""

from __future__ import annotations

import sys
from pathlib import Path

EDGE_AGENT = str(Path(__file__).resolve().parents[1] / "src" / "edge-agent")
if EDGE_AGENT not in sys.path:
    sys.path.append(EDGE_AGENT)

from text_views import OTHER_GUARANTEE, elenco_view, fidi_view  # noqa: E402

__all__ = ["OTHER_GUARANTEE", "elenco_view", "fidi_view"]
