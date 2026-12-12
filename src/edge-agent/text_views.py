"""The Gestione Fidi view a frame shows, read from its OCR text (ADR 0050).

The router recognizes the page, Gestione Fidi e Garanzie; the text tells its four views apart. The page draws one
tooltip at a time, a code, a dash and its meaning ("310910 - MUTUO FONDIARIO ABITAZIONE", "55-IPOTECA DI PRIMO
GRADO"): six digits for a credit, two or three for a guarantee. No tooltip is view 5, a credit tooltip view 6. A
guarantee tooltip is named by its text, not by its row (docs/guida-pef.md 2.7): view 7 is the CONSAP DR BIS guarantee
("457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS"), view 8 the mortgage ("55-IPOTECA DI PRIMO GRADO"). A guarantee tooltip
that fills neither field ("49-FIDEJUSSIONE SOLIDALE LIMITATA IN ATTO") is no catalogued view.

The rule was written on training screenshots and frozen before the control practices were read (ADR 0049). Standard
library only: the reader process and the measurement tools (tools/view_rules.py) import it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

Line = dict[str, Any]

TOOLTIP = re.compile(r"^\s*(\d[\dSOIl]{1,5})\s*[-–—~]\s*[A-Za-z]")  # the OCR reads "55-" as "5S-" at times
CREDIT_CODE_DIGITS = 4  # a credit code has six digits, a guarantee code two or three
CODE_DIGITS = str.maketrans("SOIl", "5011")
DR_BIS_CODE = "457"
DR_BIS = re.compile(r"S[O0][S5]TEGN")  # "SOSTEGNI", also read "SO5TEGNI"
MORTGAGE = re.compile(r"[I1]P[O0]TECA")
OTHER_GUARANTEE = "other"
FIDI_PAGE = "screen 5"
FIDI_SCREENS = {"5": FIDI_PAGE, "6": "screen 6", "7": "screen 7", "8": "screen 8"}


def line_top(line: Line) -> float:
    """The top of a line: its box is the desktop reader's four corners or the corpus's [x0, y0, x1, y1]."""
    box = line["box"]
    if isinstance(box[0], Sequence):
        return min(float(point[1]) for point in box)
    return float(box[1])


def _tooltip(lines: Sequence[Line]) -> tuple[Line, str] | None:
    """The topmost line that reads as a tooltip, with its code."""
    found = [(line, match.group(1)) for line in lines if (match := TOOLTIP.match(line["text"]))]
    return min(found, key=lambda pair: line_top(pair[0])) if found else None


def fidi_view(lines: Sequence[Line]) -> str:
    """No tooltip is view 5, a credit code view 6; a guarantee tooltip is view 7 when it reads code 457 or SOSTEGNI,
    view 8 when it reads IPOTECA, and OTHER_GUARANTEE otherwise. The credit code is read first: a credit's meaning
    can name a mortgage ("310920 - MUTUO IPOTECARIO NON FONDIARIO")."""
    found = _tooltip(lines)
    if found is None:
        return "5"
    tooltip, code = found
    if len(code) >= CREDIT_CODE_DIGITS:
        return "6"
    if code.translate(CODE_DIGITS) == DR_BIS_CODE or DR_BIS.search(tooltip["text"].upper()):
        return "7"
    return "8" if MORTGAGE.search(tooltip["text"].upper()) else OTHER_GUARANTEE


def fidi_screen(lines: Sequence[Line]) -> str:
    """The router label of the view the text shows: a guarantee tooltip that fills no field is the base view."""
    return FIDI_SCREENS.get(fidi_view(lines), FIDI_PAGE)
