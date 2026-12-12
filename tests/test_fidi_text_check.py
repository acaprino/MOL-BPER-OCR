"""The check of the desktop's Gestione Fidi text rule on its own reader's lines (tools/fidi_text_check.py)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src" / "edge-agent")]

from tools.fidi_text_check import (  # noqa: E402
    AT_LEAST, NEAR, cells_of, confusions, false_tooltips, read_view, tooltip_problems, tooltip_score, tooltip_truth,
    unclassified_matches,
)

IPOTECA = "55-IPOTECA DI PRIMO GRADO"
DR_BIS = "457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS"


def _line(text: str, top: float, left: float = 600) -> dict[str, Any]:
    """A line as the desktop reader returns it: four corners, clockwise from the top left."""
    return {"text": text, "box": [[left, top], [left + 300, top], [left + 300, top + 22], [left, top + 22]]}


PAGE = [_line("Filiale relazione:", 120, 40), _line("N° Gar.", 740, 490), _line("IPOTECA I GR.", 830, 560)]


def _frame(label: str, lines: list[dict[str, Any]], truth: str | None = None, view: str | None = "screen 5",
           status: str = "OK", panel: str = "v2", shape: str = "control", size: tuple[int, int] = (1912, 1012),
           outcome: str = "TRASCRITTO") -> dict[str, Any]:
    return {"id": f"{panel}/{shape}/{label}", "panel": panel, "shape": shape,
            "family": "named" if not shape.startswith("random-") else "random", "size": list(size), "label": label,
            "practice": "sim-013", "kind": "fidi-base" if label == "5" else f"fidi-tip-{label}",
            "status": status, "fidi_view": view, "image_height": 1000, "lines": lines,
            "truth": None if truth is None else {"field": "tooltip_descrizione_ipoteca", "value": truth,
                                                 "outcome": outcome}}


# ============================================================
# The tooltip the page drew, from the DOM truth
# ============================================================


def test_the_truth_tooltip_is_the_fidi_tooltip_field_that_holds_a_value() -> None:
    rows = [{"field": "tooltip_descrizione_m_consap", "value": "", "outcome": "VUOTO"},
            {"field": "tooltip_evidenze_b", "value": "Origination BSTORE", "outcome": "TRASCRITTO"},
            {"field": "tooltip_descrizione_ipoteca", "value": IPOTECA, "outcome": "PARZIALE"}]
    assert tooltip_truth(rows) == {"field": "tooltip_descrizione_ipoteca", "value": IPOTECA, "outcome": "PARZIALE"}


def test_a_base_view_has_no_truth_tooltip() -> None:
    assert tooltip_truth([{"field": "tooltip_descrizione_ipoteca", "value": "", "outcome": "VUOTO"}]) is None


def test_a_misread_tooltip_split_or_merged_still_reads_as_the_tooltip() -> None:
    for text in ("S5-IPOTECA DI PRIMO GRADO", "55-1POTECA DI PRIMO GRADO", "55-IPOTECA", "G2 55-IPOTECA DI PRIMO GRADO"):
        assert tooltip_score(text, IPOTECA) >= AT_LEAST, text


def test_a_header_value_and_the_tables_cell_are_not_the_tooltip() -> None:
    assert tooltip_score("2075 - SARZANA", IPOTECA) < NEAR
    assert tooltip_score("IPOTECA I GR.", IPOTECA) < AT_LEAST


# ============================================================
# Read views and cells
# ============================================================


def test_a_frame_the_reader_did_not_read_as_bper_has_no_view() -> None:
    assert read_view(_frame("5", PAGE, view=None, status="NOT_BPER")) == "none:NOT_BPER"
    assert read_view(_frame("8", PAGE, view="screen 8")) == "8"


def test_the_lots_control_column_is_counted_apart_from_the_overall() -> None:
    lot_control = cells_of(_frame("5", PAGE, panel="lot"))
    v2_control = cells_of(_frame("5", PAGE))
    random = cells_of(_frame("5", PAGE, panel="lot", shape="random-3600x1900", size=(3600, 1900)))
    named = cells_of(_frame("5", PAGE, shape="zoom-90", size=(1920, 945)))

    assert lot_control == ["control lot"]
    assert v2_control == ["overall", "control v2"]
    assert random == ["overall", "random width >=3500", "random aspect 1.6-1.9"]
    assert named == ["overall", "zoom-90"]


def test_the_confusion_counts_each_label_against_the_view_read() -> None:
    frames = [_frame("8", PAGE, IPOTECA, view="screen 8"), _frame("8", PAGE, IPOTECA, view="screen 5"),
              _frame("5", PAGE, view=None, status="NOT_BPER")]
    assert confusions(frames)["overall"] == {"5": {"none:NOT_BPER": 1}, "8": {"5": 1, "8": 1}}


# ============================================================
# Lines that match the tooltip pattern, and tooltips misread
# ============================================================


def test_a_header_value_above_the_tooltip_is_listed_as_the_topmost_match() -> None:
    frame = _frame("8", [*PAGE, _line("2075 - SARZANA", 121, 200), _line(IPOTECA, 811)], IPOTECA, view="screen 5")

    [row] = false_tooltips([frame])

    assert (row["text"], row["top"], row["topmost"], row["read"]) == ("2075 - SARZANA", 121, True, "5")


def test_a_match_below_the_tooltip_is_not_the_topmost() -> None:
    frame = _frame("8", [*PAGE, _line(IPOTECA, 811), _line("145 - PR S LAZZARO", 900, 200)], IPOTECA,
                   view="screen 8")
    assert [(row["text"], row["topmost"]) for row in false_tooltips([frame])] == [("145 - PR S LAZZARO", False)]


def test_every_match_on_a_base_view_is_not_the_tooltip() -> None:
    frame = _frame("5", [*PAGE, _line("145 - PR S LAZZARO", 121, 200)], view="screen 6")
    assert [row["topmost"] for row in false_tooltips([frame])] == [True]


def test_a_tooltip_the_pattern_misses_is_listed_with_its_ocr_text() -> None:
    frame = _frame("8", [*PAGE, _line("S5-IPOTECA DI PRIMO GRADO", 811)], IPOTECA, view="screen 5")

    [row] = tooltip_problems([frame])

    assert (row["tooltip_text"], row["matches_pattern"], row["read"]) == ("S5-IPOTECA DI PRIMO GRADO", False, "5")


def test_a_misread_code_is_listed_even_when_the_meaning_names_the_view() -> None:
    frame = _frame("7", [*PAGE, _line("451-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS", 857)], DR_BIS, view="screen 7")

    [row] = tooltip_problems([frame])

    assert (row["code_read"], row["code_true"], row["read"]) == ("451", "457", "7")


def test_a_tooltip_read_right_is_no_problem() -> None:
    assert tooltip_problems([_frame("8", [*PAGE, _line(IPOTECA, 811)], IPOTECA, view="screen 8")]) == []


def test_a_credit_tooltip_that_fills_no_field_is_the_line_its_base_view_lacks() -> None:
    header = _line("145 - PR S LAZZARO", 900, 200)  # below the tooltip: the rule takes the tooltip
    base = _frame("5", [*PAGE, header], view="screen 5")
    credit = _frame("6", [*PAGE, header, _line("310910 - MUTUO FONDIARIO ABITAZIONE", 640)], view="screen 6")

    assert [(row["label"], row["text"]) for row in false_tooltips([base, credit])] == [
        ("5", "145 - PR S LAZZARO"), ("6", "145 - PR S LAZZARO")]
    assert tooltip_problems([base, credit]) == []


def test_a_tooltip_frame_without_truth_or_base_view_leaves_its_matches_unclassified() -> None:
    credit = _frame("6", [*PAGE, _line("310910 - MUTUO FONDIARIO ABITAZIONE", 640)], view="screen 6")

    assert false_tooltips([credit]) == []
    assert [row["text"] for row in unclassified_matches([credit])] == ["310910 - MUTUO FONDIARIO ABITAZIONE"]
