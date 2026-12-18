"""The views the desktop reads from the OCR text of a frame (src/edge-agent/text_views.py): Gestione Fidi (ADR 0050)
and Elenco Pratiche (ADR 0050)."""

from __future__ import annotations

from typing import Any

import pytest

from text_views import elenco_screen, fidi_screen, unverified_credit_tips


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


@pytest.mark.parametrize(("description", "tooltip", "field"), [
    ("IPOTECA I GR.", "55-IPOTECA DI PRIMO GRADO", "tooltip_descrizione_ipoteca"),
    ("CONSAP DR BIS", "457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS", "tooltip_descrizione_consap_dr_bis"),
    ("M. CONSAP", "340176 - M. CONSAP", "tooltip_descrizione_m_consap"),
])
def test_credit_hover_needs_one_matching_row_when_several_credits_are_visible(description, tooltip, field):
    rows = [_line("F2", 150, 40, 190, 60), _line("F 1", 150, 80, 190, 100),
            _line(description, 10, 82, 120, 101), _line(tooltip, 1, 107, 250, 127)]
    assert unverified_credit_tips(rows, {"n_fido": "F1", field: tooltip}) == set()
    assert unverified_credit_tips(rows, {"n_fido": "F2", field: tooltip}) == {field}
    assert unverified_credit_tips(rows, {field: tooltip}) == {field}
    rows.append(_line(description, 10, 38, 120, 58))
    assert unverified_credit_tips(rows, {"n_fido": "F1", field: tooltip}) == {field}


def test_wrong_grade_and_conflicting_links_are_withheld_even_if_the_credit_row_was_cropped():
    key = "tooltip_descrizione_ipoteca"
    tip = _line("55-IPOTECA DI PRIMO GRADO", 0, 60, 200, 80)
    fields = {"n_fido":"F1", key:tip["text"]}
    assert unverified_credit_tips([tip], fields) == set()
    assert unverified_credit_tips([tip, _line("F2", 0, 10, 25, 30)], fields) == {key}
    second = _line("23-IPOTECA DI SECONDO GRADO", 0, 60, 200, 80)
    assert unverified_credit_tips([second], {"n_fido":"F1", key:second["text"]}) == {key}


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


# ============================================================
# Elenco Pratiche (ADR 0050)
# ============================================================

# The reader's lines of a synthetic practice in a 1920 x 1072 window, enlarged for the OCR to 2400 x 1340: the header of
# the results table, its row, and the header of the table below it, which never scrolls and always shows Tipo.
PINNED = [_line("ABI", 114, 407, 218, 433), _line("NDG", 322, 408, 405, 432), _line("Denom.", 425, 409, 532, 433)]
ROW = [_line("5387", 154, 468, 218, 490), _line("91000040", 305, 468, 412, 490), _line("171.000", 896, 468, 985, 490),
       _line("B", 2105, 474, 2127, 494)]
LOWER_TABLE = [_line("ABI", 120, 957, 170, 981), _line("NDG", 232, 957, 284, 981), _line("Denom.", 376, 957, 452, 981),
               _line("Tipo", 519, 957, 566, 981), _line("Importo €", 649, 957, 752, 981)]
UNSCROLLED = [*PINNED, _line("N°", 636, 408, 696, 432), _line("Tipo", 715, 406, 829, 432),
              _line("Importo €", 850, 409, 980, 433), _line("StatoY", 997, 409, 1117, 433), *ROW, *LOWER_TABLE]
SCROLLED = [*PINNED, _line("orto €", 566, 407, 665, 431), _line("Stato", 683, 409, 802, 433),
            _line("Creazione", 957, 409, 1089, 433), _line("Evidenze", 2075, 407, 2179, 431), *ROW, *LOWER_TABLE]
EVIDENCE_TOOLTIP = _line("Origination BSTORE", 2144, 508, 2313, 532)


@pytest.mark.parametrize(("lines", "screen"), [
    (UNSCROLLED, "screen 1"),
    (SCROLLED, "screen 2"),
    ([*SCROLLED, EVIDENCE_TOOLTIP], "screen 3"),
    ([*UNSCROLLED, EVIDENCE_TOOLTIP], "screen 3"),  # a window wide enough to show Evidenze unscrolled
], ids=["first-columns", "scrolled", "tooltip-scrolled", "tooltip-first-columns"])
def test_names_the_elenco_view_its_text_shows(lines: list[dict[str, Any]], screen: str) -> None:
    assert elenco_screen(lines) == screen


