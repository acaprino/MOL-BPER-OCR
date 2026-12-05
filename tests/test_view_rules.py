"""The OCR view rules that split the router's Elenco and Gestione Fidi families (tools/view_rules.py)."""

from __future__ import annotations

from typing import Any

from tools.view_rules import OTHER_GUARANTEE, elenco_view, fidi_view


def _line(text: str, x0: int, y0: int, x1: int, y1: int) -> dict[str, Any]:
    return {"text": text, "box": [x0, y0, x1, y1]}


# A guarantee table as the OCR reads it at 1920 x 945: the left table's header and two rows, the empty table beside it.
GUARANTEES = [
    _line("N° Gar.", 490, 743, 548, 771), _line("Descrizione", 559, 745, 644, 769),
    _line("N° Gar.", 1037, 746, 1090, 768),
    _line("G1", 507, 792, 536, 816), _line("FID LIM", 560, 783, 616, 805),
    _line("G2", 507, 838, 536, 862), _line("IPOTECA I GR.", 560, 830, 631, 850),
]
UNDER_FIRST_ROW = (624, 811, 842, 839)
UNDER_SECOND_ROW = (624, 857, 842, 885)


def test_reads_a_fidi_frame_without_a_tooltip_as_the_base_view() -> None:
    assert fidi_view(GUARANTEES) == "5"


def test_reads_a_six_digit_code_as_the_credit_tooltip() -> None:
    assert fidi_view([*GUARANTEES, _line("310910 - MUTUO FONDIARIO ABITAZIONE", 600, 640, 860, 662)]) == "6"


def test_reads_a_credit_that_names_a_mortgage_as_the_credit_tooltip() -> None:
    assert fidi_view([*GUARANTEES, _line("310920 - MUTUO IPOTECARIO NON FONDIARIO", 600, 640, 860, 662)]) == "6"


def test_reads_the_dr_bis_guarantee_as_view_seven_on_the_second_row() -> None:
    lines = [*GUARANTEES, _line("457-IMP. FID. FDO 1 CASA DR SO5TEGNI BIS", *UNDER_SECOND_ROW)]

    assert fidi_view(lines) == "7"


def test_reads_the_mortgage_as_view_eight_on_the_first_row() -> None:
    assert fidi_view([*GUARANTEES, _line("5S-IPOTECA DI PRIMO GRADO", *UNDER_FIRST_ROW)]) == "8"


def test_reads_a_guarantee_that_fills_no_field_as_no_catalogued_view() -> None:
    lines = [*GUARANTEES, _line("49-FIDEJUSSIONE SOLIDALE LIMITATA IN ATTO", *UNDER_FIRST_ROW)]

    assert fidi_view(lines) == OTHER_GUARANTEE


def test_reads_the_list_with_its_first_columns_as_view_one() -> None:
    lines = [_line("NDG", 284, 406, 368, 439), _line("Denom.", 388, 408, 478, 438), _line("N", 611, 408, 641, 437),
             _line("Importo €", 820, 407, 942, 439)]

    assert elenco_view(lines) == "1"


def test_reads_the_list_without_its_first_columns_as_view_two() -> None:
    lines = [_line("NDG", 279, 406, 362, 439), _line("Denom.", 373, 408, 480, 438),
             _line("Creazione", 566, 407, 696, 439), _line("Evidenze", 2107, 408, 2206, 438)]

    assert elenco_view(lines) == "2"
