"""The Gestione Fidi view the desktop reads from the OCR text of a frame (src/edge-agent/text_views.py, ADR 0050)."""

from __future__ import annotations

from typing import Any

import pytest

from text_views import fidi_screen


def _line(text: str, x0: float, y0: float, x1: float, y1: float) -> dict[str, Any]:
    """A line as the desktop reader returns it: the detector's four corners, clockwise from the top left."""
    return {"text": text, "score": 0.97, "box": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


# The guarantee table at 1920 x 945: its header and two rows.
GUARANTEES = [
    _line("N° Gar.", 490, 743, 548, 771), _line("Descrizione", 559, 745, 644, 769),
    _line("G1", 507, 792, 536, 816), _line("FID LIM", 560, 783, 616, 805),
    _line("G2", 507, 838, 536, 862), _line("IPOTECA I GR.", 560, 830, 631, 850),
]


@pytest.mark.parametrize(("tooltip", "screen"), [
    (None, "screen 5"),
    (_line("310910 - MUTUO FONDIARIO ABITAZIONE", 600, 640, 860, 662), "screen 6"),
    (_line("457-IMP. FID. FDO 1 CASA DR SO5TEGNI BIS", 624, 857, 842, 885), "screen 7"),
    (_line("5S-IPOTECA DI PRIMO GRADO", 624, 811, 842, 839), "screen 8"),
    # A credit's meaning can name a mortgage: its six-digit code decides.
    (_line("310920 - MUTUO IPOTECARIO NON FONDIARIO", 600, 640, 860, 662), "screen 6"),
    # Either clue names CONSAP DR BIS: the code alone in a cut line, the word alone under a misread code.
    (_line("457-IMP. FID. F.DO 1 CASA", 624, 857, 842, 885), "screen 7"),
    (_line("451-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS", 624, 857, 842, 885), "screen 7"),
])
def test_names_the_fidi_view_its_text_shows(tooltip: dict[str, Any] | None, screen: str) -> None:
    lines = GUARANTEES if tooltip is None else [*GUARANTEES, tooltip]

    assert fidi_screen(lines) == screen


def test_a_guarantee_tooltip_that_fills_no_field_is_the_base_view() -> None:
    lines = [*GUARANTEES, _line("49-FIDEJUSSIONE SOLIDALE LIMITATA IN ATTO", 624, 811, 842, 839)]

    assert fidi_screen(lines) == "screen 5"


def test_reads_the_topmost_tooltip_when_it_starts_further_right() -> None:
    lines = [*GUARANTEES,
             _line("457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS", 500, 700, 800, 722),
             _line("55-IPOTECA DI PRIMO GRADO", 900, 600, 1100, 622)]

    assert fidi_screen(lines) == "screen 8"


def test_reads_the_topmost_tooltip_from_corner_boxes_in_any_order() -> None:
    # The top of a four-corner box is its smallest y, whichever corner the detector lists first.
    lower = {"text": "457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS",
             "box": [[800, 722], [500, 722], [500, 700], [800, 700]]}
    upper = {"text": "55-IPOTECA DI PRIMO GRADO", "box": [[1100, 622], [900, 622], [900, 600], [1100, 600]]}

    assert fidi_screen([*GUARANTEES, lower, upper]) == "screen 8"


def test_reads_the_topmost_tooltip_from_corpus_boxes() -> None:
    # The measurement corpus gives each line as [x0, y0, x1, y1].
    lines = [{"text": "457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS", "box": [500, 700, 800, 722]},
             {"text": "55-IPOTECA DI PRIMO GRADO", "box": [900, 600, 1100, 622]}]

    assert fidi_screen(lines) == "screen 8"