@pytest.mark.parametrize("header", ["N", "Tipoγ"])  # N° without its degree sign, Tipo joined to its filter icon
def test_a_first_column_the_ocr_reads_loosely_is_still_the_first_columns(header: str) -> None:
    assert elenco_screen([*PINNED, _line(header, 636, 408, 696, 432), *ROW, *LOWER_TABLE]) == "screen 1"


def test_a_tipo_cut_by_the_pinned_columns_is_a_scrolled_table() -> None:
    # A real 1916 x 1026 window scrolled by a few columns: N° is covered, Tipo shows as "ipo" and its code as "3MB".
    header = [*PINNED, _line("ipoγ", 540, 408, 610, 432), _line("Importo €", 650, 409, 780, 433),
              _line("Stato", 800, 409, 880, 433), _line("Creazione", 1040, 409, 1170, 433)]

    assert elenco_screen([*header, *ROW, *LOWER_TABLE]) == "screen 2"


def test_identity_columns_scrolled_out_of_a_narrow_window_do_not_hand_the_header_to_the_table_below() -> None:
    # A synthetic practice in an 848 x 679 window, scrolled to the end: ABI, NDG and Denom. have left the results table.
    header = [_line("al.", 47, 491, 87, 525), _line("Assegnata", 136, 493, 267, 524), _line("Dest.", 323, 492, 399, 524),
              _line("Delib.", 447, 491, 534, 523), _line("Filiale", 895, 491, 979, 523),
              _line("Evidenze", 1070, 492, 1185, 523)]

    assert elenco_screen([*header, _line("903048", 171, 566, 264, 597), *LOWER_TABLE]) == "screen 2"


def test_a_filter_listed_above_the_results_is_not_their_header() -> None:
    assert elenco_screen([_line("Stato LAV", 58, 300, 172, 326), *UNSCROLLED]) == "screen 1"


@pytest.mark.parametrize("tooltip", [
    "BPI Mutui Origination Bstore",  # the tooltip of the Tipo code, a field of view 1
    "Origination BSTORE Mediatori",  # the tooltip of evidence BM: no field reads it
    "Prodotto Voucher",
])
def test_another_tooltip_leaves_the_elenco_in_its_scroll_state(tooltip: str) -> None:
    assert elenco_screen([*SCROLLED, _line(tooltip, 2144, 508, 2400, 532)]) == "screen 2"


@pytest.mark.parametrize("text", ["Origination B5TORE", "0rigination BSTORE", "OriginationBSTORE"])
def test_reads_the_evidence_tooltip_through_ocr_slips(text: str) -> None:
    assert elenco_screen([*SCROLLED, _line(text, 2144, 508, 2313, 532)]) == "screen 3"


def test_an_elenco_without_a_header_row_is_the_base_view() -> None:
    assert elenco_screen(ROW) == "screen 1"


def test_names_the_elenco_view_from_corpus_boxes() -> None:
    lines = [{"text": "Denom.", "box": [425, 409, 532, 433]}, {"text": "orto €", "box": [566, 407, 665, 431]},
             {"text": "Origination BSTORE", "box": [2144, 508, 2313, 532]}]

    assert elenco_screen(lines) == "screen 3"


@pytest.mark.parametrize(("selected", "popup", "expected"), [
    ("F1", "340176 - M.CONSAP >=80%", "340176 - M.CONSAP >=80%"),
    ("F1", "340176 - M.CONSAP <80%", None),
    ("F1", "340170 - M.CONSAP >=80%", None),
    ("F2", "340176 - M.CONSAP >=80%", None),
])
def test_credit_hover_code_alone_needs_the_entire_matching_ocr_line(
    selected: str, popup: str, expected: str | None,
) -> None:
    from text_views import verify_credit_tips
    key = "tooltip_descrizione_m_consap"
    fields = {"n_fido": selected, "descrizione": "M.CONSAP >=80%", key: "340176 -"}
    lines = [_line("F1", 10, 20, 40, 35), _line("M.CONSAP", 100, 20, 170, 35),
             _line(popup, 140, 38, 300, 58)]
    verify_credit_tips(lines, fields)
    assert fields.get(key) == expected


