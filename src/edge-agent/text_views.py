"""The view a frame shows among those of its page, read from its OCR text (ADR 0050, 0065).

The router recognizes the page; the text tells its views apart, because they differ by a small box or a few columns.

Gestione Fidi e Garanzie has four views. The page draws one tooltip at a time, a code, a dash and its meaning
("310910 - MUTUO FONDIARIO ABITAZIONE", "55-IPOTECA DI PRIMO GRADO"): six digits for a credit, two or three for a
guarantee. No tooltip is view 5, a credit tooltip view 6. A guarantee tooltip is named by its text, not by its row
(docs/guida-pef.md 2.7): view 7 is the CONSAP DR BIS guarantee ("457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS"), view 8
the mortgage ("55-IPOTECA DI PRIMO GRADO"). A guarantee tooltip that fills neither field ("49-FIDEJUSSIONE SOLIDALE
LIMITATA IN ATTO") is no catalogued view. The rule was written on training screenshots and frozen before the control
practices were read (ADR 0049).

Elenco Pratiche has three. View 3 shows the tooltip of evidence B, "Origination BSTORE". Without it, the header of
the results table tells the scroll: view 1 shows N° or Tipo, the first columns to pass under the pinned ABI, NDG and
Denom., so it can give the fields of view 1; view 2 shows neither (ADR 0065).

Standard library only: the reader process and the measurement tools (tools/view_rules.py) import it.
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

# Labels of the columns of a list. A header row reads at least two: a line above the table, a filter, reads one.
LIST_HEADERS = re.compile(r"Denom|Importo|Stato|Fase|Creazione|Assegnata|Delib|Filiale|Evidenze")
# The first columns to pass under the pinned ones, as the OCR reads them: N° often without its degree sign, Tipo at
# times joined to its filter icon ("Tipoγ"). A Tipo cut by the pinned columns ("ipo") is a scrolled table.
UNSCROLLED_HEADERS = re.compile(r"^N\s*[°º]?(\s|$)|(?<![A-Za-z])Tipo(?![a-z])")
# The whole line: "BPI Mutui Origination Bstore" is the tooltip of the Tipo code, "Origination BSTORE Mediatori" of BM.
EVIDENCE_TOOLTIP = re.compile(r"^\s*[O0]riginati[o0]n\s*B[S5]T[O0]RE\s*$")
ELENCO_PAGE = "screen 1"
ELENCO_SCREENS = {"1": ELENCO_PAGE, "2": "screen 2", "3": "screen 3"}

# A page the router names as one and whose view the reader names: the key of its view in a reading, and its views.
TEXT_VIEW_PAGES = {
    ELENCO_PAGE: ("_elenco_view", frozenset(ELENCO_SCREENS.values())),
    FIDI_PAGE: ("_fidi_view", frozenset(FIDI_SCREENS.values())),
}


def text_view_page(template: str | None) -> str | None:
    """The page whose text names this view: Elenco Pratiche for views 1 to 3, Gestione Fidi for 5 to 8."""
    return next((page for page, (_key, screens) in TEXT_VIEW_PAGES.items() if template in screens), None)


def line_top(line: Line) -> float:
    """The top of a line: its box is the desktop reader's four corners or the corpus's [x0, y0, x1, y1]."""
    box = line["box"]
    if isinstance(box[0], Sequence):
        return min(float(point[1]) for point in box)
    return float(box[1])


def line_bottom(line: Line) -> float:
    """The bottom of a line, from either kind of box."""
    box = line["box"]
    if isinstance(box[0], Sequence):
        return max(float(point[1]) for point in box)
    return float(box[3])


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


def _list_header(lines: Sequence[Line]) -> list[Line]:
    """The header row of the results table: the topmost row that reads two column labels. The table below the
    results, which never scrolls, comes after it; the identity columns may have scrolled out of a narrow window."""
    for label in sorted((line for line in lines if LIST_HEADERS.search(line["text"])), key=line_top):
        row = [line for line in lines
               if line_top(label) <= (line_top(line) + line_bottom(line)) / 2 <= line_bottom(label)]
        if sum(len(LIST_HEADERS.findall(line["text"])) for line in row) >= 2:
            return row
    return []


def elenco_view(lines: Sequence[Line]) -> str:
    """View 3 when a line is the tooltip of evidence B. Otherwise view 2 (scrolled towards the last columns) when
    the header row of the results table shows neither N° nor Tipo; view 1 when it shows one, also when the whole
    table fits, and when no header row is read."""
    if any(EVIDENCE_TOOLTIP.match(line["text"]) for line in lines):
        return "3"
    header = _list_header(lines)
    return "2" if header and not any(UNSCROLLED_HEADERS.search(line["text"]) for line in header) else "1"


def elenco_screen(lines: Sequence[Line]) -> str:
    """The router label of the Elenco Pratiche view the text shows."""
    return ELENCO_SCREENS[elenco_view(lines)]
