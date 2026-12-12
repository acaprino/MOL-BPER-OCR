"""A truth screen the batch produced nothing for counts against the extractor, never out of the score."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from extraction.evaluation import build_debug_report, eval_outputs

TRUTH: Dict[str, Dict[str, Any]] = {"s1": {"NDG": "1"}, "s2": {"NDG": "2"}}


def _read(ndg: str) -> Dict[str, Any]:
    return {"fields": {"ndg": {"value": ndg}}}


def test_screen_without_output_counts_as_missing_in_raw() -> None:
    assert eval_outputs({"s1": _read("1")}, TRUTH)["acc_raw"] == 0.5


def test_screen_without_output_counts_as_missing_in_filtered() -> None:
    assert eval_outputs({"s1": _read("1")}, TRUTH)["acc_filt"] == 0.5


def test_screen_with_empty_output_counts_as_missing() -> None:
    assert eval_outputs({"s1": _read("1"), "s2": {}}, TRUTH)["acc_raw"] == 0.5


def test_empty_truth_value_of_a_failed_screen_is_not_credited() -> None:
    truth = {"s1": {"NDG": "1"}, "s2": {"NDG": "2", "Tipo": ""}}

    assert eval_outputs({"s1": _read("1")}, truth)["acc_raw"] == 1 / 3


def test_evaluation_reports_the_failed_screens() -> None:
    assert eval_outputs({"s1": _read("1")}, TRUTH)["screens_failed"] == 1


def test_evaluation_prints_the_failed_screens(capsys: Any) -> None:
    eval_outputs({"s1": _read("1")}, TRUTH)

    assert "Screens without output: 1 (s2)" in capsys.readouterr().out


def test_debug_report_marks_the_fields_of_a_failed_screen(tmp_path: Path) -> None:
    report = tmp_path / "debug.csv"

    build_debug_report({"s1": _read("1")}, TRUTH, str(report))

    rows = [line.split(";") for line in report.read_text(encoding="utf-8-sig").splitlines()]
    status = rows[0].index("status")
    assert [row[status] for row in rows[1:] if row[0] == "s2"] == ["MISSING_OUTPUT"]


def test_screen_not_attempted_is_left_out_of_the_score() -> None:
    assert eval_outputs({"s1": _read("1")}, TRUTH, attempted={"s1"})["acc_raw"] == 1.0


def test_screen_not_attempted_is_not_reported_as_failed() -> None:
    assert eval_outputs({"s1": _read("1")}, TRUTH, attempted={"s1"})["screens_failed"] == 0


def test_attempted_screen_without_output_still_counts_as_missing() -> None:
    assert eval_outputs({"s1": _read("1")}, TRUTH, attempted={"s1", "s2"})["acc_raw"] == 0.5


def test_debug_report_leaves_out_screens_not_attempted(tmp_path: Path) -> None:
    report = tmp_path / "debug.csv"

    build_debug_report({"s1": _read("1")}, TRUTH, str(report), attempted={"s1"})

    rows = report.read_text(encoding="utf-8-sig").splitlines()[1:]
    assert [row.split(";")[0] for row in rows] == ["s1"]