def test_partial_hover_has_no_owner_with_two_plausible_credit_rows() -> None:
    from text_views import verify_credit_tips
    key = "tooltip_descrizione_m_consap"
    fields = {"n_fido": "F1", "descrizione": "M.CONSAP >=80%", key: "340176 -"}
    lines = [_line("F1", 10, 20, 40, 35), _line("M.CONSAP", 100, 20, 170, 35),
             _line("F2", 10, 70, 40, 85), _line("M.CONSAP", 100, 70, 170, 85),
             _line("340176 - M.CONSAP >=80%", 140, 38, 300, 58)]
    verify_credit_tips(lines, fields)
    assert key not in fields


def _read_wrapped_guarantee(tooltip: str, links: list[dict[str, Any]]) -> str | None:
    from text_views import verify_credit_tips
    fields = {"n_fido": "F1"}
    lines = [_line("F1", 10, 10, 30, 25), _line("CONSAP", 40, 100, 92, 118),
             _line("DR BIS", 40, 116, 95, 134), _line(tooltip, 100, 123, 245, 139), *links]
    verify_credit_tips(lines, fields)
    return fields.get("tooltip_descrizione_consap_dr_bis")


def test_a_complete_guarantee_hover_can_be_read_from_its_linked_wrapped_cell() -> None:
    tooltip = "457 - CONSAP DR BIS"
    assert _read_wrapped_guarantee(tooltip, [_line("F1", 131, 109, 150, 125)]) == tooltip


@pytest.mark.parametrize("links", [
    [], [_line("F2", 131, 109, 150, 125)], [_line("F1", 131, 149, 150, 165)],
    [_line("F1", 131, 109, 150, 125), _line("F2", 290, 109, 308, 125)],
])
def test_unassigned_guarantee_hover_requires_a_unique_credit_in_its_own_row(links: list[dict[str, Any]]) -> None:
    assert _read_wrapped_guarantee("457 - CONSAP DR BIS", links) is None


@pytest.mark.parametrize("tooltip", ["457 - CONSAP", "457 - ALTRO", "4579 - CONSAP DR BIS", "455 - CONSAP DR BIS"])
def test_a_guarantee_label_alone_does_not_supply_the_hover(tooltip: str) -> None:
    assert _read_wrapped_guarantee(tooltip, [_line("F1", 131, 109, 150, 125)]) is None


@pytest.mark.parametrize("linked", [True, False])
def test_model_tag_for_short_guarantee_still_needs_its_credit_row(linked: bool) -> None:
    from text_views import verify_credit_tips
    key = "tooltip_descrizione_consap_dr_bis"
    popup = "457 - CONSAP DR BIS"
    fields = {"n_fido": "F1", key: popup}
    lines = [_line("F1", 10, 10, 30, 25), _line("CONSAP DR BIS", 40, 100, 145, 118),
             _line(popup, 100, 123, 245, 139)]
    if linked:
        lines.append(_line("F1", 155, 101, 175, 117))
    verify_credit_tips(lines, fields)
    assert fields.get(key) == (popup if linked else None)


@pytest.mark.parametrize("tag", ["GR.", "IPOTECA", "457 - CONSAP DR BIS IPOTECA", "457 - CONSAP BIS"])
def test_a_stray_classified_word_is_not_a_guarantee_hover(tag: str) -> None:
    from text_views import verify_credit_tips
    key = "tooltip_descrizione_consap_dr_bis"
    fields = {"n_fido": "F1", key: tag}
    lines = [_line("F1", 10, 10, 30, 25), _line("IPOTECA I GR.", 40, 100, 145, 118),
             _line("340176 - M.CONSAP >=80%", 100, 123, 245, 139)]
    verify_credit_tips(lines, fields)
    assert key not in fields


def test_contaminated_short_hover_uses_only_the_verified_ocr_line() -> None:
    from text_views import verify_credit_tips
    key = "tooltip_descrizione_consap_dr_bis"
    popup = "457 - CONSAP DR BIS"
    fields = {"n_fido": "F1", key: popup + " GR."}
    lines = [_line("CONSAP DR BIS", 40, 100, 145, 118), _line("F1", 155, 101, 175, 117),
             _line(popup, 100, 123, 245, 139)]
    assert verify_credit_tips(lines, fields) == {key: 0.97}
    assert fields[key] == popup


def test_complete_long_guarantee_tag_is_preserved() -> None:
    from text_views import verify_credit_tips
    key = "tooltip_descrizione_consap_dr_bis"
    popup = "457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS"
    fields = {"n_fido": "F1", key: popup}
    lines = [_line("F1", 10, 10, 30, 25), _line(popup, 100, 123, 245, 139)]
    assert verify_credit_tips(lines, fields) == {}
    assert fields[key] == popup
